"""The MIRR race read (mr*.jsonl, hr*.jsonl): strikes a game, how they went, and G against V.   mirr_an.py FILES"""
import collections as C, json, sys
for p in sys.argv[1:]:
    R = [json.loads(l) for l in open(p)]
    by = {(r["arm"], r["f"], r["s"], r["d"]): r for r in R}
    peak = lambda r: max([y[1] for y in r["yr"]], default=0)
    for a in sorted({r["arm"] for r in R}):
        G = [r for r in R if r["arm"] == a]
        S = [e for r in G for e in r["sc_log"] if e[0] != "assign"]
        one = [e for e in S if e[5] == 1]
        w = lambda v: f"{sum(bool(e[-1]) for e in v)}/{len(v)}"
        print(p, a, len(G), "games won", sum(r["won"] for r in G), "| strikes worked", w(S), "from one fief", w(one),
              "| 3+ fiefs ever", sum(peak(r) >= 3 for r in G), "| alive 20 y", sum(len(r["yr"]) >= 20 for r in G),
              "| hires/sales", dict(C.Counter(e[-1] for r in G for e in r["sc_log"] if e[0] == "assign" and isinstance(e[-1], str))))
    for a, b in (("G", "V"), ("S", "G"), ("S", "V"), ("C", "G"), ("C", "V")):
        d = C.defaultdict(list)
        for (x, f, s, k), r in by.items():
            if x == a and (b, f, s, k) in by:
                d[f, s].append(r["won"] - by[b, f, s, k]["won"])
        n, t = sum(map(len, d.values())), sum(map(sum, d.values()))
        if n:
            se = sum((sum(v) - t / n * len(v)) ** 2 for v in d.values()) ** .5
            print("  ", a, "against", b, f"{t:+} of {n}, z {t / se if se else 0:+.2f}")
