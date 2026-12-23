"""Race rules that act only late: the preset everywhere, an arm only where the preset's game reached SHARE percent of the board's harvest
(before that the two are the same game; a few of the rest are replayed as a check). Rows as scdiag's, the preset as arm B.
Usage: late_race.py OUT SHARE SKILLS SEEDS(first:n) DICE ARM="@expand.ENDGAME=50 ..." ...    -> OUT<skill>.jsonl"""
import json, random, sys
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parents[i]) for i in (2, 0)]
import scdiag
from na1sim import dicerace


def go(j):
    k, f, s, d, share, arms = j
    from na1sim import expand as X, memmap as M
    seen, o, base = [None, False], X.expand_policy, f"--recover 1 --skill {k}"

    def pol(m, idx, rng):
        if not seen[1] and seen[0] != X._tick(m):
            seen[0] = X._tick(m)
            hv = {i: X.harvest_value(m, i) for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY}
            seen[1] = sum(v for i, v in hv.items() if m.fief_owner(i) == m.fief_owner(idx)) * 100 >= share * max(1, sum(hv.values()))
        return o(m, idx, rng)
    X.expand_policy = pol
    try:
        b = scdiag.run(("B", base, d, f, s))
    finally:
        X.expand_policy = o
    b["late"], out = seen[1], [b]
    for name, fl in arms:
        if seen[1] or random.Random(f"{j[:4]}{name}").random() < .02:
            r = scdiag.run((name, base + " " + fl, d, f, s))
            if not seen[1]:
                r["same"] = json.dumps(r["yr"]) == json.dumps(b["yr"])
        else:
            r = dict(b, arm=name, copied=1)
        out.append(r)
    return k, out


if __name__ == "__main__":
    out, share, skills, seeds, dice = sys.argv[1:6]
    arms = [tuple(a.split("=", 1)) for a in sys.argv[6:]]
    a, n = map(int, seeds.split(":"))
    J = [(k, f, s, d, int(share), arms) for s in range(a, a + n) for d in range(int(dice)) for k in map(int, skills.split(",")) for f in dicerace.FIEFS]
    F, same, late = {k: open(f"{out}{k}.jsonl", "w") for k in {j[0] for j in J}}, [], 0
    with ProcessPoolExecutor(17) as ex:
        for x in as_completed([ex.submit(go, j) for j in J]):
            k, rows = x.result()
            late += rows[0]["late"]
            for r in rows:
                F[k].write(json.dumps(r) + "\n")
                same += [r["same"]] if "same" in r else []
    print(f"{late} of {len(J)} games reached {share}%; untouched games replayed the same: {sum(same)} of {len(same)}")
