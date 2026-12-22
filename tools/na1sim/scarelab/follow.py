"""follow [ARM F3 F4]: what became of games by their first scare (won / lost / none) against the preset (default P p3.jsonl p4.jsonl)."""
import json,sys,collections as C
ARM,F3,F4=sys.argv[1:4] if len(sys.argv)>3 else ("P","p3.jsonl","p4.jsonl")
def load(fs,arm,sk):
    o={}
    for f in fs:
        for l in open(f):
            r=json.loads(l)
            if r["arm"]==arm and f"--skill {sk}" in r["flags"]: o[(r["d"],r["f"],r["s"])]=r
    return o
def pct(a,b): return f"{a}/{b}={a/b:.1%}" if b else "-"
for sk,p in((3,F3),(4,F4)):
    P=load([p],ARM,sk); A=load(["fs3.jsonl"] if sk==3 else ["fs4.jsonl"],"AG",sk)
    print("== skill",sk,len(P),"preset rows",len(A))
    G=C.defaultdict(list)
    for k,r in P.items():
        st=[e for e in r["sc_log"] if e[0]!="assign"]
        G["no strike" if not st else "1st won" if st[0][-1] else "1st lost"].append((k,r,st))
    for g,v in G.items():
        print(g,len(v),"win",pct(sum(r["won"] for _,r,_ in v),len(v)),"preset same boards",pct(sum(A[k]["won"] for k,_,_ in v if k in A),sum(k in A for k,_,_ in v)))
        c=C.Counter(); gap=C.Counter()
        for k,r,st in v:
            f=r.get("fatal") or {}
            if r["won"]: c["won"]+=1; continue
            c[f.get("cause","?")]+=1
            if st and f.get("cause")=="invasion": gap[min(f["year"]-(st[0][0]-1560)-1,6)]+=1
        print("   ends",dict(c)); 
        if gap: print("   invasion: years after 1st strike",sorted(gap.items()))
        if g=="1st won":
            # fiefs over years after the strike (yr row: year, fiefs, ...)
            for n in(1,2,3,5,8):
                x=[y[1] for _,r,st in v for y in r["yr"] if y[0]==st[0][0]+n]
                if x: print("   +%dy alive %d fiefs: "%(n,len(x)),sorted(C.Counter(min(i,6) for i in x).items()))
