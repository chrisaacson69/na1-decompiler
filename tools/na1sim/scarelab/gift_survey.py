"""Do gifts still pay once we are past half the board? (Chris, 2026-12-22, #162). At the start of each season of the preset's games: every
fief's own gift (its gold, IRR and harvest gain), the best attack and what its prize yields; and the gold each season's turns
spent on peasants, men and nothing. By our share of the board's harvest.
Usage: gift_survey.py run OUT.pkl N ROWS.jsonl:SKILL ... | gift_survey.py report OUT.pkl"""
import json, pickle, random, re, statistics as st, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))


def go(j):
    k, f, s, d, end = j
    from na1sim import dicerace, expand as X, memmap as M, trace, walls
    S, cur, o = [], [None], X.expand_policy
    spy = trace.Spy()

    def pol(m, idx, rng):
        key, me = (m.r16(M.CURRENT_GAME_YEAR), m.season), m.fief_owner(idx)
        g = lambda i, a: m.r16(m.fief(i) + a)
        if cur[0] != key:
            cur[0] = key
            own = X.owned(m, me)
            live = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
            if len(own) < len(live):
                hv = {i: X.harvest_value(m, i) for i in live}
                gifts = []
                for i in own:
                    a = X.own_gift(m, i)
                    if a >= X.SEND_MIN and not X.capped(m, i) and g(i, M.F_OUTPUT):
                        dh = X.harvest_value(m, i, [a]) - hv[i]
                        if dh > 0:
                            gifts.append((a, dh, X.own_irr(m, i)))
                p = walls.probe(m, me) if key[1] != 1 else dict(r=X.reinvest_rate(m, me), pairs=[])
                P = [q for q in p["pairs"] if q.get("mirr") is not None]
                b = max(P, key=lambda q: q["mirr"]) if P else None
                S.append(dict(key=key, n=len(own), share=sum(hv[i] for i in own) / max(1, sum(hv.values())), mshare=sum(g(i, M.F_MEN) for i in own) / max(1, sum(g(i, M.F_MEN) for i in live)),
                              r=p["r"], gifts=gifts, rate=m.r16(M.GOLD_MEN_HIRE_RATE) / 10, best=b and (b["mirr"], b["send"], b["line"], hv[b["T"]], g(b["T"], M.F_GOLD) + g(b["T"], M.F_RICE)),
                              good=len([q for q in P if q["mirr"] > p["r"]]), good0=len([q for q in P if q["mirr"] > 0]), priced=len(P), harvest=sum(hv[i] for i in own),
                              gold=sum(g(i, M.F_GOLD) for i in own), hdr=sum(g(i, M.F_HEADER) for i in own), give=0, hire=0, atk=0))
            else:
                S.append(None)
        g0 = g(idx, M.F_GOLD); spy.on, spy.log = True, []
        try:
            o(m, idx, rng)
        finally:
            spy.on = False
        if S[-1]:
            for c in spy.log:
                if c.endswith("(refused)"):
                    continue
                if re.match(r"give \d+ gold to peasants|grow", c):
                    S[-1]["give"] += max(0, g0 - g(idx, M.F_GOLD))
                elif c.startswith("hire"):
                    S[-1]["hire"] += max(0, g0 - g(idx, M.F_GOLD))
                elif c.startswith("attack"):
                    S[-1]["atk"] += 1
    X.expand_policy = pol
    try:
        r = dicerace.run(("x", f"--recover 1 --skill {k}", d, f, s))
    finally:
        X.expand_policy = o
        spy.close()
    return k, r["won"], end, [x for x in S if x]


def report(G):
    med = lambda v: st.median(v) if v else float("nan")
    for by, cuts in (("share", (0, .15, .3, .4, .5, .6, .7, .85, 1.01)),):
        for k in sorted({x[0] for x in G}):
            print(f"\nskill {k}, by our share of the board's harvest (medians a season)")
            print(" share   seasons fiefs | r (best gift)  gift rate, by gold  best attack | attack>r  attack>avg gift  none priced | gold to peasants / men, a season  full | gift: gold per harvest gold; attack: | attacks/war season")
            for a, b in zip(cuts, cuts[1:]):
                Q = [q for x in G if x[0] == k for q in x[3] if a <= q[by] < b]
                W = [q for q in Q if q["key"][1] != 1]
                if len(W) < 20:
                    continue
                avg = lambda q: sum(x[0] * x[2] for x in q["gifts"]) / sum(x[0] for x in q["gifts"]) if q["gifts"] else 0
                B = [q for q in W if q["best"]]
                pay = [sum(x[0] for x in q["gifts"]) / sum(x[1] for x in q["gifts"]) for q in Q if q["gifts"]]
                apay = [q["best"][1] * q["rate"] / max(1, q["best"][3]) for q in B]
                print(f"{a:4.0%}-{min(b, 1):4.0%} {len(Q):6} {med([q['n'] for q in Q]):5} | {med([q['r'] for q in W]):8.3f} {med([avg(q) for q in W if q['gifts']]):15.3f} {med([q['best'][0] for q in B]):16.3f}   | "
                      f"{sum(q['good'] > 0 for q in W) / len(W):7.0%} {sum(q['best'][0] > avg(q) for q in B) / len(W):12.0%} {1 - len(B) / len(W):14.0%}  | "
                      f"{st.mean(q['give'] for q in Q):8.0f} / {st.mean(q['hire'] for q in Q):5.0f} {med([q['gold'] / q['hdr'] for q in Q]):15.0%} | {med(pay):9.1f} {med(apay):12.1f}          | {sum(q['atk'] for q in W) / len(W):.2f}")


if __name__ == "__main__":
    if sys.argv[1] == "run":
        J = []
        for a in sys.argv[4:]:
            p, k = a.rsplit(":", 1)
            R = [r for r in map(json.loads, open(p)) if r["arm"] == "B" and max([y[1] for y in r["yr"]] or [0]) >= 5]
            J += [(int(k), r["f"], r["s"], r["d"], (r["fatal"] or {}).get("cause")) for r in random.Random(2).sample(R, int(sys.argv[3]))]
        with ProcessPoolExecutor(17) as ex:
            G = list(ex.map(go, J))
        pickle.dump(G, open(sys.argv[2], "wb"))
    report(pickle.load(open(sys.argv[2], "rb")))
