"""Do our scares work as often as the planner says (#171)? scare_calib.py OUT.jsonl SKILLS SEEDS(first:n) [@FLAGS] [deep: price each strike again]. Whole preset games, read only: every real
strike (one row of scare.LOG) beside the odds best() gave it that turn and the odds of the same strike priced again (`again`), his real split, the split believed, and how it ended."""
import json, pickle, random, statistics as st, sys, time
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, expand as X, memmap as M, scare, scare_ev


DEEP = 60                   # fights to price the strike chosen again: fresh dice (0: do not)


def again(m, S, x):
    """The strike chosen, priced again with DEEP fights on other dice: d0 / dh = against the split believed / a heavy one, real = against the split he has."""
    c = pickle.loads(pickle.dumps(m))
    T, men, h = x["T"], x["send"], x["heavy"]
    o = random.Random
    scare.random = type("R", (), {"Random": staticmethod(lambda s=0: o(s + 50000))})
    try:
        won = lambda b, row=None: sum(w for _, w in scare.fights(b, S, T, men, DEEP, row)) / DEEP
        d0, dh = won(c), won(c, scare_ev.HEAVY) if h else None
        at = M.PROVINCE_UNIT_TYPE_PCT + T * 5
        c.seen_split = {**getattr(c, "seen_split", {}), T: (c.fief_owner(T), [c.r8(at + j) for j in range(5)])}
        return dict(d0=d0, dh=dh, d=(1 - h) * d0 + h * (dh or 0), real=won(c))
    finally:
        scare.random = random


def _init(d):
    global DEEP
    DEEP = d


def play(t):
    k, f, s, fl = t
    wars, o_war, o_sealed = [0, 0], X.player_war, X._sealed
    rows, o_best, o_strike, last, deep = [], scare.best, scare.strike, {}, [0, 0]
    del scare.LOG[:]
    n = lambda m: sum(m.province_ai_state(i) == M.PLAYER_DIRECT for i in range(m.r16(M.SCENARIO_FIEF_COUNT)))

    def best(m, idx):
        x = o_best(m, idx)
        if deep[0]:
            return x
        if x and x["at"] == "open" and not x["assign"] and m.season in X.SEASONS:
            at = M.PROVINCE_UNIT_TYPE_PCT + x["T"] * 5
            own = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
            last.clear()
            last.update(p=x["p"], heavy=x["heavy"], steps=x["steps"], cmd=x["cmd"], D=x["D"], send=x["send"], need=x["need"], most=x["most"], mirr=x["mirr"], known=scare.known(m, x["T"]) is not None,
                        his=[m.r8(at + j) for j in range(5)], ours=[m.r8(own + j) for j in range(5)], n=n(m), T=x["T"], S=idx, y=m.r16(M.CURRENT_GAME_YEAR), q=m.season, sk=k, f=f, s=s)
            z = next(z for z in x["sizes"] if z["men"] == x["send"])
            last.update(p0=z["p0"], ph=z["ph"], nsize=len(x["sizes"]))
            if DEEP:
                deep[0] = 1
                last.update(X._sealed(m, lambda: again(m, idx, x)))
                deep[0] = 0
            rows.append(dict(last))
        return x

    def war(*a, **kw):                      # every real War of ours, the scares among them
        r = o_war(*a, **kw)
        if not deep[1]:
            wars[0] += 1
            wars[1] += bool(r)
        return r

    def sealed(m, fn):
        deep[1] += 1
        try:
            return o_sealed(m, fn)
        finally:
            deep[1] -= 1
    scare.best, X.player_war, X._sealed = best, war, sealed
    try:
        g = dicerace.run(("P", f"--recover 1 --skill {k} {fl}", 0, f, s))
    finally:
        scare.best, X.player_war, X._sealed = o_best, o_war, o_sealed
    log = [x for x in scare.LOG if x[0] != "assign"]
    W = {(x[0], x[1], x[2], x[3]): (x[4], x[6]) for x in log}
    for r in rows:
        r["men"], r["won"] = W.get((r["y"], r["q"], r["S"], r["T"]), (None, None))
    return dict(rows=rows, log=len(log), wars=wars, sk=k, won=dicerace.unified(g) is not None)


if __name__ == "__main__":
    t0 = time.time()
    a, n = map(int, sys.argv[3].split(":"))
    fl, DEEP = " ".join(x for x in sys.argv[4:] if x[0] == "@"), 60 * ("deep" in sys.argv)
    J = [(int(k), f, s, fl) for k in sys.argv[2].split(",") for s in range(a, a + n) for f in dicerace.FIEFS]
    with Pool(17, _init, (DEEP,)) as pool:
        A = pool.map(play, J, chunksize=1)
    R = [r for g in A for r in g["rows"]]
    json.dump(R, open(sys.argv[1], "w"))
    print(len(J), "games;", sum(g["log"] for g in A), "strikes in the log,", len(R), "priced rows,", sum(r["won"] is None for r in R), "unmatched")
    R = [r for r in R if r["won"] is not None]

    def line(nm, Q):
        if Q:
            print(f"  {nm:34} {len(Q):4}  planned {st.mean(r['p'] for r in Q):.2f}  worked {st.mean(bool(r['won']) for r in Q):.2f}  | again, other dice {st.mean(r.get('d', 0) for r in Q):.2f}, on his real split {st.mean(r.get('real', 0) for r in Q):.2f} | men lost when it failed {st.mean([r['men'] for r in Q if not r['won']] or [0]):.0f}")
    for k in sorted({r["sk"] for r in R}):
        Q = [r for r in R if r["sk"] == k]
        G = [g for g in A if g["sk"] == k]
        a = lambda i: sum(g["wars"][i] for g in G) / len(G)
        w = sum(bool(r["won"]) for r in Q)
        print(f"skill {k}: {sum(g['won'] for g in G)} of {len(G)} won | a game: {len(Q) / len(G):.1f} scares, {w / len(G):.1f} worked; {a(0) - len(Q) / len(G):.1f} other attacks, {a(1) - w / len(G):.1f} won")
        line("all", Q)
        line("1 fief", [r for r in Q if r["n"] == 1]); line("2+ fiefs", [r for r in Q if r["n"] > 1])
        for lo, hi in ((0, .6), (.6, .8), (.8, .95), (.95, 2)):
            line(f"planned {lo}-{hi}", [r for r in Q if lo <= r["p"] < hi])
        line("his split known", [r for r in Q if r["known"]]); line("not known", [r for r in Q if not r["known"]])
        for lo, hi in ((0, 36), (36, 50), (50, 101)):
            line(f"his real commander {lo}-{hi - 1}%", [r for r in Q if lo <= 100 * r["his"][0] / max(1, sum(r["his"])) < hi])
        for z in (0, 1, 2, 3):
            line(f"{z} steps", [r for r in Q if r["steps"] == z])
    print(round(time.time() - t0), "s")
