"""timeline.py - a game's macro timeline: every clan's fiefs, men, gold, rice, output and harvest each season, our
idle men, and the events between (2026-12-04).

Chris: *charts of army size, total economy (sum of harvests) vs the other AIs, maybe this helps discover the stalls.
Do we beat neighbours to an economy, but then not branch out? Does the AI get lucky and inherit a bunch from a dead
lord? Are there more cases where we are sitting on idle men? … like the graphs in RTS games (Age of Empires) that show
common metrics over time, with highlights such as battles and random events.*

Plays one raced game (dicerace.run: the same player, board and dice as a race row) and records, from hooks on the
game's own functions (no game logic is changed; the planner's forecasts are excluded via trace.Spy's depth):
  seasons: at each season's end, per clan (owner id): fiefs, men, gold, rice, output, wealth; the Fall harvest
           (gold + rice gained, per clan); for us: idle men = sum over our fiefs of max(0, men - own_need), the keep
           (sum of own_need), and our lord's age;
  events:  battle (attacker and defender fief and clan, men committed, defender men, sma = skill, morale, arms of
           the attacking then defending fief, the defender's gold and rice (#137: the bribe gate), won), the season's event
           (typhoon / plague / uprising: the fiefs hit, by the fields that changed), death (a clan's capital
           vacated, with its fiefs), and succession (each vacated fief's new clan: inherited by a neighbour,
           or a new clan).
From tools/:
  py -3.14 -m na1sim.timeline OUT.json --race RACE.jsonl --pick old-age:12,won:6 [--arm base] [--workers 18]
  py -3.14 -m na1sim.timeline OUT.json --game F:S:D [--game ...]
"""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor

BASE = "--recover 1"
TURN = ("GOLD", "RICE", "MEN", "WEALTH", "LOYALTY", "HEADER", "SKILL", "MORALE")   # each turn of ours: the fief, then these before it
DETAIL = ("MEN", "GOLD", "RICE", "WEALTH", "LOYALTY", "HEADER", "OUTPUT", "TOWN", "MORALE")   # + own_need, per fief of ours
R = {}


def _hooks():
    from . import game, tactical, trace, memmap as M, expand as X
    if R.get("hooked"):
        return
    R["hooked"] = True
    spy = trace.Spy()                             # its forecast.held patch counts the depth; never switched on
    live = lambda: not spy.depth
    from . import predlog
    predlog.install(R, live)                      # #145: the planner's predictions, scored by predlog

    def snap(m):
        n = m.r16(M.SCENARIO_FIEF_COUNT)
        return [(m.fief_owner(i), m.province_ai_state(i), m.r16(m.fief(i) + M.F_MEN), m.r16(m.fief(i) + M.F_OUTPUT),
                 m.r16(m.fief(i) + M.F_WEALTH)) for i in range(n)]

    def when(m):
        return [m.r16(M.CURRENT_GAME_YEAR), m.season]

    for name, mod in (("resolve_siege", game), ("run_tactical_battle", tactical)):
        def make(orig):
            def battle(m, rng=None, *a, **k):
                if not live() or R.get("in_battle"):
                    return orig(m, rng, *a, **k)
                atk, deff = m.selected, m.defending
                ao, do = m.fief_owner(atk), m.fief_owner(deff)
                men, dmen = m.r16(M.WAR_ATTACKER_MEN), m.r16(m.fief(deff) + M.F_MEN)
                sma = [m.r16(m.fief(i) + o) for i in (atk, deff) for o in (M.F_SKILL, M.F_MORALE, M.F_ARMS)]
                dgold, drice = m.r16(m.fief(deff) + M.F_GOLD), m.r16(m.fief(deff) + M.F_RICE)   # #137: the bribe gate
                R["in_battle"] = True
                try:
                    r = orig(m, rng, *a, **k)
                finally:
                    R["in_battle"] = False
                won = m.fief_owner(deff) == ao
                R["ev"].append(when(m) + ["battle", dict(a=atk, d=deff, ao=ao, do=do, men=men, dmen=dmen, sma=sma,
                                                         dgold=dgold, drice=drice, won=won,
                                                         left=m.r16(m.fief(deff) + M.F_MEN) if won else None)])
                return r
            return battle
        setattr(mod, name, make(getattr(mod, name)))

    o_h = game.harvest_fief

    def harvest(m, idx, rng):
        if not live():
            return o_h(m, idx, rng)
        f = m.fief(idx)
        g0, r0 = m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE)
        out = o_h(m, idx, rng)
        R["harv"][m.fief_owner(idx)] = R["harv"].get(m.fief_owner(idx), 0) + \
            max(0, m.r16(f + M.F_GOLD) - g0) + max(0, m.r16(f + M.F_RICE) - r0)
        return out
    game.harvest_fief = harvest
    o_ev = game.events

    def events(m, season, rng):
        a = snap(m)
        out = o_ev(m, season, rng)
        b = snap(m)
        hit = []
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                kind = ("taken" if x[0] != y[0] else "plague" if y[2] < x[2] and y[3] < x[3]
                        else "typhoon" if y[3] < x[3] or y[4] < x[4] else "uprising")
                hit.append(dict(f=i, o=x[0], to=y[0], kind=kind, men=[x[2], y[2]], out=[x[3], y[3]]))
        if hit:
            R["ev"].append(when(m) + ["event", hit])
        return out
    game.events = events
    o_nd = game.natural_death

    def death(m, rng):
        a = snap(m)
        out = o_nd(m, rng)
        b = snap(m)
        dead = {}
        for i, (x, y) in enumerate(zip(a, b)):
            if x[1] != M.EMPTY and y[1] == M.EMPTY:
                dead.setdefault(x[0], []).append(i)
        for o, fs in dead.items():
            R["ev"].append(when(m) + ["death", dict(o=o, fiefs=fs)])
        R["vacated"] = {i: o for o, fs in dead.items() for i in fs}
        return out
    game.natural_death = death
    o_po = game.process_ownerless

    def ownerless(m, rng):
        before = set(game.living_factions(m))
        empty = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) == M.EMPTY]
        out = o_po(m, rng)
        for i in empty:
            to = m.fief_owner(i)
            R["ev"].append(when(m) + ["succession", dict(f=i, frm=R.get("vacated", {}).get(i), to=to,
                                                         how="inherited" if to in before else "new clan")])
        R["vacated"] = {}
        rec_season(m)
        return out
    game.process_ownerless = ownerless
    from . import policy
    o_pp = policy.plan_policy

    def plan_policy(fief, plan, tail=policy.expand_policy):     # our commands, each turn (as diverge.py)
        inner = o_pp(fief, plan, tail)

        def play(m, idx, rng):
            f = m.fief(idx)
            pre = [m.r16(f + getattr(M, "F_" + k)) for k in TURN]
            predlog.at_turn(m, idx, R)
            spy.on, spy.log = True, []
            try:
                inner(m, idx, rng)
            finally:
                spy.on = False
            predlog.after_turn(m, idx, R)
            R["cmd"].append(spy.log[:] or ["nothing"])
            R["turns"].append([idx] + pre)
        return play
    policy.plan_policy = plan_policy

    def rec_season(m):
        n = m.r16(M.SCENARIO_FIEF_COUNT)
        clans = {}
        for i in range(n):
            if m.province_ai_state(i) == M.EMPTY:
                continue
            f, o = m.fief(i), m.fief_owner(i)
            c = clans.setdefault(o, [0, 0, 0, 0, 0, 0])
            for j, v in enumerate((1, m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE),
                                   m.r16(f + M.F_OUTPUT), m.r16(f + M.F_WEALTH))):
                c[j] += v
        me = R["me"]
        mine = [i for i in range(n) if m.province_ai_state(i) != M.EMPTY and m.fief_owner(i) == me]
        need = {i: X.own_need(m, i) for i in mine}
        idle = sum(max(0, m.r16(m.fief(i) + M.F_MEN) - need[i]) for i in mine)
        age = m.r8(m.daimyo(me) + M.D_AGE) if mine else None
        R["seasons"].append(dict(y=m.r16(M.CURRENT_GAME_YEAR), s=m.season, c={str(k): v for k, v in clans.items()},
                                 h={str(k): v for k, v in R["harv"].items()}, idle=idle, keep=sum(need.values()),
                                 age=age, cap=[i for i in mine if m.is_capital(i)], cmd=R["cmd"], turns=R["turns"],
                                 fiefs={str(i): [m.r16(m.fief(i) + getattr(M, "F_" + k)) for k in DETAIL] + [need[i]]
                                        for i in mine}))
        R["harv"], R["cmd"], R["turns"] = {}, [], []


def play(job):
    from . import dicerace, setup, memmap as M
    f, s, d = job[:3]
    flags = job[3] if len(job) > 3 else BASE
    _hooks()
    R.update(ev=[], seasons=[], harv={}, vacated={}, cmd=[], turns=[], pred=[], act=[], mirr_t=None)
    if not dicerace._st["init"]:                  # dicerace wraps build_board for dice > 0 once per worker:
        dicerace._init()                          # let it, then wrap over it (restoring must not drop it)
    ob = setup.build_board

    def bb(*a, **k):                              # our clan id, read off the board as it is built
        m = ob(*a, **k)
        R["me"] = m.fief_owner(f)
        return m
    setup.build_board = bb
    try:
        g = dicerace.run(("base", flags, d, f, s))
    finally:
        setup.build_board = ob
    won_year = next((y[0] for y in g["yr"] if y[1] == y[2]), None)
    return dict(f=f, s=s, d=d, flags=flags, me=R["me"], won=g["won"], won_year=won_year, end=(g["fatal"] or {}).get("cause"),
                end_year=(g["fatal"] or {}).get("year"), seasons=R["seasons"], events=R["ev"], pred=R["pred"],
                act=R["act"], yr=g["yr"])


def main():
    from . import loader
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--race")
    ap.add_argument("--arm", default="base")
    ap.add_argument("--pick", default="old-age:12,won:6", help="cause:N,... (old-age, won, invaded, revolt, any)")
    ap.add_argument("--game", action="append", default=[], help="F:S:D")
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--pairs", help="ARM: replay every game of RACE where base and ARM differ, both sides")
    ap.add_argument("--both-won", type=int, default=0, help="with --pairs: also N games both sides won")
    ap.add_argument("--extra", default="", help="flags added to every game's (#146: a projection arm on the same picks)")
    a = ap.parse_args()
    jobs = [tuple(map(int, g.split(":"))) for g in a.game]
    if a.race and a.pairs:
        by = {}
        for r in map(json.loads, open(a.race)):
            by.setdefault((r["f"], r["s"], r["d"]), {})[r["arm"]] = r
        same = [k for k, v in sorted(by.items()) if "base" in v and a.pairs in v and v["base"]["won"] and v[a.pairs]["won"]]
        random.Random(4).shuffle(same)
        keys = [k for k, v in sorted(by.items()) if "base" in v and a.pairs in v and v["base"]["won"] != v[a.pairs]["won"]]
        for k in keys + same[:a.both_won]:
            jobs += [k + (by[k]["base"]["flags"],), k + (by[k][a.pairs]["flags"],)]
        a.race = None
    if a.race:
        rows = [json.loads(x) for x in open(a.race)]
        rows = [r for r in rows if r["arm"] == a.arm]
        random.Random(4).shuffle(rows)
        cause = lambda r: "won" if r["won"] else {"lord died": "old-age", "invasion": "invaded"}.get(
            (r["fatal"] or {}).get("cause"), (r["fatal"] or {}).get("cause"))
        for spec in a.pick.split(","):
            c, n = spec.split(":")
            jobs += [(r["f"], r["s"], r["d"], r["flags"]) for r in rows if c == "any" or cause(r) == c][:int(n)]
    if a.extra:
        jobs = [j[:3] + (((j[3] if len(j) > 3 else BASE) + " " + a.extra).strip(),) for j in jobs]
    with ProcessPoolExecutor(a.workers) as ex:
        games = list(ex.map(play, jobs))
    provs = loader.load_provinces()
    lords = {d.id: d.name for d in loader.load_daimyos()}
    json.dump(dict(fiefs=[p.name for p in provs], lords={str(k): v for k, v in lords.items()}, games=games),
              open(a.out, "w"), separators=(",", ":"))
    for g in games:
        print(g["f"], g["s"], g["d"], "won" if g["won"] else g["end"], len(g["seasons"]), "seasons", len(g["events"]), "events")


if __name__ == "__main__":
    main()
