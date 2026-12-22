"""dicerace with the player's lord rerolled to a 520 total (a human rerolling hard), no repo edit.
setup.roll_player_daimyo rerolls until sum >= min_total (450 in the sim). Top-level patch: spawned workers get it.
Usage: py -3.14 roll520.py OUT.jsonl [dicerace args...]"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from na1sim import setup
setup.roll_player_daimyo.__defaults__ = (520,)

if __name__ == "__main__":
    from na1sim import dicerace
    dicerace.main()
