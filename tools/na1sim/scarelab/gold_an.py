"""gold_an.py (in traces/scare, reads gt.jsonl, mw.pkl): the base game's purses: which turns leave the gold unspent, and when the cap takes it (#165)."""
import collections as C, json, pickle
Z = pickle.load(open("mw.pkl", "rb"))
G = [r for r in map(json.loads, open("gt.jsonl")) if r["p"] and r["arm"] == "base"]
for sk in (3, 4):
    for nm, bs in (("under 50%", (0, 1, 2)), ("over 50%", (3, 4))):
        left, n, cut, saw, spent = C.Counter(), C.Counter(), C.Counter(), 0, 0
        for r in (r for r in G if r["sk"] == sk and r["b"] in bs):
            q, was = Z[r["n"]][1]["q"], 0
            for i, s in enumerate(r["S"]):
                cut[(q + i) % 4] += s["cut"] - was
                was = s["cut"]
                for t in s["turns"]:
                    n[t[2]] += 1
                    left[t[2]] += t[4]
                    saw += t[3]
                    if t[2] == "hire":
                        spent += t[3] - t[4]
        L = sum(left.values())
        print(f"skill {sk} {nm}: a season's turns spend {spent / saw:.0%} of the gold they see on men and leave {L / saw:.0%}. Left lying after: "
              + ", ".join(f"{k} {v / L:.0%} ({v / n[k]:.0f} g a turn)" for k, v in left.most_common(7))
              + " | the cap's take, Spring/Summer/Fall/Winter: " + "/".join(f"{cut[q] / max(1, sum(cut.values())):.0%}" for q in range(4)))
