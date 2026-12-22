import json, collections as C
R = {(d["src"], d["tgt"]): d["steps"] for d in json.load(open(__import__("pathlib").Path(__file__).resolve().parents[2] / "scare_routes.json"))}
for sk, new, src in ((2, "fs2r", "fs2"), (4, "fs4r", "fs4")):
    fs = {(r["d"], r["f"], r["s"]): r for r in map(json.loads, open(new + ".jsonl"))}
    ag = {(r["d"], r["f"], r["s"]): r for r in map(json.loads, open(src + ".jsonl")) if r["arm"] == "AG"}
    print(f"== skill {sk}: FS {sum(r['won'] for r in fs.values())} AG {sum(ag[k]['won'] for k in fs)}")
    b = C.defaultdict(lambda: [0, 0, 0, 0])   # boards, delta wins, strikes ok, first strikes
    sb = C.defaultdict(lambda: [0, 0, 0, 0])
    for k, r in fs.items():
        if not r["fs_log"]: continue
        e = r["fs_log"][0]; rc = e["reach"]
        ratio = None if rc["min"] is None else rc["min"] / max(1, rc["men"])
        key = "none" if ratio is None else ("<1" if ratio < 1 else "1-1.5" if ratio < 1.5 else "1.5-2" if ratio < 2 else "2-3" if ratio < 3 else "3+")
        d = r["won"] - ag[k]["won"]
        for t, kk in ((b, key), (sb, ("safe" if e["men"] - e["sent"] >= e["need"] else "unsafe", R.get((r["f"], e["t"]))))):
            t[kk][0] += 1; t[kk][1] += d; t[kk][2] += e["ok"]
    for name, t in (("reach (cheapest preset attack / men)", b), ("home safe after send, route steps", sb)):
        print(" ", name)
        for kk, v in sorted(t.items(), key=lambda x: str(x[0])):
            print(f"    {str(kk):22} boards {v[0]:4}  wins {v[1]:+4}  first strike ok {v[2]/v[0]:.2f}")
