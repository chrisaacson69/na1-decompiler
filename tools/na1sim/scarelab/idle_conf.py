"""Confirm IDLE_HIRE=50 on fresh seeds. B is played everywhere; F only where B had a turn it could act on (else the same game)."""
import json,sys,random,os
sys.path[:0]=[str(__import__('pathlib').Path(__file__).resolve().parents[i]) for i in(2,0)]
from concurrent.futures import ProcessPoolExecutor, as_completed
import scdiag; from na1sim import dicerace, policy, reaction, memmap as M
HIT=[0]; _t=policy.train
def train(m,idx,*a):
    if m.r16(m.fief(idx)+M.F_MEN)==0 and not reaction.enemy_neighbours(m,idx): HIT[0]+=1
    return _t(m,idx,*a)
policy.train=train
def go(j):
    k,f,s,d=j; HIT[0]=0; B=f"--recover 1 --skill {k}"
    b=scdiag.run(('B',B,d,f,s)); b['idle']=h=HIT[0]
    r=scdiag.run(('F',B+' @reaction.IDLE_HIRE=50',d,f,s)) if h or j[4:]  or random.Random(str(j)).random()<.04 else dict(b,arm='F',copied=1)
    if not h and not r.get('copied'): r['same']=json.dumps(r['yr'])==json.dumps(b['yr'])
    return k,b,r
if __name__=="__main__":
    J=[(k,f,s,d) for s in range(10200,10220) for d in(0,1) for k in(3,4) for f in dicerace.FIEFS]
    out={k:open(f'ic{k}.jsonl','w') for k in(3,4)}
    with ProcessPoolExecutor(17) as ex:
        for x in as_completed([ex.submit(go,j) for j in J]):
            k,b,r=x.result()
            for y in(b,r): out[k].write(json.dumps(y)+'\n')
    for o in out.values(): o.close()
    for k in(3,4):
        R=[json.loads(l) for l in open(f'ic{k}.jsonl')]
        print('skill',k,'untouched games replayed as a check:',[r['same'] for r in R if 'same' in r].count(True),'of',sum('same' in r for r in R))
