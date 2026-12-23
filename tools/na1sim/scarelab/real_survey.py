"""Does the 50% rule fall out of the tightened MIRR (expand.REAL, #163)? The preset with ENDGAME off plays; each war season its best attack and its
gifts are priced under every term, on the same board, changing nothing. Also: the projected end against the end the won games had.
Usage: real_survey.py run OUT.pkl N ROWS.jsonl:SKILL ... | report OUT.pkl"""
import json, pickle, random, statistics as st, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
ARMS = (("before", 0), ("price", 1), ("+end", 3), ("+fief", 7), ("+avg", 15))


def go(j):
    k, f, s, d = j
    from na1sim import dicerace, expand as X, memmap as M, walls
    S, cur, o = [], [None], X.expand_policy

    def pol(m, idx, rng):
        key, me = (m.r16(M.CURRENT_GAME_YEAR), m.season), m.fief_owner(idx)
        if cur[0] != key:
            cur[0] = key
            own = X.owned(m, me)
            live = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
            hv = {i: X.harvest_value(m, i) for i in live}
            row = dict(key=key, n=len(own), share=sum(hv[i] for i in own) / max(1, sum(hv.values())), end=X.end_season(m, me), age=m.r8(m.daimyo(me) + M.D_AGE), arms={})
            if key[1] == 2 and len(own) < len(live):
                e = X._EMPIRE.setdefault(me, {"gift": {}})
                r0 = e.get("r")
                for name, b in ARMS:
                    X.REAL = b
                    G = [(X.own_gift(m, i), X.own_irr(m, i)) for i in own if not X.capped(m, i) and X.own_gift(m, i) >= X.SEND_MIN]
                    p = walls.probe(m, me)
                    P = [q["mirr"] for q in p["pairs"] if q.get("mirr") is not None]
                    row["arms"][name] = (p["r"], sum(g for g, x in G if x <= X.NO_IRR) / sum(g for g, x in G) if G else None, max(P) if P else None)
                X.REAL = 0
                e.pop("r", None) if r0 is None else e.update(r=r0)
            S.append(row)
        return o(m, idx, rng)
    X.expand_policy = pol
    try:
        r = dicerace.run(("x", f"--recover 1 --skill {k} @expand.ENDGAME=0", d, f, s))
    finally:
        X.expand_policy, X.REAL = o, 0
    return k, r["won"], S


def report(G):
    med = lambda v: st.median(v) if v else float("nan")
    cuts = (0, .15, .3, .4, .5, .6, .7, .85, 1.01)
    for k in sorted({g[0] for g in G}):
        print(f"\nskill {k}: {sum(g[0] == k for g in G)} games, {sum(g[1] for g in G if g[0] == k)} won. Falls; each term: r / gift gold that never pays back / best attack / seasons an attack beats r")
        for a, b in zip(cuts, cuts[1:]):
            Q = [q for g in G if g[0] == k for q in g[2] if a <= q["share"] < b]
            W = [q for q in Q if q["arms"]]
            T = [(q["end"], (g[2][-1]["key"][0] - q["key"][0]) * 4 + g[2][-1]["key"][1] - q["key"][1]) for g in G if g[0] == k and g[1] for q in g[2] if a <= q["share"] < b]
            if len(W) < 5:
                continue
            c = " | ".join(f"{med([q['arms'][n][0] for q in W]):.3f} {st.mean([q['arms'][n][1] for q in W if q['arms'][n][1] is not None] or [0]):4.0%} {med([q['arms'][n][2] for q in W if q['arms'][n][2] is not None]):6.3f} "
                           f"{sum((q['arms'][n][2] or -1) > max(0, q['arms'][n][0]) for q in W) / len(W):4.0%}" for n, _ in ARMS)
            print(f"{a:4.0%} n{len(W):4} | {c} | won: years to the end projected {med([x / 4 for x, _ in T]):.1f}, real {med([y / 4 for _, y in T]):.1f}")
    print("terms:", " | ".join(n for n, _ in ARMS))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        J = []
        for a in sys.argv[4:]:
            p, k = a.rsplit(":", 1)
            R = [r for r in map(json.loads, open(p)) if r["arm"] == "B" and max([y[1] for y in r["yr"]] or [0]) >= 5]
            J += [(int(k), r["f"], r["s"], r["d"]) for r in random.Random(3).sample(R, int(sys.argv[3]))]
        with ProcessPoolExecutor(17) as ex:
            pickle.dump(list(ex.map(go, J)), open(sys.argv[2], "wb"))
    report(pickle.load(open(sys.argv[2], "rb")))
