"""The runner's two habits beside a guard (strike.SLIP, strike.WEAK) at the preset's real attacks: the same boards and dice with each (#170).
slip_lab.py run IN.pkl[,IN2.pkl](mix_lab save) OUT.jsonl DICE [EVERY [SIZE%]] | report OUT.jsonl. SIZE: that share of the men the preset sent (100).
The army fights with the mix the preset would Assign (split_ready)."""
import json, pickle, random, statistics as st, sys, time, zlib
from multiprocessing import Pool
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parents[i]) for i in (2, 0)]
import mix_lab as L
from na1sim import dicerace, expand as X, memmap as M, forecast, strike, deaths as Dz
ARMS = dict(base=(0, 0), slip=(1, 0), slip2=(2, 0), weak=(0, 1), both=(1, 1), both2=(2, 1))
G = L.G


def _fight(a):
    n, dice, (blob, q, z), size = a
    m = pickle.loads(blob)
    m.season = q
    S, mv = z["S"], z["mv"]
    T = mv[0]
    mv = (T, max(20, mv[1] * size // 100), max(1, mv[2] * size // 100), *mv[3:])
    if not X.split_ready(m, S, T):
        L.mix(m, S, X.desired_split(m, S, T))
    row = dict(z, mv=mv, id=n, mix=L.mix(m, S), dm=G(m, T, M.F_MEN), R={})
    for nm, (s, w) in ARMS.items():
        strike.SLIP, strike.WEAK = s, bool(w)
        won = left = 0
        for d in range(dice):
            with forecast.held(m):
                b = zlib.crc32(repr((n, d)).encode())
                m.rng.seed(b)
                if X.player_war(m, S, *mv, rng=random.Random(b + 1)):
                    won += 1
                    left += G(m, T, M.F_MEN)
        row["R"][nm] = [won / dice, left / dice / max(1, mv[1])]
    strike.SLIP, strike.WEAK = 0, False
    return row


def fight(a):
    got = []
    o, Dz.play = Dz.play, lambda *_, **__: got.append(_fight(a)) or dict(fatal=None)
    try:
        z = a[2][2]
        dicerace.run(("P", L.FL % z["sk"], 0, z["f"], z["s"]))
    finally:
        Dz.play = o
    return got[0]


def report(fn):
    R = [json.loads(x) for x in open(fn)]

    def line(nm, Q):
        if len(Q) < 8:
            return
        print(f"  {nm} ({len(Q)} attacks)")
        for a in ARMS:
            d = [r["R"][a][0] - r["R"]["base"][0] for r in Q]
            e = [r["R"][a][1] - r["R"]["base"][1] for r in Q]
            z = lambda v: st.mean(v) / (st.stdev(v) / len(v) ** .5) if any(v) else 0
            print(f"    {a:6} won {st.mean(r['R'][a][0] for r in Q):.3f} ({st.mean(d):+.3f}, z {z(d):+.1f})   men left a man sent {st.mean(r['R'][a][1] for r in Q):.3f} ({st.mean(e):+.3f}, z {z(e):+.1f})")
    for k in sorted({r["sk"] for r in R}):
        line(f"skill {k}", [r for r in R if r["sk"] == k])
    line("massed army", [r for r in R if max(r["mix"]) >= 85])
    line("even army", [r for r in R if max(r["mix"]) < 85])
    line("under 2x his men", [r for r in R if r["mv"][1] < 2 * r["dm"]])


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "run":
        B = [x for f in sys.argv[2].split(",") for x in pickle.load(open(f, "rb"))]
        ev = int(sys.argv[5]) if len(sys.argv) > 5 else 1
        size = int(sys.argv[6]) if len(sys.argv) > 6 else 100
        with Pool(17) as pool, open(sys.argv[3], "w") as o:
            for r in pool.imap_unordered(fight, [(i, int(sys.argv[4]), x, size) for i, x in enumerate(B) if i % ev == 0], chunksize=4):
                o.write(json.dumps(r) + "\n")
        report(sys.argv[3])
    else:
        report(sys.argv[2])
    print(round(time.time() - t0), "s")
