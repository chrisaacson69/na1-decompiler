"""hold_an FILE [Y1,Y2,...]: hold.py / many.py rows by arm at those years after the scare (default 1,2,4,8), against base at the last."""
import json,sys,math,collections as C,statistics as st
A=C.defaultdict(dict); Y=[int(x) for x in sys.argv[2].split(',')] if len(sys.argv)>2 else [1,2,4,8]; E=4*Y[-1]
for l in open(sys.argv[1]):
    r=json.loads(l); A[r["arm"]][(r["d"],r["f"],r["s"],r["dice"])]=r
def at(r,k): return r["out"][min(k,len(r["out"])-1)] if k<len(r["out"]) else dict(n=0,src=False,t=False,men=0,econ=0,gold=0)
b=A["base"]
for a,v in A.items():
    n=len(v); L=f"{a:10} n {n}"
    for y in Y:
        x=[at(r,4*y) for r in v.values()]
        L+=f" | {y}y alive {sum(e['n']>0 for e in x)/n:.0%} both {sum(e['src'] and e['t'] for e in x)/n:.0%} 3+ {sum(e['n']>=3 for e in x)/n:.0%} men {st.mean(e['men'] for e in x):.0f} econ {st.mean(e['econ'] for e in x):.0f}"
    print(L)
    if a!="base":
        for nm,f in ((f"alive {Y[-1]}y",lambda r:at(r,E)["n"]>0),(f"fiefs {Y[-1]}y",lambda r:at(r,E)["n"]),(f"3+ by {Y[-1]}y",lambda r:at(r,E)["n"]>=3),(f"men {Y[-1]}y",lambda r:at(r,E)["men"]),(f"econ {Y[-1]}y",lambda r:at(r,E)["econ"])):
            g=C.defaultdict(float)
            for k in v: g[k[1:3]]+=f(v[k])-f(b[k])
            t=sum(g.values()); se=math.sqrt(sum(z*z for z in g.values())) or 1; print(f"      vs base {nm}: {t/n:+.3f} z {t/se:+.2f}",end="")
        print()
