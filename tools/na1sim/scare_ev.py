"""What a position is worth, and a scare priced by it (#161; Chris, 2026-12-22: *this is an ev based play*).

scare.EV = 1: a scare is taken when the boards its battles leave behind (fought on copies, scare.fights) are worth more on average
than the board as it stands. Nothing asks about the skill or the number of fiefs by rule: where passing nearly always wins, a loss is
dear; where it never does, a loss is cheap. An army kept counts, so giving up home for a bigger one can come out ahead.

worth = P(win) + ARMY x (our share of the map's men ten years on, 0 if we are gone). Both are fits on played games (scarelab/evdata,
evfit -> scare_worth.json) over what a player can see. The lord's age and the harvest share come from #156's value table.
"""
import json
import math
import os

from . import memmap as M

ARMY = 0.25                 # the worth of holding the whole map's men in ten years, against 1 for a win
FLOOR = 1                   # 1: passing is worth at least what never gambling is worth (a second fit, on games without the scare);
#                             0: only what it is worth to this player, who will gamble later
MIN = 0.0                   # take a scare only if it gains more than this
HEAVY = (55, 12, 13, 10, 10)    # an AI fief's split once $960C has reinforced it (the mean of 105 seen on saved boards)
FILE = os.path.join(os.path.dirname(__file__), "scare_worth.json")
_W = {}
LOG = []                    # (year, season, src, tgt, men, worth as it stands, gain) per candidate priced
NAMES = ("fiefs", "men", "men_share", "harvest_share", "age", "year", "safe", "bare", "reach", "gold", "clans", "top")


def features(m):
    """The position in numbers a player can read; None once we hold nothing."""
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    live = [i for i in range(n) if m.province_ai_state(i) != M.EMPTY]
    ours = [i for i in live if m.province_ai_state(i) == M.PLAYER_DIRECT]
    if not ours:
        return None
    men = {i: m.r16(m.fief(i) + M.F_MEN) for i in live}
    out = {i: m.r16(m.fief(i) + M.F_OUTPUT) for i in live}
    mine = set(ours)
    tot, safe, bare, reach = sum(men[i] for i in ours), 0.0, 0, 0.0
    for i in ours:
        foes = [men[b] for b in m.neighbor_rows.get(i, []) if b in men and b not in mine]
        if not foes:
            safe += 1
            continue
        r = men[i] / max(1, max(foes))
        safe += min(1.0, r)
        bare += r < 0.5
        reach = max(reach, men[i] / max(1, min(foes)))
    k = len(ours)
    return [math.log(k), math.log(1 + tot), tot / max(1, sum(men.values())), sum(out[i] for i in ours) / max(1, sum(out.values())),
            m.r8(m.fief_daimyo(ours[0]) + M.D_AGE) / 50, (m.r16(M.CURRENT_GAME_YEAR) - 1560) / 20, safe / k, bare / k, min(4.0, reach) / 2,
            math.log(1 + sum(m.r16(m.fief(i) + M.F_GOLD) for i in ours)) / 5, len({m.fief_owner(i) for i in live}) / 17,
            max(men[i] for i in ours) / max(1, max((men[i] for i in live if i not in mine), default=1))]


def expand(x):
    """1, the numbers, their squares and products."""
    return [1.0] + x + [a * b for i, a in enumerate(x) for b in x[i:]]


def worth(m, fit="", army=True):
    """fit "": to the player who plays by this rule; "p": to one who never takes a scare. army=False: P(win) alone."""
    x = features(m)
    if x is None:
        return 0.0
    if x[10] <= 1 / 17:                                     # one clan left, and it is ours
        return 1.0 + ARMY * army
    if not _W:
        _W.update(json.load(open(FILE)))
    w = _W[str(m.skill) + fit]
    z = [min(max((v - a) / s, -4), 4) for v, a, s in zip(expand(x)[1:], w["mean"], w["sd"])]
    f = lambda c: 1 / (1 + math.exp(-max(-30, min(30, c[0] + sum(p * q for p, q in zip(c[1:], z))))))
    return f(w["win"]) + (ARMY * f(w["army"]) if army else 0)


def choose(m, idx, got):
    """`got` = [(T, men, his commander, his garrison)] with a gain over passing, best first."""
    from . import scare
    now, out = max(worth(m), worth(m, "p")) if FLOOR else worth(m), []
    mean = lambda t, men, k, row=None: sum(worth(c) for c, _ in scare.fights(m, idx, t, men, k, row)) / k
    for x in got:
        t, men = x[:2]
        h = scare.heavy(m, t)
        v = mean(t, men, scare.ODDS)
        if h:
            v = (1 - h) * v + h * mean(t, men, 12 if scare.HEAVY_DRAW else max(2, scare.ODDS // 4), HEAVY)
        LOG.append((m.r16(M.CURRENT_GAME_YEAR), m.season, idx, t, men, round(now, 4), round(v - now, 4)))
        if v - now > MIN:
            out.append((v - now, x))
    return [x for _, x in sorted(out, key=lambda e: -e[0])]
