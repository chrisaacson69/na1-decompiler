"""Logistics: which fiefs lose gold to the Fall cap, how far from the front, and why the Summer rule (CLAMP_SPEND, #88) does not catch it (#166).
men_worth's boards played on under the preset, SEASONS seasons; one record per fief of ours per Fall, with its four turns before it.
gold_where.py run IN.pkl OUT.jsonl DICE [FLAGS] | report OUT.jsonl"""
import collections as C, json, pickle, random, sys, time, zlib
from multiprocessing import Pool
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parents[i]) for i in (2, 0)]
import men_worth as W
import gold_trace as T
from na1sim import vmprims as P, dicerace, expand as X, memmap as M, game, deaths as Dz
SEASONS = 8
EXTRA = " " + sys.argv[5] if len(sys.argv) > 5 else ""     # an arm's flags
G, mine = W.G, W.mine


def cont(a):
    n, k, (blob, z) = a
    m, s0 = pickle.loads(blob)
    R = dict(n=n, k=k, sk=z["sk"], b=z["b"], falls=[], purse=[])
    rng = random.Random(0)

    def play(*_, **__):
        m.season = s0
        nc = len(X.CONQ)
        busy, cut, got, pre = [False], C.Counter(), {}, {}
        hist = C.defaultdict(list)              # fief -> its turns, newest last
        o_cap, o_h = P.cap_fief_stats, game.harvest_fief
        ours = lambda mm, i: mm is m and not busy[0] and mm.province_ai_state(i) == M.PLAYER_DIRECT

        def cap(mm, i):
            live = ours(mm, i)
            g = G(mm, i, M.F_GOLD) if live else 0
            o_cap(mm, i)
            if live:
                cut[i] += g - G(mm, i, M.F_GOLD)

        def harvest(mm, i, r):
            if ours(mm, i):
                pre[i] = G(mm, i, M.F_GOLD)
            v = o_h(mm, i, r)
            if ours(mm, i):
                got[i] = v[0]
            return v

        def pol(mm, i, r):
            c, nl = T.snap(mm), len(X.CLAMP_LOG)
            busy[0] = True
            try:
                gy, ry = X.harvest_forecast(mm, i)
                hdr, men = G(mm, i, M.F_HEADER), c[i]["men"]
                wg, wr = c[i]["gold"] + gy - men // 2 - hdr, c[i]["rice"] + ry - men // 2 - hdr
                X.expand_policy(mm, i, r)
            finally:
                busy[0] = False
            now = T.snap(mm)
            if i in now:
                hist[i].append(dict(q=mm.season, t=T.name(c, now, i), g0=c[i]["gold"], g1=now[i]["gold"], wg=wg, wr=wr, men=men,
                                    cl=X.CLAMP_LOG[-1][2] if len(X.CLAMP_LOG) > nl else None))
        q = s0
        for j in range(1, SEASONS + 1):
            b = zlib.crc32(repr((z["sk"], z["f"], z["s"], z["b"], k, j)).encode())      # gold_trace's dice
            rng.seed(b + 1)
            m.rng.seed(b + 2)
            if hasattr(m, "merchant_rng"):
                m.merchant_rng.seed(b + 3)
            cut.clear(), got.clear(), pre.clear()
            own = mine(m)
            d = X.front_distance(m, m.fief_owner(own[0]))
            R["purse"].append([[d.get(i, 9), G(m, i, M.F_GOLD), G(m, i, M.F_MEN), G(m, i, M.F_HEADER), G(m, i, M.F_MORALE), G(m, i, M.F_SKILL)] for i in own])
            h0 = {i: list(v) for i, v in hist.items()}
            P.cap_fief_stats, game.harvest_fief = cap, harvest
            try:
                W.o_step(m, q, rng, pol)
            finally:
                P.cap_fief_stats, game.harvest_fief = o_cap, o_h
            if got:
                R["falls"].append([dict(i=i, d=d.get(i, 9), cut=cut[i], got=got[i], pre=pre[i], hdr=G(m, i, M.F_HEADER), hist=h0.get(i, [])[-4:]) for i in got])
            q = (q + 1) % 4
            if q == 0:
                m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
            h = mine(m)
            if not h or len(h) == len(W.live(m)):
                break
        R["wars"] = [[c[4], bool(c[5])] for c in X.CONQ[nc:]]     # our attacks: men sent, won
        return dict(fatal=None)
    Dz.play = play
    try:
        dicerace.run(("c", W.FL % z["sk"] + EXTRA, 0, z["f"], z["s"]))
    finally:
        Dz.play = W.o_play
    return R


def report(fn):
    L = [json.loads(x) for x in open(fn)]
    D = lambda d: "front" if d == 0 else "1 back" if d == 1 else "2+ back"
    for sk in (3, 4):
        for nm, bs in (("under 50%", (0, 1, 2)), ("over 50%", (3, 4))):
            Q = [r for r in L if r["sk"] == sk and r["b"] in bs]
            F = [f for r in Q for y in r["falls"] for f in y if f["hist"] and f["hist"][-1]["q"] == 1]
            cut, tot, har = sum(f["cut"] for f in F), C.Counter(), sum(f["got"] for f in F)
            p = lambda c: ", ".join(f"{k} {v / max(1, cut):.0%}" for k, v in c.most_common(9))
            print(f"\nskill {sk}, {nm}: {len(Q)} runs, {len(F)} fief-Falls; the cap took {cut} of {har} ({cut / max(1, har):.1%})")
            if not F:
                continue
            by, n, why, last, tn = C.Counter(), C.Counter(), C.Counter(), C.Counter(), C.Counter()
            late = err = 0
            for f in F:
                s = f["hist"][-1]
                by[D(f["d"])] += f["cut"]
                n[D(f["d"])] += 1
                if not f["cut"]:
                    continue
                tn[D(f["d"]) + ": " + s["t"]] += f["cut"]
                a = min(f["cut"], max(0, f["pre"] - s["g1"]))       # arrived after its own Summer turn
                late += a
                x = f["cut"] - a
                w = ("rule spent, rest over" if s["cl"] in ("hire", "gift", "morale-gold") else "rule used on rice" if s["cl"]
                     else "forecast under the cap" if s["wg"] < X.SEND_MIN else "another command took the turn")
                why[w] += x
            print("  fief-Falls by distance: " + ", ".join(f"{k} {v / len(F):.0%}" for k, v in n.most_common()))
            print("  lost by distance: " + p(by))
            print(f"  lost, why: arrived after its Summer turn {late / max(1, cut):.0%}, " + p(why))
            print("  lost, by its Summer turn: " + p(tn))
            Y = [f for f in F if f["cut"] and len(f["hist"]) == 4]
            yc = sum(f["cut"] for f in Y)
            u = C.Counter()
            for f in Y:
                u[sum(h["t"] in ("no gold used", "move men", "sell rice") for h in f["hist"])] += f["cut"]
            print(f"  lost with a full year seen ({len(Y)} fief-Falls), by how many of the 4 turns spent no gold: " + ", ".join(f"{k}: {v / max(1, yc):.0%}" for k, v in sorted(u.items())))
            g, mn, hd = C.Counter(), C.Counter(), C.Counter()
            for r in Q:
                for s in r["purse"]:
                    for d, a, b, h, *_ in s:
                        g[D(d)] += a
                        mn[D(d)] += b
                        hd[D(d)] += h
            print("  gold held / men held / header, by distance: " + ", ".join(f"{k} {g[k] / sum(g.values()):.0%} / {mn[k] / sum(mn.values()):.0%} / {hd[k] / sum(hd.values()):.0%}" for k in ("front", "1 back", "2+ back"))
                  + f" | front gold is {g['front'] / max(1, hd['front']):.0%} of its header, men {mn['front'] / max(1, hd['front']):.0%}")
            # could the front have taken it? its room for gold just before each harvest that lost some
            tk = rm = 0
            for r in Q:
                for y in r["falls"]:
                    back = sum(f["cut"] for f in y if f["d"])
                    room = sum(max(0, f["hdr"] - f["pre"] - f["got"]) for f in y if not f["d"])
                    tk += min(back, room)
                    rm += back
            print(f"  of the gold lost behind the front, {tk / max(1, rm):.0%} would still have fitted in the front's purses through the harvest")


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "report":
        report(sys.argv[2])
        raise SystemExit
    B, K = pickle.load(open(sys.argv[2], "rb")), int(sys.argv[4])
    J = [(i, k, x) for i, x in enumerate(B) for k in range(K)]
    with Pool(17) as pool, open(sys.argv[3], "w") as o:
        for r in pool.imap_unordered(cont, J, chunksize=2):
            o.write(json.dumps(r) + "\n")
    report(sys.argv[3])
    print(round(time.time() - t0), "s")
