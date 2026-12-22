"""Read switchfork / earlyfork branch rows: each arm against base, paired per (board[, class], k).
Outcomes: won; invaded; seasons from the site to the 2nd fief KEPT (>=2 fiefs for 4 straight ticks);
branches that never keep a 2nd fief are counted (and get the game's last tick, i.e. censored)."""
import collections as co, json, statistics as st, sys, math

rows = [json.loads(x) for x in open(sys.argv[1])]
br = [r for r in rows if r["t"] == "branch"]
key = (lambda r: (r["f"], r["s"], r.get("cls"), r["k"]))


def second_kept(r):
    t0 = r["site"][0] * 4 + r["site"][1]
    h = [(t, n) for t, n in (tuple(x) for x in r["held"]) if t >= t0]
    for i, (t, n) in enumerate(h):
        if n >= 2 and all(m >= 2 for _, m in h[i:i + 4]) and len(h[i:i + 4]) == 4:
            return t - t0, True
    return (h[-1][0] - t0 if h else 0), False


def se_paired(d):
    return st.stdev(d) / math.sqrt(len(d)) if len(d) > 1 else float("nan")


by = co.defaultdict(dict)
for r in br:
    by[key(r)][r["arm"]] = r
arms = sorted({r["arm"] for r in br} - {"base"})
groups = [("all", lambda k: True)]
if any(k[2] for k in by):
    groups += [(c, (lambda c: lambda k: k[2] == c)(c)) for c in sorted({k[2] for k in by if k[2]})]
print(f"{len(br)} branches, {len({(k[0], k[1]) for k in by})} boards")
for gname, gf in groups:
    print(f"\n== {gname}")
    b = [v["base"] for k, v in by.items() if gf(k) and "base" in v]
    if not b:
        continue
    print(f"  base   n {len(b):4}  won {sum(x['won'] for x in b) / len(b):.3f}  invaded {sum(x['fatal'] == 'invasion' for x in b) / len(b):.3f}"
          f"  kept 2nd {sum(second_kept(x)[1] for x in b) / len(b):.3f}  median seasons to it {st.median(second_kept(x)[0] for x in b):.0f}")
    for a in arms:
        pr = [(v[a], v["base"]) for k, v in by.items() if gf(k) and a in v and "base" in v]
        if not pr:
            continue
        dw = [x["won"] - y["won"] for x, y in pr]
        ds = [second_kept(x)[0] - second_kept(y)[0] for x, y in pr]
        n = len(pr)
        print(f"  {a:7} n {n:4}  won {sum(x['won'] for x, _ in pr) / n:.3f} (d {st.mean(dw):+.3f} se {se_paired(dw):.3f})"
              f"  invaded {sum(x['fatal'] == 'invasion' for x, _ in pr) / n:.3f}"
              f"  kept 2nd {sum(second_kept(x)[1] for x, _ in pr) / n:.3f}"
              f"  seasons to 2nd kept d {st.mean(ds):+.1f} (se {se_paired(ds):.1f})")
