"""Run switchfork / earlyfork at skill 4 without editing the repo: sitefork.FLAGS is the forks' player
(skill 3 there). Top-level patch so spawned workers (Windows) get it too.
Usage (any cwd): py -3.14 fork4.py switchfork|earlyfork OUT.jsonl [tool args...]"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from na1sim import sitefork as SFK
SFK.FLAGS = ["--skill", "4", "--preset", "best", "--recover", "1"]

if __name__ == "__main__":
    import importlib
    tool = sys.argv.pop(1)
    mod = importlib.import_module(f"na1sim.{tool}")
    sys.argv[0] = tool
    mod.main()
