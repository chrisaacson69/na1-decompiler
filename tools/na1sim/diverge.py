"""diverge.py - where a raced arm's game first parts from base's, for the games whose result flipped (2026-12-04).

A paired race compares an arm with base on the same board and dice, but one changed decision re-rolls the rest of
the game (the rng is one stream, and the AI reads our state), so a flip may be the rule or only new dice. This
replays both games of each flipped pair and records, at every turn of ours, the board before and after our
command plus a hash of both rngs. It reports:
  first: the first turn whose board differs, and whether it was our command ("ours": same board in, different
         board out) or something before our turn ("before": the board coming in already differs);
  diff:  what differed there (fief, field, base, arm), our fiefs' fields first;
  rng:   the first turn whose rng state differs (from there on the dice are new);
  owner: the first turn at which any fief's owner differs (the first change of hands);
  gap:   our turns from first to the game's end, and the end causes.

From tools/:
  py -3.14 -m na1sim.diverge RACE.jsonl ARM OUT.jsonl [--vs base] [--workers 18] [--limit N]
  py -3.14 -m na1sim.diverge OUT.jsonl --report
"""
import argparse
import collections
import json
import os
from concurrent.futures import ProcessPoolExecutor, as_completed

FIELDS = ("GOLD", "RICE", "MEN", "MORALE", "LOYALTY", "ARMS", "SKILL", "WEALTH", "OUTPUT", "TOWN")
_REC = []
_SPY = []


def _fp(m):
    from . import memmap as M
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    return tuple((m.fief_owner(i),) + tuple(m.r16(m.fief(i) + getattr(M, "F_" + k)) for k in FIELDS)
                 + tuple(m.r8(M.PROVINCE_UNIT_TYPE_PCT + i * 5 + j) for j in range(5)) for i in range(n))


def _rh(m, r):
    return hash((m.rng.getstate(), r.getstate() if r is not None else None))


def _hook():
    from . import policy, memmap as M
    if getattr(policy, "_diverge_hooked", False):
        return
    from . import trace, expand as X
    _SPY.append(trace.Spy())                  # the commands each turn issued (trace's spy, forecasts excluded)
    spy = _SPY[0]
    orig = policy.plan_policy

    def plan_policy(fief, plan, tail=policy.expand_policy):
        inner = orig(fief, plan, tail)

        def play(m, idx, rng):
            key = (m.r16(M.CURRENT_GAME_YEAR), m.season, idx)
            pre, rpre = _fp(m), _rh(m, rng)
            nc = len(X.CONQ)
            spy.on, spy.log = True, []
            try:
                inner(m, idx, rng)
            finally:
                spy.on = False
            war = [list(c[3:6]) for c in X.CONQ[nc:]]            # (target, men, won) of each real attack
            _REC.append((key, pre, _fp(m), rpre, _rh(m, rng), "; ".join(spy.log) or "nothing", war))
        return play
    policy.plan_policy = plan_policy
    policy._diverge_hooked = True


def _play(name, flags, d, f, s):
    from . import dicerace
    _hook()
    _REC.clear()
    g = dicerace.run((name, flags, d, f, s))
    return g, list(_REC)


def _diff(a, b, mine):
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        for k, (u, v) in enumerate(zip(x, y)):
            if u != v:
                fld = "owner" if k == 0 else FIELDS[k - 1] if k <= len(FIELDS) else f"split{k - 1 - len(FIELDS)}"
                out.append((i, fld, u, v))
    return sorted(out, key=lambda t: (t[0] not in mine, t[0]))


def pair(job):
    (an, af), (bn, bf), d, f, s, wa, wb = job
    ga, ra = _play(an, af, d, f, s)
    gb, rb = _play(bn, bf, d, f, s)
    row = dict(arm=an, d=d, f=f, s=s, arm_won=ga["won"], base_won=gb["won"],
               arm_end=(ga["fatal"] or {}).get("cause"), base_end=(gb["fatal"] or {}).get("cause"),
               arm_year=(ga["fatal"] or {}).get("year"), base_year=(gb["fatal"] or {}).get("year"),
               turns=(len(ra), len(rb)), reproduced=(ga["won"] == wa and gb["won"] == wb))
    first = rng = owner = None
    for t, (x, y) in enumerate(zip(ra, rb)):
        if x[0] != y[0] and first is None:          # different turn order: our set of fiefs differs
            first = dict(t=t, key=(y[0], x[0]), kind="turns", diff=[])
        if first is None and (x[1] != y[1] or x[2] != y[2]):
            mine = {i for i, fp in enumerate(y[1]) if fp[0] == y[1][f][0]}
            kind = "before" if x[1] != y[1] else "ours"
            first = dict(t=t, key=y[0], kind=kind, diff=_diff(y[1] if kind == "before" else y[2],
                                                            x[1] if kind == "before" else x[2], mine)[:12])
        if rng is None and (x[3] != y[3] or x[4] != y[4]):
            rng = dict(t=t, key=y[0], at="before" if x[3] != y[3] else "ours")
        if owner is None and [p[0] for p in x[2]] != [p[0] for p in y[2]]:
            owner = dict(t=t, key=y[0], diff=[d_ for d_ in _diff(y[2], x[2], set()) if d_[1] == "owner"])
        if first and rng and owner:
            break
    if first:
        t0 = first["t"]
        first["cmd"] = dict(base=[r[5] for r in rb[t0:t0 + 4]], arm=[r[5] for r in ra[t0:t0 + 4]])
        for name, rr in (("base", rb), ("arm", ra)):     # every real attack from the divergence on
            w = [c for r in rr[t0:] for c in r[6]]
            first["wars_" + name] = [len(w), sum(1 for c in w if c[2])]
    row.update(first=first, rng=rng, owner=owner)
    return row


def report(rows):
    def k(r):
        return "gained" if r["arm_won"] else "lost"
    for side in ("lost", "gained"):
        rs = [r for r in rows if k(r) == side]
        if not rs:
            continue
        print(f"== {side}: {len(rs)} (reproduced {sum(r.get('reproduced', True) for r in rs)})")
        kinds = collections.Counter((r["first"] or {}).get("kind") for r in rs)
        print("  first divergence:", dict(kinds))
        same_turn = sum(1 for r in rs if r["first"] and r["rng"] and r["rng"]["t"] == r["first"]["t"])
        later = [r["rng"]["t"] - r["first"]["t"] for r in rs if r["first"] and r["rng"] and r["rng"]["t"] > r["first"]["t"]]
        print(f"  rng parts at the first divergence: {same_turn}; later: {len(later)}"
              + (f" (median {sorted(later)[len(later) // 2]} turns after)" if later else ""))
        flds = collections.Counter()
        for r in rs:
            for i, fld, *_ in (r["first"] or {}).get("diff", [])[:3]:
                flds[fld] += 1
        print("  fields at the first divergence (top 3 per game):", dict(flds.most_common(8)))
        yrs = collections.Counter(((r["first"] or {}).get("key") or [0])[0] - 1560 if r["first"] and r["first"]["kind"] != "turns" else None for r in rs)
        print("  game year of the first divergence:", dict(sorted(yrs.items(), key=lambda t: (t[0] is None, t[0]))))
        w = [(r["first"]["wars_base"], r["first"]["wars_arm"]) for r in rs if r["first"] and "wars_base" in r["first"]]
        if w:
            fewer = sum(1 for b, a_ in w if a_[0] < b[0])
            more = sum(1 for b, a_ in w if a_[0] > b[0])
            print(f"  attacks after the divergence, base vs arm: {sum(b[0] for b, _ in w)} vs {sum(a_[0] for _, a_ in w)} "
                  f"(won {sum(b[1] for b, _ in w)} vs {sum(a_[1] for _, a_ in w)}); arm attacked fewer in {fewer}, more in {more}")
        c0 = collections.Counter((r["first"]["cmd"]["base"][0].split(" ")[0], r["first"]["cmd"]["arm"][0].split(" ")[0])
                                 for r in rs if r["first"] and "cmd" in r["first"])
        print("  first command (base, arm):", dict(c0.most_common(8)))
        ends = collections.Counter((r["base_end"], r["arm_end"]) for r in rs)
        print("  end (base, arm):", dict(ends.most_common(6)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src")
    ap.add_argument("arm", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--vs", default="base")
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if a.report:
        report([json.loads(x) for x in open(a.src)])
        return
    rows = [json.loads(x) for x in open(a.src)]
    by = {(g["arm"], g["d"], g["f"], g["s"]): g for g in rows}
    done = set()
    if os.path.exists(a.out):
        done = {(r["d"], r["f"], r["s"]) for r in map(json.loads, open(a.out))}
    jobs = []
    for (arm, d, f, s), g in sorted(by.items()):
        b = by.get((a.vs, d, f, s))
        if arm == a.arm and b and g["won"] != b["won"] and (d, f, s) not in done:
            jobs.append(((arm, g["flags"]), (a.vs, b["flags"]), d, f, s, g["won"], b["won"]))
    jobs = jobs[:a.limit] if a.limit else jobs
    print(f"{len(jobs)} flipped pairs to replay")
    with ProcessPoolExecutor(a.workers) as ex, open(a.out, "a") as fh:
        for fu in as_completed([ex.submit(pair, j) for j in jobs]):
            r = fu.result()
            fh.write(json.dumps(r) + "\n")
            fh.flush()
    report([json.loads(x) for x in open(a.out)])


if __name__ == "__main__":
    main()
