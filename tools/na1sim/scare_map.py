"""Where the board allows a scare, and what one costs beside an invasion (#161; Chris, 2026-12-22: *I need to know when
the map even allows the possibility, and when those possible attacks now meet the retreat condition*).

read(m, owner) -> one row for each pair (S ours, T an enemy neighbour), put to the conditions in Chris's order. `at` is the
first one that fails:
  lord     no lord to scare: T is not an AI clan's capital
  retreat  he has nowhere to go: his clan holds no other fief bordering T ($A84D)
  far      the entry strip is over scare.ODDS_STEPS steps from a cell beside the castle (never worked from there)
  huddle   the force that scares him also outweighs him, so his units close up round him ($8EF5): no size fits
  men      short of the men, one left at home
  gold     short of the gold (War carries gold = men; 30 more while the 3/95/2 split is not assigned)
  open     it can be tried
Numbers: D his garrison, cmd his commander's men as a player would guess them (scare.BLIND's rule: View hides the split),
least = the fewest men whose cavalry passes 2 x cmd, need = least with scare.MARGIN on it (capped by most), most = the most
that still scatter him, inv = the men a full invasion takes to win (expand.fought_need), short / gshort = men / gold missing.
With price=K also, for one or two sizes (need, and the most we can send that still scatters him): p0 / ph = the share of
fights on copies that worked against the usual split / a heavy one (50%+ in the commander), p = both weighed by heavy
(scare.heavy, the chance of it: View hides it), exposed = AI neighbours that could take home behind it, and mirr =
expand.attack_mirr given the scare's own men, odds and survivors (his garrison joins ours, $E03C), and the risk to home (_mirr). send / p / mirr of the row
are the better size's; imirr is the same formula for the invasion, r the best rate at home.
Nothing in the game is moved: it all runs on copies.
"""
import pickle

from . import expand as X, memmap as M, reaction, scare

HOME = (.01, .65, .82, .91)     # home lost in the strike's own season, by the AI neighbours `exposed` counts (ledger #161)
GATES = ("lord", "retreat", "far", "huddle", "men", "gold", "open")


def _flags(**kw):
    old = {k: getattr(scare, k) for k in kw}
    for k, v in kw.items():
        setattr(scare, k, v)
    return old


def row(m, S, T):
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    fs, D = m.fief(S), m.r16(m.fief(T) + M.F_MEN)
    out = dict(S=S, T=T, D=D, steps=scare.routes().get((S, T), 99), inv=X.fought_need(m, T, S), men=m.r16(fs + M.F_MEN),
               gold=m.r16(fs + M.F_GOLD), header=m.r16(fs + M.F_HEADER))
    lord = m.fief_owner(T)
    if m.province_ai_state(T) != 0 or not m.is_capital(T):
        return dict(out, at="lord")
    if not any(b < n and b != T and m.fief_owner(b) == lord and m.province_ai_state(b) != M.EMPTY for b in m.neighbor_rows.get(T, [])):
        return dict(out, at="retreat")
    real = scare._believe(m, T)
    most, cmd = scare.limits(m, S, T)
    for j, v in enumerate(real):
        m.w8(M.PROVINCE_UNIT_TYPE_PCT + T * 5 + j, v)
    split, cap = scare.split_for(m, S), 8 * D + 50
    least = next(k for k in range(2, cap) if scare.deal(k, split)[1] > 2 * cmd)
    need = max(least, min(most, next(k for k in range(least, cap) if scare.deal(k, split)[1] >= 2 * cmd * scare.MARGIN)))
    fee = 0 if scare.split_ready(m, S) else 30
    out.update(cmd=cmd, least=least, need=need, most=most, short=max(0, need + 1 - out["men"]),
               gshort=max(0, need + fee - out["gold"]), assign=int(fee > 0))
    out["at"] = ("far" if out["steps"] > scare.ODDS_STEPS else "huddle" if least > most else "men" if out["short"]
                 else "gold" if out["gshort"] else "open")
    return out


def _price(m, owner, x, k):
    """The odds and the rates of a row that has passed the huddle test, its missing men and gold given to it."""
    from . import scare_ev
    S, T = x["S"], x["T"]
    c = pickle.loads(pickle.dumps(m))
    f = c.fief(S)
    c.w16(f + M.F_MEN, max(x["men"], x["need"] + 1))
    c.w16(f + M.F_GOLD, max(x["gold"], x["need"] + 30))
    x["heavy"] = h = round(scare.heavy(c, T), 3)
    big = min(x["most"], x["men"] - 1, x["gold"] - 30 * x["assign"])
    won = lambda men, n, split=None: sum(w for _, w in scare.fights(c, S, T, men, n, split)) / n
    r, bill = X.reinvest_rate(m, owner), X.army_bill(m, owner)[0]
    x["r"], x["sizes"] = round(r, 4), []
    q = X.attack_mirr(m, owner, S, T, bill, r)
    x["imirr"], x["ipw"], x["ikept"] = (round(q["mirr"], 4), q["pw"], q["kept"]) if q else (None, None, None)
    x["isend"], x["iline"] = (q["send"], q["line"]) if q else X._stage_line(m, S, T, owner)
    old = _flags(BLIND=1)
    try:
        sizes = [x["need"]] + [big] * (big > 1.1 * x["need"])
        if scare.HEAVY_SIZE and h:
            hv = next(k for k in range(2, 8 * x["D"] + 50) if scare.deal(k, scare.split_for(m, S))[1] > 2 * x["D"] * scare.HEAVY_SIZE // 100)
            if 1.1 * x["need"] < hv < big / 1.1:
                sizes.append(hv)
        for men in sizes:
            z = dict(men=men, p0=won(men, k), ph=won(men, k if scare.HEAVY_DRAW else max(2, k // 2), scare_ev.HEAVY) if h else None,
                     exposed=scare.exposed(c, S, T, men))
            z["p"] = round((1 - h) * z["p0"] + h * (z["ph"] or 0), 3)
            z["mirr"], z["ka"] = _mirr(m, owner, x, men, z["p"], bill, r, z["exposed"])
            x["sizes"].append(z)
    finally:
        _flags(**old)
    z = max(x["sizes"], key=lambda z: -9 if z["mirr"] is None else z["mirr"])
    x.update(send=z["men"], p=z["p"], mirr=z["mirr"], ka=z["ka"], exposed=z["exposed"])


def _mirr(m, owner, x, men, p, bill, r, exposed):
    """expand.attack_mirr with the scare's own men, odds and survivors in it. Home is lost HOME[exposed] of the time, won or
    not; when it is our only fief a lost battle then ends the game, priced as expand.GAME_P does: P(win) x the whole board's
    harvest annuity (P(win): scare_ev's fit for this board)."""
    from . import scare_ev
    S, risk = x["S"], HOME[min(exposed, 3)]
    p = min(p, .99)
    src = X.harvest_value(m, S) * X._tail(m, r, owner) + max(0, x["men"] - men) * (m.r16(M.GOLD_MEN_HIRE_RATE) or 50) / 10
    end = 0
    if len(X.owned(m, owner)) == 1:
        live = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
        end = scare_ev.worth(m, "p", False) * sum(X.harvest_value(m, i) for i in live) * X._tail(m, r, owner)
    lost = max(risk, X.RISK_ROUND3[1])
    home = (p * risk * src + (1 - p) * lost * (src + end)) / ((1 - p) * max(1, src))
    names = ("_stage_line", "keep_at", "p_win", "p_win_m", "strike_season", "GATE_ODDS", "RISK_ROUND3")
    keep, season = {a: getattr(X, a) for a in names}, X.strike_season

    def when(m_, o, s, line):                   # an Assign is a season's command of its own
        t = season(m_, o, s, line)
        if t == 0 and x["assign"]:
            t = next(j for j in range(1, 5) if (m_.season + j) % 4 in X.SEASONS)
        return t
    try:
        X._stage_line = lambda *_: (men, men + 1)
        X.keep_at = lambda *_: 1 + x["D"] / men
        X.p_win = X.p_win_m = lambda *_: p
        X.strike_season, X.GATE_ODDS, X.RISK_ROUND3 = when, False, (X.RISK_ROUND3[0], home)
        q = X.attack_mirr(m, owner, x["S"], x["T"], bill, r)
    finally:
        for a, v in keep.items():
            setattr(X, a, v)
    return (round(q["mirr"], 4), q["ka"]) if q else (None, None)


def read(m, owner, price=0, only=None, steps=99):
    """only: from this fief, on its turn (else every fief of ours, at a season's start); steps: price no longer route."""
    c = pickle.loads(pickle.dumps(m))
    c.acted = set(getattr(m, "acted", ())) if only is not None else set()
    logs = [(v, len(v)) for d in (vars(X), vars(scare)) for k, v in d.items() if isinstance(v, list) and k.isupper()]

    def go():
        out = [row(c, S, T) for S in ([only] if only is not None else X.owned(c, owner)) for T in reaction.enemy_neighbours(c, S)]
        for x in out:
            if price and x["at"] in ("men", "gold", "open") and x["steps"] <= steps:
                if only is not None and (x["at"] != "open" or x["assign"] or m.season not in X.SEASONS):
                    c.acted = set()             # it would come in a later season: everyone acts before it
                _price(c, owner, x, price)
        return out
    try:
        return X._sealed(c, go)
    finally:
        for v, n in logs:                       # the copies' battles are not the game's
            del v[n:]


def text(x, names=None):
    nm = (lambda i: names[i]) if names else str
    s = f"{nm(x['S'])} -> {nm(x['T'])}: "
    if "need" not in x:
        return s + dict(lord="no lord there", retreat="he has nowhere to flee")[x["at"]]
    s += (f"{x['steps']} steps, garrison {x['D']}, scare {x['need']} (least {x['least']}, most {x['most']}), invade {x['inv']}; "
          f"we have {x['men']} men {x['gold']} gold: {x['at']}")
    if "p" in x:
        s += f"; send {x['send']}: odds {x['p']:.0%}, MIRR {x['mirr']} against {x['imirr']} invading (r {x['r']}), {x['exposed']} could take home"
    return s
