"""predlog.py - the planner's predictions beside what happened, and a running total of how far off they are
(Chris, 2026-12-10, #145: *I am concerned about the receding strike lines, this seems to be a problem with our
predictions ... show our projections and actuals ... for things like MIRR and strikes/campaigns, a running total of
how far off our predictions are from what happened*).

Recorded where the prediction is made, on a real turn only (the caller's `live`: trace.Spy's forecast depth 0):
  camp  each campaign plan (expand.switch_plan, #142/#144): the fief f, target T, boom years k, the strike's season
        offset o, so the strike season `when`; and the projection behind it (switch_project's trace: men, gold, rice
        and the line at each season ahead, `traj`).
  mirr  each season's attack line on the empire ledger (expand._empire, as the planner reads it): the striker f, T,
        line, send, shortfall, MIRR, and attack_mirr's own predictions: the strike's offset ka (so `when`), the
        target's men then (proj), the survivors (kept), the win odds (pw) and the odds of holding the prize (ph).
  act   at each turn of a fief with a campaign plan made in the last SWITCH_H seasons: its men, gold, rice and the
        line to each planned T, read as the projection reads them (the start of the fief's turn).
Our battles come from the caller's events (timeline's: the source, the target, men sent, won, and our men left in
the prize). score(game) resolves every prediction; report(games) prints the totals; running(game) gives the
running totals season by season.
From tools/:  py -3.14 -m na1sim.timeline OUT.json --race RACE --arm ARM --pick any:N ;  py -3.14 -m na1sim.predlog OUT.json
"""
import collections
import json
import statistics as st
import sys


def install(R, live):
    """Wrap expand.switch_plan and expand._empire (once a process); predictions go to R["pred"] while it is a list."""
    from . import expand as X, memmap as M
    if getattr(X, "_predlog", False):
        return
    X._predlog = True
    o_sp, o_em = X.switch_plan, X._empire
    t_of = lambda m: m.r16(M.CURRENT_GAME_YEAR) * 4 + m.season

    def switch_plan(m, idx, prev=None):
        new = o_sp(m, idx, prev)
        if new and live() and isinstance(R.get("pred"), list):
            tr = []
            X._sealed(m, lambda: X.switch_project(m, idx, new["T"], new["k"], trace=tr))
            t = t_of(m)
            R["pred"].append(dict(kind="camp", t=t, f=idx, T=new["T"], k=new["k"], o=new["o"], when=t + new["o"],
                                  traj=[list(x[1:]) for x in tr]))
        return new

    def _empire(m, owner):
        e = o_em(m, owner)
        if live() and isinstance(R.get("pred"), list) and owner == R.get("me") and R.get("mirr_t") != e.get("t"):
            R["mirr_t"] = e.get("t")
            a = next((d for d in e.get("lines", []) if d.get("kind") == "attack"), None)
            if a and a.get("pred"):
                p, t = a["pred"], t_of(m)
                R["pred"].append(dict(kind="mirr", t=t, f=a["fief"], T=a["T"], line=a["line"], send=a["send"],
                                      short=a["men"], mirr=round(a["roi"], 4), when=t + p["ka"], proj=p["proj"],
                                      kept=p["kept"], pw=p["pw"], ph=p["ph"]))
        return e
    X.switch_plan, X._empire = switch_plan, _empire


def at_turn(m, idx, R):
    """Before fief idx's turn: its actuals, if it has a campaign plan made in the last SWITCH_H seasons."""
    from . import expand as X, memmap as M
    if not isinstance(R.get("pred"), list):
        return
    t = m.r16(M.CURRENT_GAME_YEAR) * 4 + m.season
    Ts = {p["T"] for p in R["pred"] if p["kind"] == "camp" and p["f"] == idx and t - p["t"] <= X.SWITCH_H}
    if not Ts:
        return
    f, me = m.fief(idx), m.fief_owner(idx)
    tg = set(X.targets(m, idx))
    lines = X._sealed(m, lambda: {T: X.switch_line(m, idx, T, me)[1] for T in Ts if T in tg})
    R["act"].append([t, idx, m.r16(f + M.F_MEN), m.r16(f + M.F_GOLD), m.r16(f + M.F_RICE),
                     {str(T): v for T, v in lines.items()}, m.r16(f + M.F_WEALTH), m.r16(f + M.F_LOYALTY)])


def after_turn(m, idx, R):
    """After fief idx's turn: its men, gold, rice, wealth and loyalty, onto the record at_turn made (#146)."""
    from . import memmap as M
    if not isinstance(R.get("pred"), list) or not R["act"]:
        return
    t = m.r16(M.CURRENT_GAME_YEAR) * 4 + m.season
    a = R["act"][-1]
    if a[0] == t and a[1] == idx and len(a) == 8:
        f = m.fief(idx)
        a += [m.r16(f + o) for o in (M.F_MEN, M.F_GOLD, M.F_RICE, M.F_WEALTH, M.F_LOYALTY)]


def _strikes(g):
    """Our battles: (t, source, target, men sent, won, our men left in the prize)."""
    me = g["me"]
    return [(y * 4 + s, d["a"], d["d"], d["men"], d["won"], d.get("left")) for y, s, k, d in g["events"]
            if k == "battle" and d["ao"] == me]


def score(g):
    """-> dict(camp=[...], mirr=[...], strikes=[...]): each prediction with what happened."""
    S = _strikes(g)
    ours = {x["y"] * 4 + x["s"]: {int(i) for i in x["fiefs"]} for x in g["seasons"]}
    t_end = max(ours) if ours else 0
    act = collections.defaultdict(dict)
    for a in g.get("act", []):
        act[a[1]].setdefault(a[0], tuple(a[2:6]))
    P = g.get("pred", [])
    camp, mirr = [], []
    for i, p in enumerate(P):
        if p["kind"] == "camp":
            hit = next((x for x in S if x[2] == p["T"] and x[0] >= p["t"]), None)
            nxt = next((q for q in P[i + 1:] if q["kind"] == "camp" and q["f"] == p["f"] and q["T"] == p["T"]
                        and q["t"] > p["t"]), None)
            cut = next((x[0] for x in S if x[1] == p["f"] and x[0] >= p["t"]), None)    # its first strike: battle
            dev = []
            for h, x in enumerate(p["traj"]):
                men, gold, rice, line = x[:4]
                if cut is not None and p["t"] + h > cut:
                    break
                a = act[p["f"]].get(p["t"] + h)
                if a:
                    al = a[3].get(str(p["T"]))
                    dev.append([h, a[0] - men, a[1] - gold, a[2] - rice, None if al is None else al - line])
            camp.append(dict(t=p["t"], f=p["f"], T=p["T"], k=p["k"], lead=p["when"] - p["t"], when=p["when"],
                             struck=hit and hit[0], err=hit and hit[0] - p["when"], src=hit and hit[1],
                             fstruck=cut, ferr=None if cut is None else cut - p["when"],    # the fief's first strike, any T
                             recede=nxt and nxt["when"] - p["when"], gap=nxt and nxt["t"] - p["t"], dev=dev,
                             censored=not hit and t_end - p["t"]))
        elif p["kind"] == "mirr":
            hit = next((x for x in S if x[1] == p["f"] and x[2] == p["T"] and x[0] >= p["t"]), None)
            nxt = next((q for q in P[i + 1:] if q["kind"] == "mirr"), None)
            mirr.append(dict(t=p["t"], f=p["f"], T=p["T"], lead=p["when"] - p["t"], when=p["when"],
                             struck=hit and hit[0], err=hit and hit[0] - p["when"],
                             recede=nxt and (nxt["f"], nxt["T"]) == (p["f"], p["T"]) and nxt["when"] - p["when"],
                             line=p["line"], send=p["send"], kept=p["kept"], pw=p["pw"], ph=p["ph"]))
    out = []
    for t, a, d, men, won, left in S:            # each strike against the last MIRR line on it
        p = next((q for q in reversed(P) if q["kind"] == "mirr" and q["f"] == a and q["T"] == d and 0 <= t - q["t"] <= 4),
                 None)                          # a line drawn within the year before it, or the strike is unpriced
        held = (d in ours.get(t + 4, set())) if won and t + 4 <= t_end else None
        out.append(dict(t=t, f=a, T=d, men=men, won=won, left=left, held=held, pred=p and dict(
            age=t - p["t"], send=p["send"], kept=p["kept"], pw=p["pw"], ph=p["ph"], when=p["when"])))
    return dict(camp=camp, mirr=mirr, strikes=out)


def running(g, sc=None):
    """Season by season, the totals so far: [t, camp resolved, camp mean error, mirr resolved, mirr mean error,
    the campaign's recede so far, strikes priced, sum of pw, wins, sum of kept, sum of left, camp plans whose fief
    has struck, their mean error on the fief's first strike at any target] (seasons)."""
    sc = sc or score(g)
    rows = []
    for x in g["seasons"]:
        t = x["y"] * 4 + x["s"]
        c = [p["err"] for p in sc["camp"] if p["struck"] is not None and p["struck"] <= t]
        mm = [p["err"] for p in sc["mirr"] if p["struck"] is not None and p["struck"] <= t]
        rc = sum(p["recede"] for p in sc["camp"] if p["recede"] is not None and p["t"] + p["gap"] <= t)
        k = [s for s in sc["strikes"] if s["t"] <= t and s["pred"] and s["pred"]["pw"] is not None]
        fe = [p["ferr"] for p in sc["camp"] if p["fstruck"] is not None and p["fstruck"] <= t]
        rows.append([t, len(c), round(st.mean(c), 2) if c else None, len(mm), round(st.mean(mm), 2) if mm else None,
                     rc, len(k), round(sum(s["pred"]["pw"] for s in k), 2), sum(s["won"] for s in k),
                     sum(s["pred"]["kept"] for s in k if s["won"] and s["left"] is not None),
                     sum(s["left"] for s in k if s["won"] and s["left"] is not None),
                     len(fe), round(st.mean(fe), 2) if fe else None])
    return rows


def view(g, sc=None):
    """For the stepper: {t: dict(run, camp, mirr, strikes)} for each season t = year * 4 + season. camp: each fief's
    latest plan made in the last 4 seasons and not yet struck, with the first plan on the same T (so how far the
    re-plans have moved the strike), whether it is the empire's striker (the soonest army plan, as campaign_rung
    picks), and its projection against the fief's actuals at its turn this season; mirr: this season's line and
    how far its strike has moved since it was drawn; strikes: this season's battles."""
    sc = sc or score(g)
    P = g.get("pred", [])
    camp = [p for p in P if p["kind"] == "camp"]
    mirr = [p for p in P if p["kind"] == "mirr"]
    act = {(a[0], a[1]): a for a in g.get("act", [])}
    struck = {(p["t"], p["f"], p["T"]): p["struck"] for p in sc["camp"]}
    fstruck = {(p["t"], p["f"], p["T"]): p["fstruck"] for p in sc["camp"]}
    run = {r[0]: r for r in running(g, sc)}
    out = {}
    for x in g["seasons"]:
        t = x["y"] * 4 + x["s"]
        latest = {}
        for p in camp:
            if p["t"] <= t:
                latest[p["f"]] = p
        army = [p for p in latest.values() if p["k"] == 0 and t - p["t"] < 4]
        lead = min(army, key=lambda p: (p["when"], p["f"])) if army else None
        rows = []
        for f, p in sorted(latest.items()):
            s = struck.get((p["t"], f, p["T"]))
            if t - p["t"] >= 4 or (s is not None and s < t):     # re-planned each Fall while the campaign runs
                continue
            first = p
            for q in reversed([q for q in camp if q["f"] == f and q["t"] <= p["t"]]):
                if q["T"] != p["T"]:
                    break
                first = q
            h = t - p["t"]
            a = act.get((t, f))
            rows.append(dict(f=f, T=p["T"], t=p["t"], k=p["k"], when=p["when"], struck=s, moved=p["when"] - first["when"],
                             fstruck=fstruck.get((p["t"], f, p["T"])),
                             plans=sum(1 for q in camp if q["f"] == f and first["t"] <= q["t"] <= p["t"] and q["T"] == p["T"]),
                             striker=p is lead, proj=p["traj"][h] if h < len(p["traj"]) else None,
                             act=a and [a[2], a[3], a[4], a[5].get(str(p["T"]))]))
        m = next((p for p in mirr if p["t"] == t), None)
        mv = None
        if m:
            drawn = m
            for q in reversed([q for q in mirr if q["t"] < t]):
                if (q["f"], q["T"]) != (m["f"], m["T"]) or q["t"] != drawn["t"] - 1:
                    break
                drawn = q
            ms = next((p["struck"] for p in sc["mirr"] if p["t"] == t), None)
            mv = dict(f=m["f"], T=m["T"], when=m["when"], struck=ms, moved=m["when"] - drawn["when"], drawn=drawn["t"],
                      line=m["line"], send=m["send"], short=m["short"], mirr=m["mirr"], pw=m["pw"], ph=m["ph"])
        sk = [s for s in sc["strikes"] if s["t"] == t]
        if rows or mv or sk:
            out[t] = dict(run=run.get(t), camp=rows, mirr=mv, strikes=sk)
    return out


def _m(v):
    """mean (median, the 10th and 90th percentiles: the spread, Chris: *these have variance*, n)"""
    if not v:
        return "     -"
    q = st.quantiles(v, n=10) if len(v) > 1 else [v[0]] * 9
    return f"{st.mean(v):+6.2f} (med {st.median(v):+.0f}, p10 {q[0]:+.0f}, p90 {q[8]:+.0f}, n {len(v)})"


def split(games):
    """#146: each season of a campaign plan's projection, the change in its error split into the turn (what the fief
    did on its turn against what the projection did) and the world (what happened between its turns: the harvest and
    upkeep in a Fall, events, Sends and Moves in, against the projection's step). gap(h+1) - gap(h) = world - turn.
    -> {(phase, season, field): [(turn, world)]}, phase boom (h < 4k) or army, field gold, men, rice, econ."""
    out = collections.defaultdict(list)
    for g in games:
        sc = score(g)
        act = {(a[0], a[1]): a for a in g.get("act", []) if len(a) == 13}
        P = [p for p in g.get("pred", []) if p["kind"] == "camp"]
        for p, s in zip(P, sc["camp"]):
            hs = {x[0] for x in s["dev"]}
            for h in range(len(p["traj"]) - 1):
                x0, x1 = p["traj"][h], p["traj"][h + 1]
                a0, a1 = act.get((p["t"] + h, p["f"])), act.get((p["t"] + h + 1, p["f"]))
                if len(x0) < 11 or not a0 or not a1 or h + 1 not in hs:
                    continue
                ph = "boom" if h < 4 * p["k"] else "army"
                se = (p["t"] + h) % 4
                for fld, ip, ia, ia2 in (("men", 0, 2, 8), ("gold", 1, 3, 9), ("rice", 2, 4, 10)):
                    turn = (a0[ia] - a0[ia2]) - (x0[ip] - x0[6 + ip])            # spent on the turn, actual - projected
                    world = (a1[ia] - a0[ia2]) - (x1[ip] - x0[6 + ip])           # between the turns
                    out[(ph, se, fld)].append((turn, world))
                turn = (a0[6] + a0[7] - a0[11] - a0[12]) - (x0[4] + x0[5] - x0[9] - x0[10])
                world = (a1[6] + a1[7] - a0[11] - a0[12]) - (x1[4] + x1[5] - x0[9] - x0[10])
                out[(ph, se, "econ")].append((-turn, world))                     # econ: the turn's gain, + = actual grew more
    return out


def report_split(games):
    S = split(games)
    names = ("Spring", "Summer", "Fall", "Winter")
    print("== the projection's error, season by season: the turn (actual spend - projected; econ: actual gain - projected)"
          " and the world after it (actual change - projected); the gap grows by world - turn (econ: turn + world)")
    for ph in ("boom", "army"):
        for fld in ("gold", "men", "econ"):
            for se in range(4):
                v = S.get((ph, se, fld))
                if v:
                    print(f"   {ph} {fld:4} {names[se]:6} n {len(v):5}: turn {_m([x[0] for x in v])}; world {_m([x[1] for x in v])}")


def report(games):
    C, Mi, Sk = [], [], []
    for g in games:
        sc = score(g)
        C += sc["camp"]
        Mi += sc["mirr"]
        Sk += sc["strikes"]
    print(f"== campaign plans: {len(C)} in {len(games)} games; strike error = the season T was struck - the predicted"
          f" season (+ = later)")
    for lo, hi in ((0, 3), (4, 7), (8, 11), (12, 19), (20, 99)):
        b = [p for p in C if lo <= p["lead"] <= hi]
        if b:
            print(f"   lead {lo:2}-{hi:2} seasons: {len(b):4} plans, struck {sum(p['struck'] is not None for p in b):4};"
                  f" error {_m([p['err'] for p in b if p['err'] is not None])}")
            print(f"                       the fief's first strike, any target: {_m([p['ferr'] for p in b if p['ferr'] is not None])}")
    r = [p["recede"] for p in C if p["recede"] is not None]
    print(f"   re-plans of the same fief and T: {len(r)}; the predicted strike moved {_m(r)} seasons"
          f" (later {sum(x > 0 for x in r)}, same {sum(x == 0 for x in r)}, sooner {sum(x < 0 for x in r)})")
    print("   the projection against the fief at its turn h seasons on, up to its first strike (actual - projected):")
    for h in (0, 1, 2, 4, 6, 8, 12, 16, 20):
        d = [x for p in C for x in p["dev"] if x[0] == h]
        if d:
            print(f"     h {h:2}: n {len(d):4}  men {_m([x[1] for x in d])}  gold {_m([x[2] for x in d])}"
                  f"  line {_m([x[4] for x in d if x[4] is not None])}")
    print(f"== MIRR attack lines: {len(Mi)} season predictions")
    for lo, hi in ((0, 0), (1, 1), (2, 3), (4, 7), (8, 99)):
        b = [p for p in Mi if lo <= p["lead"] <= hi]
        if b:
            print(f"   lead {lo}-{hi}: {len(b):4}, struck S->T {sum(p['struck'] is not None for p in b):4};"
                  f" error {_m([p['err'] for p in b if p['err'] is not None])}")
    r = [p["recede"] for p in Mi if p["recede"] is not None and p["recede"] is not False]
    print(f"   the same line a season on: {len(r)}; the predicted strike moved {_m(r)}"
          f" (later {sum(x > 0 for x in r)}, same {sum(x == 0 for x in r)}, sooner {sum(x < 0 for x in r)})")
    k = [s for s in Sk if s["pred"] and s["pred"]["pw"] is not None]
    w = [s for s in k if s["won"] and s["left"] is not None]
    h = [s for s in k if s["held"] is not None and s["pred"]["ph"] is not None]
    print(f"== our strikes: {len(Sk)}, priced by a MIRR line {len(k)}: predicted wins {sum(s['pred']['pw'] for s in k):.1f},"
          f" won {sum(s['won'] for s in k)}; men sent - the line's send {_m([s['men'] - s['pred']['send'] for s in k])}")
    print(f"   survivors left in the prize - predicted kept {_m([s['left'] - s['pred']['kept'] for s in w])};"
          f" held a year: predicted {sum(s['pred']['ph'] for s in h):.1f}, held {sum(s['held'] for s in h)} of {len(h)}")


if __name__ == "__main__":
    G = json.load(open(sys.argv[1]))["games"]
    report(G)
    report_split(G)
