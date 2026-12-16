"""earlyfork.py - the engine question, step 2 mirrored (2026-12-16, the `engine` branch): a strike EARLIER than the
base player accepts, while it holds one fief.

Sites are chosen before any outcome: on each board's quieted base game, every War season of the start fief while we
hold one fief where best_attack finds nothing (score declines every move) but some move wins the battle forecast
(player_war). Each such move is classed by what score's checks say after the forecast (_score's own logic, read
apart):
  hold      the prize is left past the tolerance (the retake risk; RISK 3's COMING-with-MIRR pass counted);
  safety    the source is left unsafe, the capital line fails, or the source's rice shield is short (the home);
  both      both; other: neither (the rice days, a gate not modelled here).
Per board and class the first such season is a site. Its move is the class's strongest (most men, then most rice),
on the cheapest target (fewest defender men). The site row records the third-party ratio: the strongest clan beside
the prize, neither ours nor its owner's, over the men sent.
Arms at the site turn, then the base player in every branch (rulefork's quieted dice, the site turn reseeded per
stream as in sitefork): strike (the move, played as best_attack's branch plays it) and base (the base player's turn).
A branch row as sitefork's, plus fatal (the game's end: invasion is the ruin channel) and, for a strike that won, post:
the prize's state after the win (fief_state) and our share against each of its enemy neighbours as the AI's pick
line reads it (X/(X+L), $949A). The probe also keeps every hold season of a board (hold_all), not run.
From tools/:
  py -3.14 -m na1sim.earlyfork OUT.jsonl --seeds 8000:4 --dice 6 [--workers 12]"""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import rulefork as RF, sitefork as SFK

SF = SFK.SF
EF = {}
CLASSES = ("hold", "safety", "both", "other")


def _classify(m, idx):
    """{class: (move, third-party ratio)} for the moves that win the forecast while score declines them all;
    None when best_attack would strike (or nothing wins)."""
    from . import expand as X, forecast, memmap as M, reaction
    owner = m.fief_owner(idx)
    if X.best_attack(m, idx):
        return None
    tol = X.RANK[X.tolerance(m, owner)]
    out = {}
    for t, men, rice, led in X.candidates(m, idx):
        risky = X.RISK and X.risk_ok(m, idx, t)
        with forecast.held(m):
            if not X.player_war(m, idx, t, men, rice, led):
                continue
            states = X.gate_empire(m, owner)
            g = X.grade(states.get(t, X.SAFE))
            hold = g > (X.RANK[X.COMING] if risky and g > tol else tol)
            fh = m.fief(idx)
            shield = m.r16(fh + M.F_MEN)
            if X.SHIELD_LINE:
                shield = min(shield, max([m.fief_men_if_provisioned(e) * 52 // 48 + 1
                                          for e in reaction.enemy_neighbours(m, idx)] or [0]))
            safety = (any(X.grade(st) > 0 for i, st in states.items() if i != t) or not X.capital_ok(m, owner)
                      or m.r16(fh + M.F_RICE) < shield)
        cls = "both" if hold and safety else "hold" if hold else "safety" if safety else "other"
        dmen = m.r16(m.fief(t) + M.F_MEN)
        key = (-dmen, men, rice)                    # the cheapest target, then the strongest move
        if cls not in out or key > out[cls][0]:
            n = m.r16(M.SCENARIO_FIEF_COUNT)
            own = m.fief_owner(t)
            third = [m.fief_men_if_provisioned(e) for e in m.neighbor_rows.get(t, [])
                     if e < n and e != t and m.province_ai_state(e) != M.EMPTY and m.fief_owner(e) not in (owner, own)]
            out[cls] = (key, [t, men, rice, bool(led)], round(max(third or [0]) / max(1, men), 3))
    return {c: (v[1], v[2]) for c, v in out.items()}


def _install():
    from . import expand as X, memmap as M
    if EF.get("hooked"):
        return
    EF["hooked"] = True
    o_policy = X.expand_policy

    def policy(m, idx, rng):                        # below sitefork's wrapper: the site turn is already reseeded
        key = [m.r16(M.CURRENT_GAME_YEAR), m.season, idx]
        me = m.fief_owner(SF["f"]) if SF.get("owner") is None else SF["owner"]
        if EF["mode"] == "branch" and EF["arm"] == "strike" and key == SF["site"]:
            t, men, rice, led = EF["move"]
            yr = key[0]
            X.LOG.append((yr, m.season, idx, t, men, rice, led))
            won = X.player_war(m, idx, t, men, rice, led, rng=rng)
            X.CONQ.append((yr, m.season, idx, t, men, bool(won), X.fief_state(m, t) if won else None,
                           len(X.owned(m, m.fief_owner(idx)))))
            EF["played"] = True
            if won:                                 # the prize after the win: its state, and our share against each
                n = m.r16(M.SCENARIO_FIEF_COUNT)    # enemy neighbour as the AI's pick line reads it ($949A: X/(X+L))
                L = m.fief_men_if_provisioned(t)
                sh = []
                for e in m.neighbor_rows.get(t, []):
                    if e < n and e != t and m.province_ai_state(e) == 0 and m.fief_owner(e) != m.fief_owner(t):
                        x = m.fief_men_if_provisioned(e)
                        sh.append([e, x, L, x * 100 // max(1, x + L)])
                EF["post"] = dict(state=X.fief_state(m, t), left=L, shares=sh)
            return
        if (EF["mode"] == "probe" and idx == SF["f"] and m.season in X.SEASONS and m.fief_owner(idx) == me
                and len(X.owned(m, me)) == 1):
            got = X._sealed(m, lambda: _classify(m, idx))
            nconq = len(X.CONQ)
            o_policy(m, idx, rng)
            if got and len(X.CONQ) == nconq:        # the base did not strike this turn after all: a site
                for c, (mv, ratio) in got.items():
                    if c not in EF["sites"]:
                        EF["sites"][c] = dict(site=key, move=mv, third=ratio)
                    if c == "hold":                 # every hold season, recorded (not run): the thin class's reserve
                        EF["hold_all"].append(dict(site=key, move=mv, third=ratio))
            return
        return o_policy(m, idx, rng)
    X.expand_policy = policy
    SFK._install()                                  # sitefork's wrapper goes on top (reseed, records)


def probe(job):
    f, s = job
    _install()
    EF.update(mode="probe", sites={}, hold_all=[], arm=None, move=None, played=False)
    SFK._play(f, s, "strike", None, -1)
    return dict(t="board", f=f, s=s, sites=EF["sites"], hold_all=EF["hold_all"], won=RF.ST["won"])


def branch(job):
    f, s, cls, site, move, arm, k = job
    _install()
    EF.update(mode="branch", sites={}, hold_all=[], arm=arm, move=move, played=False, post=None)
    fatal = SFK._play(f, s, "strike", site, k)
    return dict(t="branch", f=f, s=s, cls=cls, site=site, move=move, arm=arm, k=k, won=RF.ST["won"],
                fatal=fatal and fatal.get("cause"), played=EF["played"], post=EF["post"],
                held=sorted(SF["held"].items()),
                yr=[list(r) for r in SF["yr"] if r[0] >= site[0] - 1], conq=SF["conq"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--seeds", default="8000:4")
    ap.add_argument("--dice", type=int, default=6)
    ap.add_argument("--classes", default="hold,safety,both")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--probe-only", action="store_true")
    a = ap.parse_args()
    rows = []
    try:
        rows = [json.loads(x) for x in open(a.out)]
    except FileNotFoundError:
        pass
    s0, ns = map(int, a.seeds.split(":"))
    boards = [(f, s) for f in RF.FIEFS for s in range(s0, s0 + ns)]
    probed = {(r["f"], r["s"]): r for r in rows if r["t"] == "board"}
    done = {(r["f"], r["s"], r["cls"], r["arm"], r["k"]) for r in rows if r["t"] == "branch"}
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
        cls = a.classes.split(",")
        sites = [(f, s, c, v["site"], v["move"]) for f, s in boards for c, v in probed[(f, s)]["sites"].items()
                 if c in cls]
        count = {c: sum(1 for x in sites if x[2] == c) for c in cls}
        print(f"boards {len(boards)}, sites {len(sites)} {count}, branches {len(sites) * 2 * a.dice}", flush=True)
        if a.probe_only:
            return
        jobs = [(f, s, c, site, mv, arm, k) for f, s, c, site, mv in sites for arm in ("strike", "base")
                for k in range(a.dice) if (f, s, c, arm, k) not in done]
        random.Random(4).shuffle(jobs)
        put([ex.submit(branch, j) for j in jobs])


if __name__ == "__main__":
    main()
