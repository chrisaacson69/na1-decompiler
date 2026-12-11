"""opening.py - search one board's first turns, scored at the second Fall (Chris, 2026-12-10, from the viewer's
Yamashiro s7006: *the turn planner is not efficient ... why not gold to men at T1? This fixes morale instantly and
frees up T2 ... can we run these first 7 turns on this seed with a runner that chooses all the combinations of
actions? We can limit to give gold/rice to peasants/men, and tax. We might need to run them a bunch of times due to
randomness of revolts and harvest*).

The preset player (dicerace's flags, `--opening` = the plan: long_game's searched-opening hook, policy.plan_policy
and its OPENING_ACTIONS plus hatakeyama's halves) plays the fief's first DEPTH turns as the plan says and stops at
its next turn (turn DEPTH + 1: the Fall of 1561 for DEPTH 6), where the fief is recorded:
  alive, the date, men, morale, gold, rice, wealth, loyalty, tax, the daimyo's charisma, the rice price, and
  harvest = expand.harvest_value (the next harvest's gold plus rice at the price, at this state and tax);
  value = gold + rice x price + harvest: what the fief holds after the second harvest plus what its next one is worth.
Each of our turns on the way is logged too (tax, gold, rice, morale, wealth, loyalty, men before it acts). The board
is fixed (the seed); the dice reseed the play and machine rng (dicerace), so each plan is played on the same DICE
streams and compared draw for draw. A game lost before the stop scores value 0.

Search (hatakeyama's): every pair of moves for the first two turns, the rest played by the preset ("auto"); then the
BEAM best plans each extended by every move, to DEPTH. Plans whose move is refused (nothing to give) fall back to the
preset for that turn, as plan_policy does.

From tools/:
  py -3.14 -m na1sim.opening OUT.jsonl --fief 13 --seed 7006 --skill 3 --dice 0:20 [--depth 6] [--beam 12] [--workers 18]
  py -3.14 -m na1sim.opening OUT.jsonl --report [--top 25]
  py -3.14 -m na1sim.opening OUT.jsonl --fief 13 --seed 7006 --skill 3 --dice 0:20 --plans "gold>men,tax;auto"
Rows (one per plan and dice) are appended to OUT.jsonl and a rerun skips what is there.
"""
import argparse
import collections
import json
import os
import shlex
import statistics as st
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

MENU = ("auto", "gold>men", "gold>men/2", "rice>men", "rice>men/2", "gold>peasants", "gold>peasants/2",
        "rice>peasants", "rice>peasants/2", "rice>peasants-feed", "tax", "tax40", "tax-safe",
        "men>50-gold", "men>50-rice", "peasants>55ok-gold", "peasants>55ok-rice")


class Stop(Exception):
    pass


_CAP = {}


def _feed(m, idx):
    """Rice to the peasants, keeping what the army eats at the next harvest (men/2 + 1): Chris, *don't give away so
    much gold/rice you can't feed your army*."""
    from . import memmap as M, policy
    f = m.fief(idx)
    give = m.r16(f + M.F_RICE) - m.r16(f + M.F_MEN) // 2 - 1
    if give < 1:
        return False
    policy.give_peasants(m, idx, give)


def _after(m, idx, give, a):
    """The fief's morale and loyalty after give(a), on a held copy of the state."""
    from . import forecast, memmap as M
    with forecast.held(m):
        give(a)
        f = m.fief(idx)
        return m.r16(f + M.F_MORALE), m.r16(f + M.F_LOYALTY)


def _least(m, idx, spare, give, reach):
    """The least amount (1..spare) whose Give reaches the target (the gain rises with the amount), else None."""
    if spare < 1 or not reach(*_after(m, idx, give, spare)):
        return None
    lo, hi = 1, spare
    while lo < hi:
        mid = (lo + hi) // 2
        if reach(*_after(m, idx, give, mid)):
            hi = mid
        else:
            lo = mid + 1
    return lo


def _sized(to_men, gold, target):
    """Chris's ordering: give just enough to fix the problem in one turn. to_men: morale to `target` (the preset's
    guard is 50); else loyalty high enough that one raise of the tax to 55 leaves it at `target` (45: no riot roll).
    Gold over 1, or rice over what the army eats at the harvest (men/2 + 1). Refused (the preset plays the turn) when
    it is not needed or the spare cannot reach it."""
    def act(m, idx):
        from . import econ, memmap as M, policy
        f = m.fief(idx)
        men, tax = m.r16(f + M.F_MEN), m.r8(M.FIEF_TAX_RATE + idx)
        spare = m.r16(f + M.F_GOLD) - 1 if gold else m.r16(f + M.F_RICE) - men // 2 - 1
        fn = policy.give_men if to_men else policy.give_peasants
        give = lambda a: fn(m, idx, a, gold=gold)
        reach = ((lambda mor, loy: mor >= target) if to_men else
                 (lambda mor, loy: econ.tax_effect(loy, tax - 55) >= target))
        if reach(m.r16(f + M.F_MORALE), m.r16(f + M.F_LOYALTY)):
            return False
        a = _least(m, idx, spare, give, reach)
        if a is None:
            return False
        give(a)
    return act


def _tax_safe(m, idx):
    """The preset's rung: the highest tax up to 55 that leaves loyalty at 45 or more (small raises can be free:
    pct_op floors); refused when no raise is safe."""
    from . import econ, memmap as M, policy
    f = m.fief(idx)
    cur, loy = m.r8(M.FIEF_TAX_RATE + idx), m.r16(f + M.F_LOYALTY)
    t = next((t for t in range(55, cur, -1) if econ.tax_effect(loy, cur - t) >= 45), None)
    if t is None:
        return False
    policy.set_tax(m, idx, t)


def _register():
    from . import hatakeyama, policy        # noqa: F401  (hatakeyama registers the halves and tax40)
    policy.OPENING_ACTIONS.update({
        "rice>peasants-feed": _feed, "tax-safe": _tax_safe,
        "rice>peasants/3": hatakeyama._part(policy.give_peasants, False, 33),    # Chris: a third each, W / Sp / Su
        "men>50-gold": _sized(True, True, 50), "men>50-rice": _sized(True, False, 50),
        "peasants>55ok-gold": _sized(False, True, 45), "peasants>55ok-rice": _sized(False, False, 45),
        # the preset's own first two moves on Yamashiro s7006, scripted: a scripted turn skips the random draws the
        # preset's turn makes, so the rest of the game is re-rolled; this is the baseline on the scripted stream
        "rice>men5": lambda m, idx: policy.give_men(m, idx, 5),
        "gold>men43": lambda m, idx: policy.give_men(m, idx, 43, gold=True)})


def _state(m, idx):
    from . import memmap as M, expand as X
    f = m.fief(idx)
    return dict(year=m.r16(M.CURRENT_GAME_YEAR), season=m.season, men=m.r16(f + M.F_MEN), morale=m.r16(f + M.F_MORALE),
                gold=m.r16(f + M.F_GOLD), rice=m.r16(f + M.F_RICE), wealth=m.r16(f + M.F_WEALTH),
                loyalty=m.r16(f + M.F_LOYALTY), tax=m.r8(M.FIEF_TAX_RATE + idx),
                charisma=m.r8(m.fief_daimyo(idx) + M.D_CHARISMA))


def _hook(fief, depth):
    """Wrap policy.plan_policy so the fief's turn DEPTH + 1 records the state and ends the game."""
    from . import memmap as M, expand as X, policy
    if getattr(policy, "_opening_orig", None) is None:
        policy._opening_orig = policy.plan_policy
    orig = policy._opening_orig

    def pp(f, plan, tail=policy.expand_policy):
        inner = orig(f, plan, tail)
        n = [0]

        def play(m, idx, rng):
            if idx == fief:
                from . import deaths              # the uprisings so far (Chris: does the tax jump risk a riot?)
                s, lg = _state(m, idx), deaths.LOG
                s.update(riots=lg and lg.riots, paid=lg and lg.riots_paid, rebels=lg and lg.rebel_battles,
                         attacks=lg and len(lg.attacks))
                if n[0] == depth:
                    p = X._rice_price(m)
                    hv = X.harvest_value(m, idx)
                    _CAP["end"] = dict(s, price=p, harvest=hv, value=round(s["gold"] + s["rice"] * p + hv, 1))
                    raise Stop
                _CAP.setdefault("turns", []).append([s[k] for k in ("year", "season", "tax", "gold", "rice", "morale",
                                                                    "wealth", "loyalty", "men")])
                n[0] += 1
            inner(m, idx, rng)
        return play
    policy.plan_policy = pp


def play(job):
    """(plan, dice, fief, seed, flags, depth) -> one row."""
    plan, d, fief, seed, flags, depth = job
    from . import dicerace as D, long_game as L
    if not D._st["init"]:
        D._init()
    _register()
    _hook(fief, depth)
    D._st["d"] = d
    toks = shlex.split(flags)
    D._set([t[1:] for t in toks if t.startswith("@")])
    a = L.parser().parse_args([str(fief), "1", "4"] + D.BASE + [t for t in toks if not t.startswith("@")]
                              + ["--opening", ",".join(plan)])
    j = list(L.jobs_from(a)[0])
    j[1] = seed
    _CAP.clear()
    row = dict(plan=list(plan), d=d, f=fief, s=seed, flags=flags, depth=depth)
    try:
        r = L.one(tuple(j))
        row.update(alive=False, fatal=r[2], value=0.0)     # the game ended before the stop
    except Stop:
        row.update(alive=True, **_CAP["end"])
    row["turns"] = _CAP.get("turns", [])
    return row


def _key(r):
    return (tuple(r["plan"]), r["d"], r["f"], r["s"], r["flags"], r["depth"])


def run(plans, dice, a, out):
    done = {}
    if os.path.exists(out):
        for x in open(out):
            r = json.loads(x)
            done[_key(r)] = r
    jobs = [(p, d, a.fief, a.seed, a.flags, a.depth) for p in plans for d in dice]
    todo = [j for j in jobs if (tuple(j[0]),) + j[1:] not in done]
    print(f"{len(plans)} plans x {len(dice)} dice: {len(todo)} games to play, {len(jobs) - len(todo)} on file", flush=True)
    t0 = time.time()
    if todo:
        with ProcessPoolExecutor(min(a.workers, len(todo))) as ex, open(out, "a") as fh:
            futs = [ex.submit(play, j) for j in todo]
            for n, fu in enumerate(as_completed(futs), 1):
                r = fu.result()
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                done[_key(r)] = r
                if n % 200 == 0 or n == len(todo):
                    el = time.time() - t0
                    print(f"   {n}/{len(todo)} ({el / 60:.1f}m, ~{el / n * (len(todo) - n) / 60:.0f}m left)", flush=True)
    res = collections.defaultdict(list)
    for j in jobs:
        res[tuple(j[0])].append(done[(tuple(j[0]),) + j[1:]])
    return res


def mean_value(rows):
    return st.mean(r["value"] for r in rows)


def show(res, top=20):
    base = next((v for p, v in res.items() if all(x == "auto" for x in p)), None)
    bv = {r["d"]: r["value"] for r in base} if base else {}
    print(f"{'plan':78} {'value':>7} {'vs auto':>8} {'alive':>6} {'gold':>5} {'rice':>5} {'harv':>6} {'mor':>4}"
          f" {'wlth':>5} {'loy':>4} {'tax':>4} {'men':>4} {'riots':>5} {'rebel':>5}")
    for p, rows in sorted(res.items(), key=lambda kv: -mean_value(kv[1]))[:top]:
        al = [r for r in rows if r["alive"]]
        f = lambda k: st.mean(r[k] for r in al) if al else float("nan")
        dv = [r["value"] - bv[r["d"]] for r in rows if r["d"] in bv]
        se = st.stdev(dv) / len(dv) ** .5 if len(dv) > 1 else float("nan")
        name = " / ".join(x for x in p)
        print(f"{name[:78]:78} {mean_value(rows):7.1f} {st.mean(dv) if dv else float('nan'):+5.1f}±{se:4.1f}"
              f" {len(al) / len(rows):6.0%} {f('gold'):5.0f} {f('rice'):5.0f} {f('harvest'):6.1f} {f('morale'):4.0f}"
              f" {f('wealth'):5.0f} {f('loyalty'):4.0f} {f('tax'):4.0f} {f('men'):4.0f} {f('riots'):5.2f} {f('rebels'):5.2f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--fief", type=int, default=13)
    ap.add_argument("--seed", type=int, default=7006)
    ap.add_argument("--skill", type=int, default=3)
    ap.add_argument("--flags", default=None, help="the player's flags (default: --recover 1 --skill SKILL)")
    ap.add_argument("--dice", default="0:20", help="FIRST:N")
    ap.add_argument("--depth", type=int, default=6)
    ap.add_argument("--beam", type=int, default=12)
    ap.add_argument("--menu", default=",".join(MENU))
    ap.add_argument("--plans", help="score only these: ';'-separated plans of ','-separated moves")
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    a.flags = a.flags or f"--recover 1 --skill {a.skill}"
    d0, nd = map(int, a.dice.split(":"))
    dice = list(range(d0, d0 + nd))
    pad = lambda p: tuple(p) + ("auto",) * (a.depth - len(p))
    if a.report:
        res = collections.defaultdict(list)
        for x in open(a.out):
            r = json.loads(x)
            res[tuple(r["plan"])].append(r)
        n = collections.Counter(len(v) for v in res.values()).most_common(1)[0][0]
        show({p: v for p, v in res.items() if len(v) == n}, a.top)
        return
    if a.plans:
        res = run([pad(p.split(",")) for p in a.plans.split(";")], dice, a, a.out)
        show(res, len(res))
        return
    menu = tuple(a.menu.split(","))
    plans = [pad((x, y)) for x in menu for y in menu]
    res = run(plans, dice, a, a.out)
    print(f"\ndepth 2: {len(plans)} plans")
    show(res, a.top)
    for k in range(3, a.depth + 1):
        best = [p[:k - 1] for p in sorted(res, key=lambda p: -mean_value(res[p]))[:a.beam]]
        plans = list(dict.fromkeys(pad(b + (x,)) for b in best for x in menu))
        res.update(run(plans, dice, a, a.out))
        print(f"\ndepth {k}: beam {a.beam}, {len(plans)} plans")
        show({p: res[p] for p in plans}, a.top)


if __name__ == "__main__":
    main()
