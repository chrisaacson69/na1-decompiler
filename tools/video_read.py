#!/usr/bin/env python3
"""video_read.py - read NA1 gameplay VIDEO as text: every settled screen, timestamped and searchable.

Script only, no inference: each 8x8 cell of the picture is matched against the cartridge's own font
(emu-harness `assets.text`, from the ROM). A cell that matches nothing well is written as `~`
(unknown), never guessed; map tiles and portraits come out as `~` by design.

  ingest   VIDEO [--out LOG] [--grid X,Y,S]   video -> LOG (.jsonl), one line per distinct screen
  log      LOG [--from T] [--to T] [--year Y] [--season S]     BROAD: orders, answers, stat changes
  at       LOG T                              DETAIL: the full screen at time T
  range    LOG T1 T2                          DETAIL: every screen in a window, changed rows only
  find     LOG REGEX                          when does this text appear?
  stats    LOG [--fief N]                     table: each change of a viewed fief's numbers
  check    LOG                                how much went unread, and where
  frames   VIDEO T1 T2 --out DIR [--fps N]    PNG frames (default: every frame)
  calibrate VIDEO --at T                      find the grid for another video (T = a menu screen)

Times are seconds, M:SS or H:MM:SS. The grid is X,Y of the game text's top-left pixel and the
pixels per NES pixel. Needs ffmpeg on PATH, numpy, Pillow (emu-harness).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

from emu_harness.machines.nes import ppu as NR
from emu_harness.vm.koei.nes.assets import text as KT
from emu_harness.vm.koei.nes.titles import game_cfg

COLS, ROWS = 28, 24                # the window the game prints in
GRID = "203,48,2"                  # OriArrow's layout (YouTube Zt13roJruC0 at 854x480)
MATCH, MARGIN = 0.80, 0.03         # least correlation; least lead over the runner-up
HOLD = 3                           # frames a screen must stand still to count
UNKNOWN, BLOCK, ARROW = "~", "\u2588", ">"

# Drawn by the game but absent from the font blob; bitmaps read off the video (2x grid).
EXTRA = {
    ARROW: ".##..... .####... .######. .####### .######. .####... .##..... ........",
    "=": "........ ........ ........ ######## ........ ........ ........ ........",   # box border
    ",": "........ ........ ........ ........ ...##... ...##... ....#... ...#....",
}


# ---- glyph matching --------------------------------------------------------------------------
def templates():
    blob, _n, _b = KT.assemble_font_chr(KT._prg(game_cfg("na1")))
    chars, bits = [], []
    for code in range(33, 127):
        ch = chr(code)
        tile = KT.char_to_tile(ch)
        if tile is None or ch in "@',":            # A's tile, a's tile, a solid tile
            continue
        glyph = (np.array(NR.decode_tile(blob, tile)).reshape(64) > 0).astype(np.float32)
        if 0 < glyph.sum() < 64:                  # '!' points at a blank tile
            chars.append(ch)
            bits.append(glyph)
    for ch, art in EXTRA.items():
        chars.append(ch)
        bits.append(np.array([c == "#" for c in art.replace(" ", "")], np.float32))
    z = np.array(bits)
    z -= z.mean(1, keepdims=True)
    z /= np.linalg.norm(z, axis=1, keepdims=True)
    return np.array(chars), z


class Reader:
    def __init__(self):
        self.chars, self.z = templates()
        self.same = self.chars[:, None] == self.chars[None, :]

    def cells(self, c):
        """(n, 64) uint8 cells -> (n,) characters."""
        c = c.astype(np.float32)
        out = np.full(len(c), UNKNOWN)
        lo, hi = c.min(1), c.max(1)
        flat = hi - lo < 45
        out[flat & (hi < 90)] = " "
        out[flat & (lo > 180)] = BLOCK
        # the text cursor: solid but for its faint first column
        out[c.reshape(-1, 8, 8)[:, 1:7, 1:7].min((1, 2)) > 170] = BLOCK
        todo = np.flatnonzero((out == UNKNOWN) & (hi > 75))
        if len(todo):
            v = c[todo] - c[todo].mean(1, keepdims=True)
            v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-6
            s = v @ self.z.T
            best = s.argmax(1)
            top = s[np.arange(len(s)), best]
            rest = np.where(self.same[best], -1, s).max(1)
            ok = (top >= MATCH) & (top - rest >= MARGIN)
            out[todo[ok]] = self.chars[best[ok]]
        return out


# ---- video -----------------------------------------------------------------------------------
def fps_of(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=avg_frame_rate", "-of", "csv=p=0", video],
                       capture_output=True, text=True, check=True).stdout.strip().strip(",")
    a, _, b = r.partition("/")
    return float(a) / float(b or 1)


def nes_filter(grid):
    x, y, s = grid
    w, h = round(COLS * 8 * s), round(ROWS * 8 * s)
    return (f"format=gray,crop={w}:{h}:{x:g}:{y:g}:exact=1,"
            f"scale={COLS*8}:{ROWS*8}:flags=area")


def read_frames(video, grid, chunk=256):
    """Yield (n, ROWS, COLS, 64) uint8 arrays: one value per NES pixel, grouped by cell."""
    size = ROWS * COLS * 64
    # -fps_mode cfr: frame index / fps is the time even when the file drops frames
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-an", "-fps_mode", "cfr", "-vf",
                          nes_filter(grid), "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    while True:
        buf = p.stdout.read(size * chunk)
        n = len(buf) // size
        if n:
            a = np.frombuffer(buf[:n * size], np.uint8).reshape(n, ROWS, 8, COLS, 8)
            yield a.transpose(0, 1, 3, 2, 4).reshape(n, ROWS, COLS, 64)
        if len(buf) < size * chunk:
            break
    if p.wait():
        sys.exit("ffmpeg failed")


def ingest(video, out, grid):
    rd, fps = Reader(), fps_of(video)
    prev_px = prev_ch = None
    run = n = kept = 0
    last = None                                   # the last emitted grid
    with open(out, "w", encoding="utf-8") as f:
        f.write(json.dumps({"video": str(video), "fps": fps, "grid": grid}) + "\n")
        for block in read_frames(video, grid):
            for px in block:
                if prev_px is None:
                    ch = rd.cells(px.reshape(-1, 64)).reshape(ROWS, COLS)
                    same = False
                else:
                    moved = np.abs(px.astype(np.int16) - prev_px).max(2) > 12
                    ch = prev_ch
                    if moved.any():
                        ch = prev_ch.copy()
                        ch[moved] = rd.cells(px[moved])
                    same = np.array_equal(ch, prev_ch)
                run = run + 1 if same else 1
                prev_px, prev_ch = px.astype(np.int16), ch
                if run == HOLD:
                    diff = None if last is None else ch != last
                    # a blink is not a new screen: the block over a digit, the menu arrow going out
                    if diff is None or (diff & (ch != BLOCK) & ~((ch == " ") & (last == ARROW))).any():
                        rows = ["".join(r).rstrip() for r in ch]
                        if any(rows):
                            f.write(json.dumps({"t": round((n - HOLD + 1) / fps, 2), "s": rows},
                                               ensure_ascii=False) + "\n")
                            kept += 1
                        last = ch
                n += 1
    print(f"{n} frames ({n/fps:.0f}s of video) -> {kept} screens -> {out}")


# ---- the log ---------------------------------------------------------------------------------
def secs(t):
    v = 0.0
    for part in str(t).split(":"):
        v = v * 60 + float(part)
    return v


def hms(t):
    return f"{int(t//3600)}:{int(t//60)%60:02d}:{t%60:05.2f}"


def load(path):
    with open(path, encoding="utf-8") as f:
        head = json.loads(f.readline())
        return head, [json.loads(line) for line in f]


SEASONS = "Spring|Summer|Fall|Winter"
HEAD = re.compile(rf"^(\d{{4}}) ({SEASONS})(?: +Fief +(\d+) +(\w+))?")
FIEF = ["Gold", "Debt", "Town", "Rice", "Output", "Dams", "Lylty", "Wealth", "Men", "Morale",
        "Skill", "Arms"]
LORD = ["Age", "Hlth", "Driv", "Luck", "Char", "IQ"]
MARKET = ["Rate", "Rice", "Arms", "Men", "Ninja"]


def parse(rows):
    """One screen -> its fields. Only what the screen shows; nothing is carried over."""
    g = [r.ljust(COLS) for r in rows]
    d = {"kind": "other"}
    m = HEAD.match(g[0])
    if m:
        d.update(year=int(m[1]), season=m[2], kind="map")
        if m[3]:
            d.update(kind="fief", fief=int(m[3]), place=m[4], lord=g[1][8:18].strip(" ~"))
    elif re.match(r"\w+ *", g[0]) and re.match(r"Fief +\d+", g[1]):
        d["kind"] = "battle"
        d["fief"] = int(re.match(r"Fief +(\d+)", g[1])[1])
        d["place"] = g[0][:8].strip(" ~")
        if m2 := re.search(r"Day +(\d+)", g[4][:8]):
            d["day"] = int(m2[1])
        side = None
        d["sides"] = {}
        for r in g[5:]:
            cell = r[:8]
            if m2 := re.match(r"(Gold|Rice|Men) *(\d+)", cell):
                if side:
                    d["sides"].setdefault(side, {})[m2[1]] = int(m2[2])
            elif (m2 := re.match(r"[A-Z][a-z]+", cell)) and m2[0] not in ("Gold", "Rice", "Men"):
                side = m2[0]                       # (a stat label alone is a number being redrawn)
        return d
    if d["kind"] == "other":                       # new game: the questions and the ability rolls
        roll = {}
        for r in g[8:16]:
            if m := re.search(r"(Hlth|Driv|Luck|Char|IQ) +- *(\d+)-|(Total) +(\d+)", r):
                roll[m[1] or m[3]] = int(m[2] or m[4])
        if re.match(r" Fief +\d+", g[1]):
            d.update(kind="setup", fief=int(g[1].split()[1]), lord=g[5].split()[0], roll=roll)
        d["prompt"] = " ".join(w for r in g[17:23] if (w := r[:18].strip()) and w.count(UNKNOWN) < 3)
        if not d["prompt"] and not any(r.strip() for r in g[8:]):   # how a battle ended: text on a blank screen
            d["prompt"] = " ".join(w for r in g[:8] if (w := r.strip()) and w.count(UNKNOWN) < 3)
    if d["kind"] == "fief":
        stats, lord = {}, {}
        for r in g[2:17]:
            if m := re.match(r"([A-Z][a-z]+) *(\d+) *$", r[8:18]):
                if m[1] in FIEF:
                    stats[m[1]] = int(m[2])
            if m := re.match(r"(Age|Hlth|Driv|Luck|Char| ?IQ) *(\d+) *$", r[:8]):
                lord[m[1].strip()] = int(m[2])
            if m := re.search(r">[ \d]\d([A-Z]\w+)", r[18:]):
                d["cursor"] = m[1]
        d.update(stats=stats, abil=lord)
        d["prompt"] = " ".join(r[:18].strip() for r in g[17:23] if r[:18].strip())
    if d["kind"] in ("fief", "map"):
        market = {}
        for r in g[17:23]:
            if m := re.match(r"(Rate|Rice|Arms|Men|Ninja) +(\d+\.\d)", r[18:]):
                market[m[1]] = float(m[2])
        d["market"] = market
        if m := re.match(r"Turn +(\d+) +Fief +(\d+)", g[23]):
            d["turn"] = (int(m[1]), int(m[2]))
    if d["kind"] == "map":
        d["prompt"] = " ".join(r[:18].strip() for r in g[17:23] if r[:18].strip())
    return d


ASK = re.compile(rf"^(.*\?) *([\d{BLOCK}]*)$")
UNITS = re.compile(r"(\d)(Infntry|Cavalry|Rifles) +(\d+)")


def roll_adds_up(roll):
    return len(roll) == 6 and sum(roll.values()) == 2 * roll["Total"]


def events(screens):
    """Screens -> (t, year, season, text): orders, answers, messages, stat changes, battles.

    A question is reported once, at the time it was asked, with the last answer standing when it
    left the screen. Y/N answers are not drawn by the game, so they are not reported."""
    when = (None, None)
    seen, fight, cursor, rolled = {}, None, None, None
    ask = msg = units = None

    def close():
        nonlocal ask, msg, units
        if ask:
            t, q, a = ask
            if q.endswith("orders?") or q == "Change which?":
                if cursor:
                    yield (t, *when, f"order: {cursor}")
            else:
                yield (t, *when, f"{q} {a}".rstrip())
        if msg and msg[1].count(UNKNOWN) <= 2:
            yield (msg[0], *when, f'"{msg[1]}"')
        if units:
            yield (units[0], *when, "unit shares: " + ", ".join(
                f"{n} {kind} {v}%" for n, kind, v in units[1]))
        ask = msg = units = None

    for rec in screens:
        t, d = rec["t"], parse(rec["s"])
        if "year" in d and (d["year"], d["season"]) != when:
            yield from close()
            when = (d["year"], d["season"])
            yield (t, *when, f"== {d['year']} {d['season']} ==")
        if d["kind"] == "battle":
            yield from close()
            if d.get("day") and len(d["sides"]) == 2 and all(len(v) == 3 for v in d["sides"].values()):
                now = (d["place"], d["day"], d["sides"])
                if now != fight:
                    fight = now
                    yield (t, *when, f"battle, {d['place']} (fief {d['fief']}) day {d['day']}: "
                           + "  vs  ".join(f"{k} " + " ".join(f"{a} {b}" for a, b in v.items())
                                           for k, v in d["sides"].items()))
            continue
        p = d["prompt"]
        if len(u := UNITS.findall(p)) >= 2:
            if not units:
                yield from close()
            if len(u) == 5:
                units = (units[0] if units else t, u)
        elif m := ASK.match(p):
            q, a = m[1].strip(), m[2]
            if ask and ask[1] == q:
                if BLOCK not in a:
                    ask = (ask[0], q, a)
            else:
                yield from close()
                cursor = None
                ask = (t, q, a.replace(BLOCK, ""))
            cursor = d.get("cursor") or cursor
        elif p and msg and p.startswith(msg[1]):  # the same message, further printed
            msg = (msg[0], p)
        elif not (p and ask and ask[1].startswith(p)):
            yield from close()
            if p:
                msg = (t, p)
        # a reroll overwrites the old numbers one by one: whole only when they add up to the total
        if d["kind"] == "setup" and d["roll"] != rolled and roll_adds_up(d["roll"]):
            rolled = d["roll"]
            yield (t, *when, f"ability roll, {d['lord']} (fief {d['fief']}): "
                   + " ".join(f"{k} {v}" for k, v in rolled.items()))
        if d["kind"] == "fief" and len(d["stats"]) == len(FIEF) and len(d["abil"]) == len(LORD):
            key = (d["fief"], d["lord"])
            now = {**d["stats"], **d["abil"]}
            old = seen.get(key)
            if old is None:
                yield (t, *when, f"fief {d['fief']} {d['place']} ({d['lord']}): "
                       + " ".join(f"{k} {v}" for k, v in now.items()))
            elif old != now:
                yield (t, *when, f"fief {d['fief']} {d['lord']}: " + ", ".join(
                    f"{k} {old[k]}->{v}" for k, v in now.items() if old[k] != v))
            seen[key] = now
    yield from close()


# ---- commands --------------------------------------------------------------------------------
def draw(rec):
    print(f"[{hms(rec['t'])}]")
    print("\n".join("  |" + r.ljust(COLS) + "|" for r in rec["s"]))


def cmd_log(a):
    _h, sc = load(a.log)
    lo, hi = secs(a.start), secs(a.end) if a.end else 1e9
    for t, year, season, text in sorted(events(sc), key=lambda e: e[0]):
        if lo <= t <= hi and (not a.year or year in a.year) and (not a.season or season == a.season):
            print(f"{hms(t)}  {text}")


def cmd_at(a):
    _h, sc = load(a.log)
    t = secs(a.t)
    rec = max((r for r in sc if r["t"] <= t), key=lambda r: r["t"], default=sc[0])
    draw(rec)


def cmd_range(a):
    _h, sc = load(a.log)
    lo, hi = secs(a.t1), secs(a.t2)
    prev = None
    for rec in sc:
        if lo <= rec["t"] <= hi:
            if prev is None or sum(x != y for x, y in zip(prev, rec["s"])) > 12:
                draw(rec)
            else:
                print(f"[{hms(rec['t'])}]")
                for i, (x, y) in enumerate(zip(prev, rec["s"])):
                    if x != y:
                        print(f"  {i:2d}|{y.ljust(COLS)}|")
            prev = rec["s"]


def cmd_find(a):
    _h, sc = load(a.log)
    pat, was = re.compile(a.regex), None
    for rec in sc:
        hits = [r.strip() for r in rec["s"] if pat.search(r)]
        if hits and hits != was:
            print(f"{hms(rec['t'])}  " + "  /  ".join(hits))
        was = hits


def cmd_check(a):
    """How far to trust a log: unread cells where only text is drawn, and impossible fields."""
    _h, sc = load(a.log)
    n = cells = unread = short = 0
    where = []
    for rec in sc:
        d = parse(rec["s"])
        if d["kind"] != "fief":
            continue
        n += 1
        text = "".join(r.ljust(COLS)[8 if 1 <= i <= 7 else 0:] for i, r in enumerate(rec["s"]))
        cells += len(text.replace(" ", ""))
        bad = text.count(UNKNOWN)
        unread += bad
        partial = len(d["stats"]) != len(FIEF) or len(d["abil"]) != len(LORD)
        short += partial
        if bad:
            where.append(hms(rec["t"]))
    print(f"{len(sc)} screens, {n} fief screens: {unread} of {cells} text characters unread; "
          f"{short} screens without all 18 numbers (part-drawn, or misread)")
    if where:
        print("unread at " + ", ".join(where[:20]) + (" ..." if len(where) > 20 else ""))


def cmd_stats(a):
    _h, sc = load(a.log)
    cols, seen = FIEF + LORD, {}
    print(f"{'time':>10} {'when':11} {'fief':4} {'lord':10}" + "".join(f"{c[:6]:>7}" for c in cols))
    for rec in sc:
        d = parse(rec["s"])
        if d["kind"] != "fief" or (a.fief and d["fief"] != a.fief):
            continue
        now = {**d["stats"], **d["abil"]}
        if len(now) == len(cols) and seen.get(d["fief"]) != now:
            seen[d["fief"]] = now
            print(f"{hms(rec['t']):>10} {d['year']} {d['season']:6} {d['fief']:>4} {d['lord']:10}"
                  + "".join(f"{now[c]:>7}" for c in cols))


def cmd_frames(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    lo, hi = secs(a.t1), secs(a.t2)
    vf = ["-vf", f"fps={a.fps}"] if a.fps else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(lo), "-t", str(hi - lo), "-i", a.video,
                    "-an", *vf, str(out / "f%05d.png")], check=True)
    print(f"{len(list(out.glob('f*.png')))} frames in {out}")


def cmd_calibrate(a):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(secs(a.at)), "-i", a.video,
                          "-frames:v", "1", "-vf", "format=gray", "-f", "image2pipe", "-c:v", "pgm",
                          "-"], capture_output=True, check=True).stdout
    m = re.match(rb"P5\s+(\d+)\s+(\d+)\s+255\s", raw)
    w, h = int(m[1]), int(m[2])
    im = np.frombuffer(raw[m.end():], np.uint8).reshape(h, w)
    # The stat labels (column 8, rows 4-15) drawn in the ROM font, slid over the picture by
    # normalized cross-correlation at each scale.
    rd = Reader()
    glyph = {c: (z > 0).reshape(8, 8) for c, z in zip(rd.chars, rd.z)}
    art = np.zeros((len(FIEF) * 8, 48), np.float32)
    for r, word in enumerate(FIEF):
        for c, ch in enumerate(word):
            art[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = glyph[ch]
    img = im.astype(np.float64) - im.mean()
    shape = (h, w)
    fi, fi2 = np.fft.rfft2(img), np.fft.rfft2(img ** 2)

    def search(s):
        th, tw = int(art.shape[0] * s), int(art.shape[1] * s)
        ys, xs = ((np.arange(th) + .5) / s).astype(int), ((np.arange(tw) + .5) / s).astype(int)
        t = art[np.ix_(ys.clip(0, art.shape[0] - 1), xs.clip(0, art.shape[1] - 1))]
        t = t - t.mean()
        one = np.fft.rfft2(np.ones((th, tw)), shape)
        num = np.fft.irfft2(fi * np.conj(np.fft.rfft2(t, shape)), shape)
        m1 = np.fft.irfft2(fi * np.conj(one), shape)
        m2 = np.fft.irfft2(fi2 * np.conj(one), shape)
        ncc = num / (np.sqrt(np.maximum(m2 - m1 ** 2 / (th * tw), 1)) * np.linalg.norm(t))
        ncc = ncc[:h - th + 1, :w - tw + 1]
        y, x = np.unravel_index(ncc.argmax(), ncc.shape)
        return float(ncc[y, x]), x - 64 * s, y - 32 * s, s

    top = min(w / (COLS * 8), h / (ROWS * 8))
    s0 = max(search(s) for s in np.arange(1, top + .01, .05))[3]
    v, x, y, s = max(search(s) for s in np.arange(s0 - .05, s0 + .051, .01))
    print(f"--grid {x:.0f},{y:.0f},{s:.2f}   (match {v:.2f}; below about 0.7, try another time)")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ingest")
    p.add_argument("video"), p.add_argument("--out"), p.add_argument("--grid", default=GRID)
    p = sub.add_parser("log")
    p.add_argument("log"), p.add_argument("--from", dest="start", default="0")
    p.add_argument("--to", dest="end"), p.add_argument("--year", type=int, nargs="+")
    p.add_argument("--season", choices=SEASONS.split("|"))
    p = sub.add_parser("at")
    p.add_argument("log"), p.add_argument("t")
    p = sub.add_parser("range")
    p.add_argument("log"), p.add_argument("t1"), p.add_argument("t2")
    p = sub.add_parser("find")
    p.add_argument("log"), p.add_argument("regex")
    p = sub.add_parser("check")
    p.add_argument("log")
    p = sub.add_parser("stats")
    p.add_argument("log"), p.add_argument("--fief", type=int)
    p = sub.add_parser("frames")
    p.add_argument("video"), p.add_argument("t1"), p.add_argument("t2")
    p.add_argument("--out", required=True), p.add_argument("--fps", type=float)
    p = sub.add_parser("calibrate")
    p.add_argument("video"), p.add_argument("--at", required=True)
    a = ap.parse_args()
    if a.cmd == "ingest":
        ingest(a.video, a.out or str(Path(a.video).with_suffix(".jsonl")),
               [float(v) for v in a.grid.split(",")])
    else:
        globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
