"""Long games: the #48 expand player out to N years, or until it holds every live fief or dies.

The whole-game runner behind #48's unification counts (150 of 340, every start x 20 seeds,
70 years, all battles fought), and the control of #51 and #52 (154 on seeds 3000-3019). It
lived in a session scratchpad until 2026-11-13; a rebuild from `deaths.play`'s defaults (skill 2,
`policy.expand_policy`, the AI's own defence) gave 27 of 340, so the settings below are the
point of this file. Keep them here and change them by flag, not by copy.

  skill 1; policy.OPENING no_retreat, summer_rice_first, line_first, shield_rice=4;
  attacking: expand.expand_policy (Charge when expand.CHARGE); defending:
  strike.Doctrine("control", "contact"); once it holds every live fief, the reader plays on.

From tools/:  py -3.14 -m na1sim.long_game FIEFS SEEDS YEARS [OUT.json] [--first 3000]
  e.g.  py -3.14 -m na1sim.long_game 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16 20 70 long70.json
Yearly rows: (year, held, live, owners, age, exposed, bill, men, harvest per own fief, per AI fief, our share of the
board's harvest %, the largest rival clan's %): the harvest is gold + rice at mean rolls (forecast.harvest_yields).
Rows of 10 (before 2026-12-15) hold the Economic Index per own and per AI fief in slots 8-9 instead.
`--keep-q 0.25` sizes conquests on the battle lab's q-quantile of survivors, not the mean (#61).
`--stage N` (#63): when no fief can strike alone, the whole empire marches its spare men (and Sends the War
gold) toward one striker sized to hold the prize, kept up to N seasons; tally stage = (year, season, event, ...).
`--combine 1` (#62): when no fief can attack alone, the fiefs beside a striker Move it the men they hold
over their own line, before its turn in the season's order, and it attacks with the sum.
Each result also carries a tally (#61): conq = every real attack (year, season, src, tgt, men, won,
the prize's state right after, fiefs held); losses = every owned fief lost (year, season, fief, new owner); combine = every contributing move
(year, season, src, striker, men, target).
`--gate-hire 1` hires to the gate line before the economy tops out (#59).
`--pocket N` plans the shape N conquests out (#60: the goal empire with the fewest men per back-line
fief gained); `--pocket-strict 0` lets a fief take a greedy pick while no goal target is ready;
`--staging 1` stages one campaign at a time, toward the goal when --pocket is on.
`--line 3,0` forces an opening line (Kaga, then Noto: nothing else is attacked until the line is
done or broken), then plays on as configured.
`--strike N` (earliest-X strike hire, 2026-11-16): each season a fief that is not topped prices every
neighbour over N seasons, with the target's men growing at its observed rate, under two plans, save
(hire) or grow (give the gold to the peasants first), and follows whichever invades soonest.
`--hold 0` drops the men for holding the prize. `--tol EARLY,LATE,N` lets a conquered fief be left
HUNTABLE or COMING (the rest stay SAFE) while fewer than N fiefs are held, then LATE.
`--skill N` plays at another difficulty (#57: skill 3). `--ev` is #48's tuned weak-start opening:
while the player holds one fief, the season's policy (expand.BASE) is the ev player (8-season
horizon, growth, marks, riots priced), then the reader; #48 ran Saito with it (13 of 300 unified,
40 years, skill 1).
A game counts as unified when, at a Winter, the player's owner holds every live fief.
#48's 150 was run with the merchant always present; `--merchant 0` reproduces it (the default
rolls him, as the cartridge does: 155 on the same seeds, #53).
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor

from . import deaths as Dz, ev, forecast, policy, reaction, tactical, strike, expand as X, memmap as M

OPENING = dict(no_retreat=1, summer_rice_first=1, line_first=1, shield_rice=4)
# #106: searched first turns by start (hatakeyama.py): Hatakeyama (Noto): Spring hire with all the gold, Summer the
# tax to 55, Fall the harvest's rice to the peasants (#4x: 12.7% -> 30.7% alive at year 3, skill 1)
OPENINGS = {0: ("hire", "tax", "rice>peasants")}
SKILL = 1


def economy(m, me, mine, ai, live):
    """The yearly rows' economy (2026-12-15: the harvest, forecast.harvest_yields, gold + rice at mean rolls; the
    rows carried the Economic Index per fief until then): (per own fief, per AI fief, our share of the board's
    harvest %, the largest rival clan's %)."""
    hv = forecast.harvest_yields(m)
    clan = {}
    for i in live:
        clan[m.fief_owner(i)] = clan.get(m.fief_owner(i), 0) + sum(hv[i])
    board = sum(clan.values()) or 1
    rival = max((v for c, v in clan.items() if c != me), default=0)
    return (round(sum(sum(hv[i]) for i in mine) / max(1, len(mine))), round(sum(sum(hv[i]) for i in ai) / max(1, len(ai))),
            round(100 * clan.get(me, 0) / board, 1), round(100 * rival / board, 1))


def ev_base(m, idx, rng):
    """#48's Saito opening: the ev player while he holds one fief, then the reader."""
    if len(X.owned(m, m.fief_owner(idx))) == 1:
        ev.ev_policy(m, idx, rng)
    else:
        reaction.reader_policy(m, idx, rng)


def one(job):
    """One game. job = (fief, seed, years[, topped, war_at, fought, need, merchant]); the optional
    knobs are expand.TOPPED, WAR_AT, FOUGHT and a flat CHARGE_NEED, as #48 swept them, and
    policy.MERCHANT (Trade only when game.roll_merchant found one, #53)."""
    fief, seed, years = job[:3]
    if len(job) > 3 and job[3] is not None:
        X.TOPPED = job[3]
    if len(job) > 4 and job[4] is not None:
        X.WAR_AT = job[4]
    if len(job) > 5 and job[5] is not None:
        X.FOUGHT = bool(job[5])
    if len(job) > 6 and job[6]:
        X.CHARGE_NEED = {False: job[6], True: job[6]}
    if len(job) > 7 and job[7] is not None:
        policy.MERCHANT = bool(job[7])
    skill = job[8] if len(job) > 8 and job[8] else SKILL
    if len(job) > 9 and job[9]:
        ev.RIOTS = True
        X.BASE = ev_base
    if len(job) > 10 and job[10] is not None:
        X.GATE_HIRE = bool(job[10])
    X.POCKET = bool(len(job) > 11 and job[11])          # set every job: the pool reuses its workers
    if X.POCKET:
        X.POCKET_DEPTH = job[11]
    if len(job) > 12 and job[12] is not None:
        X.POCKET_STRICT = bool(job[12])
    if len(job) > 13 and job[13] is not None:
        X.STAGING = bool(job[13])
    X.LINE = tuple(job[14]) if len(job) > 14 and job[14] else ()
    X.STRIKE = int(job[15]) if len(job) > 15 and job[15] else 0          # set every job: the pool reuses workers
    X.STRIKE_SHARE = job[16] if len(job) > 16 and job[16] else 100
    X.HOLD = not (len(job) > 17 and job[17] == 0)
    X.KEEP_Q = job[19] if len(job) > 19 and job[19] is not None else None
    X.COMBINE = bool(len(job) > 20 and job[20])          # set every job: the pool reuses workers
    X.COMBINE_HOLD = not (len(job) > 20 and job[20] == 2)   # --combine 2: pool to the win line only
    X.CAPITAL_FIRST = bool(len(job) > 22 and job[22])    # set every job: the pool reuses workers
    X.CAPITAL_GUARD = bool(len(job) > 23 and job[23])
    X.SECURE = bool(len(job) > 24 and job[24])
    X.LADDER = bool(len(job) > 25 and job[25])
    X.EMPIRE = bool(len(job) > 26 and job[26])          # set every job: the pool reuses workers
    X.EMPIRE_GROW = not (len(job) > 26 and job[26] == 2)    # --empire 2: no growth lines
    X.EMPIRE_ATTACK = bool(len(job) > 27 and job[27])
    X.EMPIRE_MIRR = bool(len(job) > 28 and job[28])
    X.HOLD_ALL = bool(len(job) > 29 and job[29])          # set every job: the pool reuses workers
    X.EMPIRE_RESCUE = bool(len(job) > 30 and job[30])
    X.EMPIRE_LOSS = bool(len(job) > 31 and job[31])
    X.EMPIRE_HUB = bool(len(job) > 32 and job[32])
    if X.EMPIRE_HUB:
        X.HUB_W = int(job[32])
    reaction.EMPTY_MORALE = bool(len(job) > 33 and job[33])
    X.DONOR_MIRR = bool(len(job) > 34 and job[34])
    X.MIRR_TURNS = bool(len(job) > 35 and job[35])
    X.HIRE_MOVE = bool(len(job) > 36 and job[36])
    X.SAFETY_DONORS = bool(len(job) > 37 and job[37])
    X.LOCAL_GATE = bool(len(job) > 38 and job[38])
    X.ASSIGN_AHEAD = bool(len(job) > 39 and job[39])
    X.ASSIGN_SUMMER = bool(len(job) > 39 and job[39] == 2)
    X.ASSIGN_AT = 100 if len(job) > 39 and job[39] in (2, 3) else 80     # 3 (#131): the full line, any season
    X.COORD = int(job[40]) if len(job) > 40 and job[40] else 0
    X.COORD_MIN = int(job[41]) if len(job) > 41 and job[41] else 0
    X.COORD_MARGIN = int(job[42]) if len(job) > 42 and job[42] else 100
    X.COORD_WALL = bool(len(job) > 43 and job[43])
    X.DUMP = bool(len(job) > 44 and job[44])
    X.WAVES = bool(len(job) > 45 and job[45])
    X.RICE_DAYS = int(job[47]) if len(job) > 47 and job[47] else 0     # #82
    X.RICE_LOGISTICS = int(job[48]) if len(job) > 48 and job[48] else 0  # #83
    X.RICE_LOG.clear()
    X.MORALE_GUARD = int(job[49]) if len(job) > 49 and job[49] else 0   # #85
    X.GUARD_LOG.clear()
    X.LADDER_THREAT_FIRST = int(job[51]) if len(job) > 51 and job[51] else 0   # #87 (2: one fief only)
    X.CLAMP_SPEND = bool(len(job) > 52 and job[52])                          # #88
    X.CLAMP_LOG.clear()
    X.SIEGE = bool(len(job) > 53 and job[53])                                # #89
    X.SIEGE_LOG.clear()
    X.SHIELD_LINE = bool(len(job) > 54 and job[54])                          # #90
    X.CAPITAL_MIN = int(job[55]) if len(job) > 55 and job[55] else 0          # #92
    X.PRIZE_TAX = bool(len(job) > 56 and job[56])                            # #93
    X.RISK = int(job[57]) if len(job) > 57 and job[57] else 0                # #94 (2: the second calibration round)
    X.CAPITAL_NEED = bool(len(job) > 58 and job[58])                         # #95
    X.STRIKER_MORALE = bool(len(job) > 59 and job[59])                       # #95
    X.RECOVER = bool(len(job) > 62 and job[62])                              # #98
    X.RECOVER_LOG.clear()
    X.DEF_ASSIGN = bool(len(job) > 63 and job[63])                           # #100
    X.DEF_LOG.clear()
    X.TAX_MIN_STEP = int(job[64]) if len(job) > 64 and job[64] else 0         # #101
    X.THREAT_COMING = bool(len(job) > 65 and job[65])                        # #102
    X.TAX_JUMP = int(job[66]) if len(job) > 66 and job[66] else 0             # #103
    X.KEEP_EXCL_T = bool(len(job) > 68 and job[68])                          # #107
    X.MARCH_SAFETY = bool(len(job) > 69 and job[69])                         # #110
    X.RICE_SELL = bool(len(job) > 70 and job[70])                            # #111
    X.SELL_LOG.clear()
    X.SECURE_FIRST = bool(len(job) > 71 and job[71])                         # #112
    X.AIM = int(job[72]) if len(job) > 72 and job[72] else 0                  # #113
    X.AIM_MIN = int(job[73]) if len(job) > 73 and job[73] else 0              # #113
    X.FALL_HIRE = bool(len(job) > 74 and job[74])                            # #114
    X.GIFT_RESERVE = bool(len(job) > 75 and job[75])                         # #115
    X.CASCADE = bool(len(job) > 76 and job[76])                              # #116
    X.MIRR_RISK = int(job[77]) if len(job) > 77 and job[77] else 0           # #118: 1 base, +2 attack rival, +4 size hazard
    reaction.SUMMER_AIM = bool(len(job) > 78 and job[78])                    # #124: Summer rice by the AI's own aim
    X.T1_HIRE = bool(len(job) > 79 and job[79])                              # #125/#128: a COMING first turn hires
    X.FALL_MEN_FIRST = bool(len(job) > 80 and job[80])                       # #127/#128: the Fall hire before its rice
    X.FLEE_ON = bool(len(job) > 60 and job[60])
    X.RISK_HIRE_LOG.clear()
    X.CASCADE_LOG.clear()
    from . import policy as _pol
    _pol.GIFT_GUARD = X.gift_reserve if X.GIFT_RESERVE else None
    X._RISK_OK.clear()            # #80: two waves from two fiefs' spare men
    X._HP.clear()                 # #158: HOLD_PRICE's lines, its vetoes, and the honest projection's income cache
    X._HP_SEEN.clear()
    X.HOLD_PRICE_LOG.clear()
    X._HONEST.clear()
    X.WAVE_LOG.clear()            # #79: the held-back commander bribes away spare gold
    X.COORD_LOG.clear()
    X._PLEDGE.clear()
    X._REFILL.clear()             # #131: empty-and-refill's pledges
    X.REFILL_LOG.clear()
    X.STAGE =bool(len(job) > 21 and job[21])            # set every job: the pool reuses workers
    if X.STAGE:
        X.STAGE_MAX = int(job[21])
    tol = job[18] if len(job) > 18 and job[18] else ("SAFE", "SAFE", 0)
    X.TOL_EARLY, X.TOL_LATE, X.TOL_SWITCH = tol[0], tol[1], int(tol[2])
    policy.OPENING.update(OPENING)
    if len(job) > 50 and job[50]:                         # #86: the Summer rice shield's mode
        policy.OPENING["shield_rice"] = int(job[50])
    tactical.HUMAN = strike.Doctrine("control", "contact")
    flee = bool(len(job) > 60 and job[60])                 # #96: the capital's lord may Flee (strike.Fleeing)
    plan = job[46] if len(job) > 46 else None             # #81: the fixed battle plan for the start (plans.py, #44)
    if plan == "default":                                 # #84: promoted: Echigo's plan (strike) is the default;
        plan = "strike" if fief == 1 else None            # Mino's plans measured no help (#81)
    if plan and plan != "none" and fief in (0, 1, 2, 8):
        from . import plans
        if fief == 2:                                     # #104: Musashi's chokepoints (Chris); chokehit: west hitters
            tactical.HUMAN = plans.PlanPlayer(2, plans.MUSASHI_HIT if plan == "chokehit" else plans.MUSASHI,
                                              "chokehit" if plan == "chokehit" else "choke", reinforce=plans.MUSASHI_REINFORCE)
        else:
            cells, stations = {0: (plans.NOTO, None), 1: (plans.ECHIGO, None), 8: (plans.MINO, plans.MINO_GATE)}[fief]
            tactical.HUMAN = plans.PlanPlayer(fief, cells, plan, stations=stations)
    strike.BURN = bool(len(job) > 61 and job[61])          # #96: the losing defence burns its gold
    if flee or strike.BURN:
        tactical.HUMAN = strike.Fleeing(tactical.HUMAN)
    X.LOG.clear()
    X.HIRES.clear()
    X.POCKET_LOG.clear()
    X.STRIKES.clear()
    X.CONQ.clear()
    X.COMBINE_LOG.clear()
    X._COMBINE.clear()
    X.STAGE_LOG.clear()
    X._STAGE.clear()
    X.LADDER_LOG.clear()
    X.EMPIRE_LOG.clear()
    X._EMPIRE.clear()
    X.ROI_LOG.clear()
    X.MIRR_LOG.clear()
    X.R_LOG.clear()
    X._SWITCH.clear()             # #135: the switch point's plans, per fief
    X._GATE.clear()               # #140: the bribe gate's Gives, per fief
    X.GATE_LOG.clear()
    X.SWITCH_LOG.clear()
    X._CAMP.clear()               # #142: the campaign's plans, per fief
    X.CAMP_LOG.clear()
    X.CAMP_MORALE_LOG.clear()
    X.CAMP_YIELD_LOG.clear()
    X._HONEST.clear()
    X.MEN_HIST.clear()
    X._POCKET.clear()
    owner, yearly, t0 = [], [], time.time()

    prev, losses = {}, []

    def pol(m, idx, rng):
        if not owner:
            owner.append(m.fief_owner(fief))
        t = (m.r16(M.CURRENT_GAME_YEAR), m.season)
        now = set(X.owned(m, owner[0]))         # every turn of ours: which of our fiefs changed hands
        for i in prev.get("set", set()) - now:
            losses.append((*t, i, m.fief_owner(i)))
        prev["set"] = now
        if len(yearly) and yearly[-1][1] == yearly[-1][2]:        # holds everything: the reader plays on
            reaction.reader_policy(m, idx, rng)
            return
        X.expand_policy(m, idx, rng)
        if idx == fief and m.season == 3:
            n = m.r16(M.SCENARIO_FIEF_COUNT)
            live = [i for i in range(n) if m.province_ai_state(i) != M.EMPTY]
            age = m.r8(m.fief_daimyo(fief) + M.D_AGE) if m.fief_owner(fief) == owner[0] else None
            bill, exposed, held = X.army_bill(m, owner[0])
            men = sum(m.r16(m.fief(i) + M.F_MEN) for i in X.owned(m, owner[0]))
            mine = X.owned(m, owner[0])
            ai = [i for i in live if m.fief_owner(i) != owner[0]]
            yearly.append((m.r16(M.CURRENT_GAME_YEAR), held, len(live), len({m.fief_owner(i) for i in live}),
                           age, exposed, bill, men) + economy(m, owner[0], mine, ai, live))
    opening = job[67] if len(job) > 67 and job[67] else "default"
    if opening == "default":                              # #106: the searched openings, where a start has one
        opening = OPENINGS.get(fief)
    plan = ("auto",)
    if opening and opening != "none":
        from . import hatakeyama, opening as steps        # register the opening steps (OPENING_ACTIONS): the halves,
        steps._register()                                 # the sized Gives and the safe tax step (na1sim.opening)
        plan = tuple(opening.split(",")) if isinstance(opening, str) else tuple(opening)
    rec = Dz.play(fief, seed, years, plan, tail=pol, skill=skill)
    tally = dict(conq=[list(c) for c in X.CONQ], losses=losses, combine=[list(c) for c in X.COMBINE_LOG],
                 stage=[list(c) for c in X.STAGE_LOG], empire=[list(c) for c in X.EMPIRE_LOG],
                 roi=[list(c) for c in X.ROI_LOG], mirr=[list(c) for c in X.MIRR_LOG],
                 rate=[list(c) for c in X.R_LOG], coord=[list(c) for c in X.COORD_LOG], rice=[list(c) for c in X.RICE_LOG], guard=[list(c) for c in X.GUARD_LOG], clamp=[list(c) for c in X.CLAMP_LOG], recover=[list(c) for c in X.RECOVER_LOG], sell=[list(c) for c in X.SELL_LOG], defassign=[list(c) for c in X.DEF_LOG], siege=[list(c) for c in X.SIEGE_LOG], waves=[list(c) for c in X.WAVE_LOG], refill=[list(c) for c in X.REFILL_LOG])    # per-game events (#61's walk)
    return fief, seed, rec["fatal"], yearly, len(X.LOG), round(time.time() - t0), tally


def unified_year(yearly):
    """The first year the player held every live fief, else None. yearly rows: (year, held, live, ...)."""
    return next((y[0] for y in yearly if y[1] == y[2]), None)


def parser():
    """long_game's arguments (shared with na1sim.trace, so the stepper plays the raced player)."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("fiefs")
    ap.add_argument("seeds", type=int)
    ap.add_argument("years", type=int)
    ap.add_argument("out", nargs="?")
    ap.add_argument("--first", type=int, default=3000)
    ap.add_argument("--topped", type=int)
    ap.add_argument("--war-at", type=int)
    ap.add_argument("--fought", type=int)
    ap.add_argument("--need", type=float, default=0)
    ap.add_argument("--merchant", type=int, help="1: Trade only when the merchant is here (#53)")
    ap.add_argument("--skill", type=int, default=SKILL)
    ap.add_argument("--ev", action="store_true", help="#48's tuned ev opening while holding one fief")
    ap.add_argument("--gate-hire", type=int, help="1: hire to the gate line before topping out (#59)")
    ap.add_argument("--pocket", type=int, default=0, help="N: the pocket planner, N conquests deep (#60)")
    ap.add_argument("--pocket-strict", type=int, help="0: no goal target ready, take the greedy pick")
    ap.add_argument("--line", default="", help="an opening line, e.g. 3,0: take Kaga then Noto, nothing else first (#60)")
    ap.add_argument("--staging", type=int, help="1: one campaign at a time (with --pocket: toward the goal)")
    ap.add_argument("--strike", type=float, default=0, help="Y: strike hire, a soft neighbour within Y years of gold")
    ap.add_argument("--strike-share", type=int, default=100, help="percent of a season's gold into men toward it")
    ap.add_argument("--hold", type=int, default=1, help="0: the strike does not pay for holding the prize")
    ap.add_argument("--tol", default="", help="EARLY,LATE,N: the state a conquered fief may be left in while fewer than N "
                    "fiefs are held, then LATE, e.g. HUNTABLE,SAFE,3 (default SAFE everywhere)")
    ap.add_argument("--keep-q", type=float, help="q: price the survivors at the battle lab's q-quantile (#61)")
    ap.add_argument("--combine", type=int, help="1: several fiefs pool their spare men into one striker, sized to hold the prize; 2: sized to win only (#62)")
    ap.add_argument("--stage", type=int, help="N: the whole empire stages toward one hold-sized strike, dropped after N seasons (#63)")
    ap.add_argument("--capital-first", type=int, help="1: the capital hires to its line before the depots send its gold away (#64)")
    ap.add_argument("--capital-guard", type=int, help="1: the capital keeps a line out to three steps and hires when emptied (#65)")
    ap.add_argument("--secure", type=int, help="1: a fief not SAFE hires toward its own line first (#65)")
    ap.add_argument("--ladder", type=int, help="1: each fief's priority ladder (tax, morale, peasants, men while not SAFE as the rice feeds them) ahead of the depots (#66)")
    ap.add_argument("--empire", type=int, help="1: the empire planner's transfers (ledger, emergency Move, Sends, growth gifts) on top of the ladder; 2: without growth lines (#67)")
    ap.add_argument("--empire-attack", type=int, help="1: the empire's best attack is a ledger line, priced by ROI against the growth lines (#68)")
    ap.add_argument("--mirr", type=int, help="1: the ledger's growth and attack lines priced by MIRR over 8 seasons, r = the best own-gift IRR (#69)")
    ap.add_argument("--hold-all", type=int, help="1: the hold line counts the target's own owner's other fiefs (#70)")
    ap.add_argument("--loss", type=int, help="1: an attack's MIRR weights the losing branch by the battle lab's odds (#71)")
    ap.add_argument("--hub", type=int, help="W: an attack also counts the rise in the AI's army bill, at W%% of the hire rate (#71)")
    ap.add_argument("--coord", type=int, help="1: an attack that leaves a fief past the gate is accepted if unacted fiefs can Move men in this season; 2: also attack the threat (#76)")
    ap.add_argument("--t1-hire", type=int, help="1: on the first turn a fief COMING by the AI's own aim hires with all its gold; the tax waits (#125)")
    ap.add_argument("--fall-men-first", type=int, help="1: the Fall hire hires before buying its rice when that reads SAFE (#127)")
    ap.add_argument("--summer-aim", type=int, help="1: a SAFE fief (the AI's own war choice, look-ahead) gives the Summer rice down to the least that keeps it SAFE, keeping this Fall's upkeep (#124)")
    ap.add_argument("--mirr-risk", type=int, help="1: MIRR prices risk: survival-weighted gifts, and the hire toward the line as an option (#118); +2: the hire's rival includes the best attack line; +4: hazard by empire size")
    ap.add_argument("--cascade", type=int, help="1: a fief aimed at by an enemy yet to move this season, short of its line, is reinforced first (Move if adjacent, else Send gold) (#116)")
    ap.add_argument("--fall-hire", type=int, help="1: in the Fall a flagged fief short of its line hires to it first (#114)")
    ap.add_argument("--gift-reserve", type=int, help="1: a flagged fief's gold gifts keep its line's hire cost (#115)")
    ap.add_argument("--aim-min", type=int, help="N: --aim 3+ only from N fiefs held; the opening keeps the old states (#113)")
    ap.add_argument("--aim", type=int, help="1: COMING only when the neighbour's own war choice (ai_war_aim, $949A without dice) lands here, else SAFE; 2: else HUNTABLE (#113)")
    ap.add_argument("--secure-first", type=int, help="1: an unsafe fief short of its line hires before the ladder's tax rung (#112)")
    ap.add_argument("--rice-sell", type=int, help="1: a topped-out fief outside Summer, a merchant here, sells surplus rice for gold up to its treasury's room (#111)")
    ap.add_argument("--march-safety", type=int, help="1: spare men march toward any unsafe fief up to 4 steps away, not only the striker (#110)")
    ap.add_argument("--keep-excl-t", type=int, help="1: the attack line's keep answers the source's other enemy neighbours, not the target (#107)")
    ap.add_argument("--opening", default="default", help="default: the searched opening where a start has one (Noto: hire,tax,rice>peasants); none; or a comma list of opening steps (#106)")
    ap.add_argument("--tax-jump", type=int, help="N: loyalty N+ takes the tax straight to the cap (#103)")
    ap.add_argument("--threat-coming", type=int, help="1: the opening's threat-first hire also for a COMING fief no one has picked (#102)")
    ap.add_argument("--tax-min-step", type=int, help="N: the ladder's tax rung fires only for a raise of N+ points or to the cap (#101)")
    ap.add_argument("--def-assign", type=int, help="1: a capital not SAFE, its commander under half the army, Assigns 100/0 (#100)")
    ap.add_argument("--recover", type=int, help="1: disaster cliffs: a fief at output 0 Grows first, donors fund its Grow and any fief's coming upkeep (#98)")
    ap.add_argument("--burn", type=int, help="1: a defence holding under half the attacker's men bribes its gold away (#96)")
    ap.add_argument("--flee", type=int, help="1: a losing capital's lord burns the gold and Flees to an owned neighbour ($AAA7, #96)")
    ap.add_argument("--striker-morale", type=int, help="1: a striker short of its line and under the morale floor gives to its men first (#95)")
    ap.add_argument("--capital-need", type=int, help="1: a lone capital's line carries the capital floor its first conquest triggers (#95)")
    ap.add_argument("--risk", type=int, help="1: attacks priced by outcome (battle, prize kept by its state, source), the prize at its true tax; a priced attack may leave the prize COMING (#94)")
    ap.add_argument("--prize-tax", type=int, help="1: price a conquest's income at the tax the ladder sets (55), not the conquest's 30 (#93)")
    ap.add_argument("--capital-min", type=int, help="N: a capital keeps and hires to at least N men (#92)")
    ap.add_argument("--shield-line", type=int, help="1: an attack's source keeps rice to its enemies' share line, not to all its men (#90)")
    ap.add_argument("--siege", type=int, help="1: a rich fief waves its men over its keep at a target past the header wall every war season (#89)")
    ap.add_argument("--clamp-spend", type=int, help="1: on its Summer turn a fief spends the gold/rice the Fall harvest would clamp at the header (#88)")
    ap.add_argument("--threat-first", type=int, help="1: a threatened fief short of its men line hires before the ladder's tax rung (#87)")
    ap.add_argument("--shield", type=int, help="N: the Summer rice shield mode (reaction.economy; default 4; 5: a border fief keeps rice >= men unless every enemy neighbour has moved, #86)")
    ap.add_argument("--morale-guard", type=int, help="N: a capital with more than 2 men and morale under N gives to its men first (#85; revolts roll under 45)")
    ap.add_argument("--rice-logistics", type=int, help="1: Summer rice spare by Chris's rule, and rice rides with gold to the attack line (#83)")
    ap.add_argument("--rice-days", type=int, default=10, help="N: an attack must carry N days of battle ration (#82; default 10 since #84, 0: off)")
    ap.add_argument("--plan", default="default", help="strike|hold|run|gate|none: the start fief's fixed defence plan (Echigo 1, Mino 8; plans.py, #44). Default (#84): strike at Echigo, none elsewhere")
    ap.add_argument("--preset", help="best: the best measured player's flags (#84: #80's set; #86: + --morale-guard 50 --shield 6; #87: + --threat-first 2; #88: + --clamp-spend 1; #90: + --shield-line 1; #92: + --capital-min 150; #94: + --risk 2; #95: + --striker-morale 1; #99: + --flee 1; #101: + --tax-min-step 5; #113: + --aim 4; --rice-days 10 and the Echigo plan are defaults), set where not given")
    ap.add_argument("--waves", type=int, help="1: a fief with spare men >= 0.5x a target's garrison attacks first and an unacted neighbour of the target finishes it, priced by MIRR from waves_q.json (#80)")
    ap.add_argument("--dump", type=int, help="1: in the fought attack, the held-back commander bribes away the side's gold over its men (#79)")
    ap.add_argument("--coord-wall", type=int, help="1: follow-ups only for a target past the header wall, and the planner prices such targets at the capped line (#76)")
    ap.add_argument("--coord-min", type=int, help="N: follow-ups only for an empire of N+ fiefs (#76)")
    ap.add_argument("--coord-margin", type=int, help="P: the follow-ups must mend the prize at P%% of its forecast men (#76)")
    ap.add_argument("--assign-ahead", type=int, help="1: the attack line's striker reshapes its army for the target on any turn it holds 80%% of its line; 2: only in Summer at the full line (#75); 3: the full line, any season (#131)")
    ap.add_argument("--safety-donors", type=int, help="1: any SAFE fief Sends to the unsafe fiefs' lines first (#74)")
    ap.add_argument("--local-gate", type=int, help="1: an attack leaves the source and the prize as allowed and no other fief worse, instead of needing the whole empire SAFE (#74)")
    ap.add_argument("--mirr-turns", type=int, help="1: the attack's MIRR plays out the striker's hire turns before the strike (#73)")
    ap.add_argument("--hire-move", type=int, help="1: adjacent SAFE donors hire the striker's shortfall and Move it (#73)")
    ap.add_argument("--donor-mirr", type=int, help="1: a SAFE fief still growing Sends to the attack line when its MIRR beats the fief's own-gift IRR (#72)")
    ap.add_argument("--empty-morale", type=int, help="1: the reader does not spend a turn on a Give to an empty army's morale (#71)")
    ap.add_argument("--rescue", type=int, help="1: a SAFE fief first moves men into a non-SAFE neighbour, and sends rice to a fief that would buy it for the upkeep (#70)")
    return ap


def jobs_from(a):
    """The preset applied and the jobs built from parsed arguments."""
    if a.preset == "best":                                # #84: the established rules in one switch
        for k, v in dict(strike=8, capital_first=1, ladder=1, empire=1, empire_attack=1, mirr=1, empty_morale=1,
                         donor_mirr=1, mirr_turns=1, hire_move=1, safety_donors=1, dump=1, waves=1,
                         morale_guard=50, shield=6,              # #86: the morale guard and the Summer rice shield
                         threat_first=2,                         # #87: the threatened one-fief opening hires first
                         clamp_spend=1,                          # #88: spend what the Fall harvest would clamp
                         shield_line=1,                          # #90: the source's rice shield to the share line
                         capital_min=150,                        # #92: the capital keeps and hires to 150 men
                         risk=3,                                 # #94: attacks priced by outcome, measured hazards; #134: round 3
                         striker_morale=1,                       # #95: the striker under the morale floor gives first
                         flee=1,                                 # #99: the capital's lord Flees when outmatched
                         tax_min_step=5,                         # #101: no two-point tax creep
                         aim=4,                                  # #113: the states off the AI's own war choice, look-ahead
                         summer_aim=1, fall_hire=1,              # #124: Summer rice by the AI's aim; the flagged Fall hire
                         t1_hire=1, fall_men_first=1,            # #128: the COMING first turn hires; men before rice
                         recover=1).items():                     # #130: an output-0 fief Grows first, donors fund it
            if getattr(a, k) is None or (k == "strike" and not a.strike):   # a flag given, even 0, is kept
                # (--aim 0 replays #101); --strike defaults to 0, not None
                setattr(a, k, v)
    fiefs = [int(x) for x in a.fiefs.split(",")]
    jobs = [(f, s, a.years, a.topped, a.war_at, a.fought, a.need, a.merchant, a.skill, a.ev, a.gate_hire,
             a.pocket, a.pocket_strict, a.staging,
             [int(x) for x in a.line.split(',') if x], a.strike, a.strike_share,
             a.hold, tuple(a.tol.split(",")) if a.tol else None, a.keep_q, a.combine, a.stage, a.capital_first, a.capital_guard, a.secure, a.ladder, a.empire, a.empire_attack, a.mirr, a.hold_all, a.rescue, a.loss, a.hub, a.empty_morale, a.donor_mirr, a.mirr_turns, a.hire_move, a.safety_donors, a.local_gate, a.assign_ahead, a.coord, a.coord_min, a.coord_margin, a.coord_wall, a.dump, a.waves, a.plan, a.rice_days, a.rice_logistics, a.morale_guard, a.shield, a.threat_first, a.clamp_spend, a.siege, a.shield_line, a.capital_min, a.prize_tax, a.risk, a.capital_need, a.striker_morale, a.flee, a.burn, a.recover, a.def_assign, a.tax_min_step, a.threat_coming, a.tax_jump, a.opening, a.keep_excl_t, a.march_safety, a.rice_sell, a.secure_first, a.aim, a.aim_min, a.fall_hire, a.gift_reserve, a.cascade, a.mirr_risk, a.summer_aim, a.t1_hire, a.fall_men_first)
            for f in fiefs for s in range(a.first, a.first + a.seeds)]
    return jobs


def main():
    a = parser().parse_args()
    jobs = jobs_from(a)
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(one, jobs))
    json.dump(res, open(a.out or f"long_game_{a.years}.json", "w"), default=str)
    for f, s, fatal, yearly, att, secs, *_ in res:
        last = yearly[-1] if yearly else None
        peak = max((y[1] for y in yearly), default=0)
        print(f"f{f:2} s{s} {secs:4}s  fatal {fatal and (fatal['cause'], fatal['year'])}  last {last}"
              f"  peak fiefs {peak}  attacks {att}  unified {unified_year(yearly)}")
    print(f"unified {sum(1 for r in res if unified_year(r[3]))} of {len(res)}")


if __name__ == "__main__":
    main()
