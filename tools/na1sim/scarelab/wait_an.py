"""wait_an FILES...: wait.py's rows, striking now against waiting."""
import json,sys,math,collections as C,statistics as st
for fn in sys.argv[1:]:
    A=C.defaultdict(dict)
    for l in open(fn): r=json.loads(l); A[r["arm"]][(r["d"],r["f"],r["s"],r["dice"])]=r
    print("==",fn,"skill",next(iter(A["now"].values()))["sk"],"site replayed right",sum(bool(r["ok"]) for v in A.values() for r in v.values()),"/",sum(map(len,A.values())))
    Z=(0,0,0,0,0)
    def at(r,k): return r["out"][min(k,len(r["out"])-1)] if (k<r["end"] or r["won"]) else Z
    for a,v in A.items():
        n=len(v); L=f"  {a:5} n {n} won {sum(r['won'] for r in v.values())}"
        for y in (1,3,8):
            x=[at(r,4*y-1) for r in v.values()]
            L+=f" | {y}y alive {sum(e[0]>0 for e in x)/n:.0%} 2+ {sum(e[0]>1 for e in x)/n:.0%} 3+ {sum(e[0]>2 for e in x)/n:.0%} men {st.mean(e[3] for e in x):.0f} econ {st.mean(e[4] for e in x):.0f}"
        print(L)
    b=A["now"]; v=A["wait"]; n=len(v)
    for nm,f in (("wins",lambda r:r["won"]),("alive 8y",lambda r:at(r,31)[0]>0),("fiefs 8y",lambda r:at(r,31)[0]),("3+ 8y",lambda r:at(r,31)[0]>2),("men 8y",lambda r:at(r,31)[3]),("econ 8y",lambda r:at(r,31)[4])):
        g=C.defaultdict(float)
        for k in v: g[k[1:3]]+=f(v[k])-f(b[k])
        t=sum(g.values()); se=math.sqrt(sum(z*z for z in g.values())) or 1; print(f"    wait - now, {nm}: {t/n:+.3f} (total {t:+.0f}) z {t/se:+.2f}")
    w=[r for r in v.values()]; print("    waiting: scared later",sum(bool(r["scares"]) for r in w)/n,"first later scare worked",sum(bool(r["scares"] and r["scares"][0][-1]) for r in w)/max(1,sum(bool(r["scares"]) for r in w)))
    for k in (1,2,3):
        q=[z for z in v if min(3,v[z]["ex"])==k]; print("    exposed to",k if k<3 else "3+","n",len(q),"wins now/wait",sum(b[z]["won"] for z in q),sum(v[z]["won"] for z in q),"3+ fiefs 8y now/wait",sum(at(b[z],31)[0]>2 for z in q),sum(at(v[z],31)[0]>2 for z in q))
