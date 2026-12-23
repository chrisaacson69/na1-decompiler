"""Wasted turns by fiefs held and steps from the front (waste)."""
import pickle,json,sys,re
from collections import Counter,defaultdict
G=pickle.load(open(sys.argv[1] if len(sys.argv)>1 else 'waste.pkl','rb')); NB={int(k):v for k,v in json.load(open('view/index.json'))['neighbors'].items()}
band=lambda n:'2-4' if n<5 else '5-8' if n<9 else '9+' if n<17 else None
T=defaultdict(Counter)
for k,f,s,d,won,c,S,end in G:
    for y,q,b,t in S:
        if not b: continue
        me=next((b[i][0] for i in t if b[i]),None); mine={i for i,x in enumerate(b) if x and x[0]==me}; n=band(len(mine)) if len(mine)>1 else None
        if not n: continue
        front={i for i in mine if any(j not in mine and b[j] for j in NB[i])}
        D={i:0 for i in front}; Q=list(front)
        for i in Q:
            for j in NB[i]:
                if j in mine and j not in D: D[j]=D[i]+1; Q.append(j)
        X=T[k,n]; X['seasons']+=1
        X['gold']+=sum(b[i][2] for i in mine); X['cap']+=sum(b[i][8] for i in mine); X['men']+=sum(b[i][1] for i in mine)
        X['frontgold']+=sum(b[i][2] for i in front); X['frontcap']+=sum(b[i][8] for i in front)
        for i,(bf,cmd) in t.items():
            X['turns']+=1; dd=min(D.get(i,9),2); X['t%d'%dd]+=1
            last=cmd.split('; ')[-1]
            dead=last.endswith('(refused)') or cmd=='nothing'
            if dead:
                X['dead']+=1; X['dead%d'%dd]+=1; X['deadS%d'%q]+=1
                if 'send' in cmd: X['dead_send']+=1
                rate=10
                if bf[1]>=300: X['dead_rich']+=1; X['dead_gold']+=bf[1]; X['dead_rich%d'%dd]+=1
                if bf[0]==0 and bf[1]>=300: X['dead_rich_nomen']+=1
                room=[j for j in front if b[j][8]-b[j][2]>=300]
                if bf[1]>=300 and room: X['dead_rich_otherfrontroom']+=1
                if bf[1]>=300 and any(b[j][8]-b[j][2]>=300 for j in mine if j!=i): X['dead_rich_anyroom']+=1
for x in sorted(T):
    X=T[x]; p=lambda a,b='turns':f"{100*X[a]/max(1,X[b]):.0f}%"
    print(x,'seasons',X['seasons'],'turns',X['turns'],'| wasted',p('dead'),'front',f"{100*X['dead0']/max(1,X['t0']):.0f}%",'1 back',f"{100*X['dead1']/max(1,X['t1']):.0f}%",'2+',f"{100*X['dead2']/max(1,X['t2']):.0f}%",'| of them 300+ gold',p('dead_rich','dead'),'after refused send',p('dead_send','dead'),'no men',p('dead_rich_nomen','dead'),'a front fief had room',p('dead_rich_otherfrontroom','dead_rich'),
     '| by season Sp/Su/Fa/Wi',[X['deadS%d'%i] for i in range(4)],'gold on them/season',round(X['dead_gold']/X['seasons']),'| treasury full',p('gold','cap'),'front',p('frontgold','frontcap'),'gold/season',round(X['gold']/X['seasons']),'men',round(X['men']/X['seasons']))
