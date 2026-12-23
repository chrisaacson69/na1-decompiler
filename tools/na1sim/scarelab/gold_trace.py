"""Where does the preset's gold go before it becomes men? (#164's follow-up, #165.) men_worth's boards, with and without its present of gold, on
the same dice for SEASONS seasons; every change of our gold and men is booked to the turn (named by what changed on the board) or to the
season's own steps, so the books balance. gold_trace.py run IN.pkl OUT.jsonl DICE | report OUT.jsonl"""
import collections as C, json, pickle, random, statistics as st, sys, time, zlib
from multiprocessing import Pool
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parents[i]) for i in (2, 0)]
import men_worth as W
from na1sim import vmprims as P, dicerace, expand as X, memmap as M, game, deaths as Dz
SEASONS = 8
G, mine = W.G, W.mine
FL = dict(gold=M.F_GOLD, men=M.F_MEN, rice=M.F_RICE, loy=M.F_LOYALTY, wea=M.F_WEALTH, out=M.F_OUTPUT, town=M.F_TOWN, mor=M.F_MORALE)


def snap(m):
    return {i: {k: G(m, i, o) for k, o in FL.items()} for i in mine(m)}


def name(a, b, idx):
    """The turn of fief idx, from our fiefs before and after it."""
    if set(a) != set(b):
        return "war"
    d = {k: b[idx][k] - a[idx][k] for k in FL}
    other = [i for i in a if i != idx and a[i] != b[i]]
    if other:
        if any(b[i]["men"] != a[i]["men"] for i in other):
            return "move men"
        return "send"
    if d["men"] < 0:
        return "war"
    if d["men"] > 0:
        return "hire"
    if d["rice"] > 0 and d["gold"] < 0:
        return "buy rice"
    if d["rice"] < 0 and d["gold"] > 0:
        return "sell rice"
    if d["gold"] < 0:
        if d["mor"] > 0:
            return "gold to men"
        if d["out"] > 0 or d["town"] > 0:
            return "build"
        if d["loy"] > 0 or d["wea"] > 0:
            return "gift"
        return "assign" if d["gold"] == -30 else "other"
    return "no gold used"


def cont(a):
    n, arm, k, (blob, z) = a
    m, s0 = pickle.loads(blob)
    R = dict(n=n, arm=arm, k=k, sk=z["sk"], b=z["b"], S=[])
    rng = random.Random(0)

    def play(*_, **__):
        m.season = s0
        acted = pickle.dumps(m.acted)
        R["p"] = p = W.present(m, arm)
        m.acted = pickle.loads(acted)
        if p is None:
            return dict(fatal=None)
        front0 = set(i for i, v in X.front_distance(m, m.fief_owner(mine(m)[0])).items() if v == 0)
        last, first, book, turns = [snap(m)], [True], C.Counter(), []

        def close(tag, now):
            for f in ("gold", "men"):
                book[f, tag] += sum(v[f] for v in now.values()) - sum(v[f] for v in last[0].values())
            last[0] = now

        o_cap, busy, cut = P.cap_fief_stats, [False], [0, 0]

        def cap(mm, idx):                       # the season's own caps on our fiefs, not a forecast's
            live = mm is m and not busy[0] and mm.province_ai_state(idx) == M.PLAYER_DIRECT
            g = G(mm, idx, M.F_GOLD) if live else 0
            o_cap(mm, idx)
            if live:
                cut[0] += g - G(mm, idx, M.F_GOLD)
        o_harvest = game.harvest_fief

        def harvest(mm, idx, r):
            got = o_harvest(mm, idx, r)
            if mm is m and not busy[0] and mm.province_ai_state(idx) == M.PLAYER_DIRECT:
                cut[1] += got[0]
            return got

        def pol(mm, idx, r):
            close("season" if first[0] else "others' turns", snap(mm))
            first[0] = False
            c = last[0]
            busy[0] = True
            try:
                X.expand_policy(mm, idx, r)
            finally:
                busy[0] = False
            now = snap(mm)
            t = name(c, now, idx) if idx in now and idx in c else "war"
            turns.append((idx, idx in front0, t, c[idx]["gold"] if idx in c else 0, now[idx]["gold"] if idx in now else 0, G(mm, idx, M.F_HEADER) - (c[idx]["men"] if idx in c else 0)))
            close(t, now)
        q = s0
        for i in range(1, SEASONS + 1):
            b = zlib.crc32(repr((z["sk"], z["f"], z["s"], z["b"], k, i)).encode())
            rng.seed(b + 1)
            m.rng.seed(b + 2)
            if hasattr(m, "merchant_rng"):
                m.merchant_rng.seed(b + 3)
            first[0], turns[:], book0 = True, [], dict(book)
            P.cap_fief_stats, game.harvest_fief = cap, harvest
            try:
                W.o_step(m, q, rng, pol)
            finally:
                P.cap_fief_stats, game.harvest_fief = o_cap, o_harvest
            close("season" if first[0] else "others' turns", snap(m))
            q = (q + 1) % 4
            if q == 0:
                m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
            h = mine(m)
            R["S"].append(dict(gold=sum(v["gold"] for v in last[0].values()), men=sum(v["men"] for v in last[0].values()), n=len(h), cut=cut[0], harvest=cut[1],
                               book=[[*c, v] for c, v in book.items() if v], turns=list(turns), rate=m.r16(M.GOLD_MEN_HIRE_RATE)))
            if not h or len(h) == len(W.live(m)):
                break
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
        if r["p"]:
            B[r["sk"], r["b"], r["n"], r["k"]][r["arm"]] = r
    for sk in (3, 4):
        for nm, bs in (("under 50%", (0, 1, 2)), ("over 50%", (3, 4))):
            K = [k for k, g in B.items() if k[0] == sk and k[1] in bs and len(g) == 2]
            print(f"\nskill {sk}, {nm}: {len(K)} runs. The extra gold by where it is, % of the present (mean; [median])")
            for H in (1, 2, 4, 8):
                Q = [k for k in K if min(len(B[k][a]["S"]) for a in ("base", "gold")) >= H]
                D, men = C.defaultdict(list), C.defaultdict(list)
                for k in Q:
                    g, b = (B[k][a]["S"][H - 1] for a in ("gold", "base"))
                    x = {(f, t): v for f, t, v in g["book"]}
                    y = {(f, t): v for f, t, v in b["book"]}
                    for c in set(x) | set(y):
                        (D if c[0] == "gold" else men)[c[1]].append((x.get(c, 0) - y.get(c, 0)) / B[k]["gold"]["p"]["cost" if c[0] == "gold" else "men"] * 100)
                    D["= still in the purses"].append((g["gold"] - b["gold"]) / B[k]["gold"]["p"]["cost"] * 100)
                    men["= extra men"].append((g["men"] - b["men"]) / B[k]["gold"]["p"]["men"] * 100)
                f = lambda T: ", ".join(f"{t} {sum(v) / len(Q):+.0f}" + (f" [{st.median(v):+.0f}]" if t[0] == "=" else "") for t, v in sorted(T.items(), key=lambda e: -abs(sum(e[1]))) if abs(sum(v) / len(Q)) >= 1)
                print(f" after {H}: gold: {f(D)}\n          men: {f(men)}")
            for a in ("base", "gold"):
                L = [B[k][a]["S"][-1] for k in K]
                print(f" {a}: the cap took {sum(x['cut'] for x in L) / max(1, sum(x['harvest'] for x in L)):.1%} of the gold harvested in the run; a run loses a median {st.median(x['cut'] / max(1, x['harvest']) for x in L):.1%}, a quarter of them over {st.quantiles([x['cut'] / max(1, x['harvest']) for x in L], n=4)[2]:.1%}")
                T = [t for k in K for t in B[k][a]["S"][0]["turns"] if t[1]]
                c = C.Counter(t[2] for t in T)
                print(f" first season, front fiefs, {a}: " + ", ".join(f"{t} {v / len(T):.0%}" for t, v in c.most_common()))


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "report":
        report(sys.argv[2])
        raise SystemExit
    B, D = pickle.load(open(sys.argv[2], "rb")), int(sys.argv[4])
    J = [(i, a, k, x) for i, x in enumerate(B) for k in range(D) for a in ("base", "gold")]
    with Pool(17) as pool, open(sys.argv[3], "w") as o:
        for r in pool.imap_unordered(cont, J, chunksize=2):
            o.write(json.dumps(r) + "\n")
    report(sys.argv[3])
    print(round(time.time() - t0), "s")
