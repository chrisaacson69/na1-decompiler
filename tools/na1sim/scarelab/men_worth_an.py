"""men_worth_an.py (in traces/scare, reads mw.jsonl): where the worth of men comes from: conquests against losses, with and without an
attack over the bar, what MIRR sees of them, and how fast the preset turns gold into men (#164; mw.jsonl holds the first, uncorrected gold arm, mw_gold.jsonl the corrected one)."""
import json,collections as C,statistics as st
B=C.defaultdict(dict)
for r in map(json.loads,open("mw.jsonl")):
    if r["p"]: B[r["sk"],r["b"],r["n"]][r["arm"],r["k"]]=r
def seq(r,H=12):
    t=[r["held"]]+[x[0] for x in r["tr"][:H]]; return [b-a for a,b in zip(t,t[1:])]
F=dict(taken=lambda r:sum(max(0,d) for d in seq(r)),lost=lambda r:sum(max(0,-d) for d in seq(r)),
 fy=lambda r:sum((r["tr"][i] if i<len(r["tr"]) else r["tr"][-1])[0] for i in range(24))/4)
def cmp(keys,a,b,fn):
    d=[st.mean(fn(B[k][a,j])-fn(B[k][b,j]) for j in (0,1)) for k in keys]
    if len(d)<8:return "   n/a"
    return f"{st.mean(d):+.2f} (z {st.mean(d)/(st.stdev(d)/len(d)**.5 or 1):+.1f})"
for sk in (3,4):
  for nm,bs in (("<25",(0,)),("25-50",(1,2)),(">50",(3,4))):
    K=[k for k in B if k[0]==sk and k[1] in bs]
    print(sk,nm,len(K),"| 3y men-base: taken",cmp(K,"front","base",F["taken"]),"lost",cmp(K,"front","base",F["lost"]))
    for t,f in (("no target over bar",lambda k:B[k]["base",0]["ok"][3]==0),("a target over bar",lambda k:B[k]["base",0]["ok"][3]>0)):
        q=[k for k in K if f(k)]
        print("    ",t,len(q),"fief-years men-base",cmp(q,"front","base",F["fy"]),"men-gift",cmp(q,"front","gift",F["fy"]))
    print("     MIRR best attack: men-base median",round(st.median(B[k]["front",0]["ok"][1]-B[k]["base",0]["ok"][1] for k in K),4),
      "share of boards it rises",f'{st.mean(B[k]["front",0]["ok"][1]>B[k]["base",0]["ok"][1]+1e-4 for k in K):.0%}',"falls",f'{st.mean(B[k]["front",0]["ok"][1]<B[k]["base",0]["ok"][1]-1e-4 for k in K):.0%}')
print("extra men over base, % of the men the present was worth, after 1/2/4/8 seasons (median board; both games still running)")
for sk in (3,4):
  for nm,bs in (("<25",(0,)),("25-50",(1,2)),(">50",(3,4))):
    for a in ("front","gold"):
        o=[]
        for i in (1,2,4,8):
            d=[(B[k][a,j]["tr"][i-1][2]-B[k]["base",j]["tr"][i-1][2])/B[k]["base",j]["p"]["men"] for k in B if k[0]==sk and k[1] in bs for j in (0,1) if min(len(B[k][a,j]["tr"]),len(B[k]["base",j]["tr"]))>=i]
            o.append(f"{st.median(d):.0%}")
        print(sk,nm,a,*o)
