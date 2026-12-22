"""stall.py's section 3 (the attack line's verdict) applied to the ONE-FIEF phase, by years since start."""
import collections as co, json, statistics as st, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from na1sim import stall as S

D = json.load(open(sys.argv[1]))['games']
for k in ('old age', 'won'):
    tot = co.Counter(); by = co.defaultdict(co.Counter); gap = co.defaultdict(list)
    for g in D:
        if S._kind(g) != k:
            continue
        walk = S._walk(g)
        if not walk:
            continue
        y0 = walk[0][1][0]
        for se, (y, s, pairs, ex), ph in walk:
            if ph != 'one fief':
                continue
            vals = list(ex['mirr'].values())
            v = ('line stands' if ex['line'] else 'no target' if not vals else
                 'every target out of reach' if all(x is None for x in vals) else
                 'gift beats it' if max(x[0] for x in vals if x) <= ex['r'] else 'refused (gate/strike_ok)')
            band = (y - y0) // 5 * 5
            tot[v] += 1; by[band][v] += 1
            if v == 'gift beats it':
                gap[band].append((max(x[0] for x in vals if x), ex['r']))
    n = sum(tot.values())
    print(f"\n{k}: {n} one-fief seasons: " + ', '.join(f"{a} {100*b/n:.0f}%" for a, b in tot.most_common()))
    for b in sorted(by):
        m = sum(by[b].values())
        extra = ''
        if gap[b]:
            extra = f"   | when the gift wins: attack mirr {st.median(x for x,_ in gap[b]):.3f} vs gift r {st.median(r for _,r in gap[b]):.3f}"
        print(f"   years {b:>2}-{b+4:<2} {m:5}: " + ', '.join(f"{a} {100*c/m:.0f}%" for a, c in by[b].most_common()) + extra)
