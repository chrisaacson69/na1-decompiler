"""stories.py - the stories of the losses (#136, 2026-12-08).

Chris: *the non-starts that die of old age or late invasions are possibly ones that got hit over and over by disaster,
or had a large neighbour where they were bogged down in defense men and had nothing left for growth ... we might be
able to remeasure to get better stories on our losses.* The race rows say only how a game ended. This replays the
losses (timeline.play: the same player, board and dice as the race row, every clan each season, every event) beside a
matched control, a won game on the same start, and compares them over the same early years:
  the start      our men and harvest at the first season, against the start's median (the setup dice)
  disasters      plague / typhoon / uprising on a fief of ours, and the men plague took, per fief-year
  attacks        the AI's attacks on us per year, and the fiefs they took
  the giant      the largest rival clan's fiefs and harvest against ours
  the burden     our keep (sum of own_need) against our men, and idle men
  growth         fiefs held, our harvest, by year
  churn          our conquests lost within a season
and, for each invasion loss, what happened in the two seasons before the fatal attack (a disaster, an earlier attack).
From tools/:
  py -3.14 -m na1sim.stories OUT.json --race ../traces/refill/base134.jsonl --race ../traces/refill/base134ho.jsonl
  py -3.14 -m na1sim.stories OUT.json --report [--window 10]
"""
import argparse
import collections as co
import json
import random
import statistics as st
from concurrent.futures import ProcessPoolExecutor

CLASSES = ("invaded y1", "invaded y2-3", "invaded y4+", "old age", "revolt")


def klass(r):
    f = r["fatal"] or {}
    c = f.get("cause")
    if r["won"]:
        return "won"
    if c == "invasion":
        y = f.get("year") or 0
        return "invaded y1" if y <= 1 else "invaded y2-3" if y <= 3 else "invaded y4+"
    if c == "lord died":
        return "old age"
    return "revolt" if c in ("revolt", "riot") else c or "other"


def pick(rows, classes, seed=5):
    """Every loss of the classes (in a seeded random order), each with a won game on the same start (matched, without
    replacement where possible)."""
    rng = random.Random(seed)
    rows = list(rows)
    rng.shuffle(rows)
    wins = co.defaultdict(list)
    for r in rows:
        if r["won"]:
            wins[r["f"]].append(r)
    for v in wins.values():
        rng.shuffle(v)
    used = co.Counter()
    out = []
    for r in rows:
        k = klass(r)
        if k in classes and wins[r["f"]]:
            w = wins[r["f"]][used[r["f"]] % len(wins[r["f"]])]
            used[r["f"]] += 1
            out.append((r, k, w))
    return out


def play(job):
    from . import timeline
    f, s, d, flags = job
    return timeline.play((f, s, d, flags))


def run(out, races, classes, workers, limit=0, arm="base"):
    from . import loader
    rows = [json.loads(x) for p in races for x in open(p)]
    rows = [r for r in rows if r.get("arm", "base") == arm]
    picks = pick(rows, classes)
    if limit:
        picks = picks[:limit]
    jobs, meta = [], []
    for r, k, w in picks:
        for g, role in ((r, k), (w, "control")):
            jobs.append((g["f"], g["s"], g["d"], g.get("flags") or "--recover 1"))
            meta.append(dict(role=role, pair=len(meta) // 2, fatal=g["fatal"], yr=g["yr"]))
    with ProcessPoolExecutor(workers) as ex:
        games = list(ex.map(play, jobs))
    ok = 0
    for g, m_ in zip(games, meta):
        uy = next((y[0] for y in m_["yr"] if y[1] == y[2]), None)
        f = m_["fatal"] or {}
        ok += (g["won_year"] == uy) if g["won"] else (g["end"], g["end_year"]) == (f.get("cause"), f.get("year"))
        g.update(m_)
    print(ok, "of", len(games), "replays end as their race rows")
    provs = loader.load_provinces()
    lords = {d.id: d.name for d in loader.load_daimyos()}
    json.dump(dict(fiefs=[p.name for p in provs], lords={str(k): v for k, v in lords.items()}, games=games),
              open(out, "w"), separators=(",", ":"))
    print(len(picks), "losses with matched wins replayed")


# --- the report ---------------------------------------------------------------------------------------------------

def features(g, window):
    """Per game, over years 1..window (the game's own first year = 1) or its end if sooner."""
    me = str(g["me"])
    S = g["seasons"]
    if not S:
        return None
    y0 = S[0]["y"]
    W = [x for x in S if x["y"] - y0 < window]
    mine = lambda x: x["c"].get(me, [0, 0, 0, 0, 0, 0])
    fy = sum(mine(x)[0] for x in W) / 4 or 1e-9               # fief-years held in the window
    ev = [e for e in g["events"] if e[0] - y0 < window]
    plague = typhoon = upr = plague_men = 0
    for e in ev:
        if e[2] != "event":
            continue
        for h in e[3]:
            if str(h["o"]) == me:
                if h["kind"] == "plague":
                    plague += 1
                    plague_men += max(0, h["men"][0] - h["men"][1])
                elif h["kind"] == "typhoon":
                    typhoon += 1
                elif h["kind"] == "uprising":
                    upr += 1
    att = [e for e in ev if e[2] == "battle" and str(e[3]["do"]) == me and str(e[3]["ao"]) != me]
    lost = sum(1 for e in att if e[3]["won"])
    conq = [e for e in ev if e[2] == "battle" and str(e[3]["ao"]) == me and e[3]["won"]]
    churn = 0
    for e in conq:
        t0, fief = e[0] * 4 + e[1], e[3]["d"]
        churn += any(b[2] == "battle" and b[3]["d"] == fief and str(b[3]["do"]) == me and b[3]["won"]
                     and t0 <= b[0] * 4 + b[1] <= t0 + 1 for b in ev)
    years = sorted({x["y"] for x in W})
    nyears = max(1, len(years))

    def at(yy, j):
        xs = [x for x in W if x["y"] - y0 == yy and x["s"] == 2]
        return mine(xs[0])[j] if xs else None

    def harvest(x, c):
        return x["h"].get(c, 0)
    fall = [x for x in W if x["s"] == 2]
    rival = []
    for x in fall:
        others = {c: v for c, v in x["c"].items() if c != me}
        if others:
            big = max(others, key=lambda c: (others[c][0], others[c][1]))
            rival.append((others[big][0], max(1, mine(x)[0]), harvest(x, big), max(1, harvest(x, me))))
    keep = [x["keep"] / max(1, mine(x)[1]) for x in W if mine(x)[1]]
    idle = [x["idle"] / max(1, mine(x)[1]) for x in W if mine(x)[1]]
    first = S[0]
    return dict(
        men0=mine(first)[1], gold0=mine(first)[2],
        plague=plague / fy, typhoon=typhoon / fy, uprising=upr / fy, plague_men=plague_men / nyears,
        attacks=len(att) / nyears, fiefs_lost=lost / nyears, churn=churn,
        fiefs5=at(4, 0), fiefs10=at(9, 0),
        rival_fiefs=st.median(r[0] / r[1] for r in rival) if rival else None,
        rival_harvest=st.median(r[2] / r[3] for r in rival) if rival else None,
        keep=st.median(keep) if keep else None, idle=st.median(idle) if idle else None)


def before_fatal(g):
    """For an invasion loss: what hit us in the two seasons before the fatal attack."""
    me = str(g["me"])
    f = g["fatal"] or {}
    if f.get("cause") != "invasion":
        return None
    y0 = g["seasons"][0]["y"] if g["seasons"] else 0
    t = (y0 + (f.get("year") or 1) - 1) * 4 + (f.get("season") or 0)
    out = co.Counter()
    for e in g["events"]:
        te = e[0] * 4 + e[1]
        if not t - 2 <= te <= t:
            continue
        if e[2] == "event" and any(str(h["o"]) == me and h["kind"] in ("plague", "typhoon", "uprising") for h in e[3]):
            out["disaster"] += 1
        if e[2] == "battle" and str(e[3]["do"]) == me and str(e[3]["ao"]) != me and te < t:
            out["earlier attack"] += 1
        if e[2] == "battle" and str(e[3]["ao"]) == me and te < t:
            out["our own attack"] += 1
    return out


def report(D, window):
    games = D["games"]
    pairs = co.defaultdict(dict)
    for g in games:
        pairs[g["pair"]][g["role"] if g["role"] == "control" else "loss"] = g
    by = co.defaultdict(list)
    for p in pairs.values():
        if "loss" in p and "control" in p:
            by[p["loss"]["role"]].append(p)
    keys = ["men0", "plague", "typhoon", "uprising", "plague_men", "attacks", "fiefs_lost", "churn", "fiefs5", "fiefs10",
            "rival_fiefs", "rival_harvest", "keep", "idle"]
    print(f"each loss against a won game on the same start, years 1-{window} (medians; per fief-year for the disasters)")
    for k in CLASSES:
        P = by.get(k)
        if not P:
            continue
        L = [features(p["loss"], window) for p in P]
        C = [features(p["control"], window) for p in P]
        print(f"\n{k}: {len(P)} games  (loss | won control)")
        for key in keys:
            lv = [x[key] for x in L if x and x[key] is not None]
            cv = [x[key] for x in C if x and x[key] is not None]
            if lv and cv:
                print(f"  {key:14} {st.median(lv):8.2f} | {st.median(cv):8.2f}    mean {st.mean(lv):7.2f} | {st.mean(cv):7.2f}")
        bf = [before_fatal(p["loss"]) for p in P]
        bf = [x for x in bf if x is not None]
        if bf:
            n = len(bf)
            print(f"  the two seasons before the fatal attack ({n}): a disaster on us {sum(1 for x in bf if x['disaster'])},"
                  f" an earlier attack on us {sum(1 for x in bf if x['earlier attack'])},"
                  f" our own attack {sum(1 for x in bf if x['our own attack'])}, none of these"
                  f" {sum(1 for x in bf if not x)}")
        starts = co.Counter(D["fiefs"][p["loss"]["f"]] if p["loss"]["f"] < len(D["fiefs"]) else p["loss"]["f"] for p in P)
        print("  starts: " + ', '.join(f"{a} {v}" for a, v in starts.most_common(6)))
        series(P)


def _shares(g):
    """{game year: (our fiefs, our share of the map's Fall harvest, the largest rival's share, its fiefs)}."""
    me, out = str(g["me"]), {}
    S = g["seasons"]
    if not S:
        return out
    y0 = S[0]["y"]
    for x in S:
        if x["s"] != 2:
            continue
        tot = sum(x["h"].values()) or 1
        ours = x["h"].get(me, 0)
        others = {c: v for c, v in x["h"].items() if c != me}
        big = max(others, key=others.get) if others else None
        out[x["y"] - y0] = (x["c"].get(me, [0])[0], ours / tot, (others[big] / tot) if big else 0,
                            x["c"].get(big, [0])[0] if big else 0)
    return out


def series(P):
    """The growth race: by game year, our fiefs and harvest share of the map against the largest rival's, loss | control."""
    L = [_shares(p["loss"]) for p in P]
    C = [_shares(p["control"]) for p in P]
    print("  the growth race (Fall; medians over the games still going): year: our fiefs, our share of the map's harvest,"
          " the largest rival's share and fiefs  (loss | won control)")
    for yy in range(0, 46, 5):
        lv = [x[yy] for x in L if yy in x]
        cv = [x[yy] for x in C if yy in x]
        if len(lv) < 5:
            continue
        cell = lambda v: (f"{st.median(a[0] for a in v):4.1f} f, {100 * st.median(a[1] for a in v):4.1f}% vs"
                          f" {100 * st.median(a[2] for a in v):4.1f}% ({st.median(a[3] for a in v):3.1f} f)") if v else "-"
        print(f"    year {yy:2} ({len(lv):3} | {len(cv):3}): {cell(lv)}  |  {cell(cv)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--race", action="append", default=[])
    ap.add_argument("--classes", default="invaded y2-3,invaded y4+,old age")
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--window", type=int, default=10)
    ap.add_argument("--limit", type=int, default=0, help="only the first N losses (seeded random order)")
    ap.add_argument("--arm", default="base", help="the race rows' arm to read (e.g. S3)")
    a = ap.parse_args()
    if not a.report:
        run(a.out, a.race, set(a.classes.split(",")), a.workers, a.limit, a.arm)
    report(json.load(open(a.out)), a.window)


if __name__ == "__main__":
    main()
