"""Read lab.jsonl and census.jsonl (splitlab.py): wins by our split, and the enemy splits seen."""
import json,collections as C
R=[json.loads(l) for l in open("lab.jsonl")]
for sk in(3,4):
    S=[(r,x) for r in R if r["skill"]==sk for x in r["out"]]
    print("skill",sk,"sites",len(S),"enemy leader %",sorted(C.Counter(x["esplit"][0] for _,x in S).items()))
    base={}
    for v in S[0][1]["res"]:
        F=[b for _,x in S for b in x["res"][v]]; n=len(F); L=[b for b in F if not b["won"]]
        bs=C.defaultdict(list)
        for r,x in S: bs[(r["f"],r["s"])].append(sum(b["won"] for b in x["res"][v])/len(x["res"][v]))
        bs={k:sum(q)/len(q) for k,q in bs.items()}
        base.setdefault("b",bs); d=[bs[k]-base["b"][k] for k in bs]; mu=sum(d)/len(d); se=(sum((q-mu)**2 for q in d)/len(d)/max(1,len(d)-1))**.5
        print(f"  {v:8} won {sum(b['won'] for b in F)/n:.1%} of {n}; vs 3/95 {mu:+.1%} se {se:.1%} | losses: our leader dead {sum(not b.get('us') for b in L)/n:.1%}, he lives {sum(bool(b.get('us')) for b in L)/n:.1%}; cav too small at end {sum(b.get('cavp',0)<=2*b.get('cmdp',0) for b in L)/n:.1%}; enemy leader grew {sum(b.get('cmdp',0)>b.get('cmd0',0) for b in F)/n:.1%} (win {sum(b['won'] for b in F if b.get('cmdp',0)>b.get('cmd0',0))/max(1,sum(b.get('cmdp',0)>b.get('cmd0',0) for b in F)):.0%}); scatter {sum(bool(b.get('scatter')) for b in F)/n:.0%}")
Q=[json.loads(l) for l in open("census.jsonl")]
for sk in(3,4):
    G=[r for r in Q if r["skill"]==sk]; o=[x for r in G for x in r["out"]]
    print("census skill",sk,"games",len(G),"saw a 1-step fleeable capital",sum(bool(r["out"]) for r in G),"target-seasons",len(o))
    b=lambda p:"<=20" if p<=20 else "21-35" if p<=35 else "36-49" if p<50 else ">=50"
    print("  leader % by target-season",C.Counter(b(x[2]) for x in o)); print("  by year",{y:dict(C.Counter(b(x[2]) for x in o if x[0]==y)) for y in range(1560,1568)})
    print("  games: any <=35%",sum(any(x[2]<=35 for x in r["out"]) for r in G),"only heavy",sum(bool(r["out"]) and all(x[2]>35 for x in r["out"]) for r in G))
    ok=[x for x in o if x[2]<=35]; print("  soft targets: men short",sum(x[4]-1<int(.85*x[3]) for x in ok),"else gold short",sum(x[4]-1>=int(.85*x[3])>x[5]-30 for x in ok),"of",len(ok))
