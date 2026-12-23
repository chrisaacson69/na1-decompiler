"""tune OUT [scare.ATTR=V,... arms]: strike every saved site with the repo's own rule (targets + strike), K dice each."""
import sys, json, pickle, random
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import scare, memmap as M, tactical as T, strike as S
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
K = 48
DEF = {k: getattr(scare, k) for k in ("MARGIN","FLOOR","RICE_DAYS","BULLY","BULLY_WAIT","DETOUR")}
def one(a):
    arm, r = a; sk, f, s, blob = r
    for k, v in DEF.items(): setattr(scare, k, v)
    for kv in arm.split(","):
        if "=" in kv: k, v = kv.split("="); setattr(scare, k, float(v) if "." in v else int(v))
    m, idx, t0, _ = pickle.loads(blob)
    got = targets = scare.targets(m, idx, m.r16(m.fief(idx) + M.F_GOLD))
    if not got: return dict(arm=arm, sk=sk, f=f, s=s, none=1, B=[])
    t, men, cmd, D = got[0]; ours = m.r16(m.fief(idx) + M.F_MEN); B = []
    od = T.deploy_both_sides_units_loop
    for k in range(K):
        m, *_ = pickle.loads(blob); m.rng.seed(1000 + k); i = {}
        def dep(mm):
            od(mm); lord, cav = S._cell(mm, 1, 0), S._cell(mm, 0, 1)
            w = {S._cell(mm, a, b) for a in (0, 1) for b in range(5) if mm.is_unit_present(a, b)} - {cav}
            g = [n for n in S.NB[lord] if n not in w and not T.is_map_cell_blocked(mm, *n)]
            i["path"] = scare._steps(mm, g, w).get(cav, 99) if g else 99
        T.deploy_both_sides_units_loop = dep
        try: won = scare.strike(m, idx, random.Random(k), t, men)
        finally: T.deploy_both_sides_units_loop = od
        B.append((won, i.get("path"), m.r16(m.fief(t) + M.F_MEN), m.r16(m.fief(idx) + M.F_MEN)))
    return dict(arm=arm, sk=sk, f=f, s=s, idx=idx, t=t, men=men, cmd=cmd, D=D, ours=ours, B=B)
if __name__ == "__main__":
    P = pickle.load(open("sites.pkl", "rb"))
    with Pool(18) as p: R = p.map(one, [(a, r) for a in sys.argv[2:] for r in P], chunksize=4)
    json.dump(R, open(sys.argv[1], "w"))
    for a in sys.argv[2:]:
        G = [r for r in R if r["arm"] == a and r["B"]]; n = sum(len(r["B"]) for r in G)
        B = [(r, b) for r in G for b in r["B"]]; o = [b for _, b in B if b[1] <= 3]; c = [b for _, b in B if b[1] > 3]
        L = [(r, b) for r, b in B if not b[0]]; w = lambda q: sum(b[0] for b in q) / max(1, len(q))
        print(f"{a:34} sites {len(G)} send/D {sum(r['men']/r['D'] for r in G)/len(G):.2f} win {w([b for _,b in B]):.1%} | open {len(o)/n:.1%} win {w(o):.1%} | blocked {len(c)/n:.1%} win {w(c):.1%} | after a loss, his men/before {sum(b[2]/r['D'] for r,b in L)/max(1,len(L)):.2f}")
