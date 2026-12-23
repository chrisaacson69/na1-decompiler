"""ev_an BASE.jsonl ... -- EV.jsonl ...: the EV player against passing and against always taking, on the same boards and dice (files of
`option.py run`; pairs share board and dice, z by board). army = our share of the map's men, where the file has it."""
import collections as C, json, statistics as st, sys
B, R = {}, C.defaultdict(dict)
for fn in sys.argv[1:]:
    if fn == "--":
        continue
    S = {}
    for r in map(json.loads, open(fn)):
        if "site" in r:
            S[r["n"]] = r["site"]
        else:
            z = S[r["n"]]
            key = z["sk"], z["f"], z["s"], z["d"], z["held"], z["y"], z["q"], z["idx"]
            B[key] = z
            R[key][r["arm"], r["k"]] = r
for g in R.values():                            # with no `keep`, the middle column is `ev0` if that was played
    for a, d in [x for x in g if x[0] == "ev0"]:
        g["keep", d] = g[a, d]
NOKEEP = not any(a == "keep" for g in R.values() for a, _ in g)
ARMS = ("pass", "ev") if NOKEEP else ("pass", "keep", "ev")
band = lambda n: "1" if n == 1 else "2-3" if n < 4 else "4+"
at = lambda r, c, y, full: full if r["won"] and r["won"] <= 4 * y else (r[c][y - 1] if len(r[c]) >= y else 0)
M = dict(won=lambda r: 100. * bool(r["won"]), alive20=lambda r: 100. * (at(r, "years", 20, 17) > 0), fiefs10=lambda r: at(r, "years", 10, 17),
         army5=lambda r: 100 * at(r, "army", 5, 1), army10=lambda r: 100 * at(r, "army", 10, 1))
cells = C.defaultdict(list)
for k, z in B.items():
    if any(a == "ev" for a, _ in R[k]):
        cells[z["sk"], band(z["held"])].append(k)
        cells["all", "1-4" if z["sk"] < 5 else "5"].append(k)
for c, ks in sorted(cells.items(), key=str):
    if len(ks) < 5:
        continue
    g = [r for k in ks for (a, _), r in R[k].items() if a == "ev"]
    print(f"skill {c[0]}, fiefs {c[1]:3} {len(ks):3} boards; EV took the offer {st.mean(r['took'] for r in g):.0%}, strikes/game {st.mean(r['strikes'] for r in g):.1f}")
    for nm, fn in M.items():
        if nm.startswith("army") and not all("army" in r for k in ks for r in R[k].values()):
            continue
        dice = {k: [d for a, d in R[k] if a == "ev" and ("pass", d) in R[k] and (NOKEEP or ("keep", d) in R[k])] for k in ks}
        v = {a: [st.mean(fn(R[k][a, d]) for d in dice[k]) for k in ks if dice[k]] for a in ARMS}
        z = {}
        for a in ARMS[:-1]:
            d = [x - y for x, y in zip(v["ev"], v[a])]
            se = st.stdev(d) / len(d) ** .5
            z[a] = st.mean(d) / se if se else 0
        print(f"   {nm:8} pass {st.mean(v['pass']):6.1f}"
              + ("" if NOKEEP else f"  always {st.mean(v['keep']):6.1f}") + f"  EV {st.mean(v['ev']):6.1f}   z v pass {z['pass']:+.1f}"
              + ("" if NOKEEP else f", v always {z['keep']:+.1f}"))
