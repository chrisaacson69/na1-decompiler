import sys, collections as co
from concurrent.futures import ProcessPoolExecutor
import fleelab
from na1sim import expand as X
O = X.player_war
def one(job):
    led = job[-1]
    def pw(m, src, tgt, men, rice, led_=False, **kw):
        return O(m, src, tgt, men, rice, led=led, **kw)
    X.player_war = lambda m, src, tgt, men, rice, led=False, **kw: O(m, src, tgt, men, rice, led=job[-1], **kw)
    r = fleelab.one(job[:-1])
    X.player_war = O
    return r and r + (led,)
if __name__ == "__main__":
    jobs = [(s, a, b, r, k, True, l) for s in (4, 5) for r in (0.5, 0.7, 1.0) for a, b in fleelab.PAIRS for k in range(5000, 5020) for l in (True, False)]
    with ProcessPoolExecutor(18) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    a = co.defaultdict(list)
    for x in res: a[(x[0], x[1], x[-1])].append(x)
    print("lord CAN flee; skill ratio led?    n  won%  kept/sent  outcomes")
    for k in sorted(a):
        v = a[k]; n = len(v); w = [x for x in v if x[3]]
        print(f"   {k[0]:5} {k[1]:5.1f} {'led' if k[2] else 'unled':6} {n:4} {100*len(w)/n:5.1f}  {sum(x[7] for x in w)/max(1,len(w)):8.2f}  {dict(co.Counter(x[4] for x in v))}")
