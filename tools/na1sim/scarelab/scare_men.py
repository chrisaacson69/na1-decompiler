"""Where our men come from, and the scares we pass up (#171; Chris: *we are not very good at using it as an alternate way to gain men*).
scare_men.py run OUT.jsonl SKILLS SEEDS(first:n) [FLAGS] | report OUT.jsonl. Whole preset games, read only.
A game: hired, joined (his garrison when a scare worked), sent and lost in scares; chances: once a War season (at its start, no neighbour having
acted), every fief's best open scare by expected men, p x his garrison - (1 - p) x ours, with the planner's own odds: taken that season or not,
MIRR against its bar, and whether the target is a fief we once held."""
import collections as C, json, statistics as st, sys, time
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, expand as X, memmap as M, game, scare, scare_map
G = lambda m, i, o: m.r16(m.fief(i) + o)
mine = lambda m: [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) == M.PLAYER_DIRECT]
o_step, o_strike = game.step_season, scare.strike
FL = "--recover 1 --skill %d"


def play(t):
    k, f, s, fl = t
    R = dict(sk=k, f=f, s=s, hired=0, joined=0, sent=0, back=0, strikes=[], ch=[], seasons=0)
    once, deep = set(), [0]
    o_sealed = X._sealed

    def sealed(m, fn):
        deep[0] += 1
        try:
            return o_sealed(m, fn)
        finally:
            deep[0] -= 1

    def strike(m, idx, rng, tgt, men):
        if deep[0]:
            return o_strike(m, idx, rng, tgt, men)
        d, own = G(m, tgt, M.F_MEN), len(mine(m))
        won = o_strike(m, idx, rng, tgt, men)
        R["strikes"].append([m.r16(M.CURRENT_GAME_YEAR), m.season, idx, tgt, men, d, G(m, tgt, M.F_MEN) if won else 0, bool(won), tgt in once, own])
        return won

    def step(m, q, rng, pol=None):
        m.season = q
        own = mine(m)
        R["seasons"] += 1
        fresh = []
        if own and q in X.SEASONS and pol:
            me = m.fief_owner(own[0])
            for x in scare_map.read(m, me, 8, None, scare.MIRR_STEPS):
                if x["at"] == "open" and "sizes" in x:
                    z = max(x["sizes"], key=lambda z: z["p"] * x["D"] - (1 - z["p"]) * z["men"])
                    fresh.append(dict(y=m.r16(M.CURRENT_GAME_YEAR), q=q, n=len(own), S=x["S"], T=x["T"], D=x["D"], men=z["men"], p=z["p"], ev=round(z["p"] * x["D"] - (1 - z["p"]) * z["men"], 1),
                                      mirr=z["mirr"], r=x["r"], imirr=x["imirr"], exposed=z["exposed"], assign=x["assign"], steps=x["steps"], again=x["T"] in once))
        n0 = len(R["strikes"])

        def p(mm, i, r):
            once.update(mine(mm))
            h, g = G(mm, i, M.F_MEN), len(X.HIRES)
            out = pol(mm, i, r)
            if len(X.HIRES) > g:
                R["hired"] += max(0, G(mm, i, M.F_MEN) - h)
            return out
        r = o_step(m, q, rng, p if pol else None)
        hit = {x[3] for x in R["strikes"][n0:]}
        got = set(mine(m))
        for T in {x["T"] for x in fresh}:
            x = max((x for x in fresh if x["T"] == T), key=lambda x: x["ev"])
            if x["ev"] > 0:
                R["ch"].append(dict(x, taken=T in hit, got=T in got))
        return r
    game.step_season, scare.strike, X._sealed = step, strike, sealed
    try:
        g = dicerace.run(("P", (FL % k) + (" " + fl if fl else ""), 0, f, s))
    finally:
        game.step_season, scare.strike, X._sealed = o_step, o_strike, o_sealed
    R["won"] = dicerace.unified(g) is not None
    return R


def report(fn):
    A = [json.loads(x) for x in open(fn)]
    for k in sorted({r["sk"] for r in A}):
        Q = [r for r in A if r["sk"] == k]
        S = [x for r in Q for x in r["strikes"]]
        W = [x for x in S if x[7]]
        h, j = sum(r["hired"] for r in Q), sum(x[5] for x in W)
        print(f"skill {k}: {len(Q)} games, {sum(r['won'] for r in Q)} won | hired {h / len(Q):.0f} men a game, scares brought {j / len(Q):.0f} ({j / max(1, h + j):.0%} of both) | {len(S) / len(Q):.1f} scares a game, {len(W) / max(1, len(S)):.0%} worked; retaking a fief once ours {sum(x[8] for x in S) / len(Q):.1f}; men after / men sent {sum(x[6] for x in W) / max(1, sum(x[4] for x in W)):.2f}")
        E = [x for r in Q for x in r["ch"]]
        for nm, F in (("all", E), ("1 fief", [x for x in E if x["n"] == 1]), ("2+ fiefs", [x for x in E if x["n"] > 1]), ("2+ fiefs, once ours", [x for x in E if x["n"] > 1 and x["again"]])):
            if not F:
                continue
            no = [x for x in F if not x["taken"] and not x["got"]]
            hi = [x for x in no if (x["mirr"] or -9) > max(x["r"], x["imirr"] or -9)]
            print(f"   {nm:20} target-seasons with a scare that gains men {len(F) / len(Q):5.1f} a game | scared {sum(x['taken'] for x in F) / len(F):.0%}, won another way {sum(x['got'] and not x['taken'] for x in F) / len(F):.0%} | passed up {len(no) / len(Q):.1f} a game: expected men {st.median([x['ev'] for x in no] or [0]):.0f} each, MIRR under its bar in {1 - len(hi) / max(1, len(no)):.0%}, needs an Assign {sum(x['assign'] for x in no) / max(1, len(no)):.0%}, somebody could take the source {sum(x['exposed'] > 0 for x in no) / max(1, len(no)):.0%}")


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "run":
        a, n = map(int, sys.argv[4].split(":"))
        J = [(int(k), f, s, " ".join(sys.argv[5:])) for k in sys.argv[3].split(",") for s in range(a, a + n) for f in dicerace.FIEFS]
        with Pool(17) as pool, open(sys.argv[2], "w") as o:
            for r in pool.imap_unordered(play, J, chunksize=1):
                o.write(json.dumps(r) + "\n")
    report(sys.argv[2])
    print(round(time.time() - t0), "s")
