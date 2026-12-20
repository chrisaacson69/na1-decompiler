# Findings: the horizon census, the plague and the keep (2026-12-07)

> To fold into `synthesis-frontier.md` beside today's #133 (`AIM_KEEP`) and `TRAIN_SKIP` entries. Written apart so as not to edit that file while its #133 work is uncommitted.

**Question (Chris):** the smaller keep ("2nd worst", `AIM_KEEP`) trades safety for economy. *The hope was that we could compute this risk well enough ahead of time to stay safe.* The predictable misses look like the attacker's pick growing and the border changing late in the fiscal year, after the gold is spent. So: how far ahead was each attack on us visible, and could the gold have covered it?

**Method:** `na1sim.horizon` replays raced games (`timeline.play`: same player, board, dice; checked identical to the race row) and, after each of our fief turns, records the fief's men, gold, `share_line`, `aim_keep`, and every enemy neighbour's `ai_vm.ai_war_aim` now and on `aimed_state`'s look-ahead board (Summer harvest, every AI fief's biggest recruit). Read-only. Run on the #132 base (`traces/refill/base132.jsonl`): **all 60 later invasion losses** (the base has exactly 60) plus 60 random won or old-age games. 773 AI attacks on our fiefs, 475 fiefs lost. Data `traces/refill/hz.json`; readers `hz_read.py`, `hz_read2.py`, `hz_drop.py`, `hz_fatal.py`, `plague_keep.py` there.

## 1. The bottlenecks (the #132 base, 327 losses of 1,920)

| Cause | Losses |
|---|---|
| Invasion in year 1 | 127 |
| Old age | 124 |
| Invasion after year 1 | 60 |
| Revolt and riot | 16 |

Chris sets the year-1 invasions aside as setup rolls and turn order.

## 2. The fatal attack of each later-invasion loss (all 60)

| Fatal attack | Years 2-3 | Year 4+ | Total |
|---|---|---|---|
| Plague hit the fief between our turn and the attack | 9 | 12 | **21** |
| Under the share line; the last Fall's gold could **not** have bought it | 18 | 3 | **21** |
| Under the share line; the last Fall's gold **could** have bought it | 5 | 5 | **10** |
| Second attack after a held first one, same season | 3 | 4 | **7** |
| At or over the share line | 0 | 1 | 1 |

- **The early losses are economy, not prediction.** The 18 unaffordable losses in years 2-3 were on the start fief, picked for 4-5 seasons, far under the line (e.g. 43 men against 157) with near-zero gold and 400+ needed. The warning came early and could not be paid for. This is where `TRAIN_SKIP`'s economy acts (§5).
- **Chris's late-year case exists but is the smaller share.** 10 losses had the gold after the last Fall's harvest and spent it, then fell under the line. Saving it for the flip, or hiring in the Fall ahead of it, targets these. With the 7 second attacks (foreseeable when two neighbours can both commit), prediction reaches about **17 of 60**. That is an upper bound: the gold is compared to the share line at that Fall, and the line grows before the attack.
- **Why defenders were short at the battle** (every fief lost with defenders under 80% of its men at our turn): plague 25, an earlier attack on it that was held 21, both 9, our own attack out of it 3, uprising + held attack 2, nothing logged 3.

## 3. Lost fiefs that did not end the game (the 60 other games, 412 lost)

- **111 interior fiefs** held 0-5 men and fell as soon as the fief in front of them did: Chris's late border change, and the largest class.
- **100 fiefs** were lost within a season of their conquest (`seen` 74, border 26), the "conquests end HUNTABLE or COMING" pattern (#61).
- These cost tempo rather than the game, which fits `AIM_KEEP` adding old-age losses (+15) more than invasions (+8).

## 4. The plague and the keep: a quick sim, no race

**The ROM roll** (`game.events`, `$9D00`): a plague season 1 in 4 (Summer 1 in 8, after the typhoon roll), each live fief hit 3 in 40, so **~1.9% per fief per season** (0.9% in Summer). Men are cut to `pct_op(men, 50-99)`: a loss of 1-50%, about 25% on average. It hits AI fiefs too.

**The gate cannot be insured** (Chris's objection, confirmed). At share line × 1.15 the strongest neighbour holds ~44.5%; a loss over ~9.5% passes 47%, and 82% of plagues lose more. Either keep is attacked.

**The battle can.** The AI's war sink (`ai_commit_attack_deduct_resources`, `$9040`) sends `pct_op(budget, 50-69)` (60-89 for a capital with the siege flag, half the time) of `budget = min(2 × rice, men, gold)`: **about 60% of its men**. `plague_keep.py`: over the census's 24,154 frontier fief-seasons after year 1, a plague of 1-50%, then an attack whenever the strongest neighbour passes 47% (an upper bound; it assumes that neighbour picks us), held by #45's table binned by attacker/defender ratio (holds 1.0 / 0.94 / 0.81 / 0.67 / 0.57 / 0.37 / 0.21 at ≤ 0.7 / 0.85 / 1.0 / 1.15 / 1.3 / 1.5 / 1.8):

| Keep | Attacked after a plague | Fief lost, AI sends 60% | AI sends 80% |
|---|---|---|---|
| share line × 1.15 (base) | 83% | **4%** | 17% |
| `aim_keep` × 1.15 (`AIM_KEEP`) | 90% | **16%** | 32% |
| `aim_keep` + 25%, × 1.15 | 87% | 11% | 26% |

- **The 15% over the share line is the plague insurance**, through the battle, not the gate. Earlier plague insurance priced against the gate was bound to look too expensive.
- About 1.9% × 12 points ≈ 0.25% per frontier fief-season, at ~200 frontier fief-seasons a game: **about half an extra fief lost per game** under `AIM_KEEP` from plague alone.
- **Limits:** the hold table is Saito's (#45); the attack rate is an upper bound; `aim_keep` equals the share line in most fief-seasons (median ratio 1.0), so the smaller keep differs only in a minority. The check on the real engine: `rulefork` with a forced plague at both keeps.

## 5. Today's races, as read from the result files at 17:16

- **`AIM_KEEP`** (`traces/refill/ak.jsonl`, the 1,920 benchmark): base 1,593; `AIM_KEEP=1` 1,571; `AIM_KEEP=2` 1,576. Invasions 187 → 195 / 193, old age 124 → 139 / 136.
- **`TRAIN_SKIP`** (`traces/refill/ho.jsonl`, fresh seeds 8000:20, 4 dice, 960 games per arm): base 779 (81.1%); `TRAIN_SKIP=1` 830, `=2` 831: **+51 / +52, z +4.8 / +5.0**. Old age 67 → 26, later invasions 37 → 29, year-1 invasions 67 unchanged. Chris: it skips all training and gives a basic 50/50 split, worth about +7% economy.
- The base scores 81.1% on the fresh seeds against 83.0% on the tuned ones, the size the tuning-luck effect predicts (vault: *Derive or Measure* §7), though seed sets can also differ in difficulty.

## What it suggests (for Chris)

1. **A smaller keep needs the plague term.** Price it as plague probability × the change in P(hold) at the lower keep × the fief's worth, or keep the 15% margin where the census says the board is plague-exposed.
2. **Interior reserves only from gold over the cap.** Below the caps, sending gold and rice to the front and letting it hire is more efficient (Chris). At the caps, men behind the line come from gold the harvest clamp would throw away (#88: 10-22% of the gold, 42-63% of the rice), and they cover the 111 interior losses.
3. **The Fall save-or-hire rule** only where the census shows the gold existed (10 of 60), plus the double-commit case (7).
4. **The opening is an economy problem.** That is where `TRAIN_SKIP` already pays.

## Open
- The forced-plague fork at both keeps, on the real engine.
- The census on `AIM_KEEP` games themselves (this one ran on the base player only, so the plague reading of why `AIM_KEEP` lost is inferred).
- How many of the 100 lost-within-a-season conquests a "conquest arrives HUNTABLE" refill would save.
