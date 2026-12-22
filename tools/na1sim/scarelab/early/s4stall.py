"""Skill-4 stall read: games that never took a 2nd fief, by year: men, own harvest vs AI per-fief, clans left."""
import json, statistics as st, sys, collections

rows = [json.loads(l) for l in open(sys.argv[1])]
rows = [r for r in rows if r["arm"] == "AG"]
one = [r for r in rows if r["yr"] and max(y[1] for y in r["yr"]) == 1]
print("AG games", len(rows), "| alive past year 1 and never >1 fief:", len(one))
print("their end:", collections.Counter(r["fatal"]["cause"] if r["fatal"] else "?" for r in one))
print("by start (never >1 fief / all):",
      {f: f"{sum(1 for r in one if r['f']==f)}/{sum(1 for r in rows if r['f']==f)}" for f in sorted({r['f'] for r in rows})})
print("\nyear-from-start  n  men  ownHarv  aiHarvPerFief  myShare%  rivalShare%  clans")
for k in (0, 2, 5, 10, 15, 20, 25, 30):
    pts = [r["yr"][k] for r in one if len(r["yr"]) > k]
    if not pts:
        continue
    md = lambda i: st.median(p[i] for p in pts)
    print(f"{k:>5}  {len(pts):>5}  {md(7):>5}  {md(8):>7}  {md(9):>8}  {md(10):>7}  {md(11):>7}  {md(3):>4}")
# the winners/expanders for contrast: harvest share in year 5
exp = [r for r in rows if r["yr"] and max(y[1] for y in r["yr"]) >= 5]
print("\nexpanders (peak >=5 fiefs):", len(exp), "| won:", sum(r["won"] for r in exp))
for k in (0, 2, 5):
    pts = [r["yr"][k] for r in exp if len(r["yr"]) > k]
    print(f"  y{k}: held {st.median(p[1] for p in pts)}  men {st.median(p[7] for p in pts)}  ownHarv {st.median(p[8] for p in pts)}  share {st.median(p[10] for p in pts)}")
# first-conquest year among those that ever took a 2nd fief
fc = [next(y[0] for y in r["yr"] if y[1] >= 2) - r["yr"][0][0] for r in rows if r["yr"] and max(y[1] for y in r["yr"]) >= 2]
print("\nyears to 2nd fief (those who got one):", len(fc), "median", st.median(fc),
      "quartiles", st.quantiles(fc, n=4))
