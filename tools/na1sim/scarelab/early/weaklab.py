"""The speedrun's opening attack, in the battle lab: a WEAK led attack, Assign 3/95/2/0/0, 10 rice.
Why it can work (ROM): ai_advance_units_when_attacker_stronger $9865 clusters the defender round its commander
on the seat ONLY when the attacker out-strengths it; otherwise only the commander takes the seat and the other
units drop on random cells (ai_place_combat_units_random_or_smart $99D2). skill_lab's battles are >= 1.5x.
Arms: run (3/95/2/0/0, led, 10 rice), run_unled, doctrine (expand.desired_split, unled, rice = 2x men).
Usage: py -3.14 weaklab.py --skills 2,3,4,5 --ratios 0.3,0.4,0.5,0.7,1.0 --seeds 30"""
import argparse, collections as co, json, random, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from na1sim import expand as X, memmap as M, setup, vmprims as P, skill_lab as SL

PAIRS = SL.PAIRS + ((12, 10),)          # + Iseshima -> Omi, the run's attack
RUN = [3, 95, 2, 0, 0]


def one(job):
    skill, src, tgt, ratio, seed, arm = job
    X.SPLIT_MODE = None
    m = setup.build_board(skill=skill, seed=seed, player_fief=src)
    f, t = m.fief(src), m.fief(tgt)
    dmen = m.r16(t + M.F_MEN)
    men = max(2, int(dmen * ratio))
    m.w16(f + M.F_HEADER, max(m.r16(f + M.F_HEADER), men + 10))
    m.w16(f + M.F_MEN, men)
    m.w16(f + M.F_GOLD, men + 50)
    m.w16(f + M.F_RICE, men * 2)
    split = RUN if arm.startswith("run") else X.desired_split(m, src, tgt)
    if not P.assign_reachable(m, src, split):
        return skill, src, tgt, ratio, arm, None, 0
    P.commit_arms_record(m, src, split, 0)
    rice = 10 if arm.startswith("run") else men * 2
    owner = m.fief_owner(src)
    won = X.player_war(m, src, tgt, men, rice, led=(arm == "run"), rng=random.Random(seed), fought=True)
    won = bool(won) and m.fief_owner(tgt) == owner
    left = m.r16(t + M.F_MEN) if won else 0
    return skill, src, tgt, ratio, arm, won, left / men


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills", default="2,3,4,5")
    ap.add_argument("--ratios", default="0.3,0.4,0.5,0.7,1.0")
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--arms", default="run,run_unled,doctrine")
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--out")
    a = ap.parse_args()
    jobs = [(int(s), src, tgt, float(r), 5000 + k, arm) for s in a.skills.split(",") for src, tgt in PAIRS
            for r in a.ratios.split(",") for k in range(a.seeds) for arm in a.arms.split(",")]
    with ProcessPoolExecutor(a.workers) as ex:
        res = list(ex.map(one, jobs, chunksize=8))
    if a.out:
        json.dump(res, open(a.out, "w"))
    agg = co.defaultdict(lambda: [0, 0, 0.0, 0])
    for skill, src, tgt, ratio, arm, won, keep in res:
        g = agg[(skill, arm, ratio)]
        if won is None:
            g[3] += 1
            continue
        g[0] += 1; g[1] += won; g[2] += keep if won else 0
    print("skill arm          ratio   n   won%   kept/sent (wins)  unreachable")
    for (skill, arm, ratio), (n, w, k, u) in sorted(agg.items()):
        print(f"{skill:5} {arm:12} {ratio:5.2f} {n:4} {100 * w / max(1, n):6.1f}   {k / max(1, w):6.2f}   {u:5}")
    # the run's own pair
    print("\nIseshima -> Omi only:")
    agg2 = co.defaultdict(lambda: [0, 0])
    for skill, src, tgt, ratio, arm, won, keep in res:
        if (src, tgt) == (12, 10) and won is not None:
            agg2[(skill, arm, ratio)][0] += 1; agg2[(skill, arm, ratio)][1] += won
    for (skill, arm, ratio), (n, w) in sorted(agg2.items()):
        print(f"  {skill} {arm:12} {ratio:5.2f} won {w}/{n}")


if __name__ == "__main__":
    main()
