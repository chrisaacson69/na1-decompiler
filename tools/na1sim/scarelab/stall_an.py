"""Read stall2.jsonl (stall.py): fiefs, men, gold and need by years after the first scare, stalled games against won ones."""
import json,collections as C,statistics as st
R=[json.loads(l) for l in open("stall2.jsonl")]
med=lambda v:round(st.median(v),2) if v else None
for nm,G in (("STALLED (died of age)",[r for r in R if not r["won"] and r["fatal"] and r["fatal"]["cause"]=="lord died"]),("WON",[r for r in R if r["won"]])):
    print("==",nm,len(G)); 
    print(" peak fiefs",sorted(C.Counter(min(8,max(e["n"] for e in r["log"])) for r in G).items())," first scare year",med([r["log"][0]["y"]-1560 for r in G])," lord's age then",med([r["log"][0]["age"] for r in G]))
    print(" back to 1 fief within 2 y of the scare",sum(any(e["n"]==1 and e["y"]<=r["log"][0]["y"]+2 for e in r["log"][1:]) for r in G),"/",len(G))
    for a in (0,1,2,3,5,8,12,16,20,25):
        E=[]
        for r in G:
            y0=r["log"][0]["y"]; x=[e for e in r["log"] if e["y"]==y0+a and e["q"]==3]
            if x: E.append(x[0])
        if len(E)<3: continue
        best=[]; 
        for e in E:
            if e["t"]:
                b=min(e["t"],key=lambda t:t[0]/max(1,min(t[5],t[7]))); best.append(b)
        tot=[sum(f[1] for f in e["f"]) for e in E]
        print(f"  +{a:2}y n {len(E)} fiefs {med([e['n'] for e in E])} our men {med(tot)} per fief {med([t/e['n'] for t,e in zip(tot,E)])} gold/fief {med([sum(f[3] for f in e['f'])/e['n'] for e in E])} | enemy men/fief {med([st.mean(e['emen']) for e in E if e['emen']])} | need/men there {med([b[0]/max(1,b[5]) for b in best])} need/gold {med([b[0]/max(1,b[7]) for b in best])} need/header {med([b[0]/max(1,b[6]) for b in best])} | all SAFE {sum(all(s=='SAFE' for s in e['gate']) for e in E)/len(E):.0%} scare open {sum(bool(e['sct']) for e in E)/len(E):.0%}")
    W=[e for r in G for e in r["log"] if e["q"]!=1]
    c=C.Counter()
    for e in W:
        safe=all(s=="SAFE" for s in e["ge"])
        k=[t for t in e["t"]]; ok=[t for t in k if t[5]>=t[0] and t[7]>=t[0]]; keep=[t for t in ok if t[5]-t[0]>=0 ]
        lab=("SAFE" if safe else "not safe")+", "+("force on hand" if ok else "men ok, gold short" if any(t[5]>=t[0] for t in k) else "men short")
        c[("1 fief" if e["n"]==1 else "2+",lab)]+=1
    for k,v in sorted(c.items(),key=lambda x:(x[0][0],-x[1])): print("   war seasons",k,f"{v/sum(z for q,z in c.items() if q[0]==k[0]):.0%}")
    m2=[e for e in W if e["n"]>=2]; print("   2+ fief war seasons with a scare target from some fief",f"{sum(bool(e['sct']) for e in m2)/max(1,len(m2)):.0%}","; games with one at some point",sum(any(e['sct'] and e['n']>=2 for e in r['log']) for r in G))
    print("   attacks after the scare: conquests won",sum(c[5] for r in G for c in r["conq"]),"lost",sum(not c[5] for r in G for c in r["conq"]),"| games with none",sum(not r["conq"] for r in G))
