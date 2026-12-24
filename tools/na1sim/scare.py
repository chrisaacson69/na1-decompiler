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

The strike risks the home fief, so it is an attack like the others, priced as one (`turn_mirr`; the preset since
2026-12-22): the scare with the best MIRR is taken when that beats every invasion from the fief and the best rate at home,
and from our only fief it must also be worth more than passing (`LONE`). It reads only what a player can see of his
split (`BLIND`). `ONE_STEP` is the rule before it: 1-step routes, skills 3 and up, reading the hidden split.

Flag: expand.SCARE, on by default since 2026-12-21 (@expand.SCARE=0 = the preset without it; expand_policy calls `turn` first). Honest about commands: an Assign spends the season,
and the strike comes in a later War season. (Commit 38814ae holds the first version: a fixed 0.85 x his
garrison, and the free-Assign model that tied it to its race.) Regenerate the route table:
py -3.14 -m na1sim.scare --routes
"""
import json
import os
import pickle
import random

from . import memmap as M, strike as S, tactical as T

MARGIN = 1.4                # cavalry sent, x the least that scares him (2 x his commander)
FLOOR = 1.25                # no strike when the scatter limit, our men or our gold hold it under this
SPLIT = (3, 95, 2, 0, 0)    # commander, cavalry (the striker), guns (the blocker)
RICE_DAYS = 3               # rice = (route steps + RICE_DAYS) days x ceil(men / 30)
MAX_STEPS = 1               # the gamble only on routes this short
ODDS = 16                   # K > 0: no step rule; fight each candidate K times on a copy of the board, strike the
#                             one that wins most men on average: odds x his garrison - (1 - odds) x ours sent, if > 0
ODDS_STEPS = 6              # the longest route ODDS looks at: 7+ steps never worked (0 of 1,500 refights, #161)
SELL = 1                    # 1: gold short of the strike: sell the rice the march does not need (the runner, #161)
EV = 0                      # 1 (with ODDS, BLIND): strike where the boards the battles leave are worth more than this one
#                             (scare_ev.py: P(win), and the army we keep), with the fewest men or the most that scatter him
MIRR = 12                   # K > 0 (with BLIND, SELL): the scare is one more attack priced by MIRR (scare_map, K fights a size, the top
#                             of the window among them): taken when it beats every invasion from here and the best rate at home
SAVE = 0                    # N (with MIRR): short of men or gold for the best one, hire toward it and hold its gold when it can
#                             come within N seasons
LONE = 1                    # 1 (with MIRR, ODDS): from our only fief, where a lost battle can end the game, a size must also be
#                             worth more than passing (scare_ev.choose); MIRR alone cost 8% / 7% of the games at skills 1 / 2 there
MIRR_STEPS = 3              # the longest route MIRR looks at (4-6 steps beat the home rate in 9-12% of pairs)
FENCED = [False]            # the rest of a turn being played with the scare's gold held back
BLIND = 1                   # 1: only what a player knows of his split (View does not show it): the one seen in our last
#                             battle there while the same lord holds it, else USUAL, and the odds cut by `heavy`
HEAVY_DRAW = 1              # 1: price a heavy commander on splits drawn by $960C's own rule (`drawn`), not on the one mean split
#                             scare_ev.HEAVY: 55% in the commander is scared where the real 60-65% are not (#172; on since 2026-12-23; 0: that)
HEAVY_SIZE = 0              # N (with MIRR): try also the size whose cavalry passes 2 x a commander holding N% of the garrison
USUAL = (32, 26, 20, 11, 11)  # an AI fief's everyday split (his commander 30-33% on real boards, and in the video)
FROM_SKILL = 1              # never below this skill (3 for the one-step rule, which lost games at skill 2, #161)
ONE_STEP = dict(MIRR=0, LONE=0, ODDS=0, BLIND=0, SELL=0, FROM_SKILL=3)     # the rule before MIRR (preset 2026-12-21/22)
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
    return men if men > 1 and deal(men, row)[1] >= max(0 if ODDS else 2 * cmd * FLOOR, 2 * cmd + 1) else 0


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
        if m.province_ai_state(t) != 0 or not m.is_capital(t) or routes().get((idx, t), 99) > (ODDS_STEPS if ODDS else MAX_STEPS):
            continue
        lord = m.fief_owner(t)
        if not any(b < n and b != t and m.fief_owner(b) == lord and m.province_ai_state(b) != M.EMPTY
                   for b in m.neighbor_rows.get(t, [])):
            continue
        real = _believe(m, t) if BLIND else None
        most, cmd = limits(m, idx, t)
        if real:
            for j, v in enumerate(real):
                m.w8(M.PROVINCE_UNIT_TYPE_PCT + t * 5 + j, v)
        men = send(cmd, min(most, ours - 1, gold_spare), row)
        if men:
            out.append((t, men, cmd, m.r16(m.fief(t) + M.F_MEN)))
            big = min(most, ours - 1, gold_spare)
            if EV and big > 1.2 * men:              # the trade: take the army along, whatever becomes of home
                out.append((t, big, cmd, m.r16(m.fief(t) + M.F_MEN)))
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


def _believe(m, t):
    """Set t's split to what we believe it is; -> the real one, to put back."""
    at = M.PROVINCE_UNIT_TYPE_PCT + t * 5
    real = [m.r8(at + j) for j in range(5)]
    for j, v in enumerate(known(m, t) or USUAL):
        m.w8(at + j, v)
    return real


def known(m, t):
    """The split we saw when we last fought at t, if the same lord still holds it."""
    owner, row = getattr(m, "seen_split", {}).get(t, (None, None))
    return row if owner == m.fief_owner(t) else None


def heavy(m, t):
    """The chance an unseen AI fief has reinforced: $960C, 1% a turn, puts 50%+ in the commander for good."""
    return 0 if known(m, t) else 1 - 0.99 ** (4 * (m.r16(M.CURRENT_GAME_YEAR) - 1560) + m.season)


def drawn(j):
    """The j-th heavy split: $960C gives 50/5/5/5/5, five 5s dealt at random and one more to unit 1 or 2. The commander's share
    goes by its odds over 12 draws (50: 4, 55: 5, 60: 2, 65: 1; exactly 33 / 41 / 20 / 6%), the rest by its own dice."""
    c = (55, 50, 60, 55, 50, 55, 50, 60, 55, 50, 55, 65)[j % 12]
    r, row = random.Random(960 + j), [c, 5, 5, 5, 5]
    for _ in range(5 - (c - 50) // 5):
        row[1 + r.randrange(4)] += 5
    row[1 + r.randrange(2)] += 5
    return row


def fights(m, idx, t, men, k, row=None):
    """k strikes on t with `men`, his placement unknown, each on a copy of the board with its own dice, so the game's own
    dice are neither read nor moved: yields (the board after, won). row: the split to give him when we have not seen it
    (HEAVY_DRAW: any row stands for a heavy one, drawn anew for each fight)."""
    blob = pickle.dumps(m)
    for j in range(k):
        c = pickle.loads(blob)
        c.rng = random.Random(9176 + j)
        if BLIND:
            _believe(c, t)
            if row and not known(m, t):
                for i, v in enumerate(drawn(j) if HEAVY_DRAW else row):
                    c.w8(M.PROVINCE_UNIT_TYPE_PCT + t * 5 + i, v)
        f = c.fief(idx)
        for i, v in enumerate(split_for(m, idx)):
            c.w8(M.PROVINCE_UNIT_TYPE_PCT + idx * 5 + i, v)
        c.w16(f + M.F_GOLD, max(c.r16(f + M.F_GOLD), men))
        won = strike(c, idx, random.Random(31 + j), t, men)
        yield c, won


def odds(m, idx, t, men):
    """The share of ODDS battles won with `men` from this board."""
    return sum(won for _, won in fights(m, idx, t, men, ODDS)) / ODDS


def priced(m, idx, got):
    """`got` with positive expected men, best first (EV: with a gain in worth)."""
    if EV:
        from . import scare_ev
        return scare_ev.choose(m, idx, got)
    out = []
    for x in got:
        p = odds(m, idx, x[0], x[1]) * (1 - heavy(m, x[0]) if BLIND else 1)
        ev = p * x[3] - (1 - p) * x[1]
        if ev > 0:
            out.append((ev, p, x))
    return [x for _, _, x in sorted(out, key=lambda e: -e[0])]


def sale(m, idx):
    """(rice the longest march does not need, the gold it brings today); (0, 0) with no merchant here."""
    from . import policy
    f = m.fief(idx)
    if not SELL or not policy.merchant_here(m, idx):
        return 0, 0
    days = (ODDS_STEPS if ODDS else MAX_STEPS) + RICE_DAYS
    n = max(0, m.r16(f + M.F_RICE) - days * -(-m.r16(f + M.F_MEN) // 30))
    return n, n * m.r16(M.GOLD_RICE_EXCHANGE) // 10


def one_step():
    """Back to the one-step rule: the labs that replay or refight games raced under it call this at import.
    The endgame switch (#162) and the priced mix (#168) came after them too."""
    from . import expand as X
    globals().update(ONE_STEP)
    X.ENDGAME = 0
    X.MIX_GAP = -1


def turn(m, idx, rng):
    """expand_policy's first call under SCARE: True if the scare spent this fief's turn."""
    from . import expand as X, vmprims as P
    if m.skill < FROM_SKILL or m.province_ai_state(idx) != M.PLAYER_DIRECT:
        return False
    if MIRR:
        return turn_mirr(m, idx, rng)
    held = len(X.owned(m, m.fief_owner(idx)))
    if MAX_FIEFS and held > MAX_FIEFS:
        return False
    war, ready = m.season in X.SEASONS, split_ready(m, idx)
    if ready and not war:
        return False
    f = m.fief(idx)
    gold, ours = m.r16(f + M.F_GOLD), m.r16(f + M.F_MEN)
    # an Assign is this season's command, the strike comes later. War carries gold = men: the fee would cap a full attack
    rice, worth = sale(m, idx)
    if not ready and (gold < 30 or ASSIGN_PRICE and gold - 30 + worth < ours
                      or not P.assign_reachable(m, idx, split_for(m, idx))):
        return False
    got = targets(m, idx, gold if ready else gold - 30 + worth)
    selling = ready and not got and worth > 0
    if selling:
        got = targets(m, idx, gold + worth)
    if got and held > 1 and KEEP_LINE:
        spare = ours - X.own_need(m, idx)
        got = [x for x in got if x[1] <= spare]
    if ready and (WAIT or held > 1 and WAIT_MANY):
        got = [x for x in got if not exposed(m, idx, x[0], x[1])]
    if not got or war and X._sealed(m, lambda: X.best_attack(m, idx)):
        return False                        # no target, or the preset attacks this turn: let it
    if ODDS:
        got = X._sealed(m, lambda: priced(m, idx, got))
        if not got:
            return False
    t, men = got[0][:2]
    year = m.r16(M.CURRENT_GAME_YEAR)
    if selling:                             # this season's command; the strike comes next season
        from . import vmprims as P_
        m.selected = idx
        P_.effect_sell_rice_for_gold(m, rice)
        LOG.append(("assign", year, m.season, idx, t, gold, "sale"))
        return True
    if ready:
        won = strike(m, idx, rng, t, men)
        LOG.append((year, m.season, idx, t, men, held, won))
        return True
    if not P.driver_assign(m, idx, split_for(m, idx)):
        return False
    LOG.append(("assign", year, m.season, idx, t, gold, ours))
    return True


def best(m, idx):
    """MIRR's pick from this fief: its scare_map row, or None when an invasion or the home rate pays more."""
    from . import expand as X, scare_map
    me = m.fief_owner(idx)
    if not any(x["at"] in ("men", "gold", "open") and x["steps"] <= MIRR_STEPS for x in scare_map.read(m, me, 0, idx)):
        return None
    got = [x for x in scare_map.read(m, me, MIRR, idx, MIRR_STEPS) if x.get("mirr") is not None]
    if not got:
        return None

    def rivals():
        r, bill = X.reinvest_rate(m, me), X.army_bill(m, me)[0]
        return max([0 if X.endgame(m, me) else r] + [q["mirr"] for q in (X.attack_mirr(m, me, idx, t, bill, r) for t in X.targets(m, idx)) if q])
    bar = X._sealed(m, rivals)
    for x in sorted(got, key=lambda x: -x["mirr"]):
        if x["mirr"] <= bar:
            return None
        if not LONE or len(X.owned(m, me)) > 1:
            return x
        from . import scare_ev
        good = {c[1] for c in X._sealed(m, lambda: scare_ev.choose(m, idx, [(x["T"], z["men"], x["cmd"], x["D"]) for z in x["sizes"]]))}
        good = [z for z in x["sizes"] if z["men"] in good and z["mirr"] is not None and z["mirr"] > bar]
        if good:
            z = max(good, key=lambda z: z["mirr"])
            return dict(x, send=z["men"], p=z["p"], mirr=z["mirr"], ka=z["ka"], exposed=z["exposed"])
    return None


def turn_mirr(m, idx, rng):
    """turn under MIRR: True if the scare spent the turn, a sum of gold if the rest of the turn must leave it alone."""
    from . import expand as X, policy, vmprims as P
    x = best(m, idx)
    if not x:
        return False
    f, t, men, year, held = m.fief(idx), x["T"], x["send"], m.r16(M.CURRENT_GAME_YEAR), len(X.owned(m, m.fief_owner(idx)))
    gold, war = m.r16(f + M.F_GOLD), m.season in X.SEASONS
    if x["at"] == "open":
        if not x["assign"]:
            if not war:
                return men if SAVE else False
            LOG.append((year, m.season, idx, t, men, held, strike(m, idx, rng, t, men)))
            return True
        if P.assign_reachable(m, idx, split_for(m, idx)) and P.driver_assign(m, idx, split_for(m, idx)):
            LOG.append(("assign", year, m.season, idx, t, gold, x["men"]))
            return True
        return False
    rice, worth = sale(m, idx)
    if x["at"] == "gold" and 0 < x["gshort"] <= worth:
        m.selected = idx
        P.effect_sell_rice_for_gold(m, rice)
        LOG.append(("assign", year, m.season, idx, t, gold, "sale"))
        return True
    if not SAVE or x["ka"] is None or x["ka"] > SAVE:
        return False
    need = x["need"] + 30 * x["assign"]
    if x["short"] and gold > need and m.r16(f + M.F_MORALE) >= X.MORALE_FLOOR and policy._hire_up_to(m, idx, x["need"] + 1, gold - need):
        LOG.append(("assign", year, m.season, idx, t, gold, "hire"))
        return True
    return need


def strike(m, idx, rng, t, men):
    """War on t, unled, with `men` and (steps + RICE_DAYS) days of rice, fought with Guard. True if t is ours."""
    from . import expand as X
    keep = X.HIDE
    if BLIND:                               # his units are on the map: we know his split from here on
        at = M.PROVINCE_UNIT_TYPE_PCT + t * 5
        m.seen_split = {**getattr(m, "seen_split", {}), t: (m.fief_owner(t), [m.r8(at + j) for j in range(5)])}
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


def _walk(src, goals, free, held=None):
    """Fewest steps from any of `src` to any of `goals` over `free` cells, `held` being shut; None: no way."""
    dist = {c: 0 for c in src if c != held}
    line = list(dist)
    for c in line:                              # (grows as it is read: breadth first)
        if c in goals and c != held:
            return dist[c]
        for n in S.NB[c]:
            if n in free and n != held and n not in dist:
                dist[n] = dist[c] + 1
                line.append(n)
    return None


def plugs(strip, castle, free):
    """What one defender can do to a route by standing still: (seals, detour, detour_at). seals: the cells that,
    held, leave no way to a cell beside the castle; detour: the steps with the worst other cell held; detour_at:
    every cell that costs that much.
    (Chris, 2026-12-21: Suruga from Mikawa is 1 step, and 8 with (4, 4) held: a scare on paper, a fight on the
    board. One unit only: two can shut more.)"""
    free = set(free) - set(castle)
    goals = {n for c in castle for n in S.NB[c] if n in free}
    got = {c: _walk(strip, goals, free, c) for c in sorted(free)}
    left = {c: v for c, v in got.items() if v is not None}
    worst = max(left.values(), default=None)
    return [c for c in got if c not in left], worst, [c for c in left if left[c] == worst]


def route(src, tgt, seed=5000, m=None):
    """For src attacking tgt: the entry strip (set_combat_arena_rect_by_approach $9675, by strategic-map
    bearing) and the fewest steps from a placeable strip cell to a cell next to the castle, open and with one
    cell held against us (`plugs`). Terrain only."""
    from . import setup
    m = m or setup.build_board(skill=4, seed=seed, player_fief=src)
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
    seals, detour, at = plugs(strip, castle, [c for c in S.CELLS if not T.is_map_cell_blocked(m, *c)])
    return dict(src=src, tgt=tgt, edge=EDGE[edge], castle=castle, strip=len(strip), steps=best, strip_within_2=near,
                seals=seals, detour=detour, detour_at=at if detour is not None and detour > best else [])


def build_routes():
    from . import setup
    m = setup.build_board(skill=4, seed=5000, player_fief=0)
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    return [route(src, tgt, m=m) for tgt in range(n) for src in m.neighbor_rows.get(tgt, []) if src < n and src != tgt]


if __name__ == "__main__":
    import sys
    if "--routes" in sys.argv:
        rows = build_routes()
        json.dump(rows, open(ROUTES_FILE, "w"))
        for r in sorted(rows, key=lambda r: (r["tgt"], r["steps"])):
            held = "sealed by " + " ".join(map(str, r["seals"])) if r["seals"] else \
                f"{r['detour']} with {' or '.join(map(str, r['detour_at']))} held" if r["detour_at"] else "same with any one cell held"
            print(f"{r['tgt']:2} <- {r['src']:2}  {r['edge']}  castle {r['castle']}  strip {r['strip']:2}  "
                  f"steps {r['steps']:2}  {held}")
