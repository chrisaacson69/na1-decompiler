"""fleefork - the speedrunner's flee gamble, forked in real games (earlyfork's harness, sitefork._play).

Sites (probe, the base game): a War season (X.SEASONS) of the start fief while we hold one fief and the base did
not strike, where a neighbour T is a FLEE TARGET: an AI daimyo's capital whose lord owns another fief bordering T
(so $A84D can hand T over), and we can send men = 0.85 x T's garrison with our 95% cavalry over 2 x T's commander
(T's men x its row-0 split %, the flee test $A7E5 in raw men). The first such season per board is its site.
Arms at the site turn (then the base player in every branch, K dice streams):
  flee   Assign 3/95/2/0/0 (30 gold; the old split is restored after the battle: a later Assign is not modelled),
         War on T with those men UNLED and 10 rice, fought on the battle map with guard.Guard (commander kept safe,
         the cavalry strikes the commander, the rest fight what comes; no abort);
  base   the base player's own turn.
Skill comes from SKILL below (sitefork.FLAGS patched at import, so spawned workers get it).
Usage: py -3.14 fleefork.py OUT.jsonl [--seeds 8000:4] [--dice 6] [--workers 18] [--skill 4]"""
import argparse, json, random, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
_sk = next((sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--skill"), "4")
from na1sim import sitefork as SFK, rulefork as RF
SFK.FLAGS = ["--skill", _sk, "--preset", "best", "--recover", "1"]
SF = SFK.SF
FF = {}
SEND = 0.85
RICE = 10
SPLIT = [3, 95, 2, 0, 0]
SAFE = '--safe' in sys.argv   # v4: send the least that scares, keep home at own_need
SAFE_PAD = 3
import json as _json, os as _os
ROUTES = {(r["src"], r["tgt"]): r["steps"] for r in _json.load(open(_os.path.join(str(__import__("pathlib").Path(__file__).resolve().parents[2]), "scare_routes.json")))}
MAX_STEPS = 2 if '--gate' in sys.argv else 99   # v5: only routes whose strip is <= MAX_STEPS from a cell next to the castle
RICE_DAYS = 3                                   # v5 (with --gate): rice = (steps + RICE_DAYS) days x ceil(men/30)
TRADE = '--trade' in sys.argv   # v6: the stay-home trade: the most men that still scatter (home keeps 1 man), all rice
                                #     but 1, unled; the daimyo stays home and the preset's Fleeing defence (#96) runs
PAY_GOLD = True                # v3: a site only where the fief has the gold to send the men after the Assign
REQUIRE_ASSIGN = True         # v2: a site only where the Assign can be made (30 gold, reachable split)


def _split_for(m, idx):
    """3/95/2/0/0 scaled to the fief's current row total (Assign only moves points between rows)."""
    from na1sim import memmap as M
    tot = sum(m.r8(M.PROVINCE_UNIT_TYPE_PCT + idx * 5 + i) for i in range(5))
    a, c = max(1, tot * 3 // 100), tot * 2 // 100
    return [a, tot - a - c, c, 0, 0]


def _scatter_max(m, idx, t, cap):
    """The most men <= cap that the AI's own gate ($8EF5) still calls weaker: a(men) <= d(garrison)."""
    from na1sim import memmap as M, tactical as T
    keep = (m.selected, m.defending, m.r16(M.BATTLE_SIDE_STR_MOD), m.r16(M.BATTLE_SIDE_STR_MOD + 2))
    m.selected, m.defending = idx, t
    try:
        T.ai_sum_battle_strength(m)
        d = T.ai_score_strength_term_40pct(m, m.r16(m.fief(t) + M.F_MEN), 1)
        lo = 0
        for men in range(1, cap + 1):
            if T.ai_score_strength_term_40pct(m, men, 0) <= d:
                lo = men
            else:
                break
        return lo
    finally:
        m.selected, m.defending = keep[0], keep[1]
        m.w16(M.BATTLE_SIDE_STR_MOD, keep[2]); m.w16(M.BATTLE_SIDE_STR_MOD + 2, keep[3])


def _targets(m, idx):
    """[(T, men, cmd_men)] flee targets from idx, cheapest garrison first."""
    from na1sim import memmap as M, reaction
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    me = m.fief_owner(idx)
    from na1sim import vmprims as P
    ours = m.r16(m.fief(idx) + M.F_MEN)
    out = []
    sp = _split_for(m, idx)
    if REQUIRE_ASSIGN and (m.r16(m.fief(idx) + M.F_GOLD) < 30 or not P.assign_reachable(m, idx, sp)):
        return out
    for t in reaction.enemy_neighbours(m, idx):
        if m.province_ai_state(t) != 0 or not m.is_capital(t):
            continue
        lord = m.fief_owner(t)
        if not any(b < n and b != t and m.fief_owner(b) == lord and m.province_ai_state(b) != M.EMPTY
                   for b in m.neighbor_rows.get(t, [])):
            continue
        if ROUTES.get((idx, t), 99) > MAX_STEPS:
            continue
        dmen = m.r16(m.fief(t) + M.F_MEN)
        men = max(2, int(dmen * SEND))
        cmd = dmen * m.r8(M.PROVINCE_UNIT_TYPE_PCT + t * 5) // 100
        if TRADE:
            gold = m.r16(m.fief(idx) + M.F_GOLD)
            men = _scatter_max(m, idx, t, max(0, min(ours - 1, gold - 30)))
        if SAFE:            # the least that scares him (cavalry just over 2x his commander), home keeps its line
            from na1sim import expand as X
            men = min(men, -(-(2 * cmd + 1) * 100 // SPLIT[1]) + SAFE_PAD)
            if ours - men < X.own_need(m, idx):
                continue
        if men > ours - 1 or men * SPLIT[1] // 100 <= 2 * cmd:
            continue
        if PAY_GOLD and men > m.r16(m.fief(idx) + M.F_GOLD) - 30:     # War sends at most `gold` men (war_cap)
            continue
        out.append((t, men, cmd, dmen))
    return sorted(out, key=lambda x: x[3])


def _strike(m, idx, rng, t, men):
    from na1sim import expand as X, memmap as M, vmprims as P, strike as S
    import guard
    f = m.fief(idx)
    base = M.PROVINCE_UNIT_TYPE_PCT + idx * 5
    old = [m.r8(base + i) for i in range(5)]
    sp = _split_for(m, idx)
    FF["assign"] = dict(before=list(old), want=sp, gold=m.r16(f + M.F_GOLD), reach=bool(P.assign_reachable(m, idx, sp)))
    if m.r16(f + M.F_GOLD) >= 30 and P.assign_reachable(m, idx, sp):
        FF["assign"]["done"] = bool(P.commit_arms_record(m, idx, sp, 0))
        m.w16(f + M.F_GOLD, m.r16(f + M.F_GOLD) - 30)
    from na1sim import tactical as T
    keep = S.Charge, X.HIDE
    S.Charge, X.HIDE = guard.Guard, True
    if MAX_STEPS != 99:
        guard.STEP_AWAY = guard.BLOCK = True
        guard.SCARE_ONLY = True
        guard.STRIP_ONLY = False
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    lord = m.fief_owner(t)
    info = dict(cap=bool(m.is_capital(t)), escape=any(b < n and b != t and m.fief_owner(b) == lord
                and m.province_ai_state(b) != M.EMPTY for b in m.neighbor_rows.get(t, [])),
                sent=men, garrison=m.r16(m.fief(t) + M.F_MEN))
    o_dep, o_turn = T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn
    def dep(mm):
        o_dep(mm)
        info.update(scatter=not T.ai_attacker_outstrengths_defender(mm),
                    cmd=mm.r16(mm.unit_strength_ptr(1, 0)) if mm.is_unit_present(1, 0) else 0,
                    cav=mm.r16(mm.unit_strength_ptr(0, 1)) if mm.is_unit_present(0, 1) else 0,
                    led_def=bool(mm.test_6f65_bit7(1)))
    def turn(mm, day):
        r = o_turn(mm, day)
        if r:
            info.update(day=day, code=r, ours=bool(mm.is_unit_present(0, 0)), theirs=bool(mm.is_unit_present(1, 0)))
        return r
    T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = dep, turn
    try:
        rice = RICE if MAX_STEPS == 99 else (ROUTES.get((idx, t), 2) + RICE_DAYS) * -(-men // 30)
        if TRADE:
            rice = max(1, m.r16(f + M.F_RICE) - 1)
        info["rice"] = rice
        won = X.player_war(m, idx, t, men, rice, False, rng=rng, fought=True)
    finally:
        S.Charge, X.HIDE = keep
        T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = o_dep, o_turn
        FF["battle"] = info
        for i in range(5):
            m.w8(base + i, old[i])
    return bool(won) and m.fief_owner(t) == m.fief_owner(idx)


def _install():
    from na1sim import expand as X, memmap as M
    if FF.get("hooked"):
        return
    FF["hooked"] = True
    o_policy = X.expand_policy

    def policy(m, idx, rng):
        key = [m.r16(M.CURRENT_GAME_YEAR), m.season, idx]
        me = m.fief_owner(SF["f"]) if SF.get("owner") is None else SF["owner"]
        if FF["mode"] == "branch" and FF["arm"] == "flee" and key == SF["site"]:
            t, men = FF["move"]
            FF["played"] = True
            won = _strike(m, idx, rng, t, men)
            X.CONQ.append((key[0], m.season, idx, t, men, won, X.fief_state(m, t) if won else None,
                           len(X.owned(m, m.fief_owner(idx)))))
            FF["post"] = dict(won=won, left=m.r16(m.fief(t) + M.F_MEN) if won else 0,
                              home=m.r16(m.fief(idx) + M.F_MEN), battle=FF.get("battle"), assign=FF.get("assign"))
            return
        if (FF["mode"] == "probe" and not FF["site"] and idx == SF["f"] and m.season in X.SEASONS
                and m.fief_owner(idx) == me and len(X.owned(m, me)) == 1):
            got = _targets(m, idx)
            nconq = len(X.CONQ)
            o_policy(m, idx, rng)
            if got and len(X.CONQ) == nconq:
                t, men, cmd, dmen = got[0]
                FF["site"] = dict(site=key, move=[t, men], cmd=cmd, dmen=dmen)
            return
        return o_policy(m, idx, rng)
    X.expand_policy = policy
    SFK._install()


def probe(job):
    f, s = job
    _install()
    FF.update(mode="probe", site=None, arm=None, move=None, played=False)
    SFK._play(f, s, "strike", None, -1)
    return dict(t="board", f=f, s=s, site=FF["site"], won=RF.ST["won"])


def branch(job):
    f, s, site, move, arm, k = job
    _install()
    FF.update(mode="branch", site=None, arm=arm, move=move, played=False, post=None)
    fatal = SFK._play(f, s, "strike", site, k)
    return dict(t="branch", f=f, s=s, site=site, move=move, arm=arm, k=k, won=RF.ST["won"],
                fatal=fatal and fatal.get("cause"), played=FF["played"], post=FF["post"],
                held=sorted(SF["held"].items()), yr=[list(r) for r in SF["yr"] if r[0] >= site[0] - 1],
                conq=SF["conq"])


def main():
    from concurrent.futures import ProcessPoolExecutor, as_completed
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seeds", default="8000:4")
    ap.add_argument("--dice", type=int, default=6)
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--skill", default="4")
    ap.add_argument("--probe-only", action="store_true")
    ap.add_argument("--safe", action="store_true")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--trade", action="store_true")
    a = ap.parse_args()
    rows = []
    try:
        rows = [json.loads(x) for x in open(a.out)]
    except FileNotFoundError:
        pass
    s0, ns = map(int, a.seeds.split(":"))
    boards = [(f, s) for f in RF.FIEFS for s in range(s0, s0 + ns)]
    probed = {(r["f"], r["s"]): r for r in rows if r["t"] == "board"}
    done = {(r["f"], r["s"], r["arm"], r["k"]) for r in rows if r["t"] == "branch"}
    with ProcessPoolExecutor(a.workers) as ex, open(a.out, "a") as fh:
        def put(futs):
            for fu in as_completed(futs):
                r = fu.result()
                fh.write(json.dumps(r) + "\n"); fh.flush()
                if r["t"] == "board":
                    probed[r["f"], r["s"]] = r
        put([ex.submit(probe, b) for b in boards if b not in probed])
        sites = [(f, s, probed[(f, s)]["site"]) for f, s in boards if probed[(f, s)]["site"]]
        print(f"boards {len(boards)}, sites {len(sites)}, branches {len(sites) * 2 * a.dice}", flush=True)
        if a.probe_only:
            return
        jobs = [(f, s, st["site"], st["move"], arm, k) for f, s, st in sites for arm in ("flee", "base")
                for k in range(a.dice) if (f, s, arm, k) not in done]
        random.Random(5).shuffle(jobs)
        put([ex.submit(branch, j) for j in jobs])


if __name__ == "__main__":
    main()
