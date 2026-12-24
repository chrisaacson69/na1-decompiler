"""Our real defences fought the runner's way (#170): his army is 3/95/2 at home too, and the cavalry goes for the enemy lord, who flees from it.
defend_lab.py run IN.pkl(clock_lab save) OUT.jsonl DICE [ARM,ARM (now first)] | report OUT.jsonl
now: the preset's mix and defence. mix: 3/95/2, the same defence. guard: the preset's mix, moved by scare.Guard after the same setup.
ride: both. led: both, the cavalry striking the lord rather than waiting for him to flee (strike.Charge).
step: the preset's defence, but the commander walks away from the nearest enemy each day (Guard's commander) instead of holding the castle.
even: 4/24/24/24/24 (expand.even_split, the musket row under the arms cap), the preset's defence. step_mix: step with 3/95/2. step_led: that with 3/95/2 and Charge's cavalry."""
import collections as C, json, pickle, statistics as st, sys, time, zlib
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import memmap as M, strike as S, tactical as T, battles as B, policy, scare, expand as X
ARMS = dict(now=(0, None), mix=(1, None), guard=(0, "G"), ride=(1, "G"), led=(1, "C"), step=(0, "S"), step_mix=(1, "S"), step_led=(1, "SC"), even=(2, None))


class Ride:
    def __init__(self, inner, how):
        self.inner, self.how, self.lord = inner, how, scare.Guard()
        self.p = scare.Guard() if how == "G" else S.Charge()

    def deploy(self, m):
        self.inner.deploy(m)
        side = m.cur_combat_side
        up = [s for s in range(1, 5) if m.is_unit_present(side, s)]
        self.p.striker = max(up, key=lambda s: m.r16(m.unit_strength_ptr(side, s)), default=None)

    def act(self, m, day, slot):
        if "S" in self.how:
            return self.lord.act(m, day, slot) if slot == 0 else (self.p if "C" in self.how else self.inner).act(m, day, slot)
        return self.p.act(m, day, slot)


def fight(a):
    n, dice, (blob, z), arms = a
    row = dict(z, id=n, R={}, kept={}, fled={}, out={})
    for arm in arms:
        mx, how = ARMS[arm]
        won = left = 0
        out = C.Counter()
        for d in range(dice):
            m, rng, human, op = pickle.loads(blob)
            base = M.PROVINCE_UNIT_TYPE_PCT + z["defender"] * 5
            row["mix"] = [m.r8(base + i) for i in range(5)] if arm == "now" else row["mix"]
            if mx:
                for i, v in enumerate((3, 95, 2, 0, 0) if mx == 1 else X.even_split(m, z["defender"])):
                    m.w8(base + i, v)
            m.rng.seed(zlib.crc32(repr((n, d)).encode()))
            saved = dict(policy.OPENING)
            policy.OPENING.clear(); policy.OPENING.update(op)
            T.HUMAN = Ride(human, how) if how else human
            try:
                out[str(T.run_tactical_battle(m, rng))] += 1
            finally:
                T.HUMAN = None
                policy.OPENING.clear(); policy.OPENING.update(saved)
            w = B.held(m, z)
            won += w
            left += w * m.r16(m.fief(z["defender"]) + M.F_MEN)
        row["R"][arm], row["kept"][arm], row["out"][arm] = won / dice, left / dice, out
    return row


def report(fn):
    R = [json.loads(x) for x in open(fn)]

    def line(nm, Q):
        if len(Q) < 6:
            return
        print(f"  {nm} ({len(Q)})")
        for a in Q[0]["R"]:
            d = [r["R"][a] - r["R"]["now"] for r in Q]
            s = st.stdev(d) / len(d) ** .5
            print(f"    {a:6} held {st.mean(r['R'][a] for r in Q):.3f} ({st.mean(d):+.3f}, z {st.mean(d) / s if s else 0:+.1f})  garrison after {st.mean(r['kept'][a] for r in Q):.0f}  ends {dict(sum((C.Counter(r['out'][a]) for r in Q), C.Counter()).most_common(4))}")
    for k in sorted({r["sk"] for r in R}):
        I = [r for r in R if r["sk"] == k and r["kind"] == "invasion"]
        q = lambda r: r["def_men"] / max(1, r["atk_men"])
        print(f"skill {k}")
        line("invasions", I)
        for lo, hi in ((0, .5), (.5, .75), (.75, 1), (1, 1.5), (1.5, 99)):
            line(f"garrison {lo}-{hi}x the attacker", [r for r in I if lo <= q(r) < hi])
        line("mix now massed (a unit of 85% or more)", [r for r in I if max(r["mix"]) >= 85])
        for T_ in sorted({r["defender"] for r in I}):
            line(f"fief {T_ + 1}", [r for r in I if r["defender"] == T_])
        line("mix now even", [r for r in I if max(r["mix"]) <= 35])


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "run":
        D = pickle.load(open(sys.argv[2], "rb"))
        with Pool(17) as pool, open(sys.argv[3], "w") as o:
            for r in pool.imap_unordered(fight, [(i, int(sys.argv[4]), x, sys.argv[5].split(",") if len(sys.argv) > 5 else list(ARMS)) for i, x in enumerate(D)], chunksize=4):
                o.write(json.dumps(r) + "\n")
        report(sys.argv[3])
    else:
        report(sys.argv[2])
    print(round(time.time() - t0), "s")
