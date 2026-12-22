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

The go / no-go is arithmetic (Chris, 2026-12-21: "we should be able to calculate exactly what 40% is"; `limits`):
the most men that still scatter him, and the least whose cavalry is over 2 x his commander, both from the ROM's
own formulas. We send MARGIN over the least. What is left to luck is where his units drop: he deploys first, so
`Guard` places the cavalry on the cell with the shortest way round them, and when there is no way through it
bullies: it attacks what stands in the way, since the men of a lost attack join the defender ($E03C).

The strike risks the home fief, so it is a trade for the skills where the preset stalls: at skill 2 the preset
already wins ~90% and the first rule cost 87 of 960 games (ledger #161).

Flag: @expand.SCARE=1 (expand_policy calls `turn` first). Honest about commands: an Assign spends the season,
and the strike comes in a later War season. (Commit 38814ae holds the first version: a fixed 0.85 x his
garrison, and the free-Assign model that tied it to its race.) Regenerate the route table:
py -3.14 -m na1sim.scare --routes
"""
import json
import os

from . import memmap as M, strike as S, tactical as T

MARGIN = 1.4                # cavalry sent, x the least that scares him (2 x his commander)
FLOOR = 1.25                # no strike when the scatter limit, our men or our gold hold it under this
SPLIT = (3, 95, 2, 0, 0)    # commander, cavalry (the striker), guns (the blocker)
RICE_DAYS = 3               # rice = (route steps + RICE_DAYS) days x ceil(men / 30)
MAX_STEPS = 1               # the gamble only on routes this short
FROM_SKILL = 3              # never below this skill: the preset's own path wins there (#161)
ASSIGN_PRICE = 1            # Assign only if the gold left after its 30 still carries every man to War (Chris, #161)
BULLY = 1                   # no way round to him: attack through what blocks it (0: wait for a way)
BULLY_WAIT = 0              # days to wait for a way round first
DETOUR = 4                  # a way round longer than this counts as none
MAX_FIEFS = 0               # the most fiefs we hold when a scare may fire (0: any number; 1: the first rule)
WAIT_MANY = 0               # 1: WAIT's rule once we hold two or more
KEEP_LINE = 0               # 1: with two or more, the striker leaves home its own line (expand.own_need)
WAIT = 0                    # 1: no strike while an AI still to act this season could take home behind it (`exposed`)

ROUTES_FILE = os.path.join(os.path.dirname(__file__), "scare_routes.json")
_ROUTES = {}
LOG = []                    # (year, season, src, tgt, men, fiefs held, won) per strike; ("assign", ...) per Assign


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


def deal(men, row):
    """distribute_men_into_unit_strengths $91D5: the five units an army of `men` is dealt into."""
    out = [T.pct_op(men, x) for x in row]
    out[0] = max(1, out[0])
    left, slot = men - sum(out), 0
    while left > 0:
        if row[slot % 5]:
            out[slot % 5] += 1
            left -= 1
        slot += 1
    return out


def limits(m, idx, t):
    """(most men that still scatter him, his commander's men): the AI clusters only if our 40%-scored total is
    over his ($8EF5), W the 8-stat shares of $8E5C; his commander is as $91D5 deals him."""
    keep = m.selected, m.defending, m.r16(M.BATTLE_SIDE_STR_MOD), m.r16(M.BATTLE_SIDE_STR_MOD + 2)
    m.selected, m.defending = idx, t
    try:
        T.ai_sum_battle_strength(m)
        dmen = m.r16(m.fief(t) + M.F_MEN)
        his = T.ai_score_strength_term_40pct(m, dmen, 1)
        lo, hi = 0, 2 * dmen + 2
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if T.ai_score_strength_term_40pct(m, mid, 0) <= his:
                lo = mid
            else:
                hi = mid - 1
    finally:
        m.selected, m.defending = keep[0], keep[1]
        m.w16(M.BATTLE_SIDE_STR_MOD, keep[2])
        m.w16(M.BATTLE_SIDE_STR_MOD + 2, keep[3])
    return lo, deal(dmen, [m.r8(M.PROVINCE_UNIT_TYPE_PCT + t * 5 + i) for i in range(5)])[0]


def send(cmd, cap, row):
    """The fewest men (<= cap) whose cavalry is MARGIN x (2 x cmd), else cap if it still makes FLOOR, else 0."""
    men = max(2, int(2 * cmd * MARGIN * sum(row)) // row[1])
    while men < cap and deal(men, row)[1] < 2 * cmd * MARGIN:
        men += 1
    men = min(men, cap)
    return men if men > 1 and deal(men, row)[1] >= max(2 * cmd * FLOOR, 2 * cmd + 1) else 0


def targets(m, idx, gold_spare):
    """[(T, men, his commander's men, garrison)] fewest men first: AI capitals next to idx whose lord owns
    another fief bordering T (somewhere to flee), on a route of <= MAX_STEPS, where `send` fits under the scatter
    limit, leaves home a man, and fits in `gold_spare` (War carries gold = men)."""
    from . import reaction
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    ours = m.r16(m.fief(idx) + M.F_MEN)
    row = split_for(m, idx)
    out = []
    for t in reaction.enemy_neighbours(m, idx):
        if m.province_ai_state(t) != 0 or not m.is_capital(t) or routes().get((idx, t), 99) > MAX_STEPS:
            continue
        lord = m.fief_owner(t)
        if not any(b < n and b != t and m.fief_owner(b) == lord and m.province_ai_state(b) != M.EMPTY
                   for b in m.neighbor_rows.get(t, [])):
            continue
        most, cmd = limits(m, idx, t)
        men = send(cmd, min(most, ours - 1, gold_spare), row)
        if men:
            out.append((t, men, cmd, m.r16(m.fief(t) + M.F_MEN)))
    return sorted(out, key=lambda x: x[1])


def exposed(m, idx, t, men):
    """How many AI neighbours still to act this season (m.acted) would aim at home and could commit
    (ai_vm.ai_war_aim, $949A at its most aggressive) with `men` gone and t won."""
    from . import ai_vm, forecast, reaction
    acted, me = getattr(m, "acted", ()), m.fief_owner(idx)
    f, ft = m.fief(idx), m.fief(t)
    rice = (routes().get((idx, t), 2) + RICE_DAYS) * -(-men // 30)
    sel = m.selected
    with forecast.held(m):
        for off, v in ((M.F_MEN, men), (M.F_GOLD, men), (M.F_RICE, rice)):
            m.w16(f + off, max(0, m.r16(f + off) - v))
        m.w16(ft + M.F_MEN, m.r16(ft + M.F_MEN) + men)          # the garrison stays when its lord flees ($E03C)
        m.w8(M.FIEF_TO_DAIMYO_MAP + t, me)
        m.w8(M.PROVINCE_AI_STATE + t, M.PLAYER_DIRECT)
        n = sum(ai_vm.ai_war_aim(m, e) == (idx, True) for e in reaction.enemy_neighbours(m, idx) if e not in acted)
    m.selected = sel
    return n


def turn(m, idx, rng):
    """expand_policy's first call under SCARE: True if the scare spent this fief's turn."""
    from . import expand as X, vmprims as P
    if m.skill < FROM_SKILL or m.province_ai_state(idx) != M.PLAYER_DIRECT:
        return False
    held = len(X.owned(m, m.fief_owner(idx)))
    if MAX_FIEFS and held > MAX_FIEFS:
        return False
    war, ready = m.season in X.SEASONS, split_ready(m, idx)
    if ready and not war:
        return False
    f = m.fief(idx)
    gold, ours = m.r16(f + M.F_GOLD), m.r16(f + M.F_MEN)
    # an Assign is this season's command, the strike comes later. War carries gold = men: the fee would cap a full attack
    if not ready and (gold < 30 or ASSIGN_PRICE and gold - 30 < ours
                      or not P.assign_reachable(m, idx, split_for(m, idx))):
        return False
    got = targets(m, idx, gold if ready else gold - 30)
    if got and held > 1 and KEEP_LINE:
        spare = ours - X.own_need(m, idx)
        got = [x for x in got if x[1] <= spare]
    if ready and (WAIT or held > 1 and WAIT_MANY):
        got = [x for x in got if not exposed(m, idx, x[0], x[1])]
    if not got or war and X._sealed(m, lambda: X.best_attack(m, idx)):
        return False                        # no target, or the preset attacks this turn: let it
    t, men = got[0][:2]
    year = m.r16(M.CURRENT_GAME_YEAR)
    if ready:
        won = strike(m, idx, rng, t, men)
        LOG.append((year, m.season, idx, t, men, held, won))
        return True
    if not P.driver_assign(m, idx, split_for(m, idx)):
        return False
    LOG.append(("assign", year, m.season, idx, t, gold, ours))
    return True


def strike(m, idx, rng, t, men):
    """War on t, unled, with `men` and (steps + RICE_DAYS) days of rice, fought with Guard. True if t is ours."""
    from . import expand as X
    keep = X.HIDE
    X.HIDE = True
    try:
        rice = (routes().get((idx, t), 2) + RICE_DAYS) * -(-men // 30)
        won = X.player_war(m, idx, t, men, rice, False, rng=rng, fought=True, doctrine=Guard)
    finally:
        X.HIDE = keep
    return bool(won) and m.fief_owner(t) == m.fief_owner(idx)


# --- the battle: Guard --------------------------------------------------------------------------------

def _foes(m, es):
    return {S._cell(m, es, s): s for s in range(5) if m.is_unit_present(es, s)}


def _free(m, c):
    return 0 <= c[0] < 11 and 0 <= c[1] < 5 and not T.is_map_cell_blocked(m, *c) and not T.is_any_unit_at_tile(m, *c)


def _steps(m, src, blocked):
    """Steps from src (a cell, or a list of them) over unblocked cells, `blocked` cells reachable but not
    passed through."""
    frontier = src if isinstance(src, list) else [src]
    dist = {c: 0 for c in frontier}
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
    striker (the largest other unit: the 95% cavalry) on the strip cell with the shortest way round every unit to
    a free cell next to the enemy lord (he deploys first, so his units are known), the rest beside our commander,
    none of them on that way. Each day: the commander steps to the neighbour that is best by the sorted steps of every
    enemy to it (counted around our units), whenever strictly better; the striker walks around every unit to a
    free cell next to the lord and stands there (the flee test), attacking only when there is no way round or he
    is too weak to scare (BULLY: break through, or at least leave the enemy fewer of our men); the others never
    attack, they stand on a shortest path from the enemy nearest our commander to him."""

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
        plan, left = {}, list(strip)
        walls = set(_foes(m, es))
        goals = [n for n in S.NB[target] if _free(m, n)]
        way = lambda ours: _steps(m, goals, walls | ours) if goals else {}
        clear = lambda c: True
        if self.striker is not None:
            d = way(set())
            go = plan[self.striker] = min(left, key=lambda c: (d.get(c, 99), dt.get(c, 99), c))
            left.remove(go)
            clear = lambda c: way({c}).get(go, 99) <= d.get(go, 99)    # c does not lengthen the striker's way
        if m.is_unit_present(side, 0) and left:
            plan[0] = max(left, key=lambda c: (clear(c), threat(c), -dt.get(c, 99), c))
            left.remove(plan[0])
        home = plan.get(0)
        for s in present:
            if s == self.striker or not left:
                continue
            c = min(left, key=lambda c: (not clear(c), 0 if home and c in S.NB[home] else 1, -threat(c), c))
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
            return self._scare(m, day, side, es, slot, foes)
        if self.striker is None or not m.is_unit_present(side, 0):
            return super().act(m, day, slot)
        home = S._cell(m, side, 0)
        return self._block(m, S._cell(m, side, slot), home, S._distances(m, home), foes)

    def _scare(self, m, day, side, es, slot, foes):
        """Beside the lord with over 2 x his men when he checks ($A7E5): route around every unit; else bully."""
        lord = S._cell(m, es, 0)
        here = S._cell(m, side, slot)
        scares = m.r16(m.unit_strength_ptr(side, slot)) > 2 * m.r16(m.unit_strength_ptr(es, 0))
        if scares or not BULLY:
            if here in S.NB[lord]:
                return ("pass",)
            ours = {S._cell(m, side, s) for s in range(5) if m.is_unit_present(side, s)} - {here}
            goals = [n for n in S.NB[lord] if _free(m, n)]
            d = _steps(m, goals, set(foes) | ours) if goals else {}
            best = min(((d.get(n, 99), n) for n in S.NB[here] if _free(m, n)), default=(99, None))
            if best[0] < (DETOUR if BULLY else 99):
                return ("move",) + best[1]
            if not BULLY or day <= BULLY_WAIT:
                return ("pass",)
        return super().act(m, day, slot)    # Charge: strike the lord, or what stands on the shortest path to him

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
