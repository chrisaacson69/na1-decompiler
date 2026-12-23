"""What stops the scare in the first years: every home turn up to 1564 at one fief, the first gate that fails.
Usage: opening.py SKILL FIEFS(comma, 0-based) SEEDS(first:n) DICE [@scare.ODDS=16 ...]"""
import sys, collections as C
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from multiprocessing import Pool
from na1sim import dicerace, scare, reaction, memmap as M, vmprims as P
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
FLAGS = "--recover 1 @expand.HIRE_EMPTY=1 @expand.SCARE=1 --skill "
SEEN = []
_turn = scare.turn


def look(m, idx):
    from na1sim import expand as X
    if m.province_ai_state(idx) != M.PLAYER_DIRECT or len(X.owned(m, m.fief_owner(idx))) != 1:
        return
    y, f, n = m.r16(M.CURRENT_GAME_YEAR), m.fief(idx), m.r16(M.SCENARIO_FIEF_COUNT)
    if y > 1564:
        return
    gold, rice, ours = m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE), m.r16(f + M.F_MEN)
    cap = [t for t in reaction.enemy_neighbours(m, idx) if m.province_ai_state(t) == 0 and m.is_capital(t)]
    out = [t for t in cap if any(b < n and b != t and m.fief_owner(b) == m.fief_owner(t) and
                                 m.province_ai_state(b) != M.EMPTY for b in m.neighbor_rows.get(t, []))]
    near = [t for t in out if scare.routes().get((idx, t), 99) <= (scare.ODDS_STEPS if scare.ODDS else scare.MAX_STEPS)]
    lim = [(t,) + scare.limits(m, idx, t) for t in near]
    row = list(scare.SPLIT)
    men = min((x for x in (scare.send(c, min(a, ours - 1), row) for _, a, c in lim) if x), default=0)
    ready = scare.split_ready(m, idx)
    fee = 0 if ready else 30
    why = ("no capital next door" if not cap else "his lord has no second fief to flee to" if not out else
           "route too long" if not near else "too few men / scatter limit" if not men else
           "gold short of the men needed" if gold - fee < men else
           "Assign price (gold for every man)" if not ready and gold - fee < ours else
           "season" if ready and m.season not in X.SEASONS else "open")
    # the runner's Winter 1560: sell the rice the march does not need (steps 1 + RICE_DAYS days), today's rate
    from na1sim import policy
    spare = max(0, rice - (1 + scare.RICE_DAYS) * -(-men // 30))
    sale = bool(men and policy.merchant_here(m, idx) and
                gold + spare * m.r16(M.GOLD_RICE_EXCHANGE) // 10 - fee >= men)
    SEEN.append((y, m.season, why, gold, rice, ours, men, ready, sale))


def turn(m, idx, rng):
    look(m, idx)
    return _turn(m, idx, rng)


scare.turn = turn


def one(t):
    SEEN.clear()
    dicerace.run(t)
    return [tuple(x) for x in SEEN]


if __name__ == "__main__":
    skill, fiefs, seeds, dice = sys.argv[1:5]
    FLAGS = FLAGS.replace('--skill', ' '.join(sys.argv[5:]) + ' --skill')
    a, n = map(int, seeds.split(":"))
    jobs = [("X", FLAGS + skill, d, f, s) for d in range(int(dice)) for f in map(int, fiefs.split(","))
            for s in range(a, a + n)]
    with Pool(4) as p:
        G = p.map(one, jobs, chunksize=1)
    T = [x for g in G for x in g]
    print(len(G), "games,", len(T), "home turns at one fief, to 1564")
    for k, v in C.Counter(x[2] for x in T).most_common():
        q = [x for x in T if x[2] == k]
        g = sum(any(x[2] == k for x in h) for h in G)
        print(f"  {v:5} {100*v/len(T):3.0f}%  {k:42} in {g} games")
    need = [x for x in T if x[2] in ("gold short of the men needed", "Assign price (gold for every man)")]
    if need:
        print("  of the gold-blocked, a rice sale would pay for the men in", sum(x[8] for x in need), "of", len(need),
              "turns,", sum(any(x in need and x[8] for x in h) for h in G), "games")
        q = sorted(need, key=lambda x: x[3])
        mid = q[len(q) // 2]
        print("  gold-blocked turns, medians: gold", mid[3], "rice", sorted(x[4] for x in q)[len(q) // 2],
              "men", sorted(x[5] for x in q)[len(q) // 2], "needed", sorted(x[6] for x in q)[len(q) // 2])
