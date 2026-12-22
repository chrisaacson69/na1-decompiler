"""Weak attacks where the defending lord CAN flee (skill_lab #91's second-fief setup) vs cannot.
Runner setup: 3/95/2, led, Guard doctrine (commander safe, cavalry strikes)."""
import random, sys, collections as co
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from concurrent.futures import ProcessPoolExecutor
from na1sim import expand as X, memmap as M, setup, vmprims as P, strike as S, tactical as T
import guard
PAIRS = ((12, 10), (16, 8), (14, 9), (16, 7), (10, 13), (4, 3), (8, 10), (12, 11))
CAP = {}
def one(job):
    skill, src, tgt, ratio, seed, flee = job
    S.Charge = guard.Guard; X.HIDE = True; X.SPLIT_MODE = None
    m = setup.build_board(skill=skill, seed=seed, player_fief=src)
    foe = m.fief_owner(tgt)
    if flee:
        nf = m.r16(M.SCENARIO_FIEF_COUNT)
        b = next((b for b in m.neighbor_rows.get(tgt, []) if b < nf and b not in (src, tgt)
                  and m.province_ai_state(b) != M.EMPTY and m.fief_owner(b) != m.fief_owner(src)), None)
        if b is None:
            return None
        m.w8(M.FIEF_TO_DAIMYO_MAP + b, foe); m.w8(M.FIEF_IS_CAPITAL + b, 0)
    f, t = m.fief(src), m.fief(tgt); dmen = m.r16(t + M.F_MEN); men = max(2, int(dmen * ratio))
    m.w16(f + M.F_HEADER, max(m.r16(f + M.F_HEADER), men + 10)); m.w16(f + M.F_MEN, men); m.w16(f + M.F_GOLD, men + 50); m.w16(f + M.F_RICE, men * 2)
    P.commit_arms_record(m, src, [3, 95, 2, 0, 0], 0)
    own = m.fief_owner(src)
    out = {}
    o_turn = T.run_both_sides_combat_turn
    def turn(mm, day):
        r = o_turn(mm, day)
        if r:
            out.update(day=day, ours=bool(mm.is_unit_present(0, 0)), theirs=bool(mm.is_unit_present(1, 0)))
        return r
    o_dep = T.deploy_both_sides_units_loop
    def dep(mm):
        o_dep(mm); out["scatter"] = not T.ai_attacker_outstrengths_defender(mm)
    T.run_both_sides_combat_turn, T.deploy_both_sides_units_loop = turn, dep
    w = X.player_war(m, src, tgt, men, 10, led=True, rng=random.Random(seed), fought=True)
    T.run_both_sides_combat_turn, T.deploy_both_sides_units_loop = o_turn, o_dep
    w = bool(w) and m.fief_owner(tgt) == own
    how = ("won: lord fled" if w and out.get("theirs") else "won: commander killed" if w else
           "lost: our commander killed" if not out.get("ours", True) else "lost: other")
    return skill, ratio, flee, w, how, out.get("scatter"), out.get("day"), (m.r16(t + M.F_MEN) / men if w else 0)
if __name__ == "__main__":
    jobs = [(s, a, b, r, k, fl) for s in (4, 5) for r in (0.5, 0.7, 1.0, 1.5) for a, b in PAIRS for k in range(5000, 5020) for fl in (True, False)]
    with ProcessPoolExecutor(18) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    a = co.defaultdict(list)
    for x in res:
        a[(x[0], x[1], x[2])].append(x)
    print("skill ratio flee?   n  won%  scattered%  median day  kept/sent  outcomes")
    for k in sorted(a):
        v = a[k]; n = len(v); w = [x for x in v if x[3]]
        days = sorted(x[6] for x in w if x[6]); md = days[len(days)//2] if days else "-"
        print(f"{k[0]:5} {k[1]:5.1f} {str(k[2]):5} {n:4} {100*len(w)/n:5.1f}  {100*sum(bool(x[5]) for x in v)/n:9.0f}  {str(md):>10}  {sum(x[7] for x in w)/max(1,len(w)):8.2f}  {dict(co.Counter(x[4] for x in v))}")
