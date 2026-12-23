"""Expansion: the player attacks (Chris, 2026-11-12).

The rule: an attack is worth making only if, after it, every fief the player owns is still past its
gates, the one the army left and the one it took. A fief with no enemy neighbours needs no army,
taking the biggest neighbour lowers the gates of every owned fief next to it, and a fallen capital
can hand over its whole faction, so the decision is as much "what does the map look like after"
as "can we win". Start simple: the calculated battle (game.siege_strengths) prices the attack;
a fought-battle attack player comes later and only changes the odds.

The War command, as the cartridge runs it for a human (driver_war $9850):
  men      at most min(men, gold); a weak lord's (daimyo_weakness_flag) a quarter of that, and a
           weak lord cannot attack from his capital at all;
  gold     one per man sent, deducted and carried (it lands in the conquered fief);
  rice     at most min(rice, men sent);
  lead     only from the capital: sets the daimyo-present bit (3x men instead of 2x).
On a win (game._conquest) half the defender's men join the survivors, the carried gold and rice add
to the fief's own, its tax drops to 30 at most; on a loss the defender absorbs half the attackers.
"""
import contextlib
import math
import random

from . import memmap as M, game, reaction, forecast, ai_vm

SHARE = reaction.GRUDGE                 # 47: past it a neighbour can pick you
SAFE, HUNTABLE, COMING = "SAFE", "HUNTABLE", "COMING"
RANK = {SAFE: 0, HUNTABLE: 1, COMING: 2}
FOUGHT = True                           # the player's attacks are fought on the battle map, as the cartridge does
                                        # (Chris: no auto-resolve for a human; the calculated battle gave free wins)

# Fought attacks (#48, the attack-odds harvest: 22,792 replays of the expander's real attacks fought
# on the battle map, 7 starts x 6 seeds). A fought battle is decided by men, not by the quality and
# morale that dominate the calculated one: a general wins an ordinary fief 9% at 1-1.25x the
# defender's men, 22% at 1.25-1.5, 71% at 1.5-2, 89% at 2-2.5; a capital (home bonus) 1 / 12 / 32 /
# 82%, 88% at 2.5-3. A daimyo-led attack shifts the curve about half a step, but a led loss hands the
# whole faction to the defender ($DED4), so the fought player does not lead.
FOUGHT_NEED = {False: 2.25, True: 2.75}     # men sent / defender's men for ~90%, by target is capital
# the conquered fief's men after a win, as a share of the men sent, by that ratio (both sides' survivors)
FOUGHT_KEEP = ((1.5, .40), (2.0, .49), (2.5, .61), (3.0, .67), (4.0, .77), (6.0, .87))


# The attack doctrine (#48, Chris): the commander holds back and units 1-4 charge the enemy commander
# (strike.Charge), on an army Assigned for it before the campaign. A conquered fief keeps the old
# defender's split (commander 30-65% of the men), so it is reshaped first: heavy (1/99/0/0/0, one
# striker) through a one-lane approach, spread (4 and the rest even, row 2 under its arms cap) where
# the castle can be surrounded. SPLIT_FOR: per target fief, from the battle lab.
CHARGE = True
# From the battle lab: each fief attacked by the charge from every neighbour, at 2x and 2.5x its men,
# 12 seeds, heavy against spread (wins). Heavy for Mikawa 95/96 vs 45, Owari 62/72 vs 53, Echigo,
# Musashi, Echizen, Omi (narrowly); spread for Noto 0/24 vs 24, Hida 24/96 vs 96, Iga 48/96 vs 96,
# Iseshima 72/120 vs 117, Settsu; the rest tie (spread).
SPLIT_FOR = {1: "heavy", 2: "heavy", 4: "heavy", 7: "heavy", 10: "heavy", 16: "heavy"}


DUMP = False                            # #79: the held-back commander bribes away the side's spare gold
HIDE = False                            # #78: the held-back commander steps away from enemy units (strike.Charge hide)
SPLIT_MODE = None                       # "solo": 100/0/0/0/0, the commander leads; "sacrifice": the
                                        # usual split, the commander charges once the strikers are spent
                                        # (#62: a loss should donate no men)


# MIX_GAP (#168, Chris: *the default 3/95/2 probably is just fine ... there is something to be gained by not switching as
# often*): the split wanted is the one with the best measured odds on the target, and an army whose own split is within
# MIX_GAP points of it attacks as it stands instead of spending the season on an Assign. MIX_WIN: percent won by
# 3/95/2/0/0, 1/99/0/0/0 and the even split, each target's real attacks of 96 + 96 preset games at skills 3-4 fought
# with all three (scarelab/mix_lab.py; 1,331 attacks, 10 dice). On since 2026-12-23: 1.5-2.6 years sooner at skills 2-3.
# -1: off (SPLIT_FOR, the exact split).
MIX_GAP = 5
MIX_WIN = {0: (0.96, 0.08, 0.58), 1: (0.94, 0.96, 0.71), 2: (0.96, 0.97, 0.73), 3: (0.96, 0.72, 0.92), 4: (0.98, 0.98, 0.87),
           5: (0.85, 0.27, 0.99), 6: (0.99, 1.0, 0.86), 7: (0.99, 1.0, 0.78), 8: (1.0, 1.0, 1.0), 9: (1.0, 1.0, 1.0),
           10: (0.98, 0.98, 0.94), 11: (0.67, 0.78, 0.87), 12: (0.87, 0.7, 0.96), 13: (1.0, 1.0, 0.98), 14: (0.62, 0.51, 0.85),
           15: (0.99, 0.99, 1.0), 16: (0.96, 0.97, 0.9)}
MIX_NEAR = 10                           # points of 100 from one of the three splits at which an army counts as it


def even_split(m, src):
    cur = [m.r8(M.PROVINCE_UNIT_TYPE_PCT + src * 5 + i) for i in range(5)]
    total = sum(cur)
    r2 = min(max(cur[2], m.r16(m.fief(src) + M.F_ARMS) // 50 + 20), (total - 4) // 4)
    rest = total - 4 - r2
    return [4, rest - 2 * (rest // 3), r2, rest // 3, rest // 3]


def mix_odds(m, src, tgt):
    """-> (the odds of src's army on tgt as it is split now, or 0 for a split never measured; the best split's odds; that split)."""
    cur = [m.r8(M.PROVINCE_UNIT_TYPE_PCT + src * 5 + i) for i in range(5)]
    kinds = ([3, 95, 2, 0, 0], [1, 99, 0, 0, 0], even_split(m, src))
    win = MIX_WIN.get(tgt, (1, 0, 0))
    off = [sum(abs(a - b) for a, b in zip(cur, k)) // 2 for k in kinds]
    i = min(range(3), key=lambda j: off[j])
    best = 2 if win[2] > win[0] + .05 else 0            # 1/99 is never the one to change to: it gains 0.02 at most
    return (win[i] if off[i] <= MIX_NEAR else 0.0), win[best], kinds[best]


def desired_split(m, src, tgt):
    if MIX_GAP >= 0 and SPLIT_MODE != "solo":
        return mix_odds(m, src, tgt)[2]
    base = M.PROVINCE_UNIT_TYPE_PCT + src * 5
    cur = [m.r8(base + i) for i in range(5)]
    total = sum(cur)
    if SPLIT_MODE == "solo":
        return [total, 0, 0, 0, 0]
    if SPLIT_FOR.get(tgt) == "heavy":
        return [1, total - 1, 0, 0, 0]
    cap2 = max(cur[2], m.r16(m.fief(src) + M.F_ARMS) // 50 + 20)
    r2 = min(cap2, (total - 4) // 4)
    rest = total - 4 - r2
    return [4, rest - 2 * (rest // 3), r2, rest // 3, rest // 3]


def split_ready(m, src, tgt):
    if MIX_GAP >= 0 and SPLIT_MODE != "solo":
        now, best, _ = mix_odds(m, src, tgt)
        return now > 0 and best - now <= MIX_GAP / 100 + 1e-9
    base = M.PROVINCE_UNIT_TYPE_PCT + src * 5
    return [m.r8(base + i) for i in range(5)] == desired_split(m, src, tgt)


# Under the doctrine (assigned army + charge; 12,708 replays of the expander's real attacks): a fief
# 46% at 1.25-1.5x, 82% at 1.5-2, 93% at 2-2.5; a capital 22 / 54 / 91%, 96% at 2.5-3. ~2x buys ~90%
# for both (it was 2.25x and 2.75x on the AI's own logic).
CHARGE_NEED = {False: 2.0, True: 2.0}
CHARGE_KEEP = ((1.5, .38), (2.0, .51), (2.5, .62), (3.0, .68), (4.0, .77), (6.0, .85))


# The tables above were measured at skill 1. The battle map scales every human unit's strength by
# (115 - 15·skill)% ($9CF4; AI units 100%), so at skill 3 a man fights as 0.7 of one (#58: at 2.0x the
# charge wins 100% at skill 1, 76% at 2, 21% at 3). SKILL_AWARE prices the attack at the effective
# ratio: the need grows by 100/(115 - 15·skill) and the keep is read at the effective ratio.
SKILL_AWARE = True


def skill_scale(m):
    return 100 / (115 - 15 * m.skill) if SKILL_AWARE else 1.0


def fought_need(m, tgt, src=None):
    need = CHARGE_NEED if CHARGE else FOUGHT_NEED
    dmen = m.r16(m.fief(tgt) + M.F_MEN)
    base = int(dmen * need[bool(m.is_capital(tgt))] * skill_scale(m)) + 1
    if m.is_capital(tgt) and _odds_on(m, tgt):          # #155: a daimyo-led defence
        r = ODDS_NEED_CAP[m.skill]
        if src is not None and m.r16(m.fief(src) + M.F_MORALE) - m.r16(m.fief(tgt) + M.F_MORALE) >= ODDS_LEAD:
            r = ODDS_NEED_LEAD[m.skill]
        return max(base, int(dmen * r) + 1)
    return base


# Strike odds (Chris, 2026-12-14, #155: *include morale and skill into the odds as well as make sure our attacks work
# as planned instead of sending short. A bad attack is costly, and this cost matters a lot early to mid game, not so
# much late game when we are already out-econ everyone* ... *if your economy is 2x your enemy, you can lose 2x as much
# stuff and still be even*). The #151 preset's 28,497 skill-3 attacks (traces/refill/realgrid2.py), by the target:
#   capital (54%, a daimyo-led defence), men ratio 2.5-3: won 0.98 / 0.90 / 0.77 / 0.74 / 0.73 / 0.67 by its morale
#   lead (< -50, < 0, < 50, < 100, < 150, more); 3-3.5: 0.98 / 0.95 / 0.84 / 0.87 / 0.82 / 0.47; from 3.5: 0.98-1.00.
#   not a capital: 0.94-1.00 at 2.5-3 at every lead (the charge's 2.0 x skill_scale = 2.86 holds).
#   The skill lead moves neither (0.92-0.94 won at 2.5-3 past a lead of 800); it shaves the survivors ~10%.
#   A lord's last fief keeps 0.26 / 0.35 / 0.44 / 0.54 / 0.78 of the men sent (ratio 2.5 / 3 / 3.5 / 4 / 5+) against
#   0.52 / 0.60 / 0.65 / 0.72 / 0.85 for a lord of 2+ fiefs: the foothold. The battle lab agrees (traces/refill/
#   statlab.py: its targets are each lord's only fief at the start; 0.25 at 2.5-3).
# STRIKE_ODDS: a capital needs ODDS_NEED_CAP x its men (ODDS_NEED_LEAD when our morale leads its by ODDS_LEAD), and a
# last fief's survivors are the keep x ODDS_LAST (the measured last / others) - while our harvest (gold + rice,
# forecast.harvest_yields) is under ODDS_ECON% of the target owner's (0: always). Measured at skill 3. The race below
# gated on the Economic Index, cbrt(town x output x wealth), which reads our topped fiefs low (2026-12-15).
# Race (skill 3, against HE; stopped by low memory at 960 and 828 of the 1,920 games): SO (ODDS_ECON 200) -13 (z -0.90),
# SO0 (always) -19 (z -1.54). The 2nd fief 0.25 / 0.28 y later (z -3.2), unification 0.34 / 0.31 y later (z +0.9);
# the extra losses are old age (+16 / +21), invasions equal. The first slice's sooner unification (192 games) did
# not hold. Off (#155).
STRIKE_ODDS = False
ODDS_NEED_CAP = {3: 3.5}
ODDS_NEED_LEAD = {3: 3.0}
ODDS_LEAD = 50
ODDS_LAST = {3: ((0, .50), (3.0, .58), (3.5, .68), (4.0, .75), (5.0, .92))}
ODDS_ECON = 200                         # percent (an int: dicerace's @ settings are ints)


def _odds_on(m, tgt):
    """#155: is the strict strike in force against tgt (STRIKE_ODDS, a measured skill, our harvest under ODDS_ECON%
    of its owner's)?"""
    if not STRIKE_ODDS or m.skill not in ODDS_NEED_CAP:
        return False
    if not ODDS_ECON:
        return True
    foe, us, them = m.fief_owner(tgt), 0, 0
    hv = forecast.harvest_yields(m)
    for i in range(m.r16(M.SCENARIO_FIEF_COUNT)):
        s = m.province_ai_state(i)
        if s == M.EMPTY:
            continue
        if s == M.PLAYER_DIRECT:
            us += sum(hv[i])
        elif m.fief_owner(i) == foe:
            them += sum(hv[i])
    return us * 100 < ODDS_ECON * them


def keep_at(m, tgt, ratio):
    """fought_keep at this ratio, and (#155, STRIKE_ODDS) a lord's last fief at the measured share of it."""
    k = fought_keep(ratio, skill_scale(m), m.skill)
    if _odds_on(m, tgt):
        foe = m.fief_owner(tgt)
        if sum(1 for i in range(m.r16(M.SCENARIO_FIEF_COUNT))
               if m.province_ai_state(i) != M.EMPTY and m.fief_owner(i) == foe) == 1:
            f = 1.0
            for r, v in ODDS_LAST[m.skill]:
                if ratio >= r:
                    f = v
            k *= f
    return k


# The keep's low tail (#61): conquests ended HUNTABLE or COMING under SAFE-only rules 6 / 15 / 18% of the
# time at skills 1 / 2 / 3, because the forecast used the mean keep and a battle can leave far fewer
# (Owari -> Omi, skill 2: 142 forecast, 55 left). KEEP_Q = q prices the survivors at the battle lab's
# q-quantile for the game's skill (skill_lab --out keep_q.json: every won battle's kept share by skill
# and ratio), so a bad battle still holds the prize. None: the mean table, as before.
KEEP_Q = None
_KEEP_TABLE = {}


def _keep_table():
    if not _KEEP_TABLE:
        import json, os
        raw = json.load(open(os.path.join(os.path.dirname(__file__), "keep_q.json")))
        _KEEP_TABLE.update({int(s): sorted((float(r), ks) for r, ks in rows.items()) for s, rows in raw.items()})
    return _KEEP_TABLE


def fought_keep(ratio, scale=1.0, skill=None):
    if KEEP_Q is not None and skill in _keep_table():
        keep = 0.0                              # under the lab's lowest ratio: no measured keep, none assumed
        for r, ks in _keep_table()[skill]:      # measured at the game's skill: no scale on the ratio
            if ratio >= r and ks:
                keep = ks[min(len(ks) - 1, int(KEEP_Q * len(ks)))]
        return keep
    table = CHARGE_KEEP if CHARGE else FOUGHT_KEEP
    keep = table[0][1]
    for r, k in table:
        if ratio / scale >= r:
            keep = k
    return keep


# --- the War command ------------------------------------------------------------------------
def war_cap(m, idx):
    """The most men the War command lets this fief send (0: it cannot attack)."""
    f = m.fief(idx)
    men, gold, rice = m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE)
    weak = m.r8(M.DAIMYO_WEAKNESS_FLAG + m.fief_owner(idx))
    if (weak and m.is_capital(idx)) or not (men and gold and rice):    # prep_d; prep_a-c
        return 0
    cap = min(men, gold)
    return max(1, cap // 4) if weak else cap


def targets(m, idx):
    """The enemy neighbours this fief can attack."""
    return reaction.enemy_neighbours(m, idx)


# The AI's battle bribe in the planner's what-if (Chris, 2026-12-03, Suruga 7013: the same 165 men and split won
# Shinano in Winter and lost it in Fall, 426 unspent harvest gold against 62 men). ai_rng_resolve_combat_apply_
# casualties $A721: the defending commander bribes our STRONGEST unit when its gold > its men, its men <= half ours
# and our fief's morale <= 100 x skill; $9E73 pays its gold - men (>= 1 a man of that unit), and if its morale +
# charisma + rng(6 - skill) beats ours + 2 x skill, (att - def) / att of that unit defects to its commander. One
# shot a battle (paid, its gold no longer exceeds its men). A heavy split puts the army in that one unit. Checked
# against 200-dice refights of both battles (traces/s7013): it calls every bribed heavy/solo loss, never a loss a win.
BRIBE_AWARE = False


def bribe_defectors(m, idx, tgt, men):
    """The men of `men` sent from idx that the defender of tgt is expected to bribe away (mean roll)."""
    ft, fs = m.fief(tgt), m.fief(idx)
    dmen, dgold = m.r16(ft + M.F_MEN), m.r16(ft + M.F_GOLD)
    if dgold <= dmen or dmen > men // 2 or m.r16(fs + M.F_MORALE) > 100 * m.skill:
        return 0
    split = [m.r8(M.PROVINCE_UNIT_TYPE_PCT + idx * 5 + i) for i in range(5)]
    unit = men * max(split) // max(1, sum(split))
    if not unit or (dgold - dmen) // unit < 1:
        return 0
    att = (5 - m.skill) / 2 + m.r16(ft + M.F_MORALE) + m.r8(m.fief_daimyo(tgt) + M.D_CHARISMA)
    deff = m.r16(fs + M.F_MORALE) + m.r8(m.fief_daimyo(idx) + M.D_CHARISMA) + 2 * m.skill
    return int(unit * (att - deff) / att) if att > deff else 0


def player_war(m, idx, tgt, men, rice, led=False, rng=None, fought=None, doctrine=None):
    """Fight it: commit as driver_war does, resolve with the calculated battle. -> True if won.
    `doctrine`: the strike.Charge subclass that fights it on the map (scare.Guard, #161)."""
    f = m.fief(idx)
    me = m.fief_owner(idx)
    men = max(1, min(men, war_cap(m, idx)))
    rice = max(1, min(rice, m.r16(f + M.F_RICE), men))
    led = bool(led and m.is_capital(idx))
    m.w16(M.WAR_ATTACKER_MEN, men)
    m.w16(M.WAR_ATTACKER_GOLD, men)
    m.w16(M.WAR_ATTACKER_RICE, rice)
    m.w16(f + M.F_GOLD, m.r16(f + M.F_GOLD) - men)
    m.w16(f + M.F_RICE, m.r16(f + M.F_RICE) - rice)
    m.w16(f + M.F_MEN, m.r16(f + M.F_MEN) - men)
    m.w8(M.WAR_SIDE_STATE_FLAG, 0x80 if led else 0)
    m.selected, m.defending = idx, tgt
    if (fought if fought is not None else FOUGHT) and rng is None:
        # a what-if (the planner's checks): no battle, the measured outcome. A win leaves the fief
        # with the measured share of the men sent; a loss leaves half of them to the defender.
        ft = m.fief(tgt)
        b = bribe_defectors(m, idx, tgt, men) if BRIBE_AWARE else 0
        if b:                                   # the defectors join the defender before the fight
            m.w16(ft + M.F_MEN, m.r16(ft + M.F_MEN) + b)
            men -= b
        dmen = m.r16(ft + M.F_MEN)
        if men >= fought_need(m, tgt, idx):
            left = int(men * keep_at(m, tgt, men / max(1, dmen)))
            game._conquest(m, idx, tgt, max(0, left - dmen // 2), men + b, rice,
                           m.r16(f + M.F_ARMS), m.r16(f + M.F_SKILL), m.r16(f + M.F_MORALE), random.Random(0))
        else:
            m.w16(ft + M.F_MEN, dmen + men // 2)
    elif fought if fought is not None else FOUGHT:  # the cartridge fights every human attack on the map
        from . import tactical, strike
        keep_human = tactical.HUMAN
        if CHARGE:
            tactical.HUMAN = (doctrine or strike.Charge)(solo=SPLIT_MODE == "solo", sacrifice=SPLIT_MODE == "sacrifice",
                                                         hide=HIDE, dump=DUMP)
        try:
            tactical.run_tactical_battle(m, rng)
        finally:
            tactical.HUMAN = keep_human
    else:
        game.resolve_siege(m, rng or random.Random(0))
    # against the attacker's owner before the battle: a daimyo-led attack that loses hands the whole
    # faction to the defender ($DED4), after which source and target share an owner that is not ours
    return m.fief_owner(tgt) == me and m.province_ai_state(tgt) != M.EMPTY


def wins(m, idx, tgt, men, led=False):
    if FOUGHT:
        return not led and men >= fought_need(m, tgt, idx)
    a, d = game.siege_strengths(m, idx, tgt, men, bool(led and m.is_capital(idx)))
    return a > d


def min_men(m, idx, tgt, led=False):
    """The fewest men that win the calculated battle, or None if the War command's cap cannot."""
    cap = war_cap(m, idx)
    if not cap or not wins(m, idx, tgt, cap, led):
        return None
    lo, hi = 1, cap
    while lo < hi:
        mid = (lo + hi) // 2
        if wins(m, idx, tgt, mid, led):
            hi = mid
        else:
            lo = mid + 1
    return lo


# --- the gates, over everything the player owns ---------------------------------------------
def owned(m, owner):
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    return [i for i in range(n) if m.province_ai_state(i) != M.EMPTY and m.fief_owner(i) == owner]


def fief_state(m, i, skip=()):
    """SAFE / HUNTABLE / COMING for one fief (the dashboard's three states): share of provisioned
    men > 47, then whether that neighbour's budget reaches the shield. skip: enemy neighbours left out
    (REFILL: the ones that have already acted this season)."""
    if AIM in (3, 4) and (not AIM_MIN or len(owned(m, m.fief_owner(i))) >= AIM_MIN):
        return aimed_state(m, i, skip)
    if AIM == 5 and AIM_MIN and len(owned(m, m.fief_owner(i))) >= AIM_MIN:
        return aimed_state(m, i, skip)          # #117: the old local states only in the opening
    me = reaction.live_side(m, i)
    worst = SAFE
    for n in reaction.enemy_neighbours(m, i):
        if n in skip:
            continue
        if ai_vm.fief_men_ratio_pct(m, n, i) > SHARE:
            st = COMING if reaction.budget(reaction.live_side(m, n)) >= reaction.shield(me) else HUNTABLE
            if AIM and st == COMING and ai_vm.ai_war_aim(m, n) != (i, True):
                st = SAFE if AIM == 1 else HUNTABLE     # #113: over 47 but its war aims elsewhere (or cannot commit)
            if RANK[st] > RANK[worst]:
                worst = st
    return worst


def aimed_state(m, i, skip=()):
    """#113, Chris's definitions read off the cartridge's own war choice (ai_vm.ai_war_aim): SAFE, no neighbour
    picks this fief; HUNTABLE, one picks it but a gate (commit ratio, budget, its men/rice) holds; COMING, one
    picks it and every gate clears, only the dice hold it back. AIM 4, the look-ahead (Chris: "the flip between
    HUNTED and COMING is tenuous"): each neighbour also gets its biggest recruit (forecast.grow_ai at p=1, the
    recruit step of recruit_arm_train with every roll hiring) and is asked again; a pick it would clear is COMING
    now, and an aim it would gain makes a SAFE fief HUNTABLE (its own line answers; the empire is not frozen).
    A harvest alone never moved a label (the gates bind on men); in Summer it runs first, since its gold is what the
    hire spends (Echizen 4/3010: SAFE in Summer, hit twice in the Fall by neighbours fresh from harvest and hire)."""
    worst = SAFE
    nbs = [n for n in reaction.enemy_neighbours(m, i) if n not in skip]
    for n in nbs:
        t, ok = ai_vm.ai_war_aim(m, n)
        if t == i and ok:
            return COMING
        if t == i:
            worst = HUNTABLE
    if AIM >= 4 and nbs:
        sel = m.selected
        with forecast.held(m):
            if m.season == 1:                   # the Fall harvest lands before the next AI turn: its gold, then the hire
                forecast.harvest_all(m)
            forecast.grow_ai(m, p=1.0)          # every AI fief: a neighbour's pick turns on ITS neighbours' men too
            ahead = [ai_vm.ai_war_aim(m, n) for n in nbs]
        m.selected = sel
        if any(a == (i, True) for a in ahead):
            return COMING if worst == HUNTABLE else HUNTABLE
    return worst


AIM_MIN = 0                             # #113: the aimed states only from this many fiefs (the opening keeps the old ones)


def quiet(st):
    """The empire-wide gates' test. SAFE, or under AIM 3+ a HUNTABLE fief too (#113): a pick whose gates hold is
    Kaga under Noto, possibly forever, and freezing the whole empire on it stalled every game; the fief's own
    line still answers it."""
    return st == SAFE or (AIM >= 3 and st == HUNTABLE)


def grade(st):
    """RANK for the gates, with a quiet fief (quiet) at 0: under AIM 3+ HUNTABLE grades as SAFE (#113)."""
    return 0 if quiet(st) else RANK[st]


def gate_empire(m, owner):
    """{fief: state} for the empire-wide gates and the post-strike check. AIM 5 (#117) splits the two questions
    the states answered: "will they attack us this season" (the AI's own pick, aimed_state with its look-ahead)
    opens and shuts the gates; "if they turn to us, can we hold" (the share and budget test, fief_state) still
    drives each fief's own line, its hires and its rice shield, as in #101. Suruga 6/3017 and Hida 5/3011 won
    under #101 by hiring every Fall toward the line while the old COMING held; under AIM 4 they read SAFE (nobody's
    pick), gave the Fall's gold away each Spring, and fell when Takeda turned to them."""
    if AIM == 5:
        return {i: aimed_state(m, i) for i in owned(m, owner)}
    return empire(m, owner)


def empire(m, owner):
    """{fief: state} for every fief the owner holds."""
    return {i: fief_state(m, i) for i in owned(m, owner)}


def interior(m, i):
    return not reaction.enemy_neighbours(m, i)


# --- the capital: the king piece ------------------------------------------------------------
# An interior capital passes SAFE with no men, and the late empires died that way: an AI took a
# neighbouring owned fief, the capital became a border with 0-8 men, and its fall handed over the
# whole faction (8 of 15 invasion deaths over 70 years, at 6-14 fiefs). So the capital answers to
# every enemy within two steps, as if it were already on the border.
def enemies_within(m, i, steps=2):
    n, me = m.r16(M.SCENARIO_FIEF_COUNT), m.fief_owner(i)
    seen, frontier, out = {i}, [i], set()
    for _ in range(steps):
        nxt = []
        for a in frontier:
            for b in m.neighbor_rows.get(a, []):
                if b < n and b not in seen:
                    seen.add(b)
                    if m.province_ai_state(b) != M.EMPTY and m.fief_owner(b) != me:
                        out.add(b)              # an enemy: counted, but not walked through
                    else:
                        nxt.append(b)           # our own (or empty) ground: the next step goes on
        frontier = nxt
    return out


AIM = 0                                 # #113: COMING only if the neighbour's war (ai_war_aim) aims here; else 1 SAFE, 2 HUNTABLE;
                                        # 3: the states read off ai_war_aim (aimed_state); 4: + the look-ahead; 5: aimed states for the empire gates only (#117)
SECURE_FIRST = False                    # #112: an unsafe fief short of its line hires before the ladder's tax rung
MARCH_SAFETY = False                    # #110 (Chris): spare men march toward a non-adjacent unsafe fief, not only the striker
KEEP_EXCL_T = False                     # #107: the attack line's keep leaves out the target itself
CAPITAL_NEED = False                    # #95: a lone capital's own line carries the floor its first conquest triggers
CAPITAL_MIN = 0                         # #92: a capital never Moves below, and hires up to, this many men (Hojo 3009 and
                                        # 3019: 9-fief empires whose interior capital sat at 0 men with 1,700-1,980
                                        # gold, taken by 5 and 38 men; the line was 0 with no enemy two steps out)


def capital_line(m, i):
    """The fewest men that keep every enemy within two steps under the share line (0: none). With
    CAPITAL_GUARD, a capital with no enemy within two steps still keeps the line for three (#65: an
    interior capital's line fell to 0, the depots marched every man out, and a 15-man army took the
    lord's empty fief)."""
    e = enemies_within(m, i)
    if not e and CAPITAL_GUARD:
        e = enemies_within(m, i, 3)
    line = max([m.fief_men_if_provisioned(x) * 52 // 48 + 1 for x in e] or [0])
    return max(line, min(CAPITAL_MIN, m.r16(m.fief(i) + M.F_HEADER))) if CAPITAL_MIN else line


def capital_ok(m, owner):
    mine = owned(m, owner)
    if len(mine) < 2:
        return True
    caps = [i for i in mine if m.is_capital(i)]
    return all(m.fief_men_if_provisioned(c) >= capital_line(m, c) for c in caps)


def after(m, idx, tgt, men, rice, led=False):
    """The map after the attack, without changing the game: (won, {fief: state})."""
    owner = m.fief_owner(idx)
    with forecast.held(m):
        won = player_war(m, idx, tgt, men, rice, led)
        return won, empire(m, owner)


# --- the shape of an empire: its army bill --------------------------------------------------
def share_line(m, i):
    """The fewest men keeping every enemy neighbour of fief i at or under the share line (0 if none)."""
    return max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in reaction.enemy_neighbours(m, i)] or [0])


def army_bill(m, owner):
    """What a shape costs to hold (Chris: an empire of 5 with 4 on the front beats 5 all exposed):
    -> (bill, exposed, held). bill = the men every owned fief needs to stay SAFE by share against its
    enemy neighbours, the capital against every enemy two steps out; exposed = owned fiefs with an
    enemy neighbour."""
    mine = owned(m, owner)
    bill = exposed = 0
    for i in mine:
        need = share_line(m, i)
        exposed += need > 0
        if m.is_capital(i) and len(mine) > 1:
            need = max(need, capital_line(m, i))
        bill += need
    return bill, exposed, len(mine)


def free_army(m, owner):
    """Chris's attackable army: the men owned, plus what the topped-out fiefs' gold would buy, less
    the army bill (every fief's gate line; the back line needs 0). -> (free, men, buyable, bill)."""
    rate = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
    mine = owned(m, owner)
    men = sum(m.r16(m.fief(i) + M.F_MEN) for i in mine)
    buy = sum(m.r16(m.fief(i) + M.F_GOLD) * 10 // rate for i in mine if capped(m, i))
    bill = army_bill(m, owner)[0]
    return men + buy - bill, men, buy, bill


def holes(m, owner):
    """Enemy fiefs the empire nearly surrounds: at least two neighbours and at least half of them
    owned. Taking one turns owned front fiefs into interior (Chris)."""
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    out = []
    for t in range(n):
        if m.province_ai_state(t) == M.EMPTY or m.fief_owner(t) == owner:
            continue
        nb = [b for b in m.neighbor_rows.get(t, []) if b < n and m.province_ai_state(b) != M.EMPTY]
        mine = sum(1 for b in nb if m.fief_owner(b) == owner)
        if mine >= 2 and mine * 2 >= len(nb):
            out.append(t)
    return out


# --- the other verbs: Move and Send ---------------------------------------------------------
def move_men(m, src, dst, men, lead=False):
    """The Move command (driver_move $96D1 + effect_move $8CA5): men to an adjacent owned fief, at
    most min(men, the destination's header room); morale/skill/arms blend into the destination by
    men (weighted_average_capped); an emptied source loses its military stats; led by the lord
    from the capital, the capital moves with him. -> men moved."""
    from . import vmprims as P
    if dst not in m.neighbor_rows.get(src, []) or m.fief_owner(dst) != m.fief_owner(src):
        return 0
    fs, fd = m.fief(src), m.fief(dst)
    hdr = m.r16(fd + M.F_HEADER)
    men = min(men, m.r16(fs + M.F_MEN), hdr - m.r16(fd + M.F_MEN))
    if men < 1:
        return 0
    for off in (M.F_MORALE, M.F_SKILL, M.F_ARMS):
        m.w16(fd + off, P.scaled_force_transfer(m.r16(fd + off), m.r16(fs + off), men, m.r16(fd + M.F_MEN), hdr))
    m.w16(fd + M.F_MEN, m.r16(fd + M.F_MEN) + men)
    m.w16(fs + M.F_MEN, m.r16(fs + M.F_MEN) - men)
    P.clear_military_stats_if_no_men(m, src)
    if lead and m.is_capital(src) and not m.r8(M.DAIMYO_WEAKNESS_FLAG + m.fief_owner(src)):
        m.w8(M.FIEF_IS_CAPITAL + src, 0)
        m.w8(M.FIEF_IS_CAPITAL + dst, 1)
        m.w8(M.PROVINCE_AI_STATE + dst, 5)
    return men


def send(m, src, dst, rice, gold):
    """The Send command (driver_send $9A62, effect_send $8BE5): rice and gold to any owned fief,
    each at most min(the receiver's header room, what the sender has). -> (rice, gold) sent."""
    if dst == src or m.fief_owner(dst) != m.fief_owner(src):
        return 0, 0
    fs, fd = m.fief(src), m.fief(dst)
    hdr = m.r16(fd + M.F_HEADER)
    rice = max(0, min(rice, m.r16(fs + M.F_RICE), hdr - m.r16(fd + M.F_RICE)))
    gold = max(0, min(gold, m.r16(fs + M.F_GOLD), hdr - m.r16(fd + M.F_GOLD)))
    for off, v in ((M.F_RICE, rice), (M.F_GOLD, gold)):
        m.w16(fd + off, m.r16(fd + off) + v)
        m.w16(fs + off, m.r16(fs + off) - v)
    return rice, gold


# --- depots: interior fiefs feed the front --------------------------------------------------
GARRISON = 0                            # revolts and riots need more than 2 men (revolt_eligible $9E21,
                                        # riot_eligible $9DA3): an empty interior fief cannot rise (Chris)
MARCH_MIN = 10                          # fewer movable men than this is not worth a command
SEND_MIN = 20


def front_distance(m, owner):
    """{owned fief: steps to the nearest owned fief with an enemy neighbour} (front = 0)."""
    mine = set(owned(m, owner))
    dist = {i: 0 for i in mine if reaction.enemy_neighbours(m, i)}
    frontier = list(dist)
    while frontier:
        nxt = []
        for a in frontier:
            for b in m.neighbor_rows.get(a, []):
                if b in mine and b not in dist:
                    dist[b] = dist[a] + 1
                    nxt.append(b)
        frontier = nxt
    return dist


def depot_move(m, idx):
    """An interior fief's command, or None: march its spare men a step toward the front, else send
    its spare gold and rice to the front fief least able to field its army."""
    owner = m.fief_owner(idx)
    dist = front_distance(m, owner)
    d = dist.get(idx)
    if not d:                                       # on the front, or cut off from it
        return None
    f = m.fief(idx)
    keep = max(GARRISON, capital_line(m, idx) if m.is_capital(idx) else 0)
    spare = m.r16(f + M.F_MEN) - keep
    if spare >= MARCH_MIN and m.r16(f + M.F_MORALE) >= reaction_cliff():
        steps = [b for b in m.neighbor_rows.get(idx, []) if dist.get(b) == d - 1]
        if steps:
            dst = max(steps, key=lambda b: m.r16(m.fief(b) + M.F_HEADER) - m.r16(m.fief(b) + M.F_MEN))
            if m.r16(m.fief(dst) + M.F_HEADER) - m.r16(m.fief(dst) + M.F_MEN) >= MARCH_MIN:
                return ("move", dst, spare)
    front = [i for i, k in dist.items() if k == 0]
    if not front:
        return None
    def short(i):                                   # what it lacks to send its whole army
        g = m.fief(i)
        return max(0, m.r16(g + M.F_MEN) - m.r16(g + M.F_GOLD)) + max(0, m.r16(g + M.F_MEN) - m.r16(g + M.F_RICE))
    dst = max(front, key=short)
    if short(dst) <= 0:
        return None
    spare_gold = m.r16(f + M.F_GOLD) - 20
    spare_rice = m.r16(f + M.F_RICE) - 2 * (m.r16(f + M.F_MEN) // 2 + 1)    # this year's and next upkeep
    g = m.fief(dst)
    want_g = max(0, m.r16(g + M.F_MEN) - m.r16(g + M.F_GOLD))
    want_r = max(0, m.r16(g + M.F_MEN) - m.r16(g + M.F_RICE))
    rice, gold = min(max(0, spare_rice), want_r), min(max(0, spare_gold), want_g)
    if rice + gold >= SEND_MIN:
        return ("send", dst, rice, gold)
    return None


# --- staging: one campaign at a time ---------------------------------------------------------
# Chris: the economy is only a means to an overwhelming army, and that army must be focused on the
# front so the momentum keeps rolling. The greedy empire spread its men over every front fief (two to
# four times the army bill) while each attack came from one fief alone, and its new fiefs, the gateways
# to what was left, were the ones left weak. So the empire picks one target, and the fief that will
# launch it draws the spare men and gold of every other owned fief.
STAGING = False                         # one campaign at a time: measured worse (#48), kept for the planner
MARGIN = 115                            # percent of its own line a fief keeps before it gives men away
AIM_KEEP = 0                            # #133: 1 keep the share line only against a neighbour that would pick us (aim_keep); 2 also no cover from a fief any AI commits on
_AK = {}


def aim_keep(m, i):
    """#133 (Chris: "being 2nd lowest means you don't have to be strongest, but it is fragile"): the fewest men
    fief i can hold with no enemy neighbour picking it (ai_vm.ai_war_aim: the weakest by the cartridge's own walk,
    whatever its commit gates say), on the look-ahead board of aimed_state (the Summer harvest, then every AI
    fief's biggest recruit, which can make the second lowest the lowest). The full share line stays when we are
    picked even at it (the only neighbour: always hunted), or when a neighbour's war commits on a fief beside us
    (the takeover moves its army next door). Memoised on the board within the season."""
    sl = share_line(m, i)
    if not sl:
        return 0
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    t = (m.r16(M.CURRENT_GAME_YEAR), m.season)
    if _AK.get("t") != t:
        _AK.clear()
        _AK["t"] = t
    key = (i, tuple((m.fief_owner(j), m.province_ai_state(j), m.r16(m.fief(j) + M.F_MEN), m.r16(m.fief(j) + M.F_RICE),
                     m.r16(m.fief(j) + M.F_GOLD)) for j in range(n)))
    if key in _AK:
        return _AK[key]
    f, nbs, beside, sel = m.fief(i), reaction.enemy_neighbours(m, i), set(m.neighbor_rows.get(i, ())), m.selected
    with forecast.held(m):
        if m.season == 1:
            forecast.harvest_all(m)
        forecast.grow_ai(m, p=1.0)

        def picked(k):
            m.w16(f + M.F_MEN, k)
            return any(ai_vm.ai_war_aim(m, e)[0] == i for e in nbs)
        m.w16(f + M.F_MEN, sl)
        moving = any(ok and t_ != i and t_ in beside for t_, ok in (ai_vm.ai_war_aim(m, e) for e in nbs))
        if AIM_KEEP >= 2 and not moving:        # #133 (Chris): the smallest army will be attacked or will hire. A fief
            doomed = set()                      # any AI commits on this season is no cover: whoever takes it, it
            for x in range(n):                  # leaves the attacker's list or changes its men, so count it as strong
                if m.province_ai_state(x) == M.AI_HOME:
                    t_, ok = ai_vm.ai_war_aim(m, x)
                    if ok and t_ is not None and t_ != i and t_ < n:
                        doomed.add(t_)
            for w in doomed:
                fw = m.fief(w)
                m.w16(fw + M.F_MEN, 4 * sl + 1000)
                m.w16(fw + M.F_RICE, max(m.r16(fw + M.F_RICE), 4 * sl + 1000))
        if moving or picked(sl):
            k = sl
        else:
            lo, hi = 0, sl
            while lo < hi:
                mid = (lo + hi) // 2
                if picked(mid):
                    lo = mid + 1
                else:
                    hi = mid
            k = lo
    m.selected = sel
    _AK[key] = k
    return k


def own_need(m, i):
    """The men fief i keeps for itself: its share line (with margin) if exposed, the capital's line.
    AIM_KEEP (#133): the line against the neighbours that would pick it, not the share line against all."""
    mine = owned(m, m.fief_owner(i))
    need = (aim_keep(m, i) if AIM_KEEP else share_line(m, i)) * MARGIN // 100
    if m.is_capital(i) and len(mine) > 1:
        need = max(need, capital_line(m, i))
    return need


def campaign(m, owner):
    """(target, stager) for the empire, or None: among the enemy fiefs the empire borders, the one
    the bordering owned fief is closest to taking (men it lacks to win, as if it could send them
    all), the stager being that owned fief. Cached per season."""
    key = (m.r16(M.CURRENT_GAME_YEAR), getattr(m, "season", 0), owner, tuple(owned(m, owner)))
    if _CAMPAIGN.get("key") == key:
        return _CAMPAIGN["val"]
    best = None
    goal = pocket_targets(m, owner)[0]                  # #60: stage toward the line's / pocket's next fief
    for i in owned(m, owner):
        for t in reaction.enemy_neighbours(m, i):
            if goal and t not in goal:
                continue
            led = m.is_capital(i)
            a, d = game.siege_strengths(m, i, t, 0, led)
            per_man = 3 if led else 2
            need = max(0, (d - a) // per_man + 1)               # men that win the calculated battle
            lack = need + own_need(m, i) - m.r16(m.fief(i) + M.F_MEN)
            cand = (lack, -m.r16(m.fief(i) + M.F_MEN), t, i)
            if best is None or cand < best:
                best = cand
    val = (best[2], best[3]) if best else None
    _CAMPAIGN.update(key=key, val=val)
    return val


_CAMPAIGN = {}


def distance_to(m, owner, goal):
    """{owned fief: steps to goal through owned fiefs}."""
    mine = set(owned(m, owner))
    dist, frontier = {goal: 0}, [goal]
    while frontier:
        nxt = []
        for a in frontier:
            for b in m.neighbor_rows.get(a, []):
                if b in mine and b not in dist:
                    dist[b] = dist[a] + 1
                    nxt.append(b)
        frontier = nxt
    return dist


def staging_move(m, idx):
    """A non-stager fief's command toward the campaign, or None: march men above its own need a step
    toward the stager, else send spare gold and rice to the stager when it lacks them."""
    owner = m.fief_owner(idx)
    c = campaign(m, owner)
    if not c or c[1] == idx:
        return None
    target, stager = c
    dist = distance_to(m, owner, stager)
    d = dist.get(idx)
    if d is None:
        return None
    f = m.fief(idx)
    spare = m.r16(f + M.F_MEN) - own_need(m, idx)
    if spare >= MARCH_MIN and m.r16(f + M.F_MORALE) >= reaction_cliff():
        steps = [b for b in m.neighbor_rows.get(idx, []) if dist.get(b) == d - 1]
        room = lambda b: m.r16(m.fief(b) + M.F_HEADER) - m.r16(m.fief(b) + M.F_MEN)
        steps = [b for b in steps if room(b) >= MARCH_MIN]
        if steps:
            return ("move", max(steps, key=room), spare)
    if not capped(m, idx):                      # the economy grows first, then feeds the army
        return None
    g = m.fief(stager)
    want_g = max(0, m.r16(g + M.F_MEN) + 50 - m.r16(g + M.F_GOLD))     # a gold per man sent, and a hire
    want_r = max(0, m.r16(g + M.F_MEN) - m.r16(g + M.F_RICE))
    spare_gold = m.r16(f + M.F_GOLD) - 20
    spare_rice = m.r16(f + M.F_RICE) - max(m.r16(f + M.F_MEN), 2 * (m.r16(f + M.F_MEN) // 2 + 1))
    rice, gold = min(max(0, spare_rice), want_r), min(max(0, spare_gold), want_g)
    if rice + gold >= SEND_MIN:
        return ("send", stager, rice, gold)
    return None


# --- the planner: targets matched to sources within the free army ----------------------------
# Chris: count the free army (the men owned and buyable, less every fief's gate line), price each
# attack, and distribute: the number of targets falls out of the math, each from its own source (one
# command per fief a season), and a hole the empire nearly surrounds is worth the front it removes.
# Measured before building: 70-89% of the free army idled through the middle game, and two to three
# enemy holes stayed open four to eight years.
PLANNER = False                         # measured neutral (185 vs 186 unified, #48); kept as the foundation
MAX_TARGETS = 8


def send_needed(m, src, t):
    """(men, led) to send from src so the attack wins the calculated battle and the new fief, holding
    the survivors plus the half of the garrison that defects, clears its own share line; None if the
    source's header could never hold that many."""
    best = None
    for led in ((False, True) if m.is_capital(src) else (False,)):
        a, d = game.siege_strengths(m, src, t, 0, led)
        win = max(1, (d - a) // (3 if led else 2) + 1)
        defect = m.r16(m.fief(t) + M.F_MEN) // 2
        line = max([m.fief_men_if_provisioned(e) * 52 // 48 + 1
                    for e in reaction.enemy_neighbours(m, t) if m.fief_owner(e) != m.fief_owner(src)] or [0])
        men = max(win, line - defect)
        if best is None or men < best[0]:
            best = (men, led)
    if best and best[0] > m.r16(m.fief(src) + M.F_HEADER):
        return None
    return best


def target_gain(m, owner, src, t, men):
    """What taking t from src is worth: the army bill it removes (the holes), its harvest, a capital."""
    from . import ev
    before = army_bill(m, owner)[0]
    capital = m.is_capital(t)
    with forecast.held(m):
        ft, fs = m.fief(t), m.fief(src)
        m.w8(M.FIEF_TO_DAIMYO_MAP + t, owner)
        m.w8(M.FIEF_IS_CAPITAL + t, 0)
        m.w16(ft + M.F_MEN, men + m.r16(ft + M.F_MEN) // 2)
        m.w16(fs + M.F_MEN, max(0, m.r16(fs + M.F_MEN) - men))
        after = army_bill(m, owner)[0]
        inc = ev.income_capacity(m, t)
    return (before - after) + inc // 4 + (300 if capital else 0)


def plan(m, owner):
    """{source: (target, men, led)} for this season: distinct sources, total men within the free
    army, the most total gain. Cached per season."""
    key = (m.r16(M.CURRENT_GAME_YEAR), getattr(m, "season", 0), owner)
    if _PLAN.get("key") == key:
        return _PLAN["val"]
    free = free_army(m, owner)[0]
    options = {}                                    # target -> [(gain, men, src, led)]
    for src in owned(m, owner):
        for t in reaction.enemy_neighbours(m, src):
            sn = send_needed(m, src, t)
            if sn is None or sn[0] > free:
                continue
            g = target_gain(m, owner, src, t, sn[0])
            options.setdefault(t, []).append((g, sn[0], src, sn[1]))
    targets = sorted(options, key=lambda t: -max(o[0] for o in options[t]))[:MAX_TARGETS]
    best = [0, {}]

    def search(k, used, budget, value, chosen):
        if value > best[0]:
            best[0], best[1] = value, dict(chosen)
        if k == len(targets):
            return
        t = targets[k]
        for g, men, src, led in options[t]:
            if src not in used and men <= budget and g > 0:
                chosen[src] = (t, men, led)
                search(k + 1, used | {src}, budget - men, value + g, chosen)
                del chosen[src]
        search(k + 1, used, budget, value, chosen)
    search(0, frozenset(), free, 0, {})
    _PLAN.update(key=key, val=best[1])
    return best[1]


_PLAN = {}


def plan_move(m, idx, rng):
    """This fief's part in the plan, or None. A source attacks once loaded and the all-SAFE check
    passes, else hires toward the men it needs; any other fief marches its men above its own need
    toward the nearest source, or (topped out) sends gold and rice to the source furthest from loaded."""
    owner = m.fief_owner(idx)
    p = plan(m, owner)
    if not p:
        return None
    f = m.fief(idx)
    if idx in p:
        t, men, led = p[idx]
        if t not in reaction.enemy_neighbours(m, idx):
            return None
        if getattr(m, "season", 0) in SEASONS and war_cap(m, idx) >= men:
            ok = []
            for mv in candidates(m, idx):
                if mv[0] == t and mv[1] >= men:
                    good, v = score(m, idx, mv)
                    if good:
                        ok.append((v, mv))
            if ok:
                return ("attack", max(ok)[1])
        mv = best_attack(m, idx)                    # the plan's target is not ready: take what is
        if mv:
            return ("attack", mv)
        need = men + own_need(m, idx)
        if (capped(m, idx) and m.r16(f + M.F_MEN) < need and m.r16(f + M.F_GOLD) > men
                and m.r16(f + M.F_MORALE) >= MORALE_FLOOR):    # the economy grows first
            return ("hire", need)
        return None
    sources = list(p)
    dist = {}
    for s_ in sources:
        for k, v in distance_to(m, owner, s_).items():
            dist[k] = min(dist.get(k, 99), v)
    d = dist.get(idx)
    spare = m.r16(f + M.F_MEN) - own_need(m, idx)
    if d and spare >= MARCH_MIN and m.r16(f + M.F_MORALE) >= reaction_cliff():
        room = lambda b: m.r16(m.fief(b) + M.F_HEADER) - m.r16(m.fief(b) + M.F_MEN)
        steps = [b for b in m.neighbor_rows.get(idx, []) if dist.get(b) == d - 1 and room(b) >= MARCH_MIN]
        if steps:
            return ("move", max(steps, key=room), spare)
    if capped(m, idx):
        def lack(s_):
            g = m.fief(s_)
            men_s = p[s_][1]
            return max(0, men_s - m.r16(g + M.F_GOLD)) + max(0, men_s - m.r16(g + M.F_RICE))
        dst = max(sources, key=lack)
        g = m.fief(dst)
        men_s = p[dst][1]
        want_g = max(0, men_s + 50 - m.r16(g + M.F_GOLD))
        want_r = max(0, men_s - m.r16(g + M.F_RICE))
        spare_gold = m.r16(f + M.F_GOLD) - 20
        spare_rice = m.r16(f + M.F_RICE) - max(m.r16(f + M.F_MEN), 2 * (m.r16(f + M.F_MEN) // 2 + 1))
        rice, gold = min(max(0, spare_rice), want_r), min(max(0, spare_gold), want_g)
        if rice + gold >= SEND_MIN:
            return ("send", dst, rice, gold)
    return None


# --- the pocket planner: plan the shape several conquests out (#60) --------------------------
# Chris: look ahead far enough to see whether conquest can make pockets of fiefs with no enemy
# neighbour, so the army focuses on one front and the back line develops. On the 17-fief map a pocket
# takes 3-5 conquests to appear (Kinki: Settsu, Yamato, Yamashiro, Iga + Omi or Iseshima is 4 interior
# behind a 2-fief front), so LOOKAHEAD's two conquests never see one. The goal is the reachable empire
# with the fewest men per back-line fief gained: men to take it (fought_need, skill-aware) plus the
# change in the army bill, over the interior fiefs gained. Only the goal's targets are attacked.
POCKET = False
POCKET_DEPTH = 4
POCKET_STRICT = True                    # no goal target ready: wait (False: take the greedy pick)
POCKET_KEEP = 125                       # keep the standing goal unless the new best is this much cheaper (%)


def _foe(m, j, me):
    """An AI-held fief (enemy_neighbours' test, for any fief)."""
    return j < m.r16(M.SCENARIO_FIEF_COUNT) and m.province_ai_state(j) == 0 and m.fief_owner(j) != me


def shape_bill(m, me, T):
    """army_bill of a hypothetical empire T (every fief outside T as it stands) -> (bill, interior)."""
    bill = inner = 0
    for i in T:
        foes = [e for e in m.neighbor_rows.get(i, []) if e not in T and _foe(m, e, me)]
        inner += not foes
        need = max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in foes] or [0])
        if m.is_capital(i) and m.fief_owner(i) == me and len(T) > 1:
            seen, frontier, far = {i}, [i], set()      # capital_line: every enemy two steps out through T
            for _ in range(2):
                nxt = []
                for a in frontier:
                    for b in m.neighbor_rows.get(a, []):
                        if b not in seen:
                            seen.add(b)
                            if b in T:
                                nxt.append(b)
                            elif _foe(m, b, me):
                                far.add(b)
                frontier = nxt
            need = max([need] + [m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in far])
        bill += need
    return bill, inner


def _pocket_price(m, owner, E, T, base):
    """Men per back-line fief gained by going from E to T, or None if T gains none."""
    bill, inner = shape_bill(m, owner, T)
    gain = inner - base[1]
    if gain <= 0:
        return None
    cost = sum(fought_need(m, t) for t in T - E)
    return (cost + max(0, bill - base[0])) / gain


def pocket(m, owner):
    """The goal empire (frozenset) or None: of every connected empire within POCKET_DEPTH conquests,
    the cheapest in men per back-line fief gained. Sticky (POCKET_KEEP) so the army does not turn."""
    E = frozenset(owned(m, owner))
    key = (m.r16(M.CURRENT_GAME_YEAR), getattr(m, "season", 0), owner, E)
    if _POCKET.get("key") == key:
        return _POCKET["goal"]
    base = shape_bill(m, owner, E)
    best, lvl = None, {E}
    for k in range(1, POCKET_DEPTH + 1):
        nxt = set()
        for S in lvl:
            for i in S:
                for j in m.neighbor_rows.get(i, []):
                    if j not in S and _foe(m, j, owner):
                        nxt.add(S | {j})
        lvl = nxt
        for T in lvl:
            p = _pocket_price(m, owner, E, T, base)
            if p is not None and (best is None or (p, k) < best[:2]):
                best = (p, k, T)
    goal = best[2] if best else None
    old = _POCKET.get("goal")
    if old and old > E and all(_foe(m, t, owner) for t in old - E):
        p_old = _pocket_price(m, owner, E, old, base)
        if p_old is not None and (best is None or p_old * 100 <= best[0] * POCKET_KEEP):
            goal = old
    if goal != old:
        POCKET_LOG.append((m.r16(M.CURRENT_GAME_YEAR), getattr(m, "season", 0), owner,
                           sorted(goal - E) if goal else None))
    _POCKET.update(key=key, goal=goal)
    return goal


_POCKET = {}
POCKET_LOG = []


LINE = ()                               # an opening line (Chris: Echigo -> Kaga -> Noto): fiefs to take in order


def pocket_targets(m, owner):
    """The fiefs the empire may attack now: the next fief of the opening LINE until the line is done,
    then the pocket goal's fiefs it borders -> (targets or None, strict). A line fief the empire
    does not border breaks the line (the map moved on)."""
    mine = set(owned(m, owner))
    for t in LINE:
        if _foe(m, t, owner):
            if any(b in mine for b in m.neighbor_rows.get(t, [])):
                return {t}, True
            break
    goal = pocket(m, owner) if POCKET else None
    if not goal:
        return None, False
    return {t for t in goal - mine if any(b in mine for b in m.neighbor_rows.get(t, []))}, POCKET_STRICT


# --- the decision ---------------------------------------------------------------------------
MEN_STEPS, RICE_STEPS = 12, 6
SEASONS = (2, 3, 0)                     # after the harvest, while the rice lasts; never Summer


def _spread(lo, hi, n):
    if hi <= lo:
        return [lo]
    return sorted({lo + (hi - lo) * k // (n - 1) for k in range(n)})


def candidates(m, idx):
    """Every (target, men, rice, led) worth pricing from this fief: from the fewest men that win to
    the War command's cap, rice from 1 to all it may carry."""
    f = m.fief(idx)
    rice_have = m.r16(f + M.F_RICE)
    for t in targets(m, idx):
        for led in ((False, True) if m.is_capital(idx) and not FOUGHT else (False,)):
            k = min_men(m, idx, t, led)
            if k is None:
                continue
            for men in _spread(k, war_cap(m, idx), MEN_STEPS):
                for rice in _spread(1, min(rice_have, men), RICE_STEPS):
                    yield t, men, rice, led


COORD = 0                               # #76: the coordinated attack (Chris: "result = unsafe might have to be
                                        # solved with a double attack"). A winning move that leaves the prize or
                                        # another fief past the gate is accepted if the owned fiefs that have not
                                        # yet acted this season can mend it on their turns: Move their spare men
                                        # in (1), or also attack the threat (2). Their commands are pledged.
COORD_MAX = 4                           # most follow-up commands a plan may pledge
COORD_MIN = 0                           # fiefs held before an attack may count on follow-ups (0: any)
COORD_MARGIN = 100                      # percent of the forecast's kept men the prize is planned with
COORD_WALL = False                      # (Chris) follow-ups only at the header wall: when no owned neighbour of
                                        # the target can field the hold-sized line within its header. Below the
                                        # wall a solo strike exists, and MIRR weighs it against growth as before.


def past_wall(m, owner, T):
    """Is T past the header wall: every owned neighbour's hold-sized line (_stage_line) over its header?"""
    srcs = [S for S in m.neighbor_rows.get(T, []) if m.fief_owner(S) == owner
            and m.province_ai_state(S) != M.EMPTY]
    return bool(srcs) and all(_stage_line(m, S, T, owner)[1] > m.r16(m.fief(S) + M.F_HEADER) for S in srcs)


def _coord_ok(m, owner, T):
    """May an attack on T count on follow-ups (pre-attack map)?"""
    if not COORD or len(owned(m, owner)) < COORD_MIN:
        return False
    return not COORD_WALL or past_wall(m, owner, T)


def wall_help(m, owner, S, T):
    """The spare men the prize's other SAFE owned neighbours could Move in after the strike."""
    st = empire(m, owner)
    out = 0
    for b in m.neighbor_rows.get(T, []):
        if b == S or st.get(b) != SAFE:
            continue
        keep = own_need(m, b)
        if m.is_capital(b) and len(st) > 1:
            keep = max(keep, capital_line(m, b))
        out += max(0, m.r16(m.fief(b) + M.F_MEN) - keep)
    return out
COORD_LOG = []                          # (year, season, fief, dst, kind or plan, event)
_PLEDGE = {}                            # owner -> {"key": (year, season), "do": {fief: (kind, dst, men)}}


def _over(m, owner, allow):
    return [i for i, st in empire(m, owner).items() if RANK[st] > allow(i)]


def _coord_move(m, owner, bad, acted, used):
    best = None
    for v in bad:
        for c in m.neighbor_rows.get(v, []):
            if (c in acted or c in used or c == v or m.fief_owner(c) != owner
                    or m.province_ai_state(c) == M.EMPTY or fief_state(m, c) != SAFE):
                continue
            fc = m.fief(c)
            keep = own_need(m, c)
            if m.is_capital(c):
                keep = max(keep, capital_line(m, c))
            spare = m.r16(fc + M.F_MEN) - keep
            if spare < MARCH_MIN or m.r16(fc + M.F_MORALE) < reaction_cliff():
                continue
            if best is None or spare > best[3]:
                best = (c, "move", v, spare)
        if best:
            return best
    return None


def _coord_attack(m, owner, bad, acted, used):
    for v in bad:
        for e in reaction.enemy_neighbours(m, v):
            if ai_vm.fief_men_ratio_pct(m, e, v) <= SHARE:
                continue
            for h in m.neighbor_rows.get(e, []):
                if (h in acted or h in used or h == v or m.fief_owner(h) != owner
                        or m.province_ai_state(h) == M.EMPTY or fief_state(m, h) != SAFE):
                    continue
                k = min_men(m, h, e)
                if k is None:
                    continue
                men = min(war_cap(m, h), max(k, m.r16(m.fief(h) + M.F_MEN) - own_need(m, h)))
                if men >= k:
                    return (h, "attack", e, men)
    return None


def coord_fix(m, owner, allow, prize=None):
    """On the map as it stands (call inside forecast.held): pledged commands by owned fiefs that have not
    acted this season that bring every owned fief within allow(i) -> [(fief, kind, dst, men)] or None.
    Greedy, one step at a time, the map re-read after each: Moves of spare men (over each helper's own
    line on this map) from unacted SAFE neighbours of a fief over the gate; with COORD >= 2, failing
    that, a winning attack on one of its threats from an unacted SAFE neighbour of the threat."""
    acted = getattr(m, "acted", set())
    if prize is not None and COORD_MARGIN < 100:   # a battle that keeps fewer men than the forecast's mean
        fp = m.fief(prize)
        m.w16(fp + M.F_MEN, m.r16(fp + M.F_MEN) * COORD_MARGIN // 100)
    plan, used = [], set()
    for _ in range(COORD_MAX + 1):
        bad = _over(m, owner, allow)
        if not bad:
            return plan if capital_ok(m, owner) else None
        if len(plan) >= COORD_MAX:
            return None
        step = _coord_move(m, owner, bad, acted, used)
        if step is None and COORD >= 2:
            step = _coord_attack(m, owner, bad, acted, used)
        if step is None:
            return None
        c, kind, dst, men = step
        used.add(c)
        if kind == "move":
            men = move_men(m, c, dst, men)
            if not men:
                return None
        else:
            rice = min(men, m.r16(m.fief(c) + M.F_RICE))
            if not player_war(m, c, dst, men, rice):
                return None
            allow = (lambda a, d: (lambda i: max(a(i), RANK[tolerance(m, owner)]) if i == d else a(i)))(allow, dst)
        plan.append((c, kind, dst, men))
    return None


def coord_act(m, idx, rng):
    """A pledged follow-up on this fief's turn -> True if it took the turn."""
    owner = m.fief_owner(idx)
    pl = _PLEDGE.get(owner)
    key = (m.r16(M.CURRENT_GAME_YEAR), m.season)
    if not pl or pl["key"] != key or idx not in pl["do"]:
        return False
    kind, dst, men = pl["do"].pop(idx)
    yr = key[0]
    if kind == "move":
        if m.fief_owner(dst) != owner:
            COORD_LOG.append((yr, m.season, idx, dst, kind, "lost before"))
            return False
        n = move_men(m, idx, dst, men)
        COORD_LOG.append((yr, m.season, idx, dst, kind, "moved"))
        return bool(n)
    if m.fief_owner(dst) == owner or dst not in targets(m, idx):
        return False
    rice = min(men, m.r16(m.fief(idx) + M.F_RICE))
    if RICE_DAYS and rice < rice_for(men):
        COORD_LOG.append((yr, m.season, idx, dst, kind, "no rice"))
        return False
    with forecast.held(m):                      # a second wave was priced from the lab's table (#80): no re-check
        ok = kind == "wave" or player_war(m, idx, dst, men, rice)
    if not ok:
        COORD_LOG.append((yr, m.season, idx, dst, kind, "no longer wins"))
        return False
    LOG.append((yr, m.season, idx, dst, men, rice, False))
    won = player_war(m, idx, dst, men, rice, rng=rng)
    CONQ.append((yr, m.season, idx, dst, men, bool(won), fief_state(m, dst) if won else None,
                 len(owned(m, owner))))
    COORD_LOG.append((yr, m.season, idx, dst, kind, "won" if won else "lost"))
    return True


def coord_after_win(m, idx, t, may=True):
    """After a real win: pledge the follow-ups the map now needs (the battle's men differ from the forecast)."""
    owner = m.fief_owner(idx)
    tol = RANK[tolerance(m, owner)]
    allow = lambda i: tol if i == t else 0
    if not may or (not _over(m, owner, allow) and capital_ok(m, owner)):
        return
    key = (m.r16(M.CURRENT_GAME_YEAR), m.season)
    with forecast.held(m):
        plan = coord_fix(m, owner, allow)
    if plan:
        _PLEDGE[owner] = {"key": key, "do": {c: (k, d, n) for c, k, d, n in plan}}
        COORD_LOG.append((*key, idx, t, [tuple(p) for p in plan], "pledged"))
    else:
        COORD_LOG.append((*key, idx, t, None, "unmended"))


# Empty-and-refill (Chris, 2026-12-03, #131; #130's logistics ceiling: in 9 of the 10 old-age games the longest spell
# without an attack is class B, the men to win and hold in reach but not the striker's own keep on top): *strike with
# everything, then refill before the enemy's next turn.* The source may drop the keep it holds against enemy neighbours
# that have already acted this season (m.acted; the order is shuffled each season, #62), never against those still to
# move; and owned fiefs that have not acted must Move it back to its full line THIS season, because next season's
# shuffle may put any enemy first (the AI's War has no season gate). The capital qualifies only when every enemy
# within two steps (capital_line's set) has acted. The refills are pledged in their own table and made at the start
# of the donor's turn, ahead of every other rule (COORD's and the waves' pledges wait behind morale_guard and friends).
REFILL = 0                              # 1: on
REFILL_LOG = []                         # (year, season, source, target, plan or None, event)
_REFILL = {}                            # owner -> {"key": (year, season), "do": {donor: (src, men)}}


def _refill_src_ok(m, S):
    """Right after the strike: S holds against every enemy still to act (the capital: no enemy within two steps
    is still to act)."""
    acted = getattr(m, "acted", set())
    if m.is_capital(S) and len(owned(m, m.fief_owner(S))) > 1:
        e = enemies_within(m, S) or (enemies_within(m, S, 3) if CAPITAL_GUARD else set())
        if any(x not in acted for x in e):
            return False
    return grade(fief_state(m, S, skip=acted)) == 0


def _refill_short(m, owner, S):
    """Is S under its full line (its gate against every enemy, and the capital's line)?"""
    if grade(fief_state(m, S)) > 0:
        return True
    return (m.is_capital(S) and len(owned(m, owner)) > 1
            and m.fief_men_if_provisioned(S) < capital_line(m, S))


def refill_fix(m, owner, S, allow, exclude=()):
    """On the map as it stands (inside forecast.held): Moves into S by owned neighbours that have not acted, each
    of its spare men over its own line (_coord_move), until S is back at its full line and every owned fief is
    within allow and capital_ok holds -> [(donor, men)] or None."""
    acted = getattr(m, "acted", set())
    plan, used = [], set(exclude)
    for _ in range(COORD_MAX + 1):
        if not _refill_short(m, owner, S):
            if (any(grade(st) > allow(i) for i, st in gate_empire(m, owner).items())   # score's own test
                    or not capital_ok(m, owner)):
                return None
            return plan
        if len(plan) >= COORD_MAX:
            return None
        step = _coord_move(m, owner, [S], acted, used)
        if step is None:
            return None
        c, _, _, men = step
        used.add(c)
        men = move_men(m, c, S, men)
        if not men:
            return None
        plan.append((c, men))
    return None


def refill_ok(m, owner, S, states, allow):
    """score's fallback, on the post-strike forecast: the only fief past the gate is the source (or the capital's
    line, when the source is the capital), the source holds against every enemy still to act, and a refill plan
    exists. Changes the forecast map (score's forecast.held undoes it)."""
    if any(grade(st) > allow(i) for i, st in states.items() if i != S):
        return False
    if not capital_ok(m, owner) and not m.is_capital(S):
        return False
    if not _refill_src_ok(m, S):
        return False
    return refill_fix(m, owner, S, allow, _pledged(m, owner)) is not None


def _pledged(m, owner):
    """Fiefs already pledged this season (waves, COORD): a refill does not count on them."""
    pl = _PLEDGE.get(owner)
    return set(pl["do"]) if pl and pl["key"] == (m.r16(M.CURRENT_GAME_YEAR), m.season) else set()


def walled(m, owner, S, T):
    """Chris (#131): empty-and-refill is the header wall's tactic. Below it S can hold send + keep, and the depots
    Move men or Send gold and rice to it first (a plain attack); past it no single fief can. -> line > header."""
    return _stage_line(m, S, T, owner)[1] > m.r16(m.fief(S) + M.F_HEADER)


def _refill_pool(m, owner, S, acted=()):
    """The spare men (over their own lines) of S's owned SAFE neighbours not in `acted`."""
    pool = 0
    for c in m.neighbor_rows.get(S, []):
        if c == S or c in acted or m.fief_owner(c) != owner or m.province_ai_state(c) == M.EMPTY:
            continue
        ck = own_need(m, c)
        if m.is_capital(c):
            ck = max(ck, capital_line(m, c))
        pool += max(0, m.r16(m.fief(c) + M.F_MEN) - ck)
    return pool


def refill_keep(m, owner, S, T, send, keep, now):
    """attack_mirr's keep for a line past the header wall (send + keep > header) -> the keep to price. The intent
    (a future season, `now` False): 0, the striker sends all, if the depots' spare men cover the keep; the window
    is score's to find. This season (S not yet acted): the keep against the enemies still to act, if the depots
    that have not acted cover the rest; the capital only when no enemy within two steps is still to act."""
    if send + keep <= m.r16(m.fief(S) + M.F_HEADER):
        return keep
    if not now:
        return 0 if _refill_pool(m, owner, S) >= keep else keep
    acted = getattr(m, "acted", set())
    if S in acted:
        return keep
    if m.is_capital(S) and len(owned(m, owner)) > 1:
        e = enemies_within(m, S) or (enemies_within(m, S, 3) if CAPITAL_GUARD else set())
        if any(x not in acted for x in e):
            return keep
    live = [e for e in reaction.enemy_neighbours(m, S) if e != T and e not in acted]
    low = max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in live] or [0]) * MARGIN // 100
    if low >= keep:
        return keep
    return low if _refill_pool(m, owner, S, acted) >= keep - low else keep


def refill_after(m, idx, t, won):
    """After the real battle (won or lost): pledge the refill the real map needs."""
    owner = m.fief_owner(idx)
    key = (m.r16(M.CURRENT_GAME_YEAR), m.season)
    if not _refill_short(m, owner, idx):
        REFILL_LOG.append((*key, idx, t, None, "full"))
        return
    now = {i: grade(st) for i, st in gate_empire(m, owner).items()}   # the real map: no other fief made worse
    allow = lambda i: 0 if i == idx else now.get(i, 0)
    with forecast.held(m):
        plan = refill_fix(m, owner, idx, allow, _pledged(m, owner))
    if plan:
        _REFILL[owner] = {"key": key, "do": {c: (idx, n) for c, n in plan}}
        REFILL_LOG.append((*key, idx, t, [list(p) for p in plan], "pledged"))
    else:
        REFILL_LOG.append((*key, idx, t, None, "unmended"))


def refill_act(m, idx):
    """A pledged refill on this fief's turn -> True if it took the turn."""
    owner = m.fief_owner(idx)
    pl = _REFILL.get(owner)
    key = (m.r16(M.CURRENT_GAME_YEAR), m.season)
    if not pl or pl["key"] != key or idx not in pl["do"]:
        return False
    src, men = pl["do"].pop(idx)
    if m.fief_owner(src) != owner:
        REFILL_LOG.append((*key, idx, src, None, "lost before"))
        return False
    n = move_men(m, idx, src, men)
    REFILL_LOG.append((*key, idx, src, n, "moved"))
    return bool(n)


def refill_strike(m, idx, mv):
    """Would score accept this move only through the refill?"""
    global REFILL
    REFILL, was = 0, REFILL
    try:
        return not score(m, idx, mv)[0]
    finally:
        REFILL = was


SHIELD_LINE = False                     # #90: the source keeps rice to its enemies' share line, not to all its men
                                        # (16/3005 y44: Kaga, 1,081 men and 596 rice, could not strike a 102-man last fief)
RICE_DAYS = 0                           # #82: an attack carries at least this many days of ration (rice >= days x
                                        # ceil(men/15), consume_daily_battle_rice $830B); the War command carries at
                                        # most one rice a man (about 15 days). 0: off. 31 of 375 attacks went out
                                        # with under 2 days, all lost by starvation (outcome 4), every man to the defender.


def rice_for(men):
    return RICE_DAYS * -(-men // 15) if RICE_DAYS else 1


PRIZE_TAX = False                       # #93: price a prize's harvests at the tax the ladder sets (55; Honganji 30), not
                                        # the conquest's 30 (the ladder raises it within a turn or two): every
                                        # conquest's income was priced about 45% low (Uesugi 3012, year 20: Sagami's
                                        # harvest as ours 1,814, priced 1,020)


def prize_tax(m, T, owner):
    if PRIZE_TAX or RISK:
        return 30 if owner == (3 if m.r16(M.SCENARIO_FIEF_COUNT) == 17 else 20) else 55
    return min(m.r8(M.FIEF_TAX_RATE + T), 30)


# Risk priced (Chris, 2026-11-20, #94: "the model plays it safe because it can usually find inevitability; when
# inevitability is not there we do not gamble on our outs"; "sometimes starting wars hurts your opponents more
# than it hurts you"). The attack's flows are weighted by outcome, each probability measured from the game itself
# (#92's player, 3,299 battles): the battle won (p_win, the lab's table) and the prize kept, by the state it is
# left in, within a year (SAFE 99%, HUNTABLE 97%, COMING 85% / 77% / 73% at 2-4 / 5-8 / 9+ fiefs); won and the
# prize lost (its income and the kept men gone); the battle lost (the men sent gone, and the source lost 10%).
# With RISK the prize may be left past the tolerance when that priced MIRR beats r; the prize is priced at its
# true tax (55), not the conquest's 30 (#93).
RISK = False
RISK_HOLD = {SAFE: (.99, .99, .99), HUNTABLE: (.97, .97, .97), COMING: (.85, .77, .73)}   # round 1 (#92's games)
RISK_SRC = .10
RISK_ROUND2 = ({SAFE: (.95, .96, .97), HUNTABLE: (.97, .95, .97), COMING: (.76, .57, .53)}, .12)  # from round 1's own games
# Round 3 (#134, Chris 2026-12-08: why the stalls): 240 random games of the #133 preset (base133.jsonl, every one
# reproduced), 4,282 conquests: SAFE and HUNTABLE and the lost battle's source (.12) as round 2 had them, but a prize
# left COMING is kept a year .31 (213) at 2-4 fiefs and .37 (239) at 5-8, against round 2's .76 and .57. In the
# old-age losses' stalls 54% of conquests left the prize COMING and 79% of those fell within a season, three in four
# to the clan we took it from: the stall's churn (taken 0.53 a year, lost 0.37).
RISK_ROUND3 = ({SAFE: (.96, .96, .97), HUNTABLE: (.94, .92, .96), COMING: (.31, .37, .49)}, .12)  # #133's own games
# The hole (#134, Chris: *if a frontline fief overextends, it might create a hole and collapse*): RISK priced the
# source's loss only after a lost battle. The same 240 games: the source is lost within a year after a WIN 3/5/2% with
# the prize left SAFE, 3/6/2% HUNTABLE, 9/17/11% COMING (and the prize with it 6/15/9%), at 2-4 / 5-8 / 9+ fiefs; after
# a lost battle 16/16/9%. RISK_HOLE prices the source by outcome, the prize's state and size (full rates, as the lost
# battle's .12 was). Raced against round 3: +5 of 1,920, holdout -4 of 960: null. And the full rates count the
# background (a border fief of ours that launched nothing that season is lost within a year 1.7/2.9/3.3%), so off;
# the netted price (COMING's excess only) is the one to try.
RISK_HOLE = 0
RISK_HOLE_P = ({SAFE: (.03, .05, .02), HUNTABLE: (.03, .06, .02), COMING: (.09, .17, .11)}, (.16, .16, .09))
_RISK_OK = {}


def p_hold(state, fiefs):
    table = RISK_ROUND3[0] if RISK == 3 else RISK_ROUND2[0] if RISK == 2 else RISK_HOLD
    return table[state][0 if fiefs <= 4 else 1 if fiefs <= 8 else 2]


def risk_ok(m, idx, t):
    """With RISK: does the priced attack from idx on t beat r? (cached per owner-season)"""
    owner = m.fief_owner(idx)
    key = (m.r16(M.CURRENT_GAME_YEAR), m.season, idx, t, m.r16(m.fief(idx) + M.F_MEN) // 50)
    if key not in _RISK_OK:
        if len(_RISK_OK) > 5000:
            _RISK_OK.clear()
        r = _EMPIRE.get(owner, {}).get("r", 0.01)
        with forecast.held(m):
            p = attack_mirr(m, owner, idx, t, army_bill(m, owner)[0], r)
        _RISK_OK[key] = bool(p and p["mirr"] > r)
    return _RISK_OK[key]


def score(m, idx, move):
    """_score's (ok, value); with HOLD_PRICE (#158) an approved strike is vetoed when waiting for the cheapest line
    is the smaller expected delay."""
    ok, v = _score(m, idx, move)
    if ok and HOLD_PRICE and not _hp_ok(m, idx, move[0], move[1]):
        return False, None
    return ok, v


def _score(m, idx, move):
    """(ok, value) of a move. ok: it wins and every owned fief is SAFE after it. value, in order:
    the owned fiefs left with no enemy neighbour, the target's harvest, the rice carried (it lands
    in the new fief: its upkeep and its shield; gold is fixed at one per man), then fewer men."""
    from . import ev
    t, men, rice, led = move
    owner = m.fief_owner(idx)
    if RICE_DAYS and min(rice, m.r16(m.fief(idx) + M.F_RICE), men) < rice_for(min(men, war_cap(m, idx))):
        return False, None
    before = gate_empire(m, owner) if LOCAL_GATE or GATE_SCOPE else {}
    cap_before = GATE_SCOPE and capital_ok(m, owner)   # #131: the capital's line binds if it held, or S is it
    may = COORD and _coord_ok(m, owner, t)
    risky = RISK and not _coming_veto(len(owned(m, owner))) and risk_ok(m, idx, t)
    wall = REFILL and walled(m, owner, idx, t)     # #131: only past the header wall (the pre-strike map)
    with forecast.held(m):
        if not player_war(m, idx, t, men, rice, led):
            return False, None
        states = gate_empire(m, owner)
        tol = RANK[tolerance(m, owner)]                # the prize may be left up to the tolerance; the rest SAFE
        # LOCAL_GATE (#74): the source and the prize as before; every other fief no worse than it was
        allow = (lambda i: tol if i == t else 0 if i == idx else RANK[before.get(i, SAFE)]) if LOCAL_GATE or GATE_SCOPE             else (lambda i: tol if i == t else 0)
        clean = 1
        if risky and grade(states.get(t, SAFE)) > tol:  # #94: the prize's risk is in the price
            allow = (lambda a: (lambda i: RANK[COMING] if i == t else a(i)))(allow)
        if (any(grade(st) > allow(i) for i, st in states.items())
                or (not capital_ok(m, owner) and (not GATE_SCOPE or cap_before or m.is_capital(idx)))):
            if wall and refill_ok(m, owner, idx, states, allow):
                clean = 0                       # #131: the source refilled this season (forecast; undone on exit)
            elif not may or coord_fix(m, owner, allow, prize=t) is None:
                return False, None
            else:
                clean = 0                       # mended by pledged follow-ups (forecast; undone on exit)
        # the fief the army left keeps a full shield (rice >= men): carrying its rice away left
        # Tokugawa's capital at rice 1 beside 276 men, and a 6-man attack took the faction
        fh = m.fief(idx)
        shield = m.r16(fh + M.F_MEN)
        if SHIELD_LINE:                         # #90: the gate reads min(rice, men): rice to the share line is the shield
            shield = min(shield, max([m.fief_men_if_provisioned(e) * 52 // 48 + 1
                                      for e in reaction.enemy_neighbours(m, idx)] or [0]))
        if m.r16(fh + M.F_RICE) < shield:
            return False, None
        inner = sum(1 for i in states if interior(m, i))
        return True, ((clean,) if COORD or REFILL else ()) + (inner, ev.income_capacity(m, t), rice, -men)


LOOKAHEAD = True


def _next_conquest(m, owner):
    """Every second conquest the empire could make now: (src, target, men, rice, led), each from the
    owned neighbour with the most men to send, at the fewest men that win."""
    mine = owned(m, owner)
    out = []
    for t in {e for i in mine for e in reaction.enemy_neighbours(m, i)}:
        srcs = [i for i in mine if t in m.neighbor_rows.get(i, []) and war_cap(m, i)]
        if not srcs:
            continue
        src = max(srcs, key=lambda i: war_cap(m, i))
        for led in ((False, True) if m.is_capital(src) else (False,)):
            k = min_men(m, src, t, led)
            if k is not None:
                out.append((src, t, k, min(k, m.r16(m.fief(src) + M.F_RICE)), led))
                break
    return out


def plan_value(m, idx, mv):
    """Two conquests deep (Chris: plan the shape): after this move, the best follow-up the empire
    could make, scored by fiefs gained then by the smaller army bill. -> (conquests, -bill)."""
    owner = m.fief_owner(idx)
    with forecast.held(m):
        if not player_war(m, idx, *mv):
            return (0, 0)
        best = (1, -army_bill(m, owner)[0])
        for src, t, men, rice, led in _next_conquest(m, owner):
            with forecast.held(m):
                if player_war(m, src, t, men, rice, led):
                    best = max(best, (2, -army_bill(m, owner)[0]))
        return best


def best_attack(m, idx):
    """The best move from this fief, or None. Only from a position where everything owned is SAFE:
    a player who cannot hold one fief will not hold two. With LOOKAHEAD the target is the one whose
    best two-conquest outcome leaves the smallest army bill; its split is the greedy best."""
    if getattr(m, "season", 0) not in SEASONS or not war_cap(m, idx):
        return None
    if GATE_SCOPE:
        if gate_blocks(m, idx):
            return None
    elif not LOCAL_GATE and any(not quiet(s) for s in gate_empire(m, m.fief_owner(idx)).values()):
        return None
    if LOCAL_GATE and fief_state(m, idx) != SAFE:
        return None
    per_target = {}
    goal, strict = pocket_targets(m, m.fief_owner(idx))
    for mv in candidates(m, idx):
        if goal is not None and strict and mv[0] not in goal:
            continue
        ok, v = score(m, idx, mv)
        if ok and (mv[0] not in per_target or v > per_target[mv[0]][1]):
            per_target[mv[0]] = (mv, v)
    if not per_target:
        return None
    if goal and not strict and goal & set(per_target):
        per_target = {t: v for t, v in per_target.items() if t in goal}
    if not LOOKAHEAD or len(per_target) == 1:
        return max(per_target.values(), key=lambda x: x[1])[0]
    return max(per_target.values(), key=lambda x: (plan_value(m, idx, x[0]), x[1]))[0]


def capped(m, idx):
    """The peasants are full ((wealth + loyalty) / 2 >= header, Give is refused): the economy has
    topped out, and the treasury is next (cap_fief_stats clamps gold at the header, so a harvest
    into a full treasury is thrown away)."""
    f = m.fief(idx)
    if WAR_AT:                                  # half the map held: the economy is bigger than every
        n = m.r16(M.SCENARIO_FIEF_COUNT)        # rival's combined, so growth stops mattering (Chris)
        live = sum(1 for i in range(n) if m.province_ai_state(i) != M.EMPTY)
        if live and len(owned(m, m.fief_owner(idx))) * 100 >= live * WAR_AT:
            return True
    return (m.r16(f + M.F_WEALTH) + m.r16(f + M.F_LOYALTY)) // 2 >= m.r16(f + M.F_HEADER) * TOPPED // 100


ARMY_SHARE = 50                         # percent of the gold a topped-out fief turns into men
TOPPED = 100                            # percent of the header at which the economy counts as topped out
WAR_AT = 0                              # percent of the live fiefs held at which every fief goes to war footing
                                        # (Chris: past about half way there is little more need to grow)
GATE_HIRE = False                       # #59: hire to the gate line before the economy tops out
MORALE_FLOOR = 55                       # under it, that gold raises morale instead (revolts start under 45)

# Strike hire (Chris, 2026-11-16): expand sooner by forgoing growth, where a neighbour is soft enough.
# A fief that is not topped prices every enemy neighbour: the men to take it (fought_need, skill-aware)
# plus the men it keeps at home (own_need), the hire for the difference, plus the War command's gold
# per man sent. If that cost is within STRIKE years of income, it stops developing and saves/hires for
# the cheapest such target; best_attack strikes once the move scores SAFE. STRIKE = 0 is the old player
# (develop until topped). Context sensitivity is the price itself: a weak neighbour is cheap.
STRIKE = 0                              # horizon in seasons (0: off)
STRIKE_SHARE = 100                      # percent of the gold a season may put into men toward the strike
STRIKE_HARVEST = False                  # Chris, 2026-12-03 (Suruga 7013, Spring 1569: 93 men bought of 689 gold's 164):
                                        # in Spring/Summer the War gold need not be held back when this Fall's harvest
                                        # covers it; there is no War before the Fall (SEASONS)
STRIKES = []

# Earliest-X (Chris, 2026-11-16): "we know the growth rate of all neighbours and what we can afford;
# compare how quickly we could hire enough to invade by time X, and decide grow vs hire by whatever
# makes X smallest. The targets are moving, but we can calculate lead." Each season a fief prices two
# plans for every enemy neighbour over STRIKE seasons: SAVE (keep the gold; it is hired into men) and
# GROW (give this season's gold to the peasants, then save). The gift pays from the first Fall after the
# next Summer mark reset (the marks, #13: a Spring gift pays this Fall, any later one next Fall). X is
# the first season the banked gold covers the hire to the line plus the War gold, the line being the
# men sent (fought_need on the target's projected men; with HOLD, enough that the survivors stand at
# the new fief's share line) plus the fief's own gate (own_need, grown with its largest neighbour).
HOLD = True                             # the strike also pays for holding the prize (SAFE tolerance only)
MEN_HIST = {}                           # fief -> [(season index, men)], cleared per game
GROWTH_SPAN = 4                         # seasons of history the growth slope is read over


def _tick(m):
    return m.r16(M.CURRENT_GAME_YEAR) * 4 + m.season


def record_men(m):
    """Once per season: every live fief's men, for the growth slopes."""
    t, n = _tick(m), m.r16(M.SCENARIO_FIEF_COUNT)
    if MEN_HIST.get("_t") == t:
        return
    MEN_HIST["_t"] = t
    for i in range(n):
        if m.province_ai_state(i) != M.EMPTY:
            h = MEN_HIST.setdefault(i, [])
            h.append((t, m.r16(m.fief(i) + M.F_MEN)))
            del h[:-GROWTH_SPAN - 1]


def growth(m, i):
    """Men per season, read off the history (0 while there is none; never negative)."""
    h = MEN_HIST.get(i) or []
    if len(h) < 2 or h[-1][0] == h[0][0]:
        return 0.0
    return max(0.0, (h[-1][1] - h[0][1]) / (h[-1][0] - h[0][0]))


def gold_income(m, idx, gift=0, reset=True):
    """The gold a harvest would bring in. reset: from the live stats (a harvest after the next Summer
    reset); else from the marks as they stand (this Fall). gift: gold given to the peasants first."""
    from . import policy
    with forecast.held(m):
        f = m.fief(idx)
        if gift:
            policy.give_peasants(m, idx, gift, gold=True)
        if reset:
            game.reset_marks(m)
        m.w16(f + M.F_MEN, 0)
        g = m.r16(f + M.F_GOLD)
        game.harvest_fief(m, idx, forecast.Mean())
        return max(0, m.r16(f + M.F_GOLD) - g)


def _harvests(season, horizon, first, later, switch_at):
    """Banked income by each season ahead (0..horizon): `first` for the harvests before number
    switch_at, `later` from it on. Season 2 is the Fall harvest."""
    out, bank, k = [], 0, 0
    for s in range(horizon + 1):
        if s and (season + s) % 4 == 2:
            bank += first if k < switch_at else later
            k += 1
        out.append(bank)
    return out


HOLD_ALL = False                        # #70: the hold line counts the target's own owner's fiefs too


def hold_line(m, t, me):
    """The men the conquered fief needs against its other neighbours (share line), now. enemy_neighbours(t)
    lists t's neighbours its owner does not hold, so it leaves out that owner's other fiefs, the ones
    that face the prize once it is taken: with one rival left the line came out 0, the strike was sized
    to win only, and score refused the prize as COMING every season (5/3009, 4/3012 at year 45, #70).
    With HOLD_ALL every AI-held neighbour that is not ours counts."""
    if HOLD_ALL:
        n = m.r16(M.SCENARIO_FIEF_COUNT)
        nb = [e for e in m.neighbor_rows.get(t, []) if e < n and e != t and m.province_ai_state(e) == 0
              and m.fief_owner(e) != me]
    else:
        nb = [e for e in reaction.enemy_neighbours(m, t) if m.fief_owner(e) != me]
    return max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in nb] or [0])


# The situational hold (Chris, 2026-12-15, #158: *a failed conquest hurts much more early than it does late, so let's
# try the situational planner*; on #155's and #70's races: *a stable rule brought us to the average*). A waste (the
# battle lost, or the prize retaken within four seasons) delays the next conquests by about one conquest cycle at its
# stage (#158: 16 / 8 / 4 / 3 seasons at 1 / 2-4 / 5-8 / 9+ fiefs held), and a stricter line delays the strike by the
# seasons it takes to hire to it. Both are delays at the same position, so the value table's slope cancels and the
# plan with the smaller expected delay wins: W + P(waste) x D. P(waste) = 1 - p_win x (1 - P(retaken)), P(retaken)
# averaged over the survivors' spread (the battle lab's kept shares, keep_q.json, scaled to the planner's mean keep,
# and a lord's last fief at #155's measured share of it) by #157's rule: 0.023 under every neighbour's line, else
# 1 - (1 - p(r1)) x prod(1 - b p(ri)) over the neighbours past the AI's 47% line (every AI neighbour of the prize, its
# owner's too). HOLD_PRICE: _stage_line offers the current line and lines whose survivors at the HOLD_PRICE_Q
# quantiles hold every neighbour's line; each is priced W (strike_season, the honest projection: the gold in hand and
# the Falls' harvests) + P(waste) x D, and the cheapest is the one hired to (the campaign, the empire's ledger and the
# ladder's strike_plan). score() vetoes a strike now whose own P(waste) x D is over it. It never approves what score
# would refuse: early it waits for a line that holds, late it strikes as before.
HOLD_PRICE = 0
HOLD_PRICE_D = ((1, 16), (4, 8), (8, 4), (10 ** 6, 3))     # fiefs held -> a waste's delay in seasons (#158)
HOLD_PRICE_P = ((52, .107), (56, .198), (60, .248), (65, .310), (70, .335), (80, .506), (101, .605))   # #157
HOLD_PRICE_BASE = .023                  # #157: lost within four seasons under every neighbour's line
HOLD_PRICE_B = .55                      # #157: each further neighbour past the line, at this weight
HOLD_PRICE_Q = (.5, .25, .1)            # the stricter lines: survivors at these quantiles of their spread
HOLD_PRICE_LOG = []                     # score's vetoes, one a fief, target and season: (year, season, S, T, fiefs,
                                        # men sent, cost now, the cheapest line's cost, its line)
_HP = {}                                # _hp_key -> hold_price's answer
_HP_SEEN = set()
_HP_FIELDS = (M.F_MEN, M.F_GOLD, M.F_RICE, M.F_WEALTH, M.F_LOYALTY, M.F_TOWN, M.F_OUTPUT, M.F_HEADER, M.F_MORALE)


def _hp_key(m, S, T, owner):
    """hold_price reads most of the board (the striker's donors and keep, the prize's and its neighbours' men, gold and
    rice), so its cache keys on all of it: a key on S's and T's men alone served a price made earlier in the season
    on other treasuries, and the replay's recorder (trace._cheapest, before every turn) changed which (#158). The
    growth slopes too: the recorder prices before the season's record_men, so its price read last season's history."""
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    board = tuple((m.fief_owner(i),) + tuple(m.r16(m.fief(i) + o) for o in _HP_FIELDS) for i in range(n))
    return (m.r16(M.CURRENT_GAME_YEAR), m.season, S, T, owner, frozenset(getattr(m, "acted", ())),
            m.r16(M.GOLD_MEN_HIRE_RATE), MEN_HIST.get("_t"), board)


def _hp_delay(n):
    return next(d for k, d in HOLD_PRICE_D if n <= k)


def _hp_p1(r):
    return next(p for k, p in HOLD_PRICE_P if r < k)


def _hp_retaken(xs, L):
    """#157: P(the prize is lost within four seasons) with L men in it against neighbours of xs provisioned men."""
    if L <= 0:
        return 1.0
    over = sorted((r for r in (x * 100 // (x + L) for x in xs) if r > 47), reverse=True)
    if not over:
        return HOLD_PRICE_BASE
    q = 1 - _hp_p1(over[0])
    for r in over[1:]:
        q *= 1 - HOLD_PRICE_B * _hp_p1(r)
    return 1 - q


def _hp_spread(m, T, ratio):
    """The survivors' kept shares at this ratio: 20 quantiles of the lab's won battles, scaled to the planner's mean
    keep; a lord's last fief at #155's measured share (measured at skill 3, applied where measured)."""
    k = fought_keep(ratio, skill_scale(m), m.skill)
    if m.skill in ODDS_LAST:
        foe, n = m.fief_owner(T), m.r16(M.SCENARIO_FIEF_COUNT)
        if sum(1 for i in range(n) if m.province_ai_state(i) != M.EMPTY and m.fief_owner(i) == foe) == 1:
            f = 1.0
            for r, v in ODDS_LAST[m.skill]:
                if ratio >= r:
                    f = v
            k *= f
    ks = None
    for r, v in _keep_table().get(m.skill, []):
        if ratio >= r and v:
            ks = v
    if not ks:
        return [k]
    mu = sum(ks) / len(ks)
    return [k * ks[int((j + .5) * len(ks) / 20)] / mu for j in range(20)]


def _hp_nb(m, T, owner):
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    return [e for e in m.neighbor_rows.get(T, []) if e < n and e != T and m.province_ai_state(e) == 0
            and m.fief_owner(e) != owner]


def _hp_waste(m, T, send, dmen, xs):
    """P(waste) of sending `send` at T's dmen: the battle lost, or won and the prize retaken (#157)."""
    ratio = send / max(1, dmen)
    pw = p_win(m.skill, ratio)
    if pw <= 0:
        return 1.0
    ks = _hp_spread(m, T, ratio)
    return 1 - pw * (1 - sum(_hp_retaken(xs, int(send * k)) for k in ks) / len(ks))


def _hp_season(m, owner, S, line):
    """strike_season on the honest projection (CAMPAIGN_HONEST): the gold in hand and the Falls' harvests."""
    global CAMPAIGN_HONEST
    was, CAMPAIGN_HONEST = CAMPAIGN_HONEST, True
    try:
        return strike_season(m, owner, S, line)
    finally:
        CAMPAIGN_HONEST = was


def hold_price(m, S, T, owner, loose=None):
    """HOLD_PRICE: the cheapest line for S on T by expected delay, (cost, send, line), or None (no line within
    MIRR_H under the header). loose: the current (send, line), _stage_line_base's."""
    fs, ft = m.fief(S), m.fief(T)
    nb = _hp_nb(m, T, owner)
    xs = [m.fief_men_if_provisioned(e) for e in nb]
    key = _hp_key(m, S, T, owner)
    if key in _HP:
        return _HP[key]
    if len(_HP) > 20000:
        _HP.clear()
    if loose is None:
        loose = _stage_line_base(m, S, T, owner)
    send0, line0 = loose
    keep, dmen, hdr = line0 - send0, m.r16(ft + M.F_MEN), m.r16(fs + M.F_HEADER)
    need = fought_need(m, T, S)
    h_all = max([x * 52 // 48 + 1 for x in xs] or [0])
    cands = {(send0, line0)}
    for q in HOLD_PRICE_Q:
        send = need
        for _ in range(3):                      # the keep depends on the ratio sent
            ks = sorted(_hp_spread(m, T, send / max(1, dmen)))
            kq = max(.05, ks[min(len(ks) - 1, int(q * len(ks)))])
            send = max(need, int(h_all / kq) + 1)
        cands.add((send, send + keep))
    D = _hp_delay(len(owned(m, owner)))
    best = None
    for send, line in sorted(cands):
        if line > hdr:
            continue
        w = _hp_season(m, owner, S, line)
        if w is None:
            continue
        p = _hp_waste(m, T, send, dmen + growth(m, T) * w, [x + growth(m, e) * w for x, e in zip(xs, nb)])
        c = w + p * D
        if best is None or c < best[0]:
            best = (c, send, line)
    _HP[key] = best
    return best


def _hp_ok(m, S, T, send):
    """HOLD_PRICE's veto: may S strike T now with `send` men (P(waste) x D against the cheapest line's cost)?"""
    owner = m.fief_owner(S)
    best = hold_price(m, S, T, owner)
    if best is None:
        return True
    D = _hp_delay(len(owned(m, owner)))
    nb = _hp_nb(m, T, owner)
    now = _hp_waste(m, T, send, m.r16(m.fief(T) + M.F_MEN), [m.fief_men_if_provisioned(e) for e in nb]) * D
    if now <= best[0] + 1e-9:
        return True
    k = (m.r16(M.CURRENT_GAME_YEAR), m.season, S, T)
    if k not in _HP_SEEN:
        if len(_HP_SEEN) > 20000:
            _HP_SEEN.clear()
        _HP_SEEN.add(k)
        HOLD_PRICE_LOG.append(k + (len(owned(m, owner)), send, round(now, 2), round(best[0], 2), best[2]))
    return False


def strike_plan(m, idx):
    """-> (target, line, X, plan) for the earliest strike within STRIKE seasons, plan "save"/"grow";
    or None. The fief itself need not be SAFE (its line includes its own gate); every other owned
    fief must be."""
    from . import policy
    me = m.fief_owner(idx)
    if GATE_SCOPE:
        if gate_blocks(m, idx, self_too=False):
            return None
    elif not LOCAL_GATE and any(not quiet(s) for i, s in gate_empire(m, me).items() if i != idx):
        return None
    f = m.fief(idx)
    men, gold, header = m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD), m.r16(f + M.F_HEADER)
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    season = m.season
    keep0 = own_need(m, idx)
    g_keep = max([growth(m, e) for e in targets(m, idx)] or [0])
    tol_safe = tolerance(m, me) == SAFE
    now, live = gold_income(m, idx, reset=False), gold_income(m, idx)
    spend = policy.spendable(gold)
    grown = gold_income(m, idx, gift=spend) if spend else live
    plans = {"save": (gold, _harvests(season, STRIKE, now, live, 1)),
             # a Spring gift is in this Fall's marks; any later one waits for next Fall
             "grow": (1, _harvests(season, STRIKE, grown if season == 0 else now, grown,
                                   0 if season == 0 else 1))}
    best = {}
    for t in targets(m, idx):
        m_t, g_t = m.r16(m.fief(t) + M.F_MEN), growth(m, t)
        ratio = fought_need(m, t, idx) / max(1, m_t)                # the need ratio, skill-aware
        h0 = hold_line(m, t, me) if HOLD and tol_safe else 0
        hp = _stage_line(m, idx, t, me)[0] if HOLD_PRICE else 0     # #158: the priced line's send, now
        for name, (bank0, inc) in plans.items():
            for s in range(STRIKE + 1):
                proj = m_t + g_t * s
                send = int(proj * ratio) + 1
                if h0:
                    kr = max(.05, keep_at(m, t, send / max(1, proj)))
                    send = max(send, int((h0 + g_t * s) / kr) + 1)
                if hp:
                    send = max(send, int(hp * proj / max(1, m_t)) + 1)
                line = send + int(keep0 + g_keep * s * 52 / 48)
                if line > header:
                    break
                cost = max(0, line - men) * rate + send
                if bank0 + inc[s] >= cost:
                    # ties go to grow: the same X with a bigger economy
                    k = (s, name != "grow")
                    if t not in best or k < best[t][0]:
                        best[t] = (k, (t, line, s, name))
                    break
    # the soonest strike that best_attack would make: score's own verdict (the prize within the
    # tolerance, everything else SAFE, the capital's line, the rice shield), on today's map with the
    # line's men in hand (Chris: the safety check belongs with no banking)
    for _, plan in sorted(best.values()):
        if strike_ok(m, idx, plan[0], plan[1]):
            return plan
    return None


def strike_ok(m, idx, t, line):
    """Would some attack on t score ok if the fief held `line` men and the gold to send them?"""
    f = m.fief(idx)
    with forecast.held(m):
        m.w16(f + M.F_MEN, max(m.r16(f + M.F_MEN), line))
        m.w16(f + M.F_GOLD, max(m.r16(f + M.F_GOLD), line))
        if RICE_DAYS:                           # and the rice to carry, beside the shield it keeps
            m.w16(f + M.F_RICE, max(m.r16(f + M.F_RICE), max(m.r16(f + M.F_MEN), line) + rice_for(line)))
        for mv in candidates(m, idx):
            if mv[0] == t and score(m, idx, mv)[0]:
                return True
    return False


TOL_EARLY = SAFE                        # the state the conquered fief may be left in, early in the game
TOL_LATE = SAFE                         # ... and late (Chris: risky plans pay early, late you must hold)
TOL_SWITCH = 0                          # fiefs held at which early turns late (0: always late). Keyed on
                                        # fiefs, not years (Chris: losing a fief is fatal only while you
                                        # hold one; plague, #46), so the risk sits at the one -> two step


def tolerance(m, owner):
    return TOL_EARLY if TOL_SWITCH and len(owned(m, owner)) < TOL_SWITCH else TOL_LATE


# The combined attack (Chris, 2026-11-17): at about 9 fiefs the player stalls against 3-4 consolidated
# rivals (#61), because each attack comes from one fief. Here several fiefs pool the men they hold over
# their own line (own_need, with its margin) into one striker, which attacks with the sum. Two facts from
# the cartridge shape it: a lost attack's survivors, rice and gold garrison the DEFENDER
# (apply_conquest_outcome $E03C), so waves feed the target and the men must arrive together; and the
# season's order is shuffled (m.acted shows who has moved), so a Move made before the striker's turn
# lands in time for its attack the same season. A contributor moves only while the striker has not
# acted (COMBINE_SAME_SEASON) and only when no single fief can attack. best_attack makes the strike.
COMBINE = False
COMBINE_SAME_SEASON = True              # False: also stage for next season when the striker has acted
COMBINE_HOLD = True                     # pool to the prize's hold line, not just the win (#62)
COMBINE_LOG = []                        # every contributing move: (year, season, src, striker, men, target)
_COMBINE = {}


def combine_plan(m, owner):
    """-> {"striker": S, "target": T, "alloc": {contributor: men}} or None; one plan per season."""
    key = (m.r16(M.CURRENT_GAME_YEAR), m.season, owner)
    if key in _COMBINE:
        return _COMBINE[key]
    _COMBINE.clear()
    plan = None
    if m.season in SEASONS and all(quiet(s) for s in gate_empire(m, owner).values()):
        mine = set(owned(m, owner))
        acted = getattr(m, "acted", set())
        best = None
        for S in mine:
            if S in acted and COMBINE_SAME_SEASON:
                continue
            fs = m.fief(S)
            men, gold, hdr = m.r16(fs + M.F_MEN), m.r16(fs + M.F_GOLD), m.r16(fs + M.F_HEADER)
            if not m.r16(fs + M.F_RICE):
                continue
            surplus = {}
            for C in m.neighbor_rows.get(S, []):
                if C in mine and C != S and C not in acted:
                    fc = m.fief(C)
                    spare = m.r16(fc + M.F_MEN) - own_need(m, C)
                    if spare >= MARCH_MIN and m.r16(fc + M.F_MORALE) >= reaction_cliff():
                        surplus[C] = spare
            if not surplus:
                continue
            for T in targets(m, S):
                # the men to send: enough to win, and (#62's stall: 114 of 218 blocked fief-turns
                # were a prize left COMING) enough that the survivors hold the prize's share line
                need = send = fought_need(m, T, S)
                if COMBINE_HOLD:
                    h = hold_line(m, T, owner)
                    for _ in range(3):              # the keep depends on the ratio sent
                        kr = max(.05, keep_at(m, T, send / max(1, m.r16(m.fief(T) + M.F_MEN))))
                        send = max(need, int(h / kr) + 1)
                line = send + own_need(m, S)
                short = line - men
                if short <= 0 or line > hdr or gold < send or sum(surplus.values()) < short:
                    continue                        # one fief can do it alone, or the pool cannot
                alloc, left = {}, short
                for C, spare in sorted(surplus.items(), key=lambda x: -x[1]):
                    take = min(spare, left)
                    alloc[C] = take
                    left -= take
                    if left <= 0:
                        break
                k = (len(alloc), short)             # the fewest contributors, then the fewest men moved
                if (best is None or k < best[0]) and strike_ok(m, S, T, line):
                    best = (k, {"striker": S, "target": T, "alloc": alloc})
        plan = best[1] if best else None
    _COMBINE[key] = plan
    return plan


def combine_move(m, idx):
    """This fief's part in the season's combined attack -> (striker, men, target) or None."""
    plan = combine_plan(m, m.fief_owner(idx))
    if not plan or idx not in plan["alloc"]:
        return None
    if COMBINE_SAME_SEASON and plan["striker"] in getattr(m, "acted", set()):
        return None
    return plan["striker"], plan["alloc"][idx], plan["target"]


# Staging toward a hold-sized strike (Chris, 2026-11-17: "mid to late game is generally where AIs
# stall because the coordination to do large campaigns is harder"). #62's pool diagnostic: in the
# stalled seasons the fiefs beside the striker held too few spare men for 37% of striker/target pairs,
# while the empire held 465-1,475. So the whole empire stages, over several seasons, toward ONE strike
# sized so the survivors hold the prize. Unlike #48's STAGING (always on, sized to win, re-picked each
# season: 133 unified against 186), it plans only while no strike is on, keeps its striker and target
# until the strike, STAGE_MAX seasons, or the plan breaks, and re-sizes the line to the target's men
# each season. Every other owned fief marches the men over its own line (own_need, with its margin) a
# step toward the striker; a fief with none to march Sends gold when the striker lacks the War gold.
STAGE = False
STAGE_MAX = 8                           # seasons a campaign may take before it is dropped
STAGE_ETA = 4                           # the farthest contributor (steps) a plan may count on
STAGE_LOG = []                          # (year, season, event, striker, target, line, short)
_STAGE = {}


def _stage_line(m, S, T, owner):
    """(send, line) for S to take T and the survivors hold T's share line, S keeping its own; with HOLD_PRICE (#158)
    the cheapest line by expected delay."""
    send, line = _stage_line_base(m, S, T, owner)
    if HOLD_PRICE:
        best = hold_price(m, S, T, owner, (send, line))
        if best:
            return best[1], best[2]
    return send, line


def _stage_line_base(m, S, T, owner):
    """(send, line) for S to take T and the survivors hold T's share line, S keeping its own."""
    need = send = fought_need(m, T, S)
    h = hold_line(m, T, owner)
    for _ in range(3):                      # the keep depends on the ratio sent
        kr = max(.05, keep_at(m, T, send / max(1, m.r16(m.fief(T) + M.F_MEN))))
        send = max(need, int(h / kr) + 1)
    keep = own_need(m, S)
    if KEEP_EXCL_T:
        # #107: the keep answers S's OTHER enemy neighbours: a win makes T ours, and a loss is priced by RISK (the
        # source lost). Counting T made a one-neighbour fief keep its whole line against the fief it attacks
        # (Noto 3007, year 24: 673 men against a line of 513 + 272; Kaga 1,184 against Noto, #82)
        others = [e for e in reaction.enemy_neighbours(m, S) if e != T]
        keep = max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in others] or [0]) * MARGIN // 100
        if m.is_capital(S) and len(owned(m, owner)) > 1:
            keep = max(keep, capital_line(m, S))
        if CAPITAL_MIN and m.is_capital(S):
            keep = max(keep, min(CAPITAL_MIN, m.r16(m.fief(S) + M.F_HEADER)))
    if CAPITAL_NEED and CAPITAL_MIN and m.is_capital(S) and len(owned(m, owner)) == 1:
        # #95: the first conquest makes the empire two fiefs and the capital floor applies, so a lone capital's
        # attack line carries it (Tokugawa 3012: Owari, 46 men, MIRR 0.40-0.49, refused in six years for 127
        # men left against 150). Only the line: in own_need it made every lone capital hoard men (#95's first try)
        keep = max(keep, min(CAPITAL_MIN, m.r16(m.fief(S) + M.F_HEADER)))
    return send, send + keep


def _stage_pool(m, owner, S):
    """{contributor: (spare, steps to S)} over the owned fiefs connected to S."""
    dist = distance_to(m, owner, S)
    out = {}
    for C, d in dist.items():
        if C == S:
            continue
        fc = m.fief(C)
        spare = m.r16(fc + M.F_MEN) - own_need(m, C)
        if spare >= MARCH_MIN and m.r16(fc + M.F_MORALE) >= reaction_cliff():
            out[C] = (spare, d)
    return out


def stage_plan(m, owner):
    """The campaign {"S", "T", "line", "send", "born"} or None; kept across seasons, checked once a season."""
    tick = _tick(m)
    st = _STAGE.get(owner)
    if st and st.get("checked") == tick:
        return st.get("plan")
    plan = st.get("plan") if st else None
    yr, se = m.r16(M.CURRENT_GAME_YEAR), m.season
    if plan:
        S, T = plan["S"], plan["T"]
        why = None
        if m.fief_owner(T) == owner:
            why = "taken"
        elif m.fief_owner(S) != owner or T not in targets(m, S):
            why = "broken"
        elif tick - plan["born"] > STAGE_MAX:
            why = "expired"
        else:
            send, line = _stage_line(m, S, T, owner)
            if line > m.r16(m.fief(S) + M.F_HEADER):
                why = "outgrown"
            else:
                plan.update(send=send, line=line)
        if why:
            STAGE_LOG.append((yr, se, why, S, T, plan["line"], plan["line"] - m.r16(m.fief(S) + M.F_MEN)))
            plan = None
    if plan is None and m.season in SEASONS and all(quiet(s) for s in gate_empire(m, owner).values()):
        best = None
        for S in owned(m, owner):
            fs = m.fief(S)
            men, hdr = m.r16(fs + M.F_MEN), m.r16(fs + M.F_HEADER)
            pool = None
            for T in targets(m, S):
                send, line = _stage_line(m, S, T, owner)
                short = line - men
                if short <= 0 or line > hdr:
                    continue                    # S can strike alone (best_attack's job), or never
                if pool is None:
                    pool = sorted(_stage_pool(m, owner, S).values(), key=lambda x: x[1])
                got, eta = 0, 0
                for spare, d in pool:
                    if got >= short or d > STAGE_ETA:
                        break
                    got, eta = got + spare, d
                if got < short:
                    continue
                k = (eta, short)
                if (best is None or k < best[0]) and strike_ok(m, S, T, line):
                    best = (k, dict(S=S, T=T, send=send, line=line, born=tick))
        if best:
            plan = best[1]
            STAGE_LOG.append((yr, se, "plan", plan["S"], plan["T"], plan["line"], best[0][1]))
    _STAGE[owner] = dict(checked=tick, plan=plan)
    return plan


def stage_move(m, idx):
    """This fief's part in the campaign: ("move", dst, men), ("send", S, 0, gold), ("hire", line,
    budget) for the striker, or None."""
    owner = m.fief_owner(idx)
    plan = stage_plan(m, owner)
    if not plan:
        return None
    S, line, send_men = plan["S"], plan["line"], plan["send"]
    fs, f = m.fief(S), m.fief(idx)
    short = line - m.r16(fs + M.F_MEN)
    if idx == S:                                # the striker hires the rest, keeping the War gold
        budget = m.r16(f + M.F_GOLD) - send_men
        if short > 0 and budget > 20 and m.r16(f + M.F_MORALE) >= MORALE_FLOOR:
            return ("hire", line, budget)
        return None
    if short <= 0 and m.r16(fs + M.F_GOLD) >= send_men:
        return None                             # ready: the striker's turn makes the strike
    dist = distance_to(m, owner, S)
    d = dist.get(idx)
    if d is None:
        return None
    spare = m.r16(f + M.F_MEN) - own_need(m, idx)
    if short > 0 and spare >= MARCH_MIN and m.r16(f + M.F_MORALE) >= reaction_cliff():
        room = lambda b: m.r16(m.fief(b) + M.F_HEADER) - m.r16(m.fief(b) + M.F_MEN)
        steps = [b for b in m.neighbor_rows.get(idx, []) if dist.get(b) == d - 1 and room(b) >= MARCH_MIN]
        if steps:
            return ("move", max(steps, key=room), min(spare, short) if d == 1 else spare)
    lack = send_men - m.r16(fs + M.F_GOLD)
    spare_gold = m.r16(f + M.F_GOLD) - 20
    if lack > 0 and spare_gold >= SEND_MIN:
        return ("send", S, 0, min(lack, spare_gold))
    return None


# The capital's line before the depots (found stepping through a game, 2026-11-17, `trace`): the depot
# rule ran first, so an interior capital under its line sent its gold to the front every season and
# never hired; capital_ok then vetoed every attack in the empire (Owari s3001 skill 2: five fiefs, all
# SAFE, 1,400 -> 4,755 men over ten years, no attack, lost to a revolt).
CAPITAL_FIRST = False
CAPITAL_GUARD = False                   # #65: the capital keeps a line out to three steps, and hires when emptied
SECURE = False                          # #65: a fief that is not SAFE hires toward its own line before anything else


def capital_hire(m, idx):
    """The capital under its line hires to it (the War gate capital_ok asks it of every attack)."""
    from . import policy
    f = m.fief(idx)
    # an emptied fief's morale is cleared to 0 (clear_military_stats_if_no_men): with no men there is
    # no army to dilute, so CAPITAL_GUARD lets it hire past the morale gate
    empty = (CAPITAL_GUARD or CAPITAL_MIN) and m.r16(f + M.F_MEN) == 0
    if (m.is_capital(idx) and len(owned(m, m.fief_owner(idx))) > 1 and m.r16(f + M.F_GOLD) > 1
            and (empty or m.r16(f + M.F_MORALE) >= reaction_cliff())
            and capital_line(m, idx) > m.r16(f + M.F_MEN)):
        return policy._hire_up_to(m, idx, capital_line(m, idx))
    return False


def secure_hire(m, idx):
    """#65 (stepping through stalled games): every attack in the empire waits on every fief being SAFE,
    and the COMING fiefs did not fix themselves: median 73 men against a 113-man neighbour, 747 gold,
    morale 72, and on their own turn the reader's economy or a gift (321 of 442), a hire 121. One
    fief's local choice stopped every front. A fief not SAFE hires toward its own line (own_need)."""
    from . import policy
    f = m.fief(idx)
    if (fief_state(m, idx) != SAFE and m.r16(f + M.F_GOLD) > 1
            and m.r16(f + M.F_MORALE) >= reaction_cliff() and own_need(m, idx) > m.r16(f + M.F_MEN)
            and policy._hire_up_to(m, idx, own_need(m, idx))):
        HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "secure"))
        return True
    return False


# The fief ladder (Chris, 2026-11-18): each fief's command in priority order, ahead of the depots and the
# strike hire: tax to 55 as loyalty bears it; morale under the cliff (an army revolt is the worse
# cliff); loyalty or wealth under the cliff (one Give to the peasants lifts both, driver_give: the
# wealth cliff is Chris's, the reader only watched loyalty); then, while not SAFE, men toward its own
# line, but only as many as the rice can feed through the next harvest and the upkeep after it
# (rice first, bought, when that is short). The gift and the topped-out hire follow as before. The
# fiscal-year planner (transfers between fiefs) is the next step; this is each fief alone.
LADDER = False


def _feedable(m, idx):
    """Extra men the rice carries: the rice left after the next harvest and its upkeep, less the
    upkeep after that (each extra man costs about half a rice at each)."""
    from . import policy
    return max(0, policy._rice_slack(m, idx, False, sustain=True))


TAX_JUMP = 0                            # #103: loyalty at or over this takes the tax straight to the cap (0: off)
THREAT_COMING = False                   # #102: threat-first also for a COMING fief no one has picked yet
TAX_MIN_STEP = 0                        # #101: the tax rung fires only for a raise of at least this many points (or to the
                                        # cap): at loyalty just under the cliff a 2-point raise drains 0 (the percentage
                                        # rounds down), so the rung crept 44 -> 55 two points a turn, six turns, while the
                                        # fief was COMING and a man short of its line (Asai 10/3019)
# #148 (Chris, from Yamashiro s7006). TAX_UNDER_LINE: a one-fief start whose loyalty is already under the riot line
# (45) and whose morale is over the revolt line raises the tax to the cap in Spring or Summer, so the first harvest is
# taxed: the riot risk is being paid already, and a revolt is the one that kills (Noto and Yamashiro must risk
# something; the tax rung refuses every raise while loyalty is under 45). TAX_AFTER_GIFTS (*it should only apply after
# we have done all of the peasant gifts we can: give, tax, give, tax is silly*): from Fall to Spring (the gifts that
# pay at the next harvest) a fief under the tax cap gives the peasants everything spendable (the gold over the
# reserve, else the rice over the army's feed, men/2 + 1) before the tax rung; Summer, or nothing left to give, and
# the rung raises as before. The threat and secure hires still come first.
# Raced (#149, every start, against #144): TAX_UNDER_LINE fires only on Yamashiro (the one start under the riot line:
# the player's opening stats are fixed by the scenario). With GUARD_PICK (OA): Yamashiro +19 of 160 at skill 3
# (z +2.59), +15 at skill 2 (z +2.87), the other 11 starts -3 and -2; holdout (Yamashiro, boards 8000-8099) +54 of
# 400 at skill 3 (z +4.28), +23 at skill 2 (z +3.26). Promoted with GUARD_PICK. TAX_AFTER_GIFTS (OB against OA): the
# 2nd fief 0.23 y sooner at skill 2 (z +5.84), wins -20 (z -1.99): year-one invasions 118 -> 132, those at 2 gold or
# less 24 -> 38 (#115 again: the gifts spend the threat hire's gold). Not promoted. 2: the gold gift goes through
# #115's gift_reserve (a fief that is not SAFE keeps what its line's shortfall costs to hire): OC against OA, skill 2
# -21 (z -1.98), skill 3 -11, the 2nd fief 0.30 y later at skill 3 (z -3.20). Not promoted: the raise drains Delta%
# of loyalty and wealth (pct_op), so every gift made before it loses 35% to a 20 -> 55 raise (Mikawa s6000).
TAX_UNDER_LINE = True
TAX_AFTER_GIFTS = 0
LADDER_THREAT_FIRST = False             # #87: a threatened fief short of its line hires before the tax rung (Hojo's
                                        # turn 1: COMING, 70 men against a line of 86, 53 gold; the ladder raised the
                                        # tax, and two attacks came that season)


def ladder(m, idx):
    """-> True if a rung took the turn."""
    from . import policy
    f = m.fief(idx)
    gold, rice, men = m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE), m.r16(f + M.F_MEN)
    if (LADDER_THREAT_FIRST and gold > 1 and (LADDER_THREAT_FIRST == 1 or len(owned(m, m.fief_owner(idx))) == 1)
            and fief_state(m, idx) != SAFE and (reaction.threats(m, idx)
                                                or (THREAT_COMING and fief_state(m, idx) == COMING))):
        # 2: only the one-fief opening. THREAT_COMING (#102): a COMING fief short of its men line hires first even
        # before anyone has picked it (4/3008, 5/3015, 15/3016: a man short of the line, the turns on tax and gifts)
        line = reaction.men_line(m, idx)
        if line is not None and men < line and m.r16(f + M.F_MORALE) >= policy.CLIFF and policy._hire_up_to(m, idx, line):
            HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "threat"))
            LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "threat"))
            return True
    loyalty, wealth, morale = m.r16(f + M.F_LOYALTY), m.r16(f + M.F_WEALTH), m.r16(f + M.F_MORALE)
    cliff = policy.CLIFF
    tax, cap = m.r8(M.FIEF_TAX_RATE + idx), (30 if m.fief_owner(idx) == 3 else 55)
    if SECURE_FIRST and gold > 1 and fief_state(m, idx) != SAFE and men < own_need(m, idx):
        # #112: an unsafe fief short of its line hires before the tax rung (72 of 258 unsafe turns went on the
        # tax while the fief had the means; each unsafe spell blocks every attack in the empire)
        room = _feedable(m, idx)
        want = own_need(m, idx) - men
        if room >= 1 and (morale >= cliff or not men) and policy._hire_up_to(m, idx, men + min(want, room)):
            HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "secure-first"))
            LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "secure"))
            return True
    if (TAX_UNDER_LINE and tax < cap and m.season in (0, 1) and loyalty < cliff - 1 and (not men or morale >= cliff - 1)
            and len(owned(m, m.fief_owner(idx))) == 1):
        policy.set_tax(m, idx, cap)
        LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "tax-under"))
        return True
    if TAX_AFTER_GIFTS and tax < cap and m.season in (2, 3, 0) and (wealth + loyalty) // 2 < m.r16(f + M.F_HEADER):
        spare_gold, spare_rice = policy.spendable(gold), rice - men // 2 - 1
        if TAX_AFTER_GIFTS == 2:
            spare_gold = gift_reserve(m, idx, spare_gold)
        if spare_gold >= 1 or spare_rice >= 1:
            if spare_gold >= 1:
                policy.give_peasants(m, idx, spare_gold, gold=True)
            else:
                policy.give_peasants(m, idx, spare_rice)
            LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "gift-first"))
            return True
    step = next((s for s in range(cap - tax, 0, -1)
                 if loyalty - policy.P.pct_op(loyalty, s) >= cliff - 1), 0)
    if TAX_JUMP and loyalty >= TAX_JUMP and tax < cap:
        step = cap - tax                        # #103 (Chris): straight to the cap, one raise, one point of charisma
    if step and (not TAX_MIN_STEP or step >= TAX_MIN_STEP or tax + step >= cap):
        policy.set_tax(m, idx, tax + step)
        LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "tax"))
        return True
    for low, give, name in ((morale if men else 100, policy.give_men, "morale"),
                            (min(loyalty, wealth), policy.give_peasants, "peasants")):
        if low < cliff:
            if gold > policy.GOLD_RESERVE:
                give(m, idx, min(60, policy.spendable(gold)), gold=True)
            elif rice - men // 2 - 1 > 0:
                give(m, idx, min(60, rice - men // 2 - 1))
            else:
                continue
            LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, name))
            return True
    if fief_state(m, idx) != SAFE and gold > 1 and men < own_need(m, idx):
        room = _feedable(m, idx)
        want = own_need(m, idx) - men
        if room < want and policy.buy_rice_to(m, idx, lambda s: policy._rice_slack(m, idx, False, s, sustain=True) - want):
            LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "rice"))
            return True
        if room >= 1 and (morale >= cliff or not men) and policy._hire_up_to(m, idx, men + min(want, room)):
            HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "secure"))
            LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "secure"))
            return True
    return False


LADDER_LOG = []


# The empire planner (Chris, 2026-11-18, #67): the ladder is each fief alone; the planner moves the
# year's gold, rice and men between fiefs. Once a season, on the owner's first turn, it writes a ledger
# of what each owned fief still lacks after doing its best with what it holds (the projected year, not
# the current state): unsafe fiefs (COMING, then HUNTABLE) the gold to hire to their own line after
# their cliffs, and the rice to feed those men; fiefs under a cliff the gold for each Give; then, from
# Fall to Spring (a gift pays at this harvest only before Summer's marks), the fiefs still growing,
# ranked by the gold a nominal gift returns at the harvest (gold_income). Donors are SAFE, topped-out
# fiefs; on its turn a donor takes the top line still open, preferring receivers that have not yet
# acted this season (Move and Send land at the command, cartridge-checked, so they spend it now), and
# the line shrinks by what was sent, so several donors can fill one receiver and a filled receiver
# drops out. A growth Send is earmarked: on its own turn the receiver gives it to the peasants ahead of
# anything else. Before any Send, a SAFE fief with men to spare Moves them into an adjacent owned fief
# that is COMING (the emergency move: on the donor's turn, which may come before the attacker's).
# Emptying outposts is the depots' job already (GARRISON 0). Attacks are not in the planner.
EMPIRE = False
EMPIRE_GROW = True                      # the growth lines (False: only unsafe fiefs and cliffs)
EMPIRE_GIFT = 100                       # the nominal gift the growth lines are ranked by
EMPIRE_LOG = []                         # (year, season, kind, donor, receiver, rice, gold, men)
_EMPIRE = {}                            # owner -> {"t": tick, "lines": [...]}, gift earmarks under "gift"
CLIFF_GIVE = 60                         # gold a cliff's Give is costed at (the ladder gives up to 60)


def year_gold(m, idx, gift=0):
    """The gold fief idx's next harvest brings in, from the Fall-to-Spring seat the ledger plans in: the
    marks reset first (the next harvest follows a Summer), no upkeep, and the treasury emptied so the
    header's clamp (cap_fief_stats) cannot clip it. gold_income(reset=False) read 100 for a 100-gold gift
    to a fief whose treasury sat near its header (the gift only made room under the clamp) and 0 in Fall
    and Winter (the marks it read are the low ones); the real return was 1-38 (#68)."""
    from . import policy
    with forecast.held(m):
        f = m.fief(idx)
        if gift:
            policy.give_peasants(m, idx, gift, gold=True)
        game.reset_marks(m)
        m.w16(f + M.F_MEN, 0)
        m.w16(f + M.F_GOLD, 0)
        game.harvest_fief(m, idx, forecast.Mean())
        return m.r16(f + M.F_GOLD)


def _hire_gold(m, men):
    rate = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
    return -(-max(0, men) * rate // 10)


def empire_ledger(m, owner):
    """[line] for the season: dicts with rank (0 COMING, 1 HUNTABLE, 2 cliff, 3 growth), fief, kind,
    gold and rice still wanted, men short, and for growth the return per gold."""
    from . import policy
    cliff, lines = policy.CLIFF, []
    r = reinvest_rate(m, owner) if EMPIRE_MIRR else 0
    for i in owned(m, owner):
        f = m.fief(i)
        gold, men = m.r16(f + M.F_GOLD), m.r16(f + M.F_MEN)
        low = min(m.r16(f + M.F_LOYALTY), m.r16(f + M.F_WEALTH))
        fixes = CLIFF_GIVE * ((men > 0 and m.r16(f + M.F_MORALE) < cliff) + (low < cliff))
        st = fief_state(m, i)
        if RECOVER and (m.r16(f + M.F_OUTPUT) == 0 or m.r16(f + M.F_LOYALTY) == 0):
            # #98: a disaster cliff (output 0 wipes loyalty and wealth, $D836's clear_econ_stats_if_no_output):
            # the gold for its Grow and its upkeep, ahead of everything
            lines.append(dict(rank=0, fief=i, kind="recover", gold=max(0, RECOVER_GROW + men // 2 + 20 - gold),
                              rice=max(0, men - m.r16(f + M.F_RICE)), men=0, roi=0))
            continue
        if RECOVER and m.season in (0, 1) and gold < men // 2 + 20:
            gy = harvest_forecast(m, i)[0]
            if gold + gy < men // 2 + 20:       # #98: the Fall's upkeep would cut the army (consume_province_army_upkeep)
                lines.append(dict(rank=0, fief=i, kind="upkeep", gold=men // 2 + 20 - gold - gy, rice=0, men=0, roi=0))
                continue
        if st != SAFE and men < own_need(m, i):
            gap = own_need(m, i) - men
            lines.append(dict(rank=0 if st == COMING else 1, fief=i, kind=st.lower(),
                              gold=max(0, fixes + _hire_gold(m, gap) - gold),
                              rice=max(0, gap - _feedable(m, i)), men=gap, roi=0))
        elif EMPIRE_RESCUE and m.season in (0, 1) and policy._rice_slack(m, i, False, sustain=True) < 0:
            lines.append(dict(rank=0, fief=i, kind="feed", gold=0, men=0, roi=0,
                              rice=-policy._rice_slack(m, i, False, sustain=True)))
        elif fixes > gold:
            lines.append(dict(rank=2, fief=i, kind="cliff", gold=fixes - gold, rice=0, men=0, roi=0))
        elif EMPIRE_GROW and m.season in SEASONS and not capped(m, i) and m.r16(f + M.F_OUTPUT) > 0:
            gain = 1 if EMPIRE_MIRR else year_gold(m, i, EMPIRE_GIFT) - year_gold(m, i)
            room = m.r16(f + M.F_HEADER) - gold
            if gain > 0 and room > 0:
                lines.append(dict(rank=3, fief=i, kind="grow", gold=room, rice=0, men=0, roi=gain / EMPIRE_GIFT))
    if EMPIRE_ATTACK:
        a = (attack_line_mirr(m, owner, r) if EMPIRE_MIRR else
             attack_line(m, owner, max([d["roi"] for d in lines if d["kind"] == "grow"] or [0])))
        if a:
            lines.append(a)
    lines.sort(key=lambda d: (d["rank"], -d["roi"]))
    return lines


# The attack on the ledger (Chris, 2026-11-18, #68: "attacks have an ROI too"). #67's ledger ranked only
# safety and growth, so every transfer came out of the next attack. Now the empire's best attack is a
# line too, on the growth lines' scale (the gold a year one gold buys): for each owned S and enemy
# neighbour T, the hold-sized line (_stage_line: S keeps its own, the survivors hold T's share line);
# the return is T's harvest gold as ours (the conquest's writes: owner, Direct, not a capital, tax at
# most 30, the survivors in it), the cost is the gold to hire the men S lacks plus the men the battle
# uses up (fought_keep), less the men freed by the fiefs it turns interior (the army bill before and
# after, T's own need aside). The best one (kept unless a new best beats it by EMPIRE_KEEP) wants the
# hire's gold and the War gold (a gold per man sent, carried back into T on a win); men come by Move
# from S's neighbours and march a step from farther fiefs, the gold by Send, and S hires on its own
# turn keeping the War gold. Growth and attack lines share rank 3 and are taken in ROI order.
EMPIRE_ATTACK = False
EMPIRE_KEEP = 125                       # a new best attack replaces the standing one only this much better (%)
ROI_LOG = []                            # per season: (year, season, S, T, roi, cost, prize, best growth roi)


def attack_price(m, owner, S, T, bill0):
    """-> dict(send, line, short, cost, prize, roi) or None if S's header cannot hold the line."""
    fs, ft = m.fief(S), m.fief(T)
    send, line = _stage_line(m, S, T, owner)
    if line > m.r16(fs + M.F_HEADER):
        return None
    short = max(0, line - m.r16(fs + M.F_MEN))
    kr = max(.05, keep_at(m, T, send / max(1, m.r16(ft + M.F_MEN))))
    kept = int(send * kr)
    with forecast.held(m):
        m.w8(M.FIEF_TO_DAIMYO_MAP + T, owner)
        m.w8(M.PROVINCE_AI_STATE + T, M.PLAYER_DIRECT)
        m.w8(M.FIEF_IS_CAPITAL + T, 0)
        m.w8(M.FIEF_TAX_RATE + T, prize_tax(m, T, owner))
        m.w16(ft + M.F_MEN, kept)
        prize = year_gold(m, T)
        freed = bill0 - (army_bill(m, owner)[0] - share_line(m, T))
    cost = max(1, _hire_gold(m, short) + _hire_gold(m, send - kept) - _hire_gold(m, freed)
               + (_hire_gold(m, -freed) if freed < 0 else 0))
    return dict(send=send, line=line, short=short, cost=cost, prize=prize, roi=prize / cost)


def attack_line(m, owner, growth_roi=0.0):
    """The ledger's attack line, or None."""
    e = _EMPIRE.setdefault(owner, {"gift": {}})
    bill0 = army_bill(m, owner)[0]
    allsafe = all(quiet(s) for s in gate_empire(m, owner).values())
    priced = []
    for S in owned(m, owner):
        for T in targets(m, S):
            p = attack_price(m, owner, S, T, bill0)
            if p:
                priced.append((p["roi"], S, T, p))
    priced.sort(key=lambda x: -x[0])
    best = None
    for roi, S, T, p in priced:
        # the safety verdict (strike_ok: score's own checks with the line's men in hand) can only be
        # read while the empire is all SAFE; otherwise the line is built toward and checked later
        if not allsafe or strike_ok(m, S, T, p["line"]):
            best = (S, T, p)
            break
    old = e.get("attack")
    if best and old and (old[0], old[1]) != best[:2]:
        o = next((x for x in priced if (x[1], x[2]) == old), None)
        if o and o[0] * EMPIRE_KEEP >= best[2]["roi"] * 100:
            best = (o[1], o[2], o[3])
    if not best:
        e["attack"] = None
        return None
    S, T, p = best
    e["attack"] = (S, T)
    ROI_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, S, T, round(p["roi"], 4), p["cost"], p["prize"],
                    round(growth_roi, 4)))
    gold = m.r16(m.fief(S) + M.F_GOLD)
    return dict(rank=3, fief=S, kind="attack", T=T, line=p["line"], send=p["send"],
                gold=max(0, _hire_gold(m, p["short"]) + p["send"] - gold), rice=0, men=p["short"], roi=p["roi"])


STRIKER_MORALE = False                  # #95: a striker short of its line and under the morale floor gives to its men
                                        # first (Tokugawa 3012: morale 50-51 for years, the hire needs 55 and the ladder
                                        # fixes only under 45; 236 men against a line of 259-268, never struck)


def morale_give(m, idx, send):
    """#95's Give to the men: the rice over the men, else the gold over the War's (`send`) and 20, at most 200 and
    at least SEND_MIN. -> True if it gave."""
    from . import policy
    f = m.fief(idx)
    rice = m.r16(f + M.F_RICE) - m.r16(f + M.F_MEN)
    gold = m.r16(f + M.F_GOLD) - send - 20
    if rice >= SEND_MIN:
        policy.give_men(m, idx, min(rice, 200))
    elif gold >= SEND_MIN:
        policy.give_men(m, idx, min(gold, 200), gold=True)
    else:
        return False
    return True


def striker_hire(m, idx, d):
    """The attack line's striker hires toward its line, keeping the War gold. -> True if it hired."""
    from . import policy
    f = m.fief(idx)
    if (STRIKER_MORALE and m.r16(f + M.F_MEN) and m.r16(f + M.F_MEN) < d["line"]
            and m.s16(f + M.F_MORALE) < MORALE_FLOOR):
        if not morale_give(m, idx, d["send"]):
            return False
        EMPIRE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, "morale", idx, d["T"], 0, 0, 0))
        return True
    budget = m.r16(f + M.F_GOLD) - d["send"]
    if (m.r16(f + M.F_MEN) < d["line"] and budget > 20 and m.r16(f + M.F_MORALE) >= MORALE_FLOOR
            and policy._hire_up_to(m, idx, d["line"], budget)):
        HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "attack"))
        EMPIRE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, "hire", idx, d["T"], 0, 0, 0))
        return True
    return False


# MIRR (Chris, 2026-11-18, #69): #68 ranked a perpetuity yield (a year's gold / gold now), with no timing,
# no upkeep, no terminal value and no reinvestment, and a transfer was priced as if the receiver gave
# nothing of its own. Every option is now a stream of cash flows over MIRR_H seasons, from the formulas:
# the gift's gain is develop_stat's (amount x (6 - skill) / sqrt(level + amount): the amount is under the
# root, so one combined gift gains less than two separate ones), income is the harvest's with the Summer
# reset (gold, and rice at the exchange rate), the army's upkeep is men/2 gold and men/2 rice at each Fall,
# the target's men grow at growth(), the conquest keeps the defender's treasury (_conquest). At the
# horizon the assets left (a lifted fief's extra income, a held prize's income, men at the hire rate)
# are a terminal value. MIRR = (FV of the inflows at r / PV of the outflows at r)^(1/H) - 1 per season,
# r the empire's reinvestment rate: the best IRR of a fief's own gift this season (what the gold would
# earn anyway). A transfer is priced at the margin over the receiver's own gift: one combined gift if the
# receiver has not acted yet, else a second, separate gift on its next turn. Donor gold goes to the
# highest MIRR above r, attack or growth; none above r: the donor keeps it.
EMPIRE_MIRR = False
MIRR_H = 8
MIRR_LOG = []                           # donor choices: (year, season, donor, kind, receiver, mirr, r, gold)
R_LOG = []                              # per owner-season: (year, season, r, attack mirr or None)


def _rice_price(m):
    return (m.r16(M.GOLD_RICE_EXCHANGE) or 10) / 10


_PRICING = []                           # a gift being priced, not given
PRICE_GIFTS = 0                         # 1: a priced gift stays a gift past ENDGAME's share too (#162 was raced with it turned into the
                                        # hire: gifts priced at nothing there, r frozen at its last value); always so under REAL


def harvest_value(m, idx, gifts=()):
    """The next harvest's gold plus rice (at the exchange rate) after the gifts, given one by one to the
    peasants; marks reset (the next harvest follows a Summer), no men, empty stores (nothing clipped)."""
    from . import policy
    with forecast.held(m):
        f = m.fief(idx)
        for g in gifts:
            if g >= 1:
                m.w16(f + M.F_GOLD, max(m.r16(f + M.F_GOLD), g + 1))
                _PRICING.append(idx)
                try:
                    policy.give_peasants(m, idx, g, gold=True)
                finally:
                    _PRICING.pop()
        game.reset_marks(m)
        for off in (M.F_MEN, M.F_GOLD, M.F_RICE):
            m.w16(f + off, 0)
        game.harvest_fief(m, idx, forecast.Mean())
        return m.r16(f + M.F_GOLD) + m.r16(f + M.F_RICE) * _rice_price(m)


def _annuity(r):
    """Value at the horizon of an income paid every Fall from then on."""
    return 1 / max(1e-6, (1 + r) ** 4 - 1)


def mirr(cf, tv, r, out=None):
    """cf[0..H] per season, tv at H; finance and reinvestment rate r per season. With `out`, cf holds the
    inflows and out the outflows (positive), kept gross: an attack that lands this season would net its
    men against the treasury it takes and show no outflow at all (#69: 20% of attacks priced at the cap)."""
    H = len(cf) - 1
    if out is not None:
        fv = sum(c * (1 + r) ** (H - k) for k, c in enumerate(cf)) + max(0, tv)
        pv = sum(c / (1 + r) ** k for k, c in enumerate(out)) + max(0, -tv) / (1 + r) ** H
        return 1.0 if pv <= 0 else -1.0 if fv <= 0 else (fv / pv) ** (1 / H) - 1
    fv = sum(c * (1 + r) ** (H - k) for k, c in enumerate(cf) if c > 0) + max(0, tv)
    pv = sum(-c / (1 + r) ** k for k, c in enumerate(cf) if c < 0) + max(0, -tv) / (1 + r) ** H
    if pv <= 0:
        return 1.0
    if fv <= 0:
        return -1.0
    return (fv / pv) ** (1 / H) - 1


def _gift_flows(m, s0, kg, g, delta, r, owner=None):
    """A gift of g at season offset kg that lifts each harvest by delta: (cf, tv)."""
    cf = [0.0] * (MIRR_H + 1)
    if kg > MIRR_H:
        return cf, 0.0
    cf[kg] -= g
    skip = (s0 + kg) % 4 == 1                   # a Summer gift misses the Fall right after it
    for k in range(kg + 1, MIRR_H + 1):
        if (s0 + k) % 4 == 2:
            if skip:
                skip = False
                continue
            if not REAL & 2 or k <= end_season(m, m.fief_owner(m.selected) if owner is None else owner):
                cf[k] += delta * men_price(m, k)
    return cf, delta * _tail(m, r, owner)


def own_gift(m, idx):
    """What fief idx gives its own peasants on its turn: its gold above this year's upkeep."""
    f = m.fief(idx)
    return max(0, m.r16(f + M.F_GOLD) - m.r16(f + M.F_MEN) // 2 - 1)


def irr(flow_fn, lo=1e-5, hi=1.0):
    """The rate at which flow_fn(r) -> (cf, tv) has zero present value (bisection; lo if none)."""
    def npv(r):
        cf, tv = flow_fn(r)
        return sum(c / (1 + r) ** k for k, c in enumerate(cf)) + tv / (1 + r) ** (len(cf) - 1)
    if npv(lo) <= 0:
        return lo
    if npv(hi) > 0:
        return hi
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if npv(mid) > 0 else (lo, mid)
    return lo


ENDGAME = 50                            # #162 (0: off): from this percent of the board's harvest on, growth is no longer the bar: an attack
                                        # needs a positive MIRR, not one over the best gift's, and no gold goes out for growth
ENDGAME_GOLD = 1                        # 1 (with ENDGAME): the gold a Give to the peasants would take hires men instead


# The tightened MIRR (Chris, 2026-12-22: *fiefs win games ... men are a proxy to get those fiefs ... harvest is the proxy for
# men*; *we might be able to tighten up our mirr calculations and these rules fall out of it instead of being hard coded*).
# Every flow is in men, at today's price of a man. Off: as before. With it on, ENDGAME's rules are not used.
REAL = 0            # bits. 1: gold and harvests to come buy men at the price of their own year (the ROM's yearly roll, $924A)
                    # 2: a harvest after the end is worth nothing (END); 4: a fief taken now saves the men it would cost at the end
                    # 8: r is what the season's gifts return together, by their gold, not the best one
                    # 16: a Give of gold hires instead when the season's attack line pays more than it (else only when the Give
                    # never pays back before the end)
END = 2             # the end. 1: the lord's 70th year (he dies soon after, $9154); 2: sooner, the day our share of the harvest
                    # reaches the whole board at this game's own pace of the last END_YEARS
END_YEARS = 5


def men_price(m, k):
    """What a gold of season offset k is worth today, in men: this year's price over that year's mean roll."""
    y = m.r16(M.CURRENT_GAME_YEAR)
    y2 = y + (m.season + k) // 4
    if not REAL & 1 or y2 == y:
        return 1.0
    return (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / (.7 * (((y2 - 1560) // 2 + 2) * 10 + 25))


def end_season(m, owner):
    """The seasons left (END), read once a season."""
    e, t = _EMPIRE.setdefault(owner, {"gift": {}}), _tick(m)
    if e.get("end", (None,))[0] != t:
        left = max(1, (70 - m.r8(m.daimyo(owner) + M.D_AGE)) * 4 - m.season)
        if END == 2:
            hv = {i: harvest_value(m, i) for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY}
            h = e.setdefault("shares", {})
            h[t] = s = sum(v for i, v in hv.items() if m.fief_owner(i) == owner) / max(1, sum(hv.values()))
            old = min((u for u in h if t - 4 * END_YEARS <= u < t), default=None)
            if old is not None and t - old >= 4 and s > h[old]:
                left = min(left, max(1, int((1 - s) * (t - old) / (s - h[old])) + 1))
        e["end"] = (t, left)
    return e["end"][1]


def _tail(m, r, owner=None):
    """Value at the horizon of an income paid every Fall from then on (_annuity), or up to the end (REAL)."""
    if not REAL & 3:
        return _annuity(r)
    end = end_season(m, m.fief_owner(m.selected) if owner is None else owner) if REAL & 2 else 400
    return sum(men_price(m, k) / (1 + r) ** (k - MIRR_H) for k in range(MIRR_H + 1, end + 1) if (m.season + k) % 4 == 2)


def endgame(m, owner):
    """Chris, 2026-12-22 (*stop focusing on growth in the endgame*): a harvest gold costs 2 gold of gifts early, 5-13 past half
    the board, and 2-4 by conquest at any size (scarelab/gift_survey.py). Read once a season."""
    if not ENDGAME or REAL:
        return False
    e = _EMPIRE.setdefault(owner, {"gift": {}})
    if e.get("endgame", (None,))[0] != _tick(m):
        live = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
        hv = {i: harvest_value(m, i) for i in live}
        e["endgame"] = (_tick(m), sum(v for i, v in hv.items() if m.fief_owner(i) == owner) * 100 >= ENDGAME * max(1, sum(hv.values())))
    return e["endgame"][1]


def endgame_hire(m, idx, amount):
    """ENDGAME_GOLD, for policy.give_peasants: -> True if the Give's gold hired men instead (not while the peasants are near
    the revolt cliff, nor where recruits would dilute a low morale)."""
    from . import policy
    if _PRICING and (REAL or PRICE_GIFTS):
        return False
    f = m.fief(idx)
    if REAL:                                # the Give never pays its gold back in men before the end: the same rule, calculated
        bar = NO_IRR
        if REAL & 16:
            bar = max([bar] + [d["roi"] for d in _empire(m, m.fief_owner(idx))["lines"] if d.get("kind") == "attack"])
        late = m.r16(f + M.F_OUTPUT) > 0 and _gift_irr(m, idx, amount) <= bar
    else:
        late = endgame(m, m.fief_owner(idx))
    if (not ENDGAME_GOLD or not late or min(m.r16(f + M.F_LOYALTY), m.r16(f + M.F_WEALTH)) < policy.CLIFF
            or m.r16(f + M.F_MEN) and m.r16(f + M.F_MORALE) < MORALE_FLOOR):
        return False
    return policy._hire_up_to(m, idx, m.r16(f + M.F_HEADER), amount)


NO_IRR = 1.1e-5                         # irr's floor: the gift does not pay back


def _gift_irr(m, idx, g):
    d = harvest_value(m, idx, [g]) - harvest_value(m, idx)
    return 0.0 if d <= 0 else irr(lambda r: _gift_flows(m, m.season, 0, g, d, r, m.fief_owner(idx)))


def reinvest_rate(m, owner):
    """r: the best IRR of an owned fief's own gift this season (the last one known if none can give)."""
    e = _EMPIRE.setdefault(owner, {"gift": {}})
    best, tot = None, [0.0, 0.0]
    for i in owned(m, owner):
        g = own_gift(m, i)
        if g < SEND_MIN or capped(m, i) or m.r16(m.fief(i) + M.F_OUTPUT) <= 0:
            continue
        d = harvest_value(m, i, [g]) - harvest_value(m, i)
        if d <= 0:
            continue
        if MIRR_RISK:                           # #118: r is a risky fief's gift too
            h = hazard(m, i)
            x = irr(lambda r: _survive(_gift_flows(m, m.season, 0, g, d, r, owner), h))
        else:
            x = irr(lambda r: _gift_flows(m, m.season, 0, g, d, r, owner))
        best = x if best is None else max(best, x)
        tot[0] += g * x
        tot[1] += g
    if best is not None and REAL & 8:
        best = tot[0] / tot[1]
    if best is not None:
        e["r"] = best
    return e.get("r", 0.01)


def transfer_mirr(m, R, g, r):
    """The MIRR of Sending g to R for its peasants, over R's own gift: combined if R has not acted this
    season, else separate on its next turn."""
    own = own_gift(m, R)
    base = harvest_value(m, R, [own])
    if R in m.acted:
        delta, kg = harvest_value(m, R, [own, g]) - base, 1
    else:
        delta, kg = harvest_value(m, R, [own + g]) - base, 0
    if delta <= 0:
        return -1.0
    cf, tv = _gift_flows(m, m.season, kg, g, delta, r, m.fief_owner(R))
    return mirr(cf, tv, r)


# The battle picker, both branches (Chris, 2026-11-18, #71). EMPIRE_LOSS: an attack is a lottery, so its
# cash flows are the win's and the loss's weighted by the battle lab's odds (keep_q.json: every won
# battle of 7 pairs x 30 seeds per skill and raw ratio, so P(win) = wins / 210; under the lab's lowest
# ratio, 2.0, the odds fall linearly to 0 at 1.0, an assumption). A loss keeps the hire's cost and the
# upkeep until the battle, and loses every man sent: no treasury, no men freed, no prize, nothing left at
# the horizon. EMPIRE_HUB: the big play in reverse. When T falls its owner's other fiefs face T's new
# garrison and lose T as a buffer; the rise in every AI fief's share line (the rival army bill, ai_bill)
# is men they must hire or be exposed, counted as our inflow at the battle at the hire rate times
# HUB_W% (a relative value: their cost is our gain, a modelling choice, not a cartridge formula).
EMPIRE_LOSS = False
EMPIRE_HUB = False
HUB_W = 100
_PWIN = {}


def p_win(skill, ratio):
    if not _PWIN:
        for s, rows in _keep_table().items():
            _PWIN[s] = sorted((r, len(ks) / 210) for r, ks in rows)
    pts = _PWIN.get(skill)
    if not pts:
        return 1.0
    if ratio <= pts[0][0]:
        return max(0.0, pts[0][1] * (ratio - 1) / (pts[0][0] - 1))
    for (r0, p0), (r1, p1) in zip(pts, pts[1:]):
        if ratio <= r1:
            return p0 + (p1 - p0) * (ratio - r0) / (r1 - r0)
    return pts[-1][1]


# PWIN_MORALE (#146): the odds as observed. The lab's table is the men ratio alone, and at skill 3 it predicted 3,271
# wins of the 3,289 battles our #144 player fought at ratios 2.25-8 (traces/refill/pred2_s3, pcal_s3), which won 2,943:
# a defender's morale lead takes the win at ratios 2.5-3 from 0.97 (no lead) to 0.81 (1-99) and 0.69 (100+), the lab
# saying 0.99 throughout, and a small garrison (under 60 men) is the worst of it (0.45-0.61 with a lead). Melee adds
# each unit's morale to its strength (docs/17-damage-formula.md), but the lead counted as men does not fit (a weight
# that fits the small garrisons breaks the large), nor does a logistic (cells off by 0.15). So the outcomes, as a
# table (traces/refill/morale_tab.py): a factor on the lab's p_win by men ratio [2.25, 2.5, 3, 4), the defender's men
# (< 60, 120, 250, more) and its morale lead over ours (< 1, < 100, more), each cell shrunk toward the lab by 20
# battles; from ratio 4 the lab. Out of sample (built on one sample, scored on the other) skill 3 predicts 1,554 and
# 1,624 wins against 1,535 and 1,547 (the lab 1,676 and 1,732); skill 2 1,927 and 1,910 against 1,912 and 1,897.
# Our morale at the strike: the source's, blended with the hire to the line at recruit morale (40-59,
# docs/appendix-formulas.md); theirs as it is now.
PWIN_MORALE = False
PWIN_RB, PWIN_MB, PWIN_LB = (2.25, 2.5, 3, 4), (60, 120, 250), (1, 100)
PWIN_TAB = {
    2: [[[1.013, 0.912, 0.714], [1.049, 0.982, 0.892], [1.052, 0.957, 0.774], [1.042, 1.028, 0.914]],
        [[1.0, 0.969, 0.962], [1.0, 0.996, 0.992], [1.0, 1.0, 0.955], [1.0, 1.0, 1.0]],
        [[1.0, 0.989, 0.977], [1.0, 1.0, 0.994], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0]]],
    3: [[[None, None, None], [None, None, None], [0.952, None, None], [None, 0.952, None]],
        [[0.907, 0.574, 0.707], [0.982, 0.849, 0.854], [1.0, 0.874, 0.735], [0.974, 0.878, 0.76]],
        [[0.919, 0.798, 0.543], [1.0, 1.0, 0.953], [1.0, 0.993, 0.975], [1.0, 1.0, 1.0]]],
}
PWIN_RECRUIT = 50


def p_win_m(m, fs, ft, send, proj, short):
    """p_win with the defender's morale lead and size (PWIN_MORALE): the lab's odds times the observed factor of the
    ratio's cell (an empty cell takes its column's nearest; under 2.25 the first bin's)."""
    r = send / max(1, proj)
    lab = p_win(m.skill, r)
    t = PWIN_TAB.get(m.skill)
    if not t or r >= PWIN_RB[-1]:
        return lab
    men, mor = m.r16(fs + M.F_MEN), m.r16(fs + M.F_MORALE)
    om = (men * mor + short * PWIN_RECRUIT) / max(1, men + short) if short > 0 else mor
    lead = m.r16(ft + M.F_MORALE) - om
    ri = max(0, sum(r >= b for b in PWIN_RB) - 1)
    col = [t[k][sum(proj >= b for b in PWIN_MB)][sum(lead >= b for b in PWIN_LB)] for k in range(3)]
    f = col[ri] if col[ri] is not None else next((x for x in col[ri:] + col[:ri][::-1] if x is not None), 1.0)
    return min(1.0, lab * f)


def ai_bill(m, me):
    """The men every AI-held fief needs to keep each non-own neighbour (ours included) under the share line."""
    n, bill = m.r16(M.SCENARIO_FIEF_COUNT), 0
    for i in range(n):
        if m.province_ai_state(i) != 0 or m.fief_owner(i) == me:
            continue
        o = m.fief_owner(i)
        bill += max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in m.neighbor_rows.get(i, [])
                     if e < n and m.province_ai_state(e) != M.EMPTY and m.fief_owner(e) != o] or [0])
    return bill


# The striker's turns (Chris, 2026-11-19, #73): attack_mirr assumed the line's men stood at the first war
# season. They are hired, one command a season, at most a treasury (the header) of gold per hire, and the
# attack is another command; Summer has no War. In the 9+ fief census (#72) the shortfall cost more than
# the striker's header in 129 of 235 not-ready seasons. MIRR_TURNS: the strike season is played out a
# season at a time. Before the striker's turn its SAFE neighbours Move in their spare men (they act
# before it about half the time; counted in the first season). With HIRE_MOVE each adjacent SAFE donor
# also hires toward the striker with its gold (one command) and Moves the men the season after (another),
# so the striker's own turns are spared. The striker hires a header's worth on each turn it is still
# short; it attacks on the first War season it holds the line without having spent that turn.
MIRR_TURNS = False
HIRE_MOVE = False
# #151 (Chris, 2026-12-11): the one-step depot. A donor under MORALE_FLOOR keeps its gold for morale, but an
# empty depot's morale reads 0, so the depot next to the striker never hired (158 of 718 striker-short
# seasons in the #149 viewer games had one holding 120+ gold). With no men there is nothing to revolt,
# and recruits enter at morale 52-55 whatever the fief read. HIRE_EMPTY lets an empty donor hire.
# Two steps out it still sends (Chris's 1-vs-2 fief depot rule). Raced against OA: unified 0.20 y sooner at
# skill 2 (z -3.45) and 0.23 y at 3 (z -1.51), wins +2 and +4; holdout (seeds 8000-8019) +5 (z +1.68), 0.35 y
# sooner (z -4.92) at 2, +15 (z +1.60) at 3. Promoted (on in the preset, which needs HIRE_MOVE).
HIRE_EMPTY = True


def strike_season(m, owner, S, line):
    """The season offset at which S can strike holding `line` men, or None within MIRR_H."""
    fs = m.fief(S)
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    men, hdr = m.r16(fs + M.F_MEN), m.r16(fs + M.F_HEADER)
    st = empire(m, owner)
    nb = [b for b in m.neighbor_rows.get(S, []) if st.get(b) == SAFE and b != S]
    for b in nb:
        keep = own_need(m, b)
        if m.is_capital(b) and len(st) > 1:
            keep = max(keep, capital_line(m, b))
        men += max(0, m.r16(m.fief(b) + M.F_MEN) - keep)
    donor = sum(max(0, min(m.r16(m.fief(b) + M.F_GOLD) - 20, m.r16(m.fief(b) + M.F_HEADER)) / rate)
                for b in nb) if HIRE_MOVE else 0
    per_hire = hdr / rate
    first = 1 if S in m.acted else 0
    if CAMPAIGN_HONEST:
        return _strike_honest(m, S, line, men, first, donor, rate, hdr)
    for k in range(first, MIRR_H + 1):
        if HIRE_MOVE and k >= first + 1:
            men += donor / 2                    # a hire and a Move: half a donor's treasury a season
        if men >= line:
            if (m.season + k) % 4 in SEASONS:
                return k
            continue
        men += per_hire                         # the striker's turn goes to a hire
    return None


# CAMPAIGN_HONEST (#142): strike_season paid a header's worth of men on every hire turn (about 270 at 1,800 / 6.6),
# whatever the gold, so a Fall line 340 men short read as two turns away; the Fall's gold bought 58. Here the hire is
# paid from the gold in hand and each Fall's harvest less the upkeep (men / 2), the treasury held to the header.
CAMPAIGN_HONEST = False
_HONEST = {}                            # (year, season, fief, its marks) -> (the next Fall's harvest gold, later ones)


def _honest_income(m, S):
    fs = m.fief(S)
    # every input of harvest_fief for our fief (#158: keyed on wealth, loyalty and output alone, a price asked before a
    # turn served one made on another treasury, town or debt later in the season; HOLD_PRICE asks from everywhere)
    mk = m.mark(S)
    key = (m.r16(M.CURRENT_GAME_YEAR), m.season, S, m.r8(M.FIEF_TAX_RATE + S)) \
        + tuple(m.r16(fs + o) for o in (M.F_WEALTH, M.F_LOYALTY, M.F_OUTPUT, M.F_TOWN, M.F_DAMS, M.F_GOLD, M.F_HEADER,
                                        M.F_DEBT)) \
        + tuple(m.r16(mk + o) for o in (M.MK_OUTPUT, M.MK_DAMS, M.MK_LOYALTY, M.MK_WEALTH))
    v = _HONEST.get(key)
    if v is None:
        if len(_HONEST) > 256:
            _HONEST.clear()
        later = gold_income(m, S)
        v = _HONEST[key] = (gold_income(m, S, reset=False) if m.season in (0, 1) else later, later)
    return v


def _strike_honest(m, S, line, men, first, donor, rate, hdr):
    bank = m.r16(m.fief(S) + M.F_GOLD)
    inc0, inc1 = _honest_income(m, S)
    falls = 0
    for k in range(first, MIRR_H + 1):
        s = (m.season + k) % 4
        if k and s == 2:                        # the harvest, before the Fall's turns
            bank = min(hdr, bank + (inc0 if not falls else inc1) - int(men) // 2)
            falls += 1
        if HIRE_MOVE and k >= first + 1:
            men += donor / 2
        if men >= line:
            if s in SEASONS:
                return k
            continue
        n = min(max(0.0, bank) / rate, line - men)
        men += n
        bank -= n * rate
    return None


_KEEP_AT = keep_at                      # scare_map swaps keep_at while it prices a scare


def attack_mirr(m, owner, S, T, bill0, r):
    """-> dict(send, line, short, mirr) for S taking T at its first war season, funded now; or None."""
    fs, ft = m.fief(S), m.fief(T)
    s0 = m.season
    ka = next(k for k in range(8) if (s0 + k) % 4 in SEASONS and (k or S not in m.acted))
    if ka > MIRR_H:
        return None
    for _ in range(2 if MIRR_TURNS else 1):
        with forecast.held(m):                  # the target's men when the strike lands
            proj = int(m.r16(ft + M.F_MEN) + growth(m, T) * ka)
            m.w16(ft + M.F_MEN, proj)
            send, line = _stage_line(m, S, T, owner)
            if REFILL:                          # #131: past the header wall, empty-and-refill's line
                line = send + refill_keep(m, owner, S, T, send, line - send, ka == 0 and S not in m.acted)
            if COORD and COORD_WALL and line > m.r16(fs + M.F_HEADER) and _coord_ok(m, owner, T):
                # the header wall: S sends what its header allows over its own keep; the survivors
                # and the neighbours' follow-up Moves must reach the prize's hold line
                send = m.r16(fs + M.F_HEADER) - own_need(m, S)
                if send < fought_need(m, T, S):
                    return None
                kr = max(.05, keep_at(m, T, send / max(1, proj)))
                if int(send * kr) * COORD_MARGIN // 100 + wall_help(m, owner, S, T) < hold_line(m, T, owner):
                    return None
                line = m.r16(fs + M.F_HEADER)
        if line > m.r16(fs + M.F_HEADER):
            return None
        if MIRR_TURNS:
            k2 = strike_season(m, owner, S, line)
            if k2 is None:
                return None
            if k2 == ka:
                break
            ka = max(ka, k2)
    short = max(0, line - m.r16(fs + M.F_MEN))
    kr = max(.05, keep_at(m, T, send / max(1, proj)))
    kept = int(send * kr)
    lost = send - kept
    rate, p = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10, _rice_price(m)
    gate_pw, gate_cost = 1.0, 0.0
    pw = ph = None
    if GATE_ODDS and gate_at_strike(m, S, T, send, proj, ka):     # #141: the bribe gate, priced
        if GATE:
            ka = next((k for k in range(ka + 1, ka + 4) if (s0 + k) % 4 in SEASONS), ka + 1)
            if ka > MIRR_H:
                return None
            fsm = m.r16(fs + M.F_MORALE)
            gate_cost = 2 * _two_give(line, fsm, 100 * m.skill + 1, m.skill) * p
        else:
            gate_pw = GATE_ODDS_F.get(m.skill, .7)
    with forecast.held(m):                      # the prize as ours (the conquest's writes)
        m.w8(M.FIEF_TO_DAIMYO_MAP + T, owner)
        m.w8(M.PROVINCE_AI_STATE + T, M.PLAYER_DIRECT)
        m.w8(M.FIEF_IS_CAPITAL + T, 0)
        m.w8(M.FIEF_TAX_RATE + T, prize_tax(m, T, owner))
        m.w16(ft + M.F_MEN, kept)
        inc_t = harvest_value(m, T)
        freed = bill0 - (army_bill(m, owner)[0] - share_line(m, T))
        prize_state = fief_state(m, T) if RISK else SAFE
        nfiefs = len(owned(m, owner))
        hub = 0
        if EMPIRE_HUB:
            m.w16(fs + M.F_MEN, max(0, line - send))
            hub = ai_bill(m, owner)
    if EMPIRE_HUB:
        with forecast.held(m):                  # the moment before the battle: T grown, S at its line
            m.w16(ft + M.F_MEN, proj)
            m.w16(fs + M.F_MEN, line)
            hub -= ai_bill(m, owner) - share_line_ai(m, T, owner)
    cin, cout = [0.0] * (MIRR_H + 1), [0.0] * (MIRR_H + 1)
    # men are capital: the investment is every man sent at the hire rate (a hire only turns gold into
    # men at that rate; the men already held are not free), and the survivors come back at the horizon
    cout[0] += send * rate + gate_cost
    cin[ka] += (m.r16(ft + M.F_GOLD) + m.r16(ft + M.F_RICE) * p) * men_price(m, ka)
    end = end_season(m, owner) if REAL & 2 else 10 ** 6
    (cin if freed > 0 else cout)[ka] += abs(freed) * rate
    for k in range(1, MIRR_H + 1):
        if (s0 + k) % 4 == 2:
            dm = short if k <= ka else short - lost
            (cout if dm > 0 else cin)[k] += abs(dm) / 2 * (1 + p) * men_price(m, k)   # upkeep: men/2 gold and men/2 rice
            if ka < k <= end:
                cin[k] += inc_t * men_price(m, k)
    tv = inc_t * _tail(m, r, owner) + kept * rate
    if REAL & 4:
        # every fief left must fall before the end: taken now, it saves the men it would cost then, its garrison grown to its
        # header at most (an ordinary attack's losses, also when a scare prices itself through here)
        endk = end_season(m, owner)
        then = max(proj, min(m.r16(ft + M.F_HEADER), proj + growth(m, T) * max(0, endk - ka)))
        need = fought_need(m, T, S) * then / max(1, m.r16(ft + M.F_MEN))
        tv += need * (1 - max(.05, _KEEP_AT(m, T, need / max(1, then)))) * rate / (1 + r) ** max(0, endk - MIRR_H)
    if EMPIRE_HUB and hub > 0:
        cin[ka] += hub * rate * HUB_W / 100
    if RISK:
        pw = (p_win_m(m, fs, ft, send, proj, short) if PWIN_MORALE else p_win(m.skill, send / max(1, proj))) * gate_pw
        ph = p_hold(prize_state, nfiefs)
        # won, prize lost: the treasury and freed bill at the conquest stay; the prize's income and men go
        lcin = list(cin)
        for k in range(ka + 1, MIRR_H + 1):
            if (s0 + k) % 4 == 2:
                lcin[k] = max(0.0, lcin[k] - inc_t * men_price(m, k))
        # battle lost: every man sent, and the source lost RISK_SRC of the time (its harvest and men)
        bin_, bout = [0.0] * (MIRR_H + 1), [0.0] * (MIRR_H + 1)
        bout[0] += send * rate
        for k in range(1, MIRR_H + 1):
            if (s0 + k) % 4 == 2:
                dm = short if k <= ka else short - send
                (bout if dm > 0 else bin_)[k] += abs(dm) / 2 * (1 + p) * men_price(m, k)
        src_val = harvest_value(m, S) * _tail(m, r, owner) + max(0, m.r16(fs + M.F_MEN) - send) * rate
        cin = [pw * (ph * a + (1 - ph) * b) + (1 - pw) * c for a, b, c in zip(cin, lcin, bin_)]
        cout = [pw * a + (1 - pw) * c for a, c in zip(cout, bout)]
        if RISK_HOLE:                           # #134: the source lost after a win too, by the prize's state and size
            b = 0 if nfiefs <= 4 else 1 if nfiefs <= 8 else 2
            tv = pw * ph * tv - (pw * RISK_HOLE_P[0][prize_state][b] + (1 - pw) * RISK_HOLE_P[1][b]) * src_val
        else:
            tv = pw * ph * tv - (1 - pw) * (RISK_ROUND3[1] if RISK == 3 else RISK_ROUND2[1] if RISK == 2 else RISK_SRC) * src_val
    if EMPIRE_LOSS and not RISK:
        pw = p_win(m.skill, send / max(1, proj))
        lin, lout = [0.0] * (MIRR_H + 1), [0.0] * (MIRR_H + 1)
        lout[0] += send * rate
        for k in range(1, MIRR_H + 1):
            if (s0 + k) % 4 == 2:
                dm = short if k <= ka else short - send
                (lout if dm > 0 else lin)[k] += abs(dm) / 2 * (1 + p)
        cin = [pw * a + (1 - pw) * b for a, b in zip(cin, lin)]
        cout = [pw * a + (1 - pw) * b for a, b in zip(cout, lout)]
        tv = pw * tv
    # the predictions inside the price (#145, scored by na1sim.predlog): the strike's season offset, the target's men
    # then, the survivors, and the odds of the win and of holding the prize
    return dict(send=send, line=line, short=short, mirr=mirr(cin, tv, r, cout), ka=ka, proj=proj, kept=kept, pw=pw, ph=ph)


# Two waves (Chris, 2026-11-19, #80): a fief that cannot strike alone but holds spare men over its own line of at
# least WAVE_MIN x the target's garrison attacks first, and an owned neighbour of the target that has not acted
# yet this season, also from its own spare, attacks what is left on its turn (a pledge, as #76's follow-ups).
# Each keeps its own line, so the sources keep their garrisons. Priced from the battle lab (waves_q.json,
# #77/#79: P(the target falls) and the men kept per man sent, by skill and r1 + r2) as one MIRR: both waves'
# men invested, the prize's treasury, income and freed army bill on a win, every man lost on a loss.
WAVES = False
WAVE_MIN = 0.5                          # Chris: no less than 1:2
WAVE_TABLE = "heavy+dump"               # the lab variant the doctrine fights (1/99, the commander dumps the gold)
WAVE_LOG = []                           # (year, season, S, helper, T, m1, m2, p, mirr, r)
_WAVES_Q = {}


def _waves_q(skill):
    if not _WAVES_Q:
        import json, os
        _WAVES_Q.update(json.load(open(os.path.join(os.path.dirname(__file__), "waves_q.json"))))
    cells = _WAVES_Q.get(str(skill), {}).get(WAVE_TABLE, {})
    return [(tuple(float(x) for x in k.split("+")), v) for k, v in cells.items()]


def wave_odds(skill, r1, r2):
    """The best measured cell no stronger in either wave -> (p, kept per man sent) or None."""
    best = None
    for (a1, a2), v in _waves_q(skill):
        if a1 <= r1 and a2 <= r2 and (best is None or v["p"] > best[0]):
            best = (v["p"], v["kept"])
    return best


def _spare(m, i):
    keep = own_need(m, i)
    if m.is_capital(i) and len(owned(m, m.fief_owner(i))) > 1:
        keep = max(keep, capital_line(m, i))
    return min(m.r16(m.fief(i) + M.F_MEN) - keep, war_cap(m, i))


def wave_plan(m, idx, r):
    """-> (T, helper, m1, m2, p, mirr) for the best two-wave attack from idx, or None."""
    owner = m.fief_owner(idx)
    acted = getattr(m, "acted", set())
    s1 = _spare(m, idx)
    if s1 < MARCH_MIN or not m.r16(m.fief(idx) + M.F_RICE):
        return None
    bill0 = army_bill(m, owner)[0]
    rate, pr = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10, _rice_price(m)
    best = None
    for T in targets(m, idx):
        ft = m.fief(T)
        dmen = max(1, m.r16(ft + M.F_MEN))
        r1 = s1 / dmen
        if r1 < WAVE_MIN:
            continue
        for B in m.neighbor_rows.get(T, []):
            if (B == idx or B in acted or m.fief_owner(B) != owner or m.province_ai_state(B) == M.EMPTY
                    or fief_state(m, B) != SAFE or not m.r16(m.fief(B) + M.F_RICE)):
                continue
            s2 = _spare(m, B)
            if s2 < MARCH_MIN:
                continue
            odds = wave_odds(m.skill, r1, s2 / dmen)
            if not odds:
                continue
            p, ks = odds
            kept = int((s1 + s2) * ks)
            with forecast.held(m):              # the prize as ours with the survivors; the sources at their lines
                m.w16(m.fief(idx) + M.F_MEN, m.r16(m.fief(idx) + M.F_MEN) - s1)
                m.w16(m.fief(B) + M.F_MEN, m.r16(m.fief(B) + M.F_MEN) - s2)
                m.w8(M.FIEF_TO_DAIMYO_MAP + T, owner)
                m.w8(M.PROVINCE_AI_STATE + T, M.PLAYER_DIRECT)
                m.w8(M.FIEF_IS_CAPITAL + T, 0)
                m.w8(M.FIEF_TAX_RATE + T, prize_tax(m, T, owner))
                m.w16(ft + M.F_MEN, kept)
                tol = RANK[tolerance(m, owner)]
                states = empire(m, owner)
                if any(RANK[st] > (tol if i == T else 0) for i, st in states.items()) or not capital_ok(m, owner):
                    continue
                inc_t = harvest_value(m, T)
                freed = bill0 - (army_bill(m, owner)[0] - share_line(m, T))
            sent = s1 + s2
            cin, cout = [0.0] * (MIRR_H + 1), [0.0] * (MIRR_H + 1)
            cout[0] += sent * rate
            cin[0] += p * (m.r16(ft + M.F_GOLD) + m.r16(ft + M.F_RICE) * pr + max(0, freed) * rate)
            cout[0] += p * max(0, -freed) * rate
            for k in range(1, MIRR_H + 1):
                if (m.season + k) % 4 == 2:
                    cin[k] += p * inc_t
                    cout[k] += p * kept / 2 * (1 + pr)          # the prize's garrison eats
            tv = p * (inc_t * _tail(m, r, owner) + kept * rate)
            x = mirr(cin, tv, r, cout)
            if x > r and (best is None or x > best[5]):
                best = (T, B, s1, s2, p, x)
    return best


def wave_strike(m, idx, rng):
    """The first wave and the helper's pledge -> True if the turn was taken."""
    if getattr(m, "season", 0) not in SEASONS:
        return False
    owner = m.fief_owner(idx)
    if GATE_SCOPE:
        if gate_blocks(m, idx):
            return False
    elif not LOCAL_GATE and any(not quiet(st) for st in gate_empire(m, owner).values()):
        return False
    if fief_state(m, idx) != SAFE:
        return False
    r = _EMPIRE.get(owner, {}).get("r", 0.01) if EMPIRE_MIRR else 0.01
    plan = wave_plan(m, idx, r)
    if not plan:
        return False
    T, B, m1, m2, p, x = plan
    if RICE_DAYS and min(m1, m.r16(m.fief(idx) + M.F_RICE)) < rice_for(m1):
        return False
    if FOUGHT and CHARGE and not split_ready(m, idx, T):
        from . import vmprims
        if vmprims.driver_assign(m, idx, desired_split(m, idx, T)):
            ASSIGNS.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, T))
            return True
    yr = m.r16(M.CURRENT_GAME_YEAR)
    WAVE_LOG.append((yr, m.season, idx, B, T, m1, m2, round(p, 3), round(x, 4), round(r, 4)))
    rice = min(m1, m.r16(m.fief(idx) + M.F_RICE))
    LOG.append((yr, m.season, idx, T, m1, rice, False))
    won = player_war(m, idx, T, m1, rice, rng=rng)
    CONQ.append((yr, m.season, idx, T, m1, bool(won), fief_state(m, T) if won else None, len(owned(m, owner))))
    if not won and m.fief_owner(T) != owner:
        _PLEDGE[owner] = {"key": (yr, m.season), "do": {B: ("wave", T, m2)}}
    return True


def share_line_ai(m, T, me):
    """T's own term in ai_bill (its owner's share line against its non-own neighbours)."""
    n, o = m.r16(M.SCENARIO_FIEF_COUNT), m.fief_owner(T)
    return max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in m.neighbor_rows.get(T, [])
                if e < n and m.province_ai_state(e) != M.EMPTY and m.fief_owner(e) != o] or [0])


def attack_line_mirr(m, owner, r):
    """The ledger's attack line by MIRR, or None if no attack beats r."""
    e = _EMPIRE.setdefault(owner, {"gift": {}})
    bill0 = army_bill(m, owner)[0]
    allsafe = LOCAL_GATE or all(quiet(s) for s in gate_empire(m, owner).values())
    priced = []
    for S in owned(m, owner):
        for T in targets(m, S):
            p = attack_mirr(m, owner, S, T, bill0, r)
            if p and p["mirr"] > (0 if endgame(m, owner) else r):
                priced.append((p["mirr"], S, T, p))
    priced.sort(key=lambda x: -x[0])
    if GATE_SCOPE:                              # #131: the line is checked wherever the striker's own gate is open
        open_ = {S: not gate_blocks(m, S) for S in {x[1] for x in priced}}
        best = next(((S, T, p) for x, S, T, p in priced if not open_[S] or strike_ok(m, S, T, p["line"])), None)
    else:
        best = next(((S, T, p) for x, S, T, p in priced if not allsafe or strike_ok(m, S, T, p["line"])), None)
    old = e.get("attack")
    if best and old and (old[0], old[1]) != best[:2]:
        o = next((x for x in priced if (x[1], x[2]) == old), None)
        if o and (1 + o[0]) ** MIRR_H * EMPIRE_KEEP >= (1 + best[2]["mirr"]) ** MIRR_H * 100:
            best = (o[1], o[2], o[3])
    R_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, round(r, 4), best and round(best[2]["mirr"], 4)))
    if not best:
        e["attack"] = None
        return None
    S, T, p = best
    e["attack"] = (S, T)
    gold = m.r16(m.fief(S) + M.F_GOLD)
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    return dict(rank=3, fief=S, kind="attack", T=T, line=p["line"], send=p["send"],
                gold=max(0, int(p["short"] * rate) + 1 + p["send"] - gold),
                rice=max(0, p["line"] - p["send"] + rice_for(p["send"]) - m.r16(m.fief(S) + M.F_RICE)) if RICE_DAYS else 0,
                men=p["short"], roi=p["mirr"], pred=p)


# Rice logistics (Chris, 2026-11-20, #83: *do to rice what we do for gold; Send carries rice and gold in one
# command. Summer rice can all be spent but 1 if SAFE, all of it with no enemy neighbour; rice >= men if a
# target / COMING*): the harvest refills the stores in Fall, so rice held through Summer is mostly clamped
# away. RICE_LOGISTICS: a donor's spare rice is that rule in Summer (otherwise a year's upkeep, and never
# under its men while threatened), and the Sends to the attack line carry rice beside the gold.
RICE_LOGISTICS = 0                      # 1: rice rides to the attack line; a maxed fief spares all over its men and
                                        # feeds the fief shortest of rice. 2: also Chris's Summer rule for every fief.
RICE_LOG = []                           # (year, season, donor, receiver, rice) of the maxed fiefs' rice Sends


def rice_spare(m, i):
    f = m.fief(i)
    rice, men = m.r16(f + M.F_RICE), m.r16(f + M.F_MEN)
    if not RICE_LOGISTICS:
        return rice - 2 * (men // 2 + 1)
    st = fief_state(m, i)
    if RICE_LOGISTICS >= 2 and m.season == 1:
        return rice if interior(m, i) else rice - 1 if st == SAFE else rice - men
    if capped(m, i):                            # Chris: a maxed fief's rice over its men has no other use
        return rice - men
    return rice - max(2 * (men // 2 + 1), men if st != SAFE else 0)


def rice_feed(m, idx):
    """A maxed fief Sends its spare rice to the owned fief shortest of rice (under a year's upkeep for its men)."""
    if not (RICE_LOGISTICS and capped(m, idx)):
        return False
    f = m.fief(idx)                             # Chris (#84): men first; rice only once no more men can be hired
    if m.r16(f + M.F_MEN) < m.r16(f + M.F_HEADER) and m.r16(f + M.F_GOLD) > 20:
        return False
    give = rice_spare(m, idx)
    if give < SEND_MIN:
        return False
    owner = m.fief_owner(idx)
    short = []
    for j in owned(m, owner):
        if j == idx:
            continue
        fj = m.fief(j)
        need = 2 * (m.r16(fj + M.F_MEN) // 2 + 1) - m.r16(fj + M.F_RICE)
        room = m.r16(fj + M.F_HEADER) - m.r16(fj + M.F_RICE)
        if need >= SEND_MIN and room >= SEND_MIN:
            short.append((need, j, room))
    if not short:
        return False
    need, j, room = max(short)
    r, _ = send(m, idx, j, min(give, need, room), 0)
    if r:
        RICE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, j, r))
    return bool(r)


def _do_send(m, idx, e, d, rice, gold):
    r, g = send(m, idx, d["fief"], rice, gold)
    if r + g:
        d["rice"] -= r
        d["gold"] -= g
        if d["kind"] == "grow" and g:
            e["gift"][d["fief"]] = e["gift"].get(d["fief"], 0) + g
        EMPIRE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, d["kind"], idx, d["fief"], r, g, 0))
    return r + g


def _mirr_send(m, idx, e, open_, gold_spare, rice_spare):
    """The donor's Send with MIRR: a safety line if one is open, else the rank-3 line (attack or a
    growth transfer, priced now at this donor's amount and the receiver's turn) with the best MIRR above r."""
    for d in open_:
        if d["rank"] < 3:
            rice, gold = min(max(0, rice_spare), d["rice"]), min(max(0, gold_spare), d["gold"])
            if rice + gold >= SEND_MIN and _do_send(m, idx, e, d, rice, gold):
                return True
    r, best = e.get("r", 0.01), None
    for d in open_:
        if d["rank"] < 3:
            continue
        gold = min(max(0, gold_spare), d["gold"])
        rice = min(max(0, rice_spare), d["rice"]) if RICE_LOGISTICS and d["kind"] == "attack" else 0
        if gold + rice < SEND_MIN:
            continue
        late = endgame(m, m.fief_owner(idx))
        if late and d["kind"] != "attack":
            continue
        v = d["roi"] if d["kind"] == "attack" else transfer_mirr(m, d["fief"], gold, r)
        if v > (0 if late else r) and (best is None or v > best[0]):
            best = (v, d, gold, rice)
    if not best:
        return False
    v, d, gold, rice = best
    MIRR_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, d["kind"], d["fief"], round(v, 4), round(r, 4), gold))
    return bool(_do_send(m, idx, e, d, rice, gold))


# The donor gate by MIRR (Chris, 2026-11-19, #72): only topped-out fiefs Sent, so in the 9+ fief census the
# striker lacked the gold for its shortfall in 66 of 88 not-ready seasons while the empire held 12,500
# gold and a MIRR attack line stood in 65. A SAFE fief that is still growing has its own use for the
# gold, its own gift; it Sends to the attack line when the line's MIRR beats that gift's IRR (and r).
DONOR_MIRR = False


def own_irr(m, idx):
    """The IRR of fief idx giving its own peasants its gold above the upkeep now (0 if it cannot). MIRR_RISK
    (#118): each harvest the gift lifts counts only as often as the fief is still ours (hazard())."""
    g = own_gift(m, idx)
    if g < SEND_MIN or m.r16(m.fief(idx) + M.F_OUTPUT) <= 0:
        return 0.0
    d = harvest_value(m, idx, [g]) - harvest_value(m, idx)
    if d <= 0:
        return 0.0
    if MIRR_RISK:
        h = hazard(m, idx)
        return irr(lambda r: _survive(_gift_flows(m, m.season, 0, g, d, r, m.fief_owner(idx)), h))
    return irr(lambda r: _gift_flows(m, m.season, 0, g, d, r, m.fief_owner(idx)))


# Risk in MIRR (Chris, 2026-11-23, #118: "MIRR is supposed to pick the turn command with the speediest return;
# maybe we are not including risk?"). MIRR priced gifts, transfers and attacks, and only the attacks carried
# risk; a gift in a fief about to fall counted every harvest, and a defensive hire was no option at all (rules
# fired it off the states). The hazard census (hazard.py, 48 games of #113's player, 67,000 fief-seasons): the
# chance a fief is lost before our next turn there, by its state and its men against its own line:
#   COMING   under 50% 49%, 50-80% 34%, 80-100% 2.6%, at the line 4.0%
#   HUNTABLE 3.9%, 1.9%, 1.1%, 0.26%;  SAFE with a line 4.5%, 0.94%, 0.11%, 0.37%; interior 1.1%
# MIRR_RISK: (1) a gift's harvests count at (1 - h)^k (own_irr, and so r); (2) the hire is an option: n men
# to the next band (80% of the line, or the line) cost their gold now and their upkeep each Fall, and return the
# survival they buy times what the fief is worth: its harvest annuity and its stores; the game itself when its
# loss ends the game (Chris: "with retreats the capital is not as load bearing; if there is nowhere to run, it
# is"): the capital with no owned neighbour to Flee to, worth GAME_P (our win rate, 189 of 240) of the whole
# board's harvest annuity. It hires when that IRR beats the fief's own (risky) gift and r.
MIRR_RISK = False
FLEE_ON = False
GAME_P = 189 / 240
HAZARD = {COMING: (.49, .34, .03, .03), HUNTABLE: (.039, .019, .011, .0026), SAFE: (.045, .0094, .002, .002)}
INTERIOR_H = .011
# MIRR_RISK & 4 (#118b): the same census split by empire size, Laplace-smoothed ((lost + 1) / (seasons + 2); a
# cell under 30 seasons takes the next size up's) and monotone (more men never raise the hazard). One fief SAFE
# was lost 0 times in 1,566 seasons; the pooled row priced 4.5% under half the line.
HAZARD_SIZE = {
    1: {COMING: (.4412, .375, .05, .05), HUNTABLE: (.05, .04, .0253, .0081), SAFE: (.0077, .0033, .0033, .0013), None: .0213},
    2: {COMING: (.4412, .375, .05, .05), HUNTABLE: (.0947, .0253, .0253, .0022), SAFE: (.0366, .0085, .0029, .0004), None: .0213},
    6: {COMING: (.5115, .3333, .0476, .0476), HUNTABLE: (.0467, .0467, .0095, .004), SAFE: (.0644, .0163, .0055, .0055), None: .0109}}
RISK_HIRE_LOG = []                      # (year, season, fief, men, irr, rival)


def _band(men, need):
    x = men / need
    return 0 if x < .5 else 1 if x < .8 else 2 if x < 1 else 3


# The hazard from the cartridge (Chris, 2026-11-23, #119: "the game is fairly deterministic; much of these
# players is getting the AI to focus on someone else; we just have to price what we can really insure
# against"). MIRR_RISK & 8: no table. For each enemy neighbour, on a board with our men set to the candidate:
# aimed at us (ai_war_aim, now or after the look-ahead: every AI fief's biggest recruit, the harvest first in
# Summer) -> it attacks with P 0.9 (the military pass, econ_command_dispatch) x the relations veto failing
# ($8271: (1 - rel(owners)/100)(1 - rel(fiefs)/100)); our pick with only the commit-ratio gate shut -> the
# 1-in-100 wildcard, 0.9 x 0.01 x the veto failing. It commits 59.5% of min(2 rice, men, gold) (67% from a
# capital: half the time the 60-89% band, $9040); we lose 1 - ev.p_held (#45's defence table: our men x his
# committed, our lord leading in the capital). Plague is a mixture: with q (1/4 of seasons outside Summer, 1/8
# in it, x 3/40 a fief, the events planner) our men are cut to 74.5% (50-99%). hazard = 1 - prod(1 - P(lost
# to n)). The census tables are its check (hazard.py).
def _veto_fails(m, a, b):
    rel1 = m.relations_matrix_get(m.fief_owner(a), m.fief_owner(b), 1)
    rel0 = m.relations_matrix_get(a, b, 0)
    return max(0.0, 1 - rel1 / 100) * max(0.0, 1 - rel0 / 100)


def _hazard_board(m, idx):
    """P(fief idx is lost to one of its enemy neighbours this season), on the board as it stands."""
    from . import ev
    nbs = reaction.enemy_neighbours(m, idx)
    if not nbs:
        return 0.0
    now = {n: ai_vm.ai_war_aim(m, n) for n in nbs}
    sel = m.selected
    with forecast.held(m):
        if m.season == 1:
            forecast.harvest_all(m)
        forecast.grow_ai(m, p=1.0)
        ahead = {n: (ai_vm.ai_war_aim(m, n), m.r16(m.fief(n) + M.F_MEN), m.r16(m.fief(n) + M.F_RICE),
                     m.r16(m.fief(n) + M.F_GOLD)) for n in nbs}
    m.selected = sel
    f = m.fief(idx)
    ours = m.r16(f + M.F_MEN)
    led = bool(m.is_capital(idx))
    keep = 1.0
    for n in nbs:
        (t, ok), men_n, rice_n, gold_n = ahead[n]
        aimed = now[n] == (idx, True) or (t, ok) == (idx, True)
        picked = now[n][0] == idx or t == idx
        if aimed:
            p_att = 0.9 * _veto_fails(m, idx, n)
        elif picked:
            p_att = 0.9 * 0.01 * _veto_fails(m, idx, n)
        else:
            continue
        budget = min(2 * rice_n, men_n, gold_n)
        if budget < 5:
            continue
        commit = budget * (0.67 if m.is_capital(n) else 0.595)
        if not ours:
            p_lost = 1.0
        else:
            p_lost = 1 - ev.p_held(idx, ours, commit, led)
        keep *= 1 - p_att * p_lost
    return 1 - keep


def hazard_formula(m, idx, men=None):
    f = m.fief(idx)
    if men is None:
        men = m.r16(f + M.F_MEN)
    q = (1 / 8 if m.season == 1 else 1 / 4) * 3 / 40
    out = 0.0
    for w, cut in ((1 - q, 1.0), (q, 0.745)):
        with forecast.held(m):
            m.w16(f + M.F_MEN, int(men * cut))
            out += w * _hazard_board(m, idx)
    return out


def hazard(m, idx, men=None):
    if MIRR_RISK & 8:
        return hazard_formula(m, idx, men)
    need = own_need(m, idx)
    table = HAZARD
    if MIRR_RISK & 4:
        n = len(owned(m, m.fief_owner(idx)))
        table = HAZARD_SIZE[1 if n == 1 else 2 if n <= 5 else 6]
    if need <= 0:
        return table.get(None, INTERIOR_H)
    if men is None:
        men = m.r16(m.fief(idx) + M.F_MEN)
    return table[fief_state(m, idx)][_band(men, need)]


def _survive(flows, h):
    cf, tv = flows
    H = len(cf) - 1
    return [c * (1 - h) ** k for k, c in enumerate(cf)], tv * (1 - h) ** H


def _stores(m, i):
    f = m.fief(i)
    return (m.r16(f + M.F_GOLD) + m.r16(f + M.F_RICE) * _rice_price(m)
            + m.r16(f + M.F_MEN) * (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10)


def stake(m, idx, r):
    """(income each Fall, value at the horizon) lost with fief idx: its own, or the game's when its loss ends it."""
    owner = m.fief_owner(idx)
    ends = m.is_capital(idx) and not (FLEE_ON and any(
        m.fief_owner(b) == owner for b in m.neighbor_rows.get(idx, []) if b < m.r16(M.SCENARIO_FIEF_COUNT)))
    if ends:
        board = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
        inc = GAME_P * sum(harvest_value(m, i) for i in board)
        return inc, inc * _tail(m, r, owner)
    inc = harvest_value(m, idx)
    return inc, inc * _tail(m, r, owner) + _stores(m, idx)


def risk_hire(m, idx):
    from . import policy
    f = m.fief(idx)
    men, gold = m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD)
    need = own_need(m, idx)
    if need <= 0 or men >= need or gold <= 1 or (men and m.r16(f + M.F_MORALE) < policy.CLIFF):
        return False
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    owner = m.fief_owner(idx)
    r = _EMPIRE.get(owner, {}).get("r", 0.01)
    h0 = hazard(m, idx)
    inc, tv0 = stake(m, idx, r)
    rival = max(own_irr(m, idx), r)
    if MIRR_RISK & 2:                           # #118b: the cost of not attacking: the best attack line this
        lines = [d["roi"] for d in _empire(m, owner)["lines"]  # gold could fund (its own strike, or a Send)
                 if d.get("kind") == "attack" and d.get("roi") is not None]
        if lines:
            rival = max(rival, max(lines))
    room = _feedable(m, idx)
    best = None
    for goal in sorted({-(-need * 4 // 5), need}):
        n = min(goal - men, int(policy.spendable(gold) / rate), room)
        if n < 1 or goal <= men:
            continue
        h1 = hazard(m, idx, men + n)
        if h1 >= h0:
            continue
        def flows(rr, n=n, h1=h1):
            cf = [0.0] * (MIRR_H + 1)
            cf[0] -= n * rate
            for k in range(1, MIRR_H + 1):
                if (m.season + k) % 4 == 2:
                    cf[k] += ((1 - h1) ** k - (1 - h0) ** k) * inc - (n // 2) * (1 + _rice_price(m))
            gain = (1 - h1) ** MIRR_H - (1 - h0) ** MIRR_H
            return cf, gain * tv0 + n * rate * (1 - h1) ** MIRR_H
        x = irr(flows)
        if best is None or x > best[0]:
            best = (x, n)
    if best is None or best[0] <= rival:
        return False
    if policy._hire_up_to(m, idx, men + best[1]):
        HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "risk"))
        RISK_HIRE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, best[1], round(best[0], 4), round(rival, 4)))
        return True
    return False


def _mirr_donor(m, idx, e, spare):
    f = m.fief(idx)
    lines = [d for d in e["lines"] if d["kind"] == "attack" and d["fief"] != idx
             and (d["gold"] > 0 or (RICE_LOGISTICS and d["rice"] > 0))]
    if not lines:
        return False
    gold_spare = m.r16(f + M.F_GOLD) - 20 - (_hire_gold(m, -spare) if spare < 0 else 0)
    rice_sp = max(0, rice_spare(m, idx)) if RICE_LOGISTICS else 0
    if max(0, gold_spare) + rice_sp < SEND_MIN:
        return False
    d = max(lines, key=lambda d: d["roi"])
    own, r = own_irr(m, idx), e.get("r", 0.01)
    if d["roi"] <= (0 if endgame(m, m.fief_owner(idx)) else max(own, r)):
        return False
    gold = max(0, min(gold_spare, d["gold"]))
    rice = min(rice_sp, d["rice"])
    if RICE_LOGISTICS and gold + rice < SEND_MIN:   # off: as before #83 (a top-up under SEND_MIN still goes)
        return False
    MIRR_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "donor", d["fief"], round(d["roi"], 4), round(own, 4), gold))
    return bool(_do_send(m, idx, e, d, rice, gold))


# Safety donors (Chris, 2026-11-19, #74): *a fief that is not SAFE can be lost, and fixing it is usually
# just sending enough gold to make the hire.* In the 9+ fief census 16% of unsafe fief-seasons ended in the
# fief lost; the hire cost more than its own gold in 66% and only half got a transfer, because only topped
# out fiefs Sent to the safety lines. SAFETY_DONORS: any SAFE fief Sends its spare gold (and rice) to the
# COMING, then HUNTABLE, lines first, receivers that have not acted first; a Send is clamped to the header
# room, so a full receiver waits for its hire. LOCAL_GATE: an attack no longer needs the whole empire SAFE.
SAFETY_DONORS = False
LOCAL_GATE = False

# The gate scoped to what the striker controls (Chris, 2026-12-03, #131: *if a fief can't act because it is too far
# away, or another fief has already solved the problem and we are just waiting for it to resolve, that is out of the
# current fief's control and should not restrict it*). The whole-empire gate (every owned fief quiet, i.e. not COMING
# under AIM 3+) held 16 of 23 ready-striker war seasons in 6/7000. GATE_SCOPE: an owned fief X that is not quiet
# blocks S only if S could help it (X is S's neighbour: a Move lands at once, reach 1; a Send waits for X's own turn)
# and X is not handled: every enemy making X COMING has acted this season, or X has not acted and its own treasury
# hires it quiet on its turn. The capital is a fief like any other unless no owned fief borders it (Chris: the daimyo
# can Flee otherwise). After the strike every other fief is no worse than before (LOCAL_GATE's rule), and the
# capital's line binds only if it held before or the source is the capital.
GATE_SCOPE = False
# TAPER_N (#160, Chris: the integration test of two rules that flip at the same stage): below TAPER_N fiefs held, no
# prize the forecast leaves COMING (RISK's MIRR pass off) and the empire-wide gate; from TAPER_N on, RISK 3's pass and
# GATE_SCOPE. Forked at one decision per stage, both helped below 5 fiefs one way and from 5 the other (0: off).
TAPER_N = 0
_TAPER_GS = False                           # GATE_SCOPE was set by a stage switch (so a game without it puts it back)
# Each rule its own switch point (Chris: *normal tapers give adjustments to each attribute independently ... only 1 taper
# parameter will hit the same wall*), fiefs held being the shared phase. COMING_VETO_LO..HI: RISK's pass on a COMING
# prize is off for LO <= fiefs held < HI (HI 0: off). GATE_SCOPE_FROM: the scoped gate from that many fiefs (0: off).
# TAPER_N, if set, is (1, N) and N for both.
COMING_VETO_LO = 1
COMING_VETO_HI = 0
GATE_SCOPE_FROM = 5                     # #160: promoted (raced with AIM_KEEP_TO=5 as AG)
# The one-fief package (#160, Chris: *per rule switches, and let's see how they work at 1 fief*): each rule on below its
# own count of fiefs held and off from it (0: the switch is off and the flag is left as set). The stage screen and the
# exact-count forks put every surviving gain at one fief: HOLD_ALL at 1 only, AIM_KEEP through 4, STRIKE_ODDS and
# FALL_BUDGET at 1. Set per turn of ours in expand_policy, as GATE_SCOPE_FROM is.
HOLD_ALL_TO = 0
AIM_KEEP_TO = 5                         # #160: promoted (AIM_KEEP on through 4 fiefs)
STRIKE_ODDS_TO = 0
FALL_BUDGET_TO = 0
_TO_RULES = (("HOLD_ALL", "HOLD_ALL_TO", True), ("AIM_KEEP", "AIM_KEEP_TO", 1),
             ("STRIKE_ODDS", "STRIKE_ODDS_TO", True), ("FALL_BUDGET", "FALL_BUDGET_TO", 1))
_TO_SAVED = {}                              # flag -> its value before a switch took it over (put back when the switch is off)


def _to_switches(n):
    """Set each switched rule for a turn at n fiefs held; put back any a switch set in an earlier game of this worker."""
    g = globals()
    for flag, to, on in _TO_RULES:
        if g[to]:
            _TO_SAVED.setdefault(flag, g[flag])
            g[flag] = on if n < g[to] else type(on)(0)
        elif flag in _TO_SAVED:
            g[flag] = _TO_SAVED.pop(flag)


def _coming_veto(n):
    """RISK's pass on a COMING prize is off at n fiefs held (TAPER_N or COMING_VETO_LO..HI)."""
    return bool((TAPER_N and n < TAPER_N) or (COMING_VETO_HI and COMING_VETO_LO <= n < COMING_VETO_HI))


def _handled(m, X):
    acted = getattr(m, "acted", set())
    if quiet(fief_state(m, X, skip=acted)):
        return True
    if X in acted:
        return False
    from . import policy
    sel = m.selected
    with forecast.held(m):
        policy._hire_up_to(m, X, m.r16(m.fief(X) + M.F_HEADER))
        ok = quiet(fief_state(m, X))
    m.selected = sel
    return ok


def gate_blocks(m, S, self_too=True):
    """GATE_SCOPE's pre-strike gate for a strike from S -> True if blocked."""
    owner = m.fief_owner(S)
    st = gate_empire(m, owner)
    if self_too and not quiet(st.get(S, SAFE)):
        return True
    near = m.neighbor_rows.get(S, [])
    for X, s in st.items():
        if X == S or quiet(s):
            continue
        if m.is_capital(X) and not any(b in st for b in m.neighbor_rows.get(X, []) if b != X):
            return True                         # an isolated capital: no Flee
        if X in near and not _handled(m, X):
            return True
    return False


def _safety_send(m, idx, e, spare):
    f = m.fief(idx)
    gold_spare = m.r16(f + M.F_GOLD) - 20 - (_hire_gold(m, -spare) if spare < 0 else 0)
    rice_sp = rice_spare(m, idx)
    for d in sorted((d for d in e["lines"] if d["rank"] <= 1 and d["fief"] != idx and (d["gold"] > 0 or d["rice"] > 0)),
                    key=lambda d: (d["rank"], d["fief"] in m.acted)):
        rice, gold = min(max(0, rice_sp), d["rice"]), min(max(0, gold_spare), d["gold"])
        if rice + gold >= SEND_MIN and _do_send(m, idx, e, d, rice, gold):
            return True
    return False


# Assign ahead (#75): the doctrine reshapes the army for its target first, and that Assign spent the War
# turn the strike was approved in (28 of 128 ready-but-idle striker turns in the stalled games). The
# striker reshapes on any turn it holds ASSIGN_AT% of its line and the split is not yet the target's.
ASSIGN_AHEAD = False
ASSIGN_AT = 80
ASSIGN_SUMMER = False                   # only in Summer (the down turn before Fall's War), at the full line
ASSIGN_SAFE = False                     # #131 (Chris: *not too soon, the 30 gold has a price: not for a fief just
                                        # starting development or one that has to be SAFE*): only a quiet striker;
                                        # a threatened one spends on men (#127)


def _hire_for_striker(m, idx, e, men, keep):
    """An adjacent SAFE donor hires the striker's shortfall with its own gold (its Move follows next turn,
    by empire_move's spare-men rule), when the attack line's MIRR beats the donor's own gift."""
    from . import policy
    f = m.fief(idx)
    d = next((d for d in e["lines"] if d["kind"] == "attack" and d["men"] > 0
              and d["fief"] in m.neighbor_rows.get(idx, []) and d["fief"] != idx), None)
    if not d or men - keep >= MARCH_MIN or m.r16(f + M.F_MORALE) < MORALE_FLOOR and not (HIRE_EMPTY and not men):
        return False
    gold = m.r16(f + M.F_GOLD) - 20
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    if gold < rate * MARCH_MIN or d["roi"] <= (0 if endgame(m, m.fief_owner(idx)) else max(own_irr(m, idx), e.get("r", 0.01))):
        return False
    want = min(d["men"], int(gold / rate))
    if policy._hire_up_to(m, idx, men + want, gold):
        d["men"] -= want                        # pledged: other donors hire only the rest this season
        HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "hire-move"))
        EMPIRE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, "hire-move", idx, d["fief"], 0, 0, want))
        return True
    return False


def _empire(m, owner):
    e = _EMPIRE.setdefault(owner, {"gift": {}})
    if e.get("t") != _tick(m):
        e["t"], e["lines"] = _tick(m), empire_ledger(m, owner)
    return e


def empire_gift(m, idx):
    """A receiver's earmarked growth gold goes to its peasants on its own turn. -> True if it gave."""
    from . import policy
    e = _EMPIRE.get(m.fief_owner(idx))
    g = e and e["gift"].pop(idx, 0)
    f = m.fief(idx)
    if not g or capped(m, idx) or m.r16(f + M.F_GOLD) <= policy.GOLD_RESERVE:
        return False
    if EMPIRE_MIRR:
        g = max(g, own_gift(m, idx))
    policy.give_peasants(m, idx, min(g, policy.spendable(m.r16(f + M.F_GOLD))), gold=True)
    EMPIRE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, "gift", idx, idx, 0, g, 0))
    return True


def empire_move(m, idx):
    """The donor's command, or False: the emergency Move, else a Send to the top open line."""
    from . import policy
    owner = m.fief_owner(idx)
    e = _empire(m, owner)
    f = m.fief(idx)
    mine = next((d for d in e["lines"] if d["kind"] == "attack" and d["fief"] == idx), None)
    if mine and _switch_boom(idx):              # #135: the switch point says boom this year
        return False
    if mine:                                    # the striker builds its own line and gives nothing away
        if ASSIGN_AHEAD and FOUGHT and CHARGE and m.r16(f + M.F_MEN) * 100 >= mine["line"] * ASSIGN_AT                 and not (ASSIGN_SUMMER and m.season != 1) and not split_ready(m, idx, mine["T"]) \
                and not (ASSIGN_SAFE and grade(fief_state(m, idx))):
            from . import vmprims
            if vmprims.driver_assign(m, idx, desired_split(m, idx, mine["T"])):
                ASSIGNS.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, mine["T"]))
                EMPIRE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, "assign", idx, mine["T"], 0, 0, 0))
                return True
        return striker_hire(m, idx, mine)
    if fief_state(m, idx) != SAFE:
        return False
    yr, men = m.r16(M.CURRENT_GAME_YEAR), m.r16(f + M.F_MEN)
    keep = own_need(m, idx)
    if m.is_capital(idx) and len(owned(m, owner)) > 1:
        keep = max(keep, capital_line(m, idx))
    spare = men - keep
    if spare >= MARCH_MIN and m.r16(f + M.F_MORALE) >= policy.CLIFF:
        for d in e["lines"]:
            j = d["fief"]
            if d["men"] <= 0 or not (d["rank"] == 0 or d["kind"] == "attack" or (MARCH_SAFETY and d["rank"] == 1)):
                continue
            if j not in m.neighbor_rows.get(idx, []):
                if d["kind"] != "attack" and not MARCH_SAFETY:
                    continue
                dist = distance_to(m, owner, j)    # farther fiefs march a step toward the striker
                k = dist.get(idx)                  # (#110: or toward an unsafe fief)
                steps = [b for b in m.neighbor_rows.get(idx, []) if k and k <= STAGE_ETA and dist.get(b) == k - 1]
                go = spare if d["kind"] == "attack" else min(spare, d["men"])
                if steps and go >= MARCH_MIN and move_men(m, idx, steps[0], go):
                    if d["kind"] != "attack":
                        d["men"] -= go             # pledged: other donors march only the rest
                    EMPIRE_LOG.append((yr, m.season, "march", idx, steps[0], 0, 0, go))
                    return True
                continue
            moved = move_men(m, idx, j, min(spare, d["men"]))
            if moved:
                d["men"] -= moved
                d["gold"] = max(0, d["gold"] - _hire_gold(m, moved))
                EMPIRE_LOG.append((yr, m.season, "move", idx, j, 0, 0, moved))
                return True
    if SAFETY_DONORS and _safety_send(m, idx, e, spare):
        return True
    if HIRE_MOVE and EMPIRE_MIRR and _hire_for_striker(m, idx, e, men, keep):
        return True
    if not capped(m, idx):
        return EMPIRE_MIRR and DONOR_MIRR and _mirr_donor(m, idx, e, spare)
    gold_spare = m.r16(f + M.F_GOLD) - 20 - (_hire_gold(m, -spare) if spare < 0 else 0)
    rice_sp = rice_spare(m, idx)
    open_ = [d for d in e["lines"] if d["fief"] != idx and (d["gold"] > 0 or d["rice"] > 0)
             and (EMPIRE_MIRR or not (d["kind"] == "grow" and m.season == 0 and d["fief"] in m.acted))]
    open_.sort(key=(lambda d: (d["rank"], -d["roi"], d["fief"] in m.acted)) if EMPIRE_ATTACK
               else (lambda d: (d["rank"], d["fief"] in m.acted, -d["roi"])))
    if EMPIRE_MIRR:
        return _mirr_send(m, idx, e, open_, gold_spare, rice_sp) or rice_feed(m, idx)
    for d in open_:
        rice, gold = min(max(0, rice_sp), d["rice"]), min(max(0, gold_spare), d["gold"])
        if rice + gold < SEND_MIN:
            continue
        r, g = send(m, idx, d["fief"], rice, gold)
        if r + g:
            d["rice"] -= r
            d["gold"] -= g
            if d["kind"] == "grow" and g:
                e["gift"][d["fief"]] = e["gift"].get(d["fief"], 0) + g
            EMPIRE_LOG.append((yr, m.season, d["kind"], idx, d["fief"], r, g, 0))
            return True
    return False



# The rescue (Chris, 2026-11-18, #70): a SAFE fief's first duty, ahead of its own ladder, gifts and hires:
# Move men into an adjacent owned fief that is not SAFE (COMING or HUNTABLE) and short of its line; then,
# in Spring and Summer, Send rice to a fief whose rice will not carry the Fall's upkeep and the one after
# (the ledger's feed line: the same test as the reader's Summer purchase), receivers that have not yet
# acted first, so the Send lands before their turn and spares them a rice-buying command. A receiver that
# acted already still gets it before the harvest; one no donor can reach still buys its own.
EMPIRE_RESCUE = False


def empire_rescue(m, idx):
    from . import policy
    owner = m.fief_owner(idx)
    if fief_state(m, idx) != SAFE:
        return False
    e = _empire(m, owner)
    f = m.fief(idx)
    yr, men = m.r16(M.CURRENT_GAME_YEAR), m.r16(f + M.F_MEN)
    keep = own_need(m, idx)
    if m.is_capital(idx) and len(owned(m, owner)) > 1:
        keep = max(keep, capital_line(m, idx))
    spare = men - keep
    if spare >= MARCH_MIN and m.r16(f + M.F_MORALE) >= policy.CLIFF:
        nbrs = m.neighbor_rows.get(idx, [])
        for d in sorted((d for d in e["lines"] if d["rank"] <= 1 and d["men"] > 0 and d["fief"] in nbrs),
                        key=lambda d: (d["rank"], d["fief"] in m.acted)):
            moved = move_men(m, idx, d["fief"], min(spare, d["men"]))
            if moved:
                d["men"] -= moved
                d["gold"] = max(0, d["gold"] - _hire_gold(m, moved))
                EMPIRE_LOG.append((yr, m.season, "rescue", idx, d["fief"], 0, 0, moved))
                return True
    if m.season in (0, 1):
        rice_now = m.r16(f + M.F_RICE)
        give = min(policy._rice_slack(m, idx, False, sustain=True), rice_now - men)
        for d in sorted((d for d in e["lines"] if d["kind"] == "feed" and d["rice"] > 0 and d["fief"] != idx),
                        key=lambda d: d["fief"] in m.acted):
            r = min(give, d["rice"])
            if r < SEND_MIN:
                break
            r, _ = send(m, idx, d["fief"], r, 0)
            if r:
                d["rice"] -= r
                EMPIRE_LOG.append((yr, m.season, "feed", idx, d["fief"], r, 0, 0))
                return True
    return False


# The morale guard (Chris, 2026-11-20, #85: the mid-game revolts). A revolt or riot staged at the human
# capital is a battle that ends the faction when lost; eligibility rolls min(stat, 50)^2 < rng_mod(2025) on
# morale (revolt) and loyalty / 100 - tax (riot), so a stat of 45 or more never fails (vmprims._roll_failed,
# $9E21 / $9DA3). Four of #84's seven fatal rebellions were a capital under 45: one left at 46-51 for two
# years, then an attack from it took it under; interior capitals emptied by hire-and-move and re-hired with
# recruits at 41-49. MORALE_GUARD: a capital with more than 2 men and morale under the guard gives to its
# men first, rice over its men (else gold over 20), up to GUARD_GIVE.
MORALE_GUARD = 0                        # 0: off; else the morale a capital is kept at
GUARD_GIVE = 300
GUARD_LOG = []
# GUARD_PICK (#148, Chris on Yamashiro s7006: *a small rice give in Spring that does little when the gold give solves
# the problem instantly*): the guard gave the rice over its men first, any amount (there 5 rice, +2 morale, the turn
# spent), and gold only with no such rice. Instead each Give is priced (develop_morale on a held copy): the rice
# over the men if it reaches the guard, else the gold over 20 if it does, each sized to just reach it; if neither
# reaches, the larger gain. The reserves (the men's rice, 20 gold) are as before. Alone it cost on draw 0 (the freed
# Summer turn went to a gift paying in 1562); promoted with TAX_UNDER_LINE (#149, which see).
GUARD_PICK = True


def _guard_after(m, idx, amount, gold):
    """The morale after giving `amount` to the men, on a held copy."""
    from . import policy
    with forecast.held(m):
        policy.give_men(m, idx, amount, gold=gold)
        return m.s16(m.fief(idx) + M.F_MORALE)


def _guard_least(m, idx, spare, gold, target=None):
    """The least Give (1..spare) that reaches `target` (MORALE_GUARD; the gain rises with the amount), else None."""
    target = MORALE_GUARD if target is None else target
    if _guard_after(m, idx, spare, gold) < target:
        return None
    lo, hi = 1, spare
    while lo < hi:
        mid = (lo + hi) // 2
        if _guard_after(m, idx, mid, gold) >= target:
            hi = mid
        else:
            lo = mid + 1
    return lo


def morale_guard(m, idx):
    if not (MORALE_GUARD and m.is_capital(idx)):
        return False
    from . import policy
    f = m.fief(idx)
    men, mor = m.r16(f + M.F_MEN), m.s16(f + M.F_MORALE)
    if men <= 2 or mor >= MORALE_GUARD:
        return False
    rice, gold = m.r16(f + M.F_RICE) - men, m.r16(f + M.F_GOLD) - 20
    if GUARD_PICK:
        opts = [(a, g) for a, g in ((min(rice, GUARD_GIVE), False), (min(gold, GUARD_GIVE), True)) if a >= 1]
        if not opts:
            return False
        pick = next(((k, g) for a, g in opts for k in [_guard_least(m, idx, a, g)] if k is not None), None)
        if pick is None:
            pick = max(opts, key=lambda o: _guard_after(m, idx, *o))
        policy.give_men(m, idx, pick[0], gold=pick[1])
    elif rice >= 1:
        policy.give_men(m, idx, min(rice, GUARD_GIVE))
    elif gold >= 1:
        policy.give_men(m, idx, min(gold, GUARD_GIVE), gold=True)
    else:
        return False
    GUARD_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, men, mor, m.s16(f + M.F_MORALE)))
    return True


# Use it or lose it (Chris, 2026-11-20, #88: the big-economy losses; "we are not spending well"). The Fall
# harvest closes with cap_fief_stats ($D836), which clamps gold and rice at the header: in the lost games that
# out-earned the board, 10-22% of the gold income and 42-63% of the rice income was thrown away at the clamp.
# CLAMP_SPEND: on its Summer turn (the last before the harvest), a fief whose gold or rice would clamp spends
# the larger excess: gold into men (room under the header, the morale floor), else to the peasants (capped:
# the men's morale); rice to the men's morale (keeping rice >= men).
CLAMP_SPEND = False
CLAMP_LOG = []


def harvest_forecast(m, idx):
    """(gold, rice) this Fall's harvest would add, from the marks as they stand."""
    with forecast.held(m):
        gy, ry = game.harvest_fief(m, idx, forecast.Mean()) or (0, 0)
    return gy, ry


def clamp_spend(m, idx):
    if not CLAMP_SPEND or m.season != 1:
        return False
    from . import policy
    f = m.fief(idx)
    hdr, gold, rice, men = (m.r16(f + o) for o in (M.F_HEADER, M.F_GOLD, M.F_RICE, M.F_MEN))
    gy, ry = harvest_forecast(m, idx)
    wg = gold + gy - men // 2 - hdr
    wr = rice + ry - men // 2 - hdr
    yr = m.r16(M.CURRENT_GAME_YEAR)
    if wg >= SEND_MIN and wg >= wr:
        spend = min(wg, gold - 20)
        if spend < SEND_MIN:
            return False
        if men < hdr and (m.r16(f + M.F_MORALE) >= MORALE_FLOOR or not men):
            policy.hire_men(m, idx, spend)
            kind = "hire"
        elif capped(m, idx):
            if not men:
                return False
            policy.give_men(m, idx, spend, gold=True)
            kind = "morale-gold"
        else:
            policy.give_peasants(m, idx, spend, gold=True)
            kind = "gift"
        CLAMP_LOG.append((yr, idx, kind, spend))
        return True
    if wr >= SEND_MIN and men:
        give = min(wr, rice - men)
        if give >= SEND_MIN:
            policy.give_men(m, idx, give)
            CLAMP_LOG.append((yr, idx, "morale-rice", give))
            return True
    return False


# Logistics (#167, Chris: *I don't want to give up summer rice ... there are still 3 turns out of the year; a frontline
# fief buying men every turn while the other fiefs send gold ... fiefs only 1 spot behind might be able to buy men
# themselves as they can send men the next turn: buy + move = send + buy*). The gold the next harvest will push over the
# header (purse + forecast harvest - upkeep - header) is lost if kept, so Fall, Winter and Spring spend it and Summer
# keeps the rice (clamp_spend): the front and the fief one step back hire, farther back Sends to the front fief that can
# use the most of it. LOGI 1: on turns no other rule wants; 2: also before empire_move in Spring, the last chance;
# 3: before empire_move in all three seasons. 0: off.
# LOGI_FOCUS: one front fief buys (the best attack line's striker, else the front fief fewest men from a win) with the
# fiefs beside it, and every other fief, front ones too, Sends to it while it has room; 0: each front fief hires at home.
LOGI = 0
LOGI_FOCUS = 0
LOGI_LOG = []                           # (year, season, fief, steps to the front, hire/send, receiver, gold)


def coming_overflow(m, idx):
    """Gold the next Fall harvest would push over idx's header if its purse stayed as it is (below 0: room)."""
    f = m.fief(idx)
    return m.r16(f + M.F_GOLD) + harvest_forecast(m, idx)[0] - m.r16(f + M.F_MEN) // 2 - m.r16(f + M.F_HEADER)


def _logi_focus(m, owner, lines):
    """The front fief that buys for the empire, or None."""
    room = lambda i: m.r16(m.fief(i) + M.F_HEADER) - m.r16(m.fief(i) + M.F_MEN) >= MARCH_MIN and m.r16(m.fief(i) + M.F_MORALE) >= MORALE_FLOOR
    a = [d for d in lines if d["kind"] == "attack" and room(d["fief"])]
    if a:
        return max(a, key=lambda d: d["roi"])["fief"]
    best = None
    for S in owned(m, owner):
        if not room(S):
            continue
        for T in targets(m, S):
            need = fought_need(m, T, S) + own_need(m, S)
            if need <= m.r16(m.fief(S) + M.F_HEADER):
                k = need - m.r16(m.fief(S) + M.F_MEN)
                if best is None or k < best[0]:
                    best = (k, S)
    return best and best[1]


def logistics(m, idx):
    """-> True if the turn went to the coming overflow."""
    from . import policy
    if m.season == 1:
        return False
    f, owner = m.fief(idx), m.fief_owner(idx)
    gold, men, hdr = (m.r16(f + o) for o in (M.F_GOLD, M.F_MEN, M.F_HEADER))
    if gold < SEND_MIN + 20:
        return False
    x = min(gold - 20, coming_overflow(m, idx))
    lines = _empire(m, owner)["lines"] if EMPIRE else []
    mine = next((d for d in lines if d["kind"] == "attack" and d["fief"] == idx), None)
    if mine:                                    # a striker keeps the War's gold
        x = min(x, gold - mine["send"])
    if x < SEND_MIN:
        return False
    d, now = front_distance(m, owner).get(idx), (m.r16(M.CURRENT_GAME_YEAR), m.season, idx)
    if d is None:
        return False
    rate = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
    focus = _logi_focus(m, owner, lines) if LOGI_FOCUS else None
    home = d <= 1 if focus is None else idx == focus or focus in m.neighbor_rows.get(idx, []) and d
    if home and (m.r16(f + M.F_MORALE) >= MORALE_FLOOR or not men) and policy._hire_up_to(m, idx, hdr, x):
        LOGI_LOG.append((*now, d, "hire", idx, x))
        return True
    if focus is None and not d or idx == focus:
        return False
    best = None
    for i, k in front_distance(m, owner).items():
        if k or i == idx or focus is not None and i != focus:
            continue
        g = m.fief(i)
        have, room = m.r16(g + M.F_GOLD), m.r16(g + M.F_HEADER) - m.r16(g + M.F_MEN)
        cap = m.r16(g + M.F_HEADER) - have
        spends = i not in m.acted or m.season != 0          # it has a turn left before Summer
        if spends and m.r16(g + M.F_MORALE) >= MORALE_FLOOR:
            cap = min(cap, max(0, room * rate // 10 + m.r16(g + M.F_MEN) - have))
        else:                                   # it can only carry it: up to what its own harvest leaves room for
            cap = min(cap, -coming_overflow(m, i))
        use = min(x, cap)
        key = (use, any(l["kind"] == "attack" and l["fief"] == i for l in lines), i not in m.acted, m.r16(g + M.F_MEN))
        if use >= SEND_MIN and (best is None or key > best[0]):
            best = (key, i)
    if best and send(m, idx, best[1], 0, best[0][0])[1]:
        LOGI_LOG.append((*now, d, "send", best[1], best[0][0]))
        return True
    if focus is not None and d <= 1 and (m.r16(f + M.F_MORALE) >= MORALE_FLOOR or not men) and policy._hire_up_to(m, idx, hdr, x):
        LOGI_LOG.append((*now, d, "hire", idx, x))      # the buyer is full: at home, not lost
        return True
    return False


# The siege (Chris, 2026-11-20, #89: "the 3 -> 0 case: send in the full army each turn knowing the 15 other fiefs
# replace the losses; as long as you are not feeding the target, losing 1:100 does not matter: you wear them
# down"). A target past the header wall (no owned neighbour's hold-sized line fits its header) is struck every
# war season by a rich source with all its men over a keep that counts only its OTHER enemies, at no less than
# SIEGE_MIN x the garrison: under the 1/99 split with the dump a lost wave leaves the garrison at about a quarter
# from 1.5x (#79's lab) and the defender no gold. The source re-hires from its surplus between waves.
SIEGE = False
SIEGE_MIN = 1.5
SIEGE_LOG = []                          # (year, season, S, T, men sent, garrison before, won)


def siege_strike(m, idx, rng):
    if getattr(m, "season", 0) not in SEASONS or m.is_capital(idx):
        return False
    owner = m.fief_owner(idx)
    st = gate_empire(m, owner)
    if any(not quiet(v) for i, v in st.items() if i != idx):
        return False
    f = m.fief(idx)
    men, gold, rice, hdr = (m.r16(f + o) for o in (M.F_MEN, M.F_GOLD, M.F_RICE, M.F_HEADER))
    if gold * 2 < hdr:
        return False
    best = None
    for T in targets(m, idx):
        if not past_wall(m, owner, T):
            continue
        keep = max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in reaction.enemy_neighbours(m, idx) if e != T] or [0])
        send = min(war_cap(m, idx), men - keep)
        tm = max(1, m.r16(m.fief(T) + M.F_MEN))
        r = send / tm
        if send < MARCH_MIN or r < SIEGE_MIN:
            continue
        carry = min(send, rice - (men - send))          # the rice it carries, the shield kept for the men left
        if carry < rice_for(send):
            continue
        if best is None or r > best[0]:
            best = (r, T, send, carry, tm)
    if not best:
        return False
    r, T, send, carry, tm = best
    if FOUGHT and CHARGE and not split_ready(m, idx, T):
        from . import vmprims
        if vmprims.driver_assign(m, idx, desired_split(m, idx, T)):
            ASSIGNS.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, T))
            return True
    yr = m.r16(M.CURRENT_GAME_YEAR)
    LOG.append((yr, m.season, idx, T, send, carry, False))
    won = player_war(m, idx, T, send, carry, rng=rng)
    CONQ.append((yr, m.season, idx, T, send, bool(won), fief_state(m, T) if won else None, len(owned(m, owner))))
    SIEGE_LOG.append((yr, m.season, idx, T, send, tm, bool(won), m.r16(m.fief(T) + M.F_MEN) if not won else 0))
    return True


# Disaster cliffs (Chris, 2026-11-20, #98: "we need recovery"). Output worn to 0 by typhoons, plague and riots
# wipes loyalty and wealth (clear_econ_stats_if_no_output), stops the income and refuses every Give to the
# peasants (driver_give $AA1F); the Fall's upkeep then cuts the army to what its gold can pay (4/3013: 397 ->
# 20 men, the capital taken). RECOVER: the fief Grows first (cheap after the wipe: the drain takes from a
# loyalty of 0), the empire's donors fund its Grow and upkeep (a rank-0 "recover" line), and any fief whose gold
# and this Fall's income will not cover its upkeep gets the difference (a rank-0 "upkeep" line).
RECOVER = False
RECOVER_GROW = 600
RECOVER_LOG = []


def recover_rung(m, idx):
    from . import policy
    f = m.fief(idx)
    if m.r16(f + M.F_OUTPUT):
        return False
    spend = min(m.r16(f + M.F_GOLD) - m.r16(f + M.F_MEN) // 2 - 1, RECOVER_GROW * 2)
    if spend < SEND_MIN:
        return False
    policy.grow_output(m, idx, spend)
    RECOVER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, spend, m.r16(f + M.F_OUTPUT)))
    return True


# The defensive Assign (Chris, 2026-11-20, #100: "poor Hojo, he went with the army and lost; reassign if the fief
# is not SAFE; 100/0 might be fine for now"). A capital left in an attack's 1/99 split defends with a 1%
# commander, and at the capital his death is the faction (Hojo 3019: 9 men beside a 21-man commander). DEF_ASSIGN:
# a capital that is not SAFE, its commander row under 10% of the army (an attack's 1/99), Assigns 100/0.
DEF_ASSIGN = False
SCARE = True                            # #161: the scare as one more attack priced by MIRR (scare.py); 0 = the #160 preset
DEF_LOG = []


def def_assign(m, idx):
    if not m.is_capital(idx) or fief_state(m, idx) == SAFE:
        return False
    base = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
    cur = [m.r8(base + i) for i in range(5)]
    total = sum(cur)
    if not total or cur[0] * 10 >= total:       # an attack's 1/99, not the scenario's 20x5 (the first try fired on
        return False                            # turn 1 everywhere and lost 14, z -1.9)
    from . import vmprims as P
    split = [total, 0, 0, 0, 0]
    if not P.assign_reachable(m, idx, split):
        return False
    if P.driver_assign(m, idx, split):
        DEF_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, cur[0]))
        return True
    return False


# Rice to gold (Chris, 2026-11-23, #111: "we eventually have lots of rice everywhere; we should be able to do
# something with it; it needs a merchant and the fief low on gold so the cap does not hurt it, and not on a Summer
# turn, or the gains cap out"). RICE_SELL: a topped-out fief outside Summer, with a merchant here, rice over its
# upkeep and shield, and gold well under its header, sells the surplus for gold (effect_sell_rice_for_gold
# $8B0A) up to what fills the treasury; the gold then hires, or rides the Sends.
RICE_SELL = False
SELL_LOG = []


def rice_sell(m, idx):
    from . import policy
    if m.season == 1 or not capped(m, idx) or not policy.merchant_here(m, idx):
        return False
    f = m.fief(idx)
    gold, rice, men, hdr = (m.r16(f + o) for o in (M.F_GOLD, M.F_RICE, M.F_MEN, M.F_HEADER))
    if gold * 2 >= hdr:
        return False
    rate = m.r16(M.GOLD_RICE_EXCHANGE) or 10
    surplus = rice - men - men // 2 - 1                 # the shield (rice >= men) and a year's upkeep kept
    room = (hdr - gold) * 10 // rate                    # rice whose gold still fits the treasury
    n = min(surplus, room)
    if n < SEND_MIN:
        return False
    m.selected = idx
    P_ = __import__("na1sim.vmprims", fromlist=["x"])
    P_.effect_sell_rice_for_gold(m, n)
    SELL_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, n, m.r16(f + M.F_GOLD) - gold))
    return True


# The Fall hire (Chris, 2026-11-23, #114: "a fall hire is the way to stop the flips"). 82% of the AI's hires,
# 90% of its men, come in the Fall right after the harvest (the census of #113's player: 2,063 of 2,516); of
# 189 attacks on fiefs COMING at our handover, 54 fell, 50 of them short of their line. FALL_HIRE: in the Fall,
# a fief the look-ahead flags (not SAFE) and short of its own line hires to it before anything else, as many
# as its rice feeds (rice bought first when short), the turn the harvest's gold lands.
FALL_HIRE = False


# Men before rice in the Fall (Chris, 2026-12-02, Mikawa 7001: Fall 1561 bought rice for the hire, Winter hired to 82 men
# and read SAFE; *if 82 men is enough to be SAFE, that is the better Fall buy, as the rice gate does not matter; it frees
# turns to gift gold, train and give the Summer rice*). Fall's harvest and upkeep are paid before the Fall turns, so rice
# short of the men only weakens the gate (min(rice, men)) and next year's upkeep, which the Summer rice step buys.
# FALL_MEN_FIRST: when the rice cannot feed the hire, hire the men now (rice as it is) if that reads SAFE by the AI's own
# war choice (aimed_state, with the look-ahead); else the rice first, as before.
FALL_MEN_FIRST = False


def fall_men_first(m, idx, men, want, gold):
    from . import policy
    f = m.fief(idx)
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    n = min(want, int(policy.spendable(gold) / rate))
    if n < 1:
        return False
    with forecast.held(m):
        m.w16(f + M.F_MEN, men + n)
        if aimed_state(m, idx) != SAFE:
            return False
    if policy._hire_up_to(m, idx, men + n):
        HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "fall-men-first"))
        return True
    return False


# The budgeted Fall hire (#126's rule rebuilt for #160's stage taper; Chris, 2026-12-17: an early-game rule for low-economy
# fiefs: the whole-gap hire straps a fief with upkeep at the point of the curve where growth pays best, and saves gold
# and rice for growth). FALL_BUDGET: the Fall hire buys the fewest men at which the AI's own war choice (aimed_state;
# under AIM 4 every neighbour is asked again after its biggest recruit) reads SAFE. Where no hire up to the gap makes
# it SAFE (a neighbour whose only target is us, Noto over Kaga, or a fief walled in by one family), the fewest that
# read HUNTABLE; where none does, the whole gap, as before. FALL_BUDGET_PAD: percent added to that count (0: the
# look-ahead is the only padding). #126 raced SAFE-only and not-COMING versions always on: -27 and -80 of 1,920, the
# 2nd fief sooner and the later game slower; that code was not kept.
FALL_BUDGET = 0
FALL_BUDGET_PAD = 0


def _fall_budget(m, idx, men, want):
    """The men FALL_BUDGET hires, 0..want."""
    f = m.fief(idx)

    def rank(n):
        with forecast.held(m):
            m.w16(f + M.F_MEN, men + n)
            return RANK[aimed_state(m, idx)]

    for goal in (SAFE, HUNTABLE):
        if rank(want) > RANK[goal]:
            continue
        lo, hi = 0, want
        while lo < hi:
            mid = (lo + hi) // 2
            if rank(mid) <= RANK[goal]:
                hi = mid
            else:
                lo = mid + 1
        return min(want, lo + lo * FALL_BUDGET_PAD // 100)
    return want


def fall_hire(m, idx):
    from . import policy
    if m.season != 2 or fief_state(m, idx) == SAFE:
        return False
    f = m.fief(idx)
    gold, men, morale = m.r16(f + M.F_GOLD), m.r16(f + M.F_MEN), m.r16(f + M.F_MORALE)
    need = own_need(m, idx)
    if men >= need or gold <= 1 or (men and morale < policy.CLIFF):
        return False
    want = need - men
    if FALL_BUDGET:
        want = _fall_budget(m, idx, men, want)
        if want < 1:
            return False
    room = _feedable(m, idx)
    if FALL_MEN_FIRST and room < want and fall_men_first(m, idx, men, want, gold):
        return True
    if room < want and policy.buy_rice_to(m, idx, lambda s: policy._rice_slack(m, idx, False, s, sustain=True) - want):
        LADDER_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "fall-rice"))
        return True
    if room >= 1 and policy._hire_up_to(m, idx, men + min(want, room)):
        HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "fall"))
        return True
    return False


# The reserve (#115): of the 54 COMING fiefs that fell, 35 had not the gold at our handover to hire to their
# line; the gifts (the reader's Spring gold, MIRR's, the clamp's) had spent it while the fief was SAFE or
# barely flagged. GIFT_RESERVE: a gold gift from a fief that is not SAFE keeps what its line's shortfall would
# cost to hire (at least one hire's minimum, the rate); gifts lifting loyalty or wealth off the cliff are exempt.
GIFT_RESERVE = False


def gift_reserve(m, idx, amount):
    from . import policy
    if m.province_ai_state(idx) != M.PLAYER_DIRECT:
        return amount
    f = m.fief(idx)
    if min(m.r16(f + M.F_LOYALTY), m.r16(f + M.F_WEALTH)) < policy.CLIFF:
        return amount
    if fief_state(m, idx) == SAFE:
        return amount
    men, gold = m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD)
    short = own_need(m, idx) - men
    if short <= 0:
        return amount
    rate = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
    keep = max(rate, -(-short * rate // 10))
    return max(0, min(amount, gold - keep))


# The cascade (Chris, 2026-11-23, #116: "mid to late game, a Send might fix the problem"). Of the 41 attacks on
# fiefs SAFE at our handover, 20 came from a fief that was ours at the handover: the season's order is shuffled
# once, a fief taken early in the pass takes its own slot later as an AI fief, with the winner's survivors, and
# strikes its other neighbours (command_pass reads each fief's state when its slot comes). m.acted shows who
# has moved. CASCADE: on each of our turns, a fief of ours that an enemy neighbour yet to move aims at
# (ai_war_aim, every gate clear) and short of its own line is reinforced first: Move spare men in from this fief
# if adjacent (this fief kept out of COMING), else Send the gold its shortfall costs if it has yet to move.
CASCADE = False
CASCADE_LOG = []                        # (year, season, src, dst, kind, amount)


def cascade(m, idx):
    from . import policy
    owner = m.fief_owner(idx)
    acted = getattr(m, "acted", set())
    f = m.fief(idx)
    rate = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
    for b in owned(m, owner):
        if b == idx:
            continue
        threat = [n for n in reaction.enemy_neighbours(m, b) if n not in acted and ai_vm.ai_war_aim(m, n) == (b, True)]
        if not threat:
            continue
        short = own_need(m, b) - m.r16(m.fief(b) + M.F_MEN)
        if short <= 0:
            continue
        yr = m.r16(M.CURRENT_GAME_YEAR)
        if b in m.neighbor_rows.get(idx, []):
            spare = m.r16(f + M.F_MEN) - own_need(m, idx)
            n = min(short, spare)
            if n >= SEND_MIN:
                with forecast.held(m):
                    move_men(m, idx, b, n)
                    bad = fief_state(m, idx) == COMING
                if not bad and move_men(m, idx, b, n):
                    CASCADE_LOG.append((yr, m.season, idx, b, "move", n))
                    return True
        if b not in acted:
            cost = -(-short * rate // 10) - m.r16(m.fief(b) + M.F_GOLD)     # what it holds already hires too
            if cost <= 0:
                continue
            g = min(cost, m.r16(f + M.F_GOLD) - m.r16(f + M.F_MEN) // 2 - 1)
            if g >= max(SEND_MIN, rate) or g >= cost:
                _r, sent = send(m, idx, b, 0, g)
                if sent:
                    CASCADE_LOG.append((yr, m.season, idx, b, "send", sent))
                    return True
    return False


# The first turn under a COMING neighbour (Chris, 2026-12-02, Musashi 7000: COMING from the first turn, it raised the tax
# 20 -> 51 and was taken that season by Takeda, 107 men against 19; Hojo was invaded on 9 of seeds 7000-7019, nearly all
# in year 1). #87's threat-first hire reads the old share-and-budget threat, not #113's aim, so it did not fire. T1_HIRE:
# on the player's first turn (Spring 1560), a fief COMING by the AI's own war choice hires with all its gold; the tax
# waits for the second turn. Starts with a searched opening (long_game.OPENINGS, Noto) play that instead.
T1_HIRE = False


def t1_hire(m, idx):
    from . import policy
    if m.r16(M.CURRENT_GAME_YEAR) != 1560 or m.season != 0 or len(owned(m, m.fief_owner(idx))) != 1:
        return False
    gold = m.r16(m.fief(idx) + M.F_GOLD)
    if gold <= policy.GOLD_RESERVE or aimed_state(m, idx) != COMING:
        return False
    men = m.r16(m.fief(idx) + M.F_MEN)
    policy.hire_men(m, idx, policy.spendable(gold))
    if m.r16(m.fief(idx) + M.F_MEN) > men:
        HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "t1"))
        return True
    return False


# Summer's turn on the strike's Assign (Chris, 2026-12-03, Suruga 7013): Summer has no War, so a striker that would
# strike in the Fall spent Summer 1569 on an 8-man top-up (striker_hire: the gold over the War gold), Assigned in
# the Fall and struck in Winter, a season late. SUMMER_ASSIGN: in Summer, if best_attack read as Fall picks a target
# (men do not change at the harvest; gold and rice only grow) and the split is not ready, Assign now.
SUMMER_ASSIGN = False


def summer_assign(m, idx):
    if m.season != 1 or not (FOUGHT and CHARGE):
        return False
    m.season = 2
    try:
        mv = best_attack(m, idx)
    finally:
        m.season = 1
    if not mv or split_ready(m, idx, mv[0]):
        return False
    from . import vmprims
    if vmprims.driver_assign(m, idx, desired_split(m, idx, mv[0])):
        ASSIGNS.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, mv[0]))
        return True
    return False


# The switch point (Chris, 2026-12-08, #135: *the lookahead should not be simmed, it should be calculated; the whole
# point is to see when a fief should switch over from economy to army ... maybe we grow for 5 years, then hire for 4*).
# strike_plan asks "save from now, or give this one season and then save, within STRIKE seasons", and attack_line_mirr
# prices an attack as funded now; neither has a plan that booms for years and then hires. SWITCH: at each Fall of a
# one-fief player, the fief alone is played forward on the cartridge's formulas (inside forecast.held, the expander's
# dict caches restored): k years of the planned Give (policy.gift_planned, #133), then army: hire to the line + 10% with
# the gold over the War's, the rice over the upkeep and the War's rice given to the peasants (a fief that buys men still
# grows on rice), the target and its neighbours growing at expand.growth's slopes, the line (_stage_line) recomputed
# each season (switch_line: a lone capital keeps its capital line, which binds once the first conquest makes it two
# fiefs). The strike is ready at the first War season holding the line, the War's gold and rice, and the rice shield
# score asks of the fief left behind (rice >= its men; the line's keep). k* = the soonest strike. k* = 0 is army: the
# turn hires, or gives the spare rice, or keeps the gold; the strike itself is best_attack's, as before. k* > 0 is
# boom: no attack-line hire (the MIRR striker, strike_plan's save) this year. The target and the switch year are
# commitments: each Fall's re-plan
# keeps them unless the cheapest-line target's soonest strike is SWITCH_STICK seasons sooner (the first try re-picked
# both each Fall with ties to the longer boom: the curve is flat over several k and the target flips between
# neighbours, so every small miss pushed the switch a year on and the planned strike receded 1565.75 -> 1569). Ties go
# to the shorter boom. A fief holding its line SWITCH_HELD seasons with no strike (best_attack declining) goes back
# to the ladder.
# The first projection (traces/refill/switch_probe.py, without the shield, the capital line, the drift or the Summer
# rice) struck at 5.25 years from the first Fall (k* 4) against a first conquest at 7.5. Calibrated (below: the strike
# predicted without bias at every horizon, half within 3 seasons), the soonest strike from the first Fall is 1567.75
# against #134's first conquest at 1568.0, and on 60 games neither SWITCH 1 nor 2 struck sooner (first conquest median
# +0.00; wins 55 and 54 of #134's 57): the player strikes at a dip with 0.9 of this line (the target at a median 40
# men), and MIRR's gift-or-attack rate already times the turnover. A measured null, not raced; kept as the instrument.
SWITCH = 0                              # 1: the soonest strike, boom years without attack-line hires; 2: the boom years
                                        # keep the ladder (the MIRR striker strikes a target that dips), army is added
SWITCH_K = 7                            # boom years tried
SWITCH_H = 48                           # seasons projected
SWITCH_STICK = 4
SWITCH_HELD = 4
# The projection measured (#135, traces/refill/pred_line.py, pred_econ.py). The line a lone fief must reach: each
# neighbour grown at its slope over the last 4 seasons misses the census line by 15 / 26 / 36% at 1 / 2 / 3 years; the
# median drift of every lone fief's line by game year by 9 / 15 / 19% (its own line: 8 / 13 / 16% against 7 / 9 / 13%).
# SWITCH_DRIFT grows the line at that drift (the send in proportion). Our fief: men, gold and the line within 0-14% at
# two years, but rice 20-30% high and wealth 4-5% low: the projection gave nothing in Summer, the ladder gives the rice
# over the AI-aim keep (#124). SWITCH_SUMMER gives Summer's rice over max(this Fall's upkeep, the shield).
SWITCH_DRIFT = False
SWITCH_DRIFT_T = (0.0, 0.2, 3.2, 3.8, 5.2, 5.5, 7.0, 6.8, 6.2, 3.5, 5.5)    # men a season by years since 1560 (#133's
                                        # 240 random games, lone fiefs, t -> t+4); later years 5.5
SWITCH_SUMMER = False
SWITCH_DRIFT_SK = {3: ((0.0, 1.0, 6.8, 7.8, 8.5, 10.0, 9.5, 10.0, 11.0, 13.2, 13.0, 12.0, 12.2, 11.8, 13.8, 14.8, 14.0,
                        15.0), 15.0)}  # #142: skill 3's drift (300 census games: lone fiefs to year 17, then the
                                        # 2+-fief lines' 13-17); unbiased at every horizon, |error| 8 / 13 / 18 / 23%
# BOOM_CAL (#146, Chris: *we rely heavily on prediction, so the better we can make this the easier it will be to find
# improvements*). The predictions log (#145) split the projection's error into the fief's turn and the world between
# its turns: in the boom years (the ladder's), the real fief gives about half the gold the planned Give assumes, keeps
# its rice to Summer, and its MIRR striker hires about 19 men a Fall; its wealth and loyalty grew 94 points a year less
# and its harvest 106 gold less than projected (skill 3; 62 at skill 2), so the switch found less gold and the strike
# receded. BOOM_CAL plays the boom years as measured: by season, the share of the gold held given to the peasants,
# the share of the rice over the men's half, the men hired (240 games of the #144 player, ratio of sums); Summer
# keeps the projection's Summer rice.
BOOM_CAL = False
BOOM_CAL_T = {2: {0: (.66, .44, 1.5), 2: (.13, .11, 18.0), 3: (.30, .19, 5.7)},
              3: {0: (.65, .42, 2.4), 2: (.14, .11, 19.6), 3: (.25, .22, 8.3)}}
_SWITCH = {}                            # fief -> this year's plan
SWITCH_LOG = []                         # (year, season, fief, mode, T, k*, strike offset, army's offset)


def _sealed(m, fn):
    """fn() inside forecast.held, the expander's dict caches and the turn's season / selection put back after."""
    import copy
    caches = [d for k, d in globals().items() if k.startswith('_') and k[1:2].isupper() and isinstance(d, dict)]
    saved = [(d, copy.deepcopy(d)) for d in caches]
    season, sel = getattr(m, "season", 0), getattr(m, "selected", None)
    try:
        with forecast.held(m):
            return fn()
    finally:
        for d, v in saved:
            d.clear()
            d.update(v)
        m.season = season
        if sel is not None:
            m.selected = sel


def switch_line(m, idx, T, me):
    """(send, line) as _stage_line, but a lone capital keeps its capital line (enemies within two steps, the floor):
    the first conquest makes the empire two fiefs and score's capital_ok binds (sw_why.py: 17 of 18 army turns that
    held _stage_line's line and were not struck missed on the capital line)."""
    send, line = _stage_line(m, idx, T, me)
    if m.is_capital(idx) and len(owned(m, me)) == 1:
        line = max(line, send + capital_line(m, idx))
    return send, line


def switch_project(m, idx, T, kboom, stop=None, trace=None):
    """Fief idx alone from its turn now: kboom years of the planned Give, then army. -> the strike's season offset,
    or None (past `stop`, past SWITCH_H, or the line over the header)."""
    from . import policy, vmprims as P
    f, me, s0 = m.fief(idx), m.fief_owner(idx), m.season
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    drift = SWITCH_DRIFT or CAMPAIGN            # #142: the campaign plans on the calibrated projection
    tbl, later = SWITCH_DRIFT_SK.get(m.skill, (SWITCH_DRIFT_T, SWITCH_DRIFT_T[-1])) if CAMPAIGN \
        else (SWITCH_DRIFT_T, SWITCH_DRIFT_T[-1])
    grow = {} if drift else {e: (m.r16(m.fief(e) + M.F_MEN), growth(m, e))
                             for e in set(m.neighbor_rows.get(idx, [])) | set(m.neighbor_rows.get(T, []))
                             if e < n and e != idx and m.province_ai_state(e) == 0}
    send0, line0 = switch_line(m, idx, T, me)
    acc = 0.0
    owed = False                                # CAMPAIGN_MORALE 2: a Fall spent on morale owes its buy
    for k in range(SWITCH_H + 1):
        if stop is not None and k > stop:
            return None
        s = (s0 + k) % 4
        m.season = s
        if drift:
            if k:
                yy = m.r16(M.CURRENT_GAME_YEAR) - 1560
                acc += tbl[yy] if 0 <= yy < len(tbl) else later
            line = int(line0 + acc)
            send = max(1, int(send0 * line / max(1, line0)))
        else:
            for e, (m0, g) in grow.items():
                m.w16(m.fief(e) + M.F_MEN, min(m.r16(m.fief(e) + M.F_HEADER), int(m0 + g * k)))
            send, line = switch_line(m, idx, T, me)
        if line > m.r16(f + M.F_HEADER):
            return None
        men, gold, rice = (m.r16(f + o) for o in (M.F_MEN, M.F_GOLD, M.F_RICE))
        if trace is not None:
            trace.append((k, men, gold, rice, line, m.r16(f + M.F_WEALTH), m.r16(f + M.F_LOYALTY)))
        war_rice = rice_for(send) + max(1, line - send)    # the War's rice and the shield left behind (score)
        if s in SEASONS and men >= line and gold >= send and rice >= war_rice:
            return k
        if (SWITCH_SUMMER or CAMPAIGN) and s == 1:     # the ladder's Summer rice (#124), both phases
            keep = max(men // 2 + 1, min(men, line - send))
            if rice - keep >= 1 and (m.r16(f + M.F_WEALTH) + m.r16(f + M.F_LOYALTY)) // 2 < m.r16(f + M.F_HEADER):
                policy.give_peasants(m, idx, rice - keep)
        elif k < 4 * kboom:
            cal = BOOM_CAL and BOOM_CAL_T.get(m.skill, BOOM_CAL_T[2]).get(s)
            if cal:                             # #146: the ladder's boom as measured, not the planned Give
                sg, sr, hm = cal
                if hm >= 1:
                    policy._hire_up_to(m, idx, men + round(hm), gold)
                g = int(m.r16(f + M.F_GOLD) * sg)
                r_ = int(max(0, m.r16(f + M.F_RICE) - men // 2 - 1) * sr)
                if g >= 1:
                    policy.give_peasants(m, idx, g, gold=True)
                if r_ >= 1:
                    policy.give_peasants(m, idx, r_)
            elif s in policy.GIFTS_LEFT:
                policy.gift_planned(m, idx, policy.spendable(gold), max(0, rice - policy.rice_left(men // 2 + 1)))
        else:
            rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
            keep = war_keep(men, line, gold, send, rate)    # #153
            buy = men < line and gold - keep >= rate + 1 and (owed or campaign_buys(s, men, line, gold - keep, rate))
            spare = rice - (men // 2 + 1 + war_rice)
            if buy and CAMPAIGN_MORALE >= 2 and men and m.r16(f + M.F_MORALE) < MORALE_FLOOR:
                owed = morale_give(m, idx, send) or owed     # the play's Give; the buy waits for the next turn
            elif buy and policy._hire_up_to(m, idx, line * 11 // 10, gold - keep):
                owed = False
            elif (CAMP_WAR_LATE == 2 and men < line and gold - send < (line - men) * rate
                  and gold - 20 >= SEND_MIN and not policy.full(m, idx)):
                policy.give_peasants(m, idx, gold - 20, gold=True)  # #153: as the play's
            elif CAMPAIGN_MORALE >= 2 and men and spare >= 1 and m.r16(f + M.F_MORALE) < MORALE_FLOOR + CAMP_MORALE_PAD:
                policy.give_men(m, idx, min(spare, 200))
            elif s in policy.GIFTS_LEFT and spare > 0 and not (CAMPAIGN and CAMP_RICE_KEEP):
                policy.give_peasants(m, idx, spare)
        if trace is not None:                   # #146: and after the turn's action (predlog splits the turn from the world)
            trace[-1] = trace[-1] + (m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE),
                                     m.r16(f + M.F_WEALTH), m.r16(f + M.F_LOYALTY))
        nxt = (s + 1) % 4
        m.season = nxt
        if nxt == 0:
            m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
        forecast.step(m, nxt, growth=False)
        P.cap_fief_stats(m, idx)
    return None


def _switch_curve(m, idx, T, kc=None):
    """-> (the soonest strike (offset, k), ties to the shorter boom; {k: offset} as computed). kc, a committed switch's
    boom years, is always computed (out to the best + SWITCH_STICK)."""
    best, got = None, {}
    for kb in range(SWITCH_K + 1):
        if best is not None and 4 * kb > best[0] and kb != kc:
            if kc is None or kb > kc:
                break                           # k boom years cannot strike before season 4k
            continue
        o = _sealed(m, lambda: switch_project(m, idx, T, kb, None if best is None else best[0] + SWITCH_STICK))
        got[kb] = o
        if o is not None and (best is None or o < best[0]):
            best = (o, kb)
    return best, got


def switch_plan(m, idx, prev=None):
    """-> dict(T, k, o, switch, o0): the target, its boom years and strike offset, the year army starts, and the army
    plan's offset now; or None (no line in the header, no strike within SWITCH_H). The committed target and switch
    year (prev) stand unless the cheapest-line target's soonest strike is SWITCH_STICK seasons sooner."""
    me, hdr = m.fief_owner(idx), m.r16(m.fief(idx) + M.F_HEADER)
    yr = m.r16(M.CURRENT_GAME_YEAR)
    lines = [x for x in sorted((switch_line(m, idx, T, me)[1], T) for T in targets(m, idx)) if x[0] <= hdr]
    if not lines:
        return None
    cands = [lines[0][1]]
    if prev and prev["T"] != cands[0] and any(t == prev["T"] for _, t in lines):
        cands.append(prev["T"])
    res = {}
    for T in cands:
        kc = max(0, prev["switch"] - yr) if prev and prev["T"] == T else None
        res[T] = _switch_curve(m, idx, T, kc) + (kc,)
    choice = None
    if prev and prev["T"] in res:
        best, got, kc = res[prev["T"]]
        if got.get(kc) is not None:
            choice = (got[kc], kc, prev["T"])
    alt = min(((b[0], b[1], T) for T, (b, g, kc) in res.items() if b), default=None)
    if choice is None or alt is not None and alt[0] + SWITCH_STICK <= choice[0]:
        choice = alt
    if choice is None:
        return None
    o, k, T = choice
    return dict(T=T, k=k, o=o, switch=yr + k, o0=res[T][1].get(0))


def _switch_boom(idx):
    if CAMP_BOOM_PURE and CAMPAIGN and (_CAMP.get(idx) or {}).get("mode") == "boom":
        return True                                     # #153: the campaign's boom years boom
    p = _SWITCH.get(idx) if SWITCH == 1 else None      # 2: boom years keep the ladder's own hires
    return bool(p) and p["mode"] == "boom"


def switch_rung(m, idx):
    """The switch point's turn for a one-fief player. -> True if it took the turn."""
    from . import policy
    me = m.fief_owner(idx)
    if len(owned(m, me)) != 1:
        _SWITCH.pop(idx, None)
        return False
    yr, f = m.r16(M.CURRENT_GAME_YEAR), m.fief(idx)
    plan = _SWITCH.get(idx)
    if plan is None or plan["T"] not in targets(m, idx) or (m.season == 2 and plan["at"] != (yr, 2)):
        new = switch_plan(m, idx, plan)
        if not new:
            _SWITCH.pop(idx, None)
            return False
        new.update(mode="army" if new["k"] == 0 else "boom", at=(yr, m.season), held=0)
        if plan and plan["mode"] == "held" and plan["T"] == new["T"]:
            new["mode"] = "held"
        _SWITCH[idx] = plan = new
        SWITCH_LOG.append((yr, m.season, idx, plan["mode"], plan["T"], plan["k"], plan["o"], plan["o0"]))
    if plan["mode"] != "army" or m.season == 1:
        return False                            # boom (no attack-line hire this year), held, or Summer: the ladder
    send, line = switch_line(m, idx, plan["T"], me)
    men, gold, rice = (m.r16(f + o) for o in (M.F_MEN, M.F_GOLD, M.F_RICE))
    if men >= line:
        plan["held"] += 1
        if plan["held"] >= SWITCH_HELD:         # ready this long and best_attack has not struck: back to the ladder
            plan["mode"] = "held"
            SWITCH_LOG.append((yr, m.season, idx, "held", plan["T"], plan["k"], plan["o"], plan["o0"]))
            return False
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    if men < line and gold - send >= rate + 1:
        if m.r16(f + M.F_MORALE) < MORALE_FLOOR and men:
            return False                        # recruits would dilute a low morale: the ladder's morale rungs
        if policy._hire_up_to(m, idx, line * 11 // 10, gold - send):
            HIRES.append((yr, m.season, idx, "switch", plan["T"]))
            return True
    spare = rice - (men // 2 + 1 + rice_for(send) + max(1, line - send))
    if m.season in policy.GIFTS_LEFT and spare >= 1 \
            and (m.r16(f + M.F_WEALTH) + m.r16(f + M.F_LOYALTY)) // 2 < m.r16(f + M.F_HEADER):
        before = m.r16(f + M.F_RICE)
        policy.give_peasants(m, idx, spare)
        if m.r16(f + M.F_RICE) != before:
            return True
    return True                                 # keep the gold for the hire and the War


# The campaign (Chris, 2026-12-09, #142: *we are going after a fixed target that moves ... buying decisions are usually
# fiscal-year choices; I do not like buying men each season, a waste of turns; and the assumption of only buying what
# one harvest can hold seems an obvious issue*). The stall census (150 matched skill-3 pairs, years 10-14 at 1-2
# fiefs): the attack's MIRR beats the Give's rate only at the Fall's end (+0.12 against -0.05 the other seasons), so
# the striker buys what one harvest pays (median 58 men), the line drops by Winter (163 of 417 lines: the MIRR fell
# under r, the shortfall unmoved) and the gold goes to the peasants; a 200-man gap closes, a 340-man one takes three or
# four years while the target grows (2.4 conquests in years 8-19 against the wins' 4.8). CAMPAIGN: the switch point's
# plan (#135: k boom years, then army; the soonest strike on the calibrated projection, skill 3's drift) for every
# front fief of an empire up to CAMPAIGN_FIEFS, planned at its Fall turn (the fiscal year) and committed; one striker
# an empire, the soonest. Army buys once a year with the Fall's gold over the War's (or on any turn one buy completes
# the line), gives the spare rice on the other turns and keeps the War's gold; a line held SWITCH_HELD seasons with no
# strike goes back to the ladder (#61's banking deadlocked on a strike best_attack never approved). Boom years keep
# the ladder (its MIRR striker takes a target that dips, #135). Raced at skill 3 (#142): +16 of 1,920 (z +0.73), not
# promoted. The second fief's timing is the lever (+2.54 win points a year sooner), but the army plans' men fall behind
# the projection from the second Fall and the predicted strike recedes in the late games. Promoted with CAMPAIGN_MORALE 2
# and CAMP_YIELD (#144).
CAMPAIGN = 1
CAMPAIGN_FIEFS = 3
_CAMP = {}                              # fief -> its plan (switch_plan's, with mode, at, held and when)
CAMP_LOG = []                           # (year, season, fief, mode, T, k, offset)
# CAMPAIGN_MORALE (#142, Chris: *we can give rice to improve morale; it slows growth, but prevents revolts*). Recruits
# arrive at morale 40-59, blended by headcount, so a striker built by buying drifts to about 50; at the lone capital 27%
# of the army Falls met the floor (55) and yielded to the ladder, whose striker rung (#95's Give) needs its own attack
# line, and the rungs below gave the year's gold to the peasants (#95's dead zone, again). 1: the campaign keeps its
# striker over the floor: its idle turns give the spare rice to the men under MORALE_FLOOR + CAMP_MORALE_PAD, and a
# Fall still under the floor gives #95's Give and buys on a later turn that year (once); 2: and the projection too.
# Raced (#143), 2: skill 3 +26 against S3 (z +1.21), the 2nd fief 0.83 y sooner; skill 2 -4, holdout -7 and unified
# 0.47 y later (z +2.82), fiefs lost +166 (z +3.76): the conquests are held at morale 71 against 114. Not promoted
# alone; promoted at 2 with CAMP_YIELD (#144), whose idle turns are the ladder's (the spare-rice branch is not reached).
CAMPAIGN_MORALE = 2
CAMP_MORALE_PAD = 5
CAMP_MORALE_LOG = []                    # (year, season, fief, "floor" | "spare", morale before)
# CAMP_RICE_KEEP (#143): the idle turns keep the spare rice instead of giving it to the peasants. The ladder's fiefs
# fill to the cap and the Summer clamp (clamp_spend) gives the overflow to the men; the campaign's peasant gift moved
# about 300,000 rice from the men to the peasants at 2-3 fiefs (240 skill-2 games), and its conquests were held at
# morale 71 against 114 and taken back. All spare rice to the men (CAMP_MORALE_PAD 200) holds them but slows growth.
# Raced at skill 2 (#143): -31 of 1,920 (z -3.32), unified 1.07 y later. The peasants' rice is the growth; worse.
CAMP_RICE_KEEP = False
# CAMP_YIELD (#144, Chris, 2026-12-10: *I don't think the goal is to always keep morale up, but to invest in it when it
# is stopping hiring or is more cost effective than more men ... letting the campaign completely drive is the issue, we
# still need to be mindful of the present*). The campaign keeps the fiscal year: its buy (the Fall's, or one that
# completes the line) and the morale it needs for that buy (CAMPAIGN_MORALE's floor Give); every other turn of its
# striker is the ladder's (its rice keep, the Summer clamp's overflow to the men, the gifts), played with the War's
# gold out of reach (_fenced). The gate rung prices morale against men at the strike (#139-#141), ahead of this.
# Raced (#144, CY = CAMPAIGN 1, CAMPAIGN_MORALE 2, CAMP_YIELD): skill 2 +14 of 1,920 (z +1.84), unified 0.59 y sooner
# (z -5.45); holdout -1 of 960, 0.47 y sooner (z -2.70); skill 3 +67 of 1,920 (z +3.28). The 2nd fief 0.78 y sooner
# and the lead held to unification (0.56-0.63 y at 8-17 fiefs). Promoted (the three, module defaults).
CAMP_YIELD = True
CAMP_YIELD_LOG = []                     # (year, season, fief, gold before, gold after, the fence)


def campaign_buys(s, men, line, spare, rate):
    """Army's buy (#142): the Fall's gold, or one that completes the line. Without CAMPAIGN, every turn (#135)."""
    return not CAMPAIGN or s == 2 or spare >= (line - men) * rate


# Just in time (Chris, 2026-12-14, #153, on #152's census: *it makes sense to keep enough gold to strike, but in most of
# these cases we are not striking yet so the gold does not fulfill a purpose ... a head start on the first conquest
# means an easier path down the road*). Before the first strike the striker hires 495 men a gap, 48% of them three or
# more Fall harvests early, and their upkeep before the strike is 30% of their hire gold (#152). Echizen s6010 (skill 3):
# the ladder's strike rule bought 67 and 51 men in 1565-66 during the campaign's boom, each time keeping 173-175 gold
# for the War; the campaign's army began in Fall 1567 and struck in Fall 1572.
# CAMP_BOOM_PURE: while the campaign plans boom for a fief, the ladder's attack-line hires stand down (empire_move's
# striker and strike_plan's save, as #135's SWITCH 1 did for the switch rung): boom years boom, as the projection plays
# them. The striker may still attack a target that dips, with the men it has.
# CAMP_WAR_LATE: the War's gold before the buy that completes the line. 1: it buys men (the buy keeps it only when it
# completes the line, else what is left over the line's cost, at least 20). Smoke (48 games, skill 3): the second fief
# 0.14 y later, 14 won against 20: the gold hires earlier, the opposite of just in time. 2: it grows (Chris: the gold
# *does not fulfill a purpose* until the strike): the buy keeps it as before, and the striker's next turn gives the
# gold over 20 to the peasants while the line is not completable and the fief is not full (a full fief refuses the
# Give). In play and in the projection alike.
# Race (skill 3, 1,920 games against HE): BOOM_PURE -3 (z -0.15), neutral. WAR_LATE 1 -18 (z -0.87), the second fief
# 0.32 y later (z -5.30), unification 0.99 y later; both -22. Why (150 pairs replayed): 66% of first conquests strike
# under the line (median 0.92 of it), and the War sends min(men, gold): in 60 of the 69 pairs WAR_LATE took later, it
# had the men at the base's strike and not the gold. The War's gold is the option to strike the season the target is
# beatable, which the plan cannot date. Off (#153). WAR_LATE 2 stopped at 547 games (-16), Chris: no gold growth.
CAMP_BOOM_PURE = False
CAMP_WAR_LATE = 0


def war_keep(men, line, gold, send, rate):
    """The gold a campaign buy keeps back (`rate` in gold a man): the War's, `send`; with CAMP_WAR_LATE, only when the
    buy completes the line."""
    if CAMP_WAR_LATE != 1 or gold - send >= (line - men) * rate:
        return send
    return max(20, int(gold - (line - men) * rate))


def campaign_rung(m, idx):
    """The campaign's turn. -> True if it took the turn."""
    from . import policy
    me = m.fief_owner(idx)
    mine = owned(m, me)
    if not 1 <= len(mine) <= CAMPAIGN_FIEFS or not targets(m, idx):
        _CAMP.pop(idx, None)
        return False
    yr, f = m.r16(M.CURRENT_GAME_YEAR), m.fief(idx)
    plan = _CAMP.get(idx)
    if plan is None or plan["T"] not in targets(m, idx) or (m.season == 2 and plan["at"] != (yr, 2)):
        new = switch_plan(m, idx, plan)
        if not new:
            _CAMP.pop(idx, None)
            return False
        new.update(mode="army" if new["k"] == 0 else "boom", at=(yr, m.season), held=0,
                   when=yr * 4 + m.season + new["o"])
        if plan and plan["mode"] == "held" and plan["T"] == new["T"]:
            new["mode"] = "held"
        _CAMP[idx] = plan = new
        CAMP_LOG.append((yr, m.season, idx, plan["mode"], plan["T"], plan["k"], plan["o"]))
    if plan["mode"] != "army":
        return False                            # boom or held: the ladder
    for j in mine:                              # one striker an empire: the soonest
        q = _CAMP.get(j)
        if j != idx and q and q["mode"] == "army" and (q["when"], j) < (plan["when"], idx):
            return False
    send, line = switch_line(m, idx, plan["T"], me)
    men, gold, rice = (m.r16(f + o) for o in (M.F_MEN, M.F_GOLD, M.F_RICE))
    if men >= line:
        plan["held"] += 1
        if plan["held"] >= SWITCH_HELD:         # ready this long and best_attack has not struck: back to the ladder
            plan["mode"] = "held"
            CAMP_LOG.append((yr, m.season, idx, "held", plan["T"], plan["k"], plan["o"]))
            return False
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    owed = CAMPAIGN_MORALE and plan.get("owed")         # a Fall spent on morale: its buy, once, later this year
    keep = war_keep(men, line, gold, send, rate)        # #153: the War's gold, or (CAMP_WAR_LATE) only at the last buy
    yld = ("fence", keep) if CAMP_YIELD else False      # #144: the ladder's turn, the War's gold out of its reach
    if men < line and gold - keep >= rate + 1 and (owed or campaign_buys(m.season, men, line, gold - keep, rate)):
        if m.r16(f + M.F_MORALE) < MORALE_FLOOR and men:
            if not CAMPAIGN_MORALE:
                return yld                      # recruits would dilute a low morale: the ladder's morale rungs
            if not morale_give(m, idx, send):
                return yld
            plan["owed"] = True
            CAMP_MORALE_LOG.append((yr, m.season, idx, "floor", m.r16(f + M.F_MORALE)))
            return True
        if policy._hire_up_to(m, idx, line * 11 // 10, gold - keep):
            plan["owed"] = False
            HIRES.append((yr, m.season, idx, "campaign", plan["T"]))
            return True
    if (CAMP_WAR_LATE == 2 and men < line and gold - send < (line - men) * rate and gold - 20 >= SEND_MIN
            and not policy.full(m, idx)):               # a full fief refuses the Give: the gold stays for the War
        policy.give_peasants(m, idx, gold - 20, gold=True)      # #153: the War's gold grows until the last buy
        if m.r16(f + M.F_GOLD) != gold:
            CAMP_LOG.append((yr, m.season, idx, "war-grow", plan["T"], gold - 20, 0))
            return True
    if CAMP_YIELD:
        return yld
    spare = rice - (men // 2 + 1 + rice_for(send) + max(1, line - send))
    if CAMPAIGN_MORALE and men and spare >= 1 and m.r16(f + M.F_MORALE) < MORALE_FLOOR + CAMP_MORALE_PAD:
        policy.give_men(m, idx, min(spare, 200))       # the idle turns keep the next Fall's buy over the floor
        CAMP_MORALE_LOG.append((yr, m.season, idx, "spare", m.r16(f + M.F_MORALE)))
        return True
    if m.season in policy.GIFTS_LEFT and spare >= 1 and not CAMP_RICE_KEEP \
            and (m.r16(f + M.F_WEALTH) + m.r16(f + M.F_LOYALTY)) // 2 < m.r16(f + M.F_HEADER):
        before = m.r16(f + M.F_RICE)
        policy.give_peasants(m, idx, spare)
        if m.r16(f + M.F_RICE) != before:
            return True
    return True                                 # keep the War's gold


# The bribe gate (Chris, 2026-12-08/09, #138-#140). The AI bribe ($A721 -> $9E73) opens when the defender's gold > its
# men, its men <= half ours, our morale <= 100 x skill and rng(skill + 1) != 0; open at a battle's start, our attacks win
# 41-50% where shut they win 85-90% (#138). The price lab (#139, na1sim.price_lab: each real gate-open attack fought 40
# times): morale past the gate wins 0.94 / 0.97 at skills 2 / 3 against 0.72 / 0.69 as played, and beats the same gold
# as men from about 200 men sent (by 12-17 points at 500+); under 200, men do as well. GATE: when best_attack would
# strike into an open gate with GATE_MEN or more, the turn Gives to the men instead (half of two Gives that pass 100 x
# skill, then one that finishes:
# rice over the War's rice and the shield first, then gold over the War's), and the strike comes the next War season;
# at most GATE_TRIES such turns a target.
GATE = 2                                # 1: Give to the men from GATE_MEN up; 2: and under it hire the same budget as men
                                        # (#141: the lab, under 200 men sent, men win as often as morale and keep more;
                                        # promoted with GATE_ODDS: skill 3 +16 of 1,920, skill 2 -3, neither shown worse)
GATE_MEN = 200
GATE_TRIES = 2
GATE_LOG = []                           # (year, season, fief, target, men sent, morale before, amount, rice?)
_GATE = {}                              # fief -> (target, Gives made)


# GATE_ODDS (#141): attack_mirr prices the gate it will meet. Open at the strike (the target's gold now, plus the
# harvest's when a Fall comes first, over its projected men; those men at most half the send; our morale at most
# 100 x skill): with the rung on, the strike a War season later and the rung's cost (the two Gives, at the rice price);
# with it off, the win at the lab's open-gate share (#139: played 0.72 / 0.95 at skill 2, 0.69 / 0.94 at skill 3).
GATE_ODDS = True                        # #141: promoted with GATE = 2
GATE_ODDS_F ={1: .78, 2: .76, 3: .73, 4: .7, 5: .7}


def gate_at_strike(m, S, T, send, proj, ka):
    fs, ft = m.fief(S), m.fief(T)
    gold = m.r16(ft + M.F_GOLD)
    if any((m.season + k) % 4 == 2 for k in range(1, ka + 1)):
        gold += max(0, gold_income(m, T, reset=False) - proj // 2)
    return gold > proj and proj * 2 <= send and m.r16(fs + M.F_MORALE) <= 100 * m.skill


def gate_open(m, idx, tgt, men):
    f, ft = m.fief(idx), m.fief(tgt)
    return (m.r16(ft + M.F_GOLD) > m.r16(ft + M.F_MEN) and m.r16(ft + M.F_MEN) * 2 <= men
            and m.r16(f + M.F_MORALE) <= 100 * m.skill)


def _one_give(men, morale, goal, skill):
    """The amount of one Give to the men that lifts morale to goal (develop_morale, $89C1)."""
    lo, hi = 1, 30000
    while lo < hi:
        mid = (lo + hi) // 2
        if morale + max(1, int(mid * (6 - skill) / math.sqrt((men + morale) // 2 + mid))) >= goal:
            hi = mid
        else:
            lo = mid + 1
    return lo


def _two_give(men, morale, goal, skill):
    """The amount of each of two equal Gives that together lift morale to goal (the gain is concave: two halves are
    cheaper than one, 2 x 1,075 against 4,462 at skill 3 from 105 to 301)."""
    lo, hi = 1, 30000
    while lo < hi:
        mid = (lo + hi) // 2
        mo = morale
        for _ in range(2):
            mo += max(1, int(mid * (6 - skill) / math.sqrt((men + mo) // 2 + mid)))
        lo, hi = (lo, mid) if mo >= goal else (mid + 1, hi)
    return lo


def gate_give(m, idx, mv):
    """-> True if this turn Gave to the men instead of striking into an open bribe gate."""
    from . import policy
    tgt, men = mv[0], mv[1]
    if (men < GATE_MEN and GATE < 2) or not gate_open(m, idx, tgt, men):
        _GATE.pop(idx, None)
        return False
    t, n = _GATE.get(idx, (tgt, 0))
    if t != tgt:
        n = 0
    if n >= GATE_TRIES:
        return False
    f = m.fief(idx)
    our, morale = m.r16(f + M.F_MEN), m.r16(f + M.F_MORALE)
    if men < GATE_MEN:                          # GATE 2: the morale's price as men, then strike
        rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
        price = 2 * _two_give(our, morale, 100 * m.skill + 1, m.skill)
        budget = min(price, int((m.r16(f + M.F_GOLD) - men) * rate / (rate + 1)))
        if budget < rate * 5 or m.r16(f + M.F_MORALE) < MORALE_FLOOR:
            return False
        if not policy._hire_up_to(m, idx, m.r16(f + M.F_HEADER), budget):
            return False
        _GATE[idx] = (tgt, GATE_TRIES)          # one hire, then the strike
        GATE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, tgt, men, morale, budget, "hire"))
        return True
    goal = 100 * m.skill + 1
    need = _two_give(our, morale, goal, m.skill) if n == 0 and GATE_TRIES >= 2 else _one_give(our, morale, goal, m.skill)
    rice_spare = m.r16(f + M.F_RICE) - rice_for(men) - max(0, our - men)     # the War's rice and the shield left
    gold_spare = m.r16(f + M.F_GOLD) - men - 1                                # the War's gold
    if rice_spare >= SEND_MIN:
        amt, gold = min(need, rice_spare), False
    elif gold_spare >= SEND_MIN:
        amt, gold = min(need, gold_spare), True
    else:
        return False
    policy.give_men(m, idx, amt, gold=gold)
    _GATE[idx] = (tgt, n + 1)
    GATE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, tgt, men, morale, amt, not gold))
    return True


def expand_policy(m, idx, rng):
    """Attack when a move keeps everything SAFE; else, once the economy has topped out, buy men with
    half the gold (Chris: when wealth tops out, buy men; the other half pays the War command's gold
    per man sent); else play the reader's season."""
    from . import policy
    global GATE_SCOPE, _TAPER_GS
    gfrom = GATE_SCOPE_FROM or TAPER_N
    if gfrom:                               # #160: the scoped gate from its own fiefs-held point, the empire-wide gate below
        GATE_SCOPE, _TAPER_GS = len(owned(m, m.fief_owner(idx))) >= gfrom, True
    elif _TAPER_GS:                         # set by a stage switch in an earlier game of this worker: put it back
        GATE_SCOPE, _TAPER_GS = False, False
    if _TO_SAVED or HOLD_ALL_TO or AIM_KEEP_TO or STRIKE_ODDS_TO or FALL_BUDGET_TO:
        _to_switches(len(owned(m, m.fief_owner(idx))))
    if SCARE:                               # #161: the scare (scare.py)
        from . import scare
        got = not scare.FENCED[0] and scare.turn(m, idx, rng)
        if got is True:
            return
        if got:                             # scare.SAVE: the rest of the turn leaves the scare's gold alone
            scare.FENCED[0] = True
            try:
                with _fenced(m, idx, got):
                    return expand_policy(m, idx, rng)
            finally:
                scare.FENCED[0] = False
    if STRIKE:
        record_men(m)
    if REFILL and refill_act(m, idx):       # #131: a pledged refill first, before anything else spends the turn
        return
    if T1_HIRE and t1_hire(m, idx):
        return
    if PLANNER:
        pm = plan_move(m, idx, rng)
        if pm:
            PLAN_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, pm[0]))
            if pm[0] == "attack":
                LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, *pm[1]))
                player_war(m, idx, *pm[1], rng=rng)
            elif pm[0] == "hire":
                policy._hire_up_to(m, idx, pm[1])
            elif pm[0] == "move":
                move_men(m, idx, pm[1], pm[2])
            elif pm[0] == "send":
                send(m, idx, pm[1], pm[2], pm[3])
            return
    if MORALE_GUARD and morale_guard(m, idx):
        return
    if RECOVER and recover_rung(m, idx):
        return
    if FALL_HIRE and fall_hire(m, idx):
        return
    if CASCADE and cascade(m, idx):
        return
    if DEF_ASSIGN and def_assign(m, idx):
        return
    if CLAMP_SPEND and clamp_spend(m, idx):
        return
    if RICE_SELL and rice_sell(m, idx):
        return
    if (COORD or WAVES) and coord_act(m, idx, rng):
        return
    mv = best_attack(m, idx)
    if mv:
        if GATE and gate_give(m, idx, mv):    # #140: shut the bribe gate first
            return
        if FOUGHT and CHARGE and not split_ready(m, idx, mv[0]):
            from . import vmprims
            if vmprims.driver_assign(m, idx, desired_split(m, idx, mv[0])):    # this season: reshape
                ASSIGNS.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, mv[0]))
                return
        LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, *mv))
        may = COORD and _coord_ok(m, m.fief_owner(idx), mv[0])
        refill = REFILL and refill_strike(m, idx, mv)
        won = player_war(m, idx, *mv, rng=rng)
        if COORD and won:
            coord_after_win(m, idx, mv[0], may)
        if refill:
            refill_after(m, idx, mv[0], won)
        CONQ.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, mv[0], mv[1], bool(won),
                     fief_state(m, mv[0]) if won else None, len(owned(m, m.fief_owner(idx)))))
        return
    if SWITCH and switch_rung(m, idx):
        return
    if CAMPAIGN:
        took = campaign_rung(m, idx)
        if took and took is not True:           # CAMP_YIELD (#144): the ladder's turn, the War's gold fenced
            with _fenced(m, idx, took[1]):
                return _ladder_tail(m, idx, rng)
        if took:
            return
    _ladder_tail(m, idx, rng)


@contextlib.contextmanager
def _fenced(m, idx, gold):
    """The War's gold out of the ladder's reach for one turn (#144): the treasury shows the rest, and the hidden gold
    goes back after. CAMP_YIELD_LOG records the treasury before and after, so a turn that raised it shows."""
    f = m.fief(idx)
    before = m.r16(f + M.F_GOLD)
    hid = max(0, min(gold, before))
    m.w16(f + M.F_GOLD, before - hid)
    try:
        yield
    finally:
        m.w16(f + M.F_GOLD, m.r16(f + M.F_GOLD) + hid)
        CAMP_YIELD_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, before, m.r16(f + M.F_GOLD), hid))


def _ladder_tail(m, idx, rng):
    """expand_policy after the campaign: the ladder's rungs, then the reader's season."""
    from . import policy
    if SUMMER_ASSIGN and summer_assign(m, idx):
        return
    if WAVES and wave_strike(m, idx, rng):
        return
    if SIEGE and siege_strike(m, idx, rng):
        return
    if MIRR_RISK and risk_hire(m, idx):
        return
    if CAPITAL_FIRST and capital_hire(m, idx):
        return
    if SECURE and secure_hire(m, idx):
        return
    if EMPIRE and EMPIRE_RESCUE and empire_rescue(m, idx):
        return
    if EMPIRE and empire_gift(m, idx):
        return
    if LADDER and ladder(m, idx):
        return
    if (LOGI == 3 or LOGI == 2 and m.season == 0) and logistics(m, idx):     # #167
        return
    if EMPIRE and empire_move(m, idx):
        return
    if STAGE:
        sp = _STAGE.get(m.fief_owner(idx), {}).get("plan")
        if sp and sp["S"] == idx and m.r16(m.fief(idx) + M.F_MEN) >= sp["line"]:
            # ready but no strike: why (the campaign's line reached, best_attack declined)
            unsafe = [i for i, st in empire(m, m.fief_owner(idx)).items() if st != SAFE]
            why = ("season" if m.season not in SEASONS else "unsafe" if unsafe
                   else "gold" if war_cap(m, idx) < sp["send"] else "score")
            STAGE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, "stuck", idx, sp["T"], why, None))
        sm = stage_move(m, idx)
        if sm:
            yr = m.r16(M.CURRENT_GAME_YEAR)
            if sm[0] == "move" and move_men(m, idx, sm[1], sm[2]):
                STAGE_LOG.append((yr, m.season, "move", idx, sm[1], sm[2], None))
                return
            if sm[0] == "send" and send(m, idx, sm[1], 0, sm[3])[1]:
                STAGE_LOG.append((yr, m.season, "send", idx, sm[1], sm[3], None))
                return
            if sm[0] == "hire" and policy._hire_up_to(m, idx, sm[1], sm[2]):
                STAGE_LOG.append((yr, m.season, "hire", idx, None, sm[1], None))
                return
    if COMBINE:
        cm = combine_move(m, idx)
        if cm:
            COMBINE_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, *cm))
            move_men(m, idx, cm[0], cm[1])
            return
    f = m.fief(idx)
    if DEPOTS:
        dm = staging_move(m, idx) if STAGING else None
        dm = dm or depot_move(m, idx)
        if dm and dm[0] == "move":
            DEPOT_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, *dm))
            move_men(m, idx, dm[1], dm[2])
            return
        if dm and dm[0] == "send":
            DEPOT_LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, *dm))
            send(m, idx, dm[1], dm[2], dm[3])
            return
    if not CAPITAL_FIRST and capital_hire(m, idx):
        return
    if STRIKE and not capped(m, idx) and not _switch_boom(idx):
        sp = strike_plan(m, idx)
        if sp:
            t, line, x, plan = sp
            STRIKES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, t, line, x, plan))
            if plan == "save":
                gold, rate = m.r16(f + M.F_GOLD), m.r16(M.GOLD_MEN_HIRE_RATE) or 50
                war_gold = fought_need(m, t, idx)       # War costs a gold per man sent: keep it
                if STRIKE_HARVEST and m.season in (0, 1) and gold_income(m, idx, reset=False) >= war_gold:
                    war_gold = 0                        # the Fall harvest pays it before the first War season
                budget = min(gold - war_gold, gold * STRIKE_SHARE // 100)
                if (m.r16(f + M.F_MEN) < line and budget * 10 // rate >= 1
                        and m.r16(f + M.F_MORALE) >= MORALE_FLOOR
                        and policy._hire_up_to(m, idx, line, budget)):
                    HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "strike", t))
                    return
                # no banking (Chris, 2026-11-16): gold that cannot hire this season develops instead.
                # Banking deadlocked: the plan called a strike ready that best_attack never approved,
                # and the fief sat 30-55 seasons on its gold (#61: 107-123 unified against 155).
    if (GATE_HIRE and not capped(m, idx) and m.r16(f + M.F_GOLD) > 20
            and m.r16(f + M.F_MORALE) >= MORALE_FLOOR and m.r16(f + M.F_MEN) < own_need(m, idx)):
        # #59: under its gate line and not topped: hire toward the line with at most ARMY_SHARE of
        # the gold, and keep developing otherwise (between "topped" and "as soon as possible").
        if policy._hire_up_to(m, idx, own_need(m, idx), m.r16(f + M.F_GOLD) * ARMY_SHARE // 100):
            HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, "gate"))
            return
    if capped(m, idx) and m.r16(f + M.F_MEN) < m.r16(f + M.F_HEADER) and m.r16(f + M.F_GOLD) > 20:
        gold = m.r16(f + M.F_GOLD)
        if fief_state(m, idx) == SAFE or not reaction.threats(m, idx):
            # Recruits arrive with low morale and dilute the army's: hired season after season, a
            # capital's morale ran 77 -> 31 and the revolt took it (15 of 20 Oda empires died that
            # way, 79 of 100 strong starts). Under the floor, the gold goes to the men instead.
            # (#71, reaction.EMPTY_MORALE) with no men there is no army to dilute and the Give is refused:
            # an empty topped-out fief hires instead
            if m.r16(f + M.F_MORALE) < MORALE_FLOOR and not (reaction.EMPTY_MORALE and not m.r16(f + M.F_MEN)):
                policy.give_men(m, idx, gold * ARMY_SHARE // 100, gold=True)
                return
            HIRES.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, gold * ARMY_SHARE // 100))
            policy.hire_men(m, idx, gold * ARMY_SHARE // 100)
            return
    if LOGI and logistics(m, idx):
        return
    (BASE or reaction.reader_policy)(m, idx, rng)


BASE = None                             # the season's policy when the expander has nothing to do
CONQ = []                               # every real attack: (year, season, src, tgt, men, won, prize state, held after)
                                        # (default the reader; a weak start passes its tuned opening)
HIRES = []
ASSIGNS = []
PLAN_LOG = []
DEPOTS = True
DEPOT_LOG = []


def reaction_cliff():
    from . import policy
    return policy.CLIFF


LOG = []
