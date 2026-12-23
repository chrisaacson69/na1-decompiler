"""expo OUT: at every skill-4 first strike (dice 0): home after the send, each enemy neighbour's war test on it with our men gone, who had
already acted, and whether home fell before the season ended."""
import sys, json, copy
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, expand as X, memmap as M, game, ai_vm, reaction
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
scare.MAX_FIEFS = 1           # the rule the replayed games were raced under (any number since ledger #161's last race)
class Stop(BaseException): pass
o_strike, o_step = scare.strike, game.step_season
G = lambda m, i, o: m.r16(m.fief(i) + o)
def run(t):
    rec = {}
    def strike(m, idx, rng, tg, men):
        if rec: return o_strike(m, idx, rng, tg, men)
        rec.update(src=idx, t=tg, sent=men, had=G(m, idx, M.F_MEN), me=m.fief_owner(idx), acted=sorted(m.acted))
        w = o_strike(m, idx, rng, tg, men); rec["won"] = bool(w)
        nb = []
        for e in reaction.enemy_neighbours(m, idx):
            a, ok = ai_vm.ai_war_aim(m, e)
            nb.append(dict(e=e, acted=e in m.acted, aims=a == idx, ok=bool(ok and a == idx), ratio=ai_vm.fief_men_ratio_pct(m, e, idx), men=G(m, e, M.F_MEN), gold=G(m, e, M.F_GOLD)))
        rec.update(home=G(m, idx, M.F_MEN), nb=nb); return w
    def step(m, s, rng, pol=None):
        r = o_step(m, s, rng, pol)
        if rec: rec["kept"] = m.fief_owner(rec["src"]) == rec["me"] and m.province_ai_state(rec["src"]) == M.PLAYER_DIRECT; raise Stop
    scare.strike, game.step_season = strike, step
    try: dicerace.run(t)
    except Stop: pass
    finally: scare.strike, game.step_season = o_strike, o_step
    return dict(f=t[3], s=t[4], d=t[2], **rec)
if __name__ == "__main__":
    J = [("X", r["flags"], r["d"], r["f"], r["s"]) for r in map(json.loads, open("x4.jsonl")) if any(e[0] != "assign" for e in r["sc_log"])]
    with Pool(18) as p: R = list(p.imap_unordered(run, J, chunksize=2))
    json.dump(R, open(sys.argv[1], "w"))
    W = [r for r in R if r.get("won")]; print("strikes", len(R), "won", len(W), "home kept that season", sum(r["kept"] for r in W))
    k = lambda r: min(3, sum(not n["acted"] and n["ok"] for n in r["nb"]))
    for v in range(4):
        q = [r for r in W if k(r) == v]
        if q: print("  neighbours still to act that aim at home and can commit:", v if v < 3 else "3+", "n", len(q), "home lost", f"{sum(not r['kept'] for r in q)/len(q):.0%}")
