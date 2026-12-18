"""stagefork.py - any rule, forked at one decision per stage (2026-12-16, the `engine` branch; Chris: candidates for a stage
taper from the ledger, GATE_SCOPE first).

A whole-game race averages a rule over every stage, so a rule that helps early and hurts late races null. This measures
it where it acts, by stage. The rule is a set of module flags (dicerace._set's "module.ATTR=VALUE").
  probe   per board, the base game on rulefork's quieted dice, recording each of our turns' board fingerprint before and
          after (diverge._fp). Then, for each stage band (fiefs held: 1, 2-4, 5-8, 9+), the game again with the rule on
          from the band's first season: the first turn whose fingerprints differ from the base's is a site, filed
          under the fiefs held at that turn's start (one site a band and board).
  branch  at the site, the rule for that one turn ("rule") or not ("base"); the base player after, over K streams; the
          site turn reseeded per stream as in sitefork. The site turn's own result is fingerprinted (post), so a
          site where the rule changed nothing in the branch (its hidden state came from earlier turns) can be dropped.
A branch row as sitefork's (held per season, our attacks, the yearly rows, the result) plus band and post.
  --policy  the integration test: the site is each board's first turn holding two fiefs, and the rule stays on for
            every turn from there to the game's end (band "2+").
  --policy-from N  as --policy from the first turn holding N fiefs (band "N+"); 1 is the game's first turn of ours.
From tools/:
  py -3.14 -m na1sim.stagefork OUT.jsonl --rule expand.GATE_SCOPE=1 --seeds 8000:4 --dice 4 [--workers 12] [--probe-only]
  py -3.14 -m na1sim.stagefork OUT.jsonl --rule expand.TAPER_N=5 --policy --seeds 8000:8 --dice 5"""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import rulefork as RF, sitefork as SFK

SF = SFK.SF
GF = {}
BANDS = ((1, 1, "1"), (2, 4, "2-4"), (5, 8, "5-8"), (9, 99, "9+"))


def _band(h):
    return next((b for lo, hi, b in BANDS if lo <= h <= hi), None)


def _bands(spec):
    """'1,3,4,5,9+' or '2-4,5-8': exact fiefs-held counts or ranges, each its own band (one site a band and board)."""
    out = []
    for b in spec.split(","):
        if b.endswith("+"):
            out.append((int(b[:-1]), 99, b))
        elif "-" in b:
            lo, hi = map(int, b.split("-"))
            out.append((lo, hi, b))
        else:
            out.append((int(b), int(b), b))
    return tuple(out)


def _install():
    from . import dicerace, diverge, expand as X, memmap as M
    if GF.get("hooked"):
        return
    GF["hooked"] = True
    o_policy = X.expand_policy

    def policy(m, idx, rng):                        # below sitefork's wrapper (the site's reseed and the records)
        key = [m.r16(M.CURRENT_GAME_YEAR), m.season, idx]
        t = key[0] * 4 + key[1]
        mode = GF.get("mode")
        on = (mode == "from" and t >= GF["from"]) or (mode == "branch" and GF["arm"] == "rule" and (
            key == SF["site"] or (GF.get("policy") and t >= SF["site"][0] * 4 + SF["site"][1])))
        rec = mode in ("rec", "from")
        h0 = len(X.owned(m, m.fief_owner(idx)))
        pre = diverge._fp(m) if rec else None
        if on:
            dicerace._set(GF["sets"])
        try:
            o_policy(m, idx, rng)
        finally:
            if on:
                dicerace._set([])
                X._to_switches(0)                   # a per-rule switch's flags back as they were (the _TO counts are 0 now)
        if mode == "branch" and key == SF["site"]:
            GF["post"] = hash(diverge._fp(m))
        if rec:
            row = (key, hash(pre), hash(diverge._fp(m)))
            GF["fps"].append(row)
            if mode == "from":
                i = len(GF["fps"]) - 1
                b = GF["base"][i] if i < len(GF["base"]) else None
                if b is None or tuple(b) != row:
                    GF["found"] = dict(site=key, held=h0, same_pre=b is not None and b[0] == key and b[1] == row[1])
                    raise RF.Done
    X.expand_policy = policy
    SFK._install()


def probe(job):
    global BANDS
    f, s, sets, policy, bands = job
    BANDS = _bands(bands)
    _install()
    GF.update(mode="rec", fps=[], base=None, sets=sets, found=None, arm=None, post=None, policy=policy)
    SFK._play(f, s, "strike", None, -1)
    base, held, won = list(GF["fps"]), dict(SF["held"]), RF.ST["won"]
    sites = {}
    if policy:                                      # the policy test: from the first turn of ours holding `policy` fiefs
        t2 = min((t for t, h in held.items() if h >= policy), default=None)
        key = next((k for k, _, _ in base if t2 is not None and k[0] * 4 + k[1] >= t2), None)
        if key:
            sites[f"{policy}+"] = dict(site=key, held=held[t2])
        return dict(t="board", f=f, s=s, sets=sets, sites=sites, won=won, policy=policy)
    for lo, hi, b in BANDS:
        t_in = min((t for t, h in held.items() if lo <= h <= hi), default=None)
        if t_in is None or b in sites:
            continue
        GF.update(mode="from", fps=[], base=base, found=None, **{"from": t_in})
        SFK._play(f, s, "strike", None, -1)
        fd = GF["found"]
        if fd and fd["same_pre"]:
            bb = _band(fd["held"])
            if bb and bb not in sites:
                sites[bb] = dict(site=fd["site"], held=fd["held"])
    return dict(t="board", f=f, s=s, sets=sets, sites=sites, won=won)


def branch(job):
    f, s, sets, band, site, arm, k, policy = job
    _install()
    GF.update(mode="branch", sets=sets, arm=arm, post=None, policy=policy)
    fatal = SFK._play(f, s, "strike", site, k)
    return dict(t="branch", f=f, s=s, band=band, site=site, arm=arm, k=k, won=RF.ST["won"],
                fatal=fatal and fatal.get("cause"), post=GF["post"], held=sorted(SF["held"].items()),
                yr=[list(r) for r in SF["yr"] if r[0] >= site[0] - 1], conq=SF["conq"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--rule", action="append", required=True, help="module.ATTR=VALUE (repeatable)")
    ap.add_argument("--seeds", default="8000:4")
    ap.add_argument("--dice", type=int, default=4)
    ap.add_argument("--bands", default="1,2-4,5-8,9+", help="exact counts or ranges: '3,4,5' or '2-4,5-8,9+'")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--probe-only", action="store_true")
    ap.add_argument("--policy", action="store_true", help="the rule on from the first two-fief turn to the end (band 2+)")
    ap.add_argument("--policy-from", type=int, default=0, help="as --policy from the first turn holding N fiefs (band N+)")
    a = ap.parse_args()
    a.policy = a.policy_from or (2 if a.policy else 0)
    rows = []
    try:
        rows = [json.loads(x) for x in open(a.out)]
    except FileNotFoundError:
        pass
    s0, ns = map(int, a.seeds.split(":"))
    boards = [(f, s) for f in RF.FIEFS for s in range(s0, s0 + ns)]
    probed = {(r["f"], r["s"]): r for r in rows if r["t"] == "board"}
    done = {(r["f"], r["s"], r["band"], r["arm"], r["k"]) for r in rows if r["t"] == "branch"}
    bands = [f"{a.policy}+"] if a.policy else a.bands.split(",")
    with ProcessPoolExecutor(a.workers) as ex, open(a.out, "a") as fh:
        def put(futs):
            for fu in as_completed(futs):
                r = fu.result()
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                rows.append(r)
                if r["t"] == "board":
                    probed[r["f"], r["s"]] = r
        put([ex.submit(probe, (f, s, a.rule, a.policy, a.bands)) for f, s in boards if (f, s) not in probed])
        sites = [(f, s, b, v["site"]) for f, s in boards for b, v in probed[(f, s)]["sites"].items() if b in bands]
        count = {b: sum(1 for x in sites if x[2] == b) for b in bands}
        print(f"rule {a.rule}; boards {len(boards)}, sites {len(sites)} {count}, branches {len(sites) * 2 * a.dice}",
              flush=True)
        if a.probe_only:
            return
        jobs = [(f, s, a.rule, b, site, arm, k, a.policy) for f, s, b, site in sites for arm in ("rule", "base")
                for k in range(a.dice) if (f, s, b, arm, k) not in done]
        random.Random(6).shuffle(jobs)
        put([ex.submit(branch, j) for j in jobs])


if __name__ == "__main__":
    main()
