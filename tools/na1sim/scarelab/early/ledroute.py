import json, sys, collections as co
from concurrent.futures import ProcessPoolExecutor
import routelab
from na1sim import expand as X
O = X.player_war
def one(job):
    led = job[-1]
    X.player_war = lambda m, s, t, men, rice, l=False, **kw: O(m, s, t, men, rice, led, **kw)
    r = routelab.one(job[:-1])
    X.player_war = O
    return r and (job[0], led) + r
if __name__ == "__main__":
    routes = [r for r in json.load(open(__import__("pathlib").Path(__file__).resolve().parents[2] / "scare_routes.json")) if r["steps"] <= 2]
    jobs = [(sk, r["src"], r["tgt"], 0.85, k, 4, led) for sk in (4, 5) for r in routes for k in range(5000, 5020) for led in (False, True)]
    with ProcessPoolExecutor(18) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    a = co.defaultdict(list)
    for x in res: a[(x[0], x[1])].append(x)
    print(f"{len(routes)} routes of 1-2 steps, 0.85x, lord can flee, 4 days rice, step-away+block:")
    print("skill  led?     n    won   our commander killed (= game over if led)   other loss")
    for k in sorted(a):
        v = a[k]; n = len(v)
        won = sum(x[5] for x in v); dead = sum((not x[5]) and (not x[7]) for x in v)
        print(f"{k[0]:5}  {'led' if k[1] else 'unled':6} {n:4}  {100*won/n:5.1f}%  {100*dead/n:5.1f}%{'':36}{100*(n-won-dead)/n:5.1f}%")
