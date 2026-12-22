"""Scare odds per route (all 68 adjacent pairs), skill 4, 0.85x, lord can flee, Guard step-away+block, unled,
rice = DAYS x ceil(men/30). Joined with routes.json (steps from strip to castle)."""
import json, random, sys, collections as co, statistics as st
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from concurrent.futures import ProcessPoolExecutor
from na1sim import expand as X, memmap as M, setup, vmprims as P, strike as S, tactical as T
import guard

def one(job):
    skill, src, tgt, ratio, seed, days = job
    S.Charge = guard.Guard; X.HIDE = True; X.SPLIT_MODE = None
    guard.STEP_AWAY = guard.BLOCK = True; guard.STRIP_ONLY = False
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
    out = {}
    o_turn = T.run_both_sides_combat_turn
    def turn(mm, day):
        r = o_turn(mm, day)
        if r: out.update(day=day, code=r, ours=bool(mm.is_unit_present(0, 0)))
        return r
    T.run_both_sides_combat_turn = turn
    rice = days * -(-men // 30)
    w = X.player_war(m, src, tgt, men, rice, False, rng=random.Random(seed), fought=True)
    T.run_both_sides_combat_turn = o_turn
    w = bool(w) and m.fief_owner(tgt) == own
    return src, tgt, days, w, out.get("day"), out.get("ours", True), m.r16(t + M.F_MEN) / men if w else 0

if __name__ == "__main__":
    routes = json.load(open(__import__("pathlib").Path(__file__).resolve().parents[2] / "scare_routes.json"))
    jobs = [(4, r["src"], r["tgt"], 0.85, k, d) for r in routes for k in range(5000, 5020) for d in (3, 5, 10)]
    with ProcessPoolExecutor(18) as ex:
        res = [x for x in ex.map(one, jobs, chunksize=8) if x]
    json.dump(res, open("routelab.json", "w"))
    steps = {(r["src"], r["tgt"]): r["steps"] for r in routes}
    print("by steps from strip to castle (skill 4, 0.85x, lord can flee): won% at rice = 3 / 5 / 10 days; median win day; kept/sent")
    g = co.defaultdict(list)
    for x in res: g[(min(steps[(x[0], x[1])], 6), x[2])].append(x)
    for s in sorted({k[0] for k in g}):
        cells = []
        for d in (3, 5, 10):
            v = g[(s, d)]
            cells.append(f"{100*sum(x[3] for x in v)/max(1,len(v)):5.1f}%")
        w5 = [x for x in g[(s, 5)] if x[3]]
        md = st.median([x[4] for x in w5]) if w5 else "-"
        kp = st.mean([x[6] for x in w5]) if w5 else 0
        print(f"  steps {'6+' if s == 6 else s:>2}: n {len(g[(s,5)]):4}  " + " / ".join(cells) + f"   day {md}   kept {kp:.2f}")
    names = [l.split()[1] for l in open(__import__("pathlib").Path(__file__).resolve().parents[4] / "assets" / "data" / "17fief.txt").read().splitlines()[1:18]]
    pr = co.defaultdict(list)
    for x in res:
        if x[2] == 5: pr[(x[0], x[1])].append(x[3])
    ranked = sorted(pr.items(), key=lambda kv: -sum(kv[1]) / len(kv[1]))
    print("\nbest routes (5 days rice):", ", ".join(f"{names[a]}->{names[b]} {100*sum(v)/len(v):.0f}% (s{steps[(a,b)]})" for (a, b), v in ranked[:10]))
    print("worst routes:", ", ".join(f"{names[a]}->{names[b]} {100*sum(v)/len(v):.0f}% (s{steps[(a,b)]})" for (a, b), v in ranked[-8:]))
