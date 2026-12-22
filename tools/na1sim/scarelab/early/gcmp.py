import random, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from concurrent.futures import ProcessPoolExecutor
from na1sim import expand as X, memmap as M, setup, vmprims as P, strike as S
import guard
ORIG = S.Charge
PAIRS = ((12, 10), (16, 8), (14, 9), (16, 7), (10, 13), (4, 3), (8, 10), (12, 11))

def one(job):
    skill, src, tgt, ratio, seed, doc = job
    S.Charge = guard.Guard if doc == "guard" else ORIG
    X.HIDE = True
    m = setup.build_board(skill=skill, seed=seed, player_fief=src)
    f, t = m.fief(src), m.fief(tgt); dmen = m.r16(t + M.F_MEN); men = max(2, int(dmen * ratio))
    m.w16(f + M.F_HEADER, max(m.r16(f + M.F_HEADER), men + 10)); m.w16(f + M.F_MEN, men); m.w16(f + M.F_GOLD, men + 50); m.w16(f + M.F_RICE, men * 2)
    P.commit_arms_record(m, src, [3, 95, 2, 0, 0], 0)
    own = m.fief_owner(src)
    w = X.player_war(m, src, tgt, men, men * 2, led=True, rng=random.Random(seed), fought=True)
    w = bool(w) and m.fief_owner(tgt) == own
    return skill, ratio, doc, w, (m.r16(t + M.F_MEN) / men if w else 0)

if __name__ == "__main__":
    jobs = [(s, a, b, r, k, d) for s in (3, 4, 5) for r in (1.0, 1.5, 2.0, 3.0) for a, b in PAIRS for k in range(5000, 5020) for d in ("charge", "guard")]
    with ProcessPoolExecutor(18) as ex:
        res = list(ex.map(one, jobs, chunksize=8))
    import collections as co
    a = co.defaultdict(lambda: [0, 0, 0.0])
    for s, r, d, w, k in res:
        a[(s, r, d)][0] += 1; a[(s, r, d)][1] += w; a[(s, r, d)][2] += k
    print("skill ratio   charge+hide won (kept)   guard won (kept)   [160 battles each, 3/95/2, led]")
    for s in (3, 4, 5):
        for r in (1.0, 1.5, 2.0, 3.0):
            c, g = a[(s, r, "charge")], a[(s, r, "guard")]
            print(f"{s:5} {r:5.1f}   {100*c[1]/c[0]:6.1f}% ({c[2]/max(1,c[1]):.2f})        {100*g[1]/g[0]:6.1f}% ({g[2]/max(1,g[1]):.2f})")
