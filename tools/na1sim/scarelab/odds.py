"""The odds of a scare by route length, on real boards, with the current tactics.
odds.py sites OUT.pkl SEEDS(first:n) SKILLS   every (fief, AI capital, steps) once a game to 1575 that could be struck
odds.py fight IN.pkl OUT.jsonl K [scare.ATTR=V,...]   each refought K times (split 3/95/2 and the gold given)"""
import sys, json, pickle, random, collections as C
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, memmap as M
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top
FL = "--recover 1 --skill "
_turn = scare.turn


class Stop(BaseException):
    pass


OUT, HAD, CTX = [], set(), {}


def spy(m, idx, rng):
    if m.r16(M.CURRENT_GAME_YEAR) > 1575:
        raise Stop
    if m.province_ai_state(idx) == M.PLAYER_DIRECT and m.season != 1:
        from na1sim import expand as X
        keep, scare.MAX_STEPS = scare.MAX_STEPS, 98
        try:
            got = scare.targets(m, idx, 9999)
        finally:
            scare.MAX_STEPS = keep
        for t, men, cmd, D in got:
            if (idx, t) not in HAD:
                HAD.add((idx, t))
                OUT.append(dict(CTX, idx=idx, t=t, men=men, cmd=cmd, D=D, steps=scare.routes()[(idx, t)],
                                held=len(X.owned(m, m.fief_owner(idx))), y=m.r16(M.CURRENT_GAME_YEAR),
                                blob=pickle.dumps(m)))
    return _turn(m, idx, rng)


def game(t):
    OUT.clear(); HAD.clear(); scare.turn = spy
    CTX.update(sk=int(t[1][-1]), f=t[3], s=t[4])
    try:
        dicerace.run(t)
    except Stop:
        pass
    return [dict(x) for x in OUT]


def fight(a):
    r, K, sets = a
    for k, v in sets:
        setattr(scare, k, v)
    B = []
    for k in range(K):
        m = pickle.loads(r["blob"])
        i, t = r["idx"], r["t"]
        for j, v in enumerate(scare.SPLIT):
            m.w8(M.PROVINCE_UNIT_TYPE_PCT + i * 5 + j, v)
        f = m.fief(i)
        m.w16(f + M.F_GOLD, max(m.r16(f + M.F_GOLD), r["men"]))
        m.w16(f + M.F_RICE, max(m.r16(f + M.F_RICE), 60))
        m.rng.seed(1000 + k)
        won = scare.strike(m, i, random.Random(k), t, r["men"])
        B.append((int(won), m.r16(m.fief(t) + M.F_MEN)))
    return dict({k: v for k, v in r.items() if k != "blob"}, B=B)


if __name__ == "__main__":
    if sys.argv[1] == "sites":
        a, n = map(int, sys.argv[3].split(":"))
        J = [("O", FL + k, 0, f, s) for k in sys.argv[4].split(",") for f in dicerace.FIEFS for s in range(a, a + n)]
        with Pool(18) as p:
            R = [x for g in p.imap_unordered(game, J, chunksize=1) for x in g]
        pickle.dump(R, open(sys.argv[2], "wb"))
        print(len(J), "games", len(R), "boards", sorted(C.Counter((x["sk"], x["steps"]) for x in R).items()))
    else:
        R, K = pickle.load(open(sys.argv[2], "rb")), int(sys.argv[4])
        sets = [(k, float(v) if "." in v else int(v)) for k, v in (x.split("=") for x in ",".join(sys.argv[5:]).split(",") if x)]
        random.Random(1).shuffle(R)
        cap, q = C.Counter(), []
        for r in R:                                         # at most 60 boards a cell
            c = r["sk"], r["steps"]
            cap[c] += 1
            if cap[c] <= 60:
                q.append((r, K, sets))
        with Pool(18) as p:
            Z = p.map(fight, q, chunksize=1)
        with open(sys.argv[3], "w") as f:
            f.writelines(json.dumps(z) + "\n" for z in Z)
        for sk in sorted({z["sk"] for z in Z}):
            for st in sorted({z["steps"] for z in Z if z["sk"] == sk}):
                g = [z for z in Z if z["sk"] == sk and z["steps"] == st]
                P = [sum(b[0] for b in z["B"]) / K for z in g]
                w = [(b[1] - z["men"]) / z["D"] for z in g for b in z["B"] if b[0]]
                l = [(b[1] - z["D"]) / z["men"] for z in g for b in z["B"] if not b[0]]
                print(f"skill {sk} steps {st:2}: boards {len(g):3}  odds {sum(P)/len(P):.0%}  boards >=80% {sum(p>=.8 for p in P):3}"
                      f"  50-80% {sum(.5<=p<.8 for p in P):3}  <50% {sum(p<.5 for p in P):3} | win: his men that join {sum(w)/max(1,len(w)):.0%}"
                      f" | loss: our men that join him {sum(l)/max(1,len(l)):.0%}")
