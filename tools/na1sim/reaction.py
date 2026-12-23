"""Read a position the way a player does: for each enemy neighbour, can it attack, what would stop
that, and what would beat it if it comes. Chris, 2026-11-06: solve problems in order of hierarchy, and
know when you cannot. Everything read here is on the player's screen.

An AI attacks a human only past both gates (ai_try_war_attack, ai_commit_attack_deduct_resources):
  share   its men / (its men + mine) above 47, the grudge path, and
  budget  min(2 * rice, men, gold) at least the shield, min(my rice, my men).
Shutting either stops the attack. Failing that, the fight can still be won: it commits 50-89% of the
budget at 2x (3x on a siege), and a capital defends at 3x.

Run from tools/:  py -3.14 -m na1sim.reaction   (the turn-1 table: no game is played)
"""
from collections import Counter, namedtuple
from itertools import product

Side = namedtuple("Side", "gold rice men morale arms skill")
RATES = range(14, 50)        # gold per man in tenths at 1560: 70% of 20 + rng(51)
COMMIT = 70                  # a typical commit, percent of budget
GRUDGE = 47
CLEAR, SHUT, REPEL, CANT = "clear", "shut", "repel", "cant"


def budget(s):
    return min(2 * s.rice, s.men, s.gold)


def shield(s):
    return min(s.rice, s.men)


def is_open(me, them):
    return budget(them) >= shield(me) and them.men * 100 // (them.men + me.men) > GRUDGE


def _quality(s):
    return (s.arms // 2 + s.skill // 2) * 2


def men_to_shut(me, them):
    """The fewest men, or None, that close a gate by men alone: past the share line, or past the
    budget where rice already covers it."""
    share = them.men * (100 - GRUDGE) // GRUDGE + 1
    budget_line = budget(them) + 1
    return min(share, budget_line) if me.rice > budget(them) else share


def men_to_repel(me, them):
    """The fewest men that beat a typical commit at a capital (the off-screen formula, so rough)."""
    c = budget(them) * COMMIT // 100
    atk = 2 * c + _quality(them) + them.morale
    return max(0, (atk - _quality(me) - me.morale) // 3 + 1)


def classify(me, nbrs, rate):
    """Which row of the matrix a position lands in, for a fief that can spend its gold on men."""
    open_ = [n for n in nbrs if is_open(me, n)]
    if not open_:
        return CLEAR
    most = me.men + (me.gold - 1) * 10 // rate
    if max(men_to_shut(me, n) for n in open_) <= most:
        return SHUT
    if max(men_to_repel(me, n) for n in open_) <= most:
        return REPEL
    return CANT


def human_side(p):
    return Side(p.gold, p.rice, p.men, p.morale, p.arms, p.skill)


def ai_side(p, skill, doubled):
    """apply_scenario_starting_stat_boosts on a 17-fief board."""
    k = 5 * skill
    gold, rice, men, morale = p.gold + 2 * k, p.rice + k, p.men + k, p.morale + k
    if doubled:
        gold, rice, men, morale = gold * 2, rice * 3, men * 2, morale * 2
    return Side(gold, rice, men, morale, p.arms + k, p.skill + k)


def boards(fief, skill, provinces, adjacency, coins):
    """Every coin outcome among a fief's neighbours -> (doubled neighbours, neighbour sides)."""
    near = [n for n in adjacency.get(fief, []) if n < len(provinces)]
    flip = [n for n in near if n in coins]
    for hits in product((False, True), repeat=len(flip)):
        won = {n for n, h in zip(flip, hits) if h}
        yield won, [ai_side(provinces[n], skill, n in won) for n in near]


def table(skills=(1, 2, 3, 4, 5)):
    from . import deaths, loader
    prov = {p.idx: p for p in loader.load_provinces()}
    adj = loader.load_adjacency()
    print("share of turn-1 boards in each row (coins x market rate, all equally likely)")
    print(f"{'fief':11}" + "".join(f"| skill {s}: clear shut repel cant " for s in skills))
    total = {s: Counter() for s in skills}
    for f in sorted(prov):
        line = f"{deaths.NAMES[f]:11}"
        me = human_side(prov[f])
        for s in skills:
            c = Counter()
            for _won, nbrs in boards(f, s, prov, adj, deaths.COIN_FIEFS):
                for r in RATES:
                    c[classify(me, nbrs, r)] += 1
            n = sum(c.values())
            total[s][CANT] += c[CANT] / n
            line += f"| {c[CLEAR] / n:13.0%} {c[SHUT] / n:4.0%} {c[REPEL] / n:5.0%} {c[CANT] / n:4.0%} "
        print(line)
    print("fiefs' worth of unplayable starts:", {s: round(total[s][CANT], 1) for s in skills})


def live_side(m, i):
    from . import memmap as M
    f = m.fief(i)
    return Side(*(m.r16(f + k) for k in (M.F_GOLD, M.F_RICE, M.F_MEN, M.F_MORALE, M.F_ARMS, M.F_SKILL)))


def enemy_neighbours(m, idx):
    """The AI-held neighbours of a fief."""
    from . import memmap as M
    n, me = m.r16(M.SCENARIO_FIEF_COUNT), m.fief_owner(idx)
    return [nb for nb in m.neighbor_rows.get(idx, [])
            if nb < n and m.province_ai_state(nb) == 0 and m.fief_owner(nb) != me]


def ai_vm_share(m, n, idx):
    from . import ai_vm
    return ai_vm.fief_men_ratio_pct(m, n, idx)


def after_harvest_room(m, idx):
    """The most rice that can go now with the Fall harvest (every roll at its floor) still leaving
    rice >= men. Memory is put back."""
    from . import memmap as M, policy
    f = m.fief(idx)
    rice = m.r16(f + M.F_RICE)

    def ok(g):
        m.w16(f + M.F_RICE, rice - g)
        try:
            _, _, r, men = policy.harvest_after(m, idx)
            return r >= men
        finally:
            m.w16(f + M.F_RICE, rice)
    if not ok(0):
        return 0
    lo, hi = 0, rice - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if ok(mid):
            lo = mid
        else:
            hi = mid - 1
    return lo


def huntable(m, idx):
    """Some enemy neighbour is past the share gate (its men / both > 47%): it could pick this fief,
    whether or not it does today."""
    from . import ai_vm
    return any(ai_vm.fief_men_ratio_pct(m, nb, idx) > GRUDGE for nb in enemy_neighbours(m, idx))


def threats(m, idx):
    """The neighbours that would pick this fief, by the ROM's own choice, and can pay to attack it."""
    from . import policy
    me = live_side(m, idx)
    return [n for n in policy.hunted_by(m, idx) if budget(live_side(m, n)) >= shield(me)]


def live_row(m, idx):
    """The matrix row of a live position, which knows who else each neighbour could hit."""
    from . import memmap as M
    now = threats(m, idx)
    if not now:
        return CLEAR
    f = m.fief(idx)
    men, gold = m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD)
    rate = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
    most = men + min(max(gold - 1, 0) * 10 // rate, m.r16(f + M.F_HEADER) - men)
    me = live_side(m, idx)
    try:
        for v in range(men + 1, most + 1):
            m.w16(f + M.F_MEN, v)
            if not threats(m, idx):
                return SHUT
    finally:
        m.w16(f + M.F_MEN, men)
    return REPEL if max(men_to_repel(me, live_side(m, n)) for n in now) <= most else CANT


def men_line(m, idx):
    """The fewest men that leave no threat, or None if the gold will not reach it."""
    from . import memmap as M
    f = m.fief(idx)
    men, gold = m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD)
    rate = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
    most = men + min(max(gold - 1, 0) * 10 // rate, m.r16(f + M.F_HEADER) - men)
    try:
        for v in range(men + 1, most + 1):
            m.w16(f + M.F_MEN, v)
            if not threats(m, idx):
                return v
    finally:
        m.w16(f + M.F_MEN, men)
    return None


AFTER_HARVEST = 30           # the high end of a neighbour's yearly drift


def opens_after_harvest(m, idx):
    """Will a neighbour that picks this fief be able to pay once the harvest is in? Rough."""
    from . import policy
    me = live_side(m, idx)
    return any(budget(live_side(m, n)) + AFTER_HARVEST >= shield(me) for n in policy.hunted_by(m, idx))


ROWS = Counter()


def reaction_policy(m, idx, rng):
    """The matrix, first row that applies: fix what breaks from inside; if a gate is open, put all the
    gold into men, to shut it, win or absorb; hold the rice if a gate opens at harvest; otherwise
    play on. The read decides whether to buy, not how much: buying exactly to the line lost
    (Uesugi 87% to 79%, Hojo at skill 1 64% to 56%), all the gold did not."""
    from . import memmap as M, policy
    f = m.fief(idx)
    morale, loyalty = m.r16(f + M.F_MORALE), m.r16(f + M.F_LOYALTY)
    # `tax_first`: take the first harvest at the full rate, loyalty or not, once morale is safe.
    early = (policy.OPENING.get("tax_first") and m.r16(M.CURRENT_GAME_YEAR) == 1560
             and getattr(m, "season", 0) in ((1,) if policy.OPENING["tax_first"] == 2 else (0, 1))
             and morale >= policy.CLIFF)
    if morale >= policy.CLIFF and (loyalty >= policy.CLIFF or early) and threats(m, idx):
        if m.r16(f + M.F_GOLD) > policy.GOLD_RESERVE:   # all of it: the neighbours move after this, so an exact
            ROWS["shut" if men_line(m, idx) is not None else "absorb"] += 1     # fit goes stale
            policy.hire_men(m, idx, policy.spendable(m.r16(f + M.F_GOLD)))
            return
    if early and m.r8(M.FIEF_TAX_RATE + idx) < (30 if m.fief_owner(idx) == 3 else 55):
        ROWS["tax"] += 1
        policy._tax_max(m, idx)
        return
    keep = policy.OPENING["keep_rice"]
    policy.OPENING["keep_rice"] = keep or opens_after_harvest(m, idx)
    try:
        policy.expand_policy(m, idx, rng)
    finally:
        policy.OPENING["keep_rice"] = keep


EMPTY_MORALE = False


def reader_policy(m, idx, rng):
    """A player who reads the position each turn instead of following a script (Chris, 2026-11-10:
    treat Saito as a new player). Saito's T1 battle can come before or after his first command, so
    a turn-numbered opening cannot tell a fief that just won a big garrison from one that did not.
    In order, the first that applies takes the season:
      1. cliffs: morale, then loyalty, under 45 (gold first, else rice above the upkeep);
      2. the runt: a neighbour would pick me and can pay -> hire to the fewest men that stop it
         (men_line; all the gold if out of reach), and no further;
      3. Summer, the last command before the harvest: if the army cannot be fed through this upkeep
         and the next, buy the least rice that can; when gold is then short, the upkeep dismisses
         the men it cannot pay;
      4. the economy: tax to 55 as loyalty bears it; Summer gives the rice above what step 3 keeps
         (above the men while hunted), Spring gives the gold, else train."""
    from . import memmap as M, policy
    f = m.fief(idx)
    gold, rice, men = m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE), m.r16(f + M.F_MEN)
    morale, loyalty = m.r16(f + M.F_MORALE), m.r16(f + M.F_LOYALTY)
    season = getattr(m, "season", 0)
    rice_first = policy.OPENING.get("summer_rice_first")
    # line_first (Chris, 2026-11-11): when the gold reaches the picker line (men_line runs the real
    # selection), hiring to it outranks the morale fix: nobody picks him, so the battle never comes.
    # Hiring also lifts morale a little (recruits arrive at 40-59, apply_hire_unit_stats $8BF4).
    if policy.OPENING.get("line_first") and threats(m, idx) and gold > 1:
        line = men_line(m, idx)
        if line is not None and policy._hire_up_to(m, idx, line):
            return
    # EMPTY_MORALE (#71): with no men the cartridge clears morale to 0 (clear_military_stats_if_no_men),
    # and driver_give refuses a Give to no men, so an outpost the depots emptied spent every turn on a
    # refused morale Give and never reached its Spring gift (10/3003: peasants at 868-869 of 1800 for
    # years, the treasury at the header). With the flag an empty army's morale is not a cliff (the
    # ladder's own rule).
    if EMPTY_MORALE and not men:
        morale = 100
    for low, give in ((morale, policy.give_men), (loyalty, policy.give_peasants)):     # 1
        # summer_rice_first (Chris, 2026-11-11: T2 is rice): in Summer the rice for the upkeep
        # outranks the loyalty cliff (a won T1 garrison has the morale; loyalty only risks a riot)
        if rice_first and give is policy.give_peasants and season == 1 and policy.buy_rice_to(
                m, idx, lambda s: policy._rice_slack(m, idx, False, s, sustain=True)):
            return
        if low < policy.CLIFF:
            if gold > policy.GOLD_RESERVE:
                give(m, idx, min(60, policy.spendable(gold)), gold=True)
                return
            floor = men if policy.OPENING.get("shield_rice") else men // 2
            if rice - floor - 1 > 0:
                give(m, idx, min(60, rice - floor - 1))
                return
    if threats(m, idx) and gold > 1:                                                    # 2
        line = men_line(m, idx)
        if line is None:
            policy.hire_men(m, idx, gold - 1)
            return
        if policy._hire_up_to(m, idx, line):
            return
    if season == 1 and policy.buy_rice_to(                                              # 3
            m, idx, lambda s: policy._rice_slack(m, idx, False, s, sustain=True)):
        return
    economy(m, idx)                                                                     # 4


# Summer rice by the AI's own aim (Chris, 2026-12-01, stepping through Suruga 6001: *if you are SAFE you can give the
# Summer rice down to 1; if hunted you have to match men*; and the case that made the shield: *we gave in Summer, the
# harvest was low, a neighbour bought men, it went HUNTED and the low rice made it COMING; but we can calculate it*).
# The shield (mode 6) keeps rice so min(rice, men) stays over every unmoved neighbour's share line, and then a year's
# upkeep beyond this Fall's: Suruga 6001 gave 0 / 8 / 43 / 60 / 0 of 64 / 111 / 146 / 193 / 132 rice in its first five
# Summers, SAFE in four. SUMMER_AIM: a fief SAFE by expand.aimed_state (the AI's own war choice, now and after the
# look-ahead, which runs the harvest first in Summer) keeps only the least rice at which it still reads SAFE, and
# this Fall's upkeep; a fief that is not SAFE keeps the shield's amount.
SUMMER_AIM = False


def summer_aim_keep(m, idx, rice, keep):
    from . import expand as X, forecast, memmap as M
    if X.aimed_state(m, idx) != X.SAFE:
        return keep
    f = m.fief(idx)
    lo, hi = 1, rice                            # the least rice that still reads SAFE (more rice is never less safe)
    while lo < hi:
        mid = (lo + hi) // 2
        with forecast.held(m):
            m.w16(f + M.F_RICE, mid)
            ok = X.aimed_state(m, idx) == X.SAFE
        lo, hi = (lo, mid) if ok else (mid + 1, hi)
    return lo


IDLE_HIRE = 0       # #162: percent of its spare gold an empty interior fief hires with on a turn that would end in a refused Train
IDLE_LOG = []       # (year, season, fief, gold spent)


def idle_hire(m, idx):
    """An interior fief with no men cannot train: the turn is lost, with its gold idle (22% of interior Fall turns at nine
    fiefs or more). It hires instead, and the depot rule marches the men to the front. -> True if it hired."""
    from . import memmap as M, policy
    f = m.fief(idx)
    if m.r16(f + M.F_MEN) or enemy_neighbours(m, idx):
        return False
    gold = policy.spendable(m.r16(f + M.F_GOLD)) * IDLE_HIRE // 100
    policy.hire_men(m, idx, gold)
    if not m.r16(f + M.F_MEN):
        return False
    IDLE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, gold))
    return True


def economy(m, idx):
    """reader_policy's step 4, shared with ev.ev_policy: tax to 55 as loyalty bears it; Summer gives
    the rice above what the upkeep keeps (above the men while hunted), Spring gives the gold, else train."""
    from . import memmap as M, policy
    f = m.fief(idx)
    gold, rice, men = m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE), m.r16(f + M.F_MEN)
    loyalty = m.r16(f + M.F_LOYALTY)
    season = getattr(m, "season", 0)
    tax, cap = m.r8(M.FIEF_TAX_RATE + idx), (30 if m.fief_owner(idx) == 3 else 55)
    guard = policy.OPENING.get("shield_rice")
    # shield_rice (Chris, 2026-11-12): the gate reads min(rice, men), so rice under the men is a shield
    # given away. Summer's gift left Tokugawa 1 rice beside 71 men, unhunted when it gave; an AI moved
    # later that season, passed the gate on 1 rice and won (3 deaths every player shared on the bench).
    # Hunted and short: buy back to the men (rice >= men now and after the harvest) before anything.
    # Mode 3 (Chris, 2026-11-12), three states, not two: past the share gate nobody can pick him and
    # the rice is free to give; huntable (some neighbour's share of men > 47, picked or not) the gift
    # stops at the budget gate; hunted (threats) is the rows above. hunted_by alone missed the gift:
    # Tokugawa was nobody's pick when it gave, and Imagawa came at 52% later that season.
    hunt = huntable(m, idx) if guard >= 3 else guard and policy.hunted_by(m, idx)
    if guard and season == 1 and rice < men and hunt and policy.buy_rice_to(
            m, idx, lambda s: policy._rice_slack(m, idx, True, s)):
        return
    step = next((s for s in range(cap - tax, 0, -1)
                 if loyalty - policy.P.pct_op(loyalty, s) >= policy.CLIFF - 1), 0)
    if step:
        policy.set_tax(m, idx, tax + step)
        return
    capped = policy.full(m, idx)                        # #150: NEAR_CAP counts the last 1% as full
    if season == 1:
        keep = men if guard == 1 or policy.hunted_by(m, idx) else 0
        # Mode 4 (Chris, 2026-11-12): turn order. When every neighbour past the share line has moved
        # this Summer, the next move that could punish the gift comes after the Fall harvest, so the
        # gift may go as low as the harvest (every roll at its floor) still lifts the rice back to the men.
        if guard == 2 or guard >= 3 and hunt:   # only as much as shuts the budget gate
            keep = max(keep, min(men, max([budget(live_side(m, n)) + 1 for n in enemy_neighbours(m, idx)] or [0])))
        if guard == 4 and keep and all(n in getattr(m, "acted", ()) for n in enemy_neighbours(m, idx)
                                       if ai_vm_share(m, n, idx) > GRUDGE):
            keep = min(keep, rice - after_harvest_room(m, idx))
        # Mode 5 (Chris, 2026-11-20, #86): the gate reads min(rice, men), so the share test above runs on
        # the rice BEFORE the gift; after it every neighbour is past the line. 13/3007: each Summer the
        # capital gave all its rice but 1 (keep 0: nobody past the share line while the rice was there),
        # and in year 12 a 17-man army took 188 men on 1 rice, starved on day 1 (outcome 4); 8 of the 21
        # invasion deaths after year 2 were a defender under 2 days of rice. A fief with an enemy neighbour
        # keeps rice >= men unless every enemy neighbour has moved this Summer (the next is after the harvest).
        if guard == 5:
            nb = enemy_neighbours(m, idx)
            keep = men if nb and not all(n in getattr(m, "acted", ()) for n in nb) else 0
        # Mode 6: only as much rice as keeps min(rice, men) over the share line of every enemy neighbour
        # that has not moved this Summer (its provisioned men x 52/48 + 1, expand.share_line's rule).
        if guard == 6:
            acted = getattr(m, "acted", ())
            keep = min(men, max([m.fief_men_if_provisioned(n) * 52 // 48 + 1
                                 for n in enemy_neighbours(m, idx) if n not in acted] or [0]))
        if SUMMER_AIM:
            keep = summer_aim_keep(m, idx, rice, keep)
            keep = max(keep, rice - max(0, policy._rice_slack(m, idx, False)))     # this Fall's upkeep only
        else:
            keep = max(keep, rice - max(0, policy._rice_slack(m, idx, False, sustain=True)))
        if rice > policy.rice_left(keep) and not (EMPTY_MORALE and capped and not men):   # no men to give it to
            (policy.give_men if capped else policy.give_peasants)(m, idx, rice - policy.rice_left(keep))
            return
    if season == 0 and gold > policy.GOLD_RESERVE and not capped:
        if not policy.GIFT_PLAN:
            policy.give_peasants(m, idx, policy.spendable(gold), gold=True)
            return
        if policy.gift_planned(m, idx, policy.spendable(gold), max(0, rice - policy.rice_left(men))):
            return                                          # #133: Spring's share of the planned split
    if (policy.DEPOT_GROW or policy.TRAIN_LEAD or policy.TRAIN_SKIP) and policy.depot_gift(m, idx, enemy_neighbours(m, idx), men):   # a refused Train
        return                                                                          # grows instead
    if policy.MORALE_FILL and policy.morale_fill(m, idx):                               # #150: full, morale under the gate
        return
    if IDLE_HIRE and idle_hire(m, idx):
        return
    policy.train(m, idx)


def _rows(job):
    import random
    from . import game, setup
    fief, s0, s1, skill = job
    out = {}
    for seed in range(s0, s1):
        m = setup.build_board(skill=skill, seed=seed, player_fief=fief)
        m.season = 0
        game.roll_period_market_rates(m, random.Random(10000 + seed))
        out[seed] = live_row(m, fief)
    return fief, out


def validate(path, skill, first=3000, seeds=300):
    """The row each game's opening lands in, against how that game went."""
    import json
    from concurrent.futures import ProcessPoolExecutor
    from . import deaths
    played = json.load(open(path))
    jobs = [(f, s, s + 50, skill) for f in range(17) for s in range(first, first + seeds, 50)]
    rows = {f: {} for f in range(17)}
    with ProcessPoolExecutor(6) as ex:
        for f, r in ex.map(_rows, jobs):
            rows[f].update(r)
    order = (CLEAR, SHUT, REPEL, CANT)
    print(f"skill {skill}: games in each turn-1 row, alive at year 6 in brackets")
    tot = {r: [0, 0] for r in order}
    for f in range(17):
        c = {r: [0, 0] for r in order}
        for g in played[str(f)]:
            r = rows[f][g["seed"]]
            c[r][0] += 1
            c[r][1] += not g["fatal"]
            tot[r][0] += 1
            tot[r][1] += not g["fatal"]
        print(f"{deaths.NAMES[f]:11}" + "".join(f" {r} {c[r][0]:3} ({c[r][1] / max(c[r][0], 1):4.0%})" for r in order))
    print("ALL        " + "".join(f" {r} {tot[r][0]:4} ({tot[r][1] / max(tot[r][0], 1):4.0%})" for r in order))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2:
        validate(sys.argv[1], int(sys.argv[2]))
    else:
        table()


ASSIGN_SPLIT = (96, 1, 1, 1, 1)


def reader_assign_policy(m, idx, rng):
    """reader_policy, but the first command with 30 gold spends the Assign to ASSIGN_SPLIT (#44: the
    commander holds the army on the castle, one-man units steer the attacker's landing), once."""
    from . import memmap as M, vmprims as P
    base = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
    if tuple(m.r8(base + i) for i in range(5)) != ASSIGN_SPLIT and P.driver_assign(m, idx, ASSIGN_SPLIT):
        return
    reader_policy(m, idx, rng)
