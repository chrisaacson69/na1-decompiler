import sys, collections as co
from concurrent.futures import ProcessPoolExecutor
import fleelab, guard
def one(job):
    guard.BLOCK = job[-1]
    r = fleelab.one(job[:-1])
    return r and r + (job[-1],)
if __name__ == "__main__":
    jobs = [(s, a, b, r, k, fl, bl) for s in (4, 5) for r in (0.7, 1.0) for a, b in fleelab.PAIRS for k in range(5000, 5020)
            for fl in (True, False) for bl in (False, True)]
    with ProcessPoolExecutor(18) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    a = co.defaultdict(list)
    for x in res:
        a[(x[0], x[1], x[2], x[-1])].append(x)
    print("skill ratio flee? gunjob     n  won%  our commander killed   outcomes")
    for k in sorted(a):
        v = a[k]; n = len(v)
        print(f"{k[0]:5} {k[1]:5.1f} {str(k[2]):5} {'block' if k[3] else 'fight':6} {n:4} {100*sum(x[3] for x in v)/n:5.1f}  {sum(x[4]=='lost: our commander killed' for x in v):6}   {dict(co.Counter(x[4] for x in v))}")
