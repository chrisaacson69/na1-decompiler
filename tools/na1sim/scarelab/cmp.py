"""cmp SKILL FILES...: every arm's wins, invasions, Assigns and strikes, and the paired difference between arms (z by board)."""
import json,sys,collections as C,math,os
A=C.defaultdict(dict)
for f in sys.argv[2:]:
    for l in open(f):
        r=json.loads(l)
        if f"--skill {sys.argv[1]}" not in r["flags"]: continue
        A[f+":"+r["arm"]][(r["d"],r["f"],r["s"])]=r
def inv(r): 
    x=r.get("fatal") or {}; return x.get("cause")=="invasion" and x.get("year",0)>1
for k,v in A.items():
    L=[e for r in v.values() for e in r.get("sc_log",[])]
    st=[e for e in L if e[0] not in("assign","restore")]
    a=[e for e in L if e[0]=="assign"]
    print(k,len(v),"won",sum(r["won"] for r in v.values()),"inv>1",sum(map(inv,v.values())),"assign",len(a),"strikes",len(st),"won",sum(bool(e[-1]) for e in st))
    b=[e for e in a if len(e)>6]
    for s in range(4):
        q=[e for e in b if e[2]==s]
        if q: print("   season",s,"assigns",len(q),"gold-30<men",sum(e[5]-30<e[6] for e in q),"of which gold>=men",sum(e[5]>=e[6]>e[5]-30 for e in q))
ks=list(A)
for i,x in enumerate(ks):
  for y in ks[i+1:]:
    c=set(A[x])&set(A[y])
    if not c: continue
    g=C.Counter()
    for q in c: g[q[1:]]+=A[y][q]["won"]-A[x][q]["won"]
    t=sum(g.values()); se=math.sqrt(sum(v*v for v in g.values())) or 1
    print(f"{y} - {x}: {t:+d} of {len(c)} z {t/se:+.2f}")
