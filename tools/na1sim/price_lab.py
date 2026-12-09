"""price_lab.py - what closing the bribe gate is worth, priced on the battle map (#139, 2026-12-08).

#138: the AI bribe ($A721 -> $9E73) opens when the defender's gold > its men, its men <= half ours, our morale <= 100 x
skill and rng(skill + 1) != 0; open at a battle's start, our attacks win 41-50% where shut they win 85-90%. Chris: *there
is a price where morale beats men ... formation is also a defense ... buy men in Fall so you attack in Winter: better
odds, and the gold is likely gone.* This replays raced games (dicerace.run, the same player, board and dice; every game
is checked against its race row) and, at every live attack of ours that meets an open gate (and a quarter of those that
do not, as the control), fights that same battle N times on the battle map (expand.player_war with fresh dice; inside
forecast.held, the expander's caches restored, so the real game goes on unchanged) five ways:
  played   as it was played
  men      the morale's price (below) spent on men instead: hired into the fief and sent
  morale   our morale set past 100 x skill (the gate shut), at the price of two Gives (develop_morale: amount x (6 - skill)
           / sqrt((men + morale) / 2 + amount), concave; gold or rice)
  arms     the price spent on arms at the year's rate (effect_buy_arms $A113: ceil(rate x N / 10) gold, arms + N /
           max(1, (arms + men) x 5 // cap)), as if a merchant came in the turns before (#139, Chris: *I think we
           have something similar with arms; I am having a hard time thinking in 4 dimensions, let alone 5*)
  train    the morale's two turns spent training instead (effect_train), no gold
  spread   the spread split (4 and the rest even, the musket row under its arms cap) where the army went heavy (1/99)
  winter   Chris's wait: this turn hires with the gold over the War's, the season passes (the AI recruits in expectation,
           spending its gold: forecast.step), and the bigger army attacks the next season (from Fall or Winter only)
Logged per attack: the skill, the season, the men sent and the defender's, the gold, our morale, the split, the gate, the
price, and per way: wins of N, the men kept in the prize on a win, our fief's men after.
From tools/:
  py -3.14 -m na1sim.price_lab OUT.json --race ../traces/refill/base134.jsonl [--n 120] [--dice 40] [--arm base]
  py -3.14 -m na1sim.price_lab OUT.json --report
"""
import argparse
import collections as co
import contextlib
import json
import math
import random
import statistics as st
from concurrent.futures import ProcessPoolExecutor

L = {"on": False, "depth": 0, "log": [], "dice": 40, "control": 0.25}


def morale_price(men, morale, goal, skill, gives=2):
    """The least total (gold or rice) that lifts morale to goal in `gives` equal Gives, by develop_morale."""
    if morale >= goal:
        return 0
    lo, hi = 1, 30000
    while lo < hi:
        mid = (lo + hi) // 2
        mo = morale
        for _ in range(gives):
            mo += max(1, int(mid * (6 - skill) / math.sqrt((men + mo) // 2 + mid)))
        lo, hi = (lo, mid) if mo >= goal else (mid + 1, hi)
    return lo * gives


def _split(m, idx):
    from . import memmap as M
    base = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
    return [m.r8(base + i) for i in range(5)]


def _spread(m, idx):
    from . import memmap as M
    cur = _split(m, idx)
    total = sum(cur)
    cap2 = max(cur[2], m.r16(m.fief(idx) + M.F_ARMS) // 50 + 20)
    r2 = min(cap2, (total - 4) // 4)
    rest = total - 4 - r2
    return [4, rest - 2 * (rest // 3), r2, rest // 3, rest // 3]


def _fight(m, idx, tgt, men, rice, seed, prep=None):
    """One battle on the map inside held. -> (won, men kept in the prize on a win, our fief's men after)."""
    from . import expand as X, memmap as M

    def go():
        m.rng = random.Random(seed * 7919 + 13)
        n = men
        if prep:
            n = prep(m)
        won = X.player_war(m, idx, tgt, n, max(rice, X.rice_for(n)), rng=random.Random(seed), fought=True)
        return (bool(won), m.r16(m.fief(tgt) + M.F_MEN) if won else 0, m.r16(m.fief(idx) + M.F_MEN))
    keep = m.rng
    try:
        return X._sealed(m, go)
    finally:
        m.rng = keep


def lab(m, idx, tgt, men, rice):
    from . import expand as X, memmap as M, forecast, policy
    f, ft = m.fief(idx), m.fief(tgt)
    skill, season = m.skill, m.season
    dmen, dgold = m.r16(ft + M.F_MEN), m.r16(ft + M.F_GOLD)
    morale, gold, our_men, hdr = (m.r16(f + o) for o in (M.F_MORALE, M.F_GOLD, M.F_MEN, M.F_HEADER))
    gate = dgold > dmen and dmen * 2 <= men and morale <= 100 * skill
    if not gate and random.Random(hash((idx, tgt, m.r16(M.CURRENT_GAME_YEAR), season))).random() > L["control"]:
        return None
    rate = (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    price = morale_price(our_men, morale, 100 * skill + 1, skill)
    split = _split(m, idx)
    heavy = max(split) >= 90

    def p_men(mm):
        extra = int(min(price / rate, hdr - mm.r16(f + M.F_MEN)))
        mm.w16(f + M.F_MEN, mm.r16(f + M.F_MEN) + max(0, extra))
        mm.w16(f + M.F_GOLD, max(mm.r16(f + M.F_GOLD), men + extra + 1))
        return men + max(0, extra)

    def p_morale(mm):
        mm.w16(f + M.F_MORALE, max(mm.r16(f + M.F_MORALE), 100 * skill + 1))
        return men

    def p_spread(mm):
        base = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
        for i, v in enumerate(_spread(mm, idx)):
            mm.w8(base + i, v)
        return men

    def p_arms(mm):
        """The price spent on arms at the year's rate (effect_buy_arms $A113: gold -= ceil(rate x N / 10); arms +=
        N / max(1, (arms + men) x 5 // cap), held to the cap), as if a merchant came in the turns before."""
        rate_a = max(1, mm.r16(M.ARMS_BUY_PRICE_RATE))
        cap = mm.r16(f + M.F_HEADER)
        n_units = min(price * 10 // rate_a, max(0, cap - mm.r16(f + M.F_ARMS)))
        div = max(1, (mm.r16(f + M.F_ARMS) + mm.r16(f + M.F_MEN)) * 5 // max(1, cap))
        mm.w16(f + M.F_ARMS, min(cap, mm.r16(f + M.F_ARMS) + n_units // div))
        return men

    def p_train(mm):
        """The morale's turns spent training instead (two Trains: effect_train), no gold."""
        from . import vmprims as P_
        for _ in range(2):
            mm.selected = idx
            P_.driver_train(mm)
        return men

    def p_winter(mm):
        g = mm.r16(f + M.F_GOLD)
        before = mm.r16(f + M.F_MEN)
        # k men cost k x rate, and the War a gold a man more: k <= (gold - men) / (rate + 1)
        policy._hire_up_to(mm, idx, hdr, max(0, int((g - men) * rate / (rate + 1))))
        hired = mm.r16(f + M.F_MEN) - before
        nxt = (season + 1) % 4
        mm.season = nxt
        forecast.step(mm, nxt)                   # the AI recruits in expectation, spending its gold (and the year turns at Spring)
        return min(mm.r16(f + M.F_MEN), men + hired)

    ways = {"played": None, "men": p_men, "morale": p_morale, "arms": p_arms, "train": p_train}
    if heavy:
        ways["spread"] = p_spread
    if season in (2, 3):
        ways["winter"] = p_winter
    res = {}
    for name, prep in ways.items():
        out = [_fight(m, idx, tgt, men, rice, s, prep) for s in range(L["dice"])]
        res[name] = [sum(o[0] for o in out), len(out), round(st.mean(o[1] for o in out if o[0]), 1) if any(o[0] for o in out) else 0,
                     round(st.mean(o[2] for o in out), 1)]
    return dict(y=m.r16(M.CURRENT_GAME_YEAR), s=season, skill=skill, idx=idx, tgt=tgt, men=men, dmen=dmen, dgold=dgold,
                gold=gold, morale=morale, our_men=our_men, split=split, heavy=heavy, gate=gate, price=price,
                rate=rate, arms=m.r16(f + M.F_ARMS), darms=m.r16(ft + M.F_ARMS), arate=m.r16(M.ARMS_BUY_PRICE_RATE),
                skill_ours=m.r16(f + M.F_SKILL), skill_theirs=m.r16(ft + M.F_SKILL), ways=res)


def _install():
    if L["on"]:
        return
    L["on"] = True
    from . import expand as X, forecast, memmap as M
    o_held = forecast.held

    @contextlib.contextmanager
    def held(m):
        L["depth"] += 1
        try:
            with o_held(m) as x:
                yield x
        finally:
            L["depth"] -= 1
    forecast.held = held
    o_pw = X.player_war

    def player_war(m, idx, tgt, men, rice, led=False, rng=None, fought=None):
        if not L["depth"] and rng is not None and m.province_ai_state(idx) == M.PLAYER_DIRECT:
            rec = lab(m, idx, tgt, max(1, min(men, X.war_cap(m, idx))), rice)
            if rec:
                L["log"].append(rec)
                out = o_pw(m, idx, tgt, men, rice, led, rng, fought)
                rec["real"] = bool(out)
                return out
        return o_pw(m, idx, tgt, men, rice, led, rng, fought)
    X.player_war = player_war


def play(job):
    from . import dicerace
    _install()
    L["log"] = []
    f, s, d, flags, dice = job
    L["dice"] = dice
    g = dicerace.run(("price", flags, d, f, s))
    return dict(f=f, s=s, d=d, won=g["won"], yr=g["yr"], attacks=L["log"])


def run(out, race, n, dice, arm, workers):
    rows = [json.loads(x) for x in open(race)]
    rows = [r for r in rows if r.get("arm", "base") == arm]
    pick = random.Random(17).sample(rows, min(n, len(rows)))
    with ProcessPoolExecutor(workers) as ex:
        games = list(ex.map(play, [(r["f"], r["s"], r["d"], r.get("flags") or "--recover 1", dice) for r in pick]))
    by = {(r["f"], r["s"], r["d"]): r for r in pick}
    ok = sum(json.dumps(g["yr"]) == json.dumps(by[g["f"], g["s"], g["d"]]["yr"]) for g in games)
    print(ok, "of", len(games), "games identical to their race rows")
    json.dump(dict(games=games), open(out, "w"), separators=(",", ":"))


def report(D):
    A = [a for g in D["games"] for a in g["attacks"]]
    for skill in sorted({a["skill"] for a in A}):
        for gate in (True, False):
            B = [a for a in A if a["skill"] == skill and a["gate"] == gate]
            if not B:
                continue
            print(f"\nskill {skill}, gate {'open' if gate else 'shut'}: {len(B)} attacks (the real battle won {sum(a.get('real', 0) for a in B)});"
                  f" median men sent {st.median(a['men'] for a in B):.0f} against {st.median(a['dmen'] for a in B):.0f},"
                  f" the defender's gold {st.median(a['dgold'] for a in B):.0f}, our morale {st.median(a['morale'] for a in B):.0f},"
                  f" the morale's price {st.median(a['price'] for a in B):.0f} (= {st.median(a['price'] / a['rate'] for a in B):.0f} men)")
            for way in ("played", "men", "morale", "arms", "train", "spread", "winter"):
                C = [a for a in B if way in a["ways"]]
                if not C:
                    continue
                w = sum(a["ways"][way][0] for a in C) / sum(a["ways"][way][1] for a in C)
                p = sum(a["ways"]["played"][0] for a in C) / sum(a["ways"]["played"][1] for a in C)
                kept = st.mean(a["ways"][way][2] for a in C)
                kp = st.mean(a["ways"]["played"][2] for a in C)
                print(f"  {way:7} ({len(C):4} attacks): won {w:.2f} (played {p:.2f} on these), kept in the prize {kept:6.1f} (played {kp:6.1f})")
            if gate:
                for lo, hi in ((0, 200), (200, 500), (500, 99999)):
                    C = [a for a in B if lo <= a["men"] < hi]
                    if len(C) >= 5:
                        cells = []
                        for way in ("played", "men", "morale", "arms", "train", "winter"):
                            D_ = [a for a in C if way in a["ways"]]
                            if D_:
                                cells.append(f"{way} {sum(a['ways'][way][0] for a in D_) / sum(a['ways'][way][1] for a in D_):.2f}")
                        print(f"    sent {lo}-{hi} ({len(C)}): " + ', '.join(cells))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--race")
    ap.add_argument("--arm", default="base")
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--dice", type=int, default=40)
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if not a.report:
        run(a.out, a.race, a.n, a.dice, a.arm, a.workers)
    report(json.load(open(a.out)))


if __name__ == "__main__":
    main()
