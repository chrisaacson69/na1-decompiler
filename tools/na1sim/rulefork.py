"""rulefork.py - what ONE decision of a rule is worth, with the dice quieted (2026-12-04, after #131).

A paired race of a rule compares whole games, and after the rule's first changed decision the rest of each game
is re-rolled, so a flip is one draw (na1sim.diverge: BRIBE_AWARE's 167 flips look like luck). This measures the
decision itself, as fork.py did for the insurance hire (#118):

1. sites: per board, the base player and the rule's player are played on the same quieted dice until their first
   different turn (the board out of our command differs); that turn, where the rule chose otherwise, is the site.
2. branches: the game is replayed to the site; the site turn is played by the rule ("rule") or not ("base"), and
   from there on BOTH branches are the base player, over K dice streams (k = 0..K-1). A branch stops at
   unification (a Winter holding every live fief) or the game's end.

Quieting (--reseed 1, the default): the play rng, the machine rng and the merchant rng are reseeded at every season
boundary from (start, seed, year, season, k), so a decision can only shift the dice for the rest of its own season;
from the next season on both branches roll the same dice and see the same turn order. --reseed 0 keeps the stock
single stream after the site (one reseed at the site only), to measure what the quieting buys.

From tools/:
  py -3.14 -m na1sim.rulefork OUT.jsonl --set expand.BRIBE_AWARE=1 --seeds 6000:20 --sites 40 --dice 10 [--workers 18]
  py -3.14 -m na1sim.rulefork OUT.jsonl --report
Rows: {"t": "site", f, s, site, cmd} and {"t": "branch", f, s, b, k, won, ...}; resumable.
"""
import argparse
import collections
import json
import os
import random
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed

FIEFS = (1, 2, 4, 5, 6, 7, 10, 12, 13, 14, 15, 16)
BASE_FLAGS = ["--skill", "2", "--preset", "best", "--recover", "1"]     # the race's base row flags
ST = {}


class Done(Exception):
    pass


def _k(*a):
    return zlib.crc32(repr(a).encode())


def _merch(m, seed):
    if not hasattr(m, "merchant_rng"):              # game.roll_merchant makes both on first use
        m.merchant_rng, m.merchant = random.Random(), {}
    m.merchant_rng.seed(seed)


def _hooks():
    """Once per worker: the season reseed (game.step_season as deaths.play calls it) and the per-turn wrapper
    (policy.plan_policy, which every turn of ours runs through, the opening included)."""
    from . import game, policy, memmap as M, expand as X, trace, dicerace, diverge, ai_vm
    if ST.get("hooked"):
        return
    ST["hooked"] = True
    spy = trace.Spy()
    o_step = game.step_season

    def step(m, season, rng, pol=None):
        if ST["reseed"] or not ST["after"]:
            y = m.r16(M.CURRENT_GAME_YEAR)
            k = ST["k"] if ST["after"] else -1
            base = _k(ST["f"], ST["s"], y, season, k)
            rng.seed(base + 1)
            m.rng.seed(base + 2)
            _merch(m, base + 3)
        ST["rng"] = rng
        return o_step(m, season, rng, pol)
    game.step_season = step

    def turn_seed(m, tag):                          # --reseed 2: every fief's turn has its own dice
        if ST["reseed"] == 2:
            k = ST["k"] if ST["after"] else -1
            base = _k(ST["f"], ST["s"], m.r16(M.CURRENT_GAME_YEAR), m.season, tag, k)
            ST["rng"].seed(base + 1)
            m.rng.seed(base + 2)
            return base
    o_ai = ai_vm.econ_action_state0

    def ai_turn(m, idx, war):
        turn_seed(m, idx)
        return o_ai(m, idx, war)
    ai_vm.econ_action_state0 = ai_turn
    o_merch = game.roll_merchant

    def merch(m, idx, rng):
        b = turn_seed(m, idx)
        if b is not None:
            _merch(m, b + 3)
        return o_merch(m, idx, rng)
    game.roll_merchant = merch
    o_nd = game.natural_death

    def nd(m, rng):                                 # the season's tail (deaths, reseating) after the commands
        turn_seed(m, "tail")
        return o_nd(m, rng)
    game.natural_death = nd
    o_pp = policy.plan_policy

    def plan_policy(fief, plan, tail=policy.expand_policy):
        inner = o_pp(fief, plan, tail)

        def play(m, idx, rng):
            key = [m.r16(M.CURRENT_GAME_YEAR), m.season, idx]
            on = ST["mode"] == "rule-all" or (ST["mode"] == "rule" and key == ST["site"])
            dicerace._set(ST["sets"] if on else [])
            pre = diverge._fp(m)
            nc = len(X.CONQ)
            spy.on, spy.log = True, []
            try:
                inner(m, idx, rng)
            finally:
                spy.on = False
                dicerace._set([])
            post = diverge._fp(m)
            cmd = "; ".join(spy.log) or "nothing"
            war = [list(c[3:6]) for c in X.CONQ[nc:]]
            t = len(ST["rec"])
            ST["rec"].append((key, cmd, war))
            if ST["mode"] == "base-rec":
                ST["fps"].append((key, pre, post))
            elif ST["mode"] == "rule-all":                 # probing for the site: the first different turn
                b = ST["fps"][t] if t < len(ST["fps"]) else None
                if b is None or b[0] != key or b[1] != pre or b[2] != post:
                    ST["found"] = dict(site=key, t=t, cmd_rule=cmd, cmd_base=ST["bcmd"][t] if t < len(ST["bcmd"]) else None,
                                       same_in=b is not None and b[0] == key and b[1] == pre)
                    raise Done
            if ST["site"] and key == ST["site"] and not ST["after"]:
                ST["after"] = True
                base = _k(ST["f"], ST["s"], tuple(key), ST["k"])
                rng.seed(base + 1)
                m.rng.seed(base + 2)
                _merch(m, base + 3)
            if idx == fief and m.season == 3:
                n = m.r16(M.SCENARIO_FIEF_COUNT)
                live = [i for i in range(n) if m.province_ai_state(i) != M.EMPTY]
                mine = X.owned(m, m.fief_owner(idx))
                ST["yr"].append((key[0], len(mine), len(live)))
                if len(mine) == len(live):
                    ST["won"] = True
                    raise Done
        return play
    policy.plan_policy = plan_policy


def _game(f, s, mode, sets=(), site=None, k=-1, reseed=1, fps=None, bcmd=None):
    from . import long_game as L
    _hooks()
    ST.update(f=f, s=s, mode=mode, sets=list(sets), site=site, k=k, reseed=reseed, after=False,
              rec=[], fps=[] if fps is None else fps, bcmd=bcmd or [], found=None, won=False, yr=[])
    a = L.parser().parse_args([str(f), "1", "70"] + BASE_FLAGS)
    job = list(L.jobs_from(a)[0])
    job[1] = s
    fatal = None
    try:
        fatal = L.one(tuple(job))[2]
    except Done:
        pass
    return fatal


def find_site(job):
    f, s, sets, reseed = job
    _game(f, s, "base-rec", reseed=reseed)
    fps, bcmd = list(ST["fps"]), [r[1] for r in ST["rec"]]
    _game(f, s, "rule-all", sets, reseed=reseed, fps=fps, bcmd=bcmd)
    return dict(t="site", f=f, s=s, reseed=reseed, found=ST["found"])


def branch(job):
    f, s, sets, site, b, k, reseed = job
    fatal = _game(f, s, "rule" if b == "rule" else "base", sets, site=site, k=k, reseed=reseed)
    rec = ST["rec"]
    t0 = next((i for i, r in enumerate(rec) if r[0] == site), None)
    after = rec[t0 + 1:] if t0 is not None else []
    wars = [(r[0], w) for r in after for w in r[2]]
    y0 = site[0] * 4 + site[1]
    first = next((r[0][0] * 4 + r[0][1] - y0 for r in after if r[2]), None)   # seasons to our next real attack
    in8 = [w for key, w in wars if key[0] * 4 + key[1] - y0 <= 8]
    held2 = next((h for y, h, n in ST["yr"] if y >= site[0] + 2), None)
    return dict(t="branch", f=f, s=s, site=site, b=b, k=k, reseed=reseed, won=ST["won"],
                fatal=fatal and fatal.get("cause"), unified=ST["yr"][-1][0] if ST["won"] else None,
                site_cmd=rec[t0][1] if t0 is not None else None, first_attack=first,
                attacks8=[len(in8), sum(1 for w in in8 if w[2])], held2=held2)


def report(rows):
    import statistics as stt
    sites = [r for r in rows if r["t"] == "site"]
    br = [r for r in rows if r["t"] == "branch"]
    print(f"boards probed {len(sites)}, with a site {sum(1 for r in sites if r['found'])}")
    for rs in sorted({r["reseed"] for r in br}):
        by = collections.defaultdict(dict)
        for r in br:
            if r["reseed"] == rs:
                by[(r["f"], r["s"], tuple(r["site"]))][(r["b"], r["k"])] = r
        diffs, disc, pairs, per_site = [], 0, 0, []
        feats = collections.defaultdict(list)
        for key, d in by.items():
            u = []
            for (b, k), r in d.items():
                if b == "rule" and ("base", k) in d:
                    o = d["base", k]
                    u.append(r["won"] - o["won"])
                    pairs += 1
                    disc += r["won"] != o["won"]
                    fa, fb = r["first_attack"], o["first_attack"]
                    feats["first_attack"].append((fa if fa is not None else 99) - (fb if fb is not None else 99))
                    feats["attacks8"].append(r["attacks8"][0] - o["attacks8"][0])
            if u:
                per_site.append((key, sum(u) / len(u), d.get(("rule", 0), {}).get("site_cmd"), d.get(("base", 0), {}).get("site_cmd")))
                diffs.append(u)
        n = sum(map(len, diffs))
        if not n:
            continue
        mu = sum(map(sum, diffs)) / n
        se = sum((sum(u) - mu * len(u)) ** 2 for u in diffs) ** .5 / n
        print(f"== reseed {rs}: {len(diffs)} sites, {pairs} paired branches, results differ in {disc} ({disc / pairs:.0%})")
        print(f"   rule - base: {mu:+.4f} a branch (se {se:.4f}, z {mu / se if se else 0:+.2f})")
        for name, v in feats.items():
            print(f"   {name} (rule - base): mean {stt.mean(v):+.2f}, rule later/fewer {sum(x > 0 for x in v) if name == 'first_attack' else sum(x < 0 for x in v)}, "
                  f"earlier/more {sum(x < 0 for x in v) if name == 'first_attack' else sum(x > 0 for x in v)}")
        kind = collections.defaultdict(list)
        for key, v, rc, bc in per_site:
            kind[((bc or "").split(" ")[0], (rc or "").split(" ")[0])].append(v)
        print("   by site command (base, rule): " + "; ".join(f"{a}->{b} n{len(v)} {stt.mean(v):+.2f}" for (a, b), v in
                                                      sorted(kind.items(), key=lambda t: -len(t[1]))))
        worst = sorted(per_site, key=lambda t: t[1])[:5]
        best = sorted(per_site, key=lambda t: -t[1])[:3]
        for lab, lst in (("worst", worst), ("best", best)):
            for key, v, rc, bc in lst:
                print(f"   {lab} {key}: {v:+.2f}  base [{bc}]  rule [{rc}]")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--set", action="append", default=[], help="module.ATTR=VALUE, the rule")
    ap.add_argument("--seeds", default="6000:20")
    ap.add_argument("--sites", type=int, default=40)
    ap.add_argument("--dice", type=int, default=10)
    ap.add_argument("--reseed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    rows = [json.loads(x) for x in open(a.out)] if os.path.exists(a.out) else []
    if a.report:
        report(rows)
        return
    s0, ns = map(int, a.seeds.split(":"))
    boards = [(f, s) for f in FIEFS for s in range(s0, s0 + ns)]
    random.Random(1).shuffle(boards)
    sm = 2 if a.reseed == 2 else 1             # the prefix's dice: per season for --reseed 0 and 1 alike
    probed = {(r["f"], r["s"]): r for r in rows if r["t"] == "site" and r.get("reseed", 1) == sm}
    done = {(r["f"], r["s"], r["b"], r["k"], r["reseed"]) for r in rows if r["t"] == "branch"}
    with ProcessPoolExecutor(a.workers) as ex, open(a.out, "a") as fh:
        def put(futs):
            for fu in as_completed(futs):
                r = fu.result()
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                rows.append(r)
                if r["t"] == "site" and r["reseed"] == sm:
                    probed[r["f"], r["s"]] = r
        need = a.sites - sum(1 for r in probed.values() if r["found"])
        i = 0
        while need > 0 and i < len(boards):                # probe in batches until enough boards have a site
            batch = [b for b in boards[i:i + max(a.workers, need + 4)] if b not in probed]
            i += max(a.workers, need + 4)
            put([ex.submit(find_site, (f, s, a.set, sm)) for f, s in batch])
            need = a.sites - sum(1 for r in probed.values() if r["found"])
        chosen = [r for b in boards for r in [probed.get(b)] if r and r["found"]][:a.sites]
        print(f"sites {len(chosen)}", flush=True)
        put([ex.submit(branch, (r["f"], r["s"], a.set, r["found"]["site"], b, k, a.reseed))
             for r in chosen for b in ("base", "rule") for k in range(a.dice)
             if (r["f"], r["s"], b, k, a.reseed) not in done])
    report(rows)


if __name__ == "__main__":
    main()
