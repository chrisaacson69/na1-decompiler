"""Convergence check on the skill-4 stall census: in the ONE-FIEF phase, per season, the cheapest target's line
(stall's _stage_line: send + keep) against our men and our header, and the target's men, by years since start."""
import collections as co, json, statistics as st, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from na1sim import stall as S

D = json.load(open(sys.argv[1]))['games']
for k in ('old age', 'won'):
    by = co.defaultdict(list)
    for g in D:
        if S._kind(g) != k:
            continue
        walk = S._walk(g)
        if not walk:
            continue
        y0 = walk[0][1][0]
        for se, (y, s, pairs, ex), ph in walk:
            if ph != 'one fief' or not pairs:
                continue
            p = min(pairs, key=lambda p: p[9])          # the cheapest target by line
            # p: S T hdr men gold keep kx need send line cap Tmen Thdr Tcap Towner
            by[(y - y0) // 5 * 5].append((p[9], p[3], p[2], p[11], p[7]))
    print(f"\n{k}: one-fief seasons, the cheapest target (medians)")
    print("  years    n   line   our men  our header  line/men  T men  fought_need")
    for b in sorted(by):
        v = by[b]
        md = lambda i: st.median(x[i] for x in v)
        lm = st.median(x[0] / max(1, x[1]) for x in v)
        print(f"  {b:>2}-{b+4:<2} {len(v):5} {md(0):6.0f} {md(1):8.0f} {md(2):10.0f} {lm:9.2f} {md(3):6.0f} {md(4):9.0f}")
