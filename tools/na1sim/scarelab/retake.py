"""When an AI takes one of our fiefs, do we take it back? (#169; the skill 5 runner took back 16 of 16, 6 of them by the next season.)
Whole preset games, read only. retake.py run OUT.jsonl SKILLS SEEDS(first:n) [FLAGS] | report OUT.jsonl
A loss: y, q, T, n (fiefs held before), gar (our men there as last seen), foe (occupier's men after), adj (men in our best neighbour of T), H =
seasons until it is ours again (None: never while the game ran), age (seasons the fief had been ours), and `after`: at each of our later seasons
[occupier's men, his gold, our best neighbour's men], up to 8."""
import collections as C, json, statistics as st, sys, time
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, expand as X, memmap as M, game
G = lambda m, i, o: m.r16(m.fief(i) + o)
mine = lambda m: {i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) == M.PLAYER_DIRECT}
o_step = game.step_season


def play(t):
    k, f, s, fl = t
    S = dict(n=0, own={}, men={}, wars=C.Counter(), sent=[])
    losses, open_ = [], {}

    def look(m, start=False):
        now = mine(m)
        if not S["own"] and not S["n"]:
            S["own"] = {i: 0 for i in now}
        adj = lambda T: max([G(m, j, M.F_MEN) for j in m.neighbor_rows.get(T, []) if j in now] or [0])
        for T in [T for T in S["own"] if T not in now]:
            e = dict(sk=k, f=f, s=s, t=S["n"], y=m.r16(M.CURRENT_GAME_YEAR), q=m.season, T=T, n=len(S["own"]), gar=S["men"].get(T, 0), age=S["n"] - S["own"][T],
                     foe=G(m, T, M.F_MEN), gold=G(m, T, M.F_GOLD), adj=adj(T), H=None, after=[], alive=bool(now))
            losses.append(e)
            open_[T] = e
            del S["own"][T]
        for T in now:
            if T not in S["own"]:
                S["own"][T] = S["n"]
                if T in open_:
                    open_[T]["H"] = S["n"] - open_[T]["t"]
                    del open_[T]
            S["men"][T] = G(m, T, M.F_MEN)
        if start:
            for T, e in open_.items():
                if len(e["after"]) < 8:
                    e["after"].append([G(m, T, M.F_MEN), G(m, T, M.F_GOLD), adj(T)])

    def step(m, q, rng, pol=None):
        S["n"] += 1
        look(m, True)

        def p(mm, i, r):
            look(mm)
            c, n0 = G(mm, i, M.F_MEN), len(X.LOG)
            out = pol(mm, i, r)
            if len(X.LOG) > n0:
                S["wars"][mm.season] += 1
                S["sent"].append(round(X.LOG[-1][4] / max(1, c), 2))
            look(mm)
            return out
        r = o_step(m, q, rng, p if pol else None)
        look(m)
        return r
    game.step_season = step
    try:
        g = dicerace.run(("P", (FL % k) + (" " + fl if fl else ""), 0, f, s))
    finally:
        game.step_season = o_step
    return dict(sk=k, f=f, s=s, seasons=S["n"], wars=S["wars"], sent=S["sent"], losses=losses, won=dicerace.unified(g) is not None)


FL = "--recover 1 --skill %d"


def report(fn):
    R = [json.loads(x) for x in open(fn)]
    for k in sorted({r["sk"] for r in R}):
        Q = [r for r in R if r["sk"] == k]
        L = [e for r in Q for e in r["losses"]]
        sent = [x for r in Q for x in r["sent"]]
        print(f"skill {k}: {len(Q)} games, {sum(r['won'] for r in Q)} won; {len(sent)} attacks, share of the fief's men sent: median {st.median(sent) if sent else 0:.2f}, over 95% {sum(x > .95 for x in sent) / max(1, len(sent)):.0%}; {sum(e["alive"] for e in L)} fiefs lost with the lord alive")
        for nm, lo, hi in (("2-3 held", 2, 3), ("4-8 held", 4, 8), ("9+ held", 9, 99), ("2+ held", 2, 99)):
            E = [e for e in L if lo <= e["n"] <= hi and e["alive"]]
            if not E:
                continue
            b = lambda h: sum(e["H"] is not None and e["H"] <= h for e in E) / len(E)
            nx = [e["after"][0] for e in E if e["after"]]
            thin = [a for a in nx if a[2] >= 1.5 * a[0]]
            print(f"  {nm:9} {len(E):4} lost | back by the same season {b(0):.0%}, next {b(1):.0%}, a year {b(4):.0%}, ever {b(999):.0%} | garrison at the loss median {st.median(e['gar'] for e in E):.0f}, occupier next season {st.median(a[0] for a in nx) if nx else 0:.0f}, our best neighbour {st.median(a[2] for a in nx) if nx else 0:.0f}; neighbour at 1.5x or more: {len(thin) / max(1, len(nx)):.0%}")


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "run":
        a, n = map(int, sys.argv[4].split(":"))
        fl = " ".join(sys.argv[5:])
        J = [(int(k), f, s, fl) for k in sys.argv[3].split(",") for s in range(a, a + n) for f in dicerace.FIEFS]
        with Pool(17) as pool, open(sys.argv[2], "w") as o:
            for r in pool.imap_unordered(play, J, chunksize=1):
                o.write(json.dumps(r) + "\n")
    report(sys.argv[2])
    print(round(time.time() - t0), "s")
