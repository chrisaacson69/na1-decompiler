"""Is an arm more cautious (#172)? bold.py OUT.jsonl (scdiag rows) [VS]: per game and per year played, the scares and the other attacks made and won, the men sent,
Assigns for a scare, and the first year's; then arm - VS paired by board."""
import collections as C, json, statistics as st, sys
vs = sys.argv[2] if len(sys.argv) > 2 else "base"
B = C.defaultdict(dict)


def nums(r):
    y = max(1, len(r["yr"]))
    s = [x for x in r["sc_log"] if x[0] != "assign"]
    c = r["conq"]
    return {"scares": len(s), "scares won": sum(bool(x[6]) for x in s), "scare men": sum(x[4] for x in s), "scare men lost": sum(x[4] for x in s if not x[6]), "scare assigns": len(r["sc_log"]) - len(s),
            "attacks": len(c), "attacks won": sum(bool(x[5]) for x in c), "attack men": sum(x[4] for x in c),
            "scares by 1565": sum(x[0] < 1565 for x in s), "attacks by 1565": sum(x[0] < 1565 for x in c),
            "scares a year": len(s) / y, "attacks a year": len(c) / y, "both a year": (len(s) + len(c)) / y}


for r in map(json.loads, open(sys.argv[1])):
    B[r["f"], r["s"]][r["arm"], r["d"]] = nums(r)
for a in sorted({k[0] for v in B.values() for k in v} - {vs}):
    print(a, "against", vs)
    for n in next(iter(next(iter(B.values())).values())):
        P = [(v[a, d][n], v[vs, d][n]) for v in B.values() for (x, d) in v if x == a and (vs, d) in v]
        D = [st.mean(v[a, d][n] - v[vs, d][n] for (x, d) in v if x == a and (vs, d) in v) for v in B.values() if any(x == a and (vs, d) in v for x, d in v)]
        se = st.stdev(D) / len(D) ** .5
        print(f"  {n:16} {st.mean(p[1] for p in P):8.2f} -> {st.mean(p[0] for p in P):8.2f}  (z {st.mean(D) / se if se else 0:+.1f})")
