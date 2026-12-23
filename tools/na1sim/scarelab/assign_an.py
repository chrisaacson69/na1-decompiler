"""assign_an.py FILE: the Assign turns of ready attackers (reads idle_men's rows)."""
import collections as C, json, statistics as st, sys
L=[json.loads(x) for x in open(sys.argv[1])]
for sk in (3,4):
    for a in sorted({r['arm'] for r in L}):
        nxt,off,why,N,war,atk=C.Counter(),[],C.Counter(),0,0,0
        for r in L:
            if r['arm']!=a or r['sk']!=sk: continue
            last={}
            for j,s in enumerate(r['S']):
                war+='P' in s; atk+=len(s['atk'])
                for i,T,m0,m1,arms,men,mt in s.get('asg',[]):
                    N+=1; o=sum(abs(x-y) for x,y in zip(m0,m1))//2; off.append(o)
                    p=last.get(i)
                    why['first seen' if p is None else 'same mix target, only the weapons share moved' if p[1][0]==m1[0] and p[1][2]!=m1[2] else 'other']+=1
                    last[i]=(T,m1,arms,men)
                    fu=[t for t in r['S'][j+1:j+4]]
                    k=next((h for h,t in enumerate(fu,1) if any(x[0]==i for x in t['atk'])),None)
                    if len(fu)==3 or k: nxt['attacked %d season(s) later'%k if k else 'assigned again, no attack in 3' if any(x[0]==i for t in fu for x in t.get('asg',[])) else 'no attack in 3 seasons']+=1
        print(f"skill {sk} {a}: {N} Assigns, {atk} attacks in {war} war seasons | mix off by (points of 100): median {st.median(off)}, <=2: {sum(x<=2 for x in off)/N:.0%}, <=5: {sum(x<=5 for x in off)/N:.0%}, <=10: {sum(x<=10 for x in off)/N:.0%}, <=20: {sum(x<=20 for x in off)/N:.0%}")
        print('   why:',{k:f'{v/N:.0%}' for k,v in why.most_common()}); t=sum(nxt.values()); print('   then:',{k:f'{v/t:.0%}' for k,v in nxt.most_common()})
