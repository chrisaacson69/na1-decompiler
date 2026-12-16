"""holdfork.py - Chris's rule, decided before the dice (2026-12-16, the `engine` branch): take a fief only if it is
left SAFE or HUNTABLE, never COMING.

Under the preset (aim 4) a HUNTABLE prize already grades as SAFE in score's hold check (grade: quiet), so the base
player already takes SAFE and HUNTABLE prizes. The rule differs only where RISK 3 lets a COMING prize through (risk_ok:
its MIRR beats r). Sites are chosen before any outcome: on each board's quieted base game, every turn of any fief of
ours where the base player's best_attack strikes and the move's forecast leaves the prize COMING (score's own
gate_empire and grade), at 2 fiefs or more; per board, the first such turn in each stage band (2-4, 5-8, 9+).
Arms at the site, then the base player in every branch (rulefork's quieted dice; the site turn reseeded per stream as in
sitefork): strike (the base turn) and veto (that fief's strike declined for that turn: best_attack and coord_act find
nothing; the base decides again next season). A branch row as sitefork's plus fatal, and post: the prize's fief_state
after a won strike (the strike arm).
From tools/:
  py -3.14 -m na1sim.holdfork OUT.jsonl --seeds 8000:4 --dice 5 [--workers 12] [--probe-only]"""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import rulefork as RF, sitefork as SFK

SF = SFK.SF
HF = {}
BANDS = ((2, 4, "2-4"), (5, 8, "5-8"), (9, 99, "9+"))


def _band(h):
    return next((b for lo, hi, b in BANDS if lo <= h <= hi), None)


def _forecast(m, idx):
    """The base's best_attack move and the state its forecast leaves the prize in: (move, state, risky) or None."""
    from . import expand as X, forecast
    mv = X.best_attack(m, idx)
    if not mv:
        return None
    owner = m.fief_owner(idx)
    t = mv[0]
    risky = bool(X.RISK and X.risk_ok(m, idx, t))
    with forecast.held(m):
        if not X.player_war(m, idx, *mv):
            return None
        st = X.gate_empire(m, owner).get(t, X.SAFE)
        fs = X.fief_state(m, t)
    return [list(mv), st, X.grade(st), fs, risky]


def _install():
    from . import expand as X, memmap as M
    if HF.get("hooked"):
        return
    HF["hooked"] = True
    o_policy, o_best, o_coord = X.expand_policy, X.best_attack, X.coord_act

    def here(m, idx):
        return [m.r16(M.CURRENT_GAME_YEAR), m.season, idx]

    def best_attack(m, idx):
        if HF.get("arm") == "veto" and here(m, idx) == SF["site"]:
            return None
        return o_best(m, idx)

    def coord_act(m, idx, rng):
        if HF.get("arm") == "veto" and here(m, idx) == SF["site"]:
            return False
        return o_coord(m, idx, rng)
    X.best_attack, X.coord_act = best_attack, coord_act

    def policy(m, idx, rng):                        # below sitefork's wrapper (reseed, records)
        if HF.get("mode") == "probe" and m.season in X.SEASONS:
            me = m.fief_owner(idx)
            h = len(X.owned(m, me))
            band = _band(h)
            if band and band not in HF["sites"] and me == SF["owner"]:
                got = X._sealed(m, lambda: _forecast(m, idx))
                nconq = len(X.CONQ)
                o_policy(m, idx, rng)
                new = X.CONQ[nconq:]
                if (got and got[2] == X.RANK[X.COMING] and new and new[0][2] == idx and new[0][3] == got[0][0]
                        and new[0][4] == got[0][1]):        # the forecast move itself (not a wave on the same target)
                    HF["sites"][band] = dict(site=here(m, idx), held=h, move=got[0], state=got[1], fstate=got[3],
                                             risky=got[4])
                return
        o_policy(m, idx, rng)
        if HF.get("mode") == "branch" and HF.get("arm") == "strike" and here(m, idx) == SF["site"] \
                and HF.get("post") is None:
            c = X.CONQ[-1] if X.CONQ else None
            if c and c[2] == idx and (c[0], c[1]) == tuple(SF["site"][:2]):
                HF["post"] = dict(won=bool(c[5]), state=X.fief_state(m, c[3]) if c[5] else None)
    X.expand_policy = policy
    SFK._install()                                  # sitefork's wrapper on top


def probe(job):
    f, s = job
    _install()
    HF.update(mode="probe", sites={}, arm=None, post=None)
    SFK._play(f, s, "strike", None, -1)
    return dict(t="board", f=f, s=s, sites=HF["sites"], won=RF.ST["won"])


def branch(job):
    f, s, band, site, arm, k = job
    _install()
    HF.update(mode="branch", sites={}, arm=arm, post=None)
    fatal = SFK._play(f, s, "strike", site, k)
    t0 = site[0] * 4 + site[1]
    return dict(t="branch", f=f, s=s, band=band, site=site, arm=arm, k=k, won=RF.ST["won"],
                fatal=fatal and fatal.get("cause"), post=HF["post"], held=sorted(SF["held"].items()),
                struck=[c for c in SF["conq"] if c[0] == t0 and c[1] == site[2]],
                yr=[list(r) for r in SF["yr"] if r[0] >= site[0] - 1], conq=SF["conq"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--seeds", default="8000:4")
    ap.add_argument("--dice", type=int, default=5)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--probe-only", action="store_true")
    a = ap.parse_args()
    rows = []
    try:
        rows = [json.loads(x) for x in open(a.out)]
    except FileNotFoundError:
        pass
    s0, ns = map(int, a.seeds.split(":"))
    boards = [(f, s) for f in RF.FIEFS for s in range(s0, s0 + ns)]
    probed = {(r["f"], r["s"]): r for r in rows if r["t"] == "board"}
    done = {(r["f"], r["s"], r["band"], r["arm"], r["k"]) for r in rows if r["t"] == "branch"}
    with ProcessPoolExecutor(a.workers) as ex, open(a.out, "a") as fh:
        def put(futs):
            for fu in as_completed(futs):
                r = fu.result()
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                rows.append(r)
                if r["t"] == "board":
                    probed[r["f"], r["s"]] = r
        put([ex.submit(probe, b) for b in boards if b not in probed])
        sites = [(f, s, b, v["site"]) for f, s in boards for b, v in probed[(f, s)]["sites"].items()]
        count = {b: sum(1 for x in sites if x[2] == b) for _, _, b in BANDS}
        print(f"boards {len(boards)}, sites {len(sites)} {count}, branches {len(sites) * 2 * a.dice}", flush=True)
        if a.probe_only:
            return
        jobs = [(f, s, b, site, arm, k) for f, s, b, site in sites for arm in ("strike", "veto") for k in range(a.dice)
                if (f, s, b, arm, k) not in done]
        random.Random(5).shuffle(jobs)
        put([ex.submit(branch, j) for j in jobs])


if __name__ == "__main__":
    main()
