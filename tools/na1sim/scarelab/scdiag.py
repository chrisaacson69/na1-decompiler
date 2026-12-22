"""dicerace with scare.LOG attached to each row (sc_log). Usage as dicerace."""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare
_o = dicerace.run
def run(t):
    scare.LOG.clear()
    row = _o(t)
    row["sc_log"] = [list(e) for e in scare.LOG]
    return row
dicerace.run = run
if __name__ == "__main__":
    dicerace.main()
