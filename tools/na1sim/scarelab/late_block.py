"""Late stalls (9+ fiefs): each war season, the best target and what is missing. Old-age losses beside wins."""
import json,sys,random,pickle
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parents[2]))
from concurrent.futures import ProcessPoolExecutor
def go(j):
    k,f,s,d,won=j
    from na1sim import trace, dicerace, expand as X, memmap as M, walls
    S=[]; o=X.expand_policy; cur=[None]
    def pol(m,idx,rng):
        key=(m.r16(M.CURRENT_GAME_YEAR),m.season); me=m.fief_owner(idx); own=X.owned(m,me)
        if cur[0]!=key:
            cur[0]=key
            if 9<=len(own)<17 and m.season!=1:
                p=walls.probe(m,me); g=lambda i,a:m.r16(m.fief(i)+a)
                n=m.r16(M.SCENARIO_FIEF_COUNT)
                S.append(dict(key=key,n=len(own),r=p['r'],rate=m.r16(M.GOLD_MEN_HIRE_RATE)/10,L0=len(X.LOG),men={i:g(i,M.F_MEN) for i in own},gold={i:g(i,M.F_GOLD) for i in own},need={i:X.own_need(m,i) for i in own},hdr={i:g(i,M.F_HEADER) for i in own},state={i:X.fief_state(m,i) for i in own},
                    foes=sorted(g(i,M.F_MEN) for i in range(n) if i not in own and m.province_ai_state(i)!=M.EMPTY),pairs=[(q['S'],q['T'],q['w'],q.get('mirr'),q['line'],q['win'],q['send'],q['keep'],q['menS'],q['menT']) for q in p['pairs']]))
        n0=len(X.LOG); r=o(m,idx,rng)
        if S and S[-1]['key']==key: S[-1]['atk']=S[-1].get('atk',0)+len(X.LOG)-n0
        return r
    X.expand_policy=pol
    try: dicerace.run(('x',f'--recover 1 --skill {k}',d,f,s))
    finally: X.expand_policy=o
    return k,won,S
if __name__=="__main__":
    rng=random.Random(1); J=[]
    for k in(3,4):
        R=[r for r in map(json.loads,open(f'ic{k}.jsonl')) if r['arm']=='B']
        L=[r for r in R if not r['won'] and (r['fatal'] or {}).get('cause')=='lord died' and sum(y[1]>=9 for y in r['yr'])>=5]; W=[r for r in R if r['won']]
        print(k,'late stalls',len(L))
        J+=[(k,r['f'],r['s'],r['d'],r['won']) for r in rng.sample(L,min(17,len(L)))+rng.sample(W,8)]
    with ProcessPoolExecutor(17) as ex: G=list(ex.map(go,J))
    pickle.dump(G,open('block9.pkl','wb'))
