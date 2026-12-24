"""dicerace.py - paired races on several dice streams (2026-12-01, #120).

A 240-game race of one player is not a measurement of a few games: the same player on the same 240 boards
with only the dice reseeded moved 172-192 (#120), and two arms that differ only by luck disagree on ~73 games.
So an arm is raced on the SAME boards (start x seed) over D dice streams, and compared game by game, the
standard error clustered by board.

Dice 0 is the stock game (what long_game and na1sim.trace play); dice d > 0 keeps the board (setup.build_board
from the seed) and reseeds the play rng and the machine rng from d.

From tools/:
  py -3.14 -m na1sim.dicerace OUT.jsonl --seeds 6000:20 --dice 4 --arm base= --arm r3="--mirr-risk 3"
  py -3.14 -m na1sim.dicerace OUT.jsonl --report [--vs base] [--by-start] [--fiefs 2,6,15]
The report pairs each arm with --vs game by game: the wins (se clustered by board) and, over the games both won, the
unification year (#135, Chris: *the full races take too long to go after micro-improvements*; a year is a continuous
outcome, so a change in tempo shows on far fewer games than a change in wins). --by-start splits both by start, and
--fiefs limits a run or a report to some starts (race a start-specific change on its own start first, then confirm it
on all twelve; never select games by the base's outcome, which only measures the regression to the mean).
An arm may set module flags with @module.ATTR=VALUE (e.g. "@expand.GATE_SCOPE=1"), restored before every game;
one that long_game assigns per game (a flag it has a --switch for) is refused, as long_game would overwrite it.
Every arm gets --skill 2 --preset best first (an arm's own flags override, the preset keeps an explicit 0).
Rows (one per game) are appended, so a run resumes; --report reads them.
"""
import argparse
import collections
import json
import os
import random
import shlex
import statistics as st
import types
from concurrent.futures import ProcessPoolExecutor, as_completed

FIEFS = (1, 2, 4, 5, 6, 7, 10, 12, 13, 14, 15, 16)    # the 12 starts raced since #84 (the bottom five set aside)
BASE = ["--skill", "2", "--preset", "best"]
_st = dict(d=0, init=False)


def _init():
    from . import deaths as Dz, setup
    Dz.random = types.SimpleNamespace(Random=lambda s=None: random.Random(s if not _st["d"] else s + 1_000_003 * _st["d"]))
    ob = setup.build_board

    def bb(*a, **k):
        m = ob(*a, **k)
        if _st["d"]:
            m.rng = random.Random(k["seed"] * 1000003 + 7 + 7_777_777 * _st["d"])
        return m
    setup.build_board = bb
    _st["init"] = True


def run(t):
    """(arm name, flags, dice, start, seed) -> one game's row."""
    name, flags, d, f, s = t
    if not _st["init"]:
        _init()
    _st["d"] = d
    from . import long_game as L
    toks = shlex.split(flags)
    _set([t[1:] for t in toks if t.startswith("@")])
    a = L.parser().parse_args([str(f), "1", "70"] + BASE + [t for t in toks if not t.startswith("@")])
    job = list(L.jobs_from(a)[0])
    job[1] = s
    r = L.one(tuple(job))
    return dict(arm=name, flags=flags, d=d, f=f, s=s, won=any(y[1] == y[2] for y in r[3]), fatal=r[2], yr=r[3])


_DEFAULTS = {}


def _check_sets(arms):
    """Refuse an @module.ATTR the game itself assigns: long_game.one sets its job's flags on the modules after
    _set runs, so such a setting is silently overwritten and the arm races as the preset (#131: --assign-ahead's
    ASSIGN_AHEAD / ASSIGN_AT / ASSIGN_SUMMER gave two arms identical to base, game for game, 1,920 of 1,920)."""
    import re
    src = open(os.path.join(os.path.dirname(__file__), "long_game.py"), encoding="utf-8").read()
    for spec in arms:
        for tok in shlex.split(spec.split("=", 1)[1]):
            if tok.startswith("@"):
                attr = tok[1:].split("=", 1)[0].rsplit(".", 1)[1]
                if re.search(rf"\b\w+\.{attr}\s*=(?!=)", src):
                    raise SystemExit(f"{tok}: long_game assigns {attr} per game, so this setting would be overwritten; "
                                     f"use its long_game flag")


def _set(sets):
    """@module.ATTR=VALUE settings for an experiment's module flags (no long_game argument needed); every flag
    an arm has ever set is put back to its default first, since a pool worker runs many arms' games."""
    import importlib
    for (mod, attr), v in _DEFAULTS.items():
        setattr(importlib.import_module("na1sim." + mod), attr, v)
    for kv in sets:
        key, val = kv.split("=", 1)
        mod, attr = key.rsplit(".", 1)
        m = importlib.import_module("na1sim." + mod)
        _DEFAULTS.setdefault((mod, attr), getattr(m, attr))
        d = _DEFAULTS[(mod, attr)]              # a tuple of ints is written 0,1,2,3
        setattr(m, attr, type(d)(int(val)) if isinstance(d, (bool, int)) else tuple(int(v) for v in val.split(","))
                if isinstance(d, tuple) else val)


def cause(g):
    if g["won"]:
        return "won"
    c = (g["fatal"] or {}).get("cause")
    if c == "lord died":
        return "old age"
    if c == "invasion":
        return "invaded y1" if (g["fatal"].get("year") or 9) <= 1 else "invaded later"
    return c or "other"


def unified(g):
    """The year the game was won (the first year all live fiefs were held), or None."""
    return next((y[0] for y in g["yr"] if y[1] == y[2]), None)


def _paired(pairs):
    """pairs: {(f, s): [x, ...]} -> (n, mean, se clustered by board)."""
    n = sum(map(len, pairs.values()))
    if not n:
        return 0, 0.0, 0.0
    mu = sum(map(sum, pairs.values())) / n
    se = sum((sum(u) - mu * len(u)) ** 2 for u in pairs.values()) ** .5 / n
    return n, mu, se


def report(rows, vs, by_start=False):
    by = {(g["arm"], g["d"], g["f"], g["s"]): g for g in rows}
    arms = sorted({g["arm"] for g in rows}, key=lambda a: (a != vs, a))
    for a in arms:
        gs = [g for g in rows if g["arm"] == a]
        c = collections.Counter(cause(g) for g in gs)
        print(f"{a:12} {len(gs):5} won {sum(g['won'] for g in gs):5} ({st.mean(g['won'] for g in gs):.3f})  "
              + "  ".join(f"{k} {c[k]}" for k in ("invaded y1", "invaded later", "old age", "revolt") if c[k]))
    for a in arms:
        if a == vs:
            continue
        cl, uy = collections.defaultdict(list), collections.defaultdict(list)
        for (arm, d, f, s), g in by.items():
            b = by.get((vs, d, f, s))
            if arm == a and b:
                cl[f, s].append(g["won"] - b["won"])
                if g["won"] and b["won"] and unified(g) and unified(b):
                    uy[f, s].append(unified(g) - unified(b))
        n, mu, se = _paired(cl)
        if not n:
            continue
        print(f"{a} vs {vs}: {mu * n:+.0f} of {n} games ({mu:+.4f} a game, se {se:.4f}, z {mu / se if se else 0:+.2f})")
        nu, mu_u, se_u = _paired(uy)
        if nu:
            soon = sum(x < 0 for v in uy.values() for x in v)
            late = sum(x > 0 for v in uy.values() for x in v)
            print(f"  unified, the {nu} games both won: {mu_u:+.2f} years (se {se_u:.2f}, z {mu_u / se_u if se_u else 0:+.2f});"
                  f" sooner {soon}, later {late}")
        if by_start:
            for f in sorted({k[0] for k in cl}):
                cf = {k: v for k, v in cl.items() if k[0] == f}
                uf = {k: v for k, v in uy.items() if k[0] == f}
                nf, mf, sf = _paired(cf)
                nuf, muf, suf = _paired(uf)
                ga = [g for (arm, d, ff, s), g in by.items() if arm == a and ff == f and (vs, d, ff, s) in by]
                gb = [by[(vs, g["d"], f, g["s"])] for g in ga]
                ca, cb = collections.Counter(cause(g) for g in ga), collections.Counter(cause(g) for g in gb)
                causes = ', '.join(f"{k} {cb[k]}->{ca[k]}" for k in ("invaded y1", "invaded later", "old age", "revolt")
                                   if cb[k] or ca[k])
                print(f"    start {f:2}: {mf * nf:+4.0f} of {nf:4} (z {mf / sf if sf else 0:+.2f}); unified {muf:+.2f} y"
                      f" (z {muf / suf if suf else 0:+.2f}, {nuf}); {causes}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--arm", action="append", default=[], help='NAME=FLAGS, e.g. r3="--mirr-risk 3"; base= for the preset')
    ap.add_argument("--seeds", default="6000:20", help="FIRST:N")
    ap.add_argument("--dice", type=int, default=4)
    ap.add_argument("--fiefs", default=",".join(map(str, FIEFS)))
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--vs", default="base")
    ap.add_argument("--by-start", action="store_true", help="the report split by start")
    a = ap.parse_args()
    rows = [json.loads(x) for x in open(a.out)] if os.path.exists(a.out) else []
    if not a.report:
        _check_sets(a.arm)
        s0, n = map(int, a.seeds.split(":"))
        done = {(g["arm"], g["d"], g["f"], g["s"]) for g in rows}
        jobs = [(name, flags, d, f, s) for spec in a.arm for name, flags in [spec.split("=", 1)]
                for d in range(a.dice) for f in map(int, a.fiefs.split(",")) for s in range(s0, s0 + n)
                if (name, d, f, s) not in done]
        with ProcessPoolExecutor(a.workers) as ex, open(a.out, "a") as fh:
            for fu in as_completed([ex.submit(run, j) for j in jobs]):
                g = fu.result()
                fh.write(json.dumps(g) + "\n")
                fh.flush()
                rows.append(g)
    fiefs = set(map(int, a.fiefs.split(",")))
    report([g for g in rows if g["f"] in fiefs], a.vs, a.by_start)


if __name__ == "__main__":
    main()
