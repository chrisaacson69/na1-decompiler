"""hold save OUT.pkl | hold run IN.pkl OUT.jsonl ARMS YEARS DICE: skill-4 boards at the first season boundary after a won first
scare; resumed under the preset with one change to what the two fiefs do next (arms), everything else the base player."""
import sys, json, pickle, random, time
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, expand as X, memmap as M, game, deaths as Dz, policy
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
scare.MAX_FIEFS = 1           # the rule the replayed games were raced under (any number since ledger #161's last race)
class Stop(BaseException): pass
FL = "--recover 1 @expand.HIRE_EMPTY=1 @expand.SCARE=1 --skill 4"
G = lambda m, i, o: m.r16(m.fief(i) + o)
o_turn, o_step, o_play = scare.turn, game.step_season, Dz.play
def save(t):
    scare.LOG.clear(); got = []
    def step(m, s, rng, pol=None):
        w = [e for e in scare.LOG if e[0] != "assign"]
        if w and w[0][-1]:
            got.append((pickle.dumps(m), s, w[0][2], w[0][3])); raise Stop
        return o_step(m, s, rng, pol)
    game.step_season = step
    try: dicerace.run(t)
    except Stop: pass
    finally: game.step_season = o_step
    return (t[2], t[3], t[4], got[0] if got else None)
ST = {}
def turn(m, idx, rng):
    a, src, t = ST["arm"], ST["src"], ST["t"]; me = ST["me"]; done = ST["done"]
    both = m.fief_owner(src) == me and m.fief_owner(t) == me and m.province_ai_state(src) != M.EMPTY
    if both and len(done) < 3 and a != "base":
        ms, mt = G(m, src, M.F_MEN), G(m, t, M.F_MEN)
        ls, lt = max(1, X.share_line(m, src)), max(1, X.share_line(m, t))
        if a in ("even", "home") and idx == t and "mv" not in done:
            done.add("mv")
            k = (mt * ls - ms * lt) // (ls + lt) if a == "even" else min(ls - ms, mt - 1)
            if k > 0 and X.move_men(m, t, src, k): return True
        if a == "even+hire":
            if idx == t and "mv" not in done:
                done.add("mv"); k = (mt * ls - ms * lt) // (ls + lt)
                if k > 0 and X.move_men(m, t, src, k): return True
            if idx == src and "h" not in done:
                done.add("h")
                if policy._hire_up_to(m, src, ls): return True
        if a == "swap" and idx == src:
            if "s" not in done:
                done.add("s"); f = m.fief(src)
                if sum(X.send(m, src, t, max(0, m.r16(f + M.F_RICE) - 2), m.r16(f + M.F_GOLD))): return True
            if "mv" not in done:
                done.add("mv")
                if ms and X.move_men(m, src, t, ms, lead=True): return True
        if a == "leave" and idx == src and "mv" not in done:
            done.add("mv")
            if ms and X.move_men(m, src, t, ms, lead=True): return True
    return o_turn(m, idx, rng)
def cont(a):
    arm, dice, years, (d, f, s, (blob, s0, src, t)) = a
    m = pickle.loads(blob); me = next((m.fief_owner(i) for i in (t, src) if m.province_ai_state(i) == M.PLAYER_DIRECT), m.fief_owner(src)); out = []; third = [None]
    scare.LOG.clear(); ST.update(arm=arm, src=src, t=t, me=me, done=set())
    def snap(k):
        mine = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.fief_owner(i) == me and m.province_ai_state(i) == M.PLAYER_DIRECT]
        out.append(dict(q=k, n=len(mine), src=src in mine, t=t in mine, men=sum(G(m, i, M.F_MEN) for i in mine),
                        econ=sum(G(m, i, M.F_TOWN) + G(m, i, M.F_OUTPUT) for i in mine), gold=sum(G(m, i, M.F_GOLD) for i in mine)))
        return len(mine)
    def play(fief, seed, yrs, plan, tail=None, skill=4):
        rng = random.Random(77 + dice * 1009 + s); m.rng.seed(99 + dice * 2003 + s)
        if hasattr(m, "merchant_rng"): m.merchant_rng.seed(5 + dice * 31 + s)
        snap(0); q = s0
        for k in range(1, years * 4 + 1):
            o_step(m, q, rng, tail); q += 1
            if q == 4: q = 0; m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
            n = snap(k)
            if third[0] is None and n >= 3: third[0] = k
            if not n: break
        return dict(fatal=None)
    Dz.play = play; scare.turn = turn
    try: dicerace.run(("c", FL, 0, f, s))
    finally: Dz.play = o_play; scare.turn = o_turn
    return dict(arm=arm, dice=dice, d=d, f=f, s=s, src=src, t=t, third=third[0], out=out)
if __name__ == "__main__":
    t0 = time.time()
    with Pool(18) as p:
        if sys.argv[1] == "save":
            J = []
            for l in open("x4.jsonl"):
                r = json.loads(l); w = [e for e in r["sc_log"] if e[0] != "assign"]
                if w and w[0][-1]: J.append(("X", FL, r["d"], r["f"], r["s"]))
            R = [r for r in p.imap_unordered(save, J) if r[3]]; pickle.dump(sorted(R, key=lambda r: r[:3]), open(sys.argv[2], "wb")); print(len(J), len(R))
        else:
            B = pickle.load(open(sys.argv[2], "rb")); arms, yrs, D = sys.argv[4].split(","), int(sys.argv[5]), int(sys.argv[6])
            J = [(a, d, yrs, b) for b in B for d in range(D) for a in arms]
            with open(sys.argv[3], "w") as o:
                for r in p.imap_unordered(cont, J, chunksize=4): o.write(json.dumps(r) + "\n")
            print(len(J), "runs")
    print(round(time.time() - t0), "s")
