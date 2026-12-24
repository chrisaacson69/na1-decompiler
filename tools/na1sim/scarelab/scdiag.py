"""dicerace with scare.LOG (sc_log) and expand.CONQ (conq: every attack that was not a scare) attached to each row. Usage as dicerace."""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, expand, scare
_o = dicerace.run
def run(t):
    scare.LOG.clear()
    del expand.CONQ[:]
    row = _o(t)
    row["sc_log"] = [list(e) for e in scare.LOG]
    row["conq"] = [list(e[:6]) for e in expand.CONQ]
    return row
dicerace.run = run
if __name__ == "__main__":
    dicerace.main()
