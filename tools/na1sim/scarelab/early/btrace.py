"""Trace one weak attack day by day: both sides' units (cell, strength), the defender's morale, castle cells.
Usage: py -3.14 btrace.py SKILL SRC TGT RATIO SEED [arm]   (arm: run | doctrine; run = 3/95/2/0/0, led, 10 rice)"""
import random, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from na1sim import expand as X, memmap as M, setup, vmprims as P, tactical as T

FLEE = "--flee" in sys.argv
if FLEE:
    sys.argv.remove("--flee")
if "--block" in sys.argv:
    sys.argv.remove("--block")
    import guard; guard.BLOCK = True
if "--guard" in sys.argv:
    sys.argv.remove("--guard")
    import guard; guard.install(); print("Guard doctrine installed")
skill, src, tgt, ratio, seed =int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
arm = sys.argv[6] if len(sys.argv) > 6 else "run"
m = setup.build_board(skill=skill, seed=seed, player_fief=src)
if FLEE:
    nf = m.r16(M.SCENARIO_FIEF_COUNT); foe = m.fief_owner(tgt)
    b = next((b for b in m.neighbor_rows.get(tgt, []) if b < nf and b not in (src, tgt)
              and m.province_ai_state(b) != M.EMPTY and m.fief_owner(b) != m.fief_owner(src)), None)
    m.w8(M.FIEF_TO_DAIMYO_MAP + b, foe); m.w8(M.FIEF_IS_CAPITAL + b, 0)
    print("defender's lord can flee to fief", b)
f, t = m.fief(src), m.fief(tgt)
dmen = m.r16(t + M.F_MEN)
men = max(2, int(dmen * ratio))
m.w16(f + M.F_HEADER, max(m.r16(f + M.F_HEADER), men + 10))
m.w16(f + M.F_MEN, men); m.w16(f + M.F_GOLD, men + 50); m.w16(f + M.F_RICE, men * 2)
split = [3, 95, 2, 0, 0] if arm == "run" else X.desired_split(m, src, tgt)
P.commit_arms_record(m, src, split, 0)
print(f"skill {skill}: fief {src} -> {tgt}, attacker {men} men vs garrison {dmen} (x{ratio}), arm {arm}, split {split}")
print("defender fief: morale", m.r16(t + M.F_MORALE), "skill", m.r16(t + M.F_SKILL), "arms", m.r16(t + M.F_ARMS))

def board(m, label):
    grid = [["." for _ in range(11)] for _ in range(5)]
    for x in range(11):
        for y in range(5):
            c = T.read_map_cell(m, x, y)
            if c & 32:
                grid[y][x] = "#"
            elif T.is_map_cell_blocked(m, x, y):
                grid[y][x] = "~"
    units = []
    for side, ch in ((0, "AB CDE"[0:0] or "abcde"), (1, "ABCDE")):
        for s in range(5):
            if m.is_unit_present(side, s):
                x, y = m.r8(m.unit_col_ptr(side, s)), m.r8(m.unit_row_ptr(side, s))
                if 0 <= x < 11 and 0 <= y < 5:
                    grid[y][x] = ch[s]
                units.append(f"{'att' if side == 0 else 'def'}{s}@({x},{y}) str {m.r16(m.unit_strength_ptr(side, s))}")
    mor = m.r16(m.fief(m.defending) + M.F_MORALE) if m.defending is not None else "?"
    print(f"\n{label}  defender morale {mor}")
    for row in grid:
        print("   " + " ".join(row))
    print("   " + "; ".join(units))

o_deploy, o_turn = T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn

def deploy(m):
    o_deploy(m)
    print("attacker out-strengths defender (tight defence)?", T.ai_attacker_outstrengths_defender(m))
    board(m, "DEPLOYED (lower = attacker 0-4: commander a; upper = defender: commander A; # castle, ~ blocked)")

def turn(m, day):
    r = o_turn(m, day)
    board(m, f"DAY {day}" + (f"  -> battle over, code {r}" if r else ""))
    return r

T.deploy_both_sides_units_loop, T.run_both_sides_combat_turn = deploy, turn
owner = m.fief_owner(src)
won = X.player_war(m, src, tgt, men, 10 if arm == "run" else men * 2, led=(arm == "run"), rng=random.Random(seed), fought=True)
print("\nRESULT: won" if won and m.fief_owner(tgt) == owner else "\nRESULT: lost", "| target owner", m.fief_owner(tgt), "men", m.r16(t + M.F_MEN))
