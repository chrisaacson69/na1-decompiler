"""Read exact.json (exact.py's rows): the limits, and wins by force, setup and route."""
import json,collections as C,statistics as st
R=json.load(open("exact.json"))
q=lambda v:[round(x,2) for x in (min(v),st.quantiles(v,n=4)[0],st.median(v),st.quantiles(v,n=4)[2],max(v))]
for sk in(3,4):
    G=[r for r in R if r["skill"]==sk]; print("SKILL",sk,"sites",len(G))
    print(" smax/D min,q1,med,q3,max",q([r["L"]["smax"]/r["L"]["D"] for r in G])," actual cap/D",q([r["top"]/r["L"]["D"] for r in G])," W",C.Counter(tuple(r["L"]["W"]) for r in G).most_common(4))
    print(" binding:",C.Counter("scatter" if r["top"]==r["L"]["smax"] else "men" if r["top"]==r["L"]["ours"]-1 else "gold" for r in G),"0.85 over the limit:",sum(r["men"]>r["L"]["smax"] for r in G))
    for v in G[0]["res"]:
        B=[b for r in G for b in r["res"][v]]; n=len(B)
        print(f"  {v:14} won {sum(b['won'] for b in B)/n:.1%} scatter {sum(b['scatter'] for b in B)/n:.0%} | lost, our leader dead {sum(not b['won'] and not b['us'] for b in B)/n:.1%}, alive {sum(not b['won'] and bool(b['us']) for b in B)/n:.1%} | cav at start over 2:1 in {sum(b['cav0']>2*b['cmd0'] for b in B)/n:.0%} | cmd calc wrong {sum(b['cmd0']!=r['L']['cmd'] for r in G for b in r['res'][v])}")
for v in ("0.85 lead3","max lead3"):
    B=[b for r in R for b in r["res"][v] if b["cav0"]>2*b["cmd0"]]
    print(v,"both skills: by striker path after setup")
    for p in (0,1,2,3,4):
        b=[x for x in B if (x["path"]==p if p<4 else x["path"]>=4)]
        if b: print("   path",p if p<4 else "4+",f"share {len(b)/len(B):.1%} won {sum(x['won'] for x in b)/len(b):.1%} win day",dict(sorted(C.Counter(x["day"] for x in b if x["won"]).items())))
    for a in (1,2,3,4):
        b=[x for x in B if x["path"]<=1 and (x["near"]==a if a<4 else x["near"]>=4)]
        if b: print("   path<=1, nearest enemy to our leader",a if a<4 else "4+",f"n {len(b)} won {sum(x['won'] for x in b)/len(b):.1%}")
    per=[sum(b["won"] for b in r["res"][v])/len(r["res"][v]) for r in R]; rt=C.defaultdict(list)
    for r,p in zip(R,per): rt[(r["idx"],r["t"])].append(p)
    print("   by route",{k:(len(x),round(sum(x)/len(x),2)) for k,x in sorted(rt.items())})
