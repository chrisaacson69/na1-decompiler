import json, sys, collections as co
sys.argv = ["x", "--skill", "4"]
import fleefork
from concurrent.futures import ProcessPoolExecutor
def how(b):
    if b["won"]: return "won: lord fled" if b.get("theirs") else "won: commander killed"
    if not b.get("ours", True): return "lost: our commander killed"
    return f"lost: code {b.get('code')}"
if __name__ == "__main__":
    rows = [json.loads(x) for x in open("ff4.jsonl")]
    sites = [(r["f"], r["s"], r["site"]) for r in rows if r["t"] == "board" and r["site"]]
    jobs = [(f, s, st["site"], st["move"], "flee", k) for f, s, st in sites for k in range(6)]
    with ProcessPoolExecutor(18) as ex:
        res = list(ex.map(fleefork.branch, jobs))
    json.dump(res, open("ff4_inst.json", "w"))
    B = [dict(r["post"]["battle"], won=r["post"]["won"]) for r in res if r["post"] and r["post"].get("battle")]
    print(len(B), "strikes; won", sum(b["won"] for b in B))
    print("outcomes:", dict(co.Counter(how(b) for b in B)))
    print("defence scattered:", dict(co.Counter(b.get("scatter") for b in B)))
    print("defender lord present:", dict(co.Counter(b.get("led_def") for b in B)), "| capital", dict(co.Counter(b["cap"] for b in B)), "| escape fief", dict(co.Counter(b["escape"] for b in B)))
    print("cav > 2 x actual commander:", dict(co.Counter(b.get("cav", 0) > 2 * b.get("cmd", 0) for b in B)))
    for key in (True, False):
        sub = [b for b in B if b.get("scatter") == key]
        print(f"  scattered={key}: n {len(sub)}, won {sum(b['won'] for b in sub)}, outcomes {dict(co.Counter(how(b) for b in sub))}")
    for key in (True, False):
        sub = [b for b in B if b.get("led_def") == key]
        print(f"  lord present={key}: n {len(sub)}, won {sum(b['won'] for b in sub)}")
