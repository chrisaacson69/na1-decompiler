"""same boards: today's force against up to 2x, 3x his garrison (what home can send, gold given); net men = ours + his at T, less what we sent"""
import sys,pickle,random,statistics as st
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from multiprocessing import Pool
import odds as O
from na1sim import memmap as M
def go(a):
    r,mode,K=a; m=pickle.loads(r["blob"]); ours=m.r16(m.fief(r["idx"])+M.F_MEN)-1
    r=dict(r); n=r["men"] if mode=="rule" else min(ours,int(mode*r["D"])); 
    if mode!="rule" and n<(1.7 if mode==2 else 2.6)*r["D"]: return None
    r["men"]=n; z=O.fight((r,K,[])); B=z["B"]
    return (r["sk"],r["steps"],r["idx"],r["t"],r["f"],r["s"]),mode,sum(b[0] for b in B)/K,sum((b[1]-n) if b[0] else -n for b in B)/K/r["D"]
if __name__=="__main__":
    R=pickle.load(open("odds.pkl","rb")); J=[(r,md,32) for r in R if r["steps"]<=6 for md in ("rule",2,3)]
    with Pool(6) as p: Z=[z for z in p.map(go,J) if z]
    D={}
    for k,md,p_,n in Z: D.setdefault(k,{})[md]=(p_,n)
    for md in (2,3):
        for lo,hi in ((1,1),(2,2),(3,6)):
            g=[d for k,d in D.items() if md in d and lo<=k[1]<=hi]
            if g: print(f"{md}x, steps {lo}-{hi}: boards {len(g):3} | rule: odds {st.mean(d['rule'][0] for d in g):.0%} net men {st.mean(d['rule'][1] for d in g):+.2f} of his garrison | {md}x: odds {st.mean(d[md][0] for d in g):.0%} net {st.mean(d[md][1] for d in g):+.2f}")
