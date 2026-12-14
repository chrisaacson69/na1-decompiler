"""wait.py - the striker's wait census (#152, 2026-12-14): where the seasons between our attacks go.

Chris (#151): *I still don't think we have logistics right as it requires timing and planning*; and on the method,
a census of the striker's wait *is probably better than my overly detailed nitpick of a single run*. At skill 3 the
lord's death ends two thirds of the lost games (#137, #151), so the seasons between conquests are the deadline.

Reads replay records (na1sim.replay.cached: the race row's game with trace's per-turn recorder, checked against the
row). For each attack of ours (S on T in season t), the gap is every season after our previous attack up to t (the
first gap starts in Spring 1560). Each season of the gap gets one cause, read from S's turn that season (its start:
men, gold, the hire rate, and the line to T, trace's `lines`):
  strike                 the attack itself
  ready: summer          S holds the line, and Summer has no War
  ready: <block>         S holds the line, and trace's blocker on T says why no attack passed (no-win, prize-*,
                         other-*, capital, rice-shield)
  ready: not all safe    S holds the line, and a fief of ours is not quiet (no attack is looked at)
  ready: ok, waits       S holds the line, the blocker passes, and the turn did something else (the plan's timing)
  short: over the cap    the line is over S's header: hiring alone never reaches it (men are capped at the header)
  short: over a treasury the shortfall's hire costs more than S's header of gold: at least two hires
  short: had the gold    S's gold paid for the shortfall, and its turn did something else (what: `act`)
  short: gold elsewhere  S's gold did not, our other fiefs' gold over 20 did
  short: no gold         the whole empire's gold over 20 did not pay for it
  no turn / not a target S had no turn that season (not ours yet), or T was not among S's targets
From tools/:
  py -3.14 -m na1sim.wait OUT.json --race ../traces/refill/s3_141.jsonl --arm HE [--pick N] [--workers 18]
  py -3.14 -m na1sim.wait OUT.json --report
"""
import argparse
import collections as co
import json
import random
from concurrent.futures import ProcessPoolExecutor

READY_BLOCK = ("no-win", "prize", "other", "capital", "rice-shield")


def _t(y, s):
    return y * 4 + s


def classify(rec):
    """-> [gap]: dict(i, S, T, t0, t, won, held, seasons=[[t, cause, detail]])."""
    me = rec["me"]
    seasons = rec["seasons"]
    attacks = []
    for x in seasons:
        for i, info in x["turns"].items():
            if info.get("act") == "attack" and info.get("war"):
                attacks.append((_t(x["y"], x["s"]), int(i), int(info["war"]["tgt"]), bool(info["war"]["won"])))
    attacks.sort()
    by_t = {_t(x["y"], x["s"]): x for x in seasons}
    gaps, t0 = [], _t(1560, 0)
    for n, (t, S, T, won) in enumerate(attacks):
        rows = []
        for u in range(t0, t + 1):
            x = by_t.get(u)
            info = x and x["turns"].get(str(S))
            rows.append([u] + _cause(x, info, S, T, me, u == t) + [_fed(x, S)])
        held = sum(1 for b in (by_t[t]["board"] or []) if b and b[0] == me) if by_t.get(t) else None
        hires = []                              # S's own hires in the gap: [t, men, gold spent, gold after, tag, send]
        for u in range(t0, t):
            info = by_t.get(u) and by_t[u]["turns"].get(str(S))
            if info and info.get("act") == "hire" and "before" in info:
                ln = (info.get("lines") or {}).get(str(T))
                hires.append([u, info["after"][0] - info["before"][0], info["before"][1] - info["after"][1],
                              info["after"][1], info.get("tag"), ln and ln[0]])
        gaps.append(dict(i=n, S=S, T=T, t0=t0, t=t, won=won, held=held, seasons=rows, hires=hires))
        t0 = t + 1
    return gaps


def _cause(x, info, S, T, me, last):
    if not info:
        return ["no turn", None]
    if last and info.get("act") == "attack":
        return ["strike", None]
    ln = (info.get("lines") or {}).get(str(T))
    if ln is None or "before" not in info:
        return ["not a target", None]
    send, line, short, _ = ln
    men, gold, hdr = info["before"][0], info["before"][1], info["before"][7]
    rate = info.get("rate") or 50
    act = info.get("act")
    if short <= 0:
        if x["s"] == 1:
            return ["ready: summer", act]
        if not info.get("allsafe"):
            return ["ready: not all safe", act]
        why = (info.get("block") or {}).get(str(T))
        if why and why != "ok":
            k = why.split("-")[0] if why.split("-")[0] in ("prize", "other") else why
            return ["ready: " + k, why]
        return ["ready: ok, waits", act]
    cost = short * rate // 10
    others = sum(max(0, b[2] - 20) for i, b in enumerate(x["board"] or []) if b and b[0] == me and i != S)
    if line > hdr:
        return ["short: over the cap", [short, line, hdr, act]]
    if cost > hdr:
        return ["short: over a treasury", [short, cost, hdr, act, info.get("tag"), gold, others]]
    if gold - 20 >= cost:
        return ["short: had the gold", act]
    if gold - 20 + others >= cost:
        return ["short: gold elsewhere", [short, cost, gold, others]]
    return ["short: no gold", [short, cost, gold, others]]


_NAMES = None


def _names():
    """{the name a command prints: fief} (trace's Spy prints the loader's names)."""
    global _NAMES
    if _NAMES is None:
        from . import loader
        _NAMES = {getattr(p, "name", str(p.idx)): p.idx for p in loader.load_provinces()}
    return _NAMES


def _fed(x, S):
    """Our other fiefs' turns this season that fed S, [donor, what]: a Move or Send whose command names S ("move",
    "send", "send refused"), or a hire for the striker ("hire-move", whose Move comes the season after; its line may
    be another striker's)."""
    if not x:
        return []
    out = []
    for i, t in x["turns"].items():
        if int(i) == S:
            continue
        if t.get("tag") == "hire-move":
            out.append([int(i), "hire-move"])
            continue
        for seg in t.get("cmd", "").split("; "):
            w = seg.split(" to ")
            kind = seg.split(" ")[0]
            if len(w) == 2 and kind in ("move", "send") and _names().get(w[1].replace(" (refused)", "")) == S:
                out.append([int(i), kind + (" refused" if "(refused)" in seg else "")])
    return out


def work(job, code):
    from . import replay
    rec = json.loads(json.dumps(replay.cached(job, code), default=str))   # a fresh record keys fiefs by int
    return dict(f=rec["f"], s=rec["s"], d=rec["d"], won=rec["won"], end=rec["end"], won_year=rec["won_year"],
                matches=rec["matches"], gaps=classify(rec))


def run(a):
    from . import replay
    rows = [r for r in map(json.loads, open(a.race)) if r["arm"] == a.arm]
    if a.pick:
        random.Random(4).shuffle(rows)
        rows = rows[:a.pick]
    jobs = [(r["f"], r["s"], r["d"], r["flags"], False, r["yr"]) for r in rows]
    code = replay.code_hash()
    with ProcessPoolExecutor(min(a.workers, len(jobs))) as ex:
        games = list(ex.map(work, jobs, [code] * len(jobs), chunksize=4))
    bad = sum(g["matches"] is False for g in games)
    json.dump(dict(race=a.race, arm=a.arm, games=games), open(a.out, "w"), separators=(",", ":"))
    print(f"{len(games)} games -> {a.out}" + (f"; {bad} NOT reproducing their race rows" if bad else ""))


def _band(n):
    return "1" if n is not None and n <= 1 else "2-4" if n is not None and n <= 4 else "5-8" if n is not None and n <= 8 else "9+"


def report(D):
    games = D["games"]
    print(f"{len(games)} games ({sum(g['won'] for g in games)} won), arm {D['arm']} of {D['race']}")
    first, later = co.Counter(), co.Counter()
    by_band = co.defaultdict(co.Counter)
    gaps_first, gaps_later, nl = [], [], co.Counter()
    acts = co.defaultdict(co.Counter)
    feed = co.defaultdict(co.Counter)
    for g in games:
        for gap in g["gaps"]:
            c = first if gap["i"] == 0 else later
            (gaps_first if gap["i"] == 0 else gaps_later).append(gap["t"] - gap["t0"] + 1)
            band = _band((gap["held"] or 1) - 0)
            for t, cause, det, fed in gap["seasons"]:
                c[cause] += 1
                if gap["i"]:
                    by_band[band][cause] += 1
                    if cause in ("short: had the gold", "ready: ok, waits") and isinstance(det, str):
                        acts[cause][det] += 1
                    if cause == "short: over a treasury":
                        g = "gold >= half a treasury" if det[5] - 20 >= det[2] // 2 else "gold < half a treasury"
                        acts[f"{cause}, {g}"][f"{det[3]}" + (f"/{det[4]}" if det[4] else "")] += 1
                    feed[cause]["seasons"] += 1
                    feed[cause]["fed"] += bool(fed)
                    for _, k in fed:
                        feed[cause][k] += 1
            if gap["i"]:
                nl[band] += 1
    for name, c, gl in (("the first attack (from Spring 1560)", first, gaps_first),
                        ("every later attack (from our previous one)", later, gaps_later)):
        tot = sum(c.values())
        print(f"\n{name}: {len(gl)} gaps, {tot} seasons, mean {tot / max(1, len(gl)):.1f} seasons a gap")
        for k, v in c.most_common():
            print(f"  {k:24s} {v:7d}  {100 * v / max(1, tot):5.1f}%  {v / max(1, len(gl)):5.2f} a gap")
    print("\nlater gaps by fiefs held at the attack (seasons a gap):")
    keys = [k for k, _ in later.most_common()]
    print("  " + " " * 24 + "".join(f"{b:>9s}" for b in ("2-4", "5-8", "9+")))
    for k in keys:
        print(f"  {k:24s}" + "".join(f"{by_band[b][k] / max(1, nl[b]):9.2f}" for b in ("2-4", "5-8", "9+")))
    print("  " + "gaps".ljust(24) + "".join(f"{nl[b]:9d}" for b in ("2-4", "5-8", "9+")))
    print("\nlater gaps: our other fiefs feeding the striker, a season (fed: the share of seasons with any):")
    kinds = ("move", "hire-move", "send", "send refused")
    print("  " + " " * 24 + "".join(f"{k:>13s}" for k in kinds) + f"{'fed':>8s}")
    for k in keys:
        f = feed[k]
        n = max(1, f["seasons"])
        print(f"  {k:24s}" + "".join(f"{f[x] / n:13.2f}" for x in kinds) + f"{f['fed'] / n:8.2f}")
    tre = co.Counter()
    for g in games:
        for gap in g["gaps"]:
            if not gap["i"]:
                continue
            for t, cause, det, fed in gap["seasons"]:
                if cause == "short: over a treasury":
                    short, cost, hdr, act, tag, gold, others = det
                    low = gold - 20 < hdr // 2
                    fill = gold - 20 + others >= hdr                # the empire could fill S's treasury
                    tre[("striker under half a treasury" if low else "striker at half or more",
                         "the empire could fill it" if fill else "the empire could not")] += 1
    n = max(1, sum(tre.values()))
    print("\nlater gaps, short: over a treasury, by the striker's gold and the rest of the empire's (over 20 a fief):")
    for k, v in sorted(tre.items()):
        print(f"  {k[0]:32s} {k[1]:28s} {v:7d}  {100 * v / n:5.1f}%")
    _hires(games)
    for k, c in acts.items():
        print(f"\nwhat the striker's turn did, {k} (later gaps):",
              ", ".join(f"{a} {v}" for a, v in c.most_common()))


def _falls(u, t):
    """The Fall harvests (each takes men/2 gold and rice in upkeep) after season u, up to and including t."""
    return sum(1 for v in range(u + 1, t + 1) if v % 4 == 2)


def _hires(games):
    """Chris (#152): *could we have delayed the partial hires in order to use that to boom instead, and then full
    hires until predicted rate?* The striker's own hires in each gap: how early, the upkeep they paid before the
    strike, and the gold left over them (the War gold kept)."""
    for name, pick in (("the first attack", lambda i: i == 0), ("later attacks", lambda i: i > 0)):
        men = spent = upkeep = gaps = 0
        early = co.Counter()
        kept, sends = [], []
        for g in games:
            for gap in g["gaps"]:
                if not pick(gap["i"]):
                    continue
                gaps += 1
                for u, h, cost, after, tag, send in gap["hires"]:
                    if h <= 0:
                        continue
                    f = _falls(u, gap["t"])
                    men += h
                    spent += max(0, cost)
                    upkeep += h // 2 * f
                    early[min(f, 3)] += h
                    kept.append(after)
                    if send is not None:
                        sends.append(send)
        if not men:
            continue
        print(f"\n{name}: the striker's own hires before the strike ({gaps} gaps): {men} men, {men / gaps:.0f} a gap,"
              f" {spent} gold ({spent / men:.1f} a man)")
        print("  men by Fall harvests between the hire and the strike: " +
              ", ".join(f"{('0', '1', '2', '3+')[k]}: {100 * early[k] / men:.0f}%" for k in range(4)))
        print(f"  upkeep those men paid before the strike: {upkeep} gold and as much rice"
              f" ({100 * upkeep / max(1, spent):.0f}% of their hire gold)")
        if sends:
            print(f"  gold left after a hire: mean {sum(kept) / len(kept):.0f}; the line's send then: mean"
                  f" {sum(sends) / len(sends):.0f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--race")
    ap.add_argument("--arm", default="HE")
    ap.add_argument("--pick", type=int, default=0, help="this many rows at random (0: all)")
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if a.report:
        report(json.load(open(a.out)))
    else:
        run(a)


if __name__ == "__main__":
    main()
