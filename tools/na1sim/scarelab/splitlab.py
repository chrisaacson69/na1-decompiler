"""splitlab lab|census OUT: battles only. lab: replay games known to strike (p3/p4.jsonl), stop at the first strike and
refight it K times per leader share. census: whole games, the row-0 % of every 1-step flee-able capital seen."""
import sys, json, copy, random, os, collections as C
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, memmap as M, tactical as T, reaction
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
scare.MAX_FIEFS = 1           # the rule the replayed games were raced under (any number since ledger #161's last race)
HERE = os.getcwd()                     # the folder of the race files
VARS = {"3/95/2": (3, 95, 2, 0, 0), "15/83/2": (15, 83, 2, 0, 0), "22/76/2": (22, 76, 2, 0, 0), "33/65/2": (33, 65, 2, 0, 0)}
K = 24
class Stop(BaseException): pass
OUT = []
o_strike, o_turn = scare.strike, scare.turn
def fight(m0, idx, t, men, sp, seed):
    m = copy.deepcopy(m0)
    b = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
    tot = sum(m.r8(b + i) for i in range(5))
    a, c = max(1, tot * sp[0] // 100), tot * sp[2] // 100
    for i, v in enumerate((a, tot - a - c, c, 0, 0)): m.w8(b + i, v)
    m.rng.seed(seed)
    info = {}
    od, ot = T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn
    st = lambda mm, s, u: mm.r16(mm.unit_strength_ptr(s, u)) if mm.is_unit_present(s, u) else 0
    def dep(mm):
        od(mm); info.update(cmd0=st(mm, 1, 0), us0=st(mm, 0, 0), cav0=st(mm, 0, 1), scatter=not T.ai_attacker_outstrengths_defender(mm))
    def turn(mm, day):
        info.update(day=day, cmdp=st(mm, 1, 0), cavp=st(mm, 0, 1))
        r = ot(mm, day); info.update(us=st(mm, 0, 0), cmd=st(mm, 1, 0), cav=st(mm, 0, 1), code=r); return r
    T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = dep, turn
    try: info["won"] = bool(o_strike(m, idx, random.Random(seed + 1), t, men))
    finally: T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = od, ot
    return info
def lab(m, idx, rng, t, men):
    b = M.PROVINCE_UNIT_TYPE_PCT + t * 5
    OUT.append(dict(site=(idx, t, men), esplit=[m.r8(b + i) for i in range(5)],
                    res={n: [fight(m, idx, t, men, sp, 1000 + k) for k in range(K)] for n, sp in VARS.items()}))
    raise Stop
def cens(m, idx, rng):
    from na1sim import expand as X
    if m.season in X.SEASONS and len(X.owned(m, m.fief_owner(idx))) == 1:
        n = m.r16(M.SCENARIO_FIEF_COUNT)
        for t in reaction.enemy_neighbours(m, idx):
            if m.province_ai_state(t) == 0 and m.is_capital(t) and scare.routes().get((idx, t), 99) <= 1 and any(
               b < n and b != t and m.fief_owner(b) == m.fief_owner(t) and m.province_ai_state(b) != M.EMPTY for b in m.neighbor_rows.get(t, [])):
                dm = m.r16(m.fief(t) + M.F_MEN)
                OUT.append((m.r16(M.CURRENT_GAME_YEAR), t, m.r8(M.PROVINCE_UNIT_TYPE_PCT + t * 5), dm,
                            m.r16(m.fief(idx) + M.F_MEN), m.r16(m.fief(idx) + M.F_GOLD)))
    return o_turn(m, idx, rng)
def run(a):
    mode, t = a
    OUT.clear()
    if mode == "lab": scare.strike = lab
    else: scare.turn = cens
    try: dicerace.run(t)
    except Stop: pass
    return dict(skill=int(t[1].split("--skill ")[1][0]), d=t[2], f=t[3], s=t[4], out=list(OUT))
if __name__ == "__main__":
    mode, out, w = sys.argv[1], sys.argv[2], int(sys.argv[3])
    jobs = []
    for f in ("p3.jsonl", "p4.jsonl"):
        for l in open(os.path.join(HERE, f)):
            r = json.loads(l)
            if r["arm"] != "P": continue
            hit = any(e[0] != "assign" for e in r["sc_log"])
            if (hit and r["d"] in (0, 1)) if mode == "lab" else (r["d"] == 0 and r["s"] % 1000 < 6):
                jobs.append((mode, (r["arm"], r["flags"], r["d"], r["f"], r["s"])))
    print(mode, len(jobs), "games", flush=True)
    with Pool(w) as p, open(out, "w") as o:
        for r in p.imap_unordered(run, jobs, chunksize=2): o.write(json.dumps(r) + "\n")
