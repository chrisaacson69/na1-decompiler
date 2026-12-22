import random, sys, collections as co
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from concurrent.futures import ProcessPoolExecutor
from na1sim import expand as X, memmap as M, setup, vmprims as P
PAIRS = ((12, 10), (16, 8), (14, 9), (16, 7), (10, 13), (4, 3), (8, 10), (12, 11))
def one(job):
    skill, src, tgt, ratio, seed, split, led = job
    X.HIDE = True; X.SPLIT_MODE = None
    m = setup.build_board(skill=skill, seed=seed, player_fief=src)
    f, t = m.fief(src), m.fief(tgt); dmen = m.r16(t + M.F_MEN); men = max(2, int(dmen * ratio))
    m.w16(f + M.F_HEADER, max(m.r16(f + M.F_HEADER), men + 10)); m.w16(f + M.F_MEN, men); m.w16(f + M.F_GOLD, men + 50); m.w16(f + M.F_RICE, men * 2)
    sp = [3, 95, 2, 0, 0] if split == "run" else X.desired_split(m, src, tgt)
    if not P.assign_reachable(m, src, sp):
        return None
    P.commit_arms_record(m, src, sp, 0)
    own = m.fief_owner(src)
    w = X.player_war(m, src, tgt, men, men * 2, led=led, rng=random.Random(seed), fought=True)
    return skill, ratio, split, led, bool(w) and m.fief_owner(tgt) == own, sp
if __name__ == "__main__":
    jobs = [(s, a, b, r, k, sp, l) for s in (4, 5) for r in (2.0, 3.0) for a, b in PAIRS for k in range(5000, 5020) for sp in ("run", "doctrine") for l in (True, False)]
    with ProcessPoolExecutor(18) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    a = co.defaultdict(lambda: [0, 0]); sps = co.Counter()
    for s, r, sp, l, w, spl in res:
        a[(s, r, sp, l)][0] += 1; a[(s, r, sp, l)][1] += w
        if sp == "doctrine": sps[tuple(spl)] += 1
    print("doctrine splits used:", sps.most_common(3))
    print("skill ratio  split      led       unled")
    for s in (4, 5):
        for r in (2.0, 3.0):
            for sp in ("run", "doctrine"):
                L, U = a[(s, r, sp, True)], a[(s, r, sp, False)]
                print(f"{s:5} {r:5.1f}  {sp:9} {100*L[1]/max(1,L[0]):6.1f}%  {100*U[1]/max(1,U[0]):6.1f}%   (n {L[0]})")
