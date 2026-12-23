"""Which condition stops the scare, and how often (Chris, 2026-12-22). The preset is played without it; at each season's
start every pair (ours, enemy neighbour) goes through scare_map.
funnel.py OUT.jsonl SKILLS FIRST:N        one row a season: [skill, fief, seed, year, season, fiefs held, the pairs' `at`s,
                                          and for a pair's first pass of the huddle test in a game, its priced row]
funnel.py --report OUT.jsonl"""
import collections as C, json, sys, time
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, scare_map, expand as X, memmap as M, game

LAST = 1590
o_step = game.step_season


class Stop(BaseException):
    pass


def one(t):
    sk, f, s = t
    out, seen, me = [], set(), []

    def step(m, q, rng, pol=None):
        y = m.r16(M.CURRENT_GAME_YEAR)
        me[:] = me or [m.fief_owner(f)]
        mine = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) == M.PLAYER_DIRECT]
        if y > LAST or not mine:
            raise Stop
        m.season = q
        rows = scare_map.read(m, m.fief_owner(mine[0]))
        new = [x for x in rows if x["at"] in ("men", "gold", "open") and (x["S"], x["T"], x["at"]) not in seen]
        priced = []
        if new:
            seen.update((x["S"], x["T"], x["at"]) for x in new)
            want = {(x["S"], x["T"]) for x in new}
            split = lambda t: [m.r8(M.PROVINCE_UNIT_TYPE_PCT + t * 5 + j) for j in range(5)]
            real = lambda x: [sum(w for _, w in scare.fights(m, x["S"], x["T"], z["men"], 16)) / 16 for z in x["sizes"]]
            priced = [dict(x, lead=split(x["T"])[0] / max(1, sum(split(x["T"]))), real=real(x) if x["at"] == "open" else None) for x in scare_map.read(m, m.fief_owner(mine[0]), 16) if (x["S"], x["T"]) in want]
        out.append([sk, f, s, y, q, len(mine), [[x["S"], x["T"], x["at"], x["steps"]] for x in rows], priced])
        return o_step(m, q, rng, pol)
    game.step_season = step
    try:
        dicerace.run(("p", f"--recover 1 --skill {sk} @expand.SCARE=0", 0, f, s))
    except Stop:
        pass
    finally:
        game.step_season = o_step
    return out


if __name__ == "__main__" and sys.argv[1] != "--report":
    t0 = time.time()
    a, n = map(int, sys.argv[3].split(":"))
    J = [(sk, f, s) for sk in map(int, sys.argv[2].split(",")) for f in dicerace.FIEFS for s in range(a, a + n)]
    with Pool(17) as pool, open(sys.argv[1], "w") as o:
        for g in pool.imap_unordered(one, J, chunksize=1):
            o.writelines(json.dumps(r) + "\n" for r in g)
    print(len(J), "games", round(time.time() - t0), "s")
elif __name__ == "__main__":
    med = lambda v: sorted(v)[len(v) // 2] if v else None
    R = [json.loads(l) for l in open(sys.argv[2])]
    O = {g: i for i, g in enumerate(scare_map.GATES)}
    for lo, hi in ((1, 1), (2, 3), (4, 17)):
        print(f"\nholding {lo}-{hi}: the furthest any pair gets, share of seasons | games ever open")
        for sk in sorted({r[0] for r in R}):
            Q = [r for r in R if r[0] == sk and lo <= r[5] <= hi and r[6]]
            if not Q:
                continue
            c = C.Counter(max((x[2] for x in r[6]), key=O.get) for r in Q)
            g = {(r[1], r[2]) for r in Q}
            op = {(r[1], r[2]) for r in Q if any(x[2] == "open" for x in r[6])}
            print(sk, len(Q), "seasons", {k: f"{c[k] / len(Q):.0%}" for k in scare_map.GATES}, f"| {len(op)}/{len(g)}")
    print("\npriced pairs (first time at that state): medians")
    for sk in sorted({r[0] for r in R}):
        for b in ("1", "2-3", "4-6"):
            P = [x for r in R if r[0] == sk for x in r[7] if x["at"] == "open"
                 and x["steps"] in {"1": (0, 1), "2-3": (2, 3), "4-6": (4, 5, 6)}[b]]
            if len(P) < 5:
                continue
            two = [x for x in P if len(x["sizes"]) > 1 and x["heavy"]]
            both = [x for x in P if x["mirr"] is not None and x["imirr"] is not None]
            avg = lambda i, key: f"{sum(x['sizes'][i][key] for x in two) / max(1, len(two)):.0%}"
            q = lambda key: med([x[key] / x["D"] for x in P])
            print(f"skill {sk} {b:3} steps n={len(P):4} x his garrison: least {q('least'):.2f} need {q('need'):.2f} most {q('most'):.2f} invade {q('inv'):.2f};"
                  f" invade/scare {med([x['inv'] / x['need'] for x in P]):.1f}; men for an invasion too {sum(x['men'] > x['inv'] for x in P) / len(P):.0%};"
                  f" | both sizes n={len(two)}: usual {avg(0, 'p0')} / {avg(1, 'p0')}, heavy {avg(0, 'ph')} / {avg(1, 'ph')}, weighed {avg(0, 'p')} / {avg(1, 'p')}"
                  f" | best size p {sum(x['p'] for x in P) / len(P):.0%} MIRR {med([x['mirr'] for x in both]):.3f} invade {med([x['imirr'] for x in both]):.3f},"
                  f" better {sum(x['mirr'] > x['imirr'] for x in both) / len(both):.0%}, over r {sum(x['mirr'] is not None and x['mirr'] > x['r'] for x in P) / len(P):.0%}")
    print("\nhis commander's real share: 45%+ of the army, against scare.heavy's guess, and p0")
    for a, b in ((1560, 1564), (1565, 1569), (1570, 1574), (1575, 1579), (1580, 1590)):
        P = [x for r in R if a <= r[3] <= b for x in r[7]]
        if P:
            print(f"{a}-{b} n={len(P):4} real {sum(x['lead'] >= .45 for x in P) / len(P):.0%} guess {sum(x['heavy'] for x in P) / len(P):.0%}")
    print("\nagainst his REAL split (open, both sizes on offer), the predicted p / what came: need, then the most that scatters him")
    for sk in sorted({r[0] for r in R}):
        for lab, a, b in (("1", 0, 1), ("2-3", 2, 3)):
            P = [x for r in R if r[0] == sk for x in r[7] if x.get("real") and len(x["real"]) > 1 and a <= x["steps"] <= b]
            if P:
                v = lambda f: f"{sum(map(f, P)) / len(P):.0%}"
                print(f"skill {sk} {lab} steps n={len(P)}: {v(lambda x: x['sizes'][0]['p'])} / {v(lambda x: x['real'][0])}; {v(lambda x: x['sizes'][1]['p'])} / {v(lambda x: x['real'][1])};"
                      f" men net per try, x his garrison {sum(q * x['D'] - (1 - q) * z['men'] for x in P for q, z in [(x['real'][0], x['sizes'][0])]) / sum(x['D'] for x in P):+.2f}"
                      f" -> {sum(q * x['D'] - (1 - q) * z['men'] for x in P for q, z in [(x['real'][1], x['sizes'][1])]) / sum(x['D'] for x in P):+.2f};"
                      f" left at home {med([x['men'] - x['sizes'][0]['men'] for x in P])} -> {med([x['men'] - x['sizes'][1]['men'] for x in P])}")
    print("\none try, men gained or lost as a share of his garrison (1 step, open)")
    for sk in sorted({r[0] for r in R}):
        P = [x for r in R if r[0] == sk for x in r[7] if x["at"] == "open" and x["steps"] <= 1 and x["ikept"] is not None and x["ipw"] is not None]
        if P:
            n, net = len(P), lambda p, x: (p * x["D"] - (1 - p) * x["send"]) / x["D"]
            print(f"skill {sk} n={n}: scare works {sum(x['p'] for x in P) / n:.0%}, {sum(net(x['p'], x) for x in P) / n:+.2f}; invasion {sum(x['ipw'] for x in P) / n:.0%},"
                  f" {sum((x['ipw'] * x['ikept'] - x['isend']) / x['D'] for x in P) / n:+.2f}, sending {med([x['isend'] / x['D'] for x in P]):.1f}x")
