"""replay.py - a race row replayed with every recorder on, for the game viewer (Chris, 2026-12-10, #147: *make the
stepper and the timeline more adaptable so we can hook them directly into results and keep them in sync ... they
already take up almost 1 GB in testing, so we will have to make choices*).

Chris's choices: the race rows are the record and a replay is a cache (replayed on demand, gzipped under
traces/replay/, --prune clears it); a replay captures everything, the per-season attack pricing only when asked
(--pricing: walls.probe re-prices every pair each season); one viewer (viewer_template.html: the macro timeline over
the stepper's seasons).

record(job) plays the row (timeline.play: dicerace.run, the same player, board and dice) with trace's per-turn
recorder installed inside it and predlog's hooks on, and checks the yearly rows against the race row's. A game record:
  f, s, d, flags, me, won, won_year, end, end_year, yr, matches (the race row's yearly rows reproduced), events
  (timeline's: battles with the survivors, disasters, deaths, successions), pred (predlog.view: per season, the
  campaign plans, the MIRR line, the strikes and the running totals), seasons: per season
    y, s, board (every fief at the season's first turn of ours: owner, men, gold, rice, wealth, loyalty, town, output,
    header, morale, capital, the harvest's gold and rice: forecast.harvest_yields), turns (each turn of ours: state, own line, the cheapest target, why no attack, the
    command and the rule that took it), walls and scare (with --pricing: walls.probe, scare_map.read), c (per clan: fiefs, men, gold, rice, output,
    wealth), h (per clan: the Fall harvest), idle (our men over our lines), keep, age (our lord).
The cache key is the row's flags, dice, start and seed, the pricing switch and a hash of every na1sim source file,
so a replay made by other code is never served.

From tools/:
  py -3.14 -m na1sim.replay OUT_DIR --race S3.jsonl --race S2.jsonl --arm ARM --pick won:4,old-age:4,invaded:3
  py -3.14 -m na1sim.replay OUT_DIR --race S3.jsonl --race S2.jsonl --arm ARM --pick "" --cases na1sim/stepper_cases.json --pricing
  py -3.14 -m na1sim.replay OUT_DIR --game F:S:D --flags "--recover 1 --skill 3" [--pricing]
  py -3.14 -m na1sim.replay --prune
  py -3.14 -m na1sim.replay OUT_DIR --pick ""                     (no games: rebuilds the page, the map and index.json)
--pick draws from each --race; --game and --cases take the --race row's flags (and check against it) when there is one.
OUT_DIR gets index.html (the viewer), map17.png (the board), index.json (the board's names, clans, neighbours and map anchors, one line per game; a later run
adds to it) and g_<key>.json (each game); publish the folder as the "NA1 Game Viewer" artifact (the page and its files).
"""
import argparse
import gzip
import hashlib
import json
import os
import random
import shlex
import shutil
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.normpath(os.path.join(HERE, "..", "..", "traces", "replay"))
BASE = "--recover 1"


def code_hash():
    """Every na1sim source the game runs on, and of this file only the code that makes a record (record), so an edit
    to the viewer's index or the command line keeps the cache."""
    import inspect
    h = hashlib.sha1()
    for n in sorted(os.listdir(HERE)):
        if n.endswith(".py") and n not in ("replay.py", "wait.py"):     # wait.py only reads records
            h.update(n.encode())
            h.update(open(os.path.join(HERE, n), "rb").read())
    h.update(inspect.getsource(record).encode())
    return h.hexdigest()[:12]


def same_game(a, b):
    """Two runs' yearly rows describe the same game: the game's state (year, held, live, owners, age, exposed, bill,
    men) year by year. The economy columns are an instrument (the Economic Index until 2026-12-15, the harvest since),
    so they are left out and older race rows still check."""
    return [list(r[:8]) for r in a] == [list(r[:8]) for r in b]


def cache_key(flags, d, f, s, pricing, code):
    return hashlib.sha1(f"{flags}|{d}|{f}|{s}|{int(bool(pricing))}|{code}".encode()).hexdigest()[:16]


def record(job):
    """(f, s, d, flags, pricing, the race row's yearly rows or None) -> the game record."""
    f, s, d, flags, pricing, yr = job
    from . import timeline, trace, predlog
    timeline._hooks()                           # first: closing trace's Spy must not strip timeline's patches
    rows = []
    undo = trace.install(rows, pricing=pricing)
    try:
        tg = timeline.play((f, s, d, flags))
    finally:
        undo()
    by = {(r["y"], r["s"]): r for r in rows}
    seasons = []
    for x in tg["seasons"]:
        if tg["won_year"] and x["y"] > tg["won_year"]:
            break                               # won: the reader plays out the game (read up to unification)
        r = by.get((x["y"], x["s"]), {})
        seasons.append(dict(y=x["y"], s=x["s"], board=r.get("board"), turns=r.get("turns", {}), walls=r.get("walls"), scare=r.get("scare"),
                            c=x["c"], h=x["h"], idle=x["idle"], keep=x["keep"], age=x["age"]))
    return dict(f=f, s=s, d=d, flags=flags, me=tg["me"], won=tg["won"], won_year=tg["won_year"], end=tg["end"],
                end_year=tg["end_year"], yr=tg["yr"], events=tg["events"], seasons=seasons,
                pred={str(t): v for t, v in predlog.view(tg).items()},
                matches=None if yr is None else same_game(json.loads(json.dumps(tg["yr"])), yr))


def cached(job, code):
    """record(job) through the cache."""
    f, s, d, flags, pricing, yr = job
    path = os.path.join(CACHE, cache_key(flags, d, f, s, pricing, code) + ".json.gz")
    if os.path.exists(path):
        with gzip.open(path, "rt", encoding="utf8") as fh:
            rec = json.load(fh)
        if yr is not None and rec.get("matches") is None:
            rec["matches"] = same_game(rec["yr"], yr)
        return rec
    rec = record(job)
    os.makedirs(CACHE, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf8") as fh:
        json.dump(rec, fh, separators=(",", ":"), default=str)
    return rec


def _skill(flags):
    toks = shlex.split(flags)
    return int(toks[toks.index("--skill") + 1]) if "--skill" in toks else 2


def cause(row):
    if row["won"]:
        return "won"
    c = (row.get("fatal") or {}).get("cause")
    return {"lord died": "old-age", "invasion": "invaded"}.get(c, c or "other")


def summary(rec, key, arm, names, case=None):
    """One line of index.json: what the viewer's game list shows and filters on (a stepper case's label and note)."""
    sk = _skill(rec["flags"])
    held = [y[1] for y in rec["yr"]]
    first2 = next((i for i, n in enumerate(held) if n >= 2), None)
    top, run, best = 0, 0, 0
    for n in held:
        if n > top:
            top, run = n, 0
        elif top >= 2:
            run += 1
            best = max(best, run)
    out = "won" if rec["won"] else {"lord died": "old age", "invasion": "invaded"}.get(rec["end"], rec["end"] or "other")
    when = rec["won_year"] if rec["won"] else (1560 + rec["end_year"] if rec["end_year"] is not None else None)
    last = max((int(t) for t in rec["pred"]), default=None)
    run_ = rec["pred"][str(last)]["run"] if last is not None else None
    return dict(key=key, arm=arm, f=rec["f"], s=rec["s"], d=rec["d"], skill=sk, flags=rec["flags"], outcome=out,
                year=when, peak=max(held, default=0), first2=first2, stall=best, matches=rec["matches"],
                label=(case or {}).get("label") or f"{names[rec['f']]} s{rec['s']} d{rec['d']}, skill {sk}: {out}" +
                (f" {when}" if when else ""), note=(case or {}).get("note"), pricing=any(x.get("walls") for x in rec["seasons"]),
                run=run_)


def board_info():
    from . import loader, deaths, setup, memmap as M
    names = [getattr(p, "name", str(p.idx)) for p in sorted(loader.load_provinces(), key=lambda p: p.idx)]
    m = setup.build_board(skill=2, seed=0, player_fief=0)
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    names = [{"Yamashir": "Yamashiro"}.get(x, x) for x in names[:n]]     # the ROM keeps eight letters
    nb = {str(i): [b for b in m.neighbor_rows.get(i, []) if b < n] for i in range(n)}
    return dict(names=names, clans=deaths.NAMES, neighbors=nb,
                fields=["owner", "men", "gold", "rice", "wealth", "loyalty", "town", "output", "header", "morale", "capital",
                        "hgold", "hrice"])


def board_map(out_dir, scale=2):
    """The viewer's board (Chris, 2026-12-14: *a turn by turn graphic that shows the economy and army level of all fiefs
    ... having the physical locations tied to them help show what is strong and what is weak*): the 17-fief scenario's
    strategic map as the cartridge draws it (tools/render-strategic-map.py: sections 0-1, record-aligned), saved as
    map17.png, and each fief's anchor, the centre of its number on the map, from the sections' fief records. A record's
    fief id is the sim's index (the map's numbers are id + 1); adjacent fiefs' anchors sit 122 px apart on average,
    other pairs 299."""
    import importlib.util
    path = os.path.join(HERE, "..", "render-strategic-map.py")
    spec = importlib.util.spec_from_file_location("render_strategic_map", path)
    rs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rs)
    vm = rs.NobunagaVM()
    img, fief_px = rs.render_faithful_stitch(vm, rs.load_palettes(vm), [0, 1], scale=scale, labels=False)
    img.save(os.path.join(out_dir, "map17.png"))
    return dict(image="map17.png", size=[img.width, img.height], at={str(k - 1): list(v) for k, v in sorted(fief_px.items())})


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", nargs="?")
    ap.add_argument("--race", action="append", default=[], help="race rows (repeatable; --pick draws from each)")
    ap.add_argument("--arm", default="base")
    ap.add_argument("--pick", default="won:4,old-age:4,invaded:2", help="cause:N,... (won, old-age, invaded, revolt, any)"
                    " from each --race; '' for none")
    ap.add_argument("--game", action="append", default=[], help="F:S:D (with --flags, or the --race row's)")
    ap.add_argument("--cases", help="a stepper_cases.json: its games (dice 0, the --race row's flags), labels and notes")
    ap.add_argument("--flags", default=BASE)
    ap.add_argument("--pricing", action="store_true")
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--prune", action="store_true", help="clear the replay cache")
    a = ap.parse_args()
    if a.prune:
        n = len(os.listdir(CACHE)) if os.path.isdir(CACHE) else 0
        shutil.rmtree(CACHE, ignore_errors=True)
        print(f"pruned {n} cached replays from {CACHE}")
        return
    jobs = []                                   # (f, s, d, flags, pricing, yr), arm, case
    rows_all = []
    for path in a.race:
        rows = [r for r in map(json.loads, open(path)) if r["arm"] == a.arm]
        rows_all += rows
        random.Random(4).shuffle(rows)
        for spec in filter(None, a.pick.split(",")):
            c, n = spec.split(":")
            jobs += [((r["f"], r["s"], r["d"], r["flags"], a.pricing, r["yr"]), a.arm, None)
                     for r in rows if c == "any" or cause(r) == c][:int(n)]
    by = {(r["f"], r["s"], r["d"], _skill(r["flags"])): r for r in rows_all}

    def job(f, s, d, skill, flags, case=None):
        r = by.get((f, s, d, skill))
        if r is not None:
            return ((f, s, d, r["flags"], a.pricing, r["yr"]), a.arm, case)
        return ((f, s, d, flags, a.pricing, None), "game", case)
    for g in a.game:
        f, s, d = map(int, g.split(":"))
        jobs.append(job(f, s, d, _skill(a.flags), a.flags))
    for c in json.load(open(a.cases)) if a.cases else []:
        f, s, sk = int(c["fief"]), int(c["seed"]), int(c.get("skill", 2))
        if c.get("flags"):                      # a case under other flags (an older player): played as given, no row
            jobs.append(((f, s, 0, c["flags"], a.pricing, None), c.get("arm", "game"), c))
        else:
            jobs.append(job(f, s, 0, sk, BASE + (f" --skill {sk}" if sk != 2 else ""), c))
    seen, uniq = set(), []
    for j in jobs:                              # a case drawn twice (a pick and a case) is one game; the case's label wins
        k = j[0][:5]
        if k in seen:
            if j[2] is not None:
                uniq = [u for u in uniq if u[0][:5] != k] + [j]
            continue
        seen.add(k)
        uniq.append(j)
    jobs = uniq
    code = code_hash()
    with ProcessPoolExecutor(min(a.workers, max(1, len(jobs)))) as ex:
        recs = list(ex.map(cached, [j for j, _, _ in jobs], [code] * len(jobs)))
    info = board_info()
    os.makedirs(a.out, exist_ok=True)
    info["map"] = board_map(a.out)
    idx = os.path.join(a.out, "index.json")
    old = json.load(open(idx))["games"] if os.path.exists(idx) else []
    games = []
    for (j, arm, case), rec in zip(jobs, recs):
        k = cache_key(j[3], j[2], j[0], j[1], j[4], code)
        json.dump(rec, open(os.path.join(a.out, f"g_{k}.json"), "w"), separators=(",", ":"), default=str)
        games.append(summary(rec, k, arm, info["names"], case))
    new = {g["key"] for g in games}
    keep = [g for g in old if g["key"] not in new and os.path.exists(os.path.join(a.out, f"g_{g['key']}.json"))]
    json.dump(dict(info, games=keep + games), open(idx, "w"), separators=(",", ":"))
    shutil.copy(os.path.join(HERE, "viewer_template.html"), os.path.join(a.out, "index.html"))
    bad = [g["label"] for g in games if g["matches"] is False]
    print(f"{len(games)} games ({len(keep)} kept) -> {a.out}" + (f"; NOT reproducing their race rows: {bad}" if bad else ""))


if __name__ == "__main__":
    main()
