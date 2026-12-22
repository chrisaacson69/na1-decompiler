import json, sys
sys.argv = ["x", "--skill", "4"]
import fleefork
from concurrent.futures import ProcessPoolExecutor
if __name__ == "__main__":
    rows = [json.loads(x) for x in open("ff4b.jsonl")]
    sites = [(r["f"], r["s"], r["site"]) for r in rows if r["t"] == "board" and r["site"]]
    jobs = [(f, s, st["site"], st["move"], "flee", 0) for f, s, st in sites]
    with ProcessPoolExecutor(18) as ex:
        res = list(ex.map(fleefork.branch, jobs))
    for r in res:
        a, b = r["post"]["assign"], r["post"]["battle"]
        print(r["f"], r["s"], "assign", a, "| sent", b["sent"], "cav", b.get("cav"), "cmd", b.get("cmd"))
