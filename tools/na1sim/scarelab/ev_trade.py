"""ev_trade IN.pkl ...: at each saved one-fief offer (option.py save), what scare_ev picks: pass, the small force, or the most men that
still scatter him (the trade), and how much of home goes with it."""
import collections as C, pickle, statistics as st, sys
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import scare, scare_ev as E, expand as X, memmap as M
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top


def one(a):
    blob, z = a
    for k, v in dict(ODDS=16, BLIND=1, SELL=1, FROM_SKILL=1, EV=1).items():
        setattr(scare, k, v)
    m = pickle.loads(blob)[0]
    m.season, i = z["q"], z["idx"]
    ours = m.r16(m.fief(i) + M.F_MEN)
    got = scare.targets(m, i, m.r16(m.fief(i) + M.F_GOLD) - 30 + scare.sale(m, i)[1])
    if not got:
        return z["sk"], "no offer yet", 0
    best = X._sealed(m, lambda: E.choose(m, i, got))
    if not best:
        return z["sk"], "pass", 0
    small = min(x[1] for x in got if x[0] == best[0][0])
    return z["sk"], "small" if best[0][1] == small else "trade", best[0][1] / ours


if __name__ == "__main__":
    J = [x for f in sys.argv[1:] for x in pickle.load(open(f, "rb")) if x[1]["held"] == 1]
    with Pool(17) as p:
        R = p.map(one, J, chunksize=2)
    for sk in sorted({r[0] for r in R}):
        g = [r for r in R if r[0] == sk]
        print("skill", sk, len(g), dict(C.Counter(r[1] for r in g)), "share of home sent:",
              {k: round(st.median(r[2] for r in g if r[1] == k), 2) for k in ("small", "trade") if any(r[1] == k for r in g)})
