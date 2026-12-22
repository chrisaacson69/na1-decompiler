import sys, collections as co
from concurrent.futures import ProcessPoolExecutor
import fleelab
if __name__ == "__main__":
    jobs = [(s, a, b, r, k, True) for s in (1, 2, 3, 4, 5) for r in (0.5, 0.7, 0.85, 1.0) for a, b in fleelab.PAIRS for k in range(5000, 5020)]
    with ProcessPoolExecutor(8) as ex:
        res = [x for x in ex.map(fleelab.one, jobs, chunksize=8) if x]
    a = co.defaultdict(list)
    for x in res: a[(x[0], x[1])].append(x)
    print("lord can flee; won% by skill (rows) and ratio (cols); scattered% in brackets")
    rs = (0.5, 0.7, 0.85, 1.0)
    print("skill " + "  ".join(f"{r:>12}" for r in rs))
    for s in (1, 2, 3, 4, 5):
        print(f"{s:5} " + "  ".join(f"{100*sum(x[3] for x in a[(s,r)])/len(a[(s,r)]):5.0f}% ({100*sum(bool(x[5]) for x in a[(s,r)])/len(a[(s,r)]):3.0f}%)" for r in rs))
