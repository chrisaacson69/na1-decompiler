import json, sys, collections as C
rows = [json.loads(l) for l in open(sys.argv[1])]
by = C.defaultdict(dict)
for r in rows: by[(r["d"], r["f"], r["s"])][r["arm"]] = r
flip = [(k, v) for k, v in by.items() if v["AG"]["won"] and not v["FS"]["won"]]
gain = [(k, v) for k, v in by.items() if not v["AG"]["won"] and v["FS"]["won"]]
print("AG won FS lost", len(flip), " FS won AG lost", len(gain))
cnt = C.Counter(); fired = C.Counter()
for k, v in flip:
    fa = v["FS"]["fatal"] or {}
    cnt[(fa.get("cause"), fa.get("year"))] += 1
    fired[v["FS"]["fs_fired"]] += 1
print("flip cause/year", sorted(cnt.items(), key=lambda x: -x[1])[:20])
print("flip fs_fired", sorted(fired.items()))
allf = C.Counter(v["FS"]["fs_fired"] > 0 for v in by.values())
print("games fired", allf)
for won in (True, False):
    sub = [v for v in by.values() if v["FS"]["fs_fired"] > 0]
print("fired games: AG won", sum(v["AG"]["won"] for v in sub), "FS won", sum(v["FS"]["won"] for v in sub), "of", len(sub))
nf = [v for v in by.values() if v["FS"]["fs_fired"] == 0]
print("unfired games: AG won", sum(v["AG"]["won"] for v in nf), "FS won", sum(v["FS"]["won"] for v in nf), "of", len(nf))
print("sample yr", json.dumps(flip[0][1]["FS"]["yr"])[:600])
