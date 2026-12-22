import json, collections as C
R = {(d["src"], d["tgt"]): d["steps"] for d in json.load(open(__import__("pathlib").Path(__file__).resolve().parents[2] / "scare_routes.json"))}
fs = [r for r in map(json.loads, open("fs2d.jsonl"))]
E = []
for r in fs:
    for i, e in enumerate(r["fs_log"]):
        e["start"] = r["f"]; e["i"] = i; e["gamewon"] = r["won"]; E.append(e)
print("strikes", len(E), "ok", sum(e["ok"] for e in E))
def tab(name, key):
    t = C.defaultdict(lambda: [0, 0])
    for e in E: t[key(e)][0] += 1; t[key(e)][1] += e["ok"]
    print(name, {k: f"{v[1]}/{v[0]}" for k, v in sorted(t.items(), key=lambda x: str(x[0]))})
tab("code", lambda e: (e["b"].get("code"), e["b"].get("ours")))
tab("route", lambda e: R.get((e["start"], e["t"])))
tab("cav/cmd", lambda e: round((e["b"].get("cav") or 0) / max(1, e["b"].get("cmd") or 1), 0))
tab("rice/men30", lambda e: e["b"].get("rice", 0) // max(1, -(-e["sent"] // 30)))
tab("day", lambda e: e["b"].get("day"))
