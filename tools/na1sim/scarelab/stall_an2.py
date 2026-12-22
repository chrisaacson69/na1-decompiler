"""Read stall2.jsonl: what blocks each two-fief war season."""
import json,collections as C,statistics as st
R=[json.loads(l) for l in open("stall2.jsonl")]
med=lambda v:round(st.median(v),2) if v else None
S=[r for r in R if not r["won"] and r["fatal"] and r["fatal"]["cause"]=="lord died"]; W=[r for r in R if r["won"]]
for nm,G in (("STALLED",S),("WON",W)):
    print("==",nm,len(G))
    # plateau: years held at 1-2 fiefs after the scare, first year with 3+/5+
    for k in (3,5,8):
        v=[next((e["y"]-r["log"][0]["y"] for e in r["log"] if e["n"]>=k),None) for r in G]; q=[x for x in v if x is not None]
        print(f"  reaches {k}+ fiefs: {len(q)}/{len(G)}, median {med(q)} y after the scare")
    print("  lord dies / unifies, years after scare",med([r["log"][-1]["y"]-r["log"][0]["y"] for r in G]))
    E=[(r,e) for r in G for e in r["log"] if e["q"]!=1 and e["n"]==2 and e["t"]]
    c=C.Counter(); short=[]; sc=C.Counter(); pool=C.Counter(); keepfrac=[]
    for r,e in E:
        own={t[2]:t[8] for t in e["t"]}; men={f[0]:f[1] for f in e["f"]}; gold={f[0]:f[3] for f in e["f"]}
        st8=dict(zip([f[0] for f in e["f"]],e["ge"]))
        # each target: attacker keeps own_need at home
        full=[t for t in e["t"] if t[5]-t[8]>=t[0]]; can=[t for t in e["t"] if t[5]>=t[0]]
        spare=sum(men.values())-sum(own.get(i,0) for i in men); cheapest=min(t[0] for t in e["t"])
        keepfrac.append(sum(own.get(i,0) for i in men)/max(1,sum(men.values())))
        if full:
            g=[t for t in full if t[7]>=t[0]]
            lab="could attack and keep home's line" + (" but gold short" if not g else " but a fief is not SAFE" if any(s!="SAFE" for s in e["ge"]) else " (all SAFE)")
        elif can: lab="enough men, but home would drop under its line"
        elif spare>=cheapest: lab="neither fief alone, both pooled could"
        else: lab="not enough men even pooled"
        c[lab]+=1
        x=[z for z in e["sct"]]
        if x:
            ok=[z for z in x if men[z[0]]-z[2]>=own.get(z[0],0)]
            sc["scare target, home line kept" if ok else "scare target, home line broken"]+=1
        else: sc["no scare target"]+=1
    n=len(E); print("  two-fief war seasons",n); 
    for k,v in c.most_common(): print(f"     {v/n:5.1%} {k}")
    for k,v in sc.most_common(): print(f"     {v/n:5.1%} {k}")
    print("  home line as share of all our men, median",med(keepfrac), " games with a kept-home scare chance at 2 fiefs",len({id(r) for r,e in E for z in e["sct"] if {f[0]:f[1] for f in e["f"]}[z[0]]-z[2]>={t[2]:t[8] for t in e["t"]}.get(z[0],0)}))
    # growth per year of men total between +1 and +12, enemies' too
    gr=[];eg=[];ec=[]
    for r in G:
        d={e["y"]-r["log"][0]["y"]:e for e in r["log"] if e["q"]==3}
        if 1 in d and 12 in d and d[1]["emen"] and d[12]["emen"]:
            f=lambda e:sum(x[1] for x in e["f"]); 
            if f(d[1]): gr.append((f(d[12])/f(d[1]))**(1/11)-1); eg.append((st.mean(d[12]["emen"])/st.mean(d[1]["emen"]))**(1/11)-1)
    print("  yearly growth +1..+12: our men",med(gr),"enemy men per fief",med(eg))
    q=[e for r in G for e in r["log"] if e["q"]==3 and e["n"]==2]
    f=[x for e in q for x in e["f"]]; print("  town/header",med([x[5]/x[2] for x in f]),"output/header",med([x[6]/x[2] for x in f]),"wealth/header",med([x[7]/x[2] for x in f]),"hire rate",med([x[8] for x in f]))
