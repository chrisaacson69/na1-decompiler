"""What are men in hand worth, against the same gold given to the peasants? (#164; Chris: *men are only as good to win fiefs*.)
men_worth.py save OUT.pkl SKILLS SEEDS(first:n)      preset games; one board a band of our harvest share, at a random season
men_worth.py run IN.pkl OUT.jsonl DICE [PER_CELL [ARMS]]    the same boards and dice resumed YEARS under the preset, after one present:
    base  nothing          front  PCT percent more men, spread over the front fiefs by the room they have
    gold  their price in the same fiefs, for the preset to spend      gift  their price given to the peasants where it raises the harvest most
    Also, on each board: the attacks that clear the planner's bar with and without the men (walls.probe).
men_worth.py report OUT.jsonl"""
import collections as C, json, pickle, random, statistics as st, sys, time, zlib
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, expand as X, memmap as M, game, deaths as Dz, policy, vmprims as P, walls
PCT, GIFTS, YEARS, FL = 30, 4, 6, "--recover 1 --skill %d"
CUTS = (.12, .25, .4, .5, .65, .85)
ARMS = ("base", "front", "gold", "gift")
o_step, o_play = game.step_season, Dz.play
G = lambda m, i, o: m.r16(m.fief(i) + o)
live = lambda m: [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
mine = lambda m: [i for i in live(m) if m.province_ai_state(i) == M.PLAYER_DIRECT]


def share(m):
    hv = {i: X.harvest_value(m, i) for i in live(m)}
    return sum(hv[i] for i in mine(m)) / max(1, sum(hv.values()))


class Stop(BaseException):
    pass


def save(t):
    k, f, s = t
    seen, out, coin = set(), [], random.Random(f"{t}")

    def step(m, q, rng, pol=None):
        if len(seen) < len(CUTS) - 1 and mine(m) and coin.random() < .3:
            x = share(m)
            b = next((j for j in range(len(CUTS) - 1) if CUTS[j] <= x < CUTS[j + 1]), None)
            if b is not None and b not in seen:
                seen.add(b)
                out.append((pickle.dumps((m, q)), dict(sk=k, f=f, s=s, b=b, share=round(x, 3), y=m.r16(M.CURRENT_GAME_YEAR), q=q, n=len(mine(m)))))
        return o_step(m, q, rng, pol)
    game.step_season = step
    try:
        dicerace.run(("P", FL % k, 0, f, s))
    finally:
        game.step_season = o_step
    return out


def pay(m, i, cost):
    m.w16(m.fief(i) + M.F_GOLD, min(65535, G(m, i, M.F_GOLD) + cost))


def present(m, arm):
    """PCT percent more men than we have, spread over the front fiefs by their room under the header, or their price in gold.
    -> dict of what was given, or None when the front has no room."""
    own = mine(m)
    d = X.front_distance(m, m.fief_owner(own[0]))
    room = {i: G(m, i, M.F_HEADER) - G(m, i, M.F_MEN) for i in own if d.get(i) == 0 and G(m, i, M.F_MEN)}
    room = {i: v for i, v in room.items() if v > 0}
    want = sum(G(m, i, M.F_MEN) for i in own) * PCT // 100
    if want < 10 or sum(room.values()) < want:
        return None
    each = {i: want * v // sum(room.values()) for i, v in room.items()}
    rate, sel = m.r16(M.GOLD_MEN_HIRE_RATE) or 50, m.selected
    price = {i: -(-n * rate // 10) for i, n in each.items()}
    got, cost = 0, sum(price.values())
    if arm == "front":
        for i, n in each.items():
            n0, g = G(m, i, M.F_MEN), G(m, i, M.F_GOLD)
            pay(m, i, price[i] + 1)
            m.selected = i
            P.effect_hire_men(m, m.fief(i), n)
            m.w16(m.fief(i) + M.F_GOLD, g)
            got += G(m, i, M.F_MEN) - n0
    elif arm == "gold":
        # no fief over its header: the season's cap would take the rest before any command (#165). What does not fit goes to the others
        free = {i: max(0, G(m, i, M.F_HEADER) - G(m, i, M.F_GOLD)) for i in own}
        left = cost
        for i in list(each) + [i for i in sorted(own, key=lambda i: d.get(i, 9)) if i not in each]:
            x = min(left, free[i], price[i]) if i in each else min(left, free[i])
            pay(m, i, x)
            free[i] -= x
            left -= x
        for i in each:
            x = min(left, free[i])
            pay(m, i, x)
            left -= x
        got = cost - left
    elif arm == "gift":                 # in GIFTS equal Gives, each where it raises the harvest most
        for _ in range(GIFTS):
            c = cost // GIFTS
            v = {i: X.harvest_value(m, i, [c]) - X.harvest_value(m, i) for i in own}
            i = max(v, key=v.get)
            h0, g = X.harvest_value(m, i), G(m, i, M.F_GOLD)
            pay(m, i, c + 1)
            m.selected = i
            P.driver_give(m, True, True, c)
            m.w16(m.fief(i) + M.F_GOLD, g)
            got += X.harvest_value(m, i) - h0
    m.selected = sel
    return dict(men=want, got=round(got), cost=cost)


def ok(m):
    Q = walls.probe(m, m.fief_owner(mine(m)[0]))
    return [sum(q["w"] == "ok" for q in Q["pairs"]), max([q["mirr"] for q in Q["pairs"] if q.get("mirr") is not None] or [-1]), Q["r"], len({q["T"] for q in Q["pairs"] if q["w"] == "ok"})]


def cont(a):
    n, arm, k, (blob, z) = a
    m, s0 = pickle.loads(blob)
    R = dict({**z, "held": z["n"]}, n=n, arm=arm, k=k)
    rng = random.Random(0)

    def play(*_, **__):
        m.season = s0
        me = m.fief_owner(mine(m)[0])
        acted = pickle.dumps(m.acted)
        p = present(m, arm)
        m.acted = pickle.loads(acted)
        R["p"] = p
        if p is None:
            return dict(fatal=None)
        if k == 0:
            R["ok"] = ok(m)
        q, tr = s0, []
        for i in range(1, 4 * YEARS + 1):
            b = zlib.crc32(repr((z["sk"], z["f"], z["s"], z["b"], k, i)).encode())
            rng.seed(b + 1)
            m.rng.seed(b + 2)
            if hasattr(m, "merchant_rng"):
                m.merchant_rng.seed(b + 3)
            o_step(m, q, rng, lambda *x: X.expand_policy(*x))
            q = (q + 1) % 4
            if q == 0:
                m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
            h, L = mine(m), live(m)
            men = sum(G(m, j, M.F_MEN) for j in h)
            tr.append((len(h), len(L), men))
            if len(h) == len(L):
                R["won"] = i
                break
            if not h:
                break
        R["tr"] = tr
        return dict(fatal=None)
    Dz.play = play
    try:
        dicerace.run(("c", FL % z["sk"], 0, z["f"], z["s"]))
    finally:
        Dz.play = o_play
    return R


def report(fn):
    B = C.defaultdict(dict)
    for r in map(json.loads, open(fn)):
        if r["p"]:
            B[r["sk"], r["b"], r["n"]][r["arm"], r["k"]] = r

    def at(r, i):                       # share of the live fiefs held i seasons on (1 once won, 0 once out)
        t = r["tr"]
        return (t[i - 1][0] if i <= len(t) else t[-1][0]) / t[min(i, len(t)) - 1][1] * 17
    VAL = [(f"+{y}y", lambda r, y=y: at(r, 4 * y)) for y in (1, 2, 3, 6)]
    VAL += [("fief-years", lambda r: sum(at(r, i) for i in range(1, 4 * YEARS + 1)) / 4), ("won%", lambda r: 100 * bool(r.get("won")))]

    def line(tag, keys, a, b):
        s, nn = "", 0
        for nm, fn in VAL:
            d = []
            for key in keys:
                g = B[key]
                x = [fn(g[a, k]) - fn(g[b, k]) for (c, k) in g if c == a and (b, k) in g]
                if x:
                    d.append(st.mean(x))
            nn = len(d)
            if nn < 5:
                return
            se = st.stdev(d) / nn ** .5
            s += f" | {nm} {st.mean(d):+.2f} ({st.mean(d) / se if se else 0:+.1f})"
        print(f"{tag:18} {a:5} - {b:5} {nn:3}{s}")
    PAIRS = (("front", "base"), ("gold", "base"), ("gift", "base"), ("front", "gift"), ("front", "gold"))
    print("fiefs (of 17) gained by the present, (z by board)")
    for sk in sorted({k[0] for k in B}):
        for tag, bs in [(f"{CUTS[b]:.0%}-{CUTS[b + 1]:.0%}", {b}) for b in range(len(CUTS) - 1)] + [("under 50%", {0, 1, 2}), ("over 50%", {3, 4}), ("all", set(range(5)))]:
            keys = [k for k in B if k[0] == sk and k[1] in bs]
            for a, b in PAIRS:
                line(f"skill {sk} {tag}", keys, a, b)
            O = [{a: B[k][a, 0]["ok"] for a in ARMS if (a, 0) in B[k]} for k in keys]
            if O:
                c = [B[k]["base", 0]["p"]["cost"] for k in keys]
                h = [B[k]["gift", 0]["p"]["got"] for k in keys]
                mean = lambda a, j: st.mean(o[a][j] for o in O if a in o) if any(a in o for o in O) else float("nan")
                print(f"{'':18} price {st.median(c):.0f} g, the gift adds {st.median(h):.0f} a harvest | targets over the bar: "
                      + ", ".join(f"{a} {mean(a, 3):.2f}" for a in ARMS) + " | none over it: "
                      + ", ".join(f"{a} {st.mean([o[a][3] == 0 for o in O if a in o] or [0]):.0%}" for a in ARMS) + "\n")


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "report":
        report(sys.argv[2])
        raise SystemExit
    with Pool(17) as pool:
        if sys.argv[1] == "save":
            a, n = map(int, sys.argv[4].split(":"))
            J = [(k, f, s) for k in map(int, sys.argv[3].split(",")) for s in range(a, a + n) for f in dicerace.FIEFS]
            B = [x for g in pool.imap(save, J, chunksize=1) for x in g]
            pickle.dump(B, open(sys.argv[2], "wb"))
            print(len(J), "games", sorted(C.Counter((z["sk"], z["b"]) for _, z in B).items()))
        else:
            B, D = pickle.load(open(sys.argv[2], "rb")), int(sys.argv[4])
            cap, got, J = int(sys.argv[5]) if len(sys.argv) > 5 else 10 ** 9, C.Counter(), []
            for i, x in enumerate(B):
                c = x[1]["sk"], x[1]["b"]
                got[c] += 1
                if got[c] <= cap:
                    J += [(i, a, k, x) for k in range(D) for a in (sys.argv[6].split(",") if len(sys.argv) > 6 else ARMS)]
            with open(sys.argv[3], "w") as o:
                for r in pool.imap_unordered(cont, J, chunksize=2):
                    o.write(json.dumps(r) + "\n")
            if len(sys.argv) <= 6:
                report(sys.argv[3])
    print(round(time.time() - t0), "s")
