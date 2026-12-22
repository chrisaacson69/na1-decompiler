"""Why do 1-step scare-offs lose? Per battle (skill 4, unled, 0.85x, lord can flee, 4 days rice, step-away+block):
at deploy: enemy units adjacent to our commander / to our cavalry, the cavalry's steps to a castle-adjacent cell
(around units); each day after our side moves: cavalry adjacent to the lord?, cav strength, lord strength,
2*lord < reachable sum? (the flee test, from the lord's cell); who died when."""
import json, random, sys, collections as co
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from concurrent.futures import ProcessPoolExecutor
from na1sim import expand as X, memmap as M, setup, vmprims as P, strike as S, tactical as T
import guard
SCARE = '--scare' in sys.argv


def one(job):
    skill, src, tgt, ratio, seed = job
    S.Charge = guard.Guard; X.HIDE = True; X.SPLIT_MODE = None
    guard.STEP_AWAY = guard.BLOCK = True; guard.STRIP_ONLY = False; guard.SCARE_ONLY = SCARE
    m = setup.build_board(skill=skill, seed=seed, player_fief=src)
    nf = m.r16(M.SCENARIO_FIEF_COUNT); foe = m.fief_owner(tgt)
    b = next((b for b in m.neighbor_rows.get(tgt, []) if b < nf and b not in (src, tgt)
              and m.province_ai_state(b) != M.EMPTY and m.fief_owner(b) != m.fief_owner(src)), None)
    if b is None:
        return None
    m.w8(M.FIEF_TO_DAIMYO_MAP + b, foe); m.w8(M.FIEF_IS_CAPITAL + b, 0)
    f, t = m.fief(src), m.fief(tgt); dmen = m.r16(t + M.F_MEN); men = max(2, int(dmen * ratio))
    m.w16(f + M.F_HEADER, max(m.r16(f + M.F_HEADER), men + 10)); m.w16(f + M.F_MEN, men)
    m.w16(f + M.F_GOLD, men + 50); m.w16(f + M.F_RICE, men * 2)
    P.commit_arms_record(m, src, [3, 95, 2, 0, 0], 0)
    own = m.fief_owner(src)
    D = dict(days=[])

    def cell(mm, side, s):
        return (mm.r8(mm.unit_col_ptr(side, s)), mm.r8(mm.unit_row_ptr(side, s)))

    o_dep, o_turn = T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn
    def dep(mm):
        o_dep(mm)
        foes = {cell(mm, 1, s) for s in range(5) if mm.is_unit_present(1, s)}
        c0 = cell(mm, 0, 0)
        D["adj_cmd"] = sum(1 for n in S.NB.get(c0, []) if n in foes)
        D["scatter"] = not T.ai_attacker_outstrengths_defender(mm)
        if mm.is_unit_present(0, 1):
            lord = cell(mm, 1, 0)
            ours = {cell(mm, 0, s) for s in range(5) if mm.is_unit_present(0, s)} - {cell(mm, 0, 1)}
            d = guard._steps(mm, cell(mm, 0, 1), foes | ours)
            D["cav_steps"] = min([d.get(n, 99) for n in S.NB[lord]] + [99])
            D["cav_adj_foes"] = sum(1 for n in S.NB.get(cell(mm, 0, 1), []) if n in foes)
    def turn(mm, day):
        r = o_turn(mm, day)
        row = dict(day=day)
        if mm.is_unit_present(1, 0) and mm.is_unit_present(0, 1):
            lord = cell(mm, 1, 0)
            row.update(cav_adj=cell(mm, 0, 1) in S.NB[lord], cav=mm.r16(mm.unit_strength_ptr(0, 1)),
                       lordm=mm.r16(mm.unit_strength_ptr(1, 0)))
        row["cav_alive"] = bool(mm.is_unit_present(0, 1))
        row["ours"] = bool(mm.is_unit_present(0, 0))
        D["days"].append(row)
        if r:
            D.update(end=day, code=r)
        return r
    T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = dep, turn
    rice = 4 * -(-men // 30)
    w = X.player_war(m, src, tgt, men, rice, False, rng=random.Random(seed), fought=True)
    T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = o_dep, o_turn
    D["won"] = bool(w) and m.fief_owner(tgt) == own
    D["src"], D["tgt"], D["men"] = src, tgt, men
    return D


def cause(D):
    if D["won"]:
        return "won"
    days = D["days"]
    first = days[0] if days else {}
    if not D.get("scatter"):
        return "no scatter (defence clustered)"
    if not first.get("cav_alive", True) or (days and not days[-1].get("cav_alive", True) and days[-1].get("ours")):
        return "cavalry destroyed first"
    if not days[-1].get("ours", True):
        if D.get("adj_cmd", 0) >= 1:
            return "our commander killed, enemy beside him at deploy"
        reached = any(r.get("cav_adj") for r in days)
        return "our commander killed, cavalry " + ("reached the lord but no flee" if reached else "never reached the lord")
    return f"other (code {D.get('code')})"


if __name__ == "__main__":
    routes = [r for r in json.load(open(__import__("pathlib").Path(__file__).resolve().parents[2] / "scare_routes.json")) if r["steps"] == 1]
    jobs = [(4, r["src"], r["tgt"], 0.85, k) for r in routes for k in range(5000, 5030)]
    with ProcessPoolExecutor(18) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    json.dump(res, open("lossdiag.json", "w"))
    c = co.Counter(cause(D) for D in res)
    print(f"{len(res)} battles on {len(routes)} one-step routes (skill 4, unled, 0.85x, lord can flee):")
    for k, v in c.most_common():
        print(f"  {v:5}  {100*v/len(res):5.1f}%  {k}")
    lost = [D for D in res if not D["won"]]
    print("lost: cavalry steps to the lord at deploy:", sorted(co.Counter(D.get("cav_steps") for D in lost).items()))
    print("won : cavalry steps to the lord at deploy:", sorted(co.Counter(D.get("cav_steps") for D in res if D["won"]).items()))
    nf = [D for D in lost if any(r.get("cav_adj") for r in D["days"])]
    if nf:
        r = [next(r for r in D["days"] if r.get("cav_adj")) for D in nf]
        print("reached-but-no-flee: cav vs lord when first adjacent (median):",
              sorted(x["cav"] for x in r)[len(r)//2], sorted(x["lordm"] for x in r)[len(r)//2],
              "| 2*lord >= cav in", sum(2 * x["lordm"] >= x["cav"] for x in r), "of", len(r))
