import sys, collections as co
from concurrent.futures import ProcessPoolExecutor
import fleelab, guard
def one(job):
    guard.STEP_AWAY, guard.BLOCK = job[-2], job[-1]; guard.STRIP_ONLY = not job[-2]
    r = fleelab.one(job[:-2])
    return r and r + (job[-2], job[-1])
if __name__ == "__main__":
    jobs = [(s, a, b, r, k, True, st, bl) for s in (4, 5) for r in (0.85, 1.0) for a, b in fleelab.PAIRS
            for k in range(5000, 5030) for st in (False, True) for bl in (False, True)]
    with ProcessPoolExecutor(12) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    a = co.defaultdict(list)
    for x in res: a[(x[0], x[1], x[-2], x[-1])].append(x)
    print("lord can flee; 240 battles a cell: won%  (our commander killed%)")
    print("skill ratio   old hide+fight   old hide+block   step-away+fight   step-away+block   [step-away arms move off the strip]")
    for s in (4, 5):
        for r in (0.85, 1.0):
            cells = []
            for st, bl in ((False, False), (False, True), (True, False), (True, True)):
                v = a[(s, r, st, bl)]; n = len(v)
                cells.append(f"{100*sum(x[3] for x in v)/n:5.1f}% ({100*sum(x[4]=='lost: our commander killed' for x in v)/n:4.1f}%)")
            print(f"{s:5} {r:5.2f}   " + "   ".join(f"{c:>15}" for c in cells))
