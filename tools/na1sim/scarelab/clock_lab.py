"""The runner's Winter 1575 defence (video battle 38): the four roaming units dead, the enemy lord alone and stronger, he stops striking,
keeps away and lets the 30 days run out (#170). Our real defences fought as they were and with that rule, on the same dice.
clock_lab.py save OUT.pkl SKILLS SEEDS(first:n) | run IN.pkl OUT.jsonl DICE | report OUT.jsonl"""
import collections as C, json, pickle, random, statistics as st, sys, time, zlib
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, memmap as M, strike as S, tactical as T, game, battles as B, policy
FL = "--recover 1 --skill %d"
o_step = game.step_season


def save(t):
    k, f, s = t
    out, real = [], [False]
    from na1sim import forecast
    o_run, o_held = T.run_tactical_battle, forecast.held
    deep = [0]

    class held:                                     # a forecast's battles are not the game's
        def __init__(self, m): self.c = o_held(m)
        def __enter__(self): deep[0] += 1; return self.c.__enter__()
        def __exit__(self, *a): deep[0] -= 1; return self.c.__exit__(*a)

    def run(m, rng):
        if not deep[0] and m.province_ai_state(m.defending) == M.PLAYER_DIRECT and T.HUMAN is not None:
            out.append((pickle.dumps((m, rng, T.HUMAN, dict(policy.OPENING))), dict(sk=k, f=f, s=s, **B.describe(m))))
        return o_run(m, rng)
    T.run_tactical_battle, forecast.held = run, held
    try:
        dicerace.run(("P", FL % k, 0, f, s))
    finally:
        T.run_tactical_battle, forecast.held = o_run, o_held
    return out


class Clock:
    """Wraps the defence: once the attacker's lord is his only unit, a unit of ours that would come off worse against him does not
    strike; it steps away from him, or stands."""
    def __init__(self, inner):
        self.inner, self.alone, self.used = inner, 0, 0

    def deploy(self, m):
        self.inner.deploy(m)

    def act(self, m, day, slot):
        side = m.cur_combat_side
        es = side ^ 1
        if side == 1 and m.is_unit_present(es, 0) and not any(m.is_unit_present(es, s) for s in range(1, 5)):
            self.alone = self.alone or day
            if ON and T.calc_battle_strength_pct_one_side(m, 0) < 50:
                self.used += 1
                here, lord = S._cell(m, side, slot), S._cell(m, es, 0)
                d = S._distances(m, lord)
                if d.get(here, 99) <= 3:
                    best = max(((d.get(n, -1), n) for n in S.NB[here] if not T.is_any_unit_at_tile(m, *n) and not T.is_map_cell_blocked(m, *n)), default=None)
                    if best and best[0] > d.get(here, 99):
                        return ("move",) + best[1]
                return ("pass",)
        return self.inner.act(m, day, slot)


ON = False


def fight(a):
    global ON
    n, dice, (blob, z) = a
    row = dict(z, id=n, R={}, alone=0, used=0, kept={})
    for arm in (0, 1):
        ON, won, left = bool(arm), 0, 0
        for d in range(dice):
            m, rng, human, op = pickle.loads(blob)
            m.rng.seed(zlib.crc32(repr((n, d)).encode()))
            saved = dict(policy.OPENING)
            policy.OPENING.clear(); policy.OPENING.update(op)
            T.HUMAN = c = Clock(human)
            try:
                T.run_tactical_battle(m, rng)
            finally:
                T.HUMAN = None
                policy.OPENING.clear(); policy.OPENING.update(saved)
            w = B.held(m, z)
            won += w
            left += w * m.r16(m.fief(z["defender"]) + M.F_MEN)
            row["alone"] += bool(c.alone and not arm)
            row["used"] += bool(c.used)
        row["R"][arm], row["kept"][arm] = won / dice, left / dice
    row["alone"] /= dice
    row["used"] /= dice
    return row


def report(fn):
    R = [json.loads(x) for x in open(fn)]

    def line(nm, Q):
        if len(Q) < 5:
            return
        d = [r["R"]["1"] - r["R"]["0"] for r in Q]
        s = st.stdev(d) / len(d) ** .5
        print(f"  {nm:34} {len(Q):4} | held {st.mean(r['R']['0'] for r in Q):.3f} -> {st.mean(r['R']['1'] for r in Q):.3f} ({st.mean(d):+.3f}, z {st.mean(d) / s if s else 0:+.1f}) | garrison after {st.mean(r['kept']['0'] for r in Q):.0f} -> {st.mean(r['kept']['1'] for r in Q):.0f} | lord left alone in {st.mean(r['alone'] for r in Q):.0%}, rule used {st.mean(r['used'] for r in Q):.0%}")
    for k in sorted({r["sk"] for r in R}):
        Q = [r for r in R if r["sk"] == k]
        print(f"skill {k}", dict(C.Counter(r["kind"] for r in Q)))
        I = [r for r in Q if r["kind"] == "invasion"]
        line("invasions", I)
        line("garrison 0.5-1.5x the attacker", [r for r in I if .5 <= r["def_men"] / max(1, r["atk_men"]) <= 1.5])
        line("battles that use the rule", [r for r in I if r["used"]])


if __name__ == "__main__":
    t0, cmd = time.time(), sys.argv[1]
    if cmd == "save":
        a, n = map(int, sys.argv[4].split(":"))
        J = [(int(k), f, s) for k in sys.argv[3].split(",") for f in dicerace.FIEFS for s in range(a, a + n)]
        with Pool(17) as pool:
            X_ = [x for v in pool.imap_unordered(save, J, chunksize=1) for x in v]
        pickle.dump(X_, open(sys.argv[2], "wb"))
        print(len(X_), "defences", C.Counter((z["sk"], z["kind"]) for _, z in X_))
    elif cmd == "run":
        D = pickle.load(open(sys.argv[2], "rb"))
        with Pool(17) as pool, open(sys.argv[3], "w") as o:
            for r in pool.imap_unordered(fight, [(i, int(sys.argv[4]), x) for i, x in enumerate(D)], chunksize=4):
                o.write(json.dumps(r) + "\n")
        report(sys.argv[3])
    else:
        report(sys.argv[2])
    print(round(time.time() - t0), "s")
