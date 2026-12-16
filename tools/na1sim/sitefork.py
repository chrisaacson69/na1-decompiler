"""sitefork.py - the engine question's step 2 (2026-12-16, the `engine` branch): at every one-fief strike, what each
choice is worth when the current player plays everything after it, and whether a cheap read a year or two in ranks
the choices the way the full game does.

Sites are chosen before any outcome is seen (the optimizer's curse, #159): every turn on which the base player
attacked while holding one fief, on a fixed set of boards (rulefork's quieted dice: the play, machine and merchant
rngs reseeded every season from (start, seed, year, season)). At each site, ARMS for that one turn, then the base
player in every branch (on-policy), over K dice streams:
  strike     the base player's own turn (it attacks);
  wait       the attack declined for that turn (best_attack and coord_act find nothing), the turn goes to the rest of
             the ladder; the base player decides again next season;
  line       #158's situational hold (expand.HOLD_PRICE) from the site until our next attack, then off;
  reinforce  the strike, and the next season the striker Moves its men over its own line (own_need: the capital
             line is what it spends) into the prize, up to what the prize lacks of its hold line.
The site turn itself is reseeded by k before it is played (rulefork reseeds after it, which would give the strike's
own battle one draw in every stream), with the same dice in every arm.

A branch row: f, s, site, arm, k, won, unified (tick), fatal, held (per season tick: fiefs held at our first turn),
yr (long_game's yearly rows from the site's year, for the eval reads), conq (our attacks after the site: tick, src,
tgt, men, won), ok (the arm did what it says at the site: attacked or not, moved or not).

From tools/:
  py -3.14 -m na1sim.sitefork OUT.jsonl --seeds 8000:4 --dice 6 --arms strike,wait,line,reinforce [--workers 12]
Resumable (boards probed and branches done are skipped)."""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import rulefork as RF

FIEFS = RF.FIEFS
FLAGS = ["--skill", "3", "--preset", "best", "--recover", "1"]      # the #151 preset at skill 3 (HIRE_EMPTY default)
SF = {}


def _install():
    """Once per worker: rulefork's hooks (the season reseed, the turn record, the site's reseed after it) and ours
    around expand_policy (the arm at the site, the per-season record, the yearly rows)."""
    from . import expand as X, long_game as L, memmap as M
    if SF.get("hooked"):
        return
    SF["hooked"] = True
    RF.BASE_FLAGS = FLAGS
    RF._hooks()
    o_policy, o_best, o_coord = X.expand_policy, X.best_attack, X.coord_act

    def here(m, idx):
        return [m.r16(M.CURRENT_GAME_YEAR), m.season, idx]

    def best_attack(m, idx):
        if SF["arm"] == "wait" and here(m, idx) == SF["site"]:
            return None
        return o_best(m, idx)

    def coord_act(m, idx, rng):
        if SF["arm"] == "wait" and here(m, idx) == SF["site"]:
            return False
        return o_coord(m, idx, rng)
    X.best_attack, X.coord_act = best_attack, coord_act

    def policy(m, idx, rng):
        key = here(m, idx)
        t = key[0] * 4 + key[1]
        if SF["owner"] is None:
            SF["owner"] = m.fief_owner(SF["f"])
        me = SF["owner"]
        mine = X.owned(m, me)
        if t not in SF["held"]:
            SF["held"][t] = len(mine)
        site = SF["site"]
        at_site = site is not None and key == site
        if at_site:                                 # the site turn on stream k's dice, the same in every arm
            base = RF._k(SF["f"], SF["s"], tuple(site), SF["k"], "pre")
            rng.seed(base + 1)
            m.rng.seed(base + 2)
            RF._merch(m, base + 3)
            if SF["arm"] == "line":
                SF["line_on"] = True
        nconq = len(X.CONQ)
        took = None
        if (SF["arm"] == "reinforce" and SF["prize"] is not None and site and t == site[0] * 4 + site[1] + 1
                and idx == site[2] and m.fief_owner(SF["prize"]) == me):
            # the men over the striker's own line (own_need; the capital line is what the move spends), up to what
            # the prize lacks of its hold line
            spare = m.r16(m.fief(idx) + M.F_MEN) - X.own_need(m, idx)
            short = X.hold_line(m, SF["prize"], me) - m.r16(m.fief(SF["prize"]) + M.F_MEN)
            send = min(spare, short)
            took = X.move_men(m, idx, SF["prize"], send) if send >= 10 else 0
            SF["ok"]["moved"] = took
        if not took:
            was = X.HOLD_PRICE
            X.HOLD_PRICE = 1 if SF["line_on"] else was
            try:
                o_policy(m, idx, rng)
            finally:
                X.HOLD_PRICE = was
        new = X.CONQ[nconq:]
        for c in new:                               # tick, src, tgt, men, won, fiefs held at the attack's turn
            SF["conq"].append([c[0] * 4 + c[1], c[2], c[3], c[4], bool(c[5]), c[7] - int(bool(c[5]))])
            SF["line_on"] = False                   # line: off after our next attack
        if at_site:
            SF["ok"]["attacked"] = bool(new)
            if new:
                SF["prize"] = new[0][3] if new[0][5] else None
        if idx == SF["f"] and m.season == 3:        # long_game's yearly row, computed as it does (pol, line 262)
            n = m.r16(M.SCENARIO_FIEF_COUNT)
            live = [i for i in range(n) if m.province_ai_state(i) != M.EMPTY]
            age = m.r8(m.fief_daimyo(SF["f"]) + M.D_AGE) if m.fief_owner(SF["f"]) == me else None
            bill, exposed, held = X.army_bill(m, me)
            mine = X.owned(m, me)
            men = sum(m.r16(m.fief(i) + M.F_MEN) for i in mine)
            ai = [i for i in live if m.fief_owner(i) != me]
            SF["yr"].append((m.r16(M.CURRENT_GAME_YEAR), held, len(live), len({m.fief_owner(i) for i in live}),
                             age, exposed, bill, men) + L.economy(m, me, mine, ai, live))
    X.expand_policy = policy


def _play(f, s, arm, site, k):
    _install()
    SF.update(f=f, s=s, arm=arm, site=site, k=k, owner=None, held={}, conq=[], yr=[], ok={}, prize=None,
              line_on=False)
    fatal = RF._game(f, s, "base", site=site, k=k)
    return fatal


def probe(job):
    """A board's sites: every turn of the base player's quieted game on which it attacked holding one fief."""
    f, s = job
    _play(f, s, "strike", None, -1)
    sites = [[c[0] // 4, c[0] % 4, c[1]] for c in SF["conq"] if c[5] == 1]     # held one fief at the attack itself
    seen, out = set(), []
    for x in sites:                                 # one site a turn (a fief attacks once a season)
        if tuple(x) not in seen:
            seen.add(tuple(x))
            out.append(x)
    return dict(t="board", f=f, s=s, sites=out, won=RF.ST["won"])


def branch(job):
    f, s, site, arm, k = job
    fatal = _play(f, s, arm, site, k)
    y0 = site[0]
    return dict(t="branch", f=f, s=s, site=site, arm=arm, k=k, won=RF.ST["won"],
                fatal=fatal and fatal.get("cause"), held=sorted(SF["held"].items()),
                yr=[list(r) for r in SF["yr"] if r[0] >= y0 - 1], conq=SF["conq"], ok=SF["ok"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--seeds", default="8000:4")
    ap.add_argument("--dice", type=int, default=6)
    ap.add_argument("--arms", default="strike,wait,line,reinforce")
    ap.add_argument("--max-sites", type=int, default=0, help="0: every site found")
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    rows = []
    try:
        rows = [json.loads(x) for x in open(a.out)]
    except FileNotFoundError:
        pass
    s0, ns = map(int, a.seeds.split(":"))
    boards = [(f, s) for f in FIEFS for s in range(s0, s0 + ns)]
    probed = {(r["f"], r["s"]): r for r in rows if r["t"] == "board"}
    done = {(r["f"], r["s"], tuple(r["site"]), r["arm"], r["k"]) for r in rows if r["t"] == "branch"}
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
        sites = [(f, s, x) for f, s in boards for x in probed[(f, s)]["sites"]]
        random.Random(2).shuffle(sites)
        if a.max_sites:
            sites = sites[:a.max_sites]
        print(f"boards {len(boards)}, sites {len(sites)}, branches {len(sites) * len(arms) * a.dice}", flush=True)
        put([ex.submit(branch, (f, s, x, arm, k)) for f, s, x in sites for arm in arms for k in range(a.dice)
             if (f, s, tuple(x), arm, k) not in done])


if __name__ == "__main__":
    main()
