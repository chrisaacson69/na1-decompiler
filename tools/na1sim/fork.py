"""fork.py - what one insurance hire buys and costs (2026-11-24, after #118).

The baseline player (--preset best) runs a game. At each one-fief turn where #118's r3 pricing
(`risk_hire`, MIRR_RISK 3) WOULD hire and the baseline does something else, that turn is a fork: the
prefix is replayed, the dice are reseeded at the fork, and the turn is played both ways ("hire" forced,
"free" the baseline's own command); the baseline plays on from there, over the same dice streams.
One decision is changed, not the policy. A game stops at unification (a Winter holding every live fief).

From tools/:  py -3.14 -m na1sim.fork OUT.jsonl SEED0 NSEEDS FORKS DICE [--workers 18]
Rows: {"t": "game", f, s, sites: [...]} and {"t": "branch", f, s, y, q, b, d, won, ...}; resumable.
"""
import argparse
import copy
import json
import os
import random
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed

FIEFS = (1, 2, 4, 5, 6, 7, 10, 12, 13, 14, 15, 16)


class Done(Exception):
    pass


AIMS = []                                   # the last probe's [aims before, aims after the hire, state after]


def _aims(X, m, idx):
    """The enemy neighbours whose own war choice (ai_war_aim, no dice) is this fief with every gate clear,
    now (as 'n') and after their biggest recruit (the look-ahead, as 'n+')."""
    from . import ai_vm, forecast, reaction
    nbs = reaction.enemy_neighbours(m, idx)
    out = [str(n) for n in nbs if ai_vm.ai_war_aim(m, n) == (idx, True)]
    sel = m.selected
    with forecast.held(m):
        if m.season == 1:
            forecast.harvest_all(m)
        forecast.grow_ai(m, p=1.0)
        out += [f"{n}+" for n in nbs if ai_vm.ai_war_aim(m, n) == (idx, True)]
    m.selected = sel
    return out


def _probe(X, policy, m, idx):
    """(line, h0, h1, state, need) of the hire risk_hire (r3) would make, or None; leaves no trace."""
    from . import forecast, memmap as M
    got = []
    saved = (X.MIRR_RISK, policy._hire_up_to, copy.deepcopy(X._EMPIRE), dict(X._RISK_OK), m.rng.getstate(), m.selected)
    logs = [getattr(X, n) for n in ("R_LOG", "MIRR_LOG", "HIRES", "ROI_LOG", "RISK_HIRE_LOG")]
    lens = [len(x) for x in logs]

    def spy(mm, i, line, budget=None):
        got.append(line)
        return False
    try:
        with forecast.held(m):
            X.MIRR_RISK = 3
            policy._hire_up_to = spy
            X.risk_hire(m, idx)
            if got:
                h0, h1 = X.hazard(m, idx), X.hazard(m, idx, got[0])
                st, need = X.fief_state(m, idx), X.own_need(m, idx)
                aim0 = _aims(X, m, idx)
                m.w16(m.fief(idx) + M.F_MEN, min(got[0], m.r16(m.fief(idx) + M.F_HEADER)))
                st1, aim1 = str(X.fief_state(m, idx)), _aims(X, m, idx)
                AIMS[:] = [aim0, aim1, st1]
    finally:
        X.MIRR_RISK, policy._hire_up_to, e, ok, rs, sel = saved
        X._EMPIRE.clear()
        X._EMPIRE.update(e)
        X._RISK_OK.clear()
        X._RISK_OK.update(ok)
        m.rng.setstate(rs)
        m.selected = sel
        for x, n in zip(logs, lens):
            del x[n:]
    return (got[0], h0, h1, str(st), need) if got else None


def play(f, s, site=None, branch=None, dice=0):
    """One game; site None: list the fork sites. site (year, season): fork there (branch hire|free)."""
    from . import long_game as L, expand as X, policy, memmap as M, reaction
    X.MIRR_RISK = 0
    out = dict(won=False, sites=[], yr=[], forked=False, hired=False)
    o_ep, o_ch = X.expand_policy, X.capital_hire
    top = {"on": False, "site": None, "rng": None}

    def ch(m, idx):                             # the slot right after risk_hire's in expand_policy
        if not top["on"] or len(X.owned(m, m.fief_owner(idx))) != 1:
            return o_ch(m, idx)
        key = (m.r16(M.CURRENT_GAME_YEAR), m.season)
        if site is None:
            top["site"] = _probe(X, policy, m, idx)
        elif key == tuple(site) and not out["forked"]:
            p = _probe(X, policy, m, idx)
            if p:
                out["forked"] = True
                base = zlib.crc32(repr((f, s, key, dice)).encode())
                top["rng"].seed(base + 1)
                m.rng.seed(base + 2)
                if hasattr(m, "merchant_rng"):
                    m.merchant_rng.seed(base + 3)
                if branch == "hire" and policy._hire_up_to(m, idx, p[0]):
                    out["hired"] = True
                    return True
        return o_ch(m, idx)

    def ep(m, idx, rng):
        top.update(on=True, site=None, rng=rng)
        fo = m.fief(idx)
        men0, gold0 = m.r16(fo + M.F_MEN), m.r16(fo + M.F_GOLD)
        try:
            o_ep(m, idx, rng)
        finally:
            top["on"] = False
        if top["site"]:
            line, h0, h1, st, need = top["site"]
            out["sites"].append(dict(y=m.r16(M.CURRENT_GAME_YEAR), q=m.season, age=m.r8(m.fief_daimyo(idx) + M.D_AGE),
                                     men=men0, gold=gold0, line=line, need=need, st=st, h0=h0, h1=h1,
                                     free_dmen=m.r16(fo + M.F_MEN) - men0,
                                     aim0=AIMS[0], aim1=AIMS[1], st1=AIMS[2]))
        if m.season == 3 and idx == f:
            live = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
            mine = X.owned(m, m.fief_owner(idx))
            nb = {n for i in mine for n in reaction.enemy_neighbours(m, i)}
            # year, held, age, our men, our harvest, the weakest enemy neighbour's men
            out["yr"].append((m.r16(M.CURRENT_GAME_YEAR), len(mine), m.r8(m.fief_daimyo(f) + M.D_AGE),
                              sum(m.r16(m.fief(i) + M.F_MEN) for i in mine),
                              round(sum(X.harvest_value(m, i) for i in mine)),
                              min((m.r16(m.fief(n) + M.F_MEN) for n in nb), default=0)))
            if len(mine) == len(live):
                out["won"] = True
                raise Done
    X.expand_policy, X.capital_hire = ep, ch
    a = L.parser().parse_args([str(f), "1", "70", "--skill", "2", "--preset", "best"])
    job = list(L.jobs_from(a)[0])
    job[1] = s
    fatal = None
    try:
        fatal = L.one(tuple(job))[2]
    except Done:
        pass
    finally:
        X.expand_policy, X.capital_hire = o_ep, o_ch
    out["fatal"] = fatal and [fatal.get("cause"), fatal.get("year"), fatal.get("turns")]
    out["rlog"] = [tuple(x) for x in X.R_LOG]
    return out


def task(t):
    if t[0] == "game":
        f, s = t[1:3]
        o = play(f, s)
        return dict(t="game", f=f, s=s, won=o["won"], fatal=o["fatal"], yr=o["yr"], sites=o["sites"])
    f, s, (y0, q0), b, d = t[1:]
    o = play(f, s, (y0, q0), b, d)
    w = [r for r in o["rlog"] if (y0, q0) < (r[0], r[1]) and r[0] <= y0 + 8]
    return dict(t="branch", f=f, s=s, y=y0, q=q0, b=b, d=d, forked=o["forked"], hired=o["hired"], won=o["won"],
                fatal=o["fatal"], yr=o["yr"], y2=next((y[0] for y in o["yr"] if y[1] >= 2 and y[0] >= y0), None),
                seasons=len(w), no_line=sum(r[3] is None for r in w),          # no attack priceable at all
                under_r=sum(r[3] is not None and r[3] <= r[2] for r in w))     # one, but under r


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    for n in ("seed0", "nseeds", "forks", "dice"):
        ap.add_argument(n, type=int)
    ap.add_argument("--workers", type=int, default=18)
    a = ap.parse_args()
    games, done = {}, set()
    if os.path.exists(a.out):
        for line in open(a.out):
            g = json.loads(line)
            if g["t"] == "game":
                games[g["f"], g["s"]] = g["sites"]
            else:
                done.add((g["f"], g["s"], g["y"], g["q"], g["b"], g["d"]))
    with ProcessPoolExecutor(a.workers) as ex, open(a.out, "a") as fh:
        def put(futs):
            for fu in as_completed(futs):
                r = fu.result()
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                if r["t"] == "game":
                    games[r["f"], r["s"]] = r["sites"]
        want = [(f, s) for f in FIEFS for s in range(a.seed0, a.seed0 + a.nseeds)]
        put([ex.submit(task, ("game", f, s)) for f, s in want if (f, s) not in games])
        todo = []
        for f, s in want:                       # a site counts when the baseline hires under half of the hire
            ok = [x for x in games[f, s] if x["free_dmen"] * 2 < x["line"] - x["men"]]
            random.Random(zlib.crc32(b"%d-%d" % (f, s))).shuffle(ok)
            todo += [("branch", f, s, (x["y"], x["q"]), b, d) for x in ok[:a.forks] for b in ("free", "hire")
                     for d in range(a.dice) if (f, s, x["y"], x["q"], b, d) not in done]
        print("sites", sum(map(len, games.values())), "branches", len(todo), flush=True)
        put([ex.submit(task, t) for t in todo])


if __name__ == "__main__":
    main()
