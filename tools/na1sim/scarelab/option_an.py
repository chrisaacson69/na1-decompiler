"""option_an RUNS.jsonl ...: taking an offered scare against passing, per board (mean over its dice), by skill, fiefs held, and what
could be seen at the offer. A board's value here is the share of its dice won; `f10` is fiefs held after 10 years (all live ones, 17, once won)."""
import collections as C, json, statistics as st, sys
B, R = {}, C.defaultdict(lambda: C.defaultdict(list))
for nf, fn in enumerate(sys.argv[1:]):
    for r in map(json.loads, open(fn)):
        key = nf, r["n"]
        if "site" in r:
            B[key] = r["site"]
        else:
            R[key][r["arm"]].append(r)


def fiefs(r, y):
    if r["won"] and r["won"] <= 4 * y:
        return 17
    return r["years"][y - 1] if len(r["years"]) >= y else 0


won = lambda r: float(bool(r["won"]))
f10 = lambda r: fiefs(r, 10)
mean = lambda g, fn: st.mean(map(fn, g))
band = lambda n: "1" if n == 1 else "2-3" if n < 4 else "4+"


def line(tag, keys, arm):
    if len(keys) < 5:
        return
    s = f"{tag:34} {arm:4} {len(keys):4} boards"
    for nm, fn, w in (("won", won, 1), ("f10", f10, 0)):
        d = [mean(R[k][arm], fn) - mean(R[k]["pass"], fn) for k in keys]
        se = st.stdev(d) / len(d) ** .5
        a, b = (st.mean(mean(R[k][x], fn) for k in keys) for x in ("pass", arm))
        s += f" | {nm} " + (f"{a:4.0%} -> {b:4.0%}" if w else f"{a:4.1f} -> {b:4.1f}") + f" (z {st.mean(d) / se if se else 0:+.1f})"
    g = [r for k in keys for r in R[k][arm]]
    hit = [r for r in g if r["struck"]]
    print(s + f" | struck {len(hit) / len(g):.0%}, worked {sum(r['struck'][2] for r in hit) / max(1, len(hit)):.0%}")


sks = sorted({z["sk"] for z in B.values()})
for sk in sks:
    for b in ("1", "2-3", "4+"):
        keys = [k for k, z in B.items() if z["sk"] == sk and band(z["held"]) == b and len(R[k]) == 3]
        for arm in ("once", "keep"):
            line(f"skill {sk}, {b} fiefs", keys, arm)
print("\nwhere it pays, one fief, `once`: halves of each thing a player sees")
FEAT = dict(odds=lambda z: z["p"], year=lambda z: z["y"], garrison_v_ours=lambda z: z["D"] / z["ours"], sent_share=lambda z: z["men"] / z["ours"],
            steps=lambda z: z["steps"], home_exposed=lambda z: z["exposed"] > 0, prize_v_home=lambda z: z["prize"] / max(1, z["econ"]),
            home_econ=lambda z: z["econ"], lord_heavy_HIDDEN=lambda z: z["lead"] > .45)
for sk in sks:
    keys = [k for k, z in B.items() if z["sk"] == sk and z["held"] == 1 and len(R[k]) == 3]
    for nm, fn in FEAT.items():
        if not keys:
            continue
        mid = st.median(fn(B[k]) for k in keys)
        lo, hi = [k for k in keys if fn(B[k]) <= mid], [k for k in keys if fn(B[k]) > mid]
        if not hi:
            lo, hi = [k for k in keys if fn(B[k]) < mid], [k for k in keys if fn(B[k]) >= mid]
        line(f"  {sk} {nm} <= {mid:.2f}", lo, "once")
        line(f"  {sk} {nm} >  {mid:.2f}", hi, "once")

print("\nthe spread, `keep` against `pass` on the same board and dice; a result is better if won sooner, else more fiefs after 10 years")
score = lambda r: (1, -r["won"]) if r["won"] else (0, f10(r))
for sk in sks:
    for b in ("1", "2-3", "4+"):
        keys = [k for k, z in B.items() if z["sk"] == sk and band(z["held"]) == b and len(R[k]) == 3]
        if len(keys) < 5:
            continue
        T = [(p, q) for k in keys for p, q in zip(sorted(R[k]["pass"], key=lambda r: r["k"]), sorted(R[k]["keep"], key=lambda r: r["k"]))]
        n = len(T)
        up, dn = sum(score(q) > score(p) for p, q in T), sum(score(q) < score(p) for p, q in T)
        both = [(p["won"] - q["won"]) / 4 for p, q in T if p["won"] and q["won"]]
        peak = lambda r: max(r["years"], default=0) if not r["won"] else 17
        two = [st.mean(bool(r["won"]) for r in g) if g else 0 for g in
               ([q for _, q in T if q["struck"] and q["struck"][2]], [q for _, q in T if q["struck"] and not q["struck"][2]])]
        print(f"skill {sk}, {b:3} fiefs, {n:4} games: better {up/n:.0%}, worse {dn/n:.0%}, same {1-(up+dn)/n:.0%}"
              + (f" | both won {len(both)}: {st.mean(both):+.1f} years sooner" if both else "")
              + f" | out within 30 y {sum(bool(p['gone']) for p, _ in T)/n:.0%} -> {sum(bool(q['gone']) for _, q in T)/n:.0%}"
              + f" | ever 3+ fiefs {sum(peak(p) >= 3 for p, _ in T)/n:.0%} -> {sum(peak(q) >= 3 for _, q in T)/n:.0%}"
              + f" | won if the first worked {two[0]:.0%}, failed {two[1]:.0%}"
              + f" | most fiefs, unwon {max((peak(r) for p in T for r in p[:1] if not r['won']), default=0)} -> {max((peak(r) for p in T for r in p[1:] if not r['won']), default=0)}")
