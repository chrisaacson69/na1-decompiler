"""many POST.pkl OUT YEARS: resume the boards after a won first scare (hold.py save) under each version of the many-fief scare."""
import sys, json, pickle, time
from multiprocessing import Pool
import hold; from hold import scare
ARMS = {"one": (1, 0, 0), "any": (0, 0, 0), "any+wait": (0, 1, 0), "any+line": (0, 0, 1)}
def run(a):
    arm, rest = a[0], a[1:]
    scare.MAX_FIEFS, scare.WAIT_MANY, scare.KEEP_LINE = ARMS[arm]
    try: r = hold.cont(("base",) + rest)
    finally: scare.MAX_FIEFS, scare.WAIT_MANY, scare.KEEP_LINE = 1, 0, 0
    r["arm"] = "base" if arm == "one" else arm; r["sc"] = [e for e in scare.LOG if e[0] != "assign"]; r["as"] = len(scare.LOG) - len(r["sc"]); return r
if __name__ == "__main__":
    t0 = time.time(); B = pickle.load(open(sys.argv[1], "rb")); J = [(a, 0, int(sys.argv[3]), b) for b in B for a in ARMS]
    with Pool(18) as p, open(sys.argv[2], "w") as o:
        for r in p.imap_unordered(run, J, chunksize=4): o.write(json.dumps(r) + "\n")
    print(len(J), "runs", round(time.time() - t0), "s")
