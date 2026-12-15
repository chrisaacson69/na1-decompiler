"""One game, season by season, every fief: the board and each of the player's decisions, for stepping
through where the empire stalls (Chris, 2026-11-17: "I want to step through some games").

  py -3.14 -m na1sim.trace FIEF SEED OUT.json [--years 70] [long_game flags: --skill 2 --preset best ...]

Reuses long_game.one unchanged (the same player, flags and setup), wrapping expand.expand_policy to
record, at each of the player's turns:
  - the board at the start of the season: every fief's owner, men, gold, rice, wealth, loyalty, town,
    output, header, morale, capital, and its harvest yield (gold, rice: _harvest);
  - for the fief whose turn it is: its state (SAFE/HUNTABLE/COMING), its own line (own_need), whether
    the economy has topped out (capped), the command it took and which rule took it (attack, assign,
    stage/combine/depot move or send, strike/gate/topped hire, else the reader's season: grow, hire,
    other), and its cheapest target: the men sent to take it and hold it (hold-sized, as #62/#63), the
    line with its own line on top, the shortfall in men, and the gold to close it (hire + the War gold).
  - the commands the turn actually issued (`cmd`, Spy: give, tax, train, buy/sell rice, hire, grow, build, dam,
    loan, send, move, assign), so "other" is spelled out;
  - once a season (#123, na1sim.walls.probe): r and every (our fief, enemy neighbour) pair's wall (price,
    safety, ok, header, staging), MIRR, and its line split into win (men to win), send (to hold the prize) and keep.
The output is one JSON file; the "NA1 Season Stepper" artifact (claude.ai, private) steps through it.
"""
import argparse
import json

from . import long_game as L, expand as X, memmap as M, loader, deaths

FIELDS = (M.F_MEN, M.F_GOLD, M.F_RICE, M.F_WEALTH, M.F_LOYALTY, M.F_TOWN, M.F_OUTPUT, M.F_HEADER, M.F_MORALE)


class Spy:
    """The commands a player turn actually issued (Chris, 2026-12-01: *too many "other" commands; spell them
    out*). The command primitives are wrapped where every caller looks them up (vmprims as P, policy, expand),
    and a call counts only while the player's turn is running and no forecast.held is open (the pricing and
    the forecasts run the same primitives on a board they throw away). -> `cmd`: the turn's commands as text."""

    def __init__(self):
        from . import forecast, policy, vmprims as P
        self.on, self.depth, self.log, self.undo = False, 0, [], []
        o_held = forecast.held

        import contextlib

        @contextlib.contextmanager
        def held(m):
            self.depth += 1
            try:
                with o_held(m) as x:
                    yield x
            finally:
                self.depth -= 1
        self._patch(forecast, "held", held)
        o_after = policy.harvest_after             # snapshots memory itself (not forecast.held): its trial

        def harvest_after(*a, **k):                # rice buys are asks, not commands (Mikawa 7001, Fall 1561)
            self.depth += 1
            try:
                return o_after(*a, **k)
            finally:
                self.depth -= 1
        self._patch(policy, "harvest_after", harvest_after)
        name = lambda m, j: (getattr(self, "names", None) or {}).get(j, str(j))
        give = lambda m, to_p, gold, amount: f"give {amount} {'gold' if gold else 'rice'} to {'peasants' if to_p else 'men'}"
        self._spy(P, "driver_give", give, ok=lambda r: r)
        self._spy(P, "driver_train", lambda m: "train", ok=lambda r: r)
        self._spy(P, "driver_assign", lambda m, i, split: f"assign {list(split)}", ok=lambda r: r)
        self._spy(P, "effect_sell_rice_for_gold", lambda m, rice: f"sell {rice} rice")
        self._spy(P, "effect_buy_rice", lambda m, f, amount: f"buy rice ({amount} gold)")
        self._spy(P, "effect_hire_men", lambda m, f, amount: f"hire {amount}", ok=lambda r: r)
        self._spy(P, "effect_grow", lambda m, f, amount: f"grow {amount}")
        self._spy(P, "effect_build", lambda m, f, amount: f"build {amount}")
        self._spy(P, "effect_dam", lambda m, f: "dam")
        self._spy(policy, "set_tax", lambda m, i, t: f"tax {m.r8(M.FIEF_TAX_RATE + i)} to {t}")
        self._spy(policy, "take_loan", lambda m, i, amount=None: "loan", ok=lambda r: r)
        self._spy(X, "send", lambda m, s, d, rice, gold: f"send {rice} rice {gold} gold to {name(m, d)}", ok=lambda r: any(r))
        self._spy(X, "player_war", lambda m, i, t, men, rice, led=False, rng=None, fought=None:
                  f"attack {name(m, t)} with {men}")
        self._spy(X, "move_men", lambda m, s, d, men, lead=False: f"move {men} men to {name(m, d)}", ok=lambda r: r)

    def _patch(self, mod, attr, fn):
        self.undo.append((mod, attr, getattr(mod, attr)))
        setattr(mod, attr, fn)

    def _spy(self, mod, attr, say, ok=lambda r: True):
        orig = getattr(mod, attr)

        def wrapped(*a, **k):
            live = self.on and not self.depth
            text = say(*a, **k) if live else None     # read before the call (the tax shows its old rate)
            r = orig(*a, **k)
            if live:
                self.log.append(text if ok(r) else text + " (refused)")
            return r
        self._patch(mod, attr, wrapped)

    def close(self):
        for mod, attr, fn in reversed(self.undo):
            setattr(mod, attr, fn)


def _harvest(m, i):
    """Fief i's harvest yield from the board as it stands: the (gold, rice) the harvest formula gives
    (game.harvest_fief: the marks re-seeded from the live stats as at Summer, every roll at its mean), each at most
    the header, before the treasury's own cap. ev.income_capacity reads the treasury instead, so a full treasury
    reads 0 there. This is the economy the ROM pays, where the Economic Index misses the peasant shortcut (#36:
    wealth and loyalty feed both gold and rice; town feeds only gold and output x dams only rice)."""
    from . import forecast, game
    with forecast.held(m):
        game.reset_marks(m)
        return list(game.harvest_fief(m, i, forecast.Mean()))


def _board(m):
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    out = []
    for i in range(n):
        if m.province_ai_state(i) == M.EMPTY:
            out.append(None)
            continue
        f = m.fief(i)
        out.append([m.fief_owner(i)] + [m.r16(f + k) for k in FIELDS] + [int(m.is_capital(i))] + _harvest(m, i))
    return out


def _cheapest(m, idx, lines=None):
    """(target, send, line, short, gold) for the cheapest target to take and hold, or None. With `lines` (a dict),
    every target's [send, line, short, gold] goes into it (#152: the striker's wait census reads the line to the
    target it actually struck, which need not be the cheapest)."""
    me = m.fief_owner(idx)
    f = m.fief(idx)
    men = m.r16(f + M.F_MEN)
    rate = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
    best = None
    for t in X.targets(m, idx):
        send, line = X._stage_line(m, idx, t, me)
        short = max(0, line - men)
        gold = short * rate // 10 + send
        if lines is not None:
            lines[t] = [send, line, short, gold]
        if best is None or gold < best[4]:
            best = (t, send, line, short, gold)
    return best


def _blockers(m, idx):
    """{target: why no attack on it passes}: ok, no-win (no split of the war cap wins the forecast),
    prize-<state>, other-<fief>-<state>, capital, rice-shield. Each target's least-bad reason."""
    from . import forecast
    me = m.fief_owner(idx)
    order = ["ok", "rice-shield", "capital", "other", "prize", "no-win"]
    out = {}
    for mv in X.candidates(m, idx):
        t = mv[0]
        with forecast.held(m):
            if not X.player_war(m, idx, *mv):
                why = "no-win"
            else:
                st = X.empire(m, me)
                tol = X.RANK[X.tolerance(m, me)]
                bad = [(i, s) for i, s in st.items() if X.RANK[s] > (tol if i == t else 0)]
                fh = m.fief(idx)
                if any(i == t for i, _ in bad):
                    why = "prize-" + st[t]
                elif bad:
                    why = "other-%d-%s" % bad[0]
                elif not X.capital_ok(m, me):
                    why = "capital"
                elif m.r16(fh + M.F_RICE) < m.r16(fh + M.F_MEN):
                    why = "rice-shield"
                else:
                    why = "ok"
        k = lambda w: order.index(w.split("-")[0] if not w.startswith("rice") else "rice-shield")
        if t not in out or k(why) < k(out[t]):
            out[t] = why
    for t in X.targets(m, idx):
        out.setdefault(t, "no-cap" if not X.war_cap(m, idx) else "no-min")
    return out


def _act(logs0, logs1, f0, f1):
    """Which rule took the turn, from the logs that grew and the fief's own change."""
    names = ("attack", "assign", "stage", "combine", "depot", "hire")
    grew = {k: logs1[k] - logs0[k] for k in names}
    if grew["attack"]:
        return "attack", None
    if grew["assign"]:
        return "assign", None
    if grew["stage"]:
        return "stage", None
    if grew["combine"]:
        return "combine", None
    if grew["depot"]:
        return "depot", None
    if grew["hire"]:
        tag = X.HIRES[-1][3] if len(X.HIRES[-1]) > 3 else None
        return "hire", tag if isinstance(tag, str) else "topped"
    men, wealth, loyalty, town, output = (f1[k] - f0[k] for k in (0, 3, 4, 5, 6))
    if men > 0:
        return "hire", "capital/reader"
    if wealth > 0 or loyalty > 0 or town > 0 or output > 0:
        return "grow", None
    return "other", None


def install(seasons, pricing=True):
    """Wrap expand.expand_policy so each of the player's turns is recorded into `seasons` (one row a season: the
    board at its first turn, every turn's detail, and with `pricing` walls.probe's attack pricing). -> undo(), which
    puts the expander back and closes the Spy (#147: na1sim.replay installs it inside timeline's replay)."""
    cur = {}
    orig = X.expand_policy
    spy = Spy()
    spy.names = {p.idx: getattr(p, "name", str(p.idx)) for p in loader.load_provinces()}

    def lens():
        return dict(attack=len(X.LOG), assign=len(X.ASSIGNS), stage=sum(1 for e in X.STAGE_LOG if e[2] in ("move", "send", "hire")),
                    combine=len(X.COMBINE_LOG), depot=len(X.DEPOT_LOG), hire=len(X.HIRES))

    def wrapped(m, idx, rng):
        key = (m.r16(M.CURRENT_GAME_YEAR), m.season)
        if cur.get("key") != key:
            cur["key"] = key
            cur["row"] = dict(y=key[0], s=key[1], board=_board(m), turns={})
            seasons.append(cur["row"])
        me = m.fief_owner(idx)
        if pricing and "walls" not in cur["row"]:   # #123: the season's attack pricing, read-only (walls.probe)
            from . import walls
            p = walls.probe(m, me)
            cur["row"]["walls"] = dict(r=p["r"], gate=p["gate"], pairs=[
                [q["S"], q["T"], q["w"], q.get("mirr"), q["line"], q["win"], q["send"], q["keep"], q["menS"], q["menT"],
                 q.get("k40")] for q in p["pairs"]])
        f = m.fief(idx)
        f0 = [m.r16(f + k) for k in FIELDS]
        rate0 = m.r16(M.GOLD_MEN_HIRE_RATE) or 50
        lines = {}
        tgt = _cheapest(m, idx, lines)
        info = dict(state=X.fief_state(m, idx), need=X.own_need(m, idx), capped=bool(X.capped(m, idx)),
                    allsafe=all(X.quiet(s) for s in X.empire(m, me).values()), tgt=tgt, lines=lines)
        if info["allsafe"] and m.season in X.SEASONS:
            info["block"] = _blockers(m, idx)
            info["warcap"] = X.war_cap(m, idx)
        l0 = lens()
        nconq = len(X.CONQ)
        spy.on, spy.log = True, []
        try:
            orig(m, idx, rng)
        finally:
            spy.on = False
        info["cmd"] = "; ".join(spy.log) or "nothing"
        f1 = [m.r16(f + k) for k in FIELDS]
        act, _ = _act(l0, lens(), f0, f1)
        info["act"] = act
        if act == "hire":
            info["tag"] = X.HIRES[-1][3] if len(X.HIRES) and l0["hire"] < len(X.HIRES) else "capital/reader"
            if not isinstance(info["tag"], str):
                info["tag"] = "topped"
        if act == "attack" and len(X.CONQ) > nconq:
            c = X.CONQ[-1]
            info["war"] = dict(tgt=c[3], men=c[4], won=c[5], prize=c[6])
        if act == "stage":
            e = [x for x in X.STAGE_LOG if x[2] in ("move", "send", "hire")][-1]
            info["tag"] = e[2]
            info["to"] = e[4]
        if act in ("depot", "combine"):
            e = (X.DEPOT_LOG if act == "depot" else X.COMBINE_LOG)[-1]
            info["tag"] = e[3]
            info["to"] = e[4]
        info["before"], info["after"] = f0, f1      # #152: the turn's start too (Sends and Moves land before it)
        info["rate"] = rate0
        cur["row"]["turns"][idx] = info

    X.expand_policy = wrapped

    def undo():
        X.expand_policy = orig
        spy.close()
    return undo


def record(job):
    seasons = []
    undo = install(seasons)
    try:
        res = L.one(job)
    finally:
        undo()
    return res, seasons


def main():
    import sys
    argv = sys.argv[1:]
    if len(argv) < 3:
        raise SystemExit("usage: py -3.14 -m na1sim.trace FIEF SEED OUT.json [--years 70] [long_game flags, e.g. --skill 2 --preset best]")
    fief, seed, outp, rest = argv[0], argv[1], argv[2], argv[3:]
    years = "70"
    if "--years" in rest:                                   # long_game takes the years as a positional
        k = rest.index("--years")
        years = rest[k + 1]
        rest = rest[:k] + rest[k + 2:]
    # #108: the stepper plays exactly the raced player: long_game's own arguments and preset (it had built its
    # own job with only the #65-era flags, so it stepped through an old player's game)
    a = L.parser().parse_args([fief, "1", years, outp, "--first", seed] + rest)
    a.fief, a.seed, a.out = int(fief), int(seed), outp
    job = L.jobs_from(a)[0]
    res, seasons = record(job)
    fief, seed, fatal, yearly = res[:4]
    provs = {p.idx: getattr(p, "name", str(p.idx)) for p in loader.load_provinces()}
    from . import setup
    m = setup.build_board(skill=a.skill, seed=a.seed, player_fief=a.fief)
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    m_nb = {i: [b for b in m.neighbor_rows.get(i, []) if b < n] for i in range(n)}
    out = dict(fief=fief, seed=seed, skill=a.skill, flags={k: v for k, v in vars(a).items() if v not in (None, 0, False, '') and k not in ('fief', 'seed', 'out', 'fiefs', 'seeds', 'first')},
               fatal=fatal, unified=L.unified_year(yearly), player=m.fief_owner(a.fief),
               names=[provs.get(i, str(i)) for i in range(n)], clans=deaths.NAMES,
               neighbors=m_nb, fields=["owner", "men", "gold", "rice", "wealth", "loyalty", "town", "output",
                                       "header", "morale", "capital", "hgold", "hrice"],
               seasons=seasons, yr=yearly)
    json.dump(out, open(a.out, "w"), separators=(",", ":"), default=str)
    print(f"{provs.get(fief)} seed {seed} skill {a.skill}: {len(seasons)} seasons, unified {out['unified']}, fatal {fatal}")


if __name__ == "__main__":
    main()
