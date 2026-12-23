"""What is an army mix worth at the preset's real attacks? (#168; Chris: *the default 3/95/2 probably is just fine ... there is something to be
gained by not switching as often*.) Every time a ready attack meets split_ready, the board is kept; then the same battle is fought with each mix.
mix_lab.py save OUT.pkl SKILLS SEEDS(first:n) PER_GAME | run IN.pkl OUT.jsonl DICE | report OUT.jsonl"""
import collections as C, json, pickle, random, statistics as st, sys, time, zlib
from multiprocessing import Pool
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parents[i]) for i in (2, 0)]
from na1sim import dicerace, expand as X, memmap as M, forecast, deaths as Dz
FL = "--recover 1 --skill %d"
G = lambda m, i, o: m.r16(m.fief(i) + o)


def mix(m, i, new=None):
    b = M.PROVINCE_UNIT_TYPE_PCT + i * 5
    if new:
        for j, v in enumerate(new):
            m.w8(b + j, v)
    return [m.r8(b + j) for j in range(5)]


def save(t):
    k, f, s, per = t
    out, last, coin = [], [None], random.Random(repr(t))
    o_b, o_s = X.best_attack, X.split_ready

    def best(m, i):
        last[0] = (i, mv := o_b(m, i))
        return mv

    def ready(m, S, T):
        ok = o_s(m, S, T)
        if last[0] and last[0][0] == S and last[0][1] and last[0][1][0] == T:
            out.append((pickle.dumps(m), m.season, dict(sk=k, f=f, s=s, S=S, mv=last[0][1], ok=ok, n=len(X.owned(m, m.fief_owner(S))), y=m.r16(M.CURRENT_GAME_YEAR))))
            last[0] = None
        return ok
    X.best_attack, X.split_ready = best, ready
    try:
        dicerace.run(("P", FL % k, 0, f, s))
    finally:
        X.best_attack, X.split_ready = o_b, o_s
    # the presets' Assigns and its attacks alike, spread over the game
    return coin.sample(out, min(per, len(out)))


def even(m, S, T):
    return X.even_split(m, S)


def fight(a):
    """_fight inside a game's own setup, so the battle runs under the preset's flags."""
    got = []

    def play(*_, **__):
        got.append(_fight(a))
        return dict(fatal=None)
    o, Dz.play = Dz.play, play
    try:
        z = a[2][2]
        dicerace.run(("P", FL % z["sk"], 0, z["f"], z["s"]))
    finally:
        Dz.play = o
    got[0]["flags"] = [X.CHARGE, X.DUMP, X.HIDE, X.GATE, X.SPLIT_MODE]
    return got[0]


def _fight(a):
    n, dice, (blob, q, z) = a
    m = pickle.loads(blob)
    m.season = q
    S, mv = z["S"], z["mv"]
    T = mv[0]
    arms = dict(now=mix(m, S), run=[3, 95, 2, 0, 0], heavy=[1, 99, 0, 0, 0], even=even(m, S, T))
    row = dict(z, id=n, mixes=arms, dm=G(m, T, M.F_MEN), dg=G(m, T, M.F_GOLD), cap=m.is_capital(T),
               mor=G(m, S, M.F_MORALE), want=X.SPLIT_FOR.get(T, "even"), R={})
    sm, sel = m.rng.getstate(), m.selected
    done = {}
    for nm, x in arms.items():
        if tuple(x) not in done:
            w = left = 0
            for d in range(dice):
                with forecast.held(m):
                    mix(m, S, x)
                    b = zlib.crc32(repr((n, d)).encode())
                    m.rng.seed(b)
                    if X.player_war(m, S, *mv, rng=random.Random(b + 1)):
                        w += 1
                        left += G(m, T, M.F_MEN)
            done[tuple(x)] = [w / dice, left / dice / max(1, mv[1])]
        row["R"][nm] = done[tuple(x)]
    m.rng.setstate(sm)
    m.selected = sel
    return row


def near(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) // 2


def report(fn):
    L = [json.loads(x) for x in open(fn)]
    kind = lambda x: "massed" if x[1] >= 85 else "even" if max(x) <= 35 and x[0] < 10 else "other"

    def line(nm, Q):
        if len(Q) < 5:
            return
        f = lambda a: f"{sum(r['R'][a][0] for r in Q) / len(Q):.3f}/{sum(r['R'][a][1] for r in Q) / len(Q):.2f}"
        p = lambda a, b: [r["R"][a][0] - r["R"][b][0] for r in Q]
        def z(a, b):
            d = p(a, b)
            s = st.stdev(d) / len(d) ** .5
            return f"{st.mean(d):+.3f} (z {st.mean(d) / s if s else 0:+.1f})"
        print(f"  {nm:44} {len(Q):4} | now {f('now')} | 3/95/2 {f('run')} | 1/99 {f('heavy')} | even {f('even')} | run-heavy {z('run', 'heavy')} run-even {z('run', 'even')}")
    for sk in sorted({r["sk"] for r in L}):
        Q = [r for r in L if r["sk"] == sk]
        print(f"skill {sk}: chance to win / survivors a man sent")
        line("all", Q)
        for w in ("heavy", "even"):
            line(f"target marked {w}", [r for r in Q if r["want"] == w])
            for k in ("massed", "even", "other"):
                line(f"  marked {w}, army now {k}", [r for r in Q if r["want"] == w and kind(r["mixes"]["now"]) == k])
        line("the preset Assigns here", [r for r in Q if not r["ok"]])
        for g in (0, 1):
            line("target is a capital" if g else "target is no capital", [r for r in Q if bool(r["cap"]) == bool(g)])
        line("target richer in gold than men", [r for r in Q if r["dg"] > r["dm"]])
        for T in sorted({r["mv"][0] for r in Q}):
            line(f"target {T} (marked {X.SPLIT_FOR.get(T, 'even')})", [r for r in Q if r["mv"][0] == T])


if __name__ == "__main__":
    t0, cmd = time.time(), sys.argv[1]
    if cmd == "save":
        a, n = map(int, sys.argv[4].split(":"))
        J = [(int(k), f, s, int(sys.argv[5])) for k in sys.argv[3].split(",") for f in dicerace.FIEFS for s in range(a, a + n)]
        with Pool(17) as pool:
            B = [x for v in pool.imap_unordered(save, J, chunksize=1) for x in v]
        pickle.dump(B, open(sys.argv[2], "wb"))
        print(len(B), "attacks", C.Counter((z["sk"], z["ok"]) for _, _, z in B))
    elif cmd == "run":
        B = pickle.load(open(sys.argv[2], "rb"))
        with Pool(17) as pool, open(sys.argv[3], "w") as o:
            for r in pool.imap_unordered(fight, [(i, int(sys.argv[4]), x) for i, x in enumerate(B)], chunksize=4):
                o.write(json.dumps(r) + "\n")
        report(sys.argv[3])
    else:
        report(sys.argv[2])
    print(round(time.time() - t0), "s")
