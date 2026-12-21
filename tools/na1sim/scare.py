"""The scare: take an AI capital by making its lord flee, not by beating its army (#161).

Chris, 2026-12-20, from OriArrow's skill-5 speedrun (YouTube Zt13roJruC0): Assign the army 3/95/2, send a
cavalry-heavy force smaller than the garrison, and stand the cavalry next to the castle; the lord flees and
the fief is ours with most of the men we sent. Three ROM facts make it work:

- the defender CLUSTERS around his commander only when the attacker out-strengths him ($8EF5, the 40%-scored
  army totals); a weaker attacker gets a scatter: his commander on the seat, the rest random-dropped ($99D2),
  wandering only into free adjacent cells ($A8CF), so the castle is often reachable unopposed;
- an AI lord in his capital with an owned neighbour to flee to flees ($A84D) when 2 x his commander's men <
  the men of the enemy units ADJACENT to him ($A7E5: raw men, no skill scale): 95% cavalry over 2 x his
  commander's share of the garrison is enough, and it never has to fight;
- the battle is lost only when our commander dies, so he is kept away from every enemy and the small gun
  unit stands in the way (Chris: "its job is pure interference to buy time").

The gamble is priced by route geometry (`routes`, terrain only): the steps from the attacker's entry strip
to a cell next to the castle. A 1-step route won the first strike 80-86%; 2 steps ~69%; more, rarely.
The strike risks the home fief (it sends ~0.85 x the garrison, most of our men), so it is a trade for the
skills where the preset stalls: at skill 2 the preset already wins ~90% and the rule cost 87 of 960
games; at skills 3-4 the 1-step gamble won +67 of 1,920 and +22 of 2,880 (ledger #161).

Flag: @expand.SCARE=1 (expand_policy calls `turn` first). Honest about commands: an Assign spends the
season, and the strike comes in a later War season; FREE_ASSIGN=1 replays the scratchpad race, which
Assigned and attacked in one turn and put the old split back for free (not legal play; kept to tie the
port to the race rows). Regenerate the route table: py -3.14 -m na1sim.scare --routes
"""
import json
import os

from . import memmap as M, strike as S, tactical as T

SEND = 0.85                 # men sent, x the target's garrison (under it: the scatter)
SPLIT = (3, 95, 2, 0, 0)    # commander, cavalry (the striker), guns (the blocker)
RICE_DAYS = 3               # rice = (route steps + RICE_DAYS) days x ceil(men / 30)
MAX_STEPS = 1               # the gamble only on routes this short
FROM_SKILL = 3              # never below this skill: the preset's own path wins there (#161)
FREE_ASSIGN = False         # the race's model: Assign + War in one turn, old split restored after
ASSIGN_PRICE = 1            # Assign only if the gold left after its 30 still carries every man to War (Chris, #161)
RESTORE = 0                 # 1: after a strike, home spends a season re-Assigning the split it had before (#161 dig)

ROUTES_FILE = os.path.join(os.path.dirname(__file__), "scare_routes.json")
_ROUTES = {}
LOG = []                    # (year, season, src, tgt, men, rice, won) per strike; ("assign", ...) per Assign


def routes():
    if not _ROUTES:
        for r in json.load(open(ROUTES_FILE)):
            _ROUTES[(r["src"], r["tgt"])] = r["steps"]
    return _ROUTES


def split_for(m, idx):
    """SPLIT scaled to the fief's row total (Assign only moves points between rows)."""
    tot = sum(m.r8(M.PROVINCE_UNIT_TYPE_PCT + idx * 5 + i) for i in range(5))
    a, c = max(1, tot * SPLIT[0] // 100), tot * SPLIT[2] // 100
    return [a, tot - a - c, c, 0, 0]


def split_ready(m, idx):
    return [m.r8(M.PROVINCE_UNIT_TYPE_PCT + idx * 5 + i) for i in range(5)] == split_for(m, idx)


def targets(m, idx, gold_spare):
    """[(T, men, his commander's men, garrison)] cheapest garrison first: AI capitals next to idx whose lord
    owns another fief bordering T (somewhere to flee), on a route of <= MAX_STEPS, where men = SEND x
    garrison leaves home a man, puts cavalry over 2 x his commander, and fits in `gold_spare` (War
    carries gold = men)."""
    from . import reaction
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    ours = m.r16(m.fief(idx) + M.F_MEN)
    out = []
    for t in reaction.enemy_neighbours(m, idx):
        if m.province_ai_state(t) != 0 or not m.is_capital(t):
            continue
        lord = m.fief_owner(t)
        if not any(b < n and b != t and m.fief_owner(b) == lord and m.province_ai_state(b) != M.EMPTY
                   for b in m.neighbor_rows.get(t, [])):
            continue
        if routes().get((idx, t), 99) > MAX_STEPS:
            continue
        dmen = m.r16(m.fief(t) + M.F_MEN)
        men = max(2, int(dmen * SEND))
        cmd = dmen * m.r8(M.PROVINCE_UNIT_TYPE_PCT + t * 5) // 100
        if men > ours - 1 or men * SPLIT[1] // 100 <= 2 * cmd or men > gold_spare:
            continue
        out.append((t, men, cmd, dmen))
    return sorted(out, key=lambda x: x[3])


def _old(m, struck=True):
    """{fief: the split it had before the scare's Assign}, kept on the game's memory (one game per m):
    struck=False the Assigns not yet followed by a strike, True those a strike has used (RESTORE's list)."""
    key = "_scare_old" if struck else "_scare_assigned"
    if not hasattr(m, key):
        setattr(m, key, {})
    return getattr(m, key)


def turn(m, idx, rng):
    """expand_policy's first call under SCARE: True if the scare spent this fief's turn."""
    from . import expand as X, vmprims as P
    if m.skill < FROM_SKILL or m.province_ai_state(idx) != M.PLAYER_DIRECT:
        return False
    one = len(X.owned(m, m.fief_owner(idx))) == 1
    if RESTORE and idx in _old(m) and not (one and _due(m, idx)):
        old = _old(m).pop(idx)
        if split_ready(m, idx) and P.driver_assign(m, idx, old):
            LOG.append(("restore", m.r16(M.CURRENT_GAME_YEAR), m.season, idx))
            return True
    if not one:
        return False
    war = m.season in X.SEASONS
    if FREE_ASSIGN and not war:
        return False
    if war and X._sealed(m, lambda: X.best_attack(m, idx)):
        return False                        # the preset attacks this turn: let it
    f = m.fief(idx)
    gold = m.r16(f + M.F_GOLD)
    ready = split_ready(m, idx)
    if FREE_ASSIGN or not ready:
        if gold < 30 or not P.assign_reachable(m, idx, split_for(m, idx)):
            return False
        got = targets(m, idx, gold - 30)
    else:
        got = targets(m, idx, gold)
    if not got:
        return False
    t, men = got[0][0], got[0][1]
    year = m.r16(M.CURRENT_GAME_YEAR)
    if not FREE_ASSIGN and not ready:       # the Assign is this season's command; the strike comes later
        men_home = m.r16(f + M.F_MEN)
        if ASSIGN_PRICE and gold - 30 < men_home:   # War carries gold = men: the fee would cap a full attack
            return False
        old = [m.r8(M.PROVINCE_UNIT_TYPE_PCT + idx * 5 + i) for i in range(5)]
        if P.driver_assign(m, idx, split_for(m, idx)):
            _old(m, False)[idx] = old
            LOG.append(("assign", year, m.season, idx, t, gold, men_home))
            return True
        return False
    if not war:
        return False
    if idx in _old(m, False):
        _old(m)[idx] = _old(m, False).pop(idx)
    won = strike(m, idx, rng, t, men)
    LOG.append((year, m.season, idx, t, men, won))
    return True


def _due(m, idx):
    """A strike is ready to go from idx this turn (split ready, a target, a War season, the preset idle)."""
    from . import expand as X
    if m.season not in X.SEASONS or not split_ready(m, idx):
        return False
    if X._sealed(m, lambda: X.best_attack(m, idx)):
        return False
    return bool(targets(m, idx, m.r16(m.fief(idx) + M.F_GOLD)))


def strike(m, idx, rng, t, men):
    """War on t, unled, with `men` and (steps + RICE_DAYS) days of rice, fought with Guard. True if t is ours."""
    from . import expand as X, vmprims as P
    f = m.fief(idx)
    base = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
    old = [m.r8(base + i) for i in range(5)]
    if FREE_ASSIGN:                         # the race's model (the 30 gold is debited even when unchanged)
        if m.r16(f + M.F_GOLD) >= 30 and P.assign_reachable(m, idx, split_for(m, idx)):
            P.commit_arms_record(m, idx, split_for(m, idx), 0)
            m.w16(f + M.F_GOLD, m.r16(f + M.F_GOLD) - 30)
    keep = X.HIDE
    X.HIDE = True
    try:
        rice = (routes().get((idx, t), 2) + RICE_DAYS) * -(-men // 30)
        won = X.player_war(m, idx, t, men, rice, False, rng=rng, fought=True, doctrine=Guard)
    finally:
        X.HIDE = keep
        if FREE_ASSIGN:
            for i in range(5):
                m.w8(base + i, old[i])
    return bool(won) and m.fief_owner(t) == m.fief_owner(idx)


# --- the battle: Guard --------------------------------------------------------------------------------

def _foes(m, es):
    return {S._cell(m, es, s): s for s in range(5) if m.is_unit_present(es, s)}


def _free(m, c):
    return 0 <= c[0] < 11 and 0 <= c[1] < 5 and not T.is_map_cell_blocked(m, *c) and not T.is_any_unit_at_tile(m, *c)


def _steps(m, src, blocked):
    """Steps from src over unblocked cells, `blocked` cells reachable but not passed through."""
    dist, frontier = {src: 0}, [src]
    while frontier:
        nxt = []
        for c in frontier:
            for n in S.NB[c]:
                if n in dist or T.is_map_cell_blocked(m, *n):
                    continue
                dist[n] = dist[c] + 1
                if n not in blocked:
                    nxt.append(n)
        frontier = nxt
    return dist


class Guard(S.Charge):
    """The speedrunner's doctrine. Deploy: our commander on the strip cell farthest from every enemy unit, the
    striker (the largest other unit: the 95% cavalry) on the strip cell nearest the enemy lord, the rest beside
    our commander. Each day: the commander steps to the neighbour that is best by the sorted steps of every
    enemy to it (counted around our units), whenever strictly better; the striker never attacks, it walks
    around every unit to a free cell next to the lord and stands there (the flee test); the others never
    attack either, they stand on a shortest path from the enemy nearest our commander to him."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.striker = None

    def deploy(self, m):
        side = m.cur_combat_side
        es = side ^ 1
        T.set_combat_arena_rect_by_approach(m)
        strip = [c for c in S.CELLS if T.is_coord_in_combat_rect(m, *c) and not T.is_map_cell_blocked(m, *c)
                 and not T.tile_blocked_for_placement(m, *c) and not T.is_any_unit_at_tile(m, *c)]
        if not strip or not m.is_unit_present(es, 0):
            T.ai_place_combat_units_random_or_smart(m, T.set_combat_arena_rect_by_approach(m))
            return
        target = S._cell(m, es, 0)
        dt = S._distances(m, target)
        dfo = [S._distances(m, f) for f in _foes(m, es)]
        threat = lambda c: min(d.get(c, 99) for d in dfo)
        present = [s for s in range(1, 5) if m.is_unit_present(side, s)]
        self.striker = max(present, key=lambda s: m.r16(m.unit_strength_ptr(side, s)), default=None)
        plan = {}
        if m.is_unit_present(side, 0):
            plan[0] = max(strip, key=lambda c: (threat(c), -dt.get(c, 99), c))
        left = [c for c in strip if c not in plan.values()]
        if self.striker is not None and left:
            plan[self.striker] = min(left, key=lambda c: (dt.get(c, 99), c))
            left.remove(plan[self.striker])
        home = plan.get(0)
        for s in present:
            if s == self.striker or not left:
                continue
            c = min(left, key=lambda c: (0 if home and c in S.NB[home] else 1, -threat(c), c))
            plan[s] = c
            left.remove(c)
        for slot in range(5):
            if slot in plan:
                m.cur_combat_unit_slot = slot
                if not T.commit_unit_dest_tile_if_valid(m, *plan[slot]):
                    for c in list(left):
                        if T.commit_unit_dest_tile_if_valid(m, *c):
                            left.remove(c)
                            break
        self.log.append(dict(target=target, plan=plan))

    def act(self, m, day, slot):
        side = m.cur_combat_side
        es = side ^ 1
        if not m.is_unit_present(es, 0):
            return None
        foes = _foes(m, es)
        if slot == 0:                       # Chris (the Mikawa invasion): one step away buys the striker a day
            here = S._cell(m, side, 0)
            ours = {S._cell(m, side, s) for s in range(1, 5) if m.is_unit_present(side, s)}
            dfo = [_steps(m, f, ours) for f in foes]
            score = lambda c: tuple(sorted(d.get(c, 99) for d in dfo))
            best = max(((score(n), n) for n in S.NB[here] if _free(m, n)), default=None)
            if best and best[0] > score(here):
                return ("move",) + best[1]
            return ("pass",)
        if slot == self.striker:
            return self._scare(m, side, es, slot, foes)
        if self.striker is None or not m.is_unit_present(side, 0):
            return super().act(m, day, slot)
        home = S._cell(m, side, 0)
        return self._block(m, S._cell(m, side, slot), home, S._distances(m, home), foes)

    def _scare(self, m, side, es, slot, foes):
        """Beside the lord at full strength when he checks ($A7E5): never attack, route around every unit."""
        lord = S._cell(m, es, 0)
        here = S._cell(m, side, slot)
        if here in S.NB[lord]:
            return ("pass",)
        ours = {S._cell(m, side, s) for s in range(5) if m.is_unit_present(side, s)} - {here}
        walls = set(foes) | ours
        goals = [n for n in S.NB[lord] if _free(m, n)]
        if not goals:
            return ("pass",)
        best = None
        for g in goals:
            d = _steps(m, g, walls)
            for n in S.NB[here]:
                if _free(m, n) and n in d and (best is None or d[n] < best[0]):
                    best = (d[n], n)
        if best is not None and best[0] < 99:
            return ("move",) + best[1]
        return ("pass",)

    def _block(self, m, here, home, dh, foes):
        """The gun unit (Chris: pure interference): stand on a shortest path from the enemy nearest our
        commander to him, the one we reach soonest (ties: nearer the enemy); hold once on it."""
        if not foes:
            return ("pass",)
        e = min(foes, key=lambda f: (dh.get(f, 99), f))
        de = S._distances(m, e)
        total = dh.get(e, 99)
        path = [c for c in S.CELLS if c != e and c != home and de.get(c, 99) + dh.get(c, 99) == total
                and not T.is_map_cell_blocked(m, *c)]
        if here in path:
            return ("pass",)
        dme = S._distances(m, here)
        cands = [c for c in path if not T.is_any_unit_at_tile(m, *c)]
        if not cands:
            return ("pass",)
        goal = min(cands, key=lambda c: (dme.get(c, 99), de.get(c, 99), c))
        dg = S._distances(m, goal)
        steps = [n for n in S.NB[here] if _free(m, n) and dg.get(n, 99) < dg.get(here, 99)]
        if steps:
            return ("move",) + min(steps, key=lambda n: (dg.get(n, 99), n))
        return ("pass",)


# --- the route table ------------------------------------------------------------------------------------

EDGE = {0: "-", 1: "N", 2: "S", 3: "W", 4: "E"}


def route(src, tgt, seed=5000):
    """For src attacking tgt: the entry strip (set_combat_arena_rect_by_approach $9675, by strategic-map
    bearing) and the fewest steps from a placeable strip cell to a cell next to the castle. Terrain only."""
    from . import setup
    m = setup.build_board(skill=4, seed=seed, player_fief=src)
    m.selected, m.defending = src, tgt
    m.cur_combat_side = 0
    edge = T.set_combat_arena_rect_by_approach(m)
    castle = [(x, y) for x in range(11) for y in range(5) if T.read_map_cell(m, x, y) & 32]
    strip = [c for c in S.CELLS if T.is_coord_in_combat_rect(m, *c) and not T.is_map_cell_blocked(m, *c)
             and not T.tile_blocked_for_placement(m, *c)]
    best = 99
    for cs in castle:
        d = S._distances(m, cs)
        for c in strip:
            if c in d:
                best = min(best, max(0, d[c] - 1))
    near = sum(1 for c in strip if any(S._distances(m, cs).get(c, 99) - 1 <= 2 for cs in castle))
    return dict(src=src, tgt=tgt, edge=EDGE[edge], castle=castle, strip=len(strip), steps=best, strip_within_2=near)


def build_routes():
    from . import setup
    m = setup.build_board(skill=4, seed=5000, player_fief=0)
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    return [route(src, tgt) for tgt in range(n) for src in m.neighbor_rows.get(tgt, []) if src < n and src != tgt]


if __name__ == "__main__":
    import sys
    if "--routes" in sys.argv:
        rows = build_routes()
        json.dump(rows, open(ROUTES_FILE, "w"))
        for r in sorted(rows, key=lambda r: (r["tgt"], r["steps"])):
            print(f"{r['tgt']:2} <- {r['src']:2}  {r['edge']}  castle {r['castle']}  strip {r['strip']:2}  steps {r['steps']}")
