"""evdata OUT.pkl SKILLS SEEDS(first:n) DICE [own|none]: training games for scare_ev. The preset, with every scare of 30%+ odds taken on a coin
flip (and small or large on another), so positions after good and bad gambles are all seen. Each season's start and each strike's
aftermath is kept as scare_ev.features, with how the game went from there: (skill, game, features, won, share of men 10 years on).
`none`: no scare at all, the worth of never gambling. `own`: scare_ev decides instead, by the worth fitted so far, but for one choice in five: so passing is worth what it is worth to the
player who will use it (coin-flip games price it too low: skill 2 from one fief won 83% where passing won 96%)."""
import json, pickle, sys, time, zlib
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, scare_ev as E, memmap as M, game
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
o_step, o_strike = game.step_season, scare.strike
OWN = sys.argv[-1] == "own"
HONEST = dict(ODDS=8, BLIND=1, SELL=1, FROM_SKILL=1, EV=1)


def run(t):
    nm, sk, d, f, s = t
    rows, at, share, deep = [], [0], [], [0]
    coin = lambda *k: zlib.crc32(repr((sk, d, f, s) + k).encode()) % 1000 / 1000

    def step(m, q, rng, pol=None):
        x = E.features(m)
        share.append(x[2] if x else 0)
        if x:
            rows.append((at[0], x))
        r = o_step(m, q, rng, pol)
        at[0] += 1
        return r

    def strike(m, idx, rng, tg, men):
        won = o_strike(m, idx, rng, tg, men)
        if not deep[0]:
            x = E.features(m)
            if x:
                rows.append((at[0], x))
        return won

    def priced(m, idx, got):
        y = m.r16(M.CURRENT_GAME_YEAR)
        deep[0] = 1
        try:
            if sys.argv[-1] == "none":
                return []
            if OWN and coin(m.season, y, idx, "own") > .2:
                return E.choose(m, idx, got)
            by = {}
            for x in got:
                by.setdefault(x[0], []).append(x)
            out = []
            for tg, xs in by.items():
                if coin(tg, y // 2) < .5:
                    x = xs[-1 if coin(tg, y // 2, "big") < .5 else 0]
                    p = scare.odds(m, idx, x[0], x[1])
                    if p >= .3:
                        out.append((-p, x))
            return [x for _, x in sorted(out)]
        finally:
            deep[0] = 0
    game.step_season, scare.strike, scare.priced = step, strike, priced
    try:
        g = dicerace.run((nm, f"--recover 1 --skill {sk}", d, f, s))
    finally:
        game.step_season, scare.strike = o_step, o_strike
    end = next((4 * (y[0] - 1560) + 4 for y in g["yr"] if y[1] == y[2]), None)
    n = len(share)
    later = lambda i: 1.0 if end and i + 40 >= end else share[i + 40] if i + 40 < n else 0.0
    keep = [(sk, t, x, int(g["won"]), later(i)) for i, x in rows if not end or i < end]
    return keep, (sk, g["won"], (g["fatal"] or {}).get("cause"), n)


def init():
    for k, v in HONEST.items():
        setattr(scare, k, v)


if __name__ == "__main__":
    t0 = time.time()
    a, n = map(int, sys.argv[3].split(":"))
    J = [("T", sk, d, f, s) for sk in map(int, sys.argv[2].split(",")) for s in range(a, a + n) for d in range(int(sys.argv[4])) for f in dicerace.FIEFS]
    with Pool(17, init) as p:
        R = list(p.imap_unordered(run, J, chunksize=1))
    pickle.dump([x for r, _ in R for x in r], open(sys.argv[1], "wb"))
    for sk in sorted({g[0] for _, g in R}):
        g = [g for _, g in R if g[0] == sk]
        print("skill", sk, len(g), "games, won", sum(x[1] for x in g), "positions", sum(len(r) for r, h in R if h[0] == sk))
    print(round(time.time() - t0), "s")
