"""wait save OUT.pkl FILE SKILL | wait run IN.pkl OUT.jsonl YEARS DICE: the season of each game's first scare, saved at its start and replayed
to the strike; then `now` (strike) or `wait` (scare.WAIT=1 from there on), with the same dice after the decision."""
import sys, json, pickle, random, time
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, expand as X, memmap as M, game, deaths as Dz
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
scare.MAX_FIEFS = 1           # the rule the replayed games were raced under (any number since ledger #161's last race)
class Stop(BaseException): pass
FL = "--recover 1 @expand.HIRE_EMPTY=1 @expand.SCARE=1 --skill %d"
G = lambda m, i, o: m.r16(m.fief(i) + o)
o_strike, o_step, o_play = scare.strike, game.step_season, Dz.play
def save(t):
    last, got = [None], []
    def step(m, s, rng, pol=None):
        last[0] = pickle.dumps((m, rng, s)); return o_step(m, s, rng, pol)
    def strike(m, idx, rng, tg, men): got.append((last[0], idx, tg, men, scare.exposed(m, idx, tg, men))); raise Stop
    game.step_season, scare.strike = step, strike
    try: dicerace.run(t)
    except Stop: pass
    finally: game.step_season, scare.strike = o_step, o_strike
    return (t[2], t[3], t[4], got[0] if got else None)
def cont(a):
    arm, dice, years, sk, (d, f, s, (blob, src, t, men, ex)) = a
    m, rng, s0 = pickle.loads(blob); me = m.fief_owner(src); out = []; R = dict(ok=None, home1=None, scares=[], won=False)
    def seed():
        k = dice * 1009 + s * 13 + f; rng.seed(77 + k); m.rng.seed(99 + k)
        if hasattr(m, "merchant_rng"): m.merchant_rng.seed(5 + k)
    first = [True]
    def tgt(mm, idx, gold):
        got = o_tgt(mm, idx, gold)
        if first[0] and got and scare.split_ready(mm, idx) and mm.season in X.SEASONS:
            first[0] = False; R["ok"] = (idx, got[0][0], got[0][1]) == (src, t, men)
            seed(); scare.WAIT = int(arm == "wait")
        return got
    o_tgt = scare.targets
    def snap():
        n = m.r16(M.SCENARIO_FIEF_COUNT); live = [i for i in range(n) if m.province_ai_state(i) != M.EMPTY]
        mine = [i for i in live if m.fief_owner(i) == me and m.province_ai_state(i) == M.PLAYER_DIRECT]
        out.append((len(mine), int(src in mine), int(t in mine), sum(G(m, i, M.F_MEN) for i in mine), sum(G(m, i, M.F_TOWN) + G(m, i, M.F_OUTPUT) for i in mine)))
        return len(mine), len(live)
    def play(fief, sd, yrs, plan, tail=None, skill=4):
        q = s0
        for k in range(years * 4):
            o_step(m, q, rng, tail); q += 1
            if q == 4: q = 0; m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
            n, L = snap()
            if n == L: R["won"] = True; break
            if not n: break
        return dict(fatal=None)
    scare.LOG.clear(); Dz.play = play; scare.targets = tgt; scare.WAIT = 0
    try: dicerace.run(("c", FL % sk, 0, f, s))
    finally: Dz.play = o_play; scare.targets = o_tgt; scare.WAIT = 0
    R["scares"] = [e for e in scare.LOG if e[0] != "assign"][:6]
    return dict(arm=arm, dice=dice, d=d, f=f, s=s, sk=sk, ex=ex, s0=s0, out=out if years <= 10 else out[:33] + out[-1:], end=len(out), **R)
if __name__ == "__main__":
    t0 = time.time()
    with Pool(int(sys.argv[-1]) if sys.argv[1] == "save" else 18) as p:
        if sys.argv[1] == "save":
            sk = int(sys.argv[4])
            J = [("X", FL % sk, r["d"], r["f"], r["s"]) for r in map(json.loads, open(sys.argv[3])) if any(e[0] != "assign" for e in r["sc_log"])]
            R = [r for r in p.imap_unordered(save, J, chunksize=2) if r[3]]; pickle.dump((sk, sorted(R, key=lambda r: r[:3])), open(sys.argv[2], "wb"))
            print(sk, "sites", len(R), "of", len(J), "exposed", sum(r[3][4] > 0 for r in R))
        else:
            sk, B = pickle.load(open(sys.argv[2], "rb")); B = [b for b in B if b[3][4] > 0]
            J = [(a, d, int(sys.argv[4]), sk, b) for b in B for d in range(int(sys.argv[5])) for a in ("now", "wait")]
            with open(sys.argv[3], "w") as o:
                for r in p.imap_unordered(cont, J, chunksize=4): o.write(json.dumps(r) + "\n")
            print(len(J), "runs")
    print(round(time.time() - t0), "s")
