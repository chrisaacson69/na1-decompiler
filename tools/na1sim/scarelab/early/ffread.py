"""Read fleefork rows: flee vs base, paired per (board, k). The battle's own result, then the game."""
import collections as co, json, math, statistics as st, sys
from forkread import second_kept

rows = [json.loads(x) for x in open(sys.argv[1])]
br = [r for r in rows if r["t"] == "branch"]
by = co.defaultdict(dict)
for r in br:
    by[(r["f"], r["s"], r["k"])][r["arm"]] = r
pairs = [(v["flee"], v["base"]) for v in by.values() if "flee" in v and "base" in v]
n = len(pairs)
fl = [x for x, _ in pairs]
print(f"{n} pairs on {len({(x['f'], x['s']) for x in fl})} boards; flee arm played its strike in {sum(x['played'] for x in fl)}")
bw = [x for x in fl if x["post"] and x["post"]["won"]]
print(f"the strike itself: won {len(bw)}/{n} ({100*len(bw)/max(1,n):.0f}%); prize garrison after a win, median "
      f"{st.median([x['post']['left'] for x in bw]) if bw else '-'}; men sent median {st.median([x['move'][1] for x in fl])}")
for name, f in (("game won", lambda r: r["won"]), ("invaded", lambda r: r["fatal"] == "invasion"),
                ("old age", lambda r: r["fatal"] == "lord died"), ("kept a 2nd fief", lambda r: second_kept(r)[1])):
    a = [f(x) for x, _ in pairs]; b = [f(y) for _, y in pairs]
    d = [int(p) - int(q) for p, q in zip(a, b)]
    se = st.stdev(d) / math.sqrt(n) if n > 1 else float("nan")
    print(f"  {name:16} flee {sum(a)/n:.3f}  base {sum(b)/n:.3f}  diff {st.mean(d):+.3f} (se {se:.3f})")
both = [second_kept(x)[0] - second_kept(y)[0] for x, y in pairs if second_kept(x)[1] and second_kept(y)[1]]
if len(both) > 1:
    print(f"  seasons to 2nd fief kept (both kept, n {len(both)}): flee - base {st.mean(both):+.1f} (se {st.stdev(both)/math.sqrt(len(both)):.1f})")
# by strike outcome
for lab, sel in (("strike won", lambda x: x["post"] and x["post"]["won"]), ("strike lost", lambda x: x["post"] and not x["post"]["won"])):
    p = [(x, y) for x, y in pairs if sel(x)]
    if p:
        print(f"  when the {lab:11} (n {len(p):3}): game won flee {sum(x['won'] for x,_ in p)/len(p):.3f} vs base {sum(y['won'] for _,y in p)/len(p):.3f}; "
              f"kept 2nd fief {sum(second_kept(x)[1] for x,_ in p)/len(p):.2f} vs {sum(second_kept(y)[1] for _,y in p)/len(p):.2f}")
