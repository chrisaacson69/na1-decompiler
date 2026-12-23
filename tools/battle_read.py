#!/usr/bin/env python3
"""battle_read.py - NA1 gameplay VIDEO -> one record per battle: every command, from square, to square.

The battle half of video_read.py (which reads the strategic game), kept apart so battle rules can be
trained and tested without the rest of the game. Script only, no inference: text and unit numbers are
matched against the cartridge's font, the side comes from the clan crest, and the square from which
of the game's three map windows is up. What the screen does not settle is written as null.

  ingest  VIDEO LOG [--out FILE]      battle spans named by LOG (video_read's) -> board screens (.jsonl)
  build   BOARDS [--out FILE]         board screens -> battles.jsonl, one battle a line
  show    BATTLES [N]                 battle N as text (default: every battle)
  check   BATTLES                     every command against the game's rules (na1sim, the ROM's terrain)

Squares are (column 0-10, row 0-4) as in na1sim (`strike.CELLS`); fiefs are the game's numbers (1-17).

A battle: n, t, year, season, fief, attacker, defender, ours ("att"/"def"), start (each side's gold, rice,
men), deploy (the board at the first order), acts, end (the closing message), result.
An act: t, day, side ("us"/"them"), unit (1-5), verb, from, to, dir, target (enemy unit), men / foe
([before, after] of the unit and of its target), says (messages), tried ([verb, direction or target]: menus opened before the final one), inferred (true: the unit was not read, it is
the next in order), worked_out (squares from the menu's direction, not seen), skipped (units whose order just
before went unread), board (every unit before it: side+unit ->
[col, row, men]).
Our verb and direction are the menu's. The enemy's are what the board did: move, attack (men fell on both
sides), hold; `bribe` when the game says so.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import video_read as V

US = "Kitabata"
# Kitabata's crest: the 3 flag tiles beside the unit number, as the video shows them (# = lit field)
CREST = """
######## ######## ########
######## ##....## ########
######## #.####.# ########
######## #......# ########
######## #......# ########
######## #.####.# ########
######## ##....## ########
######## ######## ########"""
LEADS = {"O": "........ ...##... ..#..#.. .#....#. .#....#. ..#..#.. ...##... ........",
         "X": "........ .#....#. ..#..#.. ...##... ...##... ..#..#.. .#....#. ........"}
DIRS = {"Up": 4, "Up Rt": 5, "Down Rt": 2, "Down": 1, "Down Lt": 0, "Up Lt": 3}      # step_coord_by_direction


FIT = 0.9                          # least likeness of the map on screen to the ROM's: the right window 0.98, a wrong one <= 0.54


def bitmap(art):
    a = np.array([[c == "#" for c in row] for row in art.split()], np.float32)
    return a


def norm(v):
    v = v.astype(np.float32).ravel()
    v = v - v.mean()
    return v / (np.linalg.norm(v) + 1e-6)


CREST_Z = norm(bitmap(CREST.replace(" ", "")).reshape(8, 24))
LEAD_Z = {k: norm(bitmap(a)) for k, a in LEADS.items()}


# ---- one screen ------------------------------------------------------------------------------
def window(ch):
    """The map window's first column (0, 3 or 6), or None while it is being redrawn. The arrows name
    it; the half-square stagger of the five columns has to agree."""
    left, right = (ch[0, 9:11] != " ").any(), (ch[0, 25:27] != " ").any()
    first = {(False, True): 0, (True, True): 3, (True, False): 6}.get((left, right))
    if first is None:
        return None
    for i in range(5):
        low = (first + i) & 1
        c = slice(8 + 4 * i, 12 + 4 * i)
        top, bottom = (ch[1:3, c] != " ").any(), (ch[21:23, c] != " ").any()
        if (top and low) or (bottom and not low):     # (a blank there can be off the fief's edge)
            return None
    return first


def fief_picture(fief):
    """The ROM's own drawing of a fief's battle map: {(col, row): the top half of the square, normalized}.
    Units are drawn on the bottom half, so the top always shows the ground."""
    import importlib.util, tempfile
    spec = importlib.util.spec_from_file_location("rft", Path(__file__).with_name("render-fief-truecolor.py"))
    rft = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rft)
    import contextlib, io
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        a = np.array(rft.render(fief - 1, 17, scale=1, out_path=Path(d) / "m.png").convert("L"), np.float32)
    return {(c, r): a[r * 32 + 16 * (c & 1):][:16, c * 32:c * 32 + 32] for c in range(11) for r in range(5)}


def ground(px, pic, first):
    """How well the picture fits the fief drawn with `first` as the leftmost column (correlation)."""
    a, b = [], []
    for i in range(5):
        for row in range(5):
            y = 3 + 4 * row + 2 * ((first + i) & 1) - 2
            sq = px[y:y + 2, 8 + 4 * i:12 + 4 * i].reshape(2, 4, 8, 8).transpose(0, 2, 1, 3).reshape(16, 32)
            if (sq > 240).mean() < 0.9:                              # not under the white cursor
                a.append(sq)
                b.append(pic[first + i, row])
    return float(norm(np.array(a)) @ norm(np.array(b))) if a else 0.0


def units(ch, px, first):
    """[side, unit, col, row, men] on the visible map, and the squares hidden by the white cursor."""
    out, hidden = [], []
    for i in range(5):
        col = first + i
        for row in range(5):
            x, y = 8 + 4 * i, 3 + 4 * row + 2 * (col & 1)
            if (ch[y:y + 2, x:x + 4] == V.BLOCK).sum() >= 3:
                hidden.append([col, row])
                continue
            men = "".join(ch[y + 1, x:x + 4])
            if not re.fullmatch(r" *\d+", men):
                continue
            lead = ch[y, x]
            z = norm(px[y, x].reshape(8, 8))
            score = {k: float(z @ t) for k, t in LEAD_Z.items()}
            if max(score.values()) > 0.75:
                unit = 1
            elif lead in "2345":
                unit = int(lead)
            else:
                hidden.append([col, row])          # a unit, its number not readable now
                continue
            flag = px[y, x + 1:x + 4].reshape(3, 8, 8).transpose(1, 0, 2).reshape(8, 24)
            out.append(["us" if float(norm(flag) @ CREST_Z) > 0.8 else "them", unit, col, row, int(men)])
    return out, hidden


def read_span(job):
    video, grid, t0, t1, fiefs = job
    pics = {f: fief_picture(f) for f in fiefs}
    rd, fps = V.Reader(), V.fps_of(video)
    size = V.ROWS * V.COLS * 64
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-i", video, "-t", f"{t1 - t0:.3f}", "-an",
                          "-fps_mode", "cfr", "-vf", V.nes_filter(grid), "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    n = len(raw) // size
    a = np.frombuffer(raw[:n * size], np.uint8).reshape(n, V.ROWS, 8, V.COLS, 8)
    out, prev, run, last, ch = [], None, 0, None, None
    for k in range(n):
        px = a[k].transpose(0, 2, 1, 3).reshape(V.ROWS, V.COLS, 64)
        if prev is None:
            ch, moved = rd.cells(px.reshape(-1, 64)).reshape(V.ROWS, V.COLS), None
            run = 1
        else:
            moved = np.abs(px.astype(np.int16) - prev).max(2) > 40
            if moved.any():
                ch = ch.copy()
                ch[moved] = rd.cells(px[moved])
            run = 1 if moved.any() else run + 1
        prev = px.astype(np.int16)
        if run != V.HOLD:
            continue
        rows = ["".join(r[:8]).rstrip() for r in ch]
        first = window(ch) if rows[1].startswith("Fief") else None
        if first is not None and (m := re.match(r"Fief[ ~]+(\d+)$", rows[1])) and (pic := pics.get(int(m[1]))):
            if ground(px, pic, first) < FIT:
                first = None                       # caught while the map was being redrawn
        us, hid = units(ch, px, first) if first is not None else ([], [])
        if first is None and rows[1].startswith("Fief"):
            rec = dict(p=rows)
        elif first is None:
            rec = dict(full=" ".join(s for r in ch[:23] if (s := "".join(r).strip()) and s.count("~") < 3))
        else:
            rec = dict(p=rows, w=first, u=us, h=hid)
        if rec != last:
            out.append({"t": round(t0 + (k - V.HOLD + 1) / fps, 2), **rec})
            last = rec
    return out


def spans(log):
    """[(t0, t1)] of the battle screens in a video_read log, with room for the closing message."""
    out = []
    for r in log:
        g = r["s"] + [""] * 5
        if re.match(r"Fief +\d+", g[1]) and re.match(r"Day +\d", g[4]):
            if out and r["t"] - out[-1][1] < 25:
                out[-1][1] = r["t"]
            else:
                out.append([r["t"], r["t"], set()])
            out[-1][2].add(int(re.match(r"Fief +(\d+)", g[1])[1]))
    return [(max(0, a - 1), b + 14, sorted(f)) for a, b, f in out]


def cmd_ingest(a):
    head, log = V.load(a.log)
    grid = head["grid"]
    grid = tuple(float(x) for x in grid.split(",")) if isinstance(grid, str) else tuple(grid)
    todo = [(a.video, grid, *x) for x in spans(log)]
    out = a.out or str(Path(a.log).with_name("boards.jsonl"))
    with ProcessPoolExecutor(a.jobs) as ex, open(out, "w", encoding="utf-8") as f:
        for i, recs in enumerate(ex.map(read_span, todo)):
            f.write(json.dumps({"span": i, "t0": todo[i][2], "t1": todo[i][3], "screens": recs},
                               ensure_ascii=False) + "\n")
    print(f"{len(todo)} battle spans -> {out}")


# ---- screens -> battles ----------------------------------------------------------------------
ORDER = re.compile(r"(?:Lord (\w+) Your orders for|(\w+) Giving orders for) unit (\d)")
DAY = re.compile(r"Day[ ~]+(\d+)$")
MENU = re.compile(r"^(Move|Attack|Bribe|Pass|Flee|View)\b")


def prompt(p):
    return " ".join(w for s in p[17:23] for w in s.split() if w.strip(V.UNKNOWN))


def panel(p):
    """The two armies on the left: {lord: {Gold, Rice, Men}}."""
    sides, name = {}, None
    for r in p[5:17]:
        if m := re.match(r"(Gold|Rice|Men) *(\d+)$", r):
            if name:
                sides[name][m[1]] = int(m[2])
        elif m := re.match(r"([A-Z][a-z]+)$", r):
            name = m[1]
            sides[name] = {}
    return sides if len(sides) == 2 and all(len(v) == 3 for v in sides.values()) else None


def clean(said):
    """The messages of an act: half-printed and half-erased copies of a message dropped."""
    out = []
    for q in said:
        q = re.sub(r"( ~)+$|^(~ )+", "", q).strip(" ~")
        if not q or V.BLOCK in q or len(q) < 6 or re.match(r"How much|Which|Fief:", q):
            continue
        if out and (q.startswith(out[-1]) or out[-1].startswith(q)):
            out[-1] = max(q, out[-1], key=len)
        else:
            out.append(q)
    return out


def acts_of(screens):
    """The orders of one battle, as the panel gives them: who, which unit, the menu, the messages."""
    acts, cur, day, shut = [], None, 1, False
    for r in screens:
        if "p" not in r:
            continue
        p = r["p"]
        if m := DAY.match(p[4]):
            if int(m[1]) != day:
                shut = True
            day = int(m[1])
        q = prompt(p)
        if not q and cur and cur["menu"]:
            shut = True                            # the panel is wiped once an order is carried out
        if m := ORDER.search(q):
            side, unit = ("us" if m[1] else "them"), int(m[3])
            # the menu comes back for the same unit after a View or a refused command: still one act
            if not cur or (cur["side"], cur["unit"], cur["day"]) != (side, unit, day):
                cur = dict(t=r["t"], day=day, side=side, unit=unit, menu=[], says=[], gold=None)
                acts.append(cur)
            shut = False
            continue
        if not q:
            continue
        m = MENU.match(q)
        passed = cur and cur["menu"] and cur["menu"][-1][0] == "Pass" and m and m[1] != "Pass"
        if m and (not cur or shut or passed or cur["side"] == "them"):
            # his next order, given before "orders for unit N" had stood still: the unit is worked out below
            cur = dict(t=r["t"], day=day, side="us", unit=None, menu=[], says=[], gold=None)
            acts.append(cur)
            shut = False
        if not cur:
            continue
        if m:
            verb = m[1]
            if not cur["menu"] or cur["menu"][-1][0] != verb:
                cur["menu"].append([verb, None])
            arrow = next((x.strip()[1:].replace("~", " ") for x in p[17:24] if x.strip().startswith(">")), None)
            if verb in ("Move", "Attack") and arrow in DIRS:
                cur["menu"][-1][1] = arrow
            if verb == "Bribe" and (m2 := re.search(r"\(\d-\d\) *(\d)", q)):
                cur["menu"][-1][1] = int(m2[1])
        elif m := re.search(r"gold will you offer \(\d+-\d+\) (\d+)", q):
            cur["gold"] = int(m[1])
        elif not re.match(r"(Lord|Please|Lord \w+( Your( orders( for)?)?)?|\w+( Giving( orders( for)?)?)?)$", q):
            cur["says"].append(q)
    for a in acts:
        a["says"] = clean(a["says"])
    return name_units(acts, screens)


def name_units(acts, screens):
    """Units are asked in order, 1 to 5, so an order with no unit read is the next of his units on the map
    after the last one asked that day. No such unit: the menu was the last order's, still up."""
    seen = {}
    for r in screens:
        for sd, u, *_ in r.get("u") or []:
            if sd == "us":
                seen.setdefault(u, []).append(r["t"])
    out = []
    for i, a in enumerate(acts):
        if a["unit"] is None:
            last = max((b["unit"] for b in out if b["side"] == "us" and b["day"] == a["day"]), default=0)
            nxt = next((b["unit"] for b in acts[i + 1:] if b["side"] == "us" and b["day"] == a["day"] and b["unit"]), 6)
            alive = [u for u in sorted(seen) if last < u < nxt and len(seen[u]) > 1 and seen[u][-1] >= a["t"] - 5]
            if not alive:
                if out and out[-1]["side"] == "us":
                    out[-1]["says"] += a["says"]
                    out[-1]["menu"] += a["menu"]
                continue
            a["unit"], a["inferred"] = alive[0], True
        out.append(a)
    return out


class Track:
    """Where every unit was, and with how many men, from all the sightings of a battle.

    A unit leaves its square only in its own act, so all the sightings between two of its acts are one
    square: the nearest in time is taken. Its men change only by being fought, so they are the last number seen."""

    def __init__(self, screens, acts):
        self.sight = {}
        for r in screens:
            us = r.get("u") or []
            if len({(s, u) for s, u, *_ in us}) != len(us):
                continue                           # one unit twice: caught mid-move
            for s, u, c, y, m in us:
                self.sight.setdefault((s, u), []).append((r["t"], (c, y), m))
        self.t = [a["t"] for a in acts] + [1e9]
        self.own, self.dead = {}, {}
        for i, a in enumerate(acts):
            self.own.setdefault((a["side"], a["unit"]), []).append(i)
            for x in a["says"]:
                if m := re.search(r"(Enemy unit|Unit) (\d) has been", x):
                    self.dead.setdefault(("them" if m[1] == "Enemy unit" else "us", int(m[2])), i)

        # a living unit is asked for orders every day: dead if a later round of its side went past it
        for k, s in self.sight.items():
            mine = self.own.get(k, [])
            last = max(s[-1][0], self.t[mine[-1]] if mine else 0)
            day = acts[mine[-1]]["day"] if mine else 0
            past = [a for a, b in zip(acts, acts[1:]) if a["side"] == k[0] and a["t"] > last and a["day"] > day
                    and (a["unit"] > k[1] or (b["side"], b["day"]) != (a["side"], a["day"]))]
            if k not in self.dead and past:
                self.dead[k] = max((i for i, a in enumerate(acts) if a["t"] <= last), default=0)

    def stay(self, k, i):
        """The stretch of time round the start of act i in which unit k did not act."""
        mine = self.own.get(k, [])
        last = max((j for j in mine if j < i), default=None)
        nxt = min((j for j in mine if j >= i), default=None)
        lo = self.t[last + 1] if last is not None else 0
        return lo, (self.t[nxt] + 0.05 if nxt is not None else 1e9)

    def square(self, k, i):
        """Unit k's square at the start of act i, None if it was not seen between its two acts."""
        lo, hi = self.stay(k, i)
        s = [(t, sq) for t, sq, _m in self.sight.get(k, []) if lo <= t <= hi]
        now = self.t[i] + 0.05
        return next((sq for t, sq in reversed(s) if t <= now), s[0][1] if s else None)

    def men(self, k, i):
        s = self.sight.get(k, [])
        old = [m for t, _q, m in s if t <= self.t[i] + 0.05]
        return old[-1] if old else s[0][2] if s else None

    def board(self, i):
        out = {}
        for k in sorted(self.sight):
            if self.dead.get(k, 1e9) < i:
                continue
            if sum(1 for _ in self.sight[k]) < 2:
                continue                           # one screen in the whole battle: a misread
            sq = self.square(k, i)
            out[k[0][0] + str(k[1])] = [*(sq or (None, None)), self.men(k, i)]
        return out


def settle(screens, end=None):
    """The acts of one battle with squares, targets and losses filled in."""
    acts = acts_of(screens)
    tr = Track(screens, acts)
    boards = [tr.board(i) for i in range(len(acts) + 1)]
    out = []
    for i, a in enumerate(acts):
        was, now = boards[i], boards[i + 1]
        me, foe = a["side"][0], "t" if a["side"] == "us" else "u"
        k = me + str(a["unit"])
        said = " ".join(a["says"])
        w, n = was.get(k), now.get(k)
        sq = lambda v: v[:2] if v and v[0] is not None else None
        x = dict(t=a["t"], day=a["day"], side=a["side"], unit=a["unit"], verb=None)
        if a.get("inferred"):
            x["inferred"] = True                   # the unit was not read off the panel
        x["from"], x["to"] = sq(w), sq(n)
        if i + 1 == len(acts) and n and tr.square((a["side"], a["unit"]), i + 1) is None:
            x["to"] = None
        verb, d = a["menu"][-1] if a["menu"] else (None, None)
        if a["side"] == "us":
            x["verb"] = verb and verb.lower()
            if verb in ("Move", "Attack") and d:
                x["dir"] = d
            if verb == "Bribe":
                x["target"], x["gold"] = d, a["gold"]
        elif re.search(r"taken an enemy attack|utterly wiped|has been wiped|chaos", said):
            x["verb"] = "attack"
        elif re.search(r"desert|spy|bribe", said, re.I):
            x["verb"] = "bribe"
        elif x["from"] and x["to"]:
            x["verb"] = "move" if x["from"] != x["to"] else "hold"
        if i + 1 == len(acts) and a["side"] == "them" and a["unit"] == 1 and "fled" in (end or ""):
            x["verb"], x["to"] = "flee", None      # his lord gives the battle up at the start of his own order ($A84D)
        if x["verb"] == "attack":
            fell = [f for f in was if f[0] == foe and (f not in now or now[f][2] < was[f][2])]
            if x["from"]:
                near = [f for f in was if f[0] == foe and sq(was[f]) and tuple(sq(was[f])) in NB[tuple(x["from"])]]
                if x.get("dir"):
                    to = step(x["from"], x["dir"])
                    fell = [f for f in near if to and tuple(sq(was[f])) == to]
                else:
                    fell = [f for f in fell if f in near] or fell
            if len(fell) == 1:
                f = fell[0]
                x["target"], x["foe"] = int(f[1]), [was[f][2], now[f][2] if f in now else 0]
        if a["side"] == "us" and x["verb"] in ("pass", "attack", "bribe") and not x["from"] and x["to"]:
            x["from"], x["worked_out"] = x["to"], ["from"]
        elif a["side"] == "us" and x["verb"] == "move" and x.get("dir") and bool(x["from"]) != bool(x["to"]):
            # unseen on one side of the move: the menu's direction gives it
            if x["from"]:
                x["to"], x["worked_out"] = step(x["from"], x["dir"]), ["to"]
            else:
                x["from"] = next((c for c in NB if step(c, x["dir"]) == tuple(x["to"])), None)
                x["worked_out"] = ["from"]
        if out and out[-1]["side"] == a["side"] and out[-1]["day"] == a["day"]:
            if skipped := [int(f[1]) for f in was if f[0] == me and out[-1]["unit"] < int(f[1]) < a["unit"]]:
                x["skipped"] = skipped             # living units whose order just before this one went unread
        if w:
            x["men"] = [w[2], n[2] if n else 0]
        if a["side"] == "us" and len(a["menu"]) > 1:
            x["tried"] = [[v.lower(), d] for v, d in a["menu"][:-1]]    # menus opened before the last
        if a["says"]:
            x["says"] = a["says"]
        x["board"] = was
        out.append(x)
    return out


def step(c, d):
    from na1sim import tactical as T
    ok, x, y = T.step_coord_by_direction(c[0], c[1], DIRS[d])
    return (x, y) if ok else None


NB = {}


def rules():
    from na1sim import strike as S
    NB.update({c: set(map(tuple, n)) for c, n in S.NB.items()})


def cmd_build(a):
    rules()
    out = a.out or str(Path(a.boards).with_name("battles.jsonl"))
    done = []
    for line in open(a.boards, encoding="utf-8"):
        sp = json.loads(line)
        # a span can hold two battles back to back: split where the fief or the lords change, or the day falls
        parts, key, day, pair = [], None, 0, None
        for r in sp["screens"]:
            if "p" in r:
                f = re.match(r"Fief[ ~]+(\d+)$", r["p"][1])
                d = DAY.match(r["p"][4])
                if f and d:
                    k = f[1]
                    now = list(panel(r["p"]) or pair or ())
                    if k != key or int(d[1]) < day or (pair and now != pair):
                        parts.append([])
                    pair = now or None
                    key, day = k, int(d[1])
            if parts:
                parts[-1].append(r)
        for scr in parts:
            pan = [(r["t"], s) for r in scr if "p" in r and (s := panel(r["p"]))]
            if not pan:
                continue
            p0 = next(r["p"] for r in scr if "p" in r and panel(r["p"]))
            de, at = pan[0][1]
            day1 = [s for r in scr if "p" in r and re.match(r"Day[ ~]+1$", r["p"][4]) and (s := panel(r["p"]))]
            start = max(day1 or [pan[0][1]], key=(day1 or [pan[0][1]]).count)    # not one still being printed
            full = [r["full"] for r in scr if r.get("full")]
            end = next((x for x in full if re.search(r"fled|annihilated|remains|destroyed|unfortunate|triumphed|"
                                                     r"retreated", x)), None)
            end = end and end.strip(" ~")
            acts = settle(scr, end)
            own = next((m for x in full if (m := re.search(r"passed from Lord \w+ to Lord \w+", x))), None)
            fief = int(p0[1][4:].strip(" ~"))
            done.append(dict(n=len(done) + 1, t=pan[0][0], year=int(p0[2]), season=p0[3], fief=fief, attacker=at,
                             defender=de, ours="att" if at == US else "def" if de == US else None,
                             start=start, deploy=acts[0]["board"] if acts else None, acts=acts,
                             end=end, result="taken" if own else "held"))
    with open(out, "w", encoding="utf-8") as f:
        for b in done:
            f.write(json.dumps(b, ensure_ascii=False) + "\n")
    print(f"{len(done)} battles, {sum(len(b['acts']) for b in done)} acts -> {out}")


def read(path):
    return [json.loads(x) for x in open(path, encoding="utf-8")]


def line(x):
    sq = lambda c: f"({c[0]},{c[1]})" if c else "?"
    s = f"d{x['day']:<2} {x['side']:4} unit {x['unit']} {x['verb'] or '?':6} "
    if x["verb"] == "move":
        s += f"{sq(x['from'])} -> {sq(x['to'])}"
    else:
        s += f"at {sq(x['from'])}"
    if x.get("dir"):
        s += f" {x['dir']}"
    if x.get("target"):
        s += f" on unit {x['target']}" + (f" {x['foe'][0]}->{x['foe'][1]}" if x.get("foe") else "")
    if x.get("men"):
        s += f" | men {x['men'][0]}" + (f"->{x['men'][1]}" if x["men"][1] != x["men"][0] else "")
    if x.get("says"):
        s += " | " + " / ".join(x["says"])[:90]
    return s


def cmd_show(a):
    for b in read(a.battles):
        if a.n and b["n"] != a.n:
            continue
        print(f"#{b['n']} {V.hms(b['t'])} {b['year']} {b['season']} fief {b['fief']}: {b['attacker']} attacks "
              f"{b['defender']}")
        print("  army " + "; ".join(f"{k} " + " ".join(f"{x} {y}" for x, y in v.items()) for k, v in b["start"].items()))
        print("  deploy " + "  ".join(f"{k}({v[0]},{v[1]}) {v[2]}" for k, v in (b["deploy"] or {}).items()))
        for x in b["acts"]:
            print(" ", V.hms(x["t"]), line(x))
        print(f"  end: {b['end']} | {b['result']}\n")


def cmd_check(a):
    """Independent of the reading: legal steps, passable squares (the ROM's terrain), men that add up."""
    import collections
    rules()
    from na1sim import setup, tactical as T
    m = setup.build_board(skill=5, seed=5000, player_fief=12)
    n, bad = collections.Counter(), []

    def test(name, ok, b, x):
        n[name, bool(ok)] += 1
        if not ok:
            bad.append((name, b["n"], V.hms(x["t"]), line(x)))

    for b in read(a.battles):
        m.defending = b["fief"] - 1
        first = b["acts"][0] if b["acts"] else None
        if first:
            for s, lord in (("u", US), ("t", b["defender"] if b["ours"] == "att" else b["attacker"])):
                got = sum(v[2] for k, v in first["board"].items() if k[0] == s)
                test("deployed men = the army", got == b["start"][lord]["Men"], b, first)
        for x, y in zip(b["acts"], b["acts"][1:]):
            if x["side"] == y["side"] and x["day"] == y["day"]:
                missed = [k for k in x["board"] if k[0] == x["side"][0] and x["unit"] < int(k[1]) < y["unit"]]
                test("no order missed between two units", y["unit"] > x["unit"] and not missed, b, y)
        for x in b["acts"]:
            test("act has a verb and a square", x["verb"] and x["from"], b, x)
            cells = [tuple(v[:2]) for v in x["board"].values() if v[0] is not None]
            test("units on passable squares, one each", len(set(cells)) == len(cells) and
                 not any(T.is_map_cell_blocked(m, *c) for c in cells), b, x)
            if x["verb"] == "move" and x["from"] and x["to"] and x["from"] != x["to"]:
                test("a move is one legal step", tuple(x["to"]) in NB[tuple(x["from"])], b, x)
                if x.get("dir"):
                    test("our move goes where the menu says", step(x["from"], x["dir"]) == tuple(x["to"]), b, x)
            if x["verb"] == "attack":
                test("an attack has one adjacent target", x.get("target"), b, x)
    for name in dict.fromkeys(k for k, _ in n):
        print(f"{name}: {n[name, True]} of {n[name, True] + n[name, False]}")
    for x in bad[:a.show]:
        print("  ", *x)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("ingest"); p.add_argument("video"); p.add_argument("log"); p.add_argument("--out")
    p.add_argument("--jobs", type=int, default=8); p.set_defaults(f=cmd_ingest)
    p = sub.add_parser("build"); p.add_argument("boards"); p.add_argument("--out"); p.set_defaults(f=cmd_build)
    p = sub.add_parser("show"); p.add_argument("battles"); p.add_argument("n", type=int, nargs="?"); p.set_defaults(f=cmd_show)
    p = sub.add_parser("check"); p.add_argument("battles"); p.add_argument("--show", type=int, default=25)
    p.set_defaults(f=cmd_check)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
