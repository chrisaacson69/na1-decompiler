"""sites OUT.pkl: the board at the first strike of every d=0 game that struck (p3/p4.jsonl), pickled for battle labs."""
import sys, json, pickle, copy
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
scare.MAX_FIEFS = 1           # the rule the replayed games were raced under (any number since ledger #161's last race)
class Stop(BaseException): pass
OUT = []
def grab(m, idx, rng, t, men):
    OUT.append(pickle.dumps((m, idx, t, men))); raise Stop
def run(t):
    OUT.clear(); scare.strike = grab
    try: dicerace.run(t)
    except Stop: pass
    return (int(t[1].split("--skill ")[1][0]), t[3], t[4], OUT[0] if OUT else None)
if __name__ == "__main__":
    jobs = []
    for f in ("p3.jsonl", "p4.jsonl"):
        for l in open(f):
            r = json.loads(l)
            if r["arm"] == "P" and r["d"] == 0 and any(e[0] != "assign" for e in r["sc_log"]):
                jobs.append((r["arm"], r["flags"], 0, r["f"], r["s"]))
    with Pool(18) as p: R = p.map(run, jobs, chunksize=2)
    pickle.dump(R, open(sys.argv[1], "wb")); print(len(jobs), sum(r[3] is not None for r in R))
