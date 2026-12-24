"""The runner's bait (#171; Chris: *he is basically using the scare tactic to win a large army in a neighbor fief, while leaving his home mostly
undefended, only to then use the scare tactic back to regain it for even more army*). On preset boards with two or more fiefs: a border fief F
(never our capital) beside an AI lord's capital and beside a fief G of ours whose way into F's castle is one step. bait: F's men Move to G (one
stays), then F gives no command for WAIT seasons or until it falls. The AI who comes in person makes F his capital, so he can be scared out again.
move: the same Move, F playing on as usual. base: nothing. Then the preset plays YEARS on, the same dice.
bait_lab.py run IN.pkl[,IN..](men_worth save) OUT.jsonl DICE [SKILLS] | report OUT.jsonl"""
import collections as C, json, pickle, random, statistics as st, sys, time, zlib
from multiprocessing import Pool
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parents[i]) for i in (2, 0)]
import men_worth as W
from na1sim import dicerace, expand as X, memmap as M, scare, vmprims as P, deaths as Dz
G, mine = W.G, W.mine
YEARS, WAIT = 6, 8


def sites(m):
    """[(F, G, T)]: most men gathered in G first."""
    own, R, out = mine(m), scare.routes(), []
    if len(own) < 2:
        return out
    for F in own:
        if m.is_capital(F) or G(m, F, M.F_MEN) < 2:
            continue
        T = [t for t in m.neighbor_rows.get(F, []) if t < 17 and m.province_ai_state(t) == 0 and m.is_capital(t)]
        for g in own:
            room = G(m, g, M.F_HEADER) - G(m, g, M.F_MEN)
            if g != F and T and R.get((g, F), 99) <= 1 and room >= G(m, F, M.F_MEN) - 1:
                out.append((G(m, g, M.F_MEN) + G(m, F, M.F_MEN), F, g, max(T, key=lambda t: G(m, t, M.F_MEN))))
    return sorted(out, reverse=True)


def cont(a):
    n, arm, k, (blob, z) = a
    m, s0 = pickle.loads(blob)
    _, F, g, T = sites(m)[0]
    R = dict({**z, "held": z["n"]}, n=n, arm=arm, k=k, F=F, G=g, T=T, menF=G(m, F, M.F_MEN), menG=G(m, g, M.F_MEN), fell=None, lord=None, back=None, scared=0, joined=0)
    rng, o_strike = random.Random(0), scare.strike

    def play(*_, **__):
        m.season = s0
        if arm != "base":
            fF, fg = m.fief(F), m.fief(g)
            mv = G(m, F, M.F_MEN) - 1
            a_, b_ = G(m, g, M.F_MEN), mv
            for o in (M.F_MORALE, M.F_SKILL, M.F_ARMS):            # the blend of a Move, by headcount
                m.w16(fg + o, (G(m, g, o) * a_ + G(m, F, o) * b_) // max(1, a_ + b_))
            m.w16(fg + M.F_MEN, a_ + b_)
            m.w16(fF + M.F_MEN, 1)
        q, tr, S = s0, [], dict(i=0)
        deep = [0]
        o_sealed = X._sealed

        def sealed(mm, fn):
            deep[0] += 1
            try:
                return o_sealed(mm, fn)
            finally:
                deep[0] -= 1

        def strike(mm, idx, r_, t, men):
            d, real = G(mm, t, M.F_MEN), not deep[0]
            won = o_strike(mm, idx, r_, t, men)
            if real and won:
                R["joined"] += d
                if t == F:
                    R["scared"] += 1
            return won

        def pol(mm, i, r_):
            if arm == "bait" and i == F and R["fell"] is None and S["i"] <= WAIT:
                return None
            return X.expand_policy(mm, i, r_)
        X._sealed, scare.strike = sealed, strike
        try:
            for i in range(1, 4 * YEARS + 1):
                S["i"] = i
                b = zlib.crc32(repr((z["sk"], z["f"], z["s"], z["b"], k, i)).encode())
                rng.seed(b + 1); m.rng.seed(b + 2)
                if hasattr(m, "merchant_rng"):
                    m.merchant_rng.seed(b + 3)
                W.o_step(m, q, rng, pol)
                q = (q + 1) % 4
                if q == 0:
                    m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
                h, L = mine(m), W.live(m)
                if R["fell"] is None and F not in h:
                    R["fell"], R["lord"] = i, bool(m.is_capital(F))
                elif R["fell"] and R["back"] is None and F in h:
                    R["back"] = i
                tr.append((len(h), len(L), sum(G(m, j, M.F_MEN) for j in h)))
                if len(h) == len(L):
                    R["won"] = i
                if not h or len(h) == len(L):
                    break
        finally:
            X._sealed, scare.strike = o_sealed, o_strike
        R["tr"] = tr
        return dict(fatal=None)
    Dz.play = play
    try:
        dicerace.run(("c", W.FL % z["sk"], 0, z["f"], z["s"]))
    finally:
        Dz.play = W.o_play
    return R


def report(fn):
    B = C.defaultdict(dict)
    for r in map(json.loads, open(fn)):
        B[r["sk"], r["n"]][r["arm"], r["k"]] = r
    at = lambda r, i, j: (r["tr"][min(i, len(r["tr"])) - 1][j]) if not (r.get("won") and i > len(r["tr"]) and j == 0) else 17

    def line(nm, keys):
        if len(keys) < 5:
            return
        g = [B[k] for k in keys]
        rows = [r for x in g for r in x.values()]
        for arm in ("base", "move", "bait"):
            q = [r for r in rows if r["arm"] == arm]
            fell = [r for r in q if r["fell"]]
            print(f"  {nm:22} {arm:5} {len(keys)} boards | F fell in {len(fell) / len(q):.0%}, to a lord in person {sum(bool(r['lord']) for r in fell) / max(1, len(fell)):.0%} of those; back {sum(r['back'] is not None for r in fell) / max(1, len(fell)):.0%}, by scare {sum(r['scared'] > 0 for r in fell) / max(1, len(fell)):.0%}; men joined by scares {st.mean(r['joined'] for r in q):.0f} | out of the game {sum(not r['tr'][-1][0] for r in q) / len(q):.0%}")
        for arm in ("move", "bait"):
            s = ""
            for t, fn_ in [(f"fiefs +{y}y", lambda r, y=y: at(r, 4 * y, 0)) for y in (1, 2, 4, 6)] + [(f"men +{y}y", lambda r, y=y: at(r, 4 * y, 2)) for y in (2, 4)]:
                d = [st.mean(fn_(x[arm, k]) - fn_(x["base", k]) for a_, k in x if a_ == arm) for x in g]
                se = st.stdev(d) / len(d) ** .5
                s += f" {t} {st.mean(d):+.2f} (z {st.mean(d) / se if se else 0:+.1f})"
            print(f"      {arm} - base:{s}")
    for sk in sorted({k[0] for k in B}):
        K = [k for k in B if k[0] == sk]
        f = lambda k: next(iter(B[k].values()))
        print(f"skill {sk}")
        line("all", K)
        line("2-4 fiefs", [k for k in K if f(k)["held"] <= 4])
        line("5+ fiefs", [k for k in K if f(k)["held"] > 4])
        line("G has 2x F's men or more", [k for k in K if f(k)["menG"] >= 2 * f(k)["menF"]])


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "run":
        D = [x for f in sys.argv[2].split(",") for x in pickle.load(open(f, "rb"))]
        ks = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [3, 4]
        D = [x for x in D if x[1]["sk"] in ks and x[1]["n"] >= 2]
        ok = [(i, x) for i, x in enumerate(D) if sites(pickle.loads(x[0])[0])]
        for k in ks:
            print(f"skill {k}: a place for it on {sum(x[1]['sk'] == k for _, x in ok)} of {sum(x[1]['sk'] == k for x in D)} boards with 2+ fiefs")
        J = [(i, arm, k, x) for i, x in ok for k in range(int(sys.argv[4])) for arm in ("base", "move", "bait")]
        with Pool(17) as pool, open(sys.argv[3], "w") as o:
            for r in pool.imap_unordered(cont, J, chunksize=2):
                o.write(json.dumps(r) + "\n")
    report(sys.argv[2] if sys.argv[1] == "report" else sys.argv[3])
    print(round(time.time() - t0), "s")
