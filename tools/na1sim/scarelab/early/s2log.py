import json, collections as C
ag = {(r["d"], r["f"], r["s"]): r for r in map(json.loads, open("fs2.jsonl")) if r["arm"] == "AG"}
fs = {(r["d"], r["f"], r["s"]): r for r in map(json.loads, open("fs2d.jsonl"))}
def summ(name, keys):
    first = [fs[k]["fs_log"][0] for k in keys if fs[k]["fs_log"]]
    n = len(first)
    if not n: return
    ok = sum(e["ok"] for e in first)
    sc = sum(bool(e["b"].get("scatter")) for e in first)
    avg = lambda f: sum(f(e) for e in first) / n
    print(f"{name:14} n={n} won {ok/n:.2f} scatter {sc/n:.2f} year {avg(lambda e:e['y']-1559):.1f} "
          f"sent/men {avg(lambda e:e['sent']/max(1,e['men'])):.2f} home after {avg(lambda e:e['home']):.0f} "
          f"need {avg(lambda e:e['need']):.0f} men before {avg(lambda e:e['men']):.0f} tleft {avg(lambda e:e['tleft']):.0f}")
    print("   codes", C.Counter((e["b"].get("code"), e["b"].get("ours"), e["b"].get("theirs")) for e in first).most_common(6))
K = list(fs)
flip = [k for k in K if ag[k]["won"] and not fs[k]["won"]]
gain = [k for k in K if not ag[k]["won"] and fs[k]["won"]]
both = [k for k in K if ag[k]["won"] and fs[k]["won"]]
summ("flip", flip); summ("gain", gain); summ("both won", both)
# flipped: how long after the strike is the fatal invasion, and did we hold 2 fiefs
d = C.Counter()
for k in flip:
    L = fs[k]["fs_log"]; fa = fs[k]["fatal"]
    if L: d[(L[-1]["ok"], fa["year"] - (L[-1]["y"] - 1559))] += 1
print("flip: last strike ok, years to death", sorted(d.items()))
