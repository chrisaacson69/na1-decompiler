import sys, collections as co
from concurrent.futures import ProcessPoolExecutor
import fleelab, guard
def one(job):
    guard.STEP_AWAY, guard.BLOCK, guard.STRIP_ONLY = job[-1], job[-1], not job[-1]
    r = fleelab.one(job[:-1])
    return r and r + (job[-1],)
if __name__ == "__main__":
    jobs = [(4, a, b, 1.0, k, True, v) for a, b in fleelab.PAIRS for k in range(5000, 5030) for v in (False, True)]
    with ProcessPoolExecutor(18) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    for v in (False, True):
        s = [x for x in res if x[-1] == v]
        print("step-away+block" if v else "old            ", "outcomes", dict(co.Counter(x[4] for x in s)))
        print("   day our commander died:", sorted(co.Counter(x[6] for x in s if x[4] == 'lost: our commander killed').items()))
        print("   day of a win:", sorted(co.Counter(x[6] for x in s if x[3]).items()))
