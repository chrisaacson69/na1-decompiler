"""Why the late empire does not attack: the causes, and our men and gold beside theirs (late_block)."""
import pickle,statistics as st
from collections import Counter
G=pickle.load(open('block9.pkl','rb')); med=lambda v:round(st.median(v),2) if v else None
for k in(3,4):
  for won in(False,True):
    Q=[q for kk,w,S in G if kk==k and w==won for q in S]
    idle=[q for q in Q if not q.get('atk')]
    c=Counter(); sp=[];ln=[];hi=[];tot=[];un=Counter();mg=[]
    for q in idle:
        P=[p for p in q['pairs'] if p[3] is not None]
        if not P: c['no target priced']+=1; continue
        good=[p for p in P if p[3]>q['r']]
        spare=sum(max(0,q['men'][i]-q['need'][i]) for i in q['men'])
        b=max(P,key=lambda p:p[3]) ; cheap=min(P,key=lambda p:p[4]-p[8])
        short=b[4]-b[8]; oth=spare-max(0,q['men'][b[0]]-q['need'][b[0]])
        sp.append(spare);ln.append(b[4]);hi.append(max(q['men'].values()));tot.append(sum(q['men'].values()));mg.append(b[3]-q['r'])
        uns=[i for i,s in q['state'].items() if s!='SAFE']
        un[bool(uns)]+=1
        if not good: c['price: growth pays more']+=1
        elif short<=0: c['at the line, no strike'+(' (unsafe fief)' if uns else '')]+=1
        elif b[4]>q['hdr'][b[0]]: c['line over the cap']+=1
        elif oth>=short: c['short, spare men elsewhere cover it']+=1
        elif oth+sum(max(0,x-20) for x in q['gold'].values())/q['rate']>=short: c['short, but our gold would hire it']+=1
        else: c['short, out of reach']+=1
    n=len(idle)
    print(f"\nskill {k} {'won' if won else 'OLD AGE'}: {len(Q)} war seasons at 9+, attack in {1-n/max(1,len(Q)):.0%}; no-attack causes:",[(a,f'{b/n:.0%}') for a,b in c.most_common()])
    print('  median: spare men in empire',med(sp),'total men',med(tot),'biggest army',med(hi),'best line',med(ln),'mirr-r',med(mg),'| gold',med([sum(q['gold'].values()) for q in idle]),'r',med([q['r'] for q in idle]),'hire',med([q['rate'] for q in idle]),'| enemy fiefs',med([len(q['foes']) for q in idle]),'their men',med([sum(q['foes']) for q in idle]),'biggest',med([max(q['foes'] or [0]) for q in idle]))
