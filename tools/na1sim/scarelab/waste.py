"""Interior/border turns that end refused, by fiefs held: how much gold sat there, how far from the front, was a striker short, who had room."""
import json,sys,random
sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parents[2]))
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
def go(j):
    k,f,s,d=j
    from na1sim import trace, dicerace, expand as X, memmap as M, reaction
    trace._cheapest=lambda *a,**q:None; trace._blockers=lambda *a:{}
    S=[]; un=trace.install(S,pricing=False)
    try: r=dicerace.run(('x',f'--recover 1 --skill {k}',d,f,s))
    finally: un()
    return k,f,s,d,r['won'],(r['fatal'] or {}).get('cause'),[(q['y'],q['s'],q['board'],{i:(t['before'],t['cmd']) for i,t in q['turns'].items()}) for q in S],r['yr'][-1][0] if r['yr'] else 0
if __name__=="__main__":
    rng=random.Random(3); J=[]
    for k,n in((3,20),(4,12)):
        R=[r for r in map(json.loads,open(f'hr{k}.jsonl')) if r['arm']=='C' and max([y[1] for y in r['yr']] or [0])>=5]
        J+=[(k,r['f'],r['s'],r['d']) for r in rng.sample(R,n)]
    with ProcessPoolExecutor(17) as ex: G=list(ex.map(go,J))
    import pickle; pickle.dump(G,open('waste.pkl','wb')); print(len(G),[g[4] for g in G])
