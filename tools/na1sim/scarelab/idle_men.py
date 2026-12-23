"""Why the extra men of the logistics rule (#167) do not attack: at the start of each of our war seasons every fief's men are put to
the wall that holds them (walls.probe), with and without the rule, on the same boards and dice; and what each fief at its line then did.
idle_men.py run IN.pkl OUT.jsonl WORKERS ARM=FLAGS... | report OUT.jsonl"""
import collections as C, json, pickle, random, statistics as st, sys, time, zlib
from multiprocessing import Pool
sys.path[:0] = [str(__import__("pathlib").Path(__file__).resolve().parents[i]) for i in (2, 0)]
import men_worth as W
import gold_trace as T_
from na1sim import dicerace, expand as X, memmap as M, game, deaths as Dz, walls
SEASONS = 8
G, mine = W.G, W.mine


def why_not(m, S, T, send, led):
    """At S's own turn, holding its line for T with the price and safety walls passed: what stopped it."""
    if not X.war_cap(m, S):
        return "cannot march"
    if G(m, S, M.F_GOLD) < send:
        return "gold"
    if X.gate_blocks(m, S) if X.GATE_SCOPE else not X.LOCAL_GATE and any(not X.quiet(s) for s in X.gate_empire(m, m.fief_owner(S)).values()):
        return "a fief is not safe"
    if X.LOCAL_GATE and X.fief_state(m, S) != X.SAFE:
        return "itself not safe"
    if G(m, S, M.F_RICE) < send:
        return "rice"
    return score_no(m, S, T)


def score_no(m, S, T):
    """Which test of expand._score refuses every candidate of S on T (the furthest any of them got)."""
    from na1sim import forecast, reaction
    goal, strict = X.pocket_targets(m, m.fief_owner(S))
    if goal is not None and strict and T not in goal:
        return "not the planned target"
    own, far = m.fief_owner(S), (0, "no split of men tried on it")
    before = X.gate_empire(m, own) if X.LOCAL_GATE or X.GATE_SCOPE else {}
    cap0 = X.capital_ok(m, own)
    for mv in X.candidates(m, S):
        if mv[0] != T:
            continue
        ok, _ = X._score(m, S, mv)
        if ok:
            got = (9, "attack scores worse than waiting (HOLD_PRICE)" if not X.score(m, S, mv)[0] else "passes now")
        else:
            risky = X.RISK and not X._coming_veto(len(X.owned(m, own))) and X.risk_ok(m, S, T)
            if X.RICE_DAYS and min(mv[2], G(m, S, M.F_RICE), mv[1]) < X.rice_for(min(mv[1], X.war_cap(m, S))):
                got = (1, "rice for the march")
            else:
                with forecast.held(m):
                    if not X.player_war(m, S, *mv):
                        got = (2, "forecast battle lost")
                    else:
                        st = X.gate_empire(m, own)
                        tol = X.RANK[X.tolerance(m, own)]
                        bad = [i for i, x in st.items() if X.grade(x) > ((X.RANK[X.COMING] if risky else tol) if i == T else 0 if i == S else X.RANK[before.get(i, X.SAFE)])]
                        f = m.fief(S)
                        if T in bad:
                            got = (3, "the prize would not hold")
                        elif S in bad:
                            got = (4, "the attacker's own fief would not hold")
                        elif bad:
                            got = (5, "a third fief would not hold")
                        elif not X.capital_ok(m, own) and (cap0 or m.is_capital(S)):
                            got = (6, "the capital's guard")
                        else:
                            got = (7, "rice left as a shield")
        far = max(far, got)
    return far[1]


def logs():
    from na1sim import scare
    d = {k: v for k, v in vars(X).items() if k.endswith("_LOG") and isinstance(v, list) and k not in ("R_LOG", "MIRR_LOG", "ROI_LOG")}
    d.update(HIRES=X.HIRES, ASSIGNS=X.ASSIGNS, SCARE=scare.LOG)
    return d


def cont(a):
    n, arm, fl, (blob, z) = a
    m, s0 = pickle.loads(blob)
    R = dict(n=n, arm=arm, sk=z["sk"], b=z["b"], S=[])
    rng = random.Random(0)

    def play(*_, **__):
        m.season = q = s0
        for j in range(1, SEASONS + 1):
            b = zlib.crc32(repr((z["sk"], z["f"], z["s"], z["b"], 0, j)).encode())      # gold_trace's dice
            rng.seed(b + 1)
            m.rng.seed(b + 2)
            if hasattr(m, "merchant_rng"):
                m.merchant_rng.seed(b + 3)
            rec, busy = {}, [False]

            def pol(mm, i, r):
                own = mine(mm)
                if not rec:
                    me = mm.fief_owner(i)
                    rec.update(q=mm.season, n=len(own), atk=[], F={}, stop={})
                    if mm.season in X.SEASONS:
                        p = walls.probe(mm, me)
                        d = X.front_distance(mm, me)
                        rec.update(r=p["r"], gate=p["gate"], P=[[x["S"], x["T"], x["w"], x.get("mirr"), x["line"], x["send"], x["win"], x["menS"], x["menT"], x["hdr"]] for x in p["pairs"]])
                    rec["F"] = {k: [X.front_distance(mm, me).get(k, 9), G(mm, k, M.F_MEN), X.own_need(mm, k), G(mm, k, M.F_GOLD), G(mm, k, M.F_HEADER)] for k in own}
                best = max((x for x in rec.get("P", []) if x[0] == i and x[2] == "ok" and G(mm, i, M.F_MEN) >= x[4]), key=lambda x: x[3], default=None)
                w = None
                if best:
                    st0 = mm.rng.getstate()
                    w = why_not(mm, i, best[1], best[5], False)
                    mm.rng.setstate(st0)
                nl = len(X.LOGI_LOG)
                me, c = mm.fief_owner(i), T_.snap(mm)
                d = X.front_distance(mm, me).get(i, 9)
                free = c[i]["men"] - (X.capital_line(mm, i) if mm.is_capital(i) else 0)
                base = M.PROVINCE_UNIT_TYPE_PCT + i * 5
                mix, arms, na = [mm.r8(base + j_) for j_ in range(5)], G(mm, i, M.F_ARMS), len(X.ASSIGNS)
                n0, l0 = len(X.LOG), {k: len(v) for k, v in logs().items()}
                X.expand_policy(mm, i, r)
                if len(X.LOG) > n0:
                    rec["atk"].append([X.LOG[-1][2], X.LOG[-1][3], X.LOG[-1][4]])
                elif w:
                    if w == "passes now":       # another rule took the turn first: its command, and the rule that logged it
                        n1 = {k: len(v) for k, v in logs().items()}
                        w += ": " + "+".join(sorted(k for k in n1 if n1[k] > l0[k]) + [T_.name(c, T_.snap(mm), i)])
                    rec["stop"][i] = w
                if len(X.ASSIGNS) > na:        # the mix before and after, and whether the men or arms changed since its last Assign
                    rec.setdefault("asg", []).append([i, X.ASSIGNS[-1][3], mix, [mm.r8(base + j_) for j_ in range(5)], arms, c[i]["men"], G(mm, X.ASSIGNS[-1][3], M.F_MEN)])
                if d and free >= 50:            # men behind the front: what their fief's turn did
                    now = T_.snap(mm)
                    act = T_.name(c, now, i) if i in now else "war"
                    if act != "move men":
                        room = [G(mm, b, M.F_HEADER) - G(mm, b, M.F_MEN) for b in mm.neighbor_rows.get(i, []) if X.front_distance(mm, me).get(b) == d - 1]
                        if c[i]["mor"] < X.reaction_cliff():
                            act = "morale too low to march"
                        elif not room or max(room) < X.MARCH_MIN:
                            act = "next fief full"
                    rec.setdefault("rear", []).append([d, free, act, len(X.LOGI_LOG) > nl])
            W.o_step(m, q, rng, pol)
            if rec:
                R["S"].append(rec)
            q = (q + 1) % 4
            if q == 0:
                m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
            h = mine(m)
            R["end"] = len(h)
            if not h or len(h) == len(W.live(m)):
                break
        return dict(fatal=None)
    Dz.play = play
    try:
        dicerace.run(("c", W.FL % z["sk"] + " " + fl, 0, z["f"], z["s"]))
    finally:
        Dz.play = W.o_play
    return R


def wall_of(P, men, need):
    """The wall holding a front fief's men, from its pairs."""
    fit = [x for x in P if x[2] != "header"]
    if not P:
        return "no target"
    if not fit:
        return "limit: attack + home guard over its cap"
    at = [x for x in fit if men >= x[4]]
    if not at:
        return "short of its line"
    for w, nm in (("ok", "ready"), ("safety", "at the line: leaves a fief unsafe"), ("price", "at the line: priced under growth"), ("staging", "at the line: staging")):
        if any(x[2] == w for x in at):
            return nm


def report(fn):
    L = [json.loads(x) for x in open(fn)]
    arms = sorted({r["arm"] for r in L})
    for sk in (3, 4):
        print(f"\nskill {sk}")
        T = {}
        for a in arms:
            Q = [r for r in L if r["arm"] == a and r["sk"] == sk]
            S = [s for r in Q for s in r["S"] if "P" in s]
            men, fc, stop, free = C.Counter(), C.Counter(), C.Counter(), C.Counter()
            for s in S:
                for i, (d, mn, need, g, h) in s["F"].items():
                    w = "behind the front" if d else wall_of([x for x in s["P"] if x[0] == int(i)], mn, need)
                    if w == "ready":
                        w = "ready: attacked" if any(x[0] == int(i) for x in s["atk"]) else "ready: " + s["stop"].get(i, "changed before its turn")
                    men[w] += mn
                    fc[w] += 1
                    free[w] += max(0, mn - need)
            T[a] = men, fc, free, len(S)
            print(f" {a}: {len(Q)} runs, {len(S)} war seasons, attacks in {sum(bool(s['atk']) for s in S) / len(S):.0%}, {sum(len(s['atk']) for s in S) / len(Q):.2f} a run, fiefs at the end {st.mean(r['end'] for r in Q):.2f}, men {sum(men.values()) / len(S):.0f}, over their home guard {sum(free.values()) / len(S):.0f}, gate shut {sum(s['gate'] for s in S) / len(S):.0%}")
        ks = sorted(set().union(*(T[a][0] for a in arms)), key=lambda k: -T[arms[0]][0][k])
        for a in arms:
            c, n = C.Counter(), C.Counter()
            for r in L:
                if r["arm"] == a and r["sk"] == sk:
                    for s in r["S"]:
                        for d, f, act, lg in s.get("rear", []):
                            c["the rule: " * lg + act] += f
            print(f"  {a}: men behind the front at their fief's turn, by what it did: " + ", ".join(f"{k} {v / max(1, sum(c.values())):.0%}" for k, v in c.most_common(9)))
            sh = [(min((x[4] - x[7] for x in s["P"] if x[2] != "header" and x[7] < x[4]), default=None), sum(max(0, F[1] - F[2]) for F in s["F"].values() if F[0]))
                  for r in L if r["arm"] == a and r["sk"] == sk for s in r["S"] if "P" in s and not s["atk"]]
            sh = [x for x in sh if x[0] is not None]
            print(f"  {a}: seasons without an attack: the fief nearest its line is short a median {st.median(x[0] for x in sh):.0f} men; the free men behind the front would cover it in {sum(x[1] >= x[0] for x in sh) / len(sh):.0%}")
        print("  men a war season (free of the home guard) [fiefs]  " + " | ".join(arms))
        for k in ks:
            print(f"  {k:42}" + " | ".join(f"{T[a][0][k] / T[a][3]:6.0f} ({T[a][2][k] / T[a][3]:5.0f}) [{T[a][1][k] / T[a][3]:.2f}]" for a in arms))


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "report":
        report(sys.argv[2])
        raise SystemExit
    B = pickle.load(open(sys.argv[2], "rb"))
    J = [(i, a.split("=", 1)[0], a.split("=", 1)[1], x) for i, x in enumerate(B) for a in sys.argv[5:]]
    with Pool(int(sys.argv[4])) as pool, open(sys.argv[3], "w") as o:
        for r in pool.imap_unordered(cont, J, chunksize=1):
            o.write(json.dumps(r) + "\n")
    report(sys.argv[3])
    print(round(time.time() - t0), "s")
