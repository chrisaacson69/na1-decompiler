"""stall OUT: replay skill-4 games (x4.jsonl) whose first scare won (dice 0, plus every game won), logging each season
from the scare on: our fiefs, and for the cheapest next target what it needs against what we have."""
import sys, json
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, expand as X, memmap as M, reaction
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
scare.MAX_FIEFS = 1           # the rule the replayed games were raced under (any number since ledger #161's last race)
OUT, SEEN, HIT = [], set(), [0]
o_turn = scare.turn
def turn(m, idx, rng):
    k = (m.r16(M.CURRENT_GAME_YEAR), m.season)
    if k not in SEEN and any(e[0] != "assign" and e[-1] for e in scare.LOG):
        SEEN.add(k)
        g = lambda i, o: m.r16(m.fief(i) + o)
        me = m.fief_owner(idx); mine = X.owned(m, me); T = []
        for i in mine:
            for t in reaction.enemy_neighbours(m, i):
                T.append((X.fought_need(m, t, i), t, i, g(t, M.F_MEN), int(m.is_capital(t)), g(i, M.F_MEN), g(i, M.F_HEADER), g(i, M.F_GOLD), X.own_need(m, i)))
        live = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
        gate = [X.fief_state(m, i) for i in mine]
        try: ge = [str(v) for v in X.gate_empire(m, me).values()]
        except Exception as e: ge = [repr(e)]
        sct = [[i] + list(x) for i in mine for x in scare.targets(m, i, g(i, M.F_GOLD))[:2]]
        OUT.append(dict(sct=sct, y=k[0], q=k[1], n=len(mine), live=len(live), lords=len({m.fief_owner(i) for i in live}) - 1,
            age=m.r8(m.fief_daimyo(idx) + M.D_AGE),
            f=[[i, g(i, M.F_MEN), g(i, M.F_HEADER), g(i, M.F_GOLD), g(i, M.F_RICE), g(i, M.F_TOWN), g(i, M.F_OUTPUT), g(i, M.F_WEALTH), m.r16(M.GOLD_MEN_HIRE_RATE)] for i in mine],
            t=sorted(T)[:8], gate=[str(s) for s in gate], ge=ge, emen=sorted(g(i, M.F_MEN) for i in live if i not in mine),
            ehdr=sorted(g(i, M.F_HEADER) for i in live if i not in mine)))
    return o_turn(m, idx, rng)
def run(t):
    OUT.clear(); SEEN.clear(); X.CONQ.clear(); X.ASSIGNS.clear(); scare.LOG.clear(); scare.turn = turn
    r = dicerace.run(t)
    return dict(d=t[2], f=t[3], s=t[4], won=r["won"], fatal=r["fatal"], sc=[list(e) for e in scare.LOG], conq=[list(c[:6]) + [str(c[6]), c[7]] for c in X.CONQ], log=list(OUT))
if __name__ == "__main__":
    J = []
    for l in open("x4.jsonl"):
        r = json.loads(l); st = [e for e in r["sc_log"] if e[0] != "assign"]
        if st and st[0][-1] and (r["d"] == 0 or r["won"]): J.append((r["arm"], r["flags"], r["d"], r["f"], r["s"]))
    print(len(J), "games", flush=True)
    with Pool(18) as p, open(sys.argv[1], "w") as o:
        for r in p.imap_unordered(run, J): o.write(json.dumps(r) + "\n")
