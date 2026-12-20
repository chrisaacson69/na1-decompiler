"""horizon.py - how far ahead was each AI attack on us visible? (census, 2026-12-07; findings in docs/findings-2026-12-07-horizon-census.md)

Chris: the predictable misses (the attacker's pick grew; the border changed late in the year) might need a
longer prediction: save gold, or hire in the Fall, ahead of the event.

Replays raced games (timeline.play: same player, board, dice) and, after each of our fief turns, records for that
fief: men, gold, share_line, aim_keep, and the cartridge's own war choice of every enemy neighbour
(ai_vm.ai_war_aim) now and on aimed_state's look-ahead board (Summer harvest, every AI fief's biggest recruit).
Read-only: everything is computed under forecast.held, m.selected restored.

From tools/ (readers: traces/refill/hz_read.py, hz_fatal.py, hz_drop.py, plague_keep.py):
  py -3.14 -m na1sim.horizon OUT.json --race ../traces/refill/base132.jsonl --later 60 --others 60 --workers 18
"""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor

H = {}


def _hooks():
    from . import timeline, policy, expand as X, ai_vm, forecast, reaction, memmap as M
    timeline._hooks()
    if H.get("hooked"):
        return
    H["hooked"] = True
    o_pp = policy.plan_policy                    # already timeline's wrap

    def plan_policy(fief, plan, tail=policy.expand_policy):
        inner = o_pp(fief, plan, tail)

        def play(m, idx, rng):
            inner(m, idx, rng)
            try:
                rec(m, idx)
            except Exception as e:               # a census must never change the game
                H["err"] = H.get("err", 0) + 1
                H["last_err"] = repr(e)
        return play
    policy.plan_policy = plan_policy

    def rec(m, idx):
        nbs = reaction.enemy_neighbours(m, idx)
        if not nbs:
            return
        sel = m.selected
        f = m.fief(idx)
        try:
            now = [ai_vm.ai_war_aim(m, e) for e in nbs]
            with forecast.held(m):
                if m.season == 1:
                    forecast.harvest_all(m)
                forecast.grow_ai(m, p=1.0)
                ahead = [ai_vm.ai_war_aim(m, e) for e in nbs]
                nb_ahead = [m.r16(m.fief(e) + M.F_MEN) for e in nbs]
            sl = X.share_line(m, idx)
            ak = X.aim_keep(m, idx)
        finally:
            m.selected = sel
        H["recs"].append(dict(
            n=len(timeline.R["ev"]), y=m.r16(M.CURRENT_GAME_YEAR), s=m.season, f=idx,
            men=m.r16(f + M.F_MEN), gold=m.r16(f + M.F_GOLD), rice=m.r16(f + M.F_RICE),
            rate=m.r16(M.GOLD_MEN_HIRE_RATE) or 50, sl=sl, ak=ak,
            nbs=nbs, nb_men=[m.r16(m.fief(e) + M.F_MEN) for e in nbs], nb_ahead=nb_ahead,
            pick_now=[e for e, a in zip(nbs, now) if a[0] == idx],
            commit_now=[e for e, a in zip(nbs, now) if a == (idx, True)],
            pick_ahead=[e for e, a in zip(nbs, ahead) if a[0] == idx],
            commit_ahead=[e for e, a in zip(nbs, ahead) if a == (idx, True)]))


def play(job):
    from . import timeline
    _hooks()
    H.update(recs=[], err=0, last_err=None)
    g = timeline.play(job)
    g["recs"], g["err"], g["last_err"] = H["recs"], H["err"], H["last_err"]
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--race", required=True)
    ap.add_argument("--later", type=int, default=60, help="invasion losses after year 1")
    ap.add_argument("--others", type=int, default=60, help="other games (won, old age), random")
    ap.add_argument("--workers", type=int, default=18)
    a = ap.parse_args()
    rows = [json.loads(x) for x in open(a.race)]
    rows = [r for r in rows if r["arm"] == "base"]
    later = [r for r in rows if not r["won"] and (r["fatal"] or {}).get("cause") == "invasion"
             and (r["fatal"].get("year") or 0) > 1]
    others = [r for r in rows if r["won"] or (r["fatal"] or {}).get("cause") == "lord died"]
    random.Random(7).shuffle(later)
    random.Random(7).shuffle(others)
    jobs = [(r["f"], r["s"], r["d"], r["flags"]) for r in later[:a.later] + others[:a.others]]
    with ProcessPoolExecutor(a.workers) as ex:
        games = list(ex.map(play, jobs))
    json.dump(dict(games=games), open(a.out, "w"), separators=(",", ":"))
    for g in games:
        print(g["f"], g["s"], g["d"], "won" if g["won"] else g["end"], len(g["recs"]), "recs", g["err"], "errs",
              g["last_err"] or "")


if __name__ == "__main__":
    main()
