"""exact OUT [--min]: the scare's limits computed from the ROM formulas at each saved site, and the site refought at them."""
import sys, json, pickle, copy, random
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import scare, expand as X, memmap as M, tactical as T, strike as S
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
K = 24
MIN = "--min" in sys.argv
def limits(m, idx, t):
    m = copy.deepcopy(m); m.selected, m.defending = idx, t
    T.ai_sum_battle_strength(m)
    D = m.r16(m.fief(t) + M.F_MEN)
    W = [m.r16(M.BATTLE_SIDE_STR_MOD + 2 * i) for i in (0, 1)]
    d = T.ai_score_strength_term_40pct(m, D, 1)
    s = 1
    while T.ai_score_strength_term_40pct(m, s + 1, 0) <= d: s += 1
    # his commander exactly as distribute_men deals him
    row = [m.r8(M.PROVINCE_UNIT_TYPE_PCT + t * 5 + i) for i in range(5)]
    p = [T.pct_op(D, x) for x in row]; p[0] = max(1, p[0]); rem = D - sum(p); u = 0
    while rem > 0:
        if row[u % 5]: p[u % 5] += 1
        rem -= 1; u += 1
    f = m.fief(idx)
    return dict(D=D, W=W, smax=s, cmd=p[0], ours=m.r16(f + M.F_MEN), gold=m.r16(f + M.F_GOLD), rice=m.r16(f + M.F_RICE))
def fight(m0, idx, t, men, lead, days, seed):
    m = copy.deepcopy(m0); b = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
    tot = sum(m.r8(b + i) for i in range(5)); a, c = max(1, tot * lead // 100), tot * 2 // 100
    for i, v in enumerate((a, tot - a - c, c, 0, 0)): m.w8(b + i, v)
    m.rng.seed(seed); info = {}
    od, ot = T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn
    st = lambda mm, s, u: mm.r16(mm.unit_strength_ptr(s, u)) if mm.is_unit_present(s, u) else 0
    def dep(mm):
        od(mm)
        foes = {S._cell(mm, 1, s) for s in range(5) if mm.is_unit_present(1, s)}
        ours = {S._cell(mm, 0, s) for s in (0, 2) if mm.is_unit_present(0, s)}
        lord, cav, us = S._cell(mm, 1, 0), S._cell(mm, 0, 1), S._cell(mm, 0, 0)
        walls = (foes | ours) - {cav}
        dist = scare._steps(mm, cav, walls)
        path = min((dist.get(n, 99) for n in S.NB[lord] if n not in walls and not T.is_map_cell_blocked(mm, *n)), default=99)
        near = min((scare._steps(mm, e, set()).get(us, 99) for e in foes - {lord}), default=99)
        nearc = min((S._distances(mm, cav).get(e, 99) for e in foes - {lord}), default=99)
        info.update(path=path, near=near, nearc=nearc, scatter=not T.ai_attacker_outstrengths_defender(mm), cav0=st(mm, 0, 1), cmd0=st(mm, 1, 0), us0=st(mm, 0, 0))
    def turn(mm, day):
        info.update(day=day, cavp=st(mm, 0, 1), cmdp=st(mm, 1, 0)); r = ot(mm, day)
        info.update(us=st(mm, 0, 0), code=r); return r
    T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = dep, turn
    h, X.HIDE = X.HIDE, True
    try:
        rice = (scare.routes()[(idx, t)] + days) * -(-men // 30)
        X.player_war(m, idx, t, men, rice, False, rng=random.Random(seed + 1), fought=True, doctrine=scare.Guard)
    finally:
        X.HIDE = h; T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = od, ot
    info["won"] = m.fief_owner(t) == m.fief_owner(idx); info["kept"] = m.r16(m.fief(t if info["won"] else idx) + M.F_MEN)
    return info
def site(r):
    sk, f, s, blob = r
    m, idx, t, men = pickle.loads(blob); L = limits(m, idx, t)
    top = min(L["smax"], L["ours"] - 1, L["gold"])
    V = {"0.85 lead3": (men, 3, 3), "max lead3": (top, 3, 3), "max lead3 +3d": (top, 3, 6), "max lead15": (top, 15, 3), "max lead22": (top, 22, 3), "max lead33": (top, 33, 3)}
    if MIN:                                  # --min: the least that scares him, plus a margin
        need = lambda c: min(top, -(-int(2*L["cmd"]*c+1)*100//95) + 1)
        V = {"min +5%": (need(1.05),3,3), "min +15%": (need(1.15),3,3), "min +25%": (need(1.25),3,3), "min +40%": (need(1.4),3,3), "max": (top,3,3)}
    return dict(skill=sk, f=f, s=s, idx=idx, t=t, men=men, top=top, L=L, res={k: [fight(m, idx, t, *v, 1000 + i) for i in range(K)] for k, v in V.items()})
if __name__ == "__main__":
    with Pool(18) as p: R = p.map(site, pickle.load(open("sites.pkl", "rb")), chunksize=1)
    json.dump(R, open(sys.argv[1], "w"))
