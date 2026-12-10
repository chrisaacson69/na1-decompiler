"""stepper.py - build the "NA1 Season Stepper" page from na1sim.trace outputs (2026-12-01).

The page (stepper_template.html: the swimlane of every fief x season, the ledger of the player's fiefs, the fief
panel, and since #123 the season's attack pricing) carries its games as one JSON array. A case list says which
traces go in and how each is introduced:

  [{"trace": "PATH.json", "label": "...", "note": "...", "focus": FIEF, "start": [YEAR, SEASON] or INDEX, "flags": "long_game flags past the preset, if any",
    "fief": START, "seed": SEED, "skill": N, "pred": true}, ...]

Since #145 each case's game is also replayed by na1sim.timeline (the same player, board and dice; checked against the
trace's yearly rows) and the predictions panel gets na1sim.predlog.view of it ("pred": false skips; a trace made before
#145 has no yearly rows and is skipped).

From tools/:  py -3.14 -m na1sim.stepper CASES.json OUT.html
Each trace is made with  py -3.14 -m na1sim.trace START SEED OUT.json --skill N --preset best.
The page is published as a private claude.ai artifact; the traces and the built page are not committed (the
traces regenerate from the case list's start, seed and skill).
"""
import json
import os
import sys

HERE = os.path.dirname(__file__)


def build(cases, out):
    games = []
    base = os.path.dirname(os.path.abspath(cases))
    for c in json.load(open(cases)):
        g = json.load(open(os.path.join(base, c["trace"])))
        st = c.get("start", 0)
        if isinstance(st, list):                  # [year, season] -> the season's index
            st = next(i for i, r in enumerate(g["seasons"]) if (r["y"], r["s"]) >= tuple(st))
        g.update(label=c["label"], note=c["note"], focus=c.get("focus", g["fief"]), start=st)
        if c.get("pred", True) and "yr" in g:         # #145: the predictions, from the same game replayed by timeline
            from . import timeline, predlog
            flags = f"--recover 1 --skill {c.get('skill', 2)} {c.get('flags', '')}".strip()
            tg = timeline.play((c["fief"], c["seed"], 0, flags))
            if json.loads(json.dumps(tg["yr"])) == json.loads(json.dumps(g["yr"])):
                g["pred"] = {str(t): v for t, v in predlog.view(tg).items()}
            else:
                print(f"{c['label']}: the timeline replay is not the traced game; no predictions")
        games.append(g)
    page = open(os.path.join(HERE, "stepper_template.html"), encoding="utf8").read()
    data = json.dumps(games, separators=(",", ":"), default=str).replace("</", "<\\/")
    open(out, "w", encoding="utf8").write(page.replace("__DATA__", data, 1))
    print(f"{len(games)} games, {os.path.getsize(out) / 1e6:.2f} MB -> {out}")


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
