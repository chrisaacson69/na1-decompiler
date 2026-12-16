"""switchfork.py - the engine question's step 3.2 (2026-12-16, the `engine` branch): the boom-to-army switch before the
first conquest, forked as a commitment.

The base player's campaign already switches at #135's formula k* (expand.switch_plan: _switch_curve over the boom
years, the soonest strike), re-planned every Fall with SWITCH_STICK's stickiness; its target drifts (#160: the first
strike hit the plan's last target in 55% of games). So the arms bracket the base's own switch, and pin the target.

Per board (rulefork's quieted dice), the probe plays the base game and reads the start fief's first campaign plan in
army mode (CAMP_LOG): the switch season S and the target T it builds for; and our first strike. The fork is the Fall
two years before S (1560's Fall at the earliest); a board whose first strike comes before the fork is skipped.
Arms from the fork, until our first strike (then the base player in every branch, over K dice streams; the fork turn
reseeded per stream as in sitefork):
  sw-2, sw-1, sw0, sw+1   the campaign's plan pinned: target T, army from S's year + d (boom before), and best_attack
                          limited to T;
  plan0                   (the separating arm) sw0's pinned plan (target T, army from S's year), but best_attack free:
                          is the pin's cost the plan's target or the strike's?
  commit                  the first plan switch_plan makes from the fork on, frozen (its T and switch year), best_attack
                          limited to it;
A pin is released (logged: tick, why) when T stops being a target or its line goes over the header; T changing hands among
the AI is logged (pin["changed"]), not released.
  base                    the campaign's own (re-planned every Fall, target free).
A branch row: sitefork's (held, yr, conq, won, ...) plus pin (T, year) and first (tick, target of our first strike).
From tools/:
  py -3.14 -m na1sim.switchfork OUT.jsonl --seeds 8000:4 --dice 6 --arms sw-2,sw-1,sw0,sw+1,base [--workers 12]"""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import rulefork as RF, sitefork as SFK

SF = SFK.SF
SW = {}


def _install():
    from . import expand as X, memmap as M
    SFK._install()
    if SW.get("hooked"):
        return
    SW["hooked"] = True
    o_plan, o_best = X.switch_plan, X.best_attack

    def pinned(m, idx):
        """The pin in force on this turn, or None: before the fork, after our first strike, or once released (T stopped
        being a target, or its line went over the header: then the base player, logged)."""
        p = SW.get("pin")
        if not p or idx != SF["f"] or SW.get("struck") or SW.get("released"):
            return None
        t = m.r16(M.CURRENT_GAME_YEAR) * 4 + m.season
        if t < SW["from"]:
            return None
        if "owner" not in p:
            p["owner"] = m.fief_owner(p["T"])
        tg = p["T"] in X.targets(m, idx)
        line = X.switch_line(m, idx, p["T"], m.fief_owner(idx))[1] if tg else None
        if m.fief_owner(p["T"]) != p["owner"]:      # changed hands among the AI: logged, not released (the smoke run:
            p["owner"] = m.fief_owner(p["T"])       # 18 of 40 pinned branches lost their pin this way, most within a
            p.setdefault("changed", []).append([t, p.get("line"), line])   # year): [tick, line before, line after]
        p["line"] = line
        why = None
        if not tg:
            why = "target"
        elif line > m.r16(m.fief(idx) + M.F_HEADER):
            why = "line"
        if why:
            SW["released"] = [t, why]
            return None
        return p

    def switch_plan(m, idx, prev=None):
        if SW.get("arm") == "commit" and SW.get("pin") is None and idx == SF["f"] and not SW.get("struck") and \
                m.r16(M.CURRENT_GAME_YEAR) * 4 + m.season >= SW["from"]:
            got = o_plan(m, idx, prev)              # the first plan made from the fork on, frozen
            if got:
                SW["pin"] = dict(T=got["T"], Y=got["switch"])
        p = pinned(m, idx)
        if p is None:
            return o_plan(m, idx, prev)
        yr = m.r16(M.CURRENT_GAME_YEAR)
        k = max(0, p["Y"] - yr)
        return dict(T=p["T"], k=k, o=4 * k + 2, switch=p["Y"], o0=None)

    def best_attack(m, idx):
        mv = o_best(m, idx)
        if str(SW.get("arm", "")).startswith("plan"):
            return mv                               # plan arms: the campaign's plan pinned, the strike free
        p = pinned(m, idx)
        if p is not None and mv and mv[0] != p["T"]:
            return None
        return mv
    X.switch_plan, X.best_attack = switch_plan, best_attack


def _play(f, s, arm, site, k, pin=None):
    _install()
    from . import expand as X
    SW.update(arm=arm, pin=dict(pin) if pin else None, struck=False, released=None, **{"from": site[0] * 4 + site[1] if site else 10 ** 9})
    SF.update(f=f, s=s, arm="strike", site=site, k=k, owner=None, held={}, conq=[], yr=[], ok={}, prize=None,
              line_on=False)                    # sitefork's own arms off ("strike" = the base turn at the site)
    o_conq = X.CONQ

    class Watch(list):                          # the first real attack ends the pin
        def append(self, x):
            SW["struck"] = True
            return list.append(self, x)
    X.CONQ = Watch(o_conq)
    try:
        return RF._game(f, s, "base", site=site, k=k)
    finally:
        X.CONQ = o_conq


def probe(job):
    """The base game's switch: the first army plan of the start fief, its target, and our first strike."""
    from . import expand as X
    f, s = job
    _play(f, s, "base", None, -1)
    sw = next(((c[0], c[1], c[4]) for c in X.CAMP_LOG if c[2] == f and c[3] == "army"), None)
    first = SF["conq"][0] if SF["conq"] else None
    return dict(t="board", f=f, s=s, switch=sw, first=first and first[:3] + [first[5]], won=RF.ST["won"])


def branch(job):
    f, s, site, arm, k, pin = job
    fatal = _play(f, s, arm, site, k, pin)
    first = SF["conq"][0] if SF["conq"] else None
    return dict(t="branch", f=f, s=s, site=site, arm=arm, k=k, pin=SW.get("pin"), released=SW.get("released"),
                won=RF.ST["won"],
                fatal=fatal and fatal.get("cause"), held=sorted(SF["held"].items()),
                yr=[list(r) for r in SF["yr"] if r[0] >= site[0] - 1], conq=SF["conq"],
                first=first and first[:3] + [first[5]])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--seeds", default="8000:4")
    ap.add_argument("--dice", type=int, default=6)
    ap.add_argument("--arms", default="sw-2,sw-1,sw0,sw+1,base")
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    rows = []
    try:
        rows = [json.loads(x) for x in open(a.out)]
    except FileNotFoundError:
        pass
    s0, ns = map(int, a.seeds.split(":"))
    boards = [(f, s) for f in RF.FIEFS for s in range(s0, s0 + ns)]
    probed = {(r["f"], r["s"]): r for r in rows if r["t"] == "board"}
    done = {(r["f"], r["s"], r["arm"], r["k"]) for r in rows if r["t"] == "branch"}
    arms = a.arms.split(",")
    with ProcessPoolExecutor(a.workers) as ex, open(a.out, "a") as fh:
        def put(futs):
            for fu in as_completed(futs):
                r = fu.result()
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                rows.append(r)
                if r["t"] == "board":
                    probed[r["f"], r["s"]] = r
        put([ex.submit(probe, b) for b in boards if b not in probed])
        jobs, skipped = [], []
        for f, s in boards:
            p = probed[(f, s)]
            if not p["switch"]:
                skipped.append((f, s, "no army plan"))
                continue
            Sy, Ss, T = p["switch"]
            fy = max(1560, Sy - 2)
            site = [fy, 2, f]
            if p["first"] and p["first"][0] < fy * 4 + 2:
                skipped.append((f, s, "struck before the fork"))
                continue
            for arm in arms:
                pin = (dict(T=T, Y=Sy + int(arm[2:])) if arm.startswith("sw") else
                       dict(T=T, Y=Sy + int(arm[4:])) if arm.startswith("plan") else None)
                for k in range(a.dice):
                    if (f, s, arm, k) not in done:
                        jobs.append((f, s, site, arm, k, pin))
        random.Random(3).shuffle(jobs)
        print(f"boards {len(boards)}, skipped {len(skipped)} {skipped}, branches {len(jobs)}", flush=True)
        put([ex.submit(branch, j) for j in jobs])


if __name__ == "__main__":
    main()
