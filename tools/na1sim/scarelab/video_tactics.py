"""The runner's cavalry against our attack rule, turn by turn (#170): our strike.Charge is put on the exact board of each of his unit-2 turns
(battle_read's battles.jsonl) and asked for its move. Usage: video_tactics.py BATTLES.jsonl [all] [guard]   (all: every disagreement; guard: the scare rule scare.Guard in place of Charge)"""
import collections as C, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.stdout.reconfigure(encoding="utf-8")
from na1sim import setup, memmap as M, tactical as T, strike as S, scare

m = setup.build_board(skill=5, seed=1, player_fief=12)


def put(m, b, a):
    """The board before act a: his army on side 0, theirs on side 1. None if a unit's square was not read."""
    m.defending, m.cur_combat_side, m.cur_combat_unit_slot = b["fief"] - 1, 0, a["unit"] - 1
    for side, k in ((0, "u"), (1, "t")):
        flag = m.r8(M.WAR_SIDE_STATE_FLAG + side) & ~31
        for s in range(5):
            v = a["board"].get(f"{k}{s + 1}")
            col, row, men = v if v else (200, 200, 0)
            if v and (col is None or men is None):
                if k == "u" and s != a["unit"] - 1:     # our idle commander or guns, square unread: leave it out
                    v, col, row, men = None, 200, 200, 0
                else:
                    return None
            if v:
                flag |= 1 << s
            m.w8(m.unit_col_ptr(side, s), col)
            m.w8(m.unit_row_ptr(side, s), row)
            m.w16(m.unit_strength_ptr(side, s), men)
        m.w8(M.WAR_SIDE_STATE_FLAG + side, flag)
    return True


def main():
    agree, rows, n = C.Counter(), [], 0
    for b in map(json.loads, open(sys.argv[1], encoding="utf-8")):
        if b["ours"] != "att":
            continue
        for a in b["acts"]:
            if a["side"] != "us" or a["unit"] != 2 or a["verb"] not in ("attack", "move", "pass") or not a.get("from") or None in a["from"] or not put(m, b, a):
                continue
            if not m.is_unit_present(1, 0):
                continue
            lord, here = S._cell(m, 1, 0), tuple(a["from"])
            foes = {S._cell(m, 1, s): s for s in range(5) if m.is_unit_present(1, s)}
            adj = [s for c, s in foes.items() if c in S.NB[here]]
            p = scare.Guard() if "guard" in sys.argv else S.Charge()
            p.striker = 1
            o = p.act(m, a["day"], 1)
            o = o if o[0] != "attack" else ("attack", o[1] + 1)
            h = ("attack", a.get("target")) if a["verb"] == "attack" else ("move", *a["to"]) if a["verb"] == "move" else ("pass",)
            men = lambda s: m.r16(m.unit_strength_ptr(1, s))
            over = m.r16(m.unit_strength_ptr(0, 1)) > 2 * men(0)
            d = S._distances(m, lord)
            sit = "beside the lord" if 0 in adj else "beside a guard" if adj else "no enemy beside"
            same = o == h or o[0] == h[0] == "move" and d.get(tuple(o[1:])) == d.get(tuple(h[1:]))
            agree[sit, "same" if same else f"he {h[0]}{' lord' if h[0] == 'attack' and h[1] == 1 else ' guard' if h[0] == 'attack' else ''}, ours {o[0]}{' lord' if o[0] == 'attack' and o[1] == 1 else ' guard' if o[0] == 'attack' else ''}"] += 1
            if not same:
                rows.append((b["n"], a["day"], b["result"], (b["end"] or "")[:60], "at", here, "lord", lord, men(0), "cav", a["men"][0], "adj", [s + 1 for s in adj], "he", h, "ours", o, "steps", d.get(here), "scares" if over else ""))
    for k, v in sorted(agree.items(), key=lambda x: (x[0][0], -x[1])):
        print(v, *k, sep=" | ")
    if "all" in sys.argv:
        for r in rows:
            print(*r)


if __name__ == "__main__":
    main()
