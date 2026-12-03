# Handoff: NA1 player, empty-and-refill (2026-12-03)

**Goal:** build and race **empty-and-refill**: a striker attacks with the men that win and hold, leaving itself under its own keep, and its own line is refilled (a Move from an owned neighbour, or a hire) before any enemy that could take the emptied fief gets its turn. Promote it if it beats the #130 player on paired multi-dice races.

## Current state
- **The player:** `long_game --preset best` = #130, **1,610 of 1,920 (83.9%)** on the benchmark (12 starts, seeds 6000-6019 + 7000-7019, 4 dice streams). Losses: 127 year-1 invasions, 61 later invasions, 104 old age, 17 revolts.
- **Everything is committed and pushed.** na1-decompiler `main`, last commits `aa8307d` (#130) and `9f7a7cb` (the stepper). Nothing in flight.
- **What we know and how we got here:** `docs/synthesis-frontier.md`, ledger **#120-#130** (newest first). Session map: the vault's `logs/2026-12-01-na1-walls.md`.
- **Why empty-and-refill:** #130's logistics ceiling. In 9 of the 10 old-age games, the longest spell without an attack is mostly **class B**: men for win + hold in reach (the striker plus its owned neighbours' spare), but not the striker's keep on top. Examples there: Takeda 7009 (win 69, keep 368, 425 in reach), Suruga 7019 (send 779, keep 456, 873 in reach).
- **Chris's design notes (in #130's quote):**
  - Strike with everything, then refill before the enemy's next turn.
  - A cornered enemy that would retaliate against an emptied fief is the best target for this timing.
  - Grinding at 10:1 is legal: #62 shows a lost attack feeds the defender nothing if it goes in 100/0.
  - Graph shape matters (Shinano with Echigo and Musashi takes Echizen or Suruga without a new front); see #60 and `LOOKAHEAD`.

## Where the keep is enforced (read these first)
- `tools/na1sim/expand.py`:
  - `_stage_line` (send + keep = line);
  - `own_need` and `capital_line` (the keep);
  - `score` (after the strike: every owned fief quiet, `capital_ok`, the rice shield);
  - `strike_ok`, `best_attack`, `attack_line_mirr` (the price wall, #123);
  - `move_men` / `send`; `empire_move` (donors, hire-move);
  - `COMBINE` / `COORD` (#62 / #76: earlier multi-fief attempts, off; `COORD` already pledges follow-up Moves by fiefs that haven't acted).
- **Turn order:** the season's order is shuffled; `m.acted` shows who has moved (#62).

## Tools
- `na1sim.dicerace`: paired races. Arms are long_game flags or `@module.ATTR=VALUE`; resumable jsonl; `--report`. Reuse a baseline by copying a raced arm's rows renamed `base`, as done in `traces/fork/rec.jsonl` (the `REC` arm is the #130 player).
- `na1sim.walls`: the price-wall census, and `probe` for the line split.
- `na1sim.fork`: one decision played both ways on the same dice.
- `na1sim.trace` and `na1sim.stepper`: per-turn commands spelled out, plus pricing.
- `traces/fork/logistics.py`: the A/B/W/C/D/E ceiling census. Rerun it after the rule to see B turn into strikes.
- **Stepper (private artifact):** https://claude.ai/artifact/SLBiTU9eBYnUEVTEHXoHs1, 15 cases of the #130 player (`tools/na1sim/stepper_cases.json`; traces in `traces/stepper3/`, gitignored).

## Open questions for Chris
1. **Refill guarantee:** require a pledged refill (an owned neighbour yet to act, as `COORD` does), or accept "every enemy neighbour of the source has already acted this season"? Or both?
2. **Which keep to drop:** the whole source keep, or only the part against neighbours that have already acted?
3. **Grinding (win-only, losing strikes at 100/0):** in the same rule, or a separate arm?
4. **The capital:** empty-and-refill never applies to the capital (its loss ends the game)?

## Where to start
1. Read #130 and #62/#76 in `docs/synthesis-frontier.md`, then `score` and `_stage_line` in `expand.py`.
2. Ask Chris questions 1-4 (`/grill-me` fits) before coding.
3. Implement behind a flag. Check that the flag off reproduces the preset game for game (`dicerace` vs `traces/fork/rec.jsonl`'s `REC` rows), then race on both seed sets.

## Other open items (not this task)
- Hire *more* in the Fall, toward the next attack's line (#126: those men are strike capital).
- Refused Trains in empty fiefs with room to grow (#123/#129).
- `T1_HIRE` stays in the preset; Echigo flagged as worth a second look only in combination (#125).

## Outcome (2026-12-03, ledger #131)
- Chris's answers: refill this season; drop only the keep against enemies that have acted; grinding as a separate arm; the capital only matters when it has no owned neighbour; the gate should read "not COMING" and skip fiefs the striker cannot affect.
- `expand.REFILL`: built, but parked off. The header wall almost never binds in the old-age games, so class B is men in reach, not men over the cap.
- `expand.GATE_SCOPE`: unifies 0.78 years sooner in won games (z -7.9), with no change in wins (1,610). `--assign-ahead 3` + `ASSIGN_SAFE` is null. Nothing promoted; the preset is still #130 (re-checked: flags off gives 48 of 48 games identical).
- `dicerace` now refuses `@module.ATTR` settings that long_game overwrites.
- Open: per-target formation (needs a chokepoint classifier), grinding as an arm, and what actually stalls the old-age games if neither the wall nor the gate does.
