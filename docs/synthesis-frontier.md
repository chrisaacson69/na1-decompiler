---
status: active
created: 2026-06-11
---
# Pass 2 — Re-analysis & Synthesis (the dominance frontier)

Pass 1 is done: the decompiler is canonical and all 6 code banks are 100% grounded. This pass
**re-reads the now-legible engine to discover and correct structure, and builds the synthesis** —
the README's payoff: *bytecode → strategy counter-graph / dominance frontier*, the proof of why
optimal play degenerates to "pick the high-luck leader and assassinate everyone."

**The goal is "HOW DOES IT ALL WORK" — uncovering the hidden mechanics (Chris, 2026-06-11), NOT "what
wins."** Concretely this is: **(1) fact-check + fill out the existing chapters and command/wiki pages**
against the now-legible C (the economic mechanics were largely right; the ninja ones are being uncovered
now), **(2) go deeper** where we only scratched, and **(3) surface player-facing meta-game knowledge** —
e.g. a comprehensive *what each daimyo stat affects* reference (what to look for when rolling a character
or facing the AI). The TAS run (roll a max-stat lord, RNG-manipulate assassinations of weak neighbours,
absorb their fiefs) is the *motivating example* of why these hidden mechanics matter — it is NOT the
deliverable. Don't build the exploit; explain the engine.

Read this doc to resume — it carries the method, the verified ledger, and the frontier.

## Method (Chris, 2026-06-11)

- **Exploration AND correction — not automated verification.** The dominance thesis is the *lens*
  that makes the re-read goal-directed; it is NOT a rigid checklist to tick off. Expect to discover
  structure, not just confirm a pre-baked spine.
- **Reading the decompiled C is PRIMARY; walking the bytecode is the BACKUP** — the oracle we drop
  to when the C reads oddly, as it always should have been. `py -3 -m na1dream.vm_disasm <bank>
  --sub 0x<ADDR>` from `tools/`.
- **A single read of a load-bearing, negated formula is a SUSPECT, not a fact** (the pass-1 lesson).
  Anything that bears weight in the frontier gets confirmed against bytecode and, where it yields a
  number, certified on the emulator (`value-oracle.py` / `nobunaga_vm.py` / `econ_sim.py`).
- **Decompiler value-state: trustworthy (checked 2026-06-11, not assumed).** Bugs 1.1/1.4/1.5 fixed,
  1.3 emit-fixed + oracle-certified, 1.2 deref-subclass fixed. Residue: the hard gate is red on 3
  ext-op subs (`$8327`,`$D6B8`,`$D6DE` — raw-witness only; values certified) + one rare 1.2 subclass
  (`$8BEA`). None sit in the assassination/bribe/combat-strength logic. So the C is value-correct for
  the dominance work. Detail in tech-debt.md §1.
- **Asset labels are opportunistic.** As we hit data tables mid-read we label them (label-as-you-go),
  watching for a *general method* to uncover the whole data-bank set — secondary, not the job.
- **Label as you go + ledger every finding here** with a `[LEVEL STATUS DATE]` tag and the recovered
  expression. Only CONFIRMED facts promote into the chapters.
- **★ OVERWRITE doctrine — a chapter carries ONE grounded layer, never a fossil record (Chris, 2026-06-16).**
  Each chapter/page states the *current* ground truth as if we always knew it. When a later pass supersedes
  earlier text, **delete the old text** — never leave it below as a stratum with a "⚠️ earlier this said X"
  note. Corrections become the prose, not annotations; provenance is at most a single `verified YYYY-MM-DD`
  tag per hard claim, NOT a changelog of what we used to believe. A **"What's open" list holds only what is
  still open** — a resolved item moves into the body as fact and is struck from the list. *Why:* the layered
  Pass-1-guess-under-Pass-2-note style re-confuses every reader (you, me, anyone) on every re-read, and it
  hides live findings. Poster child: ch.12 simultaneously names the six executors (Pass 2) **and** lists them
  as "four un-named, likely war/diplomacy" open items (Pass 1), and asserts the AI "never uses ninja/diplomacy"
  while the AI's random-event ninja sweep vs the human (`random_ravage_sweep_bounded_fiefs`) sat un-cited.
  Applies to ALL chapters; the early-chapter re-grounding **overwrites, it does not append**. (Git is the
  history; the prose is not.)

## The dominance lens (threads, not a checklist)

The thesis decomposes into questions the re-read answers as it goes. Current state in brackets.
- **Luck dominance** — assassination attempt-gate + empty-fief kill defense. [CONFIRMED, entry #1]
- **Charisma dominance** — assassination resolution + counterattack; bribe; harvest variance; train
  bonus. [PARTIAL — assassination leg confirmed (entry #1); bribe/harvest/train unverified]
- **Assassination as the dominant action** — cheap, removes a whole faction, no guard stat.
  [CONFIRMED mechanically, entry #1]
- **Combat = strength + supply, secondary** — 8-stat weighted compare, rice exhaustion. [from ch.14-17]
- **The AI is structurally exploitable** — monomorphic (always `ai_state==0`), attack-first cascade of
  `rng(10)` gates (`ai_econ_command_dispatch`); war target = weakest adjacent (`pick_weakest_men_fief`);
  never specializes; its command cascade never assassinates or plays diplomacy strategically. Its *only*
  ninja/marry/pact use is the rare **random-event** path vs the human (`random_event_type_dispatch` →
  `random_ravage_sweep_bounded_fiefs`): AI-fief senders, human (`state==5`) victim, **economic ravage only,
  never an assassination** (`$918D` is unreachable from the AI) — so there is still no AI counter to the
  player's assassination. Defends its seat only reflexively; subsidized by the `const_two` dial + a harvest
  gold bonus. [CONFIRMED 2026-06-16, ledger #24 + ch.12]
- **Luck decays → early-game window** — `drift_daimyo_luck $A2ED`, called **per fief EVERY season** from `per_period_fief_daimyo_update_driver` (cadence found, ledger #24). [PARTIAL — cadence confirmed; sign/magnitude of the drift still to read in `$A2ED`]
- **Diplomacy & the relation value** — the `$6193` relation byte (0–100; Pact→70, Marry→90) is read as
  an **AI-aggression probability**: `$9422` spares an AI war-target when `rng(100) < relation` (AND the
  daimyo's `Drive < 50`); `$827C` is the ally-cooperation roll behind War's *"They are your allies!"*.
  Relations **decay each turn** (`$9103/$9139` saturating-sub, reset-if-≥100), so a pact erodes.
  [PARTIAL — readers found (ledger #20); OPEN: decay rate, the deterrence threshold, and the gold-cheese
  (see open questions)]

## Verified foundations

**Daimyo record — 7 bytes at `$752F + idx*7`** (TRIPLE-confirmed: mesen-labels.toml:118 +
`17Diamyo.txt` header + bytecode field offsets used in `$918D`):
`+0 age, +1 health, +2 drive, +3 luck, +4 charisma, +5 iq, +6 status`.
The `+1 health` byte is the daimyo's **life pool** — assassination (and illness) whittle it to 0 = death.
Scenario-start values in `17Diamyo.txt`; the strongest assassins by the entry-#1 formula are
**Tokugawa (player, L115/Ch110/IQ115)** and **Oda (L111/Ch106/IQ108)**.

---

## Ledger (newest first)

### #172 — The scare's odds against a heavy commander corrected (`scare.HEAVY_DRAW`): planned now matches worked, no fewer attacks, wins level (Chris, 2026-12-23)

Chris: *I dont mind fixing percentages ... I do want this raced ... I want to make sure we are not too cautious on making attacks.* His split stays hidden: no RAM reading. On in the preset since 2026-12-23, at his word (`@scare.HEAVY_DRAW=0` = before).

**Cause.** Not how often we expect a heavy commander (expected / real on unseen fiefs: .44 / .43 at skill 3, .49 / .51 at skill 4), as #171's report supposed, and not picking the luckiest of 12 trial fights (the strikes chosen, priced again on 60 other dice, keep their odds: .74 / .77). It is the split tried: always 55/12/13/10/10. `$960C` puts 50 / 55 / 60 / 65%+ in the commander (33 / 41 / 20 / 6%), and a send that scares 55% mostly fails above it (56-61%: planned .72, real .35, 56 strikes). On heavy commanders not seen before: planned .60, worked .44; on the usual split .85 / .88.

**Fix.** `HEAVY_DRAW=1`: each trial fight draws the split by `$960C`'s rule (`scare.drawn`), 12 fights instead of 6. `scare_calib`, 72 games, planned / worked: skill 3 .73 / .71 -> .71 / .70, skill 4 .77 / .66 -> .69 / .67; planned at .95 or more, skill 3 .99 / .88 -> .98 / 1.00, skill 4 1.00 / .83 -> .99 / .90. `HEAVY_SIZE=60` (also try the send that scares a 60% commander) played nearly the same and was not raced.

**Race** (seeds 10490-10499, 2 dice, 12 starts, 240 games an arm; `bold.py` counts the attacks):

| skill | won, preset | won, fixed | unified, games both won | scares a game | other attacks a game |
|---|---|---|---|---|---|
| 2 | 209 | 208 (z -0.4) | -0.05 y (z -0.4) | 7.02 -> 6.93 | 12.30 -> 12.31 |
| 3 | 172 | 174 (z +0.5) | +0.80 y (z +2.0) | 8.03 -> 8.55 | 11.61 -> 12.05 |
| 4 | 45 | 52 (z +1.4) | +0.06 y (z +0.1) | 5.95 -> 6.23 | 4.33 -> 4.45 |

- Not more cautious: scares and attacks together a year played are 1.25 -> 1.24, 1.01 -> 0.99, 0.59 -> 0.60.
- Not better either: +8 of 720 games (z +1.2), and the share of scares that work does not move (75 / 71 / 71% -> 74 / 71 / 71%). True odds change which scare is taken, not how good the ones on offer are. The 0.8 years at skill 3 is one z of 2 among six tests.

### #171 — Defending with the even split helps only when we outnumber the attacker; losing a fief on purpose to scare it back does not pay; a scare planned at 95% works 83-88% of the time (Chris, 2026-12-23)

Chris: with 3/95/2 the default, *we might have thrown the baby out with the bathwater* on defence; and the runner loses a fief on purpose, *we are not very good at using [the scare] as an alternate way to gain men*. Then: few places allow it, and *that 1 in 20 can mean an immediate game over ... best as a skill3+ idea*. Preset unchanged.

**Defence** (`defend_lab ... now,mix,even`; 911 saved invasions, 12 dice, share held as split now / 3/95/2 / even):

| skill | now | 3/95/2 | even | even - now at 1.5x the attacker or more |
|---|---|---|---|---|
| 2 (392) | .477 | .456 | .478 | +.097 (z +2.3, 72) |
| 3 (290) | .295 | .282 | .245 (z -3.0) | +.110 (z +2.0, 41) |
| 4 (229) | .156 | .153 | .068 (z -5.7) | -.182 (z -2.4, 22) |

- Below 1.5x the even split is level at best and usually worse. By fief (15-44 invasions each) it leads at 5, 14 and 17 at skill 2 (z 2.0-2.4) and at none at skills 3-4; with 16-17 fiefs a skill, two or three at z 2 are weak evidence.
- The `MIX_GAP` races agree: invaded after year 1, 5 -> 6 / 25 -> 27 / 67 -> 69 of 240 games at skills 2 / 3 / 4.

**The runner's men**: 3,085 hired in the whole run, 2,077 joined through 19 flights (read at each battle's end). 8 of the 16 fiefs he retook came back by a flight; he had left one man in 12 of the 16. That it was on purpose is a reading, the log shows only the men.

**Ours** (`scare_men`, 60 games a skill): scares bring 15% / 24% of (hired + joined) at skills 3 / 4 (his 40%), and our price already counts his garrison (`_mirr`: kept = sent + D, at the hire rate). With 2+ fiefs, a scare that gains men on paper is open 3.9 / 2.5 target-seasons a game; we take 68% / 77%, and 80% / 83% when the fief was once ours.

**Bait** (`bait_lab`, 406 boards with 2+ fiefs, 1 dice, 6 years on; a border fief beside a lord empties into a neighbour one step from its castle; the move costs no turn, which flatters it): the place exists on 290 of 320 / 116 of 152 boards.

| skill | fief fell | to a lord in person | back | fiefs +1y | +2y | +6y | men +2y |
|---|---|---|---|---|---|---|---|
| 3 | 77% | 43% | 89% | -0.72 (z -6.0) | -0.42 (z -2.7) | +0.28 (z +1.1) | -126 (z -3.9) |
| 4 | 78% | 40% | 57% | -0.61 (z -4.5) | -0.44 (z -2.3) | -0.53 (z -1.8) | -125 (z -1.9) |

More than half the takers are not a lord in person, so there is nobody to scare. 2-4 fiefs: +0.58 (z +1.0) / -0.06 at six years.

**The risk**: after a failed scare the game was over within a season in 5 of 16 with one fief (1 of 6 at skill 3, 4 of 10 at skill 4) and 0 of 224 with two or more.

**The odds** (`scare_calib`, 72 new games, all 489 strikes in the log matched): planned / worked .73 / .71 at skill 3, .77 / .66 at skill 4. Planned at .95 or more: .99 / .88 (69) and 1.00 / .83 (42). What is hidden decides it: against a commander with under 36% of the garrison 87% / 82% work, with 50% or more 54% / 52%, and we plan the same odds for both.

Not done: the even split at 1.5x has not been built or raced. The odds: #172.

### #170 — The skill-5 run's battles move by move: his cavalry plays our attack rule on three turns in four, and none of his other battle habits is worth much on our boards (Chris, 2026-12-23)

Chris: *we should also have a log that is only the battles.* `battles.jsonl` (65 battles, every move); #169 had used only its army sizes and results.

**His cavalry against ours** (`scarelab/video_tactics.py`: `strike.Charge` asked for its move on the exact board of each of his 198 readable attacking cavalry turns): the same on 148. Beside the lord 43 of 43 strike, as we do. The parting is beside a guard: in 15 turns he walks on where our rule stops to fight the guard, and with several guards in reach he takes the smaller first.

| habit | tested on | result |
|---|---|---|
| walk past a guard to a square beside the lord (`strike.SLIP=1`) | our 1,331 real attacks, 8 dice (`slip_lab`) | massed army: men left a man sent .493 -> .500 (z +7.7), wins 97.6 -> 97.4%. With half the men: wins 36.9 -> 38.4% (z +3.5) |
| walk past to any nearer square (`SLIP=2`) | 678 of those, 16 dice | worse: massed army 97.1 -> 88.9% (z −6.1) |
| the smaller guard first (`strike.WEAK`) | the 1,331 | nothing |
| fight from forest | his 106 attacks with the square read | not a habit: forest under him in 43, 36 expected by chance |
| roamers dead, let a stronger lone lord run out of days (battle 38) | our 331 invasions defended, 24 games at each of skills 3-4 (`clock_lab`) | nothing: comes up in 2-3% of battle-runs |
| defend with 3/95/2 | the same (`defend_lab`) | nothing: +0.7 points at skill 3, −1.3 at skill 4 |
| cavalry at the enemy lord on defence | the same | worse: −6.5 points at skill 3 (z −4.1), −8.9 at skill 4 (z −2.6) |
| the commander walks away instead of holding the castle | the same | nothing |

`SLIP` and `WEAK` are in `strike.py`, off. The attacks tested at full size were chosen by a forecast that plays the present rule, which favours it; hence the smaller armies.

**Not explained: his defences.** With a real garrison (41-220 men) he held 7 of 8, at 0.8 to 1.5 times the attacker. Ours at 1-1.5 times hold 52% (skill 3) and 46% (skill 4), and at 1.5 times or more only 58% and 47%. Eight battles is few, and none of the habits above accounts for it.

### #169 — The skill-5 run read again: he attacks in Summer, sends nearly everyone and takes lost fiefs back; Summer attacks raced, promising at skill 3 and nothing at skill 4 (Chris, 2026-12-23)

Chris: *maybe we can look through those to see if there are any tricks we have missed.* One winning run, so a source of ideas, not proof. #161 had mined the scares; this is the rest (`battles.jsonl`, `full.log.txt`, `atk.json`).

- **Summer.** 12 of his 41 attacks, 11 won (Spring 9 of 10, Winter 6 of 7, Fall 6 of 12). `expand.SEASONS = (2, 3, 0)` has said *never Summer* since #48, and no race of it was found here.
- **Retakes.** He lost 16 fiefs, 12 of them held by one man, and took back all 16: 6 by the next season, 12 within a year. The preset (`scarelab/retake.py`, 48 games a skill, losses with our lord alive): 22% by the next season and 50% within a year at skill 3 (274 losses), 14% and 33% at skill 4 (158). The season after a loss our best neighbour holds 1.5x the occupier's men or more in 87% / 76%. What stops it is not traced.
- **Commitment.** He sends a median 97% of the fief's men and leaves two or fewer in 20 of 41; the preset's ordinary attacks (scares not counted) send 70%.
- **Not a trick: Train.** 210 orders, about a third, on garrisons as small as 20 men. He was still behind on skill in 28 of the 31 fights with both sides' skill seen (his fief's figures up to 6 seasons old). He won 20 of those 28.
- **Known already:** three invading lords fled when his cavalry closed on them (#96).

**The Summer race** (`@expand.SEASONS=0,1,2,3`, no other change: an attack still has to clear the usual bar; seeds 10460-10469, 2 dice, 12 starts, 240 games an arm; `su34.jsonl`):

| | base | Summer too | z | games both won |
|---|---|---|---|---|
| skill 3 | 159 | 169 | +1.6 | −1.29 years (z −2.0) |
| skill 4 | 32 | 34 | +0.3 | −0.36 years (14 games, z −0.2) |

At skill 3 old age ends 14 games instead of 25, and fiefs held run +0.71 at year 15 (z +2.0) and +0.88 at year 20 (z +2.3). At skill 4 it is behind early (−0.51 fiefs at year 10, z −2.4) and level by year 20. Not confirmed on new boards; the default is unchanged.

**Open:** confirm Summer at skill 3; what stops our retakes.

### #168 — The army mix: 3/95/2 is the best single split, and switching only when it pays unifies 1.5-2.6 years sooner at skills 2 and 3, wins level (Chris, 2026-12-23)

Chris: *the default 3/95/2 probably is just fine ... worst case is 2 different style targets and the algorithm not being able to decide between them ... there is probably something to be gained by not switching as often*.

**Outcome: `expand.MIX_GAP=5`, in the preset** (Chris: *turn it on*): sooner on fresh seeds at skills 2 and 3, wins level. `@expand.MIX_GAP=-1` is the #162 preset. The split wanted is the best measured one for the target; an army whose own split is within MIX_GAP points of its odds attacks as it stands.

**The mixes** (`scarelab/mix_lab.py`: 1,331 attacks the preset had chosen in 192 games, seeds 10430-10437, each fought with every split on 10 dice). Won / survivors a man sent, first and second set of games:

| | 3/95/2 | 1/99 | even | as it stood |
|---|---|---|---|---|
| skill 3 | .938/.54, .917/.51 | .829/.49, .808/.45 | .893/.47, .868/.43 | .880, .868 |
| skill 4 | .925/.46, .955/.45 | .777/.40, .795/.38 | .845/.38, .840/.37 | .869, .884 |

- **Two styles of target, as Chris said, but few**: even beats 3/95/2 at fiefs 5, 11, 12 and 14 only (by 9-23 points, both sets agreeing on the sign). `SPLIT_FOR`, fitted at skill 1, had even for 11 of 17.
- **1/99 is never worth a switch from 3/95/2**: at most 2 points up where even is not better still, and 8% against 96% at fief 0.

**On the late boards of #167** (two years, preset / gap 5 / gap 15): attacks a run 2.73 / 3.42 / 3.61 at skill 3 and 2.03 / 2.65 / 2.97 at skill 4; Assigns 434 / 162 / 96 and 79 / 36 / 26; fiefs at the end 12.0 / 12.7 / 12.7 and 11.7 / 12.2 / 12.2.

**Raced** (seeds 10420-10429, none of them in the table's games; 240 games a skill):

| | won | against the preset | unified, games both won |
|---|---|---|---|
| skill 3, preset | 167 | | |
| skill 3, gap 5 | 174 | +7 (z +1.3) | -2.6 years (z -5.1), sooner 106, later 41 |
| skill 3, gap 15 | 169 | +2 (z +0.4) | -2.9 years (z -5.8), sooner 104, later 40 |
| skill 4, preset | 24 | | |
| skill 4, gap 5 | 33 | +9 (z +1.6) | -4.6 years (z -2.2), 14 games |
| skill 4, gap 15 | 31 | +7 (z +1.1) | -3.3 years (z -1.6), 12 games |

Gap 5 over both skills: +16 of 480 (z +2.0). The wins come from old age (28 to 20 at skill 3, 88 to 81 at skill 4).

**Confirmed on fresh seeds** (gap 5, 10440-10449, 240 games a skill):

| | preset won | gap 5 won | unified, games both won |
|---|---|---|---|
| skill 2 | 218 | 218 | -1.7 years (z -8.4), sooner 146, later 48 |
| skill 3 | 154 | 159 (z +0.8) | -1.5 years (z -2.9), sooner 85, later 41 |
| skill 4 | 41 | 37 (z -0.9) | 0.0 years (z 0.0), 28 games |

The speed holds at skill 3 and at skill 2, whose battles are not in the table. The wins do not grow: over both races skill 3 is +12 of 480 and skill 4 +5 of 480 (z +1.5 together), and skill 4's speed of the first race did not repeat.

**Limits.** The table comes from battles at skills 3-4.

### #167 — Spending the overflow in Fall, Winter and Spring halves the leak and wins nothing: the extra men stop behind the front, and a ready fief reshapes its army as often as it attacks (Chris, 2026-12-23)

Chris: *I don't want to give up summer rice ... there are still 3 turns out of the year. a frontline fief buying men every turn for 3 turns while the other fiefs send gold ... fiefs only 1 spot behind might be able to buy men themselves as they can send men the next turn.. buy+move = send+buy*; then *trace why the extra men don't attack*.

**Outcome: `expand.LOGI`, off.** Outside Summer a fief spends what the next harvest would push over its header (purse + forecast harvest - upkeep - header): the front and one step back hire, farther back Sends. LOGI 1 acts on turns no other rule wants, 2 also before `empire_move` in Spring, 3 before it in all three seasons. `LOGI_FOCUS=1`: one front fief buys and the rest Send to it.

- **The leak halves** (186 boards past half, two years): 6.3% to 3.2% of the harvested gold at skill 3, 9.7% to 4.1% at skill 4, with 9-10% more men at the end. Attacks do not rise and fiefs do not either; `LOGI_FOCUS` leaks more (4.3 / 5.4%) and wins no more fiefs.
- **Raced** (LOGI 3, seeds 10420-10429, 240 games a skill): 167 against 167 wins at skill 3, 26 against 24 at skill 4. Unification -0.8 years at skill 3 (z -1.7), +2.4 at skill 4 (14 games, z +1.3).

**Where the extra men stand** (`scarelab/idle_men.py`: every war season on those boards, each fief's men put to the wall that holds them; averages a season):

| extra men with the rule | skill 3 (+183) | skill 4 (+227) |
|---|---|---|
| behind the front | +132 | +94 |
| on the front, short of an attack's line | +35 | +11 |
| on the front, attack + home guard over the header | +21 | +106 |
| at the line, priced under growth | +14 | +47 |
| in a fief that attacked | -1 | -28 |

- **The rule takes the march's turn.** Of the men free behind the front, 75% marched on their fief's turn before and 51% with the rule (skill 4: 73% to 45%): the fief one step back buys again where it should move. In 47% of the seasons without an attack those free men would have covered what the nearest striker lacked (a median 177 men at skill 3, 150 at skill 4).
- **Skill 4 meets the header** as in #162: the men needed to win and to guard home do not fit in one fief.
- **Assign is the hidden cost, in the preset too.** With men, gold and price all passed, 0.18 fiefs a season spend the turn on Assign (skill 3) against 0.21 that attack: 434 Assigns for 415 attacks. 57% attack the season after (45% at skill 4), 21% not within three.
- **A third of those Assigns are near misses.** `split_ready` asks for the exact mix, and 32% (skill 4: 25%) were within 5 points of 100, mostly 3/95/2/0/0 to 1/99/0/0/0. The rest switch between the massed mix and the even one, 69 points apart.

**Limits.** Two years on boards past half; the skill-4 boards are 34. What a near-miss mix costs in battle was not measured.

**Followed up in #168:** the mixes measured, and the switch priced. **Open:** a fief one step back marches the men it has before it buys more.

### #166 — Logistics: the Summer rule spends its turn on the rice while the gold overflows; three quarters of the loss is the front and the fiefs one step back (Chris, 2026-12-23)

Chris: *men are most useful when they are at a frontline fief. Gold in rear fiefs needs to either buy men and move them to the front, or just send the gold/rice to the front ... we tend to prefer sends. If a fief is 1 spot away from the front we can buy men ... there are turn order issues with sends and buys, but with 4 turns in a year and only 1 harvest there should still be plenty of time to spend that gold.*

**Outcome: a measurement; no rule changed.** `scarelab/gold_where.py`: #164's 551 boards, two dice streams, eight seasons of the preset; one record per fief of ours per Fall, with the four turns before it. The games are #165's own (7,577 of 7,577 seasons the same).

| | gold lost | front / 1 back / 2+ back | lost after a rice turn | another command took Summer | arrived after its Summer turn |
|---|---|---|---|---|---|
| skill 3, under 50% | 3.2% | 68 / 25 / 7 | 77% | 17% | 3% |
| skill 3, over 50% | 6.4% | 50 / 27 / 23 | 60% | 22% | 15% |
| skill 4, under 50% | 3.8% | 82 / 13 / 4 | 84% | 8% | 5% |
| skill 4, over 50% | 10.0% | 67 / 19 / 14 | 60% | 24% | 15% |

- **The rice takes the turn.** `clamp_spend` spends only the larger overflow. Rice usually is the larger (about 1,100 against 400-540 gold on these turns), so the rice goes to the men as morale and the gold is clamped. The men there stand at 18-28% of the header: there is room to hire.
- **There was time.** Where the whole year was seen, 71-77% of the gold lost was in fiefs that had spent no gold on two or more of their four turns, and 96-99% on at least one.
- **Turn order is real but second**: 15% of the loss past half is gold that arrived after the receiver's Summer turn, 3-5% before.
- **The men are where they should be**: 84-97% of them on the front. The gold is not: past half, 46-52% of it lies behind the front.
- **Sending it on would save part**: of the gold lost behind the front, 37-43% (12% at skill 4 past half) would still have fitted in the front's purses through the harvest, if the front spent nothing more.

**Limits.** This says where the gold is lost, not what it would win. The rice Gives raise morale, so hiring instead has a price.

**Followed up in #167:** Chris keeps the Summer rice (*rice can be wasted too*); the other three seasons spend the gold.

### #165 — Where the gold goes: a third of it becomes men in half a year, the rest waits on one command a season, and past half the board the Fall cap takes 7-10% of the harvest (Chris, 2026-12-23)

**Outcome: a measurement; no rule changed.** `scarelab/gold_trace.py`: #164's boards with and without its present of gold, on the same dice for eight seasons, every change of our gold and men booked to a turn or to the season's own steps. Its games are #164's own (434 of 434 seasons the same).

What became of the extra gold, % of it (means), after two and eight seasons:

| | hired men | gifts | still in the purses | the season (cap, upkeep) |
|---|---|---|---|---|
| skill 3, under 50% | 31 / 51 | 18 / 29 | 39 / 9 | 7 / 3 |
| skill 3, over 50% | 37 / 45 | 7 / 12 | 32 / 14 | 12 / 14 |
| skill 4, under 50% | 28 / 29 | 23 / 36 | 17 / 10 | 9 / 6 |
| skill 4, over 50% | 35 / 38 | 6 / 9 | 10 / 0 | 8 / 9 |

- **One command a season is the brake.** In base play a fief's turn leaves 63-72% of the gold it sees in the purse. Past half, the largest parts are left by turns that use no gold (30-32%), Moves of men (25%), Sends and hires (14-15% each).
- **The cap is a leak in normal play.** Every field is clamped to the fief's header at the end of the harvest (`$D836`), so a purse kept into Fall overflows. Base play loses 7.1% of its harvested gold past half at skill 3 and 10.0% at skill 4 (3-4% before; the median run then loses nothing). 91-94% of the runs past half lose some, and 99% or more of it goes in Fall. At the going price that is about 69 men a year on an army of 2,400, and 95 on 3,750.
- **Under half the board gifts take a fifth to a third of it**, as the planner intends; #164 has men ahead of gifts there at 40-50% (skill 3) and at skill 4.

**Limits.** Not every coin left is idle: War costs a gold a man, and Fall upkeep half a gold a man. Which fiefs overflow, front or back, was not recorded.

**Followed up in #166:** the Summer rule for this already exists (`CLAMP_SPEND`, #88, on in the preset); #166 finds why gold is lost anyway.

### #164 — A man in hand: from a quarter of the board on, men win more fiefs than the same gold given to the peasants, and MIRR does not see it (Chris, 2026-12-23)

**Outcome: a measurement; no rule changed.** `scarelab/men_worth.py`: 551 preset boards (seeds 10410-10419, skills 3-4, one a band of our harvest share at a random season), each resumed for six years on the same two dice streams after one present: 30% more men, spread over the front fiefs; their price in gold in the same fiefs, for the preset to spend; or that gold given to the peasants where it raises the harvest most (four Gives). Men and gift cost no turn; the gold has to be spent on turns.

Fief-years gained over the six years, against no present (z by board):

| our share | boards | men | gold | gift | men - gift |
|---|---|---|---|---|---|
| skill 3, 12-25% | 90 | +1.1 | +1.3 | +1.1 | +0.1 (+0.2) |
| 25-40% | 81 | +1.4 | +1.6 | +0.4 | +1.0 (+1.3) |
| 40-50% | 73 | +4.3 | +3.4 | +1.9 | +2.4 (+2.8) |
| 50-65% | 74 | +4.4 | +2.5 | +0.8 | +3.6 (+3.5) |
| 65-85% | 78 | +2.3 | +0.9 | +0.3 | +2.0 (+2.9) |
| skill 4, under 50% | 121 | +1.9 | +0.7 | +0.6 | +1.3 (+3.0) |
| over 50% | 34 | +5.2 | +2.3 | +0.0 | +5.2 (+3.8) |

- **The 50% rule, measured without MIRR.** Men and gifts tie on small boards at skill 3; the men's lead opens between 25% and 50% and is largest past half. Under half at skill 3 the gift catches up in fiefs held by year six (+0.40 against +0.48), as growth should.
- **They are worth conquests.** Three years on, the men took 0.2-0.7 more fiefs. Fewer losses show only past half at skill 3 (-0.23, z -2.2).
- **#163's guess is wrong in its main part.** Men are not worth more where no attack is over the bar: past half at skill 3 their lead over the gift is +3.4 (z +4.8) with one and +1.1 (z +0.9) without.
- **MIRR is blind to them.** The same men move the best attack's MIRR by under 0.01 in the median, down more often than up past a quarter of the board, and the targets over the bar barely change (2.10 to 2.13 a board at skill 3; 0.92 to 1.25 at skill 4). `attack_mirr` charges every man sent at the hire rate, held or not, so an army in hand cannot make an attack look better.
- **The gold column was corrected the same day (#165).** The first run put the gold on the front fiefs past their header, where the season's cap took part of it before any command. It now goes only where it fits, the rest to our other fiefs. On boards where all of it fits, men beat their own price in gold by nothing under half at skill 3 (-0.0), +1.3 fief-years past half (z +2.1), and +1.1 under half at skill 4 (z +1.8).

**Limits.** 30% of an army is a large present, not one man; late at skill 4 a gift that size saturates (29 a harvest at 65-85%). The skill-4 late cells are 18 and 16 boards. Moving the switch to 35% was raced in #162 and gained nothing clear, so this table does not by itself argue for an earlier switch.

**Followed up in #165:** where the gold goes between the purse and the army. **Open:** an attack priced with the men in hand at what they would otherwise do.

### #163 — MIRR in men, with an end and a price on the fief: the 50% rule falls out of the prices, but the hand-set switch still plays better (Chris, 2026-12-23)

Chris: *fiefs win games, nothing else. men are a proxy to get those fiefs ... harvest is the proxy for men*; *so much of this can be self referential ... we might be able to tighten up our mirr calculations and these rules fall out of it instead of being hard coded*.

**Outcome: `expand.REAL`, off. The preset keeps `ENDGAME=50`**, which this race confirms a third time.

**The terms** (bits of `REAL`; from the ROM's formulas and the game being played, nothing fitted to past games):
- 1, the price of men: a harvest to come buys men at its own year's mean roll ($924A), not today's. #137 had seen that every hire is priced at today's rate.
- 2, the end: no harvest counts after the lord's 70th year ($9154), or after the day our share reaches the whole board at this game's own pace of the last five years. MIRR summed it forever (`_annuity`).
- 4, the fief: taken now, it saves the men it would cost at the end, its garrison grown.
- 8, the bar r is the season's gifts together, by their gold, not the best one.
- 16, a Give of gold hires when the season's attack line pays more than it. Without it, only when the Give never pays back before the end.

**On the same boards** (`real_survey.py`, 17 games a skill, Falls), the gold of gifts that never pay back, before / with 1-4:

| our share of the harvest | skill 3 | skill 4 | end projected / real, years, skill 3 games won |
|---|---|---|---|
| 30-40% | 1% / 6% | 2% / 38% | 19.5 / 12.0 |
| 50-60% | 0% / 33% | 6% / 58% | 13.8 / 11.5 |
| 70-85% | 1% / 61% | 9% / 97% | 4.8 / 3.6 |
| over 85% | 6% / 97% | 5% / 100% | 1.0 / 1.2 |

**Raced** (seeds 10400-10409, 240 games a skill; 7 = 1+2+4 and so on):

| | wins, skill 3 | wins, skill 4 | won of those that reached nine fiefs | fiefs against no switch in 1580, skill 3 |
|---|---|---|---|---|
| no switch | 155 | 26 | 90% / 46% | |
| **`ENDGAME=50`** | **167** | **36** | 97% / 64% | +0.40 |
| the same, `PRICE_GIFTS=1` | 168 | 33 | 97% / 60% | +0.50 |
| REAL 7 | 158 | 31 | 92% / 57% | -0.40 |
| REAL 15 | 150 | 35 | 90% / 58% | -0.62 |
| REAL 23 | 156 | 31 | 91% / 56% | -0.38 |
| REAL 22 (no price of men) | 161 | 30 | 94% / 56% | -0.15 |

- No REAL arm is clearly better than no switch (best z 1.5), and all are at or below the switch (z -0.2 to -3.0).
- The price of men may be what slows the middle game (22 is less behind than 23), but the win counts do not settle it. The attack bar (16) did not close the gap.
- `ENDGAME=50` over its three races at skills 3-4: +40 of 1,920 (skill 3 +22, skill 4 +18; z about 3.5).
- A flaw in #162's switch: `harvest_value` prices a gift by giving it, and past 50% that priced gift was turned into a hire too, so gifts priced at nothing and r froze. `PRICE_GIFTS=1` repairs it and changes nothing that can be measured (+1, -3). Off, so the preset is the one raced.

**What the prices still leave out (a guess, not tested):** MIRR prices one attack at a time, and men only as that attack's cost. The switch hires at every fief whether or not an attack is priced there. If men in hand also open the next attack and free the men that guard, they are worth more than any one line shows.

**Followed up in #164:** men are worth more than MIRR shows, but not because no attack is priced yet.

### #162 — The late stall: past half the board growth no longer pays, and dropping it wins 0.4-1.7 years sooner; hiring on the interior's wasted turns does not (Chris, 2026-12-22)

**Outcome: `expand.ENDGAME=50 ENDGAME_GOLD=1`, in the preset** (Chris: *we can swap it in for now, but i will have to think about the theory*): from half of the board's harvest on, an attack needs a positive MIRR instead of one over the best gift's, and the peasants' gold hires men. Sooner at every skill, wins level or up. `reaction.IDLE_HIRE` (off) did not survive its confirmation.

Chris, stepping through Iseshima 9302 at skill 3: *it won eventually, but it looks like it could have improved.* Under #161's preset the old-age losses are now mostly late: 40 of 64 at skill 3 and 53 of 188 at skill 4 had held nine fiefs or more (`hr3`/`hr4.jsonl`, 480 games each).

**The wasted turns** (`waste.py`, 32 games that reached five fiefs): at nine fiefs or more 22% of interior turns in Fall and 21% in Winter end in a refused Train and nothing else. The interior Sends to one front fief until its treasury is full, the next Sends are refused, and a fief with no men cannot train. 92-96% of them held 300+ gold, about 900-1,100 gold a season in all, against 13,400 in the empire's treasuries (63-66% full).

**`IDLE_HIRE`**, percent of the spare gold: on such a turn the empty interior fief hires instead, and the depot rule marches the men (#133's `DEPOT_GROW` gave the same turns to the peasants: null).

| wins | games | preset | half the gold | all of it |
|---|---|---|---|---|
| skill 3, seeds 10100-10109 | 240 | 146 | 154 (z +1.7) | 153 (z +1.5) |
| skill 4, seeds 10100-10109 | 240 | 26 | 32 (z +1.4) | 23 (z -0.7) |
| skill 3, seeds 10200-10219 | 480 | 287 | 282 (z -0.9) | |
| skill 4, seeds 10200-10219 | 480 | 57 | 48 (z -1.6) | |

Over both: +0 of 1,440. More men in the interior were not what was missing.

**What stops the attack** (`late_block.py`: 17 old-age losses a skill with five years or more at nine fiefs, 8 wins a skill; the seasons of war with no attack, by the best target). In the losses we attack in 26% (skill 3) and 16% (skill 4) of war seasons at 9+ fiefs, while holding 3,300 / 4,000 men against 2,300 / 2,200 in all the enemy's fiefs together, and 14,000-15,000 gold (medians):

| no attack because | skill 3 | skill 4 |
|---|---|---|
| the striker is short, and spare men elsewhere would cover it | 33% | 20% |
| MIRR: growth at home pays more (r 0.07 / 0.04) | 28% | 26% |
| the header: no fief of ours may hold the men | 13% | 42% |
| short, and our gold would hire the rest | 13% | 6% |
| at the line, but a fief is not SAFE | 9% | 5% |

- **The header** sits in a few games (skill 4: 60 of 71 war seasons in one, 35 of 55 and 33 of 94 in two more). In 30 of 39 such seasons at skill 3 and 103 of 215 at skill 4 the *win* fits under the header and only the keep left at home does not: `expand.REFILL` (#131, off) prices that case; it was null at skill 2, where the wall rarely bound. In 105 at skill 4 the win itself does not fit (median 1,790 men against a cap of 1,720).
- **Growth against attack.** r compares an attack with a peasant gift although the treasuries are two thirds full and the lord is running out of years. #158 found a conquest dear on the clock's front; past nine fiefs with more men than everyone left, growth has little left to buy.

**Does growth still pay past half the board?** (Chris: *maybe a survey to see if gifts are the high mirr once we are past 50% of total*.) `gift_survey.py`, 17 games a skill that reached five fiefs; medians a season. Gold per gold of yearly harvest: a gift's by all our fiefs' own gifts; a conquest's as every man sent at the hire rate over the prize's harvest, lost attacks not counted. Gift rate: the gifts' IRR weighted by their gold.

| our share of the board's harvest | gift / conquest, skill 3 | gift / conquest, skill 4 | best gift (r), gift rate, best attack: skill 3 | skill 4 |
|---|---|---|---|---|
| under 15% | 1.8 / 2.0 | 2.4 / 2.9 | .130, .126, -.060 | .108, .093, -.159 |
| 30-40% | 3.6 / 2.0 | 5.1 / 2.7 | .094, .062, .141 | .057, .045, .028 |
| 50-60% | 5.5 / 2.7 | 7.7 / 3.3 | .082, .043, .139 | .052, .031, .064 |
| 70-85% | 5.3 / 2.3 | 13.4 / 3.2 | .094, .045, .181 | .046, .018, .105 |
| over 85% | 5.8 / 3.3 | 41.4 / 2.4 | .078, .040, .160 | .022, .006, .159 |

The fief taken brings its economy (Chris), so a conquest costs the same at any size while a gift's price climbs with the fief it goes to. r, the bar, is the best gift of any one fief, about twice what the gold given returns.

**The switch, raced** (`late_race.py`: the arm is played only where the preset's game reaches the share, the rest being the same game: 26 of 26 replayed the same). `ENDGAME=50` alone lowers the bar and stops Sends for growth; `ENDGAME_GOLD=1` also turns a Give of gold to the peasants into a hire.

| wins (years sooner, games both won) | games | preset | bar only | **bar and men, 50%** | bar and men, 35% |
|---|---|---|---|---|---|
| skill 3, seeds 10310-10319 | 240 | 135 | 136 (0.3, z 0.9) | 137 (1.7, z 6.8) | |
| skill 4, seeds 10310-10319 | 240 | 33 | 34 (1.0, z 0.9) | 35 (1.7, z 1.5) | |
| skill 3, seeds 10320-10339 | 480 | 301 | | **309 (1.3, z 5.5)** | 314 (1.5, z 5.2) |
| skill 4, seeds 10320-10339 | 480 | 68 | | **74 (1.5, z 1.8)** | 66 (1.4, z 1.5) |
| skill 1, seeds 10340-10349 | 240 | 230 | | 230 (0.4, z 4.1) | |
| skill 2, seeds 10340-10349 | 240 | 222 | | 222 (0.7, z 5.2) | |

- Wins at skills 3-4: +18 of 1,440 (z about 2). Later invasions do not move; one revolt more in 960 games. Nine fiefs to the win at skill 3: 6.7 years to 5.7.
- It cannot reach the games stalled at 4-5 fiefs (Chris): about half the games at skills 3-4 never hold half the harvest. At 35% it reaches a few more and gains nothing clear.
- Against `IDLE_HIRE`: men hired where the peasants' gold went, at every fief, help; men hired only in the empty interior do not.

**Promoted, 2026-12-22, for now.** The bare preset reproduces the 50% arm 36 of 36 (9 a skill, games that reached the share), `@expand.ENDGAME=0` the preset before it 16 of 16. Rows raced before it need that flag; `scare.one_step()` sets it.

**The theory** (Chris: *growth is growth, but maybe with a time limit this breaks down? with infinite time, maybe mirr eventually wins as the last holdouts are the only source of growth? ... it makes me question our measure for mirr as it should be measured in relation to winning*). What the code does today, and where the switch papers over it:
- **MIRR has no clock.** Its horizon is 8 seasons (`MIRR_H`) whatever the lord's age, and a gold of harvest counts the same at 30 and at 60.
- **It has no goal.** It ranks gold. #156's table does rank winning: P(win) by the lord's age and our share of the harvest, at skill 3. At age 50, 30-40% wins .47 and 40-50% wins .74; the same 30-40% five years later wins .24.
- **r assumes room.** Every inflow is reinvested at the best gift's rate, but that gift is one small one and the peasants fill up at the header. With no clock, gifts run out and conquest is the only growth left, as Chris says; the switch is that end state set by hand at 50%.
- The candidate: price each option by the P(win) it adds, share gained against years spent, as #158 priced a wasted attack. The table would need skills 1, 2 and 4, and the present preset's games.

**Followed up in #163:** a third race confirms the switch; the tightened MIRR does not replace it.

**Open:** that value measure; `REFILL` at skills 3-4; one striker drawing the spare men of all; the stall at 4-5 fiefs.

### #161 — The scare: an AI lord flees a capital from a weaker army on a 1-step route; used at any number of fiefs it is worth +81 of 960 at skill 3 and +38 of 1,920 at skill 4 (Chris, 2026-12-20/21)

**Outcome (2026-12-22): the scare is an attack priced by MIRR, the preset at every skill** (see *The scare as a MIRR attack, raced* and *Promoted* below): 311 of 480 at skill 3 against 255 without it, 53 against 5 at skill 4, level at skills 1-2 but sooner.

**First outcome: `expand.SCARE` (new module `scare.py`), promoted 2026-12-21 with a one-step rule (replaced 2026-12-22; `scare.ONE_STEP`): on by default, acting at skills 3 and up; the Assign is priced (`scare.ASSIGN_PRICE`): only when gold − 30 still covers every man at home.** Chris, watching OriArrow's skill-5 speedrun (YouTube `Zt13roJruC0`, Kitabatake, a 476 stat roll): *the tactical side is where the next big gains are.* The run takes capitals without beating their armies. It Assigns 3/95/2, sends a cavalry force smaller than the garrison with 10 rice, and stands the cavalry beside the castle until the lord flees. The small gun unit never fights: *its job is pure interference to buy time for the leader to run.*

**The mechanics** (`tactical.py`), which make it a gamble on setup:
- **Scatter.** The defender clusters around his commander only when the attacker out-strengths him (`$8EF5`, the 40%-scored totals). A weaker attacker gets his commander on the seat and the rest random-dropped (`$99D2`), wandering only into free adjacent cells (`$A8CF`). The runner's "unopposed" setups were this.
- **Flee.** A lord in his capital who owns a neighbour of it flees (`$A84D`) when 2 × his commander's men < the men of enemy units *adjacent* to him (`$A7E5`: raw men, no skill scale). 95% cavalry over 2 × his commander's share is enough, so it needn't fight.
- **Route geometry decides it** (`scare_routes.json`, terrain only: steps from the entry strip to a cell next to the castle). At skill 4, scare success by steps was 81% (1), 58% (2), 21% (3), ~2% (6+). Rice beyond steps + 1 days adds nothing.
- **The battle is lost only when our commander dies.** `scare.Guard`: the commander deploys farthest from every enemy and steps away each day; the striker never attacks and routes around every unit; the guns stand on the nearest enemy's path (since 2026-12-21 the striker does attack when there is no way round, below). With the striker attacking on its way, 10.7% of 1-step losses reached the lord but had too few men left to scare him. Never attacking cut that to 4.5%.

**The rule.** War season, any number of fiefs (`MAX_FIEFS = 0`; one fief only until 2026-12-21), the preset has no attack this turn, skill ≥ 3: strike the AI capital that takes the fewest men, among those whose lord can flee, on a route ≤ 1 step. It goes unled (gold to pay for it), with (steps + 3) days of rice. The force is calculated, as follows.

**The exact rule** (2026-12-21; Chris: *we should be able to calculate exactly what 40% is, exactly what 2:1 is ... the go/no-go decision is almost deterministic, and the win% is based on the RNG of the map*). The first version (commit `38814ae`) sent a fixed 0.85 × his garrison. `scare.limits` now computes both ends from the ROM's formulas:
- **Most men that still scatter him:** ours × (1 + 0.4·W_us) ≤ his × (1 + 0.4·W_him), W the shares of the 8 compared stats (`$8E5C`, they sum to 100%). Median 1.35 × his garrison, 1.4 × when he leads every stat.
- **Least that scares him:** cavalry over 2 × his commander, dealt as `$91D5` deals him (right in every lab battle). We send `MARGIN` 1.4 × that, and nothing when a cap holds it under `FLOOR` 1.25 ×. By force on open setups: +5% won 89%, +15% 92%, +25% 97%, +40% 98%, the scatter maximum 98% (which leaves a median 9 of 128 men at home, against 37 at +40%).
- **What is left is where his units drop.** On 220 saved strike boards × 24 setups at the maximum force: way open 98%, blocked (14% of setups) 23%; blocked setups were 554 of 627 losses.
- **Placement.** He deploys first, but `Guard` picked the cavalry's cell on terrain alone. Taking the cell with the shortest way round his units cut blocked setups from 14% to 7%.
- **Bully** (Chris: *bully through the blocker and the leader as much as we can to lose as much as we can so it doesn't fall into the enemy*). With no way round, or too few men left to scare him, the cavalry attacks what stands on the shortest path. Blocked setups won 24% against 21%, and after a loss his garrison is 0.96 × what it was, against 1.74 × (the men of a lost attack join the defender, `$E03C`; so does fleeing, which is why there is no call-off). More rice and waiting a day or two first were within noise.
- **A bigger leader doesn't pay.** At a fixed 0.85 it starves the cavalry (22%: 46% won, 33%: 2%); at the scatter maximum 15-22% ties 3%.
- **Heavy enemy splits** (an AI that has reinforced holds 50%+ in his commander, `$960C`) are no longer out by rule: the limits allow up to 66% when he leads every stat and we have the men and gold.
- **Whole games** (bench, against the priced 0.85 rule): strikes won 94% of 482 against 85% at skill 3, 91% of 832 against 79% at skill 4. Skill 3: **+35 of 960 vs the preset (z +2.97)**, +22 vs the 0.85 rule (z +2.08). Skill 4: +11 of 1,920 (z +1.98), the same 35 wins as the 0.85 rule.
- **At skill 4 the one-fief rule only moved the stall.** 538 games won their first scare; 25 unified, and in 470 the lord died of old age.

**After the capture** (2026-12-21; skill-4 boards resumed from a won first scare):
- **The stall** (`stall.py`, 121 games ended by old age): two fiefs for a median 16 years. In 46% of the two-fief war seasons both fiefs pooled lack the men for the cheapest attack; in 44% the men are there but home would drop under its line. The rule switched itself off at two fiefs, which is where they sat.
- **Any number of fiefs** (Chris: *the whole point of the exercise in level 5 is to trade fiefs back and forth as a way to gain army cheaper than normal means ... it should be another tool*). `MAX_FIEFS=0`: skill 3 **530 wins against 484 with the one-fief rule (+46, z +3.97) and 449 for the preset**, and the 449 games both rules won unified 2.2 years sooner; skill 4 **62 against 35 (+27, z +3.52) and 24**. Strikes from two or more fiefs won 89% (skill 3) and 91% (skill 4). `WAIT_MANY` (only when no AI still to act can take home) and `KEEP_LINE` (home keeps `own_need`) did no better on resumed boards (3+ fiefs after 12 years: 26% one-fief, 36% any, 35% waiting, 33% line kept).
- **Home is often lost in the strike's own season, and that is calculable** (`exposed`): AI neighbours that have not acted, aim at home once our men are gone and can commit (`$949A`). 0 of them: home lost 1% of 311; 1: 65%; 2: 82%; 3+: 91%.
- **But waiting for a safe season is a wash** (`WAIT=1`, exposed boards only, same dice): skill 3 255 wins against 251 of 432 (z +0.34); skill 4 after 8 years less town and output (629 against 725, z −2.26), same survival. The captured fief is usually the better one (median town 372 against 51), so losing home is a swap.
- **Null or worse after the capture** (360 boards still holding both, 8 years): marching men back evenly, with or without a hire (3+ fiefs 22% against 21%); filling home first (20%); abandoning home (10-14%).
**The holdout** (seeds 8000-8019, 960 games a skill, the default rule; 48 preset games at each skill replay as stored). **Skill 3: 558 wins (58.1%) against the preset's 499, +59, z 4.20**; 436 shared wins unified 2.8 years sooner. **Skill 4: 31 against 15, +16, z 2.36.** Strikes worked 1,767 of 1,919 (92%) and 874 of 975 (90%). Games lost to invasion 181 against 173 and 390 against 365. Not the curse of tuning on the bench.

**The runner's opening, read from the video** (`tools/video_read.py` on the full run; `scarelab/video_attacks.py`). Kitabata, fief 13, 74 men. 1560: Hire 9, Tax 50, Assign 3/95/2 (gold 48 -> 18), then **sells 60 rice for 102 gold** in the Winter. Then:

| When | War | Sent / garrison | His leader | Cavalry | Our rule, same board | Men there after |
|---|---|---|---|---|---|---|
| Spr 1561 | 13 -> 11 Omi | 36 / 32 | 10 | 34 | 30 | 68 |
| Win 1561 | 11 -> 13 Iseshima | 109 / 88 | 28 | 103 | 83 | 197 |
| Spr 1563 | 17 -> 8 Mikawa | 123 / 145 | 45 | 118 | 123 | 268 |

- Each a 1-step route, the lord gone by day 2, no man lost on either side, and **his whole garrison joins ours**: 36 + 32, 109 + 88, 123 + 145. His leaders held 31-32%. `scare` would strike all three, with no more men than he sent.
- **He lets the source go.** Home fell to Oda (179 men) the season he left it; he retook it from Omi three seasons later with Oda's 88 inside. This is the trade Chris described.
- Between them, Summer 1562, 13 -> 12 Iga (2 steps): 196 against 89, over the scatter limit of 124, a fight to the end; Oda, cornered, was killed, and his other fief (17) came too. One man left behind each time but the first.
- **Ours from the same start** (skill 5, 80 games): no win, one fief in every living game at 1565, a strike in 4 games, the first in 1567. The first gate that fails, over 1,539 one-fief home turns to 1564 (`scarelab/opening.py 5 12 6000:20 4`): route over 1 step 53%, the neighbour lord has nowhere to flee 34%, gold short of the men 9%, too few men 5%. A rice sale would pay for the men in 10 of the 80 games. So 87% is the board, not our play: the run is one lucky setup, played well.

**His whole run** (the log now holds the battle messages; `video_attacks.py`, `video_exits.py`): 41 attacks, 32 won, 9 lost; the lord fled in 19.
- **`$A84D` confirmed on the cartridge, 41 of 41:** all 19 who fled owned a neighbour of the fief attacked. The 17 attacks on a lord who owned none ended in no flight: 11 won by force, 6 lost.
- With a way out, 21 of 24 worked. At 1.7x his men or more, 14 of 14; at 1.5x or less, 7 of 10. The three losses: the way round blocked (Suruga 1568, 90 v 94), **the lord holding 65 of 128 men** (Suruga 1572; 115 cavalry could never scare him, and View does not show the split), a 13-step route (Mino 1575).
- **A cornered lord is the expensive one.** Fall 1578: Hojo's last fief beat 293 against 186, 144 against 118 and 300 against 88 men, the cavalry standing beside him. Then he retook Musashi, had a way out again, and **59 men against 47 took Shinano** for no loss.
- **More men is not a better scare for us** (`odds_big.py`, saved boards, 32 fights each, `Guard`): net men per man of his garrison on 1 step +0.79 by the rule, −0.22 at 2x, −0.27 at 3x; on 2 steps +0.60, +0.28, +0.41. The odds rise (2 steps: 81% to 93%), the bill rises faster.

**Priced by odds, not by steps** (Chris: *scares based on % rather than hard rules*). `odds.py`, 216 games' boards, 32 fights each with today's tactics: 1 step 92 / 91 / 80% at skills 3 / 4 / 5, **2 steps 84 / 81 / 73%** (58% under the first tactics), 3 steps 43 / 36 / 28%, 4-6 steps 20-31%, 7 or more 0. `scare.ODDS=16`: fight each candidate 16 times on a copy of the board and strike where odds x his garrison > (1 - odds) x the men sent. `scare.SELL=1`: sell the rice the march does not need when gold is short.

**His split is hidden, and it carries the gain.** `limits` and `odds` read his unit split; View does not show it. It has two modes: his commander at 30-33%, or 50%+ after `$960C` (1% a turn, kept until the fief changes hands): 4-6% of AI capitals in 1560-62, 32-42% in 1568-75. `scare.BLIND=1` plays on what a player knows: the split seen in our last battle there while the same lord holds the fief, else the usual one with the odds cut by `1 - 0.99^seasons`. (A first blind version with no memory hit the same heavy lords again: 33% worked, 7% after a loss there; 10 wins against 65 and 144 against 315 of 480.) Holdout 8000-8019, 960 games a skill, z against no scare:

| | skill 3 | skill 4 | strikes that worked (3 / 4) |
|---|---|---|---|
| no scare | 499 | 15 | |
| 1 step, split read (`SCARE=1`) | 558 (z +4.34) | 31 (z +2.53) | 92 / 90% |
| odds + sale, split read | **594 (z +6.09)** | **130 (z +9.97)** | 84 / 84% |
| 1 step, split unknown | 514 (z +1.01) | 23 (z +1.30) | 51 / 47% |
| **odds + sale, split unknown** | 483 (z −0.98) | **33 (z +2.92)** | 70 / 70% |

So without the hidden split the scare is worth nothing measurable at skill 3 and about doubles skill 4's few wins. Skill 5: no win in 480 games with any version; a second fief in 64 games with odds + sale (split read) against 25. Skill 2 with odds + sale (split read): 394 against 432 of 480 (z −4.83): there waiting wins 90%.

**As an option, not a rule** (Chris, 2026-12-22: *it works when the conditions are right ... it needs to be treated as an option one takes when the circumstances arise*). Whole-game races average the boards that offer a scare with those that never do. `scarelab/option.py` plays the preset without it, saves the board when the honest rule (odds + sale, split unknown) would first commit, and plays on from there on the same dice, 30 years: `pass`, `once`, or `keep` (this one and every later one). **How often one is offered while we hold one fief: 74 / 68 / 75 / 61% of 72 games at skills 1-4, 22% of 480 at skill 5.** `keep` against `pass` (40 boards x 4 dice a row, 19 boards at skill 3 with 4+, 108 x 8 at skill 5; z by board):

| offered at | won within 30 y | fiefs after 10 y | better / worse, same dice | first strike worked |
|---|---|---|---|---|
| skill 1, 1 fief | 99% -> 78% (z −6.0) | 9.0 -> 9.7 | 57 / 41% | 78% |
| skill 1, 2-3 | 100% -> 99% | 16.3 -> 16.2 | 64 / 31% | 80% |
| skill 2, 1 fief | 96% -> 85% (z −3.3) | 5.1 -> 7.2 (z +5.2) | 67 / 31% | 89% |
| skill 2, 2-3 | 99% -> 99% | 12.2 -> 13.4 (z +3.2) | 61 / 32% | 74% |
| **skill 3, 1 fief** | **19% -> 39% (z +4.1)** | 2.1 -> 3.3 (z +4.9) | 52 / 32% | 73% |
| skill 3, 2-3 | 58% -> 61% (z +0.7) | 5.4 -> 6.1 (z +1.8) | 51 / 46% | 60% |
| skill 3, 4+ | 87% -> 84% (z −0.5) | 10.1 -> 10.4 | 59 / 39% | 44% |
| skill 4, 1 fief | 0% -> 2% (z +1.8) | 1.0 -> 1.6 (z +2.6) | 39 / 33% | 63% |
| skill 5, 1 fief | 0 -> 0 | 0.5 -> 0.7 (z +6.5) | 32 / 19% | 69% |

- **It works at every skill**, 1 and 2 included; what changes is what a failure costs. At one fief a failed first strike leaves 43-44% wins at skills 1-2, where passing wins 96-99%. At two or three fiefs, skills 1-2, a failure costs nothing measurable (97-100% still won) and the games both ways won unify 0.7 (z +4.5) and 1.3 (z +3.2) years sooner; at skill 3 it still costs (44% won after a failure, 58% passing). So `FROM_SKILL` was standing in for a question about the board: can we lose this and still be in the game?
- **It is a chain, not a move.** `once` is within noise at skill 3 (19% -> 22%); `keep` doubles it. Skill 5: three fiefs or more ever held, 0% -> 9% of games.
- **Nothing seen on the board split good offers from bad ones reliably** (odds, steps, year, force share, exposure of home, prize: halves, `once`, ~20 boards each; many cuts, so single z's of 2 mean little). The hidden one does: against a heavy commander 4-19% worked, against 75-92%.
- Not covered: only the first offer in each band is tested, 4+ fiefs was not offered at skills 4-5, and `keep` was not raced as a whole-game rule by fiefs held.

**Priced by EV** (Chris, 2026-12-22: *if the player risks a trade and loses, has he really lost anything? ... this is an ev based play*). `scare.EV=1` (with `ODDS=16 BLIND=1 SELL=1 FROM_SKILL=1`; off by default), `scare_ev.py`. Each candidate is fought on copies of the board, and the boards those fights leave are valued against the board as it stands; it strikes if they are worth more. A second candidate sends the most men that still scatter him (the trade). No rule mentions skill or fiefs held.
- **worth = P(win) + 0.25 x our share of the map's men ten years on.** Ridge logistic per skill on 12 things a player can read (`scare_ev.NAMES`: fiefs, men, harvest share and lord's age as in #156, exposure...), `scare_worth.json`. On held-out games it is calibrated: skill 3 said 15 / 40 / 59 / 83 / 98% by fifths, 16 / 40 / 52 / 82 / 98% came. At skill 5 P(win) is 0 everywhere, so the army term decides alone. The 0.25 is a judgment, not fitted.
- **Three rounds, each judged on new boards.** Trained on coin-flip scares: skill 2 from one fief fell 96% -> 83%. Trained on its own games: skill 1 from one fief 99% -> 91%. The cause: passing was priced as *pass now, gamble later*. `FLOOR=1`: passing is worth at least what never gambling is worth (a second fit, on games without the scare).

The final test (offers at seeds 9200+, unused before; 4 dice, same dice both ways, 30 years, z by board):

| offered at | boards | took it at once | won, pass -> EV | same without the floor | men's share of the map at 10 y |
|---|---|---|---|---|---|
| skill 1, 1 fief | 40 | 18% | 100% -> 99% (z −1.4) | 94% | 61 -> 65% (z +2.8) |
| skill 1, 2-3 | 40 | 35% | 100% -> 100% | 100% | 97 -> 98% |
| skill 2, 1 fief | 40 | 15% | 97% -> 96% (z −0.6) | 89% | 43 -> 48% (z +4.0) |
| skill 2, 2-3 | 40 | 65% | 100% -> 98% (z −1.8) | 99% | 78 -> 84% (z +2.5) |
| **skill 3, 1 fief** | 40 | 35% | **27% -> 54% (z +5.8)** | 54% | 22 -> 26% (z +3.7) |
| skill 3, 2-3 | 33 | 79% | 67% -> 73% (z +1.1) | 77% | 41 -> 50% (z +4.7) |
| **skill 4, 1 fief** | 37 | 100% | **0% -> 5.4% (z +2.7)** | 5.4% | 9.7 -> 15.0% (z +3.9) |
| skill 5, 1 fief | 50 | 90% | 0 -> 0 | 0 | 2.5 -> 5.2% (z +4.5) |

Alive after 20 years, pass -> EV: skill 3 from one fief 96 -> 90%, skill 4 87 -> 62%, skill 5 24 -> 33% (z +1.6). At skill 4 it buys its wins with games lost early. Not tested: the final version at 4+ fiefs, whole games, a win at skill 5.

**Where the map allows it, and what it costs** (Chris, 2026-12-22: *I need to know when the map even allows the possibility ... another MIRR ... now the math is reach that point or reach a full invasion*). `scare_map.py` puts every pair (ours, enemy neighbour) to the conditions in order: a lord in his capital, a fief of his to flee to, the way in, a size that scares but doesn't huddle, our men, our gold. The viewer draws it (`replay --pricing`); `scarelab/funnel.py` counts it, on the preset played without the scare.
- **How far the best pair gets while we hold one fief** (48 games a skill, share of seasons to 1590): nowhere to flee 42 / 46 / 48 / 43 / 56% at skills 1-5, only men or gold short 28 / 25 / 22 / 21 / 32%, open 22 / 22 / 22 / 27 / 4%. At 2-3 fiefs, open in 50-59% of seasons (skills 1-4). The huddle test is almost never what stops it (0-3%).
- **The skill is not in the huddle test.** `$8EF5` compares men and the 8 stats; `$9CF4`'s skill cut is only in the melee. Median window 0.7 to 1.2-1.3 x his garrison at every skill; an invasion takes 2.0 / 2.4 / 2.9 / 3.6 / 5.0 x. So the scare's edge grows with the skill.
- **Send the most that still scatters him, not 1.4 x the least.** View hides his split, and a heavy commander (45%+ of the army: 5% of them in 1560-64, 37% in 1570-74, 52% in 1580-90) can't be scared by the small force. The top of the window covers most of them: against an assumed heavy split 0% -> 63% (skill 3, 1 step), against the usual one 89% -> 90%. **Checked against the real splits** (fresh seeds 9400-9402, open pairs where both sizes were on offer, 16 fights each):

| | n | small force: said / came | top of the window: said / came | men won or lost a try, x his garrison |
|---|---|---|---|---|
| skill 2, 1 step | 121 | 54 / 51% | 86 / 84% | +0.01 -> +0.57 |
| skill 2, 2-3 steps | 92 | 41 / 39% | 62 / 66% | −0.21 -> +0.25 |
| skill 3, 1 step | 130 | 42 / 41% | 79 / 77% | −0.24 -> +0.38 |
| skill 3, 2-3 steps | 107 | 31 / 30% | 59 / 56% | −0.43 -> +0.08 |
| skill 4, 1 step | 22 | 45 / 28% | 78 / 77% | −0.52 -> +0.51 |
| skill 4, 2-3 steps | 23 | 36 / 36% | 61 / 64% | −0.32 -> +0.23 |

- This corrects *more men is not a better scare* above: that was read off his split, and past the window. An invasion that wins loses 1.1-1.9 x his garrison in men.
- **As a MIRR** (`expand.attack_mirr` with the scare's own men, odds and survivors): 1-step pairs, better size, median a season against the invasion's: 35 / 23%, 29 / 12%, 27 / 5%, 28 / −5% at skills 1-4; better than the invasion in 84-94% of pairs, over the home rate in 82-94%. It prices a lost battle's risk to home as an invasion's, so an emptied home is priced too kindly (`exposed` is shown beside it).
- Skill 5 gave one priced open pair on a 1-step route.

**The scare as a MIRR attack, raced** (Chris, 2026-12-22: *Build and race it*). `scare.MIRR=12 LONE=1 ODDS=16 BLIND=1 SELL=1 FROM_SKILL=1`, the module defaults since the race. On a fief's turn `scare_map` prices its scares at both sizes; the best is taken when its MIRR beats every invasion from there and the home rate. Home is lost as often as the logs say with that many AI neighbours still to act (`scare_map.HOME`), and from an only fief a lost battle also costs P(win) x the board's harvest annuity.
- **Found on seeds 9800-9809** (240 games a skill, wins at skills 1 / 2 / 3 / 4): no scare 223 / 206 / 104 / 1; `EV` 224 / 201 / 110 / 21; MIRR alone 203 / 190 / 129 / 27; MIRR and `SAVE=4` (hire toward it, hold its gold) 203 / 189 / 130 / 14. MIRR's losses at skills 1-2 all followed scares from one fief (skill 1: 153 won without, 135 with; from two or more, 67 and 67). A rate of return does not see that a loss there ends the game.
- **`LONE=1`:** from an only fief a size must also be worth more than passing by `scare_ev`. 223 / 205 / 134 / 29. `SAVE` did not pay and stays off.
- **Confirmed on seeds 10000+**, unused before (2 dice, 12 starts, z by board; the preset reads the hidden split, the MIRR rule does not):

| | games | no scare | one-step rule (the preset then) | MIRR + `LONE` | against no scare | unified sooner, games both won |
|---|---|---|---|---|---|---|
| skill 1 | 240 | 226 | same as none | 224 | −2 (z −1.4) | 0.7 y (z 4.5) |
| skill 2 | 240 | 217 | same as none | 215 | −2 (z −0.8) | 1.9 y (z 7.3) |
| **skill 3** | 480 | 255 | 280 | **311** | **+56 (z +5.5)**; preset +31 (z +3.2) | 4.9 y (z 9.5) |
| **skill 4** | 480 | 5 | 19 | **53** | **+48 (z +6.9)**; preset +34 (z +4.8) | |
| skill 5 | 240 | 0 | not run | 0 | 0 | |

- It lives more dangerously: games lost to a later invasion go 26 -> 46 of 480 at skill 3 and 105 -> 146 at skill 4; old age falls 144 -> 64 and 287 -> 190.
- Skill 5: three fiefs or more in 9 of 240 games against 3; no win.

**Two games stepped through** (Chris, 2026-12-22, dice 0, skill 3, played without the scare): Echizen 9300 (*plenty of opportunity to try to expand earlier*) had a scare open that beat the home rate every year from 1563 to 1571 and every year from 1578 to 1602; it held 92 men to 1568, then about 3,000 men in three or four fiefs against invasion lines of 1,300-1,800 for one. Iseshima 9302 had one every year from 1571 to 1579; from 1580 to 1586 nearly every lord had nowhere to flee, and gold went from 5,400 to 15,000 on 5-11 fiefs: the idle treasuries again, which the scare does not touch.

| wins (dice 0-7; year at dice 0) | no scare | one-step rule | MIRR |
|---|---|---|---|
| Echizen 9300 | 4 of 8 (old age 1604) | 4 (1575) | 4 (1579) |
| Iseshima 9302 | 3 of 8 (1593) | 3 (1584) | 7 (1587) |

**Promoted, 2026-12-22: the MIRR rule** (Chris: *Swap it in*), at every skill. Checked against the confirmation race's rows (wins, ends, yearly rows and scare log): the bare preset reproduces the MIRR arm 70 of 70 (14 a skill), `@expand.SCARE=0` the no-scare arm 15 of 15, and the old values the one-step arm 20 of 20. Rows raced under the one-step rule need `@scare.MIRR=0 @scare.LONE=0 @scare.ODDS=0 @scare.BLIND=0 @scare.SELL=0 @scare.FROM_SKILL=3`; labs written for it call `scare.one_step()` (32 of 32 rows).

**Promoted first, 2026-12-21:** `SCARE = True` (module default), one-step rule. Checked on seeds 8000-8001, 2 dice, 48 games a skill: skills 1 and 2 are the same games with it on or off (`FROM_SKILL = 3`); at 3 and 4 the default reproduces the holdout's scare rows and `SCARE=0` the old preset's, 48 of 48 each. **The one-step rule at skills 3 and up: skill 3, 530 of 960 (55.2%), holdout 558 of 960 (58.1%); skill 4, 62 of 1,920 (3.2%), holdout 31 of 960 (3.2%).** Skills 1-2 are unchanged. Skill 5 is not measured beyond Kitabata's 80 games (0 wins with or without). Replays of older rows at skill 3 and up need `@expand.SCARE=0`.

**Open:** the stall the scare cannot touch (#162). Skill 5, still without a win. Routes of 4 steps and more.

**Races** (bench seeds 6000-6019, plus 7000-7019 at skill 4; holdout 8000-8019 at skills 3-4; skill 2 bench only; 12 fiefs, 4 dice; each cell is the change in wins vs #160):

| | skill 2 | skill 3 | skill 4 |
|---|---|---|---|
| 2-step gate, free Assign | **−87 of 960 (z −7.42)** | +14 of 960 (z +0.83) | +20 of 2,880 (z +2.19) |
| 1-step gate, free Assign | — | **+67 of 1,920 (z +4.04)**, unified −1.29 y | **+22 of 2,880 (z +2.50)** |
| 1-step, honest Assign, any season | — | +6 of 1,920 (z +0.35), unified −1.13 y (z −5.5) | +12 of 2,880 (z +1.67) |
| 1-step, honest, priced Assign, 0.85 (`38814ae`) | — | +13 of 960 (z +1.16); bench only | +11 of 1,920 (z +1.81); bench 6000/7000 only, where free Assign was +12 |
| 1-step, honest, priced, exact force, one fief only (`MAX_FIEFS=1`) | — | **+35 of 960 (z +2.97)**; bench only | +11 of 1,920 (z +1.98); bench 6000/7000 only |
| the same at any number of fiefs (`SCARE=1`) | — | **+81 of 960 (z +5.24)**; bench only | **+38 of 1,920 (z +4.54)**; bench 6000/7000 only |

- **Why not skill 2.** The strike's first-attempt success is the same at every skill (77% at 2, 78-82% at 4), and a reach measure (the preset's cheapest attack / our men) spreads the two skills alike. What differs is the alternative. At skill 2 the preset's slow build wins 96% of the boards where the strike fires: a success adds nothing (495 vs 501 wins), and a failure leaves ~29 men at home against an 87 line (53 vs 134 wins). At skill 4 the alternative is a stall. Hence `FROM_SKILL = 3`.
- **Why 1 step.** At skill 4 the whole gain was on 1-step routes (+9 of 227 boards). 2-step first strikes failed one in three.
- **The free Assign.** The scratchpad race Assigned and attacked in the same turn and put the old split back after: two commands, and a free reshape. The port reproduces that race game for game (`@scare.FREE_ASSIGN=1`, in commit `38814ae` and since removed: 192 of 192 rows identical). Played honestly, the Assign spends a season, the strike comes in a later War season, and the split stays 3/95/2. That keeps the speed at skill 3 but not the wins (invaded after year 1: 135 preset, 184 free, 211 honest).
- **Price the Assign** (Chris: *assign shouldn't do much unless the gold needed to assign is preventing the player from going in with a full force a turn later; this should have been part of the pricing and not a variable*). War carries gold = men, so the 30-gold fee can cap the next full attack. The first gate only checked that the scare's own men were still covered.
  - **How often it binds** (skill 3 bench, any-season rule): 179 of 451 Assigns left gold < men, and in 97 the fee alone caused it, 67 of those in Fall.
  - **`ASSIGN_PRICE=1`, the default:** +13 against +5 unpriced at skill 3 (the 8 games between them are z 1.05, noise by themselves). The price is there because the rule is right, not because the race proved it.
  - **Tried and removed: a season rule.** "Never Assign in Fall" was the best of five variants (+19 at skill 3, +12 at skill 4) and was first written up here as "the cost is the season". It isn't separable from the price (6 games at skill 3, z 0.58; 1 at skill 4, z 0.16) or, at skill 3, from no rule at all (14 games, z 1.49). The priced rule makes most of its Assigns in Fall (298 of 395; 475 of 622 at skill 4) and does as well. Summer-only (+12, +5) was removed too.
  - **`RESTORE=1`** (re-Assign home's old split after a strike) changed nothing: 223 restores, +2.
- **Commands** (from `tools/`; the labs are in `tools/na1sim/scarelab/`, its README lists them; the race files are in `traces/scare/`, untracked):

  ```
  py -3.14 -m na1sim.scare --routes
  py -3.14 -m na1sim.dicerace ../traces/scare/m4a.jsonl --arm M="--recover 1 @expand.HIRE_EMPTY=1 --skill 4 @expand.SCARE=1" --seeds 6000:20 --dice 4
  cd ../traces/scare && py -3.14 ../../tools/na1sim/scarelab/tune.py tune1.json BULLY=0 base   # the battle lab
  ```

### #160 — The engine question, steps 1-2: a shallow on-policy read ranks the one-fief strike like the full game, but the strike is a small lever; the time is the eleven years before it (Chris, 2026-12-16)

**Outcome (2026-12-19): `AIM_KEEP_TO=5` and `GATE_SCOPE_FROM=5` promoted; the preset is now #160** (see *The promotion race* below). **The `engine` branch was merged into `main` and dropped** (2026-12-19; Chris: *the branch was meant for a new type of engine and we are still basically modifying the old one*): its commits, every hash cited here included, are in `main`'s history.

**Skill 4** (2026-12-20; `7e90151`; Chris: *our odds tables are tuned for skills 1-3*). The battle lab gained skill 4 first: `keep_q.json` (8 ratios, 210 battles each) and `waves_q.json` (`heavy+dump`, 8 cells). Checks: the skill-3 rerun reproduces the stored keep table (5 of 5 ratios) and the converter reproduces the stored skill-3 wave cells (8 of 8). At skill 4 a single wave wins 0% at 2.0×, 6% at 2.5×, 62% at 3.0×, 100% from 3.5×, and keeps 0.20 at 3.0× (0.42 at skill 3); two waves never beat one. Left estimated: `GATE_ODDS_F[4]` = 0.70 (on the trend 0.78, 0.76, 0.73) and `SWITCH_DRIFT_SK` (skill 3 only; falls back to `SWITCH_DRIFT_T`). The race (`s4_160.jsonl`, seeds 6000-6019 and 7000-7019, 12 fiefs, 4 dice; #160 against #151): **#160 won 24 of 1,920 (1.3%), #151 18 (0.9%)**, +6 (z +0.87); the 2 games both won unified 2.5 years sooner. Skill 4 is a different game: **1,068 of 1,920 lords never take a second fief** (352 at skill 3), and old age ends 1,072 games (median end year 33). Peak holdings: 1 fief 1,068, 2-4 535, 5-8 202, 9-12 71, 13+ 44. Wins come from five starts only (5, 7, 10, 12, 16). The bottleneck at skill 4 is the first conquest, where a 3× army is needed to win at all; the rules tuned at skills 2-3 neither help nor hurt there.
- **Commands** (from `tools/`). The battle lab, skill 3 run beside 4 as the reproduction check; the skill-4 rows were merged into the two tables under key `"4"`, the existing skills asserted unchanged:

  ```
  py -3.14 -m na1sim.skill_lab --skills 3,4 --seeds 30 --first 5000 --ratios 2,2.5,3,3.5,4,5,6,8 --quantiles --out keep34.json
  py -3.14 -m na1sim.skill_lab --skills 3,4 --seeds 30 --first 5000 --dump 1 --waves 0.5+1.5,0.75+1.5,1.0+1.0,1.0+1.5,1.0+2.0,1.5+1.0,1.5+1.5,1.8+1.8 --out waves34_raw.json
  ```

  The race (`traces/refill/s4race.sh`; #151 is #160 with both promoted flags at 0), then the report:

  ```
  for seeds in 6000:20 7000:20; do
    py -3.14 -m na1sim.dicerace ../traces/refill/s4_160.jsonl \
      --arm AG="--recover 1 @expand.HIRE_EMPTY=1 --skill 4" \
      --arm HE="--recover 1 @expand.HIRE_EMPTY=1 --skill 4 @expand.AIM_KEEP_TO=0 @expand.GATE_SCOPE_FROM=0" \
      --seeds $seeds --dice 4 --workers 12
  done
  py -3.14 -m na1sim.dicerace ../traces/refill/s4_160.jsonl --report --vs HE
  ```

Chris, after #159: *it seems we are finding real issues, but the solutions are not working.* He asked for a sandbox to try a chess-engine approach (search with one evaluation; vault: *The Phase-Agnostic Engine*) and to let two steps decide whether to go that way.
- **The sandbox:** the `engine` branch.
- **The split:** a second session ("Chess engine lessons for NA1") owns the design and the vault page. This one owns the code and the measurements.
- **The design** (that session): keep the rules and the measured data, the data tagged by the player that produced it. Demote the policy layer to candidate moves. Let a search own one decision first, the step from one fief to two.

**Step 1: the evaluation on #159's split games** (`traces/refill/eval158.py`). 1,577 games where HP and HE play identically until one decision.
- **Coverage:** 1,418 of the splits are at one fief, so the set cannot test a taper across stages.
- **V = P(win | age, harvest share)**, read 1-4 years after the split:
  - It reads no difference (±0.002), and the wins agree (−2 of 1,418).
  - It cannot see the +1.32-season delay (se 0.32) to the 2nd fief kept.
  - Per game it picks the eventual winner 54-62% of the time.
- **A time eval** (linear years to two fiefs from the yearly row, fit on h156's HE rows; R² 0.58):
  - It tracks the per-game gaps (corr 0.31-0.45).
  - It gets the mean's sign wrong: −0.06 to +0.02 years against +0.33 that came. It learned from HE's play that gold and men in hand mean a conquest soon; in HP's branches the veto kept them from converting.
- **So:** an evaluation is only valid for the policy that continues the game.

**Speed** (`engine` `bf0732b`). One fresh game took 37-44 s:
- 60% was `strike.plan`, our tactical deployment search (4 million matchings over about 9 defended battles);
- 37% was the strategic planner.

`strike.Geometry.engagers` now skips units that neighbour no open step cell and matches on bitmasks.
- **Same results:** 3,217,280 real calls against main's code differed in 0, and 120 of h156's games reproduce their rows.
- **Faster:** one fresh game 44 → 26 s. A race worker's 12 games back to back went 217 → 173 s (−20%), since the plan cache is kept across a worker's games.

**Step 2: every one-fief strike, branched** (`tools/na1sim/sitefork.py` on `engine`; data `traces/refill/sf160.jsonl`, analysis `sf160.py`).
- **Sites:** 48 fresh boards (seeds 8000-8003, rulefork's quieted dice). Every turn on which the current player attacked while holding one fief at the turn's start: 41 sites, chosen before any outcome.
- **Arms at the site:** strike; wait one season (the attack declined; 0 leaks); line (HOLD_PRICE until the next attack).
- **Then** the current player plays every branch, over 6 dice streams. The site turn itself is reseeded per stream, so the strike's own battle varies.
- **Deep result:** seasons to the 2nd fief kept, and the win.

| against strike | sites | seasons to the 2nd fief kept | arm faster / slower | wins |
|---|---|---|---|---|
| wait one season | 41 | **+2.24** (se 0.70) | 4 / 37 | +0.004 |
| line (HOLD_PRICE vetoed at 13 of 41) | 13 | +0.09 (se 1.92) | 4 / 9 | −0.038 |

- **Striking is right at about nine sites in ten.** Most waits cost the season waited plus the gap to the next strike season (+1 to +3). The four sites where waiting won are large and uncertain: −13.7 ± 9.2, −10.5 ± 4.7, −7.5 ± 9.6, −2.3 ± 4.1 seasons. They are risky strikes where waiting avoided a retake. All 246 site battles were won, so the waste at one fief is retakes, not lost battles.
- **HOLD_PRICE's veto has signal and too many false alarms.** Its three big wins are three of the four sites where waiting won, and its other nine cost +3 to +8 seasons each. That is #159 again, now on sites chosen without its estimate.
- **The shallow read agrees with the deep result:**

| shallow read, 1-2 years after the site | wait vs strike: ranks as the deep result does | corr with deep | line vs strike |
|---|---|---|---|
| time eval, +1 year | 16 of 21 sites that differ (0.76); all 4 wait-better sites flagged | +0.64 | 8 of 11 (+0.72) |
| time eval, +2 years | 11 of 14 (0.79) | +0.50 | 6 of 7 (+0.80) |
| V(age, share), +1 year | 31 of 40 (0.78) | −0.52 (the expected sign) | 10 of 13 |
| fiefs held, +2 years | 25 of 33 (0.76) | −0.46 | 6 of 10 |

  The per-site truth over 6 streams is itself noisy for the risky sites, which caps the agreement that can be measured.
- **Reinforce** (strike, then Move into the prize the next season) **is infeasible at one fief.** The striker has at most 49 men over its own line the season after (usually none), and the prize met its hold line in 6 of 11 test sites. Chris added that a reinforcement that matters happens in the same season, with the striker acting before the reinforcing fief and that fief before any enemy. `COORD` (#76) and `REFILL` (#131) were rule versions; both are off. A search deciding inside the season would see the actual turn order.

**What the two steps say.**
1. **Search on short rollouts is viable for this kind of decision.** On-policy, a 1-year read ranks the strike against the wait as the full game does at about three sites in four, and it finds the rare sites where waiting is better.
2. **The decision itself is a small lever.** The current player already strikes right at about 90% of sites. A perfect strike/wait choice gains about 0.8 seasons a site, at 0.85 sites a board.
3. **The time is before the first strike:** a median 44 seasons (11 years; quartiles 39 / 48.5) from the start to the first one-fief strike on these boards. That is the build-up, the boom-to-army switch (Chris: the gradual versus hard switch to men). Its effects show over years, so a search there needs longer rollouts or an evaluation that reads the build-up.

**Cost:** 598 full-game branches plus 48 probes, about 35 minutes on 12 workers.

**Later candidates:**
- **HOLD_PRICE's veto gated on a 1-year read.** The read flagged all four wait-better sites; the veto caught three of them with nine false alarms.
- **Same-season reinforcement**, for a search that sees the season's turn order.

**Step 3.1: the eleven years taken apart** (`traces/refill/cen160.py`, on #152's `wait.classify`; 1,920 cached replays of the #151 preset, 1,578 first attacks, 49.5 seasons on average).
- **By the campaign's own mode** (the striker's latest plan: boom for its k years, then army): boom 32.6 seasons a gap, army 14.5, no plan yet 2.4.
- **Boom** is mostly "short, no gold" (48% of all the gap's seasons).
- **The army build** splits into:
  - no gold for the rest: 5.3 seasons;
  - over a treasury: 4.7;
  - had the gold, did something else: 1.9;
  - ready but waiting: 1.3.
- **The build is paid in Fall installments.** Every harvest closes with `cap_fief_stats` ($D836), which clamps gold and rice to the header. So gold over the header is lost, a line costing more than a treasury must be bought across several Falls, and early hires are forced by the cap rather than chosen. The design session's cheap-year rule (hire ahead when the year's roll is low; the roll is i.i.d. uniform 0-3.5 gold a man, `$9214`) applies only to gold that would not overflow at the next Fall.
- **Plans rarely recede now** (#135's fault): army → boom 0.10 times a gap.
- **The target drifts:** 2.53 planned targets a gap, and the strike hit the plan's last target in only 55% of gaps.
- **The target runs away moderately:** the line to the struck target grew 438 → 539 (median +75) while the striker's men grew 68 → 532; the growth is a median 18% of the men added.
- **So the lever looked like the boom's length, the switch timing.** Step 3.2 tested it.

**Step 3.2: the switch, forked as a commitment** (`tools/na1sim/switchfork.py` on `engine` `8388eca`; data `traces/refill/sw160.jsonl`, analysis `sw160.py`; Chris's go-ahead, 6 dice).
- **The setup.** The current player's campaign already switches at #135's formula k* (`switch_plan` → `_switch_curve`, the soonest strike), re-planned every Fall. So the arms bracket the player's own switch instead of forking at 1560.
  - The probe plays each board's game (48 boards, seeds 8000-8003, quieted dice) for the start fief's first army plan: the switch season S and the target T it builds for.
  - 10 boards never form an army plan and are skipped.
  - The fork is the Fall two years before S.
- **The arms, until our first strike** (then the current player, 6 streams each):
  - sw−2 / sw−1 / sw0 / sw+1: army from S's year + d, with the target pinned to T (`best_attack` limited to T);
  - commit: the first plan made from the fork, frozen;
  - base: free.
- **Pin release.** A pin is released when T stops being a target or its line passes the header (about 10% of pinned branches, mostly the line). T changing hands among the AI is logged, not released: releasing on it cost 18 of 40 pinned branches their pin in the smoke run.

| 38 boards, paired | seasons from the fork to the 2nd fief kept | boards faster / slower | wins |
|---|---|---|---|
| sw−2 vs sw0 (timing alone) | +1.42 (se 1.48; quartiles −5.7 / +0.9 / +6.3) | 17 / 21 | −0.026 (se 0.033) |
| sw−1 vs sw0 | +0.75 (se 1.20) | 14 / 24 | −0.039 (se 0.037) |
| sw+1 vs sw0 | −0.08 (se 1.52) | 18 / 20 | +0.013 (se 0.031) |
| **sw0 vs base (the pin's own cost)** | **+14.90** (se 1.66; quartiles +6.7 / +14.2 / +22.2) | **1 / 37** | **−0.088** (se 0.031) |
| **commit vs base (commitment)** | **+13.85** (se 1.24; quartiles +8.5 / +12.7 / +19.0) | **0 / 38** | **−0.101** (se 0.033) |

- **Timing is flat.** Within two years either side of the player's own switch, the switch year does not measurably change the time to the 2nd fief, or the win. Effects over about three seasons are ruled out. Boards scatter both ways by up to 15-20 seasons, which is the dice after the fork, not the timing.
- **The target's freedom is worth about 15 seasons and 9 points of win.** Pinned to the target the player planned at its switch, or frozen to the plan made at the fork, the player is 14-15 seasons slower on 37-38 of 38 boards. What #160's step 3.1 read as a plan fault (2.53 targets a gap; the strike hit the plan's last target in 55%) is the player's opportunism, and it is its biggest asset at this stage.
- **Part of why: AI trades soften targets.** The pinned target changed hands among the AI 650 times. Its line after the trade was lower in 368 and higher in 270 (median −18; quartiles −106 / −18 / +42). A free player strikes whatever the AI has just weakened.
- **The engine reading.** It is the chess engine's fourth idea measured: the plan orders moves and never commits the engine. Re-planning each season is worth years; committing to a plan, however calculated, costs them.
- **The exchange rate holds** (the design session's check). #142's +2.54 win points a year predicts 9.5 points for 14.9 seasons; 8.8 came. For commit's 13.85 seasons it predicts 8.8; 10.1 came. That is a different lever at the same rate in seasons, which supports seasons as the currency.
- **It is not mainly chasing a target that hardens** (`split160.py`). Pinned branches against their board's free-player mean:

  | what happened to the pinned target | branches | seasons |
  |---|---|---|
  | never changed hands | 608 | +10.5 (se 0.7) |
  | changed hands, line ended lower | 219 | +15.2 (se 1.5) |
  | changed hands, line ended higher | 180 | +14.6 (se 1.5) |
  | released because the line passed the header | 113 | +40.9 (se 1.3) |

  Chasing a target until it is out of reach is about 4 of the 15 seasons. The rest is lost even when the pinned target never changed hands or got softer.
- **The separating arm** (plan0: sw0's plan pinned, `best_attack` free; 228 branches):

  | 38 boards, paired | seasons to the 2nd fief kept | boards faster / slower | wins |
  |---|---|---|---|
  | plan0 vs base (the planned target alone) | −0.09 (se 0.68) | 15 / 20 | +0.026 (se 0.035) |
  | sw0 vs plan0 (the strike's pin alone) | **+14.99** (se 1.55) | **0 / 38** | **−0.114** (se 0.033) |

  **The campaign's planned target does not matter. All 15 seasons are the strike's freedom.** With only the plan pinned, the first strike went to a target other than the plan's in 149 of 228 branches. The campaign's plan sizes the build: how many men to hire, against a line. The strike takes whatever passes `score` first.
- **Where that leaves the stage from one fief to two.** Within the ranges tested, the player's decisions there are near their best:
  - the switch year: flat within two years;
  - the plan's target: irrelevant;
  - strike or wait once a strike passes `score`: striking is right at nine sites in ten (step 2).

  What has not been tested is the mirror of step 2: a strike **earlier** than the player accepts, at the seasons where `score` declines every target. A search could gain there, or the eleven years are set by the economy and what the board offers.

**The rules-and-search question** (the design session's page, *Rules Are Cached Search*: do the current player's misses sit where constraints reach past one fief?). `tag160.py` tagged #160's 41 one-fief sites at the strike turn. The four where waiting won did not have more fronts or more third parties: 3.25 fronts against 4.03, and 2.25 third parties beside the prize against 2.81. They had a stronger one. In three of the four, exactly one third clan bordered the prize, holding 0.71-1.08 of the men we sent, against 0.52 at the other sites. So the misses are non-local but concentrated: a single strong collector beside the prize. Four sites; an anecdote.

**Step 2 mirrored: a strike earlier than the player's checks accept** (`tools/na1sim/earlyfork.py` on `engine` `6ea6f83`; data `traces/refill/ef160.jsonl`, analysis `ef160.py`; Chris's choice: the hold and safety classes, 6 dice).
- **Sites, chosen before outcomes:** per board and class, the first War season at one fief where `best_attack` finds nothing but a move wins the battle forecast.
- **The classes,** by what `_score`'s checks say after the forecast:
  - hold: the prize is past the tolerance;
  - safety: the source or capital is left unsafe, or the rice shield is short;
  - both: the smoke run's 8 of 9 such strikes ended in invasion; not run.
- **What was struck:** the class's strongest move on the cheapest target, played as `best_attack` plays it, then the current player.
- **Checks:** 48 boards, 51 sites (hold 12, safety 39), 612 branches. Every strike arm played its move, and no base arm struck at its site.

| class | sites | strike − base: seasons to the 2nd fief kept | wins | invaded: base → strike |
|---|---|---|---|---|
| safety | 39 | **+42.8** (se 3.6), slower at 37 | **−0.496** (se 0.052) | **0.026 → 0.786** |
| hold | 12 | +1.1 (se 3.6), faster at 4, slower at 8 | −0.014 (se 0.080) | 0.028 → 0.042 |

- **Past the home's safety, striking is ruin.** 184 of 234 strike branches ended in invasion, and the win rate fell from 0.61 to 0.12. That is the design session's prediction measured: where ruin scores zero, expectimax turns minimax-like, and the rule's hard veto is right.
- **Past the hold check alone, striking is neutral on average.** The hold check sits near break-even. The state the prize is left in after the win separates the strikes, the test of Chris's rule (take a fief only if it ends SAFE or HUNTABLE, never COMING):

  | the prize after a won strike | branches | seasons vs the site's base |
  |---|---|---|
  | COMING | 48 | +7.3 |
  | HUNTABLE | 18 | **−13.8** |
  | SAFE | 6 | −4.3 |

  The strongest neighbour's share after the win (the AI's pick line reads X/(X+L) > 47) agrees: under 60% −7.1 seasons; 60-69% +9.5; 70% and up +8.6.
  The state after the win depends on the battle's survivors, so this is read after the fact. The forecast already put every one of these prizes past the tolerance, and the luckier battles left them HUNTABLE or SAFE. Twelve sites at one fief.
- **The third-party ratio does not repeat** step 2's anecdote: sites with a strong third clan beside the prize (≥ 0.7 of the men sent) were −3.8 seasons, the rest +5.9; six sites each.

**The stage from one fief to two, in every direction tested:**
- the switch year is flat;
- the plan's target is irrelevant;
- once a strike passes the checks, striking is right at nine sites in ten;
- a strike past the safety check is ruin, and past the hold check it is neutral.

The current player's decisions there are near their best. The eleven years are set by the economy and what the board offers, not by its choices.

**Chris's rule, decided before the dice** (`tools/na1sim/holdfork.py` on `engine` `1716866`; data `traces/refill/hf160.jsonl`, analysis `hf160.py`; Chris: *let's go down that route*). The rule: take a fief only if it is left SAFE or HUNTABLE, never COMING.
- **Where it differs from the current player.** Under aim 4 a HUNTABLE prize already grades as SAFE in `score`'s hold check, so the current player already takes SAFE and HUNTABLE prizes. The rule differs only where RISK 3's `risk_ok` passes a prize the forecast leaves COMING (its MIRR beats r).
- **Sites, chosen before outcomes:** per board and stage band, the first turn at 2+ fiefs on which the current player strikes with `best_attack`'s own move (target and men matched) and the forecast leaves the prize COMING. All were RISK passes.
- **Arms:** strike (the current player) against veto (that one strike declined; the player decides again next season). Then the current player, over 6 streams.
- **Checks:** 48 boards, 45 sites, 540 branches. No veto arm struck at its site, and every strike arm struck.

| fiefs held | sites | strike − veto: seasons to h+1 kept | to h+2 kept | wins |
|---|---|---|---|---|
| 2-4 | 10 | +1.8 (se 1.3) | **+4.7** (se 2.4); striking worse at 7 of 10 | **−0.033** (se 0.021) |
| 5-8 | 11 | −4.2 (se 2.3) | **−5.6** (se 2.2); better at 10 of 11 | −0.030 (se 0.067) |
| 9+ | 24 | −1.0 (se 1.2) | **−5.5** (se 2.8); better at 14, worse at 8 | **+0.028** (se 0.013) |
| all | 45 | −1.1 (se 1.0) | −3.3 (se 1.8) | 0.000 (se 0.019) |

- **The rule's verdict flips with the stage.**
  - At 2-4 fiefs, declining a COMING prize pays: about 5 seasons to h+2 kept and 3 points of win, suggestive at ten sites.
  - From 5 fiefs on, taking it pays: about 5.5 seasons, and at 9+ about 3 points (z 2.2). The current RISK 3 pass is right there.

  This is #158's tapered price measured directly. A waste costs about one conquest cycle at its stage (16 / 8 / 4 / 3 seasons), so from 5 fiefs on the churn of COMING prizes costs less than the tempo they buy. One criterion in seasons, with its sign set by the position: the tapered evaluation.
- **The prize's realized state after the win** does not separate the branches here as it did at one fief. From 5 fiefs on, strikes that left the prize COMING still gained −6.8 (5-8) and −5.9 (9+) seasons.
- **For the endgame.** #134's churn (54% of conquests left COMING in the old-age stalls, 79% of those lost within a season) is not what holds conversion back. Refusing those prizes would slow it. The candidate is a stage-tapered rule: veto COMING at 2-4 fiefs, keep RISK 3 from 5 on. It fires at about one board in five, at roughly 0.6 points a game: small.

**A correction, the one-fief economy** (`sat160.py`). Step 3.1's follow-up said the one-fief harvest "never tops out" (net gold and rice gained, a median 54% of twice the header in 1572-75). That measure was net of upkeep and debt, against a ceiling it cannot reach. The gross yields (`forecast.harvest_yields` on the current code's boards, 1,920 HP replays) do saturate:

| one-fief Falls | 1564-67 | 1568-71 | 1572-75 | 1576-79 on |
|---|---|---|---|---|
| gold yield / header, median (90th percentile) | 0.25 (0.41) | 0.50 (0.65) | 0.71 (0.80) | 0.80 (0.80) |

The ceiling is about 0.8 × header at the player's tax, not the header. The design session's formula curve agrees (`mencurve`: the cap at about 0.77 × header at tax 55; reached by 1572-73 with gold and rice gifts; the best switch for the most men is boom 8 years, with 7-9 within 5%). So the one-fief economy tops out about when the first strike comes. Booming past it buys nothing, which is why the switch is flat (step 3.2).

**Search against rule** (`traces/refill/gap160.py`, on the forks already run, no new games). Chris, via the design session: the fork is meant to build per-position search, not better average rules. Is there more than a stage taper?

How the choices are compared:
- **Oracle:** the better arm per site, cross-validated. It is chosen on three dice streams and scored on the other three, then the reverse. Choosing and scoring on the same streams lets the optimizer's curse flatter it; with three rollouts per arm it is effectively a full-depth search.
- **Short read:** the arm holding more fiefs 4 or 8 seasons after the decision, chosen and scored the same way.

| decision (sites) | best rule | oracle, cross-validated | oracle, naive | short read: fiefs at +4 / +8 seasons | sites past 2 se |
|---|---|---|---|---|---|
| COMING prizes (45) | stage taper 18.01 | **18.01** | 16.70 | 19.86 / 20.04 | 9 |
| ... at 2-4 fiefs (10) | veto 15.75 | 15.80 | 14.68 | 18.17 / 15.33 | 4 |
| ... at 5-8 (11) | strike 18.62 | 19.82 | 18.56 | 21.36 / 22.24 | 1 |
| ... at 9+ (24) | strike 18.67 | 18.11 | 16.69 | 19.88 / 20.99 | 4 |
| one-fief strike vs wait (41) | strike 3.46 | 3.54 | 2.47 | 3.29 / 3.73 | 24 |
| one fief, past the hold check (12) | decline 11.54 | 10.22 | 7.74 | 11.53 / 8.26 | 5 |
| one fief, past the safety check (39) | decline 27.18 | 26.71 | 26.71 | **68.13 / 62.15** | 35 |

(Seasons to the milestone kept, lower is better: h+2 fiefs for the COMING prizes, the 2nd fief otherwise.)
- **The stage taper captures what an honest per-site choice can find.** The cross-validated oracle equals it (18.01 = 18.01), and the naive oracle's 1.3 seasons is noise selected. Gains elsewhere are under a season a site, or thin: +0.56 at 9+, +1.3 on twelve hold sites. Most per-site differences are within the dice: 9 of 45 COMING sites, and 24 of 41 one-fief strikes, mostly the one-season delay itself.
- **A short read is worse than the rule.** On the safety sites it is ruinous: it sees the fief gained now and not the invasion that follows. That is the horizon effect, the failure quiescence search exists for.
- **What it says for the engine.** In NA1 the value differences between choices in a position are small next to the dice that follow. A per-position estimate needs many full rollouts to beat the stage average, and a cheap read is biased toward the present. Where the player's rule reacts to the position, it already earns the search's gain: #160's strike freedom, worth 15 seasons, is per-position play by rule. Go into the endgame with tapered rules calibrated by forks, and search only where a fork shows the per-site spread past the dice.

**Candidates for a stage taper, from the ledger** (Chris: *are we looking for new rules like this? ... let's find the candidates*; three subagents read #40-#157). Whole-game races average a rule over every stage, so a rule that helps early and hurts late races null. These raced null, negative or split, or are promoted with a reported stage cost. Results before #124 carry the tax bug; many older ones are at skill 1 or 2.

- **A. How strict a strike is.**
  - #155 `STRIKE_ODDS`: −13 (z −0.90); the 2nd fief 0.25 years later (z −3.15); "binds at the first conquest".
  - #70/#75 `HOLD_ALL`: null; at 9+ fiefs more SAFE prizes and invasions 15 → 8.
  - #61 `KEEP_Q`: skill 2 40 vs 47; "only after the opening" was never tested.
  - #48 the attack ratio: "it nets out". #93 `PRIZE_TAX`: z −1.6.
- **B. Safety against tempo.**
  - #126/#124 the Fall hire budgeted against the whole gap: −27 (z −2.0) and −80 (z −4.9). Budgeted brings the 2nd fief sooner; the whole gap brings fewer later invasions.
  - #92 `CAPITAL_MIN` 150 (preset): "costs a year of first conquest".
  - #131 `GATE_SCOPE`: 0 wins, unified 0.78 years sooner (z −7.9). The whole-empire gate lets any short fief veto every attack anywhere (#63), which serialises the fronts.
  - #133 `AIM_KEEP`: −22 (z −1.53); twice the early losses, while the keep ate 75-85% of the army late.
  - #65/#112 `SECURE`: invasions traded for the clock; "secure only after the opening" was never tested.
- **C. Economy against army.** #149 gifts before the tax, #143 the striker's rice to its men, #150/#151 near the cap: smaller, or about the opening.
- **Stage switches already tried.**
  - The one that won is `LADDER_THREAT_FIRST` 2, the threat-first ladder at one fief only (#87; in the preset).
  - `TOL_SWITCH` was tried at skill 1/2 (#61) and nothing separated.
  - `AIM_MIN` 2, `COORD_MIN` 9, the hazard split by size (#118) and insurance through 1563 (#120) lost or were null.
- **The order** (Chris: *let's get started*):
  1. `GATE_SCOPE`, by stage. This is also the endgame's serial-against-parallel question.
  2. The Fall hire.
  3. `STRIKE_ODDS` and `HOLD_ALL` at 2-4 fiefs.
  4. `CAPITAL_MIN` from N fiefs.

  Each is measured with one harness: the rule applied at the first turn in each stage band where it would act differently, then the current player.

**Candidate 1, `GATE_SCOPE` by stage** (`tools/na1sim/stagefork.py` on `engine` `4406c94`; data `traces/refill/gs160.jsonl`, analysis `stage160.py`; 48 boards, 65 sites, 780 branches, 6 dice).
- **The harness:** any rule given as module flags, applied at the first turn in each band where it acts differently, then the current player.
- **Dropped:** 48 stream pairs where the rule changed nothing at the site.

| fiefs held | sites | rule − base: seasons to h+1 kept | to h+2 kept | wins | years to unification (both unified) |
|---|---|---|---|---|---|
| 2-4 | 11 | +1.44 (se 1.64) | **+4.38** (se 1.83); worse at 9, better at 1 | −0.045 (se 0.075) | **+1.87** (se 0.73) |
| 5-8 | 21 | **−1.47** (se 0.49); better at 17, worse at 4 | −2.33 (se 1.28) | +0.056 (se 0.044) | −0.03 (se 0.44) |
| 9+ | 25 | **−1.51** (se 0.62); better at 18, worse at 6 | −1.35 (se 0.91) | +0.007 (se 0.018) | −0.01 (se 0.20) |

- **The scoped gate flips with the stage, the same way as never-COMING.** Below 5 fiefs, attacking while a fief that is not the striker's neighbour is short costs about 4 seasons and nearly 2 years to unification. From 5 fiefs on, it brings the next fief about 1.5 seasons sooner.
- **One decision's gain does not reach unification** (−0.03 and −0.01 years). #131's whole-game race (always on: unified 0.78 years sooner, 0 wins) suggests the gains add up when it acts at every decision, and that its 2-4 cost hid them in the wins.
- **Search or taper:** a cross-validated per-site choice equals the band's best fixed choice (15.07 against 15.10 seasons over all bands; worse at 2-4 and 5-8, +0.2 at 9+). The taper wins again.
- **One pattern from two rules.** Below 5 fiefs, be cautious and serial: no COMING prizes, and the whole-empire gate. From 5 fiefs on, be loose and parallel: take COMING prizes (RISK 3) and use the scoped gate. That is the multi-front endgame turned on by stage, and #158's waste price (16 / 8 / 4 / 3 seasons) explains the switch point.

**The integration test: the two rules as one taper** (`expand.TAPER_N`, `stagefork --policy`; `engine` `df0190b`; data `traces/refill/tp160.jsonl`, analysis `taper160.py`; Chris: *yes, I think we need the integration test*).
- **The switch, `TAPER_N=5`.** Below 5 fiefs held, RISK's pass on a COMING prize is off and the empire-wide gate applies. From 5 on, RISK 3's pass and `GATE_SCOPE`. At 0 nothing changes: 24 of h156's games reproduce.
- **The test:** 96 boards (seeds 8000-8007). The taper is on from each board's first turn holding two fiefs to the game's end, against the current player, on quieted dice, 5 streams. 82 boards reach two fiefs, 820 branches.

| | current player | taper |
|---|---|---|
| won | 0.663 (272) | **0.688** (282) |
| ends: lord died / invasion | 137 / 1 | 127 / 1 |
| seasons to 5 / 9 / 13 fiefs kept | 46.2 / 79.3 / 100.8 | 45.4 / 76.5 / 96.6 |

| taper − current player, per board | difference | boards better / worse |
|---|---|---|
| seasons to 5 fiefs kept | −0.87 (se 0.84) | 34 / 34 |
| seasons to 9 kept | **−2.79** (se 1.40, z −1.99) | 53 / 28 |
| seasons to 13 kept | **−4.22** (se 1.63, z −2.58) | 55 / 23 |
| wins | **+0.024** (se 0.019, z +1.28) | 21 / 15 |
| years to unification, stream pairs both unified | **−0.59** (se 0.30, n 243) | |

- **The taper converts faster and wins a little more.** The gain builds through the conquest: none by 5 fiefs, about a season by 9 and a year by 13. Ten games move from the lord's death to a win, with no more invasions. #142's +2.54 points a year predicts about 1.5 points from 0.6 years; 2.4 came, inside the se.
- **The stage switch worked as one rule.** The two forks, each at one decision per stage, both said 5 fiefs. Together, on every decision from two fiefs to the end, the gains add up where a single decision's did not reach unification.
- **Not yet measured: one fief.** `TAPER_N=5` also turns RISK's COMING pass off at one fief, and the test started at two. Promotion should either keep one fief as it is (the veto at 2-4 only, as measured) or fork the one-fief pass first.

**Each rule its own switch point** (Chris: *normal tapers give adjustments to each attribute independently ... only 1 taper parameter will hit the same wall*; and *they all would work best with regression.. but I bet the first pass gets them close.. especially if we go from largest impact to smallest*). `expand.COMING_VETO_LO/HI` and `GATE_SCOPE_FROM`, with fiefs held as the shared phase (`engine` `c89c626`; defaults reproduce h156). Re-cutting the earlier forks by exact fiefs held suggested different points: the veto near 3-4, the gate near 4-5. Then each was forked at exact counts with `stagefork --bands`.

| `GATE_SCOPE` at exactly (96 boards, 4 streams; `gsf160.jsonl`) | sites | rule − base: seasons to h+1 kept | to h+2 kept | wins |
|---|---|---|---|---|
| 3 fiefs | 9 | +1.53 (se 2.27) | **+3.69** (se 2.58) | −0.111 (se 0.080) |
| 4 | 14 | +0.09 (se 1.69) | −0.75 (se 1.83) | 0.000 |
| 5 | 17 | −2.94 (se 1.99) | **−7.44** (se 3.68); better at 12, worse at 4 | +0.044 |
| 6 | 19 | **−2.83** (se 1.34); better at 13, worse at 4 | −3.28 (se 1.74) | +0.066 |

- **The scoped gate's own point is 5 fiefs** (`GATE_SCOPE_FROM=5`): it costs at 3, is neutral at 4, and pays from 5. A per-site choice did worse than this fixed point at 4, 5 and 6.

| the COMING veto at exactly (192 boards, 3 streams; `cvf160.jsonl`; `COMING_VETO_HI=99`) | sites | veto − base: to h+1 kept | to h+2 kept | wins |
|---|---|---|---|---|
| 1 fief | 16 | −2.73 (se 1.62); better at 11, worse at 2 | −1.31 (se 1.97) | −0.062 (se 0.073) |
| 3 | 39 | −1.44 (se 2.06) | **+3.21** (se 2.22); worse at 21, better at 13 | −0.026 |
| 4 | 31 | +0.46 (se 1.12) | **+5.58** (se 2.03); worse at 20, better at 8 | +0.022 |
| 5 | 33 | **−5.15** (se 2.45) | −1.43 (se 2.17) | +0.040 |
| all | 119 | −2.15 (se 1.04) | +1.93 (se 1.15) | **0.000** (se 0.027) |

- **The COMING veto has no clean switch point, and the earlier band result does not survive the rule as built.**
  - With RISK's pass off, `best_attack` often finds another, safer strike, where holdfork's veto declined the strike outright.
  - At 3-4 fiefs it slows h+2 by 3-6 seasons. Overall the two time measures disagree in sign, and the wins are zero.
  - So the integration test's gain likely comes from the scoped gate, and the veto half may add nothing. The coordinate-descent step is the integration test with the gate alone (`GATE_SCOPE_FROM=5`, veto off).

**Chris's turn-order rice rule** (via the design session). In Summer, a fief that is not SAFE and acts after all its hostile neighbours gives its held-back rice: to the peasants, or to the men where the fief is full (Chris: *better than a null move*). The condition is that the Fall harvest's rice minus upkeep restores it.
- **The timing holds.** The Fall harvest runs at the start of Fall, before events and every command (`game.step_season`), so the rice is back before the next attack.
- **The size** (1,922 current-code replays). The reserve held to the men is 207 / 381 / 400 / 491 rice at 1 / 2-4 / 5-8 / 9+ fiefs, restorable in 62 / 91 / 93 / 87%. Weighted by the trigger's 1/(k+1) for k hostile neighbours, that is about 66 / 500 / 800 / 960 rice a game: small.
- **It is free in the command slot on most of these turns.** The base's Summer turn there is already a rice Give: in 400 games, 3,178 rice to the peasants and 3,073 rice to the men against 407 gold Gives. So the rule enlarges a Give the base makes anyway. It displaces a hire on 7-36% of these turns, more at later stages.
- **Accept it on derivation plus a no-regression check**, as engine test farms accept a change that does not lose. Its gain is below what a race resolves.

**The integration test, the gate alone** (`GATE_SCOPE_FROM=5` with the COMING veto off, as the coordinate-descent step above named it; `stagefork --policy` on `engine` `c89c626`; data `traces/refill/gp160.jsonl`, analysis `taper160.py`). The same 96 boards, 82 sites and 5 streams as the taper's test, and the base arm reproduces it exactly (0.663, the same ends and season counts), so both rules are measured against the same base branches. 820 branches. The run was stopped once and resumed (stagefork appends and skips finished jobs); the file is complete. `taper160.py`'s header prints `TAPER_N=5` here because it reads the board records, and a policy probe plays only the base game; the branches ran `GATE_SCOPE_FROM=5` (`gp160.log`).

| rule − current player, per board | the gate alone (`GATE_SCOPE_FROM=5`) | the taper (`TAPER_N=5`) |
|---|---|---|
| seasons to 5 fiefs kept | −0.08 (se 0.06); boards better / worse 5 / 2 | −0.87 (se 0.84); 34 / 34 |
| seasons to 9 kept | **−1.96** (se 0.62, z −3.17); 52 / 25 | −2.79 (se 1.40, z −1.99); 53 / 28 |
| seasons to 13 kept | **−4.12** (se 0.97, z −4.24); 55 / 20 | −4.22 (se 1.63, z −2.58); 55 / 23 |
| wins | +0.017 (se 0.018, z +0.97); 18 / 14 | +0.024 (se 0.019, z +1.28); 21 / 15 |
| years to unification, stream pairs both unified | −0.69 (se 0.23, n 250) | −0.59 (se 0.30, n 243) |

- **The gate carries the taper's gain.** By 13 fiefs it is −4.1 seasons against −4.2, and unification comes 0.7 years sooner against 0.6. The veto half adds nothing measurable, as the per-count forks suggested. The two rules were not forked against each other; they differ inside their se.
- **It measures tighter because it touches less.** It acts only from 5 fiefs, so before 5 fiefs kept the arms differ on 7 boards, where the taper moved 68. The taper's early noise is gone and the late gain is unchanged.
- **The one-fief caveat is gone with the veto.** The gate does nothing below 5 fiefs, so one fief plays as the current player does.
- **By the standard for small rules:** the mechanism is #131's scoped gate at its forked point; no harm, and a significant time gain (z −3.2 at 9 fiefs, −4.2 at 13); wins +1.7 points, not significant alone. #142's +2.54 points a year predicts about 1.8 points from 0.69 years, which is what came. It is a candidate for the preset, with the veto left off. Promotion, and the next bundle re-test, are Chris's call.

**The screen: every candidate by stage band, on today's player** (2026-12-17; Chris: *order these from most to least significant, find base cutover points for each individually, then combine them all and nudge the timings*; and *historical isn't enough*). The ledger's history ranks badly: results before #124 carry the tax bug, many are at skill 1 or 2, and a whole-game z is the net of the stages, so a rule whose stages cancel looks small. So each candidate was forked anew, flipped from the current player, at the coarse bands (`stagefork`, 48 boards, seeds 8000-8003, 4 streams; `traces/refill/sc160_*.jsonl`, runner `screen160.sh`, analysis `stage160.py`). The rank is the swing across bands in z (the signs set so that negative is better for time and wins alike). Four bands of pure noise spread about 2 apart in z, so a swing near 2 is no pattern.

Dropped before running: `PRIZE_TAX` (#93) is read as `PRIZE_TAX or RISK`, and the preset's `risk=3` already has it on; #143's `CAMPAIGN_MORALE` was promoted at 2 (#144); #48's attack ratio is no single flag. Not run: `KEEP_Q` (#61) needs its quantile chosen. #126's budgeted Fall hire was never committed ("flag not kept"), so it was rebuilt as `FALL_BUDGET` (`engine` `ae914fa`; Chris: *an early-game idea to help low-economy fiefs: a full hire straps the fief with upkeep where growth gives the best ROI ... not all fiefs can be made SAFE: an enemy with one border, and it is you, is always COMING; SAFE prevents temptation and opens options, else HUNTED is fine; the issue is padding*): the fewest men at which `aimed_state` reads SAFE, else HUNTABLE (Noto over Kaga), else the whole gap; `FALL_BUDGET_PAD` percent on top, 0 here, since AIM 4 already asks each neighbour again after its biggest recruit.

| rank | rule, flipped from the current player | z swing | by band (1 / 2-4 / 5-8 / 9+) |
|---|---|---|---|
| 1 | `CAPITAL_MIN=0` (the floor off; preset 150) | **5.5** | wins worse at 1 (z +2.0); h+1 sooner at 2-4 (−1.86 seasons, se 0.67); h+1 later at 9+ (+3.61, se 1.35) |
| 2 | `HOLD_ALL=1` | **4.4** | h+2 sooner at 1 (−3.04, se 1.37); at 2-4 h+2 later (+1.54, se 0.69) but wins up (+0.050, se 0.024); worse at 5-8 |
| 3 | `AIM_KEEP=1` | **3.2** | sooner at 1 (h+1 −2.95, se 1.36; h+2 −3.48, se 1.63) and 2-4 (−1.1 / −1.5); about 0 from 5 |
| 4 | `FALL_BUDGET=1` | 1.8 | no pattern; h+2 −1.44 over all bands (se 0.67, z −2.2; better at 61 sites, worse at 49), wins +0.002, invasions identical |
| 5 | `STRIKE_ODDS=1` (#155) | 1.3 | no pattern; mildly better at 1 (h+2 −2.62, se 1.42; wins +0.098, se 0.058); no sites at 9+ |
| — | `TAX_AFTER_GIFTS=1`, `SECURE=1`, `SECURE_FIRST=1` | 2.1-2.2 | noise; dropped |

- **Most of the action is at one fief,** the eleven years before the first strike. A per-site choice beat the band's fixed choice nowhere, again.
- **`STRIKE_ODDS` reversed its history:** #155 had it costing the 2nd fief 0.25 years; on today's player it is mildly good early.
- **Two kinds of candidate.** Tapers (`CAPITAL_MIN`, `HOLD_ALL`, `AIM_KEEP`) get switch points at exact counts. The flat ones (`FALL_BUDGET`, `STRIKE_ODDS`) get no switch point: they go to the small-rule standard (no harm, then the bundle). `FALL_BUDGET` is not only early (h+2 −3.2 at 9+), and at pad 0 it showed no invasion cost.
- **The capital floor late is not about losses** (Chris: *later the capital should be in the backfield or moved to a safer location*). At 9+, without the floor, fiefs lost per branch are the same (0.90 against 0.92) and wins 88 against 86 of 92, but the empire holds more men (+118 in the site's year) and a larger bill (+126 a year on). The working reading, not yet measured: an interior capital with no line marches its men out and re-hires recruits (the churn the morale guard's note describes), so late the floor works as an anti-churn rule. If so, the better rule is "never move out below the standing army", not a fixed 150. To test: a hire-and-move log on a few 9+ sites.

**Coupling, read from the code** (Chris: *we have not looked to see if any of these rules are mutually exclusive*):
- **What a fief keeps.** `AIM_KEEP` replaces `own_need`'s line (26 functions read it); `CAPITAL_MIN` raises the capital's line inside it (`own_need` takes the larger); `FALL_BUDGET` hires up to `own_need` at most. So `AIM_KEEP` sets `FALL_BUDGET`'s ceiling and is `CAPITAL_MIN`'s floor.
- **The attack line.** `STRIKE_ODDS` (the survivors forecast, `keep_at`) and `HOLD_ALL` (`hold_line`) meet in one formula in `_stage_line_base` (sent = hold line / kept share): they compound. Both help at one fief, possibly the same "stricter at one fief" counted twice. `GATE_SCOPE` acts at the gates, apart.
- **The turn's one command.** `FALL_BUDGET`, `SECURE_FIRST`, `SECURE` and `TAX_AFTER_GIFTS` compete for it; `SECURE_FIRST` pre-empts `SECURE`. Moot now that the last three are dropped.
- **So before the bundle,** 2×2 forks of the coupled pairs: `AIM_KEEP` × `FALL_BUDGET`, `AIM_KEEP` × `CAPITAL_MIN`, `STRIKE_ODDS` × `HOLD_ALL`.

**A gap found: the auction has no bid policy** (Chris, on Echizen s7018: *leaderless happens a decent amount ... a daimyo follows the army into battle and loses, or a rebellion ... the fief falls to an heir, or is auctioned across its neighbours ... it can be a cheap way to win a fief*). The cartridge asks a human bidder (`$8C75`, appendix §10), but `game.py`'s `process_ownerless` answers for our player with `rng(gold)`, as an AI bids: every auction next to us in every race so far was a coin toss. The price is the last bid made, not the winner's, and the fief record stays whole, its men included (#56). The bid is derivable (each AI bids `rng(gold)` when its gold beats the current bid). A natural death is a known hazard (`$9154`: from age 70, `rng(300) < age − 10 − health/4`), so a gold reserve beside an old lord can be priced too. First: how often our player bids, and how early.

**The order now:** switch points at exact counts for `CAPITAL_MIN` (both edges), then `HOLD_ALL`, then `AIM_KEEP`; the no-harm forks for `FALL_BUDGET` and `STRIKE_ODDS`; the coupled pairs; then the bundle, and the ±1 nudges with the others fixed. The capital diagnostic and the auction count when the CPU is free.

**The switch points, at exact counts** (2026-12-18; `stagefork`, 96 boards, seeds 8000-8007, 4 streams; `traces/refill/ct160_*.jsonl`, runner `cut160.sh`, analysis `stage160.py`). Read as rule − base, in seasons, so a positive number means the flip is worse. The screen's taper shapes mostly did not survive exact counts. Only one switch point is clean.

| rule flipped | count: h+1 / h+2 kept (se) | reading |
|---|---|---|
| `CAPITAL_MIN=0` | 1: −0.1 / +0.1; 2: +1.2 (1.0) / +1.7; 3: −0.6 / +2.1; **4: −3.2 (0.9)** / +0.9; 5: +2.1 (1.1) / +0.8 | no early edge: only 4 favours the floor off, on h+1 alone, between two counts that go the other way. Unification at 1: +1.1 y (se 0.64) without the floor |
| `CAPITAL_MIN=0` | 7: +2.6 (1.4); 8: −1.3 (2.3); 9: +2.0 (1.0) / +4.9; 10: +5.1 (5.2); **11+: +4.5 (1.6)**, worse at 32 sites, better at 5 | **the floor pays late, from about 7.** Wins edge the other way at 9-10 (+0.075, +0.136, se 0.05; 7 sites) |
| `HOLD_ALL=1` | **1: −1.0 (1.1) / −1.7 (1.2)**; 2: +0.2 / +0.1, wins −0.052 (0.035); 3: +1.9 (1.1) / +2.7 (1.6); 4: −0.4 / +0.6 | on at 1, off from 2. The gain at 1 shrank from the screen's −3.0 (z −2.2) to −1.7 (z −1.4): the 48 new boards showed about nothing |
| `AIM_KEEP=1` | 3: −0.3 / −0.3; 4: −0.5 / −0.3; **5: +1.7 (0.75)** / +0.3; 6: 0.0 / −0.3; 7: +0.6 / +0.5 | **on through 4, off from 5**: the one clean switch, though the gain at 3-4 is small (z under 1) and the screen's real gain was at 1 |

- **`CAPITAL_MIN` is not a taper.** Keep the floor at every count. The screen's early gain at 2-4 came from count 4 alone, which is one z of 3.4 among the 18 counts tested here, and h+2 disagrees with it. The late effect is real and large (11+: worse at 32 sites against 5). That makes the capital churn question sharper, not moot: why a fixed 150 still pays on an interior capital at 11 fiefs. The hire-and-move log stays on the list.
- **`HOLD_ALL` at one fief only** is a weak candidate now. It goes to the bundle as a one-fief rule (`HOLD_ALL` on below 2), on the small-rule standard and not as a proven gain.
- **`AIM_KEEP` switches off at 5.** Its main gain is still the screen's one-fief result (h+1 −2.95, h+2 −3.48), which this run did not re-test.
- **Seeds overlap.** Seeds 8000-8003 are the screen's boards, so these counts are not independent of the screen. They extend it.
- **The tapered `HOLD_ALL` and `AIM_KEEP`** need `_TO` switches in the engine (like `GATE_SCOPE_FROM`) before the coupled pairs and the bundle.

**The no-harm forks: both flat rules fail from two fiefs on** (2026-12-18; `stagefork --policy`, as `gp160`: on from the first two-fief turn to the end, 96 boards, 82 with a site, 5 streams; `traces/refill/nh160_*.jsonl`, runner `nh160.sh`, analysis `taper160.py`; the base arm is `gp160`'s).

| rule, from 2 fiefs | seasons to 5 / 9 / 13 kept, rule − base (se) | wins | invasions (of 410) |
|---|---|---|---|
| `FALL_BUDGET=1` | −0.1 (1.3) / +0.8 (1.8) / +1.0 (1.8) | −0.012 (0.022) | 3 against 1 |
| `STRIKE_ODDS=1` | +0.7 (1.0) / **+2.9 (1.3)** / **+3.5 (1.4)** | **−0.034 (0.018)** | 1 against 1 |

- **`STRIKE_ODDS` is harmful as a policy:** the 13th fief 3.5 seasons later (z +2.5) and 3.4 points of wins lost (z −1.9). The screen's small gain was at one fief, and this test does not cover one fief. It is dropped from two fiefs on.
- **`FALL_BUDGET` shows nothing from two fiefs on:** no gain, every number inside its se, and two more invasions in 410 games. The screen's −1.44 does not survive a whole-game policy. It was meant as an early rule for poor one-fief lords (Chris), and its one-fief part is untested.
- **Where this leaves the screen.** Every surviving gain lives at one fief: `HOLD_ALL` (1 only), `AIM_KEEP` (mainly 1, on through 4), `STRIKE_ODDS` and maybe `FALL_BUDGET` (1, untested as policy). The next test is a one-fief package, each rule switched off at its count, with `STRIKE_ODDS` × `HOLD_ALL` forked 2×2 inside it, since the two compound in one formula (`_stage_line_base`).

**The one-fief package: `AIM_KEEP` alone is the gain, and the rules interfere** (2026-12-18; Chris: *per rule switches, and let's see how they work at 1 fief*). Engine `d7144f4`: each rule is on below its own count of fiefs held (`HOLD_ALL_TO`, `AIM_KEEP_TO`, `STRIKE_ODDS_TO`, `FALL_BUDGET_TO`; 0 off), set per turn of ours as `GATE_SCOPE_FROM` is. `stagefork --policy-from 1` runs the policy test from our first turn. Checks: a switch that never turns on replays the base exactly (12 of 12 boards); one instrumented game had `HOLD_ALL_TO=2` on at every one-fief turn and never at two or more. Runs: 96 boards, 92 with a site, 5 streams, the same base games in every run (`traces/refill/pk160_*.jsonl`, runner `pk160.sh`, analysis `taper160.py`, which now reports the 2nd and 3rd fief too). Base: 51.7% won from the first turn; the 5th fief kept at 106 seasons.

| rule, on below its count | seasons to 3 / 5 / 9 / 13 kept, rule − base (z) | wins (z) | invasions, of 460 (base 57) |
|---|---|---|---|
| `HOLD_ALL_TO=2` | −0.7 / −1.4 (−2.0) / −1.2 / −0.8 | +0.000 | 56 |
| `STRIKE_ODDS_TO=2` | +0.3 / −0.3 / −1.6 (−1.6) / −1.6 | +0.013 (+0.7) | 57 |
| `FALL_BUDGET_TO=2` | −2.9 (−2.0) / **−4.8 (−3.2)** / **−4.5 (−3.1)** / −2.5 (−2.1) | +0.017 (+0.8) | 61 |
| `AIM_KEEP_TO=5` | **−4.5 (−3.2)** / **−6.5 (−4.3)** / **−5.5 (−3.3)** / −3.6 (−2.4) | **+0.061 (+2.5)** | 59 |
| `HOLD_ALL` + `STRIKE_ODDS` | +0.5 / −0.3 / −1.4 / −1.3 | −0.011 | 57 |
| all four | −2.1 / **−5.0 (−3.0)** / −3.1 (−1.9) / −2.4 (−1.7) | +0.026 (+1.0) | **67** |

- **`AIM_KEEP` through 4 fiefs is the find:** 6.1 points of wins and the 5th fief 6.5 seasons sooner, with fewer lords dying of age (131 games against 157) and two more invasions. Its exact-count fork showed only a small gain at 3-4; the whole policy shows the gain compounds.
- **The budgeted Fall hire works where it was meant to** (Chris: *an early-game idea for low-economy fiefs*): at one fief it brings the 5th fief 4.8 seasons sooner (z −3.2), where from two fiefs on it did nothing. Its cost is the risk Chris named: 4 more invasions in 460 games, not significant alone.
- **The package is worse than `AIM_KEEP` alone** (paired, the rule arms on the same games): wins −3.5 points (z −1.4), every milestone slower (z +0.9 to +1.6), invasions 67 against 59. The coupling read from the code predicted it: `AIM_KEEP` sets `FALL_BUDGET`'s ceiling, and both trim the men a one-fief lord keeps, so together they over-trim.
- **`HOLD_ALL` and `STRIKE_ODDS` do not add.** The pair is no better than either alone and loses 2.4 points of wins to `STRIKE_ODDS` alone (z −1.95): the same stricter attack line, counted twice. Alone, each is small.
- **`AIM_KEEP`'s pairs and switch** (`pk160b.sh`; paired against `AIM_KEEP_TO=5` alone, on the same games; z in brackets):

| against `AIM_KEEP_TO=5` alone | seasons to 3 / 5 / 9 / 13 kept | wins | invasions, of 460 |
|---|---|---|---|
| switch at 4 | 0.0 / **+1.3 (+2.8)** / +0.3 / −0.6 | 0.00 | 59 |
| switch at 6 | 0.0 / +0.1 / −0.1 / −0.3 | −0.01 | 59 |
| + `FALL_BUDGET_TO=2` | +2.3 (+1.4) / +2.4 (+1.7) / +2.4 (+1.7) / +2.1 (+1.7) | −0.03 (−1.3) | **70** (against 59) |
| + `HOLD_ALL_TO=2` | +0.8 / +0.7 / +0.8 / +0.8 (z about +1) | −0.01 | 57 |

- **The switch is 5, on a plateau:** off at 4 costs the 5th fief 1.3 seasons; 6 plays the same as 5.
- **`AIM_KEEP` and `FALL_BUDGET` are mutually exclusive** (Chris: *we have not looked to see if any of these rules are actually mutually exclusive*). Each gains alone; together they are about 2.3 seasons slower at every milestone than `AIM_KEEP` alone, with 11 more invasions in 460 games. Both lower the men a one-fief lord keeps, and `AIM_KEEP` already sets the line `FALL_BUDGET` hires toward, so the second cut lands below safety. `FALL_BUDGET` is the weaker substitute; with a pad it might yet stack, which is Chris's open question (*+1 army over COMING enough?*).
- **`HOLD_ALL` adds nothing on top of `AIM_KEEP`** (slightly worse, z about 1). `STRIKE_ODDS` was already no better alone. So the one-fief package is `AIM_KEEP_TO=5`, one rule.
- **Selection bias, checked: the time holds, most of the wins do not** (fresh boards, seeds 9000-9007, 90 with a site, 450 game pairs; `cf160_*.jsonl`, `cf160.sh`; the same base games in all three runs). Base: 226 won.

| as a policy from our first turn | seasons to 3 / 5 / 9 / 13 kept, rule − base (z) | wins (z) | years to unification |
|---|---|---|---|
| `AIM_KEEP_TO=5` | −1.5 (−1.1) / −2.9 (−1.8) / **−3.7 (−2.8)** / −2.1 (−1.8) | +0.013 (+0.6) | **−1.27 (se 0.62)** |
| `GATE_SCOPE_FROM=5` | 0 / 0 / −0.8 (−1.9) / −0.3 | **+0.031 (+2.2)** | −0.40 (se 0.27) |
| both | −1.5 / −2.9 (−1.8) / **−4.5 (−3.2)** / **−3.3 (−2.8)** | +0.013 (+0.4) | **−1.84 (se 0.63)** |

- **`AIM_KEEP`'s wins were mostly the luck of the boards it was picked on:** +6.1 points there, +1.3 here. Its time gain replicates at half the size (the 9th fief 3.7 seasons sooner, z −2.8; unification 1.3 years sooner). Pooled over both sets, the 5th fief comes about 4.7 seasons sooner (z about −4.3) and wins rise about 3.7 points (z about 2.4).
- **`GATE_SCOPE_FROM=5` replicates** (#160's integration test had 13 fiefs −4.1 seasons, wins +1.7): here wins +3.1 points (z 2.2), time small.
- **The bundle: the time adds, the wins do not.** Both together reach the 13th fief 3.3 seasons sooner (z −2.8; `AIM_KEEP` alone −2.1, the gate alone −0.3) and unify 1.84 years sooner (z −2.9), with no harm anywhere (invasions 54 against 51 of 450). But wins are +1.3 points, not the gate's +3.1 (both − gate: −0.02, z −0.9). Since the clock decides most lost games, the time is the measure #142 converts (+2.54 points a year predicts about +4.7 points from 1.84 years); this race did not show it.
- **So the candidates for the preset are `AIM_KEEP_TO=5` and `GATE_SCOPE_FROM=5`, together** (no interference in time; the wins question open). Promotion is Chris's call. The other screen rules are settled: `CAPITAL_MIN` stays on everywhere, `HOLD_ALL` and `STRIKE_ODDS` add nothing, `FALL_BUDGET` is exclusive with `AIM_KEEP` unless a pad lets it stack.

**The promotion race** (2026-12-19; Chris: *let's promote and see if we have a real gain*). Arm AG = the #151 preset (HE) + `@expand.AIM_KEEP_TO=5 @expand.GATE_SCOPE_FROM=5`, raced on the four benches and paired game for game with HE (`traces/refill/race160.sh`; rows appended to the bench files). Before it, today's engine replayed 6 of 6 HE rows at skill 3 on the shared fields (the yearly row has gained columns since #151, so compare its first eight).

| bench | games | won, HE → AG | wins (z) | unified, games both won (z) | old age | invaded later |
|---|---|---|---|---|---|---|
| skill 3 | 1,920 | 921 → 946 | **+25** (+1.09) | −0.55 y (−1.81) | 649 → 625 | 128 → 135 |
| skill-3 holdout | 960 | 458 → 499 | **+41** (+2.66) | −0.56 y (−1.26) | 329 → 279 | 53 → 63 |
| skill 2 | 1,920 | 1,721 → 1,715 | −6 (−0.70) | **−0.60 y (−5.59)** | 26 → 21 | 47 → 59 |
| skill-2 holdout | 960 | 855 → 849 | −6 (−1.03) | −0.34 y (−1.99) | 11 → 14 | 22 → 26 |

- **The holdout overlaps the selection.** Its seeds 8000-8007 are the boards the stage forks picked these rules on: there AG gained +27 of 384 (z +2.68), on the clean seeds 8008-8019 +14 of 576 (z +1.21). At skill 3, on boards never used to choose: **+39 of 2,496 (about +1.6 points, z about +1.5)**, positive in every slice.
- **The gain is the clock:** old-age losses fall at skill 3 (649 → 625, 329 → 279) and every bench unifies sooner. At skill 2, where few games are lost to the clock, it is faster (0.60 y, z −5.6) and not more winning.
- **The cost is a few later invasions,** on every bench (+7, +10, +12, +4; 250 → 283 over 5,760 games). That is `AIM_KEEP`'s lower line, the risk it was always going to carry; no single bench shows it as significant.
- **Promoted: `AIM_KEEP_TO = 5`, `GATE_SCOPE_FROM = 5`** (module defaults, `engine` `d0cf108`): better at skill 3, not shown worse at skill 2, sooner everywhere, the standard #141's G2 was promoted on. The defaults reproduce AG's rows 6 of 6 at skill 3, and both at 0 reproduce HE's 6 of 6. **The preset is now #160: skill 3, 946 of 1,920 (49.3%); skill-3 holdout 499 of 960 (52.0%); skill 2, 1,715 of 1,920 (89.3%); holdout 849 of 960 (88.4%).** Its rows are arm AG in `base141.jsonl`, `s3_141.jsonl`, `ho141.jsonl` and `ho3_151.jsonl`; a race against the preset pairs with AG there. Replays of HE rows need `@expand.AIM_KEEP_TO=0 @expand.GATE_SCOPE_FROM=0`.
- **A trap for later forks:** with `AIM_KEEP_TO` set, the switch rewrites `AIM_KEEP` on every turn of ours, so a fork of `@expand.AIM_KEEP=…` alone does nothing; set `AIM_KEEP_TO=0` with it. The same holds for `GATE_SCOPE` under `GATE_SCOPE_FROM`.
- **Open from #160:** `FALL_BUDGET` with a pad (Chris: *+1 army over COMING enough?*), to see whether it can stack on `AIM_KEEP`; the capital floor's late value (the churn hypothesis, a hire-and-move log at 11+); the auction (how often and how early our player bids, then a bid policy).

**Next** (Chris decides): the endgame proper. At skill 3, 384 of the 386 games lost after passing half the harvest are lost to the clock, and conversion takes a median 10 years. The open question is serial conquest, one front at a time, against parallel fronts. The stage-tapered COMING rule is a small side candidate.

### #159 — The situational hold: it keeps more conquests and gives the time back; waiting is dearer and a waste cheaper than #158 priced (Chris, 2026-12-15)

Chris, on #158: *it seems we have a net positive if we keep conquests early, the problem was that a stable rule brought us to the average and why the test failed.. a failed conquest hurts much more early than it does late, so let's try the situational planner.*

**The switch** (`expand.HOLD_PRICE`, off; `5832240`, cache keys fixed in `001a0f0`). #158's rule, applied per decision:
- `_stage_line` offers the current line and stricter ones. In the stricter lines, the survivors hold every neighbour's line, the defender's own fiefs included, at the 50th, 25th and 10th percentile of the survivors' spread.
- Each line is priced at W + P(waste) × D:
  - W is the seasons until the striker can afford it (`strike_season` on the honest projection: the gold in hand and the Falls' harvests).
  - P(waste) is the battle lost, or won and retaken (#157's rule over 20 quantiles of the lab's kept shares; #155's share on a lord's last fief).
  - D is the stage's delay from #158 (16, 8, 4 or 3 seasons).
- The cheapest line is the one hired to, by the campaign, the empire's ledger and `strike_plan`.
- `score()` vetoes an approved strike whose own P(waste) × D is over the cheapest line's cost. It never approves what score would refuse.
- **Cache bug, fixed.** The first race (`h158.jsonl`) ran with a cache keyed on only part of what the price reads, so prices made earlier in the season were served later. The race played the same, but replays did not: 5 of 24 games replayed differently. The rerun (`h158b.jsonl`) is the result. All 1,920 of its HP games replay exactly, and HE still reproduces h156.

**The race** (`race158.py`; HE = h156's 1,920 rows, the same games). **HP won 921 to HE's 921** (z 0.00; 208 flipped each way). The two versions of the race agree (917 before the fix).

**It did what it was built to do.** From the replays (`cmp158.py`): wastes fell at every stage, 3.77 → 3.17 a game.

| fiefs held at the attack | attacks a game, HE → HP | retaken within four seasons | wastes a game |
|---|---|---|---|
| 1 | 1.05 → 0.97 | 0.188 → 0.115 | 0.21 → 0.12 |
| 2-4 | 3.15 → 2.99 | 0.196 → 0.151 | 0.69 → 0.51 |
| 5-8 | 3.96 → 3.80 | 0.210 → 0.180 | 0.92 → 0.77 |
| 9+ | 6.59 → 6.32 | 0.178 → 0.171 | 1.95 → 1.77 |

**And paid for it in time early** (`kept158.py`, paired, a fief counted once held for four seasons):

| milestone | HP − HE, in seasons |
|---|---|
| first attack | +1.51 (se 0.16) |
| 2nd fief kept | +1.17 (se 0.28) |
| 3rd fief kept | +0.21 (se 0.49) |
| 5th fief kept | +1.44 (se 0.65) |
| 9th fief kept | +0.83 (se 0.82) |
| 13th fief kept | +0.43 (se 0.93) |

On first holding (`cmp158.py`), only the step from one fief to two is slower: +0.95 seasons (se 0.24). The steps after it run even or slightly faster (5 → 6: −0.65, se 0.36). Unification is +0.04 years (se 0.27).

**The clean measure: where the veto bound** (`spell158.py`). In 513 games HP vetoed at the very season HE first struck; both games were identical until then.
- HP's first attack came 5.27 seasons later.
- The first attack wasted 0.088 of the time against HE's 0.203.
- The 2nd fief was kept 4.26 seasons later (se 0.44).
- So 5.3 seasons of waiting bought back 1.0, about **9 seasons an avoided waste (± 4)**.

**Why the price misjudged it.** Every error pushed toward the veto:

| | priced | came | measured by |
|---|---|---|---|
| **the wait** | at most 3 seasons (the cheapest line's whole cost, median 2.6) | 5.3 seasons (median 4) | the binding vetoes, by priced band: 0-2 → 3.9, 2-4 → 5.3, 4-8 → 5.5 (`spell158.py`) |
| **P(waste) of the strike now** | 0.485 | 0.210 | HE's strike at the binding veto, same S and T, 400 games |
| **a waste's delay at one fief** | 16 seasons | about 9 (± 4) | the paired games above |

- **The wait.** The honest projection pays a hire every turn. Play does not: the campaign booms, the line grows with the target, and the striker turns to other targets.
- **P(waste).** #157 is roughly calibrated across the bench (`retake3_conq.jsonl` by stage: 1 fief, not a last fief, 0.187 predicted against 0.135 came; elsewhere within 0.03). But the veto fires where the estimate is highest, so it selects the estimates that are too high. On the vetoed first strikes, #157 on the survivors that came predicted 0.157 for prizes that were not a lord's last fief; 0.072 came. Survivors were also projected low: 0.60 of the men sent against 0.70 came, and on last fiefs 0.36 against 0.41 (`surv158.py`). The spread average adds a little (0.25 → 0.28).
- **D.** #158's delay compares kept and wasted attacks across positions, and wastes happen where neighbours are strong and the cycle is slow anyway. The fork measures the waste alone: about half.

**What it says.** A waste does hurt more early (about 9 seasons with one fief against about 3 from nine on), as Chris said. But early waiting is dear too: a strike vetoed at one fief came 5 seasons later. At the measured numbers the vetoed strikes should have gone: 0.2 × 9 = 1.8 seasons against 5.3 + 0.09 × 9 ≈ 6. That holds even on a lord's last fief (0.36 × 9 = 3.2 against 5.3+). Calibrated, the switch would veto almost nothing. Waiting to hold does not pay at our hiring pace. What could pay is making the hold cheaper after the strike: reinforcing the prize the season after (the parked logistics), not a bigger strike before.

**The model game** (Echizen s6010, dice 0). HP struck first in 1570 (HE 1572) and avoided all four of Iga's retakes (1575-1582). It held 5 fiefs in 1580 against 1582. Then it fell behind late: 9 fiefs in 1597 against 1594, Echizen lost in 1599, and a run of retakes around Iseshima and Omi in 1601-1604. Both lords died at the same age.

**Next:** offer Chris the after-strike reinforcement (a Send or Move into the prize the next season, priced as W + P × D with the measured numbers). Or close the hold thread here, with the attrition rule (parked) for capped enemies.

### #158 — The price of an attack that does not stick: a conquest cycle of time, dear early and on the clock's front, cheap when ahead (Chris, 2026-12-15)

Chris, on #157: *what we were working on here was that our games are being slowed by not keeping conquered territory.. we are expending time and resources on attacks that do not do anything. While it might be catastrophic for 1 particular enemy, the rest of the world is expanding fast enough to recover. the pricing might help us determine when this is a problem and when it is not. (the model game had 3 examples on when this held us back)*

**The measure** (`traces/refill/price157.py`): 1,845 of the bench's games (the other 75 ended in year 1 before a board was recorded: 70 invasions, 5 revolts). They hold 27,850 attacks of ours: 20,796 kept, 4,863 retaken within four seasons (#157) and 2,191 failed. The **delay** is how long until we hold h+2 fiefs (h held at the season's start), against kept attacks.

| fiefs held at the attack | to h+2 after a kept attack (median seasons) | after a retaken one | after a failed one | a waste's delay | retaken, never got there |
|---|---|---|---|---|---|
| 1 | 13 | 29 | 28 | **16** | 0.14 |
| 2-4 | 9 | 18 | 15 | **8** | 0.13 |
| 5-8 | 5 | 9 | 8 | **4** | 0.10 |
| 9+ | 3 | 6 | 7 | **3** | 0.08 |

- **A waste costs about one conquest cycle at its stage.** That is four years with one fief and under a year from nine fiefs on. The men lost and the counterattacks are inside the measure.
- **The price in win chance** is the delay read through the value table V = P(win | age, harvest share) (#156): V(age, share) − V(age + delay, share). It matches what happened. The final win rate after kept attacks minus after wasted ones, in the same age × share × held cells, pooled over 6,942 wastes, is **+0.028 (se 0.005) against 0.030 priced**. By stage: 1 fief +0.079 ± 0.024 (priced 0.092), 2-4 +0.024 ± 0.012 (0.049), 5-8 +0.025 ± 0.010 (0.030), 9+ +0.026 ± 0.007 (0.017).

| a waste's price in win chance, by age × our harvest share | 10-20% | 20-30% | 30-40% | 40-50% | 50-60% | 60-70% | 70-80% |
|---|---|---|---|---|---|---|---|
| 35 | .094 | .044 | .025 | .009 | | | |
| 40 | .110 | .074 | .042 | .016 | .007 | .002 | .001 |
| 45 | .091 | .081 | .065 | .024 | .011 | .005 | .002 |
| 50 | .060 | .074 | .067 | .043 | .021 | .013 | .003 |
| 55 | .020 | .047 | .053 | .057 | .045 | .029 | .009 |
| 60 | .004 | .014 | .017 | .029 | .039 | .039 | .024 |

- **When it is a problem:**
  - Small and before 55 (under 40% of the harvest): 3-11 points of win chance a waste, because the early conquest cycle is slow.
  - Late, on the clock's front (55-60 with 40-60%): 3-6 points, because each season is dear.
- **When it is not:**
  - Ahead before 50 (50%+ of the harvest): about 1 point.
  - Far ahead (70-80%) until 55: under 1 point.
  - Already past saving (under 20% at 55+).
  - The rest of the world recovers the enemy's loss, as Chris says, but at these positions it does not matter to us.
- **Per game, wastes are a tax on every game, not what separates the old-age losses from the wins.**
  - Won games had 4.9 wastes and spent 3.5 years recovering, priced 0.13 in all.
  - Games lost to old age had 3.8 wastes and spent 4.5 years recovering, priced 0.14.
  - In 20% of the old-age losses, the wastes priced over 0.25; in 3%, over 0.5.

**The model game** (Echizen s6010, dice 0, lost to old age at 70 with 11 fiefs and 71% of the harvest). Seven retakes, priced 0.48 together, among the worst few percent of the old-age losses:

| retaken | age | share | to | priced |
|---|---|---|---|---|
| Iga, 1575 / 1577 / 1578 / 1582 | 42-49 | 20-30% | Iseshima ×4 | 0.07-0.09 each, 0.31 together |
| Yamato, 1583 | 50 | 29% | Musashi | 0.04 |
| Hida, 1594 | 61 | 51% | Musashi | 0.07 |
| Shinano, 1598 | 65 | 61% | Owari | 0.06 |

**The decision rule.** A short strike and a wait are both delays at the same position, so V's slope cancels. Strike short if P(waste) × the stage's delay is less than the seasons the holding strike would wait; V then says how much the choice is worth. Short of the line a conquest is lost 0.37 of the time (#157). That is an expected 6 seasons with one fief, 3 at 2-4, 1.5 at 5-8 and 1.1 at 9+. Early, waiting up to a year and a half to reach the line pays; from nine fiefs on, waiting more than a season does not. Chris (#155): *this cost matters a lot early to mid game, not so much late game*. Here it is in seasons.

**Next:** a switch that applies the rule. P(waste) comes from the battle odds and #157's formula on the planned survivors, and the delay from the table. It is weighed against the wait `strike_plan` projects for the holding strike. Unlike #70 and #155, which enforced the line everywhere, it enforces it only where it pays. Then a race.

### #157 — Retakes: met, the per-neighbour hold line keeps the prize whatever the number of neighbours; short of it, each extra attacker adds about half (Chris, 2026-12-15)

Chris, on the board: *taking a fief only if you can hold it and only if you can still protect home is correct ... we will probably have to tweak the RTS formula as it is based on 1v1 and does not take into account n > 3.* Then: *measure the third-party retakes.* (**Chris's correction, #158:** the n > 3 point is the attrition rule, not the hold line. A player twice as strong as one enemy can lose twice as much and stay even, against that enemy but not against the whole game. It is a breakthrough tactic for when we cannot reach a winning lead over a nearly capped enemy, and it waits for that topic. The retakes below were the actual question: conquests that do not stick slow our games.)

**The measure** (`traces/refill/retake3.py`, `retake3b.py`; read-only over the bench's 1,920 replays, the #151 preset at skill 3, which h156 reproduced): each of our 26,085 won attacks, the prize's enemy neighbours on the season's board (the start of the season the attack was made in) against our survivors in it, each at the AI's line against a human fief (`ai_try_war_attack` `$949A`: share (X × 100)/(X + L) > 47, X the neighbour's provisioned men). Lost = taken from us the same season, or within four seasons after (as #156).

| the strongest neighbour's share against our survivors | conquests | lost the same season | within 4 seasons | to the defender | to a third clan |
|---|---|---|---|---|---|
| ≤ 47 (under every neighbour's line) | 13,517 | 0.001 | **0.023** | 0.011 | 0.011 |
| 48-55 | 3,835 | 0.066 | 0.163 | 0.098 | 0.066 |
| 56-65 | 4,103 | 0.152 | 0.314 | 0.168 | 0.146 |
| 66+ | 4,630 | 0.338 | 0.600 | 0.271 | 0.329 |

- **Met, the per-neighbour line holds against any number of neighbours.** Under every line, the prize was lost within four seasons 3.0% of the time with one enemy neighbour, 2.4% with two and 1.8% with three or more. 94% of the conquests we lost (4,700 of 5,003) were short of some neighbour's line at the battle.
- **The AI does not gang up, so the sum is the wrong measure.** Every AI fief attacks alone, at its own weakest neighbour (`$93B3`). Scored on the seed set it was not fitted on (Brier, 6000s ↔ 7000s, lost within four seasons): the strongest neighbour alone 0.1053, **the sum of all of them 0.1168 (worse)**, the strongest × how many are over the line 0.1037, base rate 0.1550.
- **Short of the line, each extra attacker counts about half.** The rule, with one neighbour over the line priced by its share, p(r) within four seasons: 0.11 at 48-51, 0.20 at 52-55, 0.25 at 56-59, 0.31 at 60-64, 0.34 at 65-69, 0.51 at 70-79, 0.61 at 80+ (same season 0.03 / 0.09 / 0.11 / 0.15 / 0.15 / 0.25 / 0.33):

  P(lost) = 1 − (1 − p(r₁)) × Π over the other neighbours over the line of (1 − b · p(rᵢ))

  The weight b fits 0.50-0.60 over four seasons and 0.65-0.70 in the same season. Held out it scores 0.1036 (same season 0.0664), level with the strongest × count table (0.1037 / 0.0666) on one parameter. Treating the attackers as independent (b = 1) overstates the loss and the strongest alone understates it:

  | over the line | observed | b fitted | independent (b = 1) | strongest alone |
  |---|---|---|---|---|
  | 2 | 0.432 | 0.427 | 0.492 | 0.349 |
  | 3 | 0.557 | 0.545 | 0.651 | 0.390 |
  | 4+ | 0.615 | 0.662 | 0.789 | 0.422 |

- **It is a fresh conquest's problem.** Over all 612,184 seasons our fiefs started with an enemy neighbour (not sending an army), one under every line was lost under 0.1% of the time (475,792 seasons). Over the line, the loss a season was 0.007 / 0.029 / 0.149 by the strongest share (48-55 / 56-65 / 66+). More neighbours over the line did not raise it (at 66+: 0.20 with one, 0.13 with two, 0.11 with three or more), and the count scores no better than the strongest alone (Brier 0.00527 vs 0.00529).

**Why 55% of conquests come in short.** Of the 22,925 conquests with any enemy neighbour, 55% are short of the full line (every neighbour, the defender's own fiefs too). Short ones were lost 37% of the time and the rest 2.4%. There are three sources:

| prize | conquests | short of the full line | survivors / line (median) | lost when short |
|---|---|---|---|---|
| not a capital | 12,408 | 0.62 | 0.82 | 0.38 |
| a lord's last fief (capital) | 4,712 | 0.71 | 0.68 | 0.42 |
| a capital whose lord holds more | 5,736 | 0.26 | 1.51 | 0.27 |

- **The line leaves out the defender's own fiefs.** With `HOLD_ALL` off (`expand.py:1676`), `hold_line` counts only third clans. 4,696 conquests (18%) held against every third clan but were short against the defender's own neighbouring fiefs. 40% of those were lost, nearly all (39%) to the defender. The largest "third party" is the second one.
- **Footholds keep a quarter** (#155). Against a lord's last fief, the keep table overstates the survivors.
- **The send aims at the line in expectation** (`send = h / keep + 1`, `expand.py:1723`), so battle variance alone leaves some prizes short.

**What it prices.** The hold line needs no change in its form for more neighbours. What needs changing is its inputs (every neighbour, the foothold keep, a margin for variance) and the price of going in short, from the formula above. #70 (`HOLD_ALL`) and #155 (`STRIKE_ODDS`) each enforced part of this and lost time rather than gaining wins, and #156 says the clock is what beats a winning position. So a short strike is a trade, not a mistake: P(lost) × what the loss costs (the prize's harvest share and the survivors) against the seasons a full strike waits.

**Next:** score strike against wait with V = P(win | age, harvest share) (#156) and this P(lost). Then race only the options it favours. (**#158** prices it.)

### #156 — The economy is the harvest: the Economic Index misread the sim, our fiefs out-harvest the AI's, and the board's harvest share is the position (Chris, 2026-12-15)

Chris, on the viewer's board: *Echigo's bar never seems to grow in economy ... Yamashiro and Iga show 0 economy end of game.. makes no sense.. maybe we are reading figures incorrectly?* Then: *harvest is the proper measure of economy, this might be why some of our figures are off.. so lets clean up and retest.*

**Why the index misread.** ∛(town × output × wealth) is Chris's measure from his Tokugawa playthrough. The planner develops by the peasant shortcut (#36): Give raises wealth and loyalty, the harvest's base, which feeds both gold and rice; town feeds only gold and output × dams only rice, and each is capped at the header. So the planner never builds town or output. Echigo (s6002) ends at town 48 and output 36, with wealth and loyalty at its 1,980 header: an index of about 150 of 2,000, while it harvests 1,579 gold and 1,567 rice. A battle razes the defender's town (town-chaos, `$9DA8`), so a conquered fief's index reads 0. The AI builds town and output (`effect_send`, `$B3FB` / `$B4B7`), so the index favoured the AI by construction.

**The measure** (`forecast.harvest_yields`): every fief's gold and rice from `game.harvest_fief` on the board as it stands (the marks re-seeded as at Summer, mean rolls), each at most the header, before the treasury's cap. It replaces the index in `long_game`'s yearly rows (now 12: the harvest per own and per AI fief, our share of the board's harvest, the largest rival clan's share), in `STRIKE_ODDS`'s `ODDS_ECON` gate and in the viewer's board. `replay` checks a replay against its race row on the game state (`yr[:8]`), so the older rows still check.

**The retest** (the #151 preset on the skill-3 bench, 1,920 games; `traces/refill/h156.jsonl`, `econ156.py`, `econ156b.py`). Every game reproduces its `s3_141` row: the outcome and the yearly state 1,920 of 1,920, 921 won.

| ours over the AI's, per fief (median of the living) | year 0 | 2 | 5 | 10 | 15 | 20 | 25 | 30 |
|---|---|---|---|---|---|---|---|---|
| Economic Index | 0.81 | 0.78 | 0.72 | 0.57 | 0.60 | 0.63 | 0.62 | 0.61 |
| harvest | 0.92 | 1.23 | **1.97** | **2.31** | 1.88 | 1.65 | 1.45 | 1.27 |

- **The economy is not the wall at skill 3.** Our fiefs out-harvest the AI's from year 2, about twice from year 5. #59's *0.71 → 0.46* and #61's econ column read the index. Those were older players, and the current preset is what was remeasured, so they stand unsupported rather than refuted. The AI closes after year 10 as its fiefs mature (a fief's harvest stops at twice its header).
- **The board's harvest share is the better position measure.** Scored on the seed set it was not fitted on (6000s ↔ 7000s), the Brier score is 0.224 for age alone, 0.154 for age × fiefs held, and **0.147 for age × harvest share**. Adding fiefs held, or the largest rival's share, to the share adds nothing (0.148). With 2 fiefs, the win rate is 0.34 at a 10-20% share and 0.60 at 20-30%. With 5-8 fiefs, it runs 0.25 / 0.46 / 0.63 / 0.74 / 0.92 from 20-30% to 60-70%.

| P(win) by age (rows) × our share of the board's harvest | 0-10% | 10-20% | 20-30% | 30-40% | 40-50% | 50-60% | 60-70% | 70-80% | 90-100% |
|---|---|---|---|---|---|---|---|---|---|
| 30 | .49 | .72 | .90 | .99 | 1.00 | | | | |
| 40 | .14 | .39 | .67 | .85 | .93 | .98 | 1.00 | 1.00 | 1.00 |
| 45 | .05 | .23 | .45 | .73 | .86 | .94 | .99 | .99 | 1.00 |
| 50 | .00 | .09 | .27 | .47 | .74 | .87 | .94 | .97 | .98 |
| 55 | .00 | .01 | .11 | .24 | .47 | .73 | .83 | .93 | .98 |
| 60 | .00 | .00 | .01 | .05 | .12 | .22 | .36 | .45 | .87 |

- **Chris's winning position holds, and only the clock beats it.** 1,307 games passed 50% of the board's harvest; 921 won, and 384 of the 386 losses are the lord dying (1 invasion, 1 riot). Won games unify a median 10 years after passing it (quartiles 8 / 13), holding 7-8 fiefs when they pass it (Chris's model game: about 12-14 years from 9-10 fiefs). Won, by the age it was passed: 40 or under 0.99, 45 0.92, 50 0.87, 55 0.70, 60 0.32, 65 0.08.

**The viewer** (Chris: *Mikawa invaded Shinano on t1.. 86 to 87 ... Mino was not attacked! even from Owari when it was 186 to 53*). The board is the season's start, and the ROM shuffles the turn order each season. In Spring 1560 (Echizen s6010) Kaga changed hands three times: Shinano sent 63 of its 87 men into Kaga, and Mikawa then took Shinano's 24 with 59 (71%: the AI-against-AI test, share > 70 + rng(skill × 3), and a coin). Owari aims at its weakest neighbour (`$93B3`), not its best odds, and needs the military pass (9 in 10), the share test (7 in 9 at 77%) and a coin: about one season in three at 186 to 53. By Summer, Mikawa was weaker than Mino, so Owari hit Mikawa. The board now numbers each season's battles in the order fought and lists them under the map with both sides' men.

**Retakes** (Chris: *taking a fief only if you can hold it and only if you can still protect home is correct* ... *the RTS formula is based on 1v1 and does not take into account n > 3*; `traces/refill/retake.py`, the bench's 1,920 replays, 26,085 won attacks). About one conquest in five is lost within a year, at every stage (kept 0.79-0.84). With one fief held, 14.5% go to a third clan and 4.2% to the clan we took it from. Men lost per defender rise from 1.48 to 1.78 at 13+ fiefs. After a failed early attack, a third clan takes the target within a year 81% of the time (31 cases). `hold_line` counts each enemy neighbour of the prize one at a time, as it stands, at the AI's 47% line. It misses their growth over the year, two attackers in a season, and the fiefs we drain to send the army. (**#157:** the line, once met against every neighbour, holds whatever their number. The losses are conquests short of it: the defender's own fiefs left out of the line, footholds' low keep, and variance. Short of it, each extra attacker adds about half.)

**Next:** the value function's economy axis is the harvest share (V = P(win | age, share)); a per-battle RTS rule priced against everyone who can collect the losses, not just the target's owner; `STRIKE_ODDS` with its gate on the harvest.

### #155 — Strike odds: capitals need 3.5×, and footholds keep a quarter; enforcing it loses time, not battles (Chris, 2026-12-14)

Chris, on #154: *I think we need to include morale and skill into the odds as well as make sure our attacks work as planned instead of sending short. A bad attack is costly, and this cost matters a lot early to mid game, not so much late game when we are already out-econ everyone.* And on the late game: *if your economy is 2x your enemy, you can lose 2x as much stuff and still be even! ... this rule is good to make sure early/mid attacks go well, but it might lose games to old age if applied to lategame battles where we would struggle to get good odds.*

**The real odds**, from the #151 preset's 28,497 skill-3 attacks (`traces/refill/realgrid.py`, `realgrid2.py`):
- **Capitals are the misfires.** 54% of attacks hit a capital (a daimyo-led defence). Capitals at a men ratio of 2.5-3 won 0.98 / 0.90 / 0.77 / 0.74 / 0.73 / 0.67 by the defender's morale lead (< −50, < 0, < 50, < 100, < 150, more); at 3-3.5, 0.98 / 0.95 / 0.84 / 0.87 / 0.82 / 0.47; from 3.5, 0.98-1.00. Other fiefs won 0.94-1.00 at 2.5-3 at every lead: the charge's 2.0 × skill_scale (2.86) holds for them.
- **Skill does not move the win.** It shaves the survivors by about 10%.
- **Footholds keep a quarter.** A lord's last fief (9,129 attacks) keeps 0.26 / 0.35 / 0.44 / 0.54 / 0.78 of the men sent at ratio 2.5 / 3 / 3.5 / 4 / 5+, against 0.52 / 0.60 / 0.65 / 0.72 / 0.85 for a lord of 2+ fiefs. The planner's keep table reads the ratio alone.
- **The battle lab** (`statlab.py`: 33,600 charges on the sim's battle map with set skill and morale) matches the real wins. Its targets are each lord's only fief at the start, and it keeps 0.25 at 2.5-3, the real last-fief figure.

**The switch** (`expand.py`, off): `STRIKE_ODDS`. A capital needs 3.5× its men (3.0× when our morale leads its by 50). A last fief's survivors are the keep × the measured last-to-others ratio, so the hold check sees the foothold. `ODDS_ECON` (an int percent) turns the rule off once our Economic Index (the sum over our fiefs of cbrt(town × output × wealth)) reaches that share of the target owner's; 0 keeps it on all game. (**#156:** the race below gated on the index; the gate now compares harvests.)

**Race** (skill 3, against HE). It was stopped by low memory at 960 games (SO, seeds 6000:20) and 828 (SO0):

| arm | games | wins | z | unified, both won | 2nd fief | lord died | invasion |
|---|---|---|---|---|---|---|---|
| SO (off at 2× econ) | 960 | −13 | −0.90 | 0.34 y later (z +0.95) | 0.25 y later (z −3.15) | 343 (HE 327) | 165 (165) |
| SO0 (always) | 828 | −19 | −1.54 | 0.31 y later (z +0.80) | 0.28 y later (z −3.19) | 294 (273) | 154 (154) |

- **The first slice misled.** At 192 games, unification came 0.63 and 1.21 years sooner. That did not hold.
- **The cost is time.** The 3.5× need binds at the first conquest, which is nearly always a one-fief lord's capital, and only 29 of 1,920 HE games lost an attack before it. The 2nd-fief delay alone predicts −6 wins (`camp_second.py`, 2.54 points a year); the rest is later conquests, and every extra loss is a lord dying.
- **Chris's 2× switch helps a little.** SO0 (strict all game) is worse than SO, as his RTS rule predicts, but the difference is within noise.
- **Not measured:** whether the footholds fell. That needs replays of SO.

**So:** refusing a capital strike until 3.5× costs more seasons than the lost footholds cost. Not promoted. The candidates: exempt the first conquest (first strikes rarely fail), and price the foothold in the hold check without raising the capital's win need.

### #154 — Planning or variance: misfires are the strike's size; the strike's season is biased by lead and scattered (Chris, 2026-12-14)

Chris, on #153: *I don't want to give up on the war gold. The real question is if this is inaccurate planning or just high variance. All these things point to wasted gold: extra upkeep, a war fund that isn't used, but we cannot convert ... it looks like this run we misfired a bit too often.*

These figures come from the #151 preset's 1,920 skill-3 replay records (#152's cache, all reproducing their rows). The scripts are `traces/refill/misfire.py` through `misfire4.py`.

**Misfires are planning.** Our attacks: 28,319, of which 92.1% won.
- Strikes priced by a MIRR line within the year: 16,050. Every one priced at pw 0.99 or more (mean 0.994), and **0.901 won**. Dice cannot make 0.6% into 9.9%. #145 measured this (skill 3's odds 14 points high) and #146 traced it to the defender's morale lead (`PWIN_MORALE`, off: it priced the odds right and moved no decision).
- **The losses are the strikes sent at the line's send.** By the turn's own line to the target, all attacks:
  - Sent 1.00-1.05× the send: 12,877 attacks, won 0.876, and **1,130 of the 2,234 losses**. In 11,237 of them the War could have sent 10% more (warcap), and those won only 0.848. Where the War cap held the strike to the send, 0.936 won.
  - Over 1.05×: 0.97-0.998 at every morale of ours.
  - Under 1.00× (opportunistic): 0.93-0.96.
- **The defender's bribe gate is not it.** With its visible terms shut (the defender's gold ≤ its men, or its men over half ours), the at-send strikes still win 0.822.
- **The at-send losses grow with the game:** 0.964 won in years 0-10, 0.944 in 10-20, 0.898 in 20-30, 0.825 from 30.
- **Repeated misfires:** a target lost to 3 times in a game 69 times, 4+ times 117 times, in 1,920 games. Before the first conquest only 29 games lost an attack, so misfires are a later-game cost.
- **So:** the planner sizes the strike to its line and sends exactly that while it holds more. #146's open lever (*send more, or Give to the men, whichever raises the odds for less*) is still unbuilt, and these figures size it: half the lost attacks.

**The strike's season is both biased and scattered.** These are the campaign's army plans (k 0) made before the first conquest: 4,782 plans, scored against the fief's first strike at any target.

| the plan's lead | plans | error, mean | sd | struck sooner |
|---|---|---|---|---|
| 0-4 seasons | 432 | +3.4 | 4.2 | 0% |
| 4-8 | 706 | +1.4 | 5.0 | 37% |
| 8-12 | 948 | −0.5 | 6.2 | 57% |
| 12-20 | 1,598 | −3.2 | 7.6 | 71% |
| 20+ | 1,098 | −11.3 | 10.5 | 88% |

- **The bias depends on the lead.** Long-range plans are pessimistic (the line's drift), and a strike planned within the year comes nearly a year late. The bias is correctable.
- **The scatter is not.** It is 4-10 seasons a plan. A War fund held from the first army buy sits about a year on average, and that is the price of the 66% of strikes that come under the line (#153).
**Chris's run was hold failures, not lost battles** (Echizen s6010 d0, skill 3). Omi won Iga four times, and each time the prize was left COMING and retaken within a season. The fifth strike, from Yamashiro in Spring 1583, held.

| strike | Omi before (men, gold, morale) | War cap | plan: send, kept, ph | sent | left | retaken by |
|---|---|---|---|---|---|---|
| Fall 1575 | 443, 715, 52 | 443 | 271, 184, 0.96 | 199 | 28 | Iseshima, Winter |
| Spring 1577 | 559, 333, 128 | 333 (gold) | 332, 169, 0.96 | 333 | 57 | Yamato, Summer |
| Spring 1578 | 431, 193, 114 | 193 (gold) | 221, 137, 0.96 | 193 | 69 | Yamato, Summer |
| Fall 1582 | 240, 1,353, 61 | 240 (men) | unpriced (line short 227) | 165 | 43 | Yamato, Winter |

Iga's garrison trained to skill 1,095 against Omi's 59 in 1575. In the battle, the side ahead gets 3% of its men per 100 points (ch. 17), so the survivors were a fraction of the plan's.

**Across the 1,920 games:** 3,626 won strikes were not held a year (14.1%), against 2,234 battles lost, in 1,238 games. predlog's `held` (owned four seasons on) also counts a prize lost and retaken within the year as held, as in Spring 1577, so this undercounts.
- **The hold odds are high at the top.** ph 0.95-1 predicted 0.964 and held 0.912; ph 0.90-0.95 predicted 0.927 and held 0.814.
- **The survivors are skill-blind.** The keep table reads the men ratio alone. Survivors against the plan's kept (`holdwhy.py`), by the defender's skill lead:

| skill lead | strikes | left / kept, median | held |
|---|---|---|---|
| under 0 | 147 | 1.40 | 0.925 |
| 0-200 | 583 | 1.54 | 0.911 |
| 200-500 | 1,726 | 1.09 | 0.886 |
| 500-1,000 | 5,213 | 0.91 | 0.890 |
| over 1,000 | 6,608 | 0.76 | 0.847 |

  The planner's ph does not move with it: 0.86 to 0.90. The morale lead barely moves the survivors (0.79-0.96).
- **Under-sending:**
  - Under 0.8× the plan's send: 2,032 strikes, survivors 0.44 of the plan's, held 0.740 against ph 0.937.
  - 0.8-1.0×: 2,206 strikes, held 0.856-0.866.
  - 1.05× or more: 0.914-0.923.

  30% of priced strikes go under their own send. The causes, in Chris's run: the split (Fall 1575, 199 of a 443-man War cap); a gold-short War cap (1577, 1578); and men short with 1,353 gold unspent (1582).

### #153 — Just-in-time War gold loses: the strike comes before the line, and the War's gold is what lets it go (Chris, 2026-12-14)

Chris, on #152's census: *It makes sense to keep enough gold to strike, but in most of these cases we are not striking yet so the gold does not fulfill a purpose. A head start on the first conquest means an easier path down the road.* His model: *use gold to grow up to point X, switch over to use all the gold to buy only men in order to reach strike army level, then account for the last strike turn to make sure we have enough to actually do the strike.* And: *I do not see any difference between a "strike" and a planned "campaign".* No gold growth on hire turns (rice still grows).

**The switches** (`expand.py`, off):
- `CAMP_BOOM_PURE` (JB): while the campaign plans boom for a fief, the ladder's attack-line hires stand down (strike_plan's save and empire_move's striker). Boom years boom, as the projection plays them.
- `CAMP_WAR_LATE` 1 (JA): an army buy keeps the War's gold only when it completes the line. Otherwise all but 20 gold goes to men. The rule applies in play and in the projection.
- `CAMP_WAR_LATE` 2 (JG) instead grew the War gold until the last buy. It was stopped at 547 games (-16) on Chris's no-gold-growth rule.
- Echizen s6010 (skill 3): JB removes the 1565-66 strike hires (67 and 51 men, each keeping 173-175 gold for the War) in the campaign's boom.

**Race** (skill 3, 1,920 games, against HE, the #151 preset):

| arm | wins | z | unified, both won | 2nd fief | old age |
|---|---|---|---|---|---|
| JB | -3 | -0.15 | -0.02 y (z -0.07) | 0.07 y later (z -1.08) | 653 (HE 649) |
| JA | -18 | -0.87 | 0.99 y later (z +3.84) | 0.32 y later (z -5.30) | 669 |
| JAB | -22 | -1.08 | 0.15 y later (z +0.50) | 0.45 y later (z -5.34) | 672 |

**Why JA is later.** 150 random pairs were replayed, all reproducing their rows, with the campaign fief's turns logged. In the 126 pairs where both arms conquered, JA's first conquest came 3.35 seasons later: later in 69 pairs, the same season in 36, sooner in 21.
- **The strike comes before the line.** 66% of HE's first conquests struck with the striker under the campaign's line, at a median 0.92 of it. best_attack fires when the target is beatable. The line is the planner's pessimistic number, and the season it is beaten cannot be dated.
- **The War sends min(men, gold).** Take the 69 pairs where JA was later, at HE's strike season. In 60, JA's gold was under the men HE sent. In 52 of those 60, JA had as many men as HE. JA had the army and lacked the War gold.
- **Example:** start 10, s7015.
  - HE, Fall y10: 371 men, 1,101 gold, line 550. It bought to 492 men, kept 254 gold, and struck in Spring y11.
  - JA: went from 393 to 520 men and kept 26 gold. It conquered in Spring y14.
- **The plan agrees, so JA boomed longer.** The army began later in 33 of 124 pairs and sooner in 5. At f1 s6015, Fall 1565, the army-now projection strikes in 17 seasons when the War gold is kept, and in 21 under JA, so JA's plan boomed one more year. In the projection:
  - Each army Fall's harvest is 30-60 gold smaller, the upkeep (half a gold a man) of men bought earlier.
  - The completing buys chase the line's drift and eat the gold left: 220, then 162, then 93.
  - The bigger buys dilute morale, which costs a Fall spent on morale.
- **JB is neutral.** The ladder's strike and attack hires in the campaign's boom years cost nothing measurable.

**So the War gold has a purpose before the strike.** It is the option to strike the season the target becomes beatable. Just in time belongs to the campaign's boom-to-army switch, not to the War gold. Not promoted. JB is a coherence choice (strike = campaign) and would need skill 2 and the holdouts.

Probes (gitignored): `traces/refill/jit_probe.py`, `jit_stats.py`, `jit_proj.py` and `jit_show.py`. The probe's first tally was wrong because a pool worker plays several games, and the hook of one game also logged the next game's turns. It now unwraps after each game.

### #152 — The striker's wait: half the seasons between conquests are a shortfall over a treasury; the hire price climbs 0.35 gold a man a year (Chris, 2026-12-14)

Chris (#151): *I still don't think we have logistics right as it requires timing and planning.* On the census proposed: *that is a good census of logistics ... probably better than my overly detailed nitpick of a single run!* Then, on Echizen s6010 (skill 3) in the viewer: *could we have delayed the partial hires in order to use that to boom instead, and then full hires until predicted rate? what we lose in army cost we more than make up for in the better economy?*

**The tool**, `na1sim.wait` (new):
- It reads replay records: all 1,920 skill-3 games of the #151 preset, every one reproducing its race row.
- For each attack of ours (S on T), the gap is every season since our previous attack. Each season gets one cause from S's turn: S's men, gold and hire rate at the turn's start, and its line to T.
- `trace` now records every target's line and the turn's start state and hire rate. Play is unchanged. The replay cache's code hash skips `wait.py`.

**The first attack** (1,578 gaps): 49.5 seasons on average. The striker is short with no gold for 62% of them, and over a treasury for 28%: the one-fief economy.

**Every later attack** (26,741 gaps, 145,200 seasons): 5.4 seasons a gap.

| cause | share | seasons a gap |
|---|---|---|
| short: the hire costs over a treasury (S's header of gold) | **48.5%** | 2.63 |
| the strike | 16.5% | 0.89 |
| short: S had the gold, its turn did something else | 6.3% | 0.34 |
| short: no gold in the empire | 5.6% | 0.30 |
| short: the line is over S's men cap | 4.8% | 0.26 |
| short: the gold was in our other fiefs | 4.7% | 0.25 |
| ready: Summer (no War) | 3.9% | 0.21 |
| ready: a blocker, the plan's timing, a fief not quiet, no turn, T not a target | 9.7% | 0.52 |

- **Small empires wait longest.** A gap is 10.5 seasons at 2-4 fiefs (47% of the seasons), 5.35 at 5-8 and 2.9 at 9+. Over-a-treasury seasons are 5.7 of the 10.5.
- **Over a treasury is mostly the striker's gold, and often the gold existed.** In 57% of those seasons S held under half a treasury, and its turn grew (48%) or did something else (30%). In 63% the rest of the empire's gold over 20 could have filled S's treasury: 24.7% with S under half, 38.4% with S at half or more. That count ignores those fiefs' own lines and the distance. Other fiefs fed S (Move, hire-move or Send) in only 34% of those seasons, and 0.15 Sends a season were refused.
- **The striker's early hires** (Chris's question):
  - Before the first attack, the striker hires 495 men a gap. 48% of them come three or more Fall harvests before the strike, and their upkeep before it (half the men in gold and in rice each Fall) is 30% of their hire gold again.
  - By rule: the campaign's hires are 65% of the men, with 17% upkeep (32% of them three or more harvests early). The defensive Fall and secure hires are 19% of the men, with about 90% upkeep (96% early); they buy safety, not the strike.
  - After the first attack it is small: 92 men a gap, upkeep 7% of the hire gold.
  - Each hire keeps about the War gold: 236 gold left against a send of 363 before the first attack, 524 against 623 after.
- **The hire price climbs all game.** As hired: 3.3 gold a man in 1560-64, then 5.3, 7.0, 8.8, 10.7, 12.5 and 14.4, up to 23 in the 1610s. The cartridge rolls the rate once a year: `pct_op(((year−1560)//2 + 2)·10 + rng(51), 70)`, $9214. That is 3.15 + 0.35 a year gold a man, plus that year's random 0-3.5, and +0.1 a man after every hire by anyone (`cycle_economy_rate(4)`). The formulas appendix said it re-rolled every turn; corrected.
  - So deferring a hire a year costs 0.35 gold a man, saves 0.5 gold and 0.5 rice of upkeep, and leaves the gold growing in the meantime.
  - The year's roll is ten times the drift, so buying in the cheap years is a lever.

**Candidates** (Chris to choose):
- (a) fill the striker's treasury from the empire's spare gold when its shortfall is over a treasury: the logistics;
- (b) just-in-time hires before the first strike, with cheap-year buying (the plan's strike date was right in Echizen s6010; #145 measured how far re-plans move it);
- (c) #115's `GIFT_RESERVE` again, on the full bench (Echizen's Summer 1561: a COMING fief gave its gold through `depot_gift`).

Echizen s6010's own turns:
- the opening's split tax was #149's order, and gifts before the raise were +2 of 160 there at skill 3 (z +0.26);
- Spring 1561's rice to the men was #95's striker-morale rule (morale 54 after the plague, the hire floor 55);
- the Summer 1561 gold gift came from `depot_gift`, which does not check COMING.

Scratch: `traces/refill/wait152_s3.json` and `.log`; replays in `traces/replay`.

### #151 — The empty depot next to the striker hires; rice to the men at the exact cap is null (Chris, 2026-12-11)

Chris: *depot hires might help slow or prevent regressions like this especially if they are 1 fief away, but they are probably better served to wait and send later if farther away.. this is the 1 vs 2 fief depot rule again.*

- **The rule was already there.** With `HIRE_MOVE` (on in the preset), `_hire_for_striker` has an adjacent SAFE donor hire the striker's shortfall and Move the men the season after. It refused any donor under `MORALE_FLOOR` (55), whose gold raises morale instead. An empty fief's morale reads 0, so an empty depot never hired. `clamp_spend` exempts empty fiefs from the same test (`or not men`); this rule did not.
- **How often** (the 22 #149 viewer games, OA): of 718 striker-short seasons, 158 had an empty adjacent depot holding 120+ gold, 218 depot turns and 287,411 gold in all. Their turns: send 88 (many refused), refused or idle 80, and hire 15, move 16, give 19 by other rules.
- **`HIRE_EMPTY`**: a donor with no men passes the morale test. Recruits enter at morale 52-55 whatever the fief read (§7 of the formulas), and an empty fief has no one to revolt. Two steps out the depot still sends.

Raced against OA, on the bench (1,920 games an arm at each skill) and on the holdout (seeds 8000-8019, 960 games; the skill-3 holdout `ho3_151.jsonl` is new). M1 is #150's fill at the exact cap (MORALE_FILL 1, NEAR_CAP 0). A negative year is sooner:

| arm | skill | bench won (z) | bench unified, y (z) | holdout won (z) | holdout unified, y (z) |
|---|---|---|---|---|---|
| HE | 2 | +2 (+0.53) | **−0.20 (−3.45)** | +5 (+1.68) | **−0.35 (−4.92)** |
| HE | 3 | +4 (+0.28) | −0.23 (−1.51) | +15 (+1.60) | 0.00 (0.00) |
| M1 | 2 | −4 (−1.16) | −0.01 (−0.28) | | |
| M1 | 3 | +4 (+0.30) | +0.03 (+0.29) | | |

- **HE.** It changes the course of 1,674 of 1,920 games at skill 2 and 1,318 at skill 3, and the second fief in none (depots come later). Wins are up or flat and unification sooner or flat in all four slices. On the skill-2 holdout every start comes sooner. Old-age losses fall 15 → 11 there and 346 → 329 on the skill-3 holdout. Invasions and revolts do not rise.
- **M1 is null.** It changes 204 games at skill 2 and 818 at 3. #150's fill gain came on the fiefs NC newly counted as full, where it won back part of what NC cost. Chris: *the morale boost wins more, and probably quicker, but there isn't enough of an impact to see gains. also, it is usually a thing that happens when the game is already won.*
- **This is not the logistics plan.** The hire fires whenever the striker is short, with no timing. Chris: *I still don't think we have logistics right as it requires timing and planning. but having more men both opens up more options and protects against disaster.* The timed hire and Sends stay open.

**Promoted:** `HIRE_EMPTY = True` (module default; it acts through the preset's `HIRE_MOVE`). The default reproduces HE's rows 48 of 48 at each skill. **The preset is now #151: 1,721 of 1,920 (89.6%); holdout 855 of 960 (89.1%); skill 3, 921 of 1,920 (48.0%); skill-3 holdout 458 of 960 (47.7%).** Its rows are arm HE in `traces/refill/base141.jsonl`, `s3_141.jsonl`, `ho141.jsonl` and `ho3_151.jsonl`; a race against the preset pairs with HE there. Replays of OA rows need `@expand.HIRE_EMPTY=0`.

**The viewer** (NA1 Game Viewer, republished) now holds the #151 preset's games: 22 picks from the HE rows (won 4, old age 4, invaded 3 at each skill), Yamashiro s7006 at skill 3 under #151, #149 and #144 (unified 1587, 1592 and 1603), and #145's five boards under #151. All 30 replay their race rows (the two older copies checked by hand against their OA and CY rows). Cases: `traces/refill/viewer151_cases.json`.

Scratch: logs `he3_*.log`, `he2_*.log`, `heho2.log`, `heho3.log`; smoke files `smoke151*.jsonl`.

### #150 — A full fief's spare rice: the last 1% of growth is not free; rice to the men on top of it wins time (Chris, 2026-12-11)

Chris, on Yamashiro s7006 (skill 3), Spring 1580: *2 gives of 1 rice to grow already capped fiefs! ... these "extra rice" turns might be best to feed morale ... even training would have been better here!* And, before the race: *I dont expect this to test too well ... probably only has like a 3% to 5% MIRR.*

Two switches in `policy.py`:
- `NEAR_CAP` (percent of the header): `full()` counts a fief as full when (wealth + loyalty)/2 is within that percent of its header. It replaces the exact-cap test in three places: `depot_gift`'s refused Give, reaction's Summer split (the rice goes to the men if full, else to the peasants), and reaction's Spring gold gift (skipped if full). So NC = 1 stops the 1-rice Gives, and also those fiefs' last gold and rice gifts.
- `MORALE_FILL`: a full fief with men, morale at or under 100 × skill and rice over its feed gives the spare rice to its men, just enough to pass the line (`_guard_least`), else all of it. It runs as the last turn before Train. At 2 it gives only the rice the coming harvest would clamp away at the header.

Raced on the full bench (1,920 games an arm at each skill) against OA (#149). NC = NEAR_CAP 1; N1 and N2 = NC plus MORALE_FILL 1 and 2. A positive year is later:

| arm | skill | won vs OA (z) | unified, years (z) | second fief |
|---|---|---|---|---|
| NC | 3 | −20 (−1.14) | +0.05 (+0.27) | same (z −1.06) |
| NC | 2 | −7 (−1.46) | **+0.26 (+4.34)** | same |
| N1 | 3 | +13 (+0.71) | **−0.48 (−2.31)** | same |
| N1 | 2 | −3 (−0.69) | +0.05 (+0.83) | same |
| N2 | 3 | −7 (−0.39) | −0.44 (−2.00) | same |
| N2 | 2 | −3 (−0.65) | +0.07 (+1.17) | same |

The fill's own effect, against NC (the same cap):
- N1: skill 3 +33 won (z +1.94), unified 0.60 y sooner (z −3.04); skill 2 +4 (z +0.82), 0.20 y sooner (z −3.46).
- N2: skill 3 +13 (z +0.77), 0.71 y sooner (z −3.47); skill 2 +4 (z +0.85), 0.19 y sooner (z −3.48).

Readings:
- **The last 1% is not free.** Treating a fief within 1% of its header as full costs 0.26 y at skill 2. Not traced: NC moves three branches, not just the 1-rice Give, and which of them costs the time is untested.
- **Rice to the men pays where the fief is full.** On the same cap the fill brings unification 0.2-0.7 y sooner at both skills. That is Chris's prediction: a few more men at the next conquest. The skill-3 win gain is at the edge of noise.
- **None of it touches the second fief.** Full fiefs come after the opening.
- **Not promoted.** N1 against OA nets the two effects. The clean arm is the fill at the exact cap (MORALE_FILL 1, NEAR_CAP 0), raced in #151.

**Chris's question: would more morale have held Yamashiro s7006's 1587 regression?** Not by itself. The chain:
- the first wave lost a fight priced at 0.69, and a lost attack's survivors, rice and gold garrison the defender ($E03C);
- the second wave, pledged with the first, attacked with no re-check, by design (#80);
- the interior fiefs had been emptied to feed the striker;
- the fed target, Musashi, then held 610 men next to Echigo's 345.

The wave plan prices every man a lost attack costs, but not what the fed target can do next. That loss branch is where to look if regressions are worth chasing.

Scratch: arms NC, N1, N2 in `traces/refill/s3_141.jsonl` and `base141.jsonl`; logs `nc3_*.log`, `nc2_*.log`.

### #149 — The opening's rules on every start: one Give for morale and the early tax win Yamashiro; gifts before the tax spend the hire (Chris, 2026-12-11)

Chris: *let's race them and see what pops up ... it is likely it won't affect all of the starts as Yamashiro was special.*

#148's three rules, as switches in `expand.py`:
- `GUARD_PICK`: the morale guard prices each Give on a held copy and makes the one that reaches the guard (50), sized to just reach it: the rice over the men's count if it does, else the gold over 20; if neither does, the larger gain.
- `TAX_UNDER_LINE`: a one-fief start with loyalty under 45 (riot-eligible) and morale at 45 or more (no revolt) raises the tax to the cap in Spring or Summer.
- `TAX_AFTER_GIFTS`: from Fall to Spring, a fief under the tax cap whose (wealth + loyalty)/2 is under its header gives the peasants everything spendable before the tax rung (the gold over the reserve, else the rice over the army's feed).

They raced on the full bench (12 starts × 40 boards × 4 dice, 1,920 games an arm at each skill) against the preset (#144, CY):
- OA = GUARD_PICK + TAX_UNDER_LINE. On draw 0, GUARD_PICK alone scored 218 against the preset's 298: the Summer turn it frees went to a gift that pays in 1562. With the tax it scored 443.
- OB = OA + TAX_AFTER_GIFTS.

| arm | skill | won vs preset (z) | Yamashiro (of 160) | the other 11 starts | second fief sooner (z) |
|---|---|---|---|---|---|
| OA | 3 | +16 (+0.83) | **+19 (+2.59)** | −3 | +0.11 y (+1.49) |
| OA | 2 | +13 (+1.64) | **+15 (+2.87)** | −2 | +0.04 y (+1.56) |
| OB | 3 | +13 (+0.55) | +21 (+2.35) | −8 | +0.31 y (+2.85) |
| OB | 2 | −7 (−0.60) | +12 (+2.25) | −19 | +0.28 y (+6.38) |

- **Yamashiro is the start the rules are for.** The player's opening stats are fixed by the scenario: the same on every seed and at both skills (checked on ten). Yamashiro alone starts under both lines, at loyalty 38 and morale 36; the next lowest are Omi's loyalty of 58 and Echizen's morale of 56. So TAX_UNDER_LINE fires nowhere else, and elsewhere GUARD_PICK fires only on a capital whose morale later falls under 50. The other 11 starts net −3 and −2, which is nothing.
- **What OA fixes on Yamashiro.**
  - Skill 2: 1560 invasions 9 → 2, later ones 9 → 3, revolts 5 → 2. The seven 1560 losses the preset took and OA did not all came in Summer, with the 63 gold untouched and 17-33 of the 52 men left.
  - Traced (seed 6011): the preset's 5-rice Give leaves morale at 38. A Spring revolt's rebel battle takes 31 men, and Yamato's 48 take the fief. OA's gold Give lifts morale to 50 on turn 1, and the revolt never rolls.
  - Skill 3: later invasions 33 → 10, revolts 9 → 5.
- **Gifts before the tax reach the second fief sooner and win less.**
  - OB against OA: the second fief comes 0.23 y sooner at skill 2 (z +5.84) and 0.19 y at skill 3 (z +2.09), and unification 0.32 y sooner at skill 2 (z −2.89). The exchange rate (#142) predicts +11 and +9 games; observed −20 (z −1.99) and −3.
  - The cost is the year-one invasions. At skill 2 they rise 118 → 132, and those with 2 gold or less at the attack rise 24 → 38, the whole difference. They fall on Echizen, Hida, Suruga and Mikawa. At skill 3 the empty-treasury ones rise 57 → 78 within a total that hardly moves.
  - The gifts spend the gold the next season's threat hire needs. This is #115's finding again: 35 of 54 fallen COMING fiefs had given away the gold to hire to their line.
- **Holdout** (Yamashiro alone, boards 8000-8099, 400 games an arm at each skill, against the preset):

| skill | preset won | OA won | difference (se, z) | second fief sooner (z) | invaded later | revolts |
|---|---|---|---|---|---|---|
| 3 | 137 (34%) | **191 (48%)** | **+54 (12.6, +4.28)** | 2.66 y (+7.54) | 63 → 42 | 32 → 24 |
| 2 | 323 (81%) | **346 (87%)** | **+23 (7.0, +3.26)** | 1.20 y (+10.47); unified 1.93 y sooner (z −6.06) | 27 → 13 | 25 → 16 |

  The win gain is twice what the exchange rate predicts from the second fief (+27 and +12): the revolts and invasions it avoids are lives, not years.

**Promoted:** GUARD_PICK and TAX_UNDER_LINE (module defaults). The preset with them is OA: 48 of 48 games played with the new defaults reproduce OA's rows, which are now the base on both benches. TAX_AFTER_GIFTS is not promoted; at 2 its gold gift goes through #115's `gift_reserve` (a fief that is not SAFE keeps what its line's shortfall costs to hire, at least one hire's minimum). Raced against OA as OC (below).

**OC, the gifts through the reserve** (against OA):

| skill | won (z) | second fief | year-one invasions | old age | revolts |
|---|---|---|---|---|---|
| 2 | −21 (−1.98) | 0.02 y later (z −0.35) | 118 → 119 | 27 → 43 | 7 → 14 |
| 3 | −11 (−0.49) | **0.30 y later (z −3.20)** | 196 → 189 | 653 → 680 | 21 → 18 |

The reserve stops the year-one invasions and takes the speed with it. The second fief always comes in the one-fief phase, so its timing and the year-one invasions measure the opening rule alone. The final counts mix in the rest of the game: the rule fires on every fief under the tax cap, once in 1560 and 8-13 more times on conquered fiefs in three sampled games.

**Why the gifts before the raise lose: the drain is a percentage.** `set_tax` drains loyalty and wealth each by `pct_op(stat, Δ)`, Δ% of the stat. A raise from 20 to 55 takes 35% of both, including whatever was just given. Traced, Mikawa s6000, skill 3:
- The preset raises 20 → 55 in Spring 1560 (loyalty 76 → 50, wealth 77 → 51), hires 77 in Summer, and gives after. By Winter 1562, wealth 241 and loyalty 234.
- OC gives 39 rice first (wealth 99, loyalty 98). The Summer raise takes 34 and 33 points back, and the kept gold hires 99 in Fall. By Winter 1562, wealth 102 and loyalty 100.

OB's speed was the gold given rather than hired: the economy grew while the army waited, and the year-one invasions were the price.

**The three orders, all measured.** For a start in the 45-69 loyalty band:
- the preset's split: the largest safe raise, the gifts, then the rest;
- one jump to 55 (#103, from 59): a riot gamble, 180 against 185 of 240;
- the gifts first, then one riot-free jump (#149): the jump drains 35% of every gift.

The split is the least drain without a riot. Its second step drains only its own Δ% of the gifts between. Yamashiro differs because its loyalty starts under the line, so the riot risk is paid either way and the raise goes first (TAX_UNDER_LINE). Chris's own Yamashiro plan was also tax first, then everything to the peasants.

**The viewer** (NA1 Game Viewer, republished) now holds the #149 preset's games: 22 picks (won 4, old age 4, invaded 3 at each skill), all replaying their race rows. It also has Yamashiro s7006 at skill 3 under both openings (#144: unified 1603, second fief 1573; #149: 1592 and 1569) and #145's other five cases under the #144 player. Those six replay their CY rows year for year, under `@expand.GUARD_PICK=0 @expand.TAX_UNDER_LINE=0` (a case's own `flags`, new in `replay --cases`).

Scratch: `traces/refill/base141.jsonl`, `s3_141.jsonl` (arms OA, OB, OC), `viewer149_cases.json`, `yamho2.jsonl`, `yamho3.jsonl` (the holdout), `tr13_6011.json` (the trace).

### #148 — The opening's order: morale in one Give, the tax before the first harvest, then the peasants (Chris, 2026-12-10)

Chris, from the viewer's Yamashiro s7006 (skill 3): *a small rice give in Spring that does little when the gold give solves the problem instantly ... could we have gotten loyalty up higher first and done it in one shot? Can we run these first 7 turns on this seed with a runner that chooses all the combinations?* Then: *a riot set you back a year+, but a revolt always killed ... Noto and Yamashiro are special cases in that you have to risk something, so might as well make the best bets; otherwise the tax split rule isn't bad, but it should only apply after we have done all of the peasant gifts we can: give, tax, give, tax is silly.*

**What the preset does.** The board starts at morale 36, loyalty 38, tax 20, 63 gold, 57 rice, 52 men. Turn by turn:

| Turn | Move | Rule |
|---|---|---|
| Spring 1560 | 5 rice to men (+2) | the morale guard (#85) gives the rice above the men's count first, gold only when there is none |
| Summer 1560 | 43 gold to men (morale 52) | the morale guard |
| Fall 1560 | 22 gold to peasants | the ladder's gift rung |
| Winter 1560 | tax 20 → 39 | the ladder's tax rung, which sits ahead of its gift rungs |
| Spring 1561 | 16 rice to peasants | the gift rung |
| Summer 1561 | tax 39 → 55 | the tax rung |

So the 1560 harvest is taxed at 20 (it nets 2 gold and −9 rice). The tax rung takes the largest raise that keeps loyalty at 45 (#103) and refuses every raise while loyalty is under it.

**`na1sim.opening`** plays the preset with a scripted opening (`long_game --opening`, `policy.plan_policy`). It stops at the fief's seventh turn, our Fall 1561 (after that harvest), and scores:
- **value** = gold + rice × price + `expand.harvest_value` (the next harvest at that state);
- riots, rebel battles and the cause of any loss before the stop (a lost game scores 0).

Every plan plays the same 20 dice on the same board. The search is `hatakeyama`'s: every pair of moves for the first two turns, then the best 12 extended a move at a time to six. The menu has 17 moves: gold or rice to men or peasants (all, half, or rice keeping the army's feed); tax 55 or 40; the safe tax step; and sized Gives (just enough for morale 50, or for a riot-free raise to 55). 1,105 plans, 22,000 games, 50 minutes.

**What it found** (value over 20 draws):

| Opening | value | vs preset (se) | lost | riots / game |
|---|---|---|---|---|
| preset | 368 | — | 0 | 0 |
| all rice to men / tax 55 / then preset | 532 | +164 (8) | 0 | 0.05 |
| gold to men for morale 50 / tax 55 / then preset | 513 | +146 (13) | 0 | 0.05 |
| 45 gold to peasants (loyalty 68) / one riot-free jump to 55 / then preset | 390 | +22 (49) | **5** (3 revolts, 2 invasions) | 0 |
| gold to men for 50 / rice to peasants keeping the feed / then preset | 390 | +23 (9) | 0 | 0 |
| gold to men for 50 / all rice to peasants | 0 | — | **all** (the army starves at the 20% harvest; invaded with no rice) | — |
| **search best:** all rice to men / tax 55 / gold to peasants to loyalty 45 / all rice to peasants (Winter) / preset | **562** | +194 | 0 | 0.05 |
| Chris's: gold to men for 50 / tax 55 / all gold to peasants / rice a third each Winter, Spring, Summer (the feed kept) | 557 | +190 (18) | 1 | 0.05 |

- **The revolt kills and the riot does not.** Every tax jump made after morale was fixed saw 1 riot in 20 games and lost none. Loyalty sits at 26 for about a season; the Fall gifts bring it to 90-100 by 1561. Loyalty first leaves morale at 36 for three seasons and loses 5 of 20.
- **Morale with the rice, keeping the gold.** It works because the tax jump makes the 55% harvest cover the upkeep (without the jump, the same Give starves the army). So the morale guard's preference for rice was not the mistake. Its reserve of rice equal to the men's count was: it gave the 5 rice above it.
- **Keep some gold in Fall.** Chris's plan gives all of it to the peasants and loses draw 10, where a Winter attack costs every version about 25 men. The preset and the search's plan hired with the Fall gold; Chris's had 29 men left when Omi came with 73. Chris: *this all assumes I won the setup coin flips not to get invaded*: the planner has no reset, so the gifts must yield to the threat hire.
- **The harvest pays on marks** (#54, ROM-checked): the lower of the Summer snapshot and the Fall value. A Spring gift pays this Fall, a Summer gift next Fall, and a raise's drain before the harvest lowers it. So the preset's give-tax-give-tax keeps its Spring gift out of the Winter raise's drain. All the gifts then one raise drains everything once and saves a turn.
- **The tax's discrete math.** `pct_op` floors, so a raise under 10 points costs `⌊Δ·⌊loyalty/10⌋/10⌋`. At 45-49, two points are free (Chris's *53 → 55 for free*). The rung's 5-point minimum (#101) exempts a raise that reaches the cap.

**Over full games** (200 dice on this board, paired by dice; the race report's clustered errors are 0 with one board, so these are paired over dice):

| opening | won | vs preset (se, z) | unified, both won | second fief (year index) | invaded 1560 / later | old age |
|---|---|---|---|---|---|---|
| preset (P) | 125 (62.5%) | — | — | 15.4 | 6 / 21 | 28 |
| search best (S) | **140 (70.0%)** | +7.5 pts (4.2, +1.79) | **−3.38 y** (0.72) | **11.8** | **15** / 5 | 23 |
| Chris's, feed kept (C) | 136 (68.0%) | +5.5 (3.8, +1.44) | −3.95 y (0.75) | 10.9 | 13 / 14 | 20 |
| two moves, rice to men / tax (T) | 132 (66.0%) | +3.5 (4.2, +0.84) | −2.44 y (0.83) | 13.2 | 10 / 10 | 30 |

- **Years sooner everywhere.** The second fief comes 3.5-4.4 years sooner (z +8.7 and +11.8) and unification 3.4-4.0.
- **The win gain is less than the second fief predicts.** The exchange rate (+2.54 points a year, #142) predicts +18 and +22; observed +15 and +11. Two more arms:

| opening | won | vs R (se, z) | unified, both won | second fief | invaded 1560 / later | old age |
|---|---|---|---|---|---|---|
| R: the preset's own first two moves, scripted (5 rice, 43 gold to the men) | 125 | — | — | — | 11 / 19 | 25 |
| G: gold to men for 50 / tax 55 / gold to peasants to loyalty 45 / all rice to peasants | 140 | +7.5 (4.0, +1.87) | −3.37 y (0.82) | −3.94 y | 13 / 11 | 17 |
| **H: gold to men for 50 / tax 55 / rice to peasants keeping the feed / half the rice to men** | **142** | **+8.5 (3.9, +2.16)** | −3.24 y (0.69) | −3.59 y | 13 / 8 | 19 |

- **The 1560 invasions are mostly not the openings.** Every scripted arm lost the same extra 1560 draws, mostly to Settsu with 84 men, whatever its first move. The first reading (the rice or the gold each opening strips) was wrong. A scripted copy of the preset's own first two moves (R) is the baseline on the scripted path:
  - it matches the preset game for game in 186 of 200 draws (wins 125 and 125; unified +0.03 years, se 0.04);
  - the 14 that differ hold 5 of the extra 1560 invasions (11 against 6).

  So scripting a turn moves a few games, through the preset's own turn (its random draws or a draw-specific move the script does not copy). Against R the openings add 2-4 1560 invasions, which is noise, and their gains are the same as against the preset. Comparisons of scripted play should be made against R.
- **Unavoidable losses.** Four 1560 invasions in every arm come before our first move (morale still 36), and so do 13 Spring-1560 revolts on the same dice in every arm.
- **Morale first pays.** The preset loses 4 more to revolts in Summer and Fall 1560, while its morale waits for the Summer Give. The openings lose 0-1.
- **On this board,** the opening is worth 7-9 points of wins and over three years of unification. The full sequence beats the two-move start (T: +3.5, −2.8 years), so year two's gifts carry half of it.

Next: the rules, raced as switches on every start.
1. The morale guard gives what reaches the guard in one Give.
2. When loyalty is already under the riot line, the tax goes to 55 before the first harvest.
3. The tax rung yields to the gifts from Fall to Spring (Chris: *give, tax, give, tax is silly*): everything spendable to the peasants, then one raise as far as is safe. The threat hire still comes first.

Scratch: `traces/refill/open13_7006.jsonl` (the search), `open13_chris.jsonl` (Chris's plans), `open13_race.jsonl`.

### #147 — One game viewer, replayed on demand from the race rows (Chris, 2026-12-10)

Chris: *make the stepper and the timeline more adaptable so we can hook them directly into results and keep them in sync ... though this may be rough if we are not capturing enough in our output. They already take up almost 1 GB in testing, so we will have to make choices.* His choices:
- **Storage: replay on demand.** The race rows are the record; a replay is a cache.
- **Capture: everything**, with the per-season attack pricing opt-in.
- **Pages: one viewer**, with the macro timeline as the overview and the stepper's detail on a season.

**`na1sim.replay`** plays a race row with `timeline`, `trace` and `predlog` all on, and checks the yearly rows against the row.
- **Caching.** It caches the record gzipped under `traces/replay/`. The key is the row (flags, dice, start, seed), the pricing switch and a hash of the game's code: every `na1sim` source, plus `replay.record` itself. Code that would play differently is never served an old replay; an edit to the viewer or the command line keeps the cache. `--prune` clears it.
- **The record**, per season:
  - the board at our first turn (every fief's owner, men, gold, rice, wealth, loyalty, town, output, header, morale and capital);
  - each of our turns (state, line, cheapest target, why no attack, the command and the rule that took it);
  - each clan's totals and Fall harvest, our idle men, keep and lord's age;
  - the pricing, with `--pricing` (`walls.probe` re-prices every pair).
  
  Per game: timeline's events and predlog's per-season view.
- **Writing a viewer folder.** It writes `index.html`, `index.json` (the board's names, clans and neighbours, one line per game) and `g_<key>.json`. `--race` repeats, `--pick cause:N` draws from each race, and `--game` / `--cases` (a stepper case list) take the race row's flags when there is one. A later run adds to the index.

**The viewer** (`viewer_template.html`, published as **NA1 Game Viewer**, https://claude.ai/artifact/M7snQua5ndbqqTJ6nkYfkx):
- A game list filtered by outcome and skill.
- One scrolling axis of events, fiefs held, men, the Fall harvest, our men against our keep, the prediction error and the clans' swimlanes.
- On the selected season: the ledger, the fief detail, the predictions panel (#145) and the pricing panel.

It holds 28 #144 games, all replaying their race rows:
- skill 3: won 4, old age 4, invaded 3;
- skill 2: won 4, old age 4, invaded 3;
- the six stepper cases of #145, with pricing and their notes.

Every season of every game draws without error under a DOM-stubbed node run. The folder is 7.1 MB; the cache is 1.3 MB, a median of 43 KB a game (84 KB priced). The old samples in `traces/refill/` are about 200 KB a game uncompressed.

The Season Stepper and Macro Timeline artifacts remain for now.

### #146 — Fixing the projections: the boom forecast, the turn against the world, and skill 3's battle odds (Chris, 2026-12-10)

Chris: *I think we should spend time fixing projections. I know these have variance, and maybe tracking that is also worthwhile, but we rely heavily on prediction, so the better we can make this the easier it will be to find improvements.*

**The turn against the world.** `predlog` now records each planned fief after its turn as well as before. So the projection's error splits, season by season and field by field, into:
- **the turn:** what we did against the plan (spend, hires, the econ gained);
- **the world:** what happened after it (the harvest, upkeep, the AI).

The gap grows by world − turn. Every report prints a mean (median, p10, p90, n) for its variance; `report_split` prints the split. On the 240 games of #145, at skill 3 in the boom years:
- **Our own turns are most of the error.** The econ gained is under the plan in Spring, Fall and Winter (median −40 to −44) and over it in Summer (+72).
- **The world's error is the harvest.** Between the Summer and Fall turns the gold comes in 106 under the projection (median −78): the harvest the missing econ would have bought.
- **In the army years** the Fall turn spends 249 less gold than projected (median 109 less) and hires about 62 fewer men. These are mostly the non-strikers' plans, whose buys never happen (#145).

**`expand.BOOM_CAL`** (off). The projection's boom years play the ladder's measured shares by season (gold given against gold held, rice given against the rice over the men's half, men hired) instead of the planned Give (`BOOM_CAL_T`, measured from the turn split). Results (`pcal_s2` / `pcal_s3`, 120 games each):

| | skill 3: before → after | skill 2: before → after |
|---|---|---|
| gold, 20 seasons on (mean, median) | −87, −95 → **+25, +6** | −20, −49 → +155, +131 |
| men, 20 seasons on (mean, median) | −79, −6 → **−140, −87** | −66, −46 → −52, −34 |
| each re-plan moves the strike | +3.76 → **+2.30** seasons | +1.69 → +0.55 |
| strike error, plans 20+ seasons ahead | +7.8 → +0.5 | +7.0 → +1.3 |

- **The gold is fixed at skill 3 and the recede cut**, but the flat hire over-projects men. At skill 2 the gold overshoots: the measured shares give too little there.
- **It does not change play.** BC against CY, skill 3: 919 against 901 of 1,920 (+18, z +1.19), unified years +0.10 (z +0.58). Skill 2: 1,697 against 1,706 (−9, z −1.57), +0.16 (z +1.96). The second fief comes at the same time at both skills (−0.01 and +0.04 years).
- So the recede was not costing wins. Kept off until the men are modelled.

**The strike error's long tail is retargeting** (`traces/refill/pred_tail.py`). At every lead, from plans 0-3 seasons ahead to 20+, the error on the plan's target has a long right tail: median +1 to +5 seasons, p90 +29 to +52 at both skills, unmoved by BOOM_CAL.
- **What happened.** Of the plans 0-7 seasons ahead whose target fell 16+ seasons late (22% at skill 3, 24% at skill 2):
  - in 83% and 87% the planning fief **struck another target first**;
  - in about a third, another fief of ours took the target;
  - the fief was lost or attacked in under 5%.
- **The timing is right.** Scored on the fief's first strike at any target, the same plans are on time: mean +2.3 to +2.8 seasons, median +1, p90 +8 to +10, in all four samples. On the plan's target the mean is +9 to +13 and the p90 +31 to +41.

So the plan forecasts *when* the fief strikes; *what* it strikes is chosen at the strike (MIRR). Plans 20+ seasons ahead are the reverse: the fief strikes something a median 7 seasons *before* the plan's date (mean −5.8, skill 3), taking nearer openings while the campaign target matures. `predlog` now scores each plan both ways:
- `fstruck` and `ferr` on each plan;
- two more running totals: plans whose fief has struck, and their mean error;
- a line per lead in the report.

The viewer's error chart draws the fief's-strike error as a third line, and its campaign table names the fief's strike where it differs from the target.

**Skill 3's battle odds** (`traces/refill/morale_tab.py`; the battles of the 240 games, both samples).
- **The bribe gate is no longer the gap.** It is open at the battle's start in 51 of 1,744 skill-3 attacks, against 21% in #138 before the gate rung. In the logistic fit (`gate_calib.py`) Fall has no effect left (+0.02, z +0.1).
- **The defender's morale lead is what remains** (−1.08 a hundred, z −11.3; and the game year −0.51 a decade, z −5.2).
- **By ratio and lead** (skill 3, won; the lab says 0.98-1.00 in every cell):

| ratio | lead < 0 | 0-50 | 50-100 | 100-150 | 150-200 | 200+ |
|---|---|---|---|---|---|---|
| 2.5-3 | 0.97 (986) | 0.82 (320) | 0.79 (336) | 0.73 (185) | 0.61 (77) | 0.68 (34) |
| 3-4 | 0.98 (194) | 0.94 (170) | 0.96 (222) | 0.91 (164) | 0.74 (66) | 0.34 (61) |
| 4+ | 1.00 | 1.00 | 0.99 | 1.00 | 1.00 | 1.00 |

  A small garrison is the worst of it: under 60 men with any lead, 0.60, and 0.35 past 200. At skill 2 the same pattern is milder: at ratio 2.25-2.5 the win falls from 0.98 with no lead to 0.50 past 200, and from 2.5 up the lead costs nearly nothing.
- **Two shapes that do not fit.** Melee adds each unit's morale to its strength (`men × (2 + bonus) + arms + skill + morale`, ch. 17), so the first try counted the lead as men. No weight fits: 0.25 a point predicts 0.01 for the small garrisons (won 0.35) and 0.97 for the large (won 0.77). A logistic in log ratio, lead and log size is calibrated in total but off by up to 0.15 a cell.
- **`expand.PWIN_MORALE`** (off) therefore takes the outcomes as a table. It multiplies the lab's `p_win` by a factor for the men-ratio bin (2.25 / 2.5 / 3 / 4), the defender's men (< 60 / 120 / 250 / more) and its morale lead over ours (< 1 / < 100 / more). Each cell is shrunk toward the lab by 20 battles, and from ratio 4 up the lab stands. Our morale at the strike is the source's, blended with the hire to the line at recruit morale (50); theirs is as it is now.
- **Out of sample** (built on one sample, scored on the other):

| | won | the lab | the table | log-likelihood, lab → table |
|---|---|---|---|---|
| skill 3, pred2 → pcal | 1,535 | 1,675.9 | 1,553.7 | −754 → −392 |
| skill 3, pcal → pred2 | 1,547 | 1,732.1 | 1,624.0 | −968 → −448 |
| skill 2, pred2 → pcal | 1,912 | 1,952.1 | 1,926.8 | −271 → −224 |
| skill 2, pcal → pred2 | 1,897 | 1,936.7 | 1,910.1 | −267 → −221 |

**Racing the odds** (PM, `@expand.PWIN_MORALE=1`, against CY): **no change in play.**
- Skill 3: 900 against 901 of 1,920 (−1, z −0.06); unified +0.12 years (z +0.49); revolts 25 → 19.
- Skill 2: 1,700 against 1,706 (−6, z −1.18); +0.07 years (z +0.99).
- The second fief comes at the same time at both skills (+0.02 and −0.002 years).

Like BC: the price is now right and the decisions do not move. The planner sizes a strike by its line, not by its odds; a morale deficit lowers the MIRR but rarely below r, and the strike goes ahead as before. To use the odds the planner needs a lever at the strike: Give to the men or send more, whichever raises the odds for less (Chris's *invest in morale when it is more cost effective than more men*). Kept off.

Open:
- The men in BOOM_CAL: hires where the threat is, not a flat rate.
- With morale in the odds, the price of morale against men at the strike: Chris's *invest in morale when it is stopping hiring or is more cost effective than more men*. The price lab (#139) has the lever; the planner now has the odds to choose it.
- The survivors: skill 3 keeps 26 fewer than the price assumes, which this table does not touch.

### #145 — The predictions against what happened: the striker's plan is right, the boom years' gold is not, and skill 3's odds are 14 points high (Chris, 2026-12-10)

Chris: *I am concerned about the receding strike lines, this seems to be a problem with our predictions … show our projections and actuals … for things like MIRR and strikes/campaigns, a running total of how far off our predictions are from what happened.*

**`na1sim.predlog`** records each prediction where the planner makes it, on a real turn only (projections excluded), and scores it against the game. It covers:
- **Campaign plans** (`switch_plan`): the target, the boom years, the predicted strike season, and the projection behind it (men, gold, rice and the line, season by season).
- **The empire ledger's MIRR attack line** (once a season): the line, the send, and `attack_mirr`'s own predictions. These are the strike's season, the target's men then, the survivors, and the win and hold odds; `attack_mirr` now returns them as extra keys, with no change in play.
- **The actuals** at each planned fief's turn, and our battles with the survivors left in the prize.

Where it runs:
- `na1sim.timeline` records it, and its `--race` picks replay the row's own flags (`--pick any:N` for an unbiased sample).
- `py -3.14 -m na1sim.predlog FILE` prints the totals.
- The **stepper** has a predictions panel: per season, each campaign plan (striker or not, the strike it predicts, how far re-plans moved it, projected against actual men, gold and line), the MIRR line, each strike against its odds, and the running totals. `stepper.py` replays each case through `timeline`, checked against the trace's yearly rows (`trace` now saves them).
- The case list is six #144 games: four at skill 3, two at skill 2.

Reproduction: 240 of 240 sampled games (120 at each skill, the #144 player) replay their race rows with the log on.

**What it found** (the 240 games):

| | skill 2 | skill 3 |
|---|---|---|
| campaign plans (struck) | 1,781 (1,737) | 2,022 (1,853) |
| strike error, median by lead | +1 to +5 seasons | +0 to +3 |
| each re-plan moves the strike | +1.69 (later 508, sooner 306) | **+3.76** (later 788, sooner 469) |
| the striker's army plan a year on: men, gold, line | 0, +46, −3 | 0, +42, −6 |
| boom re-plans, switch year kept: gold a year on | −18 | −18 |
| boom re-plans, switch pushed back: share, move, gold | 14%, +5.1 seasons, −46 | **22%, +10.8 seasons, −86** |
| strikes priced by a line within the year: predicted wins, won | 944.0, 947 | **1,013.7 (99.4%), 871 (85.4%)** |
| survivors against the predicted keep (median) | +39 (we send +42 over the line's send) | −26 |
| held a year: predicted, held | 90.7%, 95.7% | 89.4%, 87.3% |

- **The striker's plan is right.** For the empire's striker (the soonest army plan), a year on the men are on the projection (median 0), the line within 6, and the gold over it. Its strike moves +1 season a year (median). What is slow is the economy: at skill 3 the striker is a median 231 men under a line its plan correctly puts four years away.
- **Plans for fiefs that are not the striker** assume buys they never make: at skill 3, −216 men and +182 gold at the end. That is a scoring artifact; the panel marks the striker.
- **The boom years are where the projection misses.** Boom years are the ladder's, but the projection plays them as the planned Give, which builds more gold than the ladder does. After one boom year the fief has 18 gold less than projected. After two, where the re-plan pushed the switch year back, it has 86 less (skill 3; median game year 5). The switch then finds less gold than planned, and the strike recedes.
- **MIRR's strike season is not a forecast:** `attack_mirr` prices the attack as funded now (#135), so its strike moves a season later in about half the seasons.
- **Skill 3's battle odds are 14 points high** under the #144 player (#132 found the same before the gate rung): the price assumes 99% and gets 85%, and the prize keeps 26 fewer men. At skill 2 the odds are calibrated, and holding a year is 5 points better than priced.

On Chris's two other points:
- **Morale against men at 2-3 fiefs** (#144's 67 and 61): the price lab (#139-#140) already says that under about 200 men sent, men win as often as morale and keep more. Nothing to chase there.
- **More than one striker** for an empire with an overwhelming economy: no case is recorded yet where the year's excess could fund a second line. The predictions log is where to measure it.

Open:
- **The boom projection's gold:** model the ladder's boom, or calibrate it as #135 calibrated the line.
- **Skill 3's `p_win`.**
- **The Macro Timeline page:** `timeline` records the predictions now, but the page doesn't show them yet.
- **Chris's second striker:** the census above.

Scratch tools in `traces/refill/`: `pred_check` (replays against the race), `pred_gold` (the plan fiefs' commands by phase), `pred_army` (striker or not), `pred_recede` / `pred_push` (each re-plan by what moved) and `pred_ready` (army re-plans: ready or short). The samples are `pred_s2.json` and `pred_s3.json`; the stepper traces are in `traces/stepper145/`.

### #144 — The campaign keeps the fiscal year, and the ladder keeps the present: promoted (Chris, 2026-12-10)

Chris, on #143: *morale is stealing rice from the peasants in the campaign … I don't think the goal is to always keep morale up, but to invest in it when it is stopping hiring or is more cost effective than more men … letting the campaign completely drive is the issue here, we still need to be mindful of the present :)*

**`CAMP_YIELD`**: the campaign keeps two jobs.
- **The year's buy**: the Fall's, or any turn's single buy that completes the line.
- **The morale that buy needs**: `CAMPAIGN_MORALE`'s floor Give, with the buy owed later that year.

Every other turn of its striker goes to the ladder: its rice keep, the Summer clamp's overflow to the men, and the peasant gifts. The War's gold is out of the ladder's reach on those turns. `expand_policy` is split at the campaign: the rungs after it are now `_ladder_tail`, and `_fenced` hides the War's gold (the send) from the treasury for that turn and puts it back after.

Morale is invested in two places, as Chris framed it:
- **Where it stops a hire**: the campaign's floor Give.
- **Where it beats men**: the gate rung at the strike (#139-#141), which runs ahead of the campaign.

**The split and the fence check out.** The split reproduces 144 of 144 base and 144 of 144 CM2 rows. On those games CY fenced 1,481 turns and hid 281,718 gold (about 190 a turn). The ladder spent 36,034 of the rest (about 24 a turn), and no fenced turn ended above its starting treasury.

One arm, CY (`CAMPAIGN` 1, `CAMPAIGN_MORALE` 2, `CAMP_YIELD`), raced against the rows of the same dice:

| CY | skill 2 vs #141 | holdout vs #141 (G2) | skill 3 vs S3 (#141) |
|---|---|---|---|
| won | 1,706 against 1,692, **+14 (z +1.84)** | 846 against 847, −1 (z −0.24) | 901 against 834, **+67 (z +3.28)** |
| unified, both won | **−0.59 y (z −5.45)** | **−0.47 y (z −2.70)** | −0.40 y (z −1.39) |
| against CM2 (#143) | +18 (z +2.62), −0.75 y (z −6.80) | +6 (z +1.18), −0.92 y (z −6.49) | +41 (z +2.04), −0.80 y (z −2.60) |
| second fief sooner | 0.78 y (z +24.4) | | 0.98 y (z +12.5) |
| old age | 33 → 24 | 12 → 14 | 717 → 649 |
| fiefs lost (paired yearly drops) | +38 (z +0.88); against CM2 −128 (z −2.91) | | +23 (z +0.39) |

Pooled at skill 2 (2,880 games): **+13 (z +1.50), unified 0.55 y sooner (z −5.94)**.

**The head start holds.** Years sooner than the preset to reach n fiefs:

| n fiefs | 2 | 3 | 4 | 6 | 8 | 12 | 17 |
|---|---|---|---|---|---|---|---|
| CY, skill 2 | 0.78 | 0.71 | 0.69 | 0.62 | 0.59 | 0.56 | 0.63 |
| CM2, skill 2 (#143) | 0.64 | 0.46 | 0.23 | 0 | | −0.20 | |
| CY, skill 3 | 0.98 | 1.24 | 1.32 | 1.19 | 1.04 | 0.92 | 0.50 |

- **The exchange rate is honoured.** At skill 2's rate (+0.91 points a year sooner) CY's 0.78 y predicts +13.7 games, and the race gives +14. CM2's 0.64 y predicted +11 and gave −4. At skill 3 (+2.54) CY's 0.98 y predicts +48; the race gives +67.
- **The conquests are held again.** On the same 120 replayed skill-2 games (`camp_loss`, 240 of 240 reproducing), at 2-5 fiefs:
  - fiefs lost: base 93, CM2 162, CY 79;
  - fresh conquests among them: 53, 96 and 44;
  - our men at the loss (median): 48, 46 and 61;
  - our morale at the loss: 101, 75 and 91. CY's is 67 at 2-3 fiefs and 128 at 4-5: the year's buy dilutes the striker, and the men and the clamp hold the fief.

**Promoted (`CAMPAIGN = 1`, `CAMPAIGN_MORALE = 2`, `CAMP_YIELD = True`, module defaults).** The defaults reproduce CY's rows 6 of 6 at skill 2, on the holdout and at skill 3. The three set to 0 reproduce #141's base 6 of 6 at skill 2 and S3 6 of 6 at skill 3 (the new default against #141's base: 1 of 6). CM2 reproduces 6 of 6 with `@expand.CAMP_YIELD=0`.

**The preset is now #144: 1,706 of 1,920 (88.9%); holdout 846 of 960 (88.1%); skill 3, 901 of 1,920 (46.9%).** The new preset's rows are arm CY in `traces/refill/base141.jsonl`, `ho141.jsonl` and `s3_141.jsonl`; a race against the preset pairs with CY there. Replays of earlier rows (`price_lab`, `stories`, `timeline`, #143's tools) need `@expand.CAMPAIGN=0 @expand.CAMPAIGN_MORALE=0 @expand.CAMP_YIELD=0`.

What #142-#144 found: the campaign is a fiscal-year plan, not a turn-by-turn player. When it took every turn of its striker it re-implemented the ladder's rice and lost the balance between peasants and morale (#143). When it keeps only the buy and the morale the buy needs, the second fief's year carries through to unification at both skills.

Open:
- **The striker's morale at 2-3 fiefs (67 at the loss):** the price of a yearly buy. It may be a case where morale beats men.
- **The projection's idle turns** still give the spare rice to the peasants (CM2's model), not the ladder's keep and clamp.
- **From #142:** price future hires at the year's expected roll, and release a line whose strike recedes.
- **Chris:** more than one striker for an aging daimyo.

Scratch tools in `traces/refill/`: `camp_yield` (the split's reproduction and the fence's tally) and `camp_repro` (stored rows replayed under other flags).

### #143 — The campaign owns its striker's morale: the second fief comes sooner, but its rice goes to the peasants instead of the men, and the ladder holds the balance; not promoted (Chris, 2026-12-09)

Chris: *we can give rice to improve morale :) this does slow growth, but prevents revolts … I am surprised it is stopping purchases!* #142 found 27% of the lone capital's army Falls skipping their buy at the rung's morale floor (#95's dead band, again). Both arms are off by default:

- **`CAMPAIGN_MORALE = 1`**: the campaign keeps its striker over the floor. On its idle turns it gives the spare rice to the men while morale is under `MORALE_FLOOR` + `CAMP_MORALE_PAD` (60). A Fall still under the floor makes #95's Give (`morale_give`, now one helper shared with the ladder's striker) and buys on a later turn that year, once.
- **`= 2`**: the projection plays by the same rules.

**The mechanism works** (120 replays): the lone capital buys at 91-92% of its army Falls (73% before) and never yields at the floor (27% did). 40 of 47 owed buys are made later the same year. At 2-3 fiefs the buy rate is 77% (62% before), and the median morale at army Falls is 72-73 (65 before).

| CM2 (CM1 at skill 3 in brackets) | skill 3 vs S3 (#141) | skill 3 vs C (#142) | skill 2 vs #141 | holdout vs #141 |
|---|---|---|---|---|
| won | 860 against 834, **+26 (z +1.21)** [+19, z +0.89] | +10 (z +0.48) [+3, z +0.15] | 1,688 against 1,692, −4 (z −0.49) | 840 against 847, −7 (z −1.35) |
| unified, both won | +0.23 y (z +0.77) | −0.28 y (z −0.93) | +0.14 y (z +1.14) | **+0.47 y (z +2.82)** |
| second fief sooner | 0.83 y (z +10.4) | 0.51 y (z +6.8) | 0.64 y (z +18.4) | 0.64 y (z +13.3) |
| fiefs lost (paired yearly drops) | +117 (z +2.00) | +62 (z +1.10) | **+166 (z +3.76)** | **+87 (z +2.80)** |

**The lever moves; the wins do not follow.**
- **Skill 3:** the exchange rate predicts +25 games against C and the race gives +10 (se about 21). Within the pairs the rate holds (+2.75 points a year).
- **A head start carries.** Where CM2 took the second fief two or more years sooner (338 pairs), it stayed 1.2 y ahead at 17 fiefs and won 181 against 143.
- **The opposite pairs (155) are mostly divergence.** Any change makes the paired games diverge: CM1 and CM2, which differ only in the projection, split 120 and 123.
- **Skill 2:** the rate is +0.91 (wins near the ceiling), and the head start is gone by 6 fiefs. CM2 is 0.64 y sooner at 2 fiefs, 0.46 at 3, 0.23 at 4, level at 6 and 0.20 y later at 12.

**Where it goes: the conquests are made at low morale and taken back.** Replays of 240 unselected skill-2 games in each arm, 480 of 480 reproducing their race rows (`camp_loss`, `camp_give`, `camp_cmds`):
- **Fresh conquests are lost.** At 2-5 fiefs CM2 loses 292 fiefs to attacks against base's 193. Of these, 160 against 107 were fresh conquests (held under four seasons), and 66 against 31 had struck in the four seasons before.
- **Men at the loss are level; morale is not.** Our men are 44 against 49 (the attackers 67 against 72). Our morale is 71 against 114 (median). Fresh conquests lost at morale under 80: 50 against 18 at 2-3 fiefs, and 34 against 21 at 4-5.
- **Our fiefs run lower all game** (median morale over the turns): 70 against 76 at 2-3 fiefs, 69 against 87 at 4-5 and 70 against 81 at 6-9. Our attacks at 4-5 fiefs strike at 75 against 112. At equal size CM2 later holds fewer men: −43 at 6 fiefs (z −3.5) and −39 at 8 (z −2.5).
- **The Summer clamp is base's morale.** At 2-3 fiefs base's fiefs reach the cap, and `clamp_spend` gives the rice that would clamp to the men: 453 Gives, 434,000 rice, +49,000 morale points. CM2 makes 202 such Gives (115,000 rice, +14,000), and its own campaign Gives (34,000 rice, +7,600) do not close the gap.
- **The campaign gives the spare rice to the peasants.** Per 100 turns at 2-3 fiefs, rice to the men is 6,712 in base and 2,325 in CM2; rice to the peasants is 7,184 and 9,268. Over the 240 games that is about 300,000 rice moved from the men to the peasants. The campaign's idle turn (#142's C) gives its spare rice to the peasants in the gift seasons, and with `CAMPAIGN_MORALE` it gives to the men only under 60. So the rice never reaches the cap, and the clamp's morale never comes. The campaign has been choosing growth over morale, and the conquests pay for it.

**Two rice arms test it, and both are worse at skill 2** (1,920 games against #141):

| | won | unified, both won | 2nd fief | 3 fiefs | 6 fiefs | 12 fiefs | fiefs lost |
|---|---|---|---|---|---|---|---|
| CM2 | −4 (z −0.49) | +0.14 y (z +1.14) | −0.64 y | −0.46 y | level | +0.20 y | +166 (z +3.76) |
| CM3: all spare rice to the men (`CAMP_MORALE_PAD` 200) | −23 (z −2.37) | +0.42 y (z +3.38) | −0.53 y | −0.13 y | +0.42 y | +0.57 y | +142 (z +3.21) |
| CM4: spare rice kept for the clamp (`CAMP_RICE_KEEP`) | −31 (z −3.32) | +1.07 y (z +7.81) | −0.43 y | +0.18 y | +0.87 y | +1.06 y | +156 (z +3.54) |

- **Morale holds the conquests.** CM3's morale median is 126 at 2-3 fiefs and 100 at 4-5. Its fresh conquests lost at 2-3 fiefs fall from CM2's 89 to 54 (base 57), and the losses at 2-5 fiefs from 292 to 225. In the yearly drops the losses move later rather than vanish.
- **The peasants' rice is the growth.** CM3 spends it on the men and reaches 6 fiefs 0.42 y after base; old age rises from 33 to 54. CM4 spends it on neither, so the empire takes its third fief 0.18 y after base despite a second fief 0.43 y sooner; old age rises to 63.
- **The ladder holds the balance.** Per 100 turns at 2-3 fiefs base gives 7,184 rice to the peasants and 6,712 to the men, most of the latter at the Summer clamp from rice that would be lost. The campaign takes over its striker's turns and gets neither half right. Each arm here re-implements a piece of the ladder's rice and moves the cost elsewhere.

**Not promoted.** `CAMPAIGN_MORALE` and `CAMP_RICE_KEEP` stay off. The defaults reproduce #141's rows (6 of 6 at skills 2 and 3, and the 480 replays above), and CM2's rows reproduce 6 of 6 with the new flag off. What the campaign is for is skill 3's deadline (old age, 717 of 1,086 losses). There CM2 wins +26 against S3 (z +1.21) and takes the second fief 0.83 y sooner. At skill 2 the second fief already comes at 8.3 years, old age is 33 of 1,920, and the campaign's turns cost the ladder's balance. Open:
- **A campaign at skill 3 only** (Chris's call).
- **The campaign's idle turns handed back to the ladder with the War's gold fenced,** instead of re-implementing the ladder's rice.
- From #142: price future hires at the year's expected roll, and release a line whose strike recedes.

The scratch tools are in `traces/refill/`:
- `camp_second` (2nd-fief timing against the exchange rate), `camp_lost` and `camp_churn` (yearly drops), `camp_state` (the empire at each milestone);
- replays: `camp_loss` (which fiefs are lost: age, struck, men, morale), `camp_give` (every real Give by its rung, with `forecast.held` depth excluded) and `camp_cmds` (every command's rice and gold by empire size).

### #142 — The campaign: the second fief decides the game, and the plan's men fall behind it; not promoted (Chris, 2026-12-09)

Chris: *test for what the issue is instead of trying good ideas* … *buying decisions are usually fiscal-year choices; I do not like buying men each season; and the assumption of only buying what one harvest can hold seems an obvious issue.* The stall census (150 matched skill-3 pairs, years 10-14 at 1-2 fiefs) found the old-age losses buying their attack lines one harvest at a time. The attack's MIRR beat r only at the Fall's end (+0.12, against −0.05 in the other seasons), so the striker bought a median 58 men, and 163 of 417 lines dropped by Winter. A 340-man gap took three or four years while the target grew: 2.4 conquests in years 8-19, against the wins' 4.8. Two arms, both off by default:

- **`CAMPAIGN`**: #135's switch-point plan (k boom years, then army; the soonest strike on the projection, with skill 3's own drift table `SWITCH_DRIFT_SK`) for the front fiefs of an empire of up to `CAMPAIGN_FIEFS` (3). It is planned at each Fall turn and committed, with one striker an empire. Army buys once a year with the Fall's gold over the War's, or on any turn where one buy completes the line. It gives spare rice on the other turns, and a line held ready for `SWITCH_HELD` seasons goes back to the ladder.
- **`CAMPAIGN_HONEST`**: `strike_season` pays the hire from the gold in hand plus each Fall's harvest less the upkeep, instead of a header's worth of men every turn.

Skill 3, paired against S3 (#141):

| | C (campaign) | CH (+ honest strike_season) |
|---|---|---|
| won | 850 against 834, **+16 (z +0.73)** | 816, **−18 (z −0.83)** |
| unified, both won | +0.70 y later (z +2.43; 626) | +0.76 y later (z +2.44; 596) |
| old age | 717 → 700 | 717 → 724 |

**The issue, measured.** The time to the second fief decides the game. Across the three paired comparisons (4,529 pairs), each year sooner is worth **+2.54 win points (se 0.24)**, close to linear. Whichever arm took the second fief two or more years sooner stayed ahead to unification and won more of those games:

| Comparison | Pairs | Ahead at 2 fiefs | At 6 fiefs | At 17 fiefs | Wins |
|---|---|---|---|---|---|
| C sooner than S3 | 402 | 3.6 y | 2.5 y | 1.6 y | 221 vs 185 |
| S3 sooner than C | 246 | 4.3 y | 3.1 y | 2.9 y | 134 vs 102 |

*Fell behind and could not catch up* is real, and it starts at the second fief. On fixed calendar years the gains look like they vanish: by year 10, 26.0% of C's games hold two fiefs against 20.0% (z +7.5), and by year 16 the arms are level. That is a mix of the two directions, not a catch-up: the state at each milestone (economy, men a fief, the army bill, the lord's age) is the same in both arms. C's second fief comes 0.30 y sooner on average, which predicts +0.76 points (15 games); it won +16. The campaign is aimed at the right lever but moves it little: 237 games are three or more years sooner, 148 three or more later.

**Why it is late where it is late** (replays, all reproducing their race rows):
- **Not dice.** None of 30 late games lost a battle before its first conquest.
- **It stayed in army mode too long.** It held army through 6.3 Falls (3.2 in the early games). The first army plan predicted the strike in 17 seasons; it came in 37, and only 38% of the army plans were aimed at the target finally taken.
- **The predicted strike receded about a year each year.** For example, f5 s6001 was planned for 14.8, then 17.8, 18.5, 19.5, 18.8, 19.5 and 25.5, and struck in year 23 on another target.

**A forecast audit** checked 928 Fall army plans in 120 unselected games, comparing the projection's trace against what the fief had at the same offsets:
- **The line holds.** The target's projected line is within ±20 men (median) over three years, which validates skill 3's drift table.
- **Our men fall behind from the second Fall:** −72 men (median) at 6 seasons and −156 at 12, while actual gold runs *above* the projection. Only the seasons where the rung was reached are seen, so fiefs that struck sooner drop out. In these unselected games the strike still came sooner than predicted (median −4 seasons; 569 sooner, 300 later).
- **Part of the men gap is the price of men.** It is rolled once a year in Spring at 70% of 10·((year − 1560)//2 + 2) + rng(51) tenths, and each hire command adds 0.1. That puts the next Fall 7% dearer and the one after 12%, but the plan prices every hire at today's rate. The plans are made at ordinary prices (0.2 gold a man under the year's mean), so this is inflation, not a winner's curse. It is worth about 10-15 men a Fall, a small part of the gap.
- **The plans execute.** 67% of the army Falls hire (a median of 117 men, 71% of what the fief's gold could buy). 9% give gold to the peasants through an earlier rung, and an army→boom flip is rare (16 of about 600), though when it happens it gives the War's banked gold away (276 median).
- **The once-a-year buy is right on price grounds too.** The price is constant within a year, and each separate hire command raises it.

CH is worse at every size because `strike_season` prices the ladder's attacks everywhere. Reaching 6 and 8 fiefs comes 0.6-0.7 y later, and the optimistic header-a-turn price is not what holds the game back.

**Where the men go: nowhere. The buys are what is lost.** Chris: *if we are "losing" men, we need to find out.*
- **Men are conserved.** Across 654 striker-years (Fall to Fall, the empire unchanged) the striker gains +90 men a year in hires, +7 moved in and −6 moved out. Everything else comes to −8 a year (median 0, nonzero in 60), with no drain in any season.
- **When the campaign buys, it buys what the plan said** (about 120 men). The plans' Falls are matched to the turns played (`camp_buy2`) and each rung's exit is logged at every army Fall (`camp_exit`, wrapped from outside, 120 of 120 replays reproducing).
- **It often does not buy.** At the lone capital, 113 of 425 army Falls (27%) yield to the ladder at the rung's morale floor, `MORALE_FLOOR` = 55. At 2-3 fiefs it is 15-16%, plus the 12-28% that yield to another striker by design.
- **The morale floor is a trap.** Recruits arrive at morale 40-59 (`apply_hire_unit_stats`: rng(20) + 40, blended by headcount), so a fief built by buying drifts to about 50. Each Fall buy costs a median 11 points (80 → 69), and nothing restores it: the median change from just after a buy to the next Fall is 0.
- **The blocked Falls sit in a dead band.** 176 of the 189 morale-blocked Falls are at 50-54, between the rung's floor (55) and the preset's morale guard (it acts under 50). There the turn gave the gold to the peasants in 84 (median 550), raised morale in 51 (+33) and did neither in 45.
- **The projection has no morale.** It expects every Fall's buy; that, and the price's yearly rise, is the forecast's men gap.

Chris on the one striker an empire: right for now; a growing empire might support several, but that is win-more, perhaps only for an aging daimyo.

**Not promoted**; both flags stay off, and the defaults reproduce #141's rows (6 of 6 at skills 2 and 3). The next steps:
- **The campaign owns its striker's morale.** In its idle turns it raises morale to the floor plus the next buy's dilution, so the Fall's buy goes through.
- **The projection carries morale and the year's expected price.**
- **A line whose strike recedes is released,** not only one held ready.

The scratch tools are in `traces/refill/`:
- `camp_pace`, `camp_hand`, `camp_reach` (milestones);
- `camp_shift`, `camp_rate` (head starts and the exchange rate);
- `camp_why`, `camp_audit`(`_read`), `camp_falls`, `camp_men`, `camp_buy2`, `camp_exit` (replays).

### #141 — The gate rung split by the send, and the gate priced in the planner: promoted (Chris, 2026-12-09)

Chris: *I think we can try 2/3 and then confirm it with the skill-2 race.* Two changes to #140's rung, from the lab's split by size (#140: under 200 men sent, men win as often as morale and keep more):

- **`GATE = 2`**: under `GATE_MEN` (200) men sent into an open gate, the turn spends the morale's price (the two Gives that pass 100 × skill) on one hire instead, capped by the gold over the defender's men × rate / (rate + 1), then strikes; from 200 up, #140's Gives.
- **`GATE_ODDS`**: `attack_mirr` prices the gate it will meet. `gate_at_strike` tests the target's gold now (plus the harvest's when a Fall comes before the strike) against its projected men, with those men at most half the send and our morale at most 100 × skill. With the rung on, the strike moves to the next War season (none within `MIRR_H`: no line) and pays the Gives' cost at the rice price; with it off, the win takes the lab's open-gate share (`GATE_ODDS_F`: 0.76 at skill 2, 0.73 at skill 3).

Raced as one arm (G2), paired against the rows of the same dice:

| | skill 3 (against S3, #137) | skill 2 (against #134) |
|---|---|---|
| won | 834 against 818, **+16 (z +0.74)** | 1,692 against 1,695, **−3 (z −0.38)** |
| unified, both won | +0.15 y (z +0.46; 578) | −0.16 y (z −1.43; 1,661) |
| old age | 735 → 717 | 37 → 33 |
| invaded later | 140 → 143 | 52 → 56 |

At skill 3, G2 wins exactly what #140's Gives alone won (G, +16): the hire half and the pricing add nothing measurable to the wins, and G2 moves more games (se 0.0112 against 0.0095). It changes the course of 1,738 of the 1,920 skill-2 games and 1,591 at skill 3, and the outcome of few. No start is significant either way. At skill 3: +7 Omi, +4 Echigo, Echizen and Settsu, −4 Mikawa, −5 Owari. At skill 2: −3 Musashi (z −1.80), +4 Shinano. Correct in principle and not shown worse at either skill: **promoted (`GATE = 2`, `GATE_ODDS = True`, module defaults)**. The default reproduces the G2 rows 6 of 6 at skill 2 and 6 of 6 at skill 3, and `@expand.GATE=0 @expand.GATE_ODDS=0` reproduces #134's base 6 of 6 (the old default against G2: 1 of 6). On #134's holdout (960 games, seeds 8000-8019): 847 against 847, unified 0.24 y sooner (z −1.46). Pooled at skill 2 (2,880 games): −3 (z −0.34), and unified **0.19 y sooner (z −2.02, clustered by board)**. That is the one figure near significance, and only one of many looked at. **The preset is now #141: 1,692 of 1,920 (88.1%); holdout 847 of 960 (88.2%); skill 3, 834 of 1,920 (43.4%).** New bases are `traces/refill/base141.jsonl`, `s3_141.jsonl` and `ho141.jsonl`. Replays of earlier rows (`price_lab`, `stories`, `timeline`) need the two flags at 0, and their reproduction checks will say so.

The bribe gate is a real battle term (#138; open, 0.72 of the battles won against 0.95 shut, #139), but the losses it could reach are few. Of the 228 skill-2 losses, 125 are year-1 invasions before the first strike (125 → 125); at skill 3, 717 of 1,086 are old age, a race of years that one battle in a campaign moves little.

### #140 — The gate rung at skill 3, and the five levers priced: men and morale, not arms or training (Chris, 2026-12-08/09)

**`expand.GATE`** (off): when `best_attack` would strike into an open bribe gate with `GATE_MEN` (200) or more, the turn Gives to the men instead (half of two Gives that pass 100 × skill, then one that finishes; rice over the War's rice and the shield first, then gold over the War's), and the strike comes the next War season; at most two such turns a target. On the skill-3 bench (the main set against the S3 rows of #137): **834 of 1,920 against 818, +16 (z +0.88)**, old age 735 → 721, the unification year unchanged (+0.01, z +0.03); by start +10 Iseshima, +8 Echizen and Hida, −5 Shinano, −6 Owari. Smaller than the battle's 0.69 → 0.97: only gate-open strikes of 200+ are touched, each waits a season, and at skill 3 the 2,150 to pass 300 is often more than the fief can spare (a partial close). Correct in principle and not shown worse; not promoted until raced at skill 2 (the preset's skill).

**The levers at one budget** (Chris: *sometimes increasing skill or morale is faster than hiring more men; I think we have something similar with arms; I am having a hard time thinking in 4 dimensions, let alone 5*). `price_lab` gains two ways, both from the ROM: **arms**, the price at the year's rate (`effect_buy_arms` $A113: ⌈rate × N / 10⌉ gold, arms + N / max(1, (arms + men) × 5 // cap)), and **train**, the morale's two turns spent on `effect_train`. The same 240 games (identical to their race rows):

| gate open, won (kept) | skill 2 (393) | skill 3 (380) |
|---|---|---|
| played | 0.72 (95) | 0.69 (105) |
| men | 0.87 (160) | 0.90 (274) |
| **morale** | **0.94** (126) | **0.97** (158) |
| arms | 0.73 (97) | 0.73 (110) |
| train | 0.72 (96) | 0.70 (106) |
| Winter | 0.79 (146) | 0.70 (137) |

Arms cost 6.3 / 8.8 gold a unit (median), so the budget buys +95 / +178 arms: enough to flip the arms comparison (ours 49 against their 54-56) but the difference term pays about 1-2% of the men a hundred; the same gold hires 71 / 173 men. Training cannot reach a skill gap of 90 against 931 (1,078 at skill 3), as #133 found. **The five dimensions collapse to two for these battles: morale shuts the gate (the win), men hold the prize (the survivors).** Arms only where the men are at the header and morale already past the gate.

### #139 — The price lab: morale shuts the bribe, men hold the prize; where each wins (Chris, 2026-12-08)

Chris: *build the price lab ... there is a price where morale beats men; formation is also a defense; the tempo hit to delay until Winter may not be real: buy men in Fall so you attack in Winter, better odds and the gold likely gone.* **`na1sim.price_lab`** replays raced games (all 240 identical to their race rows) and at every live attack of ours into an open bribe gate (and a quarter of the shut ones, the control) fights that battle 40 times on the battle map, read-only, five ways at one budget, the price of morale past 100 × skill in two Gives (`develop_morale`): as played; that price as men, hired and sent; morale past 100 × skill; the spread split where the army went heavy; and Winter (hire with the gold over the War's, the season passes with the AI recruiting in expectation, attack next season).

| gate open, won (men kept in the prize) | skill 2: 393 attacks | skill 3: 380 attacks |
|---|---|---|
| the battle: sent / the defender's men / its gold / our morale | 173 / 49 / 489 / 90 | 259 / 74 / 803 / 132 |
| the price | 666 (71 men) | 2,149 (173 men) |
| as played | 0.72 (95) | 0.69 (105) |
| the price as men | 0.87 (**160**) | 0.90 (**274**) |
| **morale past the gate** | **0.94** (126) | **0.97** (158) |
| Winter | 0.79 (146) | 0.70 (137) |
| spread for heavy (124 / 132) | 0.66 (68) against 0.56 (86) | 0.61 (79) against 0.59 (102) |

By the men sent (won: played / men / morale): skill 2 under 200 0.75 / 0.91 / 0.93, 200-500 0.67 / 0.82 / **0.97**, 500+ 0.77 / 0.77 / 0.89; skill 3 under 200 0.68 / 0.94 / 0.95, 200-500 0.74 / 0.92 / 0.99, 500+ 0.62 / 0.77 / **0.94**. The gate-shut control wins 0.94-0.95 as played (men 0.98, morale 0.97, Winter 0.99).

- **The price point Chris asked for.** A small army takes the bribe and brings men: the same gold as men wins as often as morale and keeps more. From about 200 men sent morale wins (the bribe takes a share of a unit, so its cost grows with the army); at 500+ it wins by 12-17 points. Men always keep more survivors (they are survivors), and the prize's hold is the churn of #134.
- **Morale is turns as well as gold:** the price assumes two Gives before the strike, after the last hire; rice serves (the late empire clamps away about 2,900 an empire-Fall, #129), so for a big army at the caps it is close to free.
- **Winter helps at skill 2 (0.70 → 0.79, kept 91 → 146), barely at skill 3 (0.67 → 0.70):** the bigger army is the gain; a skill-3 defender still holds 800 gold a season on. No AI attack on us during the wait and no depot's Send are modelled.
- **Spread for heavy is a wash:** a few more wins, fewer kept (#48's per-target heavy choice survives).

Next: a gate rung on the skill-3 bench: before a strike into a gate (the target's gold over its men, our morale ≤ 100 × skill), raise morale past the gate (rice first) when the army is large, add men when it is small; with the gate in the planner's odds.

### #138 — Skill 3's growth race, and the battle odds: the lab's table is ratio-only and the bribe gate is the missing term (Chris, 2026-12-08)

Chris: *the old-age losses make me think we can improve the late game: +4 years on the first conquest, +12 on unification; we know they grow faster, but can we? can we detect when we are just outgrown?* Then: *we might need another battle match for skill 3, or one that factors combat potential; we might be fighting battles that are skill 2 victories but skill 3 losses.*

**The growth race** (`na1sim.stories`, now with `--arm` and the series by year: our fiefs and share of the map's Fall harvest against the largest rival's; skill 3: 150 old-age losses sampled with matched wins, 300 replays, all ending as their race rows). Years 0-10 alike (share 9.7% / 10.3% at year 5, 14.1% / 16.4% at year 10, both one fief, disasters equal); **years 10-25 the losses expand at half the speed** (fiefs 2 / 3 / 4 / 5 at years 15 / 20 / 25 / 30 against 3 / 6 / 10 / 16) while their largest rival grows 20 → 23 → 25 → 30% of the map with 4-5 fiefs, matching us by years 35-40; the wins' rival holds 17% and is destroyed. Visible at year 15: the loss is still under its rival's share (18.6% against 20.3%), the win past it (25.7% against 18.9%). At skill 2 the old-age losses are behind from year 5 (10.4% against 13.7%) and then out-held, not outgrown: 47% of the map against a rival of 3-4 fiefs at 21% that is never broken.

**The battle odds** (`traces/refill/battle_calib.py`, `gate_calib.py`: every attack of ours in the replays; `timeline`'s battle events now carry the defender's gold and rice). The lab's `p_win(skill, ratio)` (`keep_q.json`) is overconfident where the planner sizes: skill 2 at 2.25-2.5 predicts 0.93 and won 0.78 (1,174 attacks); skill 3 at 2.5-3 predicts 0.99 and won 0.82 (2,778). A logistic fit with the season showed Fall at −1.7 (z −12.9), and Chris: *why Fall? combat is season agnostic ... harvest brings in gold, so powerful leaders can use all of it for bribes.* **The bribe gate** (#132; $A721 → $9E73: the defender's gold > its men, its men ≤ half ours, our morale ≤ 100 × skill, rng(skill + 1) ≠ 0) at the battle's start: open in 666 of 3,732 skill-2 attacks (18%) and 1,136 of 5,484 at skill 3 (21%). At skill 2, ratio 2.25-2.5: **gate open 0.41 in Fall (190) and 0.50 otherwise (44); shut 0.90 and 0.85**, against 0.93 predicted for all. With the gate in the fit, Fall falls to −0.28 (z −1.7) and the gate takes −2.17 (z −13.0); skill 3 −1.78 (z −14.9) with Fall −0.43 left (the gate also opens mid-battle as the defender's men fall, which the start's check does not see). The enemy's morale lead costs −0.9 a hundred at both skills (z −11, −16). The planner sizes for a share it gets half the time when the gate is open; Fall only carries the harvest's gold.

**The levers** (Chris: *time the attacks after the gold is spent; give to the men so the bribes do not work; formation is a defense; there is a price where morale beats men, and 45 is a floor for the revolts*). Morale past 100 × skill shuts the gate: from 105 (our median at the attack), skill 2's 201 costs 735-874 gold or rice in one Give, 530-688 in two (300-800 men; `develop_morale` is concave); skill 3's 301 costs 4,462-4,681 in one, 1,962-2,343 in three; rice serves (the late empire clamps away about 2,900 an empire-Fall, #129) and the Give comes after the last hire (recruits dilute it). The doctrine's split is already spread (4 / 25 / 21 / 25 / 25), but `SPLIT_FOR` sends **heavy (1/99) against six targets** (Echigo, Musashi, Echizen, Mikawa, Omi, Owari; #48's 12-seed lab, run without a rich defender), the army in the one unit a bribe takes (#132: heavy 0 of 200 in Fall where spread won 113). Next: price the levers on the engine from real gate-open battles (as played, the gold as men, as morale past the gate, spread for heavy, waiting for Winter).

### #137 — Skill 3: from 0 of 340 to 818 of 1,920 (42.6%); the lord's lifespan is the deadline (Chris, 2026-12-08)

Chris: *the earliest races had skill 3 at 0 wins; the question is if we have gotten better, and the theory is that winning at higher skills applies downward; I bet we will have more no-out losses as the dice are harsher.* The #134 player (`--skill 3`, the main set, 1,920 games; `traces/refill/s3.jsonl`, `s3_read.py`). The boards differ by skill (the AI's setup boosts scale with it), so this is a rate beside skill 2, not a paired race.

**818 of 1,920 won (42.6% ± 2.2)**, against 0-1 of 340 in #57-#62. Beside skill 2's 1,695 (88.3%) on the same starts and seeds:

| losses | skill 3 | skill 2 |
|---|---|---|
| before our first turn | 75 | 46 |
| invaded in year 1 (after a turn) | 127 | 81 |
| invaded in years 2-3 | 57 | 37 |
| invaded in year 4 or later | 83 | 15 |
| **old age** | **735** | 37 |
| revolt | 25 | 9 |

The no-out losses grow as Chris expected (before our first turn 46 → 75, year-1 invasions 81 → 127), but **two thirds of skill 3's losses are old age**: the first conquest comes in 1572 against 1568, and the wins unify in 1594 against 1582. The deadline is the lord's life. By start, sorted by the lord's starting age (`loader.load_daimyos`):

| lord (age) | won of 160 | old-age losses | die in game year | the wins unify in year |
|---|---|---|---|---|
| Asai, Omi (15) | 125 | 22 | 56 | 39 |
| Tokugawa, Mikawa (18) | 106 | 20 | 53 | 37.5 |
| Anekoji, Hida (20) | 90 | 42 | 51 | 37 |
| Hojo, Musashi (22) | 33 | 13 | 49 | 36 (114 invasions) |
| Ashikaga, Yamashiro (23) | 54 | 50 | 48 | 40 |
| Oda, Owari (26) | 120 | 36 | 45 | 33 |
| Asakura, Echizen (27) | 70 | 51 | 44 | 38 |
| Uesugi, Echigo (30) | 90 | 49 | 42 | 33 |
| Kitabatake, Iseshima (32) | 59 | 92 | 39 | 33 |
| Miyoshi, Settsu (38) | 38 | 121 | 33 | 30 |
| Takeda, Shinano (39) | 22 | 121 | 33 | 30 |
| Imagawa, Suruga (41) | 11 | 118 | 30 | 28 |

The wins need 28-40 years; a lord of 38-41 dies around year 30-33, and those starts win 7-24% (Miyoshi's dead lords had reached a median 10 fiefs, Takeda's 6, Imagawa's 4.5: the east). Skill 2's old age (#136: Takeda and Imagawa) is the same deadline, met sooner. **Skill 3 is the tempo bench**: old age is 67% of its losses against 16% at skill 2, so a change in tempo moves far more games there, and by Chris's theory carries down.

### #136 — The stories of the losses: the early invasions are plague and dogpiles, old age is the east; the race reads by start and by year (Chris, 2026-12-08)

Chris: *the non-starts that die of old age or late invasions are possibly ones that got hit over and over by disaster, or had a large neighbour where they were bogged down in defense men ... we might be able to remeasure to get better stories on our losses; and the full races take too long to go after micro-improvements.*

**Hojo (start 2, Musashi): no exit.** He starts with 70 men on every seed (the player's fief takes no setup roll), yet holds a median 34 when the fatal year-1 attack commits, even before our first turn. Replayed (`timeline.play`): in Spring 1560, before we move, Imagawa (Suruga) attacks with 47-67 men; either it wins, or we hold with 34-42 left and Uesugi (Echigo, 66-168 men) finishes us that season or the next. The year-1 deaths "after 1-4 turns" are mostly that second attack. Turn order and the neighbours' coins: the no-exit class.

**`na1sim.stories`** replays every loss of a class (`timeline.play`, the race row's player, board and dice) beside a matched control, a won game on the same start, and compares years 1-10: the start, disasters on our fiefs (plague / typhoon / uprising, as the timeline labels them: plague cuts men and output, typhoon output and wealth, the ROM's events, appendix D), the AI's attacks, the largest rival against us, the keep against our men, growth, churn, and what hit us in the two seasons before a fatal invasion. On #134 (main and holdout): the 55 year 2-3 invasions, the 23 later ones and the 51 old-age losses, 258 replays, all ending as their race rows.

| years 1-10, medians | invaded y2-3 (55) | invaded y4+ (23) | old age (51) |
|---|---|---|---|
| plague on our fiefs, per fief-year | **0.57** / 0.07 | 0.21 / 0.00 | 0.10 / 0.06 |
| men lost to plague a year | 12 / 1.9 | 7.8 / 0 | 2.1 / 1.3 |
| keep / men | 1.88 / 1.04 | 1.57 / 1.00 | 1.18 / 1.06 |
| fiefs at year 10 | | 1.5 / 2 | **1 / 2** |
| largest rival's harvest / ours | | 2.6 / 1.7 | **2.0 / 1.3** |

(loss / matched win). **The early invasions are disasters.** In the three seasons ending at the fatal attack a disaster hit our fief in **40 of the 55** year 2-3 losses, against 1 of 55 matched wins in the same seasons and 2 of the 55 losses a year earlier; year 4+: 15 of 23 against 3 and 7. Of the 55 so hit, 24 had no turn of ours between the disaster and the attack, 19 one, 12 two or more, and those mostly faced 2-4x our men on little gold (45 men against 162 on 0 gold; 42 against 144 on 2): plague, then a dogpile, mostly no exit (the 15% over the share line already insures the battle, horizon census). **Old age is the east:** Takeda (Shinano) 24 and Imagawa (Suruga) 17 of the 51; disasters barely above the wins; still one fief at year 10 against two, beside a rival of 3 fiefs out-harvesting us 2.0x against 1.3x (Chris: *the east is the tough part of the map; most fiefs are relatively strong*). A special start is the candidate there.

**The race reads closer.** `dicerace --report` pairs each arm with the base on the games both won and reports the **unification year** (a continuous outcome: a change in tempo shows on far fewer games), and `--by-start` splits wins, causes and year by start; `--fiefs` limits a report (as it already limited a run). Checked by an independent recomputation on the round-3 race (+6 of 1,920, z +0.89; unified −0.109 years, se 0.087, z −1.25, 516 sooner, 502 later; the starts sum to +6): round 3's gain was start 6's old age (16 → 12), and the year resolves about a fifth of a year on a full race. Race a start-specific change on its own start first, then confirm it on all twelve; never select games by the base's outcome.

Tools from `tools/`: `py -3.14 -m na1sim.stories OUT.json --race RACE.jsonl [--race ...] [--classes ...]`, `--report [--window N]`; `py -3.14 -m na1sim.dicerace RACE.jsonl --report --by-start [--fiefs 6,15]`.

### #135 — The switch point, calculated: the boom-to-army turnover on the cartridge's formulas, and MIRR was already there; where the losses are (Chris, 2026-12-08)

**Chris's idea** (*the lookahead should not be simmed, it should be calculated; the whole point is to see when a fief should switch over from economy to army; if the target is 300 men and the economy buys 30 a year, that is 10 years, but grow 5 years and hire 4 and you attack in 9 ... we were asking "can we hire enough over 2 years?" and grew if not*). The code agrees on the question asked: `strike_plan` (STRIKE 8) prices "save from now" against "give this one season, then save", and with no strike in 8 seasons the fief grows; `attack_line_mirr` prices an attack as funded now and stands when its MIRR beats the Give's rate. Neither has a plan that booms for years and then hires, so a longer horizon (#133: 4, 12, 16) only searched further along the same two plans.

**The first calculation** (`traces/refill/boom_calc.py`, 240 random games of #133): on each game's own boom curve, the soonest strike from switching at year k came at 5.25 years (k* 3-4, then 1-2 years of hire) against a first conquest at 8.0. In the opening the Give's rate is about 0.2 a season against the attack's 0.12: the gift beats the line in 78% of seasons in years 2-5, and the line stands in a fifth of them (`boom_read2.py`). Chris's objections: income was frozen at the switch, a rice counted as a gold (a hire is gold-limited, the merchant is not always there), and a fief buying men still grows on rice. Played forward on the formulas instead (`switch_probe.py`: the fief alone inside `forecast.held`, the harvest with its upkeep, gold and rice apart, the spare rice given): the same 2-2.75 years.

**The rung**, `expand.SWITCH` (off): at each one-fief Fall, k = 0-7 boom years (`policy.gift_planned`), then army (hire to the line + 10% over the War's gold, the spare rice to the peasants); the soonest strike decides; army takes the turn, boom stops the attack-line hires; the strike stays `best_attack`'s. Three faults, each found by measuring: **the plans receded** (the curve is flat over several k and the cheapest target flips between neighbours, so with ties to the longer boom every small miss pushed the switch a year: planned strike 1565.75 → 1569 in one game; now the target and the switch year are commitments that move only for a strike a year sooner, ties to the shorter boom: re-plan drift median 0); **ready but not struck**, twice: `score` demands a rice shield left behind, and a lone capital's capital line (enemies within two steps) once the first conquest makes it two fiefs, neither in `_stage_line`'s line (`switch_line`; such turns 18 → 1, `sw_why.py`).

**How close the predictions are** (Chris: *measure before taking a direction*). The line a lone fief must reach (`pred_line.py`, 29,000 census pairs): each neighbour at its 4-season slope (`expand.growth`, what the projection used) misses by 15 / 26 / 36 / 44% at 1 / 2 / 3 / 4 years; the median drift of every lone fief's line by game year (3-7 men a season in years 2-10) by **9 / 15 / 19 / 22%**; at 2 years the real line runs 34% under to 29% over (10th-90th), and it dips 20% or more within a year in 14% of cases, within two in 23%. Our fief under its own plan (`pred_econ.py`, SWITCH 1, 60 games): men, gold and the line within 0-14% at two years, rice 20-30% high and wealth 4-5% low (the projection gave nothing in Summer; the ladder gives the rice over the AI-aim keep, #124). `SWITCH_DRIFT` and `SWITCH_SUMMER` (off): wealth 6 / 6 / 8% at 1 / 2 / 3 years (was 6 / 11 / 17), men 0 / 8 / 22 (0 / 14 / 27), the line 7 / 10 / 13 (8 / 13 / 16); rice still 20% high (when the rice is given in the year, not the income). **The strike is predicted without bias at every horizon** (median 0 seasons, half within ±3, 80% within ±7; before: +1, -4 to +5, -11 to +9).

**The verdict.** Calibrated, the soonest strike from the first Fall is **1567.75 against #134's first conquest at 1568.0**. On 60 games neither version struck sooner: SWITCH 1 first conquest median +0.00 (19 sooner, 24 later), 55 wins against 57; SWITCH 2 (army added, the boom years keep the ladder) +0.00 (19 / 17), 54. The player does not wait for the line: at its first strike from a lone fief it holds 0.90 of it (302 men; 9 of 37 at the line), sends 129 against the hold-sized 163, and the target holds a median 40 men (`sw_strike.py`): it strikes a neighbour that dips (an AI war, a plague), and the MIRR line stands exactly then, since it prices the target's men now. **MIRR's gift-or-attack rate already times the turnover** within the noise; a pure boom-then-hire plan cannot beat it, and the first calculation's two years were the model's optimism (frozen income, a rice for a gold, no shield, no capital line, slopes, no Summer rice). Not raced; every flag off; the default reproduces #134 (8 of 8). Kept as instruments.

**Where the losses are** (#134, main and holdout, 2,880 games, 338 losses). 83 come before our first turn (79 of them year-1 invasions; start 13's 8 year-1 revolts also come at its first season): the floor no play can move, 2.9%. **259 of 338 fall in years 1-3**: 192 year-1 invasions (113 after 1-4 turns of ours; attackers a median 2.6x our men) and 55 of the 78 later invasions in years 2-3. **Start 2 is a third of all losses** (114 of its 240 games; 95 year-1 invasions, by four different neighbours: fiefs 1, 6, 15, 7, three of them on the setup's boost list). **Old age is two boards**: starts 15 (24) and 6 (17) hold 41 of the 51.

Tools from `traces/refill`: `boom_read.py`, `boom_read2.py`, `boom_calc.py`, `switch_probe.py` / `sw_read.py`, `sw_try.py`, `sw_cmp.py`, `sw_diag.py`, `sw_curve.py`, `sw_why.py`, `sw_strike.py`, `pred_line.py`, `pred_econ.py`.

### #134 — The stall is churn, not the cap: a prize left COMING is kept a third as often as priced; the hold table's round 3: 88.0% → 88.3% (holdout 87.5% → 88.2%); the hole null (Chris, 2026-12-08)

**Chris's guess, the cap** (*maybe the predictor calculates we cannot reach the goal because it is past the cap, so it sees a non-hire; those need several attacks to bring the goal under it*). Every attack predictor of the preset drops a target whose line (send + keep) is over the source's header: `attack_price` and `attack_mirr` return None, `strike_plan` breaks; `cap_fief_stats` clamps men and gold at the header each season, so one War sends at most a header. The wall census (`stall.py`; every border pair of ours at each season's end, read-only; 43 old-age losses and 60 wins of #133, all 103 reproduce): in the old-age games' stalled seasons (2+ years since a new high in fiefs held) **93% had a target whose line fits the header**, 3% were walled only because the keep counts the target itself (#107's `KEEP_EXCL_T`), 1% by a true win wall; the wins' stalls 98% open. #76 found the wall on a player since retired (#82 starved it). The stalled line is 495 men, 28% of the header: the win 44% (2.4× a target of 89 men), the keep at home 48%.

**Why we can't hire** (Chris: *a solo fief might have to hire twice or more … the depots can refill gold several times a year; it is a matter of coordinating the hires and sends*). The front fief short of its line in a stalled year buys once (49%), twice or more 34%, never 17%; **no gold is Sent to it in 77% of those years**. The stalled old-age empire is 3 fiefs, all front (no interior fief in 71% of stalled seasons): there are no depots; the gold sits in the front fief at its line (median 1,050), which hires or gives its own. The predictor is not the block: an attack line stands in 73.5% of stalled seasons (otherwise the gift beat it 17%, the line out of reach within 8 seasons 4%), and the striker hires whenever it holds gold over the War gold. Men do reach it: about 146 a year by Move, its own hires (670 gold a year) and 393 gold Sent; of about 4,400 gold spent a year, 2,556 is the other fiefs' hires.

**Where the men go: churn.** In those stalls we take 0.53 fiefs a year (attacks 0.72 a year, won 74%, 188 men against 70) and lose 0.37; held 3 against a peak of 4. **65% of the fiefs lost fall within a season of our conquest**, three in four to the clan we took them from, two in three the same season (we sent 144, held with 69, the counterattack came with 100). Logged by `expand.CONQ`: 54% of the stall conquests left the prize COMING, and **79% of those fell within a season** (HUNTABLE 12%, SAFE 0).

**The hold table, round 3.** `RISK = 2` prices the prize kept a year by its state from #92's games (round 2). On 240 random games of #133 (all reproduce; 4,282 conquests):

| kept a year | 2-4 fiefs | 5-8 | 9+ | round 2 |
|---|---|---|---|---|
| SAFE | .96 (408) | .96 (639) | .97 (1,414) | .95 / .96 / .97 |
| HUNTABLE | .94 (223) | .92 (262) | .96 (441) | .97 / .95 / .97 |
| COMING | **.31** (213) | **.37** (239) | .49 (443) | **.76 / .57** / .53 |

and the lost battle's source .12 as priced. `expand.RISK_ROUND3` (`--risk 3`): **+6 of 1,920 (z +0.89), holdout +7 of 960 (z +1.54)**, old age 43 → 37 and 22 → 14; it changes the course of 1,285 games and the outcome of few, the gain where the census found the churn. A measured price, positive on both sets: **promoted (`risk=3` in the preset)**; the default reproduces the R3 rows 4 of 4 and `--risk 2` #133's 4 of 4. **The preset is now #134: 1,695 of 1,920 (88.3%); holdout 847 of 960 (88.2%).** New bases `traces/refill/base134.jsonl`, `base134ho.jsonl`.

**The hole** (Chris: *if a frontline fief overextends, it might create a hole and collapse*). `attack_mirr` priced the source's loss only after a lost battle. The same 240 games, the source lost within a year after a **win**: prize left SAFE 3 / 5 / 2%, HUNTABLE 3 / 6 / 2%, **COMING 9 / 17 / 11%** (and the prize with it 6 / 15 / 9%) at 2-4 / 5-8 / 9+ fiefs; after a lost battle 16 / 16 / 9%. `expand.RISK_HOLE` (off) prices the source by outcome, state and size. Raced against round 3: **+5 of 1,920 (z +0.75), holdout −4 of 960 (z −0.90)**, +1 of 2,880: null. And as built it overcharges: a border fief of ours that launched nothing that season is lost within a year 1.7 / 2.9 / 3.3% of the time (77,857 fief-seasons, `traces/refill/bg_read.py`), so the source lost after a SAFE or HUNTABLE win is the background, and only COMING's excess (about 7 / 14 / 8 points) is the hole. The term charges every attack a hazard the alternative carries too (so does the lost battle's .12). Not correct as built and not shown better: **stays off**. If the hole is revisited, the netted price (COMING's excess only) is the one to try.

**Read across.** The stall was never the cap and only partly the money: the men were hired and spent on prizes the planner priced as kept three times in four and kept one time in three. Chris: *if you are going to attack, play for keeps unless you cannot … an extra hire year might be what it takes to not churn.* With honest odds the planner wants the bigger line that holds; reaching it is the multi-year hire and the timed Sends (a Send before the striker's turn buys a second hire that year; a Summer Send after it waits for the Fall clamp), the next step. Tools from `tools/`: `py -3.14 -m na1sim.stall OUT.json --race RACE.jsonl [--random N | --old N --won N]` and `--report`.

### #133 — Training was the leak, and the Give calculated: 83.0% → 88.0% (holdout 81.1% → 87.5%); the smaller keep, the horizon and the depots null (Chris, 2026-12-04/07)

**The macro timeline** (`na1sim.timeline`; Chris: *charts of army size, total economy vs the other AIs … do we beat neighbours to an economy, but then not branch out? does the AI get lucky and inherit a bunch from a dead lord? are we sitting on idle men?*). It replays a raced game exactly (all 248 sampled reproduce) and records, from hooks on the game's own functions, every clan's fiefs, men, gold, rice and Fall harvest each season, our idle men over the keep (`expand.own_need`), and the events: battles, typhoon / plague / uprising, deaths and successions. #132's player, 124 old-age losses and 124 wins:

| | old age | won |
|---|---|---|
| years on one fief before the first conquest | **12.6** | 9.2 |
| longest stall (years with no new high in fiefs held) | **9.2** | 3.9 |
| fiefs held in that stall | 4.9 | 5.6 |
| stall Falls where our harvest beat the biggest rival's | **50%** | 80% |
| our share of all harvest in the stall | 30% | 38% |
| idle men as a share of our army | 18% | 25% |
| fiefs lost to attacks a year | 0.22 | 0.19 |
| fiefs AI clans inherited a year | 0.11 | 0.04 |

We stall at about 5 fiefs **without** the economic lead, beside an AI of like size; the opening costs 3.4 more years on one fief; old-age games hold **less** idle slack, not more; AI inheritance runs 3x, partly game length (most deaths come at 70+). A fief's output stat is not its economy (9 fiefs of ours out-harvested an AI's 2 by 4x on less total output); the charts use the harvest. Mikawa 7008, dice 0 against dice 2: Oda at 5 fiefs and 487 men in 1570 snowballs to 16 fiefs and 3,591 men; our keep tracks his army and takes 75-85% of ours for 20 years (idle about 200, never a strike that also holds); 42 years at 2-3 fiefs, 11% of all harvest. On dice 2 Oda falls to one fief by 1568 and we unify. In 34 of the 43 stalls beside a giant rival there was a season at parity, a median 4.4 years in: the untested window. Published as the *NA1 Macro Timeline* artifact.

**The target pick, corrected in place in #113:** `pick_ai_attack_target_fief` $9423 never picks the player over a weaker AI neighbour; what the player gets is the lower commit bar (47% of the men).

**The second-lowest keep** (`expand.AIM_KEEP`, `aim_keep`; off). Chris: *we do not need to be the strongest, only not the weakest … the smallest army will be attacked or will hire.* Level 1 keeps just enough that no neighbour picks us; level 2 also stops counting as cover a fief some AI is committing an attack on this season.

| 1,920 games | won | invaded later | old age | vs #132 |
|---|---|---|---|---|
| #132 (the share line) | 1,593 | 60 | 124 | |
| AK level 1 | 1,571 | 69 | 139 | −22, z −1.53 |
| AK level 2 | 1,576 | 67 | 136 | −17, z −1.21 |

`rulefork --reseed 2`, 40 sites × 10 dice: −2.0% a decision (z −1.07), the same for both levels (their first difference comes in 1560-1569, before anyone commits an attack); in 29 of 40 sites the change is a smaller hire (44 → 13, 129 → 25), and the next attack comes 0.6 seasons **later**. Chris asked why: *less men means less upkeep, so growth should be faster; are we losing actions, getting invaded?* 720 paired replays (`timeline --pairs AK --both-won 150`, every game the arms split plus 150 both won; all reproduce), years 1-5 of the 150 both won, #132 / AK: keep 122 / 78, hired 89 / 64, held 90 / 86, gold 61 / 71 (+15%), harvest 1,415 / 1,504 (+6%), turns 20.0 / 20.1, the command mix the same. Base sits under its own keep, so the saving is about 25 men; defensive battles +13% and fiefs lost to invasion +14% (6.8 → 7.7 a game); in the 116 games AK lost, twice the early losses by year 10, then old age at 9-16 fiefs; the first attack 8.9 / 9.0 years. **The richer treasury does not buy an earlier campaign; the thinner border is paid for.** Two of my readings were wrong and corrected to Chris: gold does not pile up (the 483 was an end-of-Winter snapshot, before the Spring gift), and the first attack does not wait for `expand.capped` (Hida 7017 attacked at wealth 1,017 of 1,600, when men cleared send + keep).

**Grow vs hire is already live.** Chris: *if I need 200 men to invade, should I buy them every turn or put it into the economy so I get those 200 faster?* That is the earliest-X strike hire (`expand.STRIKE`), in the preset as `strike=8` (the ST arm matched #132 game for game; `--strike 0` reads as not given, so `--strike 0.001` turns it off). Priced from the game's formulas, a 200-gold gift at mid stats returns about 50 gold and 50 rice a year, so invest-then-spend says switch to men 1/r = 2-4 years before the attack. Raced against 8 seasons:

| strike horizon | won | vs 8 | old age |
|---|---|---|---|
| 8 (#132) | 1,593 | | 124 |
| 4 | 1,582 | −11, z −1.11 | 137 |
| 12 | 1,587 | −6, z −0.70 | 131 |
| 16 | 1,576 | −17, z −1.65 | 140 |

**Empty turns and depots.** Before unification 15.9% of our turns are a refused Train and nothing else (`timeline` now logs every command and the fief before it). Stepping 6 old-age losses and 4 wins: 10% and 24% of depot turns (no enemy neighbour) did nothing; nearly all were a fief with no men, room in its peasants and gold and rice on hand, often after a Send refused because the front's treasury was full (956 gold at a fief already at its 1,800 cap). Chris: *training there is pointless; grow all 4 seasons, 2 rice, 2 gold, weighed against sending to the front.* `policy.DEPOT_GROW` (`depot_gift`, hooked in `reaction.economy`, the live fallback; off): a turn that would end in a refused Train gives to the peasants (Fall half the harvest's gold, Winter half the spare rice, Spring and Summer the rest); the front is weighed by order (the sends run first). Level 1 depots, level 2 any fief (in practice the empty border fiefs too: no fief with men reached the skill cap, median 277 of about 1,800). DG1 1,590 (−3, z −0.35; gained 37, lost 40), DG2 1,592 (−1, z −0.12). Our economy is level to year 10, then +1.3% at 15, +1.9% at 20, +2.6% at 25: depots appear late, when the games are decided on tempo.

**Training, and the skill gap.** One Train adds 40-116 (plus 10 on the daimyo's roll); a hire blends recruits at 60-79 in by headcount. The battle reads skill twice (`tactical.py`): the side whose fief is higher wins the +20 skill word (weight 25 of the 40% term: about +10% of men; ties to the defender), and `ai_province_stat_diff_term` $9C04 gives the side ahead 3% of its men per 100 points (likewise morale and arms), in the strength each exchange compares (`tactical.py:230`). `timeline` now logs both fiefs' skill, morale and arms at every battle. Two stall games: **behind in all 47 battles, median 295 against 1,115 (the gap a median 802, never under 96).** So the margin rule seldom fires, and a Train's worth is in shrinking the enemy's per-100 bonus (about 1% of his total strength a Train), never the +10%. `policy.TRAIN_LEAD` (off): a border fief gives instead of training once it leads every enemy neighbour by the margin; negative = never trains at the border while its peasants have room (interior fiefs still train: a Move carries skill, `expand.py:461`). In the two stall games the never-train arm won both (1584, 1588; base died at 31 and 33).

| 1,920 games | won | vs #132 | gained / lost | old age | invaded later | won sooner (both won) |
|---|---|---|---|---|---|---|
| `TRAIN_LEAD` 100 | 1,587 | −6, z −1.00 | 13 / 19 | 129 | 61 | 0.06 years |
| **never train at the border** (`TRAIN_LEAD` −5000) | **1,660** | **+67, z +4.69** | 144 / 77 | **70** | 50 | **1.9 years** |

Our economy runs +7.3% at year 5 and +8.4% at year 20 (a one-fief opening is all border, so the opening's fallback Trains become gifts); the first conquest comes at 8.4 years instead of 9.3 (earlier in 927 games, later in 472); the army is 11-15% larger though it trains less (182 / 164 men at year 5, 1,576 / 1,382 at 20), and fiefs held run 2.9 / 2.4 at year 10, 6.9 / 5.9 at 15, 10.6 / 9.4 at 20. Old age falls 124 → 70. **The tempo the stalls lacked was in the border's Train turns.** `policy.TRAIN_SKIP` is the clean flag (1 border, 2 every fief): level 1 reproduces the arm 8 of 8 games.

**The holdout** (#132's open check: the preset was chosen on these 1,920 games, so a gain may be the winner's curse). Seeds 8000-8019, never used to choose anything, 960 games: #132 779 (81.1%), old age 67; **TS1 830 (86.5%), +51, z +4.82; TS2 831, +52, z +4.99**, old age 26. Not the curse. On the main set TS2 is 1,661 (+68, z +4.71). The two levels part in 27 games on the main set (TS2 14 / 13) and 9 on the holdout (5 / 4): training inside is worth nothing either. **Promoted: `policy.TRAIN_SKIP = 2`** (train only when the peasants are full); the default reproduces the TS2 rows 4 of 4 and `@policy.TRAIN_SKIP=0` #132's base rows 4 of 4. With it alone the preset reads 1,661 of 1,920 (86.5%).

**Why not training earns economy** (Chris: *are we doing double gives?*). No: the same harvest, given in more pieces and sooner. #132's year in a fief: Spring gives all the gold, Summer the rice over the keep, Fall and Winter train. `reset_marks` runs at the start of Summer, before its commands (`game.step_season`), and the Fall harvest pays on min(mark, live) (`harvest_fief`): so a Summer Give misses that Fall and first pays the next, and the rice given in Winter instead pays a year sooner (Hida 6/7018, Winter 1561: 19 rice, wealth 122 → 135, and the Fall 1562 harvest 13 gold and 13 rice above base's); and the gold given in two or three pieces buys more (the gain is concave in the amount). A one-fief opening is all border, so it compounds from year 1.

**The split, calculated** (Chris: *I don't want to race splits; this is a fixed function with 4 variables … we have 3 known, so we can calc the 4th*). `vmprims.stat_gain` (develop_stat's gain as a pure function; develop_stat now calls it; a converted calculator matches `driver_give` 240 of 240 gifts). The value is wealth + 0.4 loyalty at the reset (the harvest's weights). **(6 − skill) cancels out of the split**; the gain is concave, so the best is equal pieces over the Gives left before the reset (Fall ⅓, Winter ½ of the rest, Spring all), and the stat's rise between Gives moves it only to about 37 / 54% (0.8%). The budget is all the spendable gold and **all** the rice over the men (the half rule left half the spare rice to Summer: a year late). One kind a Give costs 0.2%. On 1,140 logged Fall states (10 base games): the reset's value 221 for #132's one Spring gift, 340 for the half rule, **397** for equal thirds of gold and spare rice, 400 for the best split found. The cap is the 4th variable at its sharpest: the gain wanted is the room left, g = (cap − stat) / 2 (the write doubles it; `cap_fief_stats` clamps the rest the next season), so the amount that fills it is (g² + g√(g² + 4k²S)) / 2k², with k = 6 − skill and S = (stat + partner) / 2, and more buys nothing. In the opening the cap never binds (1-2% of the budget); from year 10 a quarter of it would buy nothing, and #132's all-gold Spring gift threw away 11-25% of its gold. `policy.GIFT_PLAN` (`gift_plan`, `gift_planned`; off): every Fall, Winter and Spring Give is this turn's share of the best gold / rice pattern, trimmed to the least budget that buys its value, replanned each turn; the rest is kept. In the Hida opening it gives 116 rice, 119 gold, then 120 gold before the reset: wealth 404 that Winter against 358. Raced once (a check of the calculation, not a search) against `TRAIN_SKIP` 2 alone: **1,689 of 1,920 (88.0%), +28, z +2.30** (gained 75, lost 47), old age 70 → 43, revolts 15 → 11, invasions level (177 / 174); on the holdout **840 of 960 (87.5%), +9, z +1.32** (33 / 24), old age 26 → 22; together +37 of 2,880 (z about +2.7). The wins both arms take come 1.3 years sooner (915 sooner, 565 later; holdout 1.2). It changes the course of 1,771 of the 1,920 games (every Give moves). **Promoted: `policy.GIFT_PLAN = 1`**; the default reproduces the GP rows 4 of 4 and `@policy.GIFT_PLAN=0` the TS2 rows 4 of 4. **The preset is now #133: 1,689 of 1,920 (88.0%).** New bases for races: `traces/refill/base133.jsonl` (main) and `base133ho.jsonl` (holdout).

**Read across.** The smaller keep, the horizons and the depots each grew something (AK +6% harvest early, DG +2.6% late) and moved nothing: they gained gold where the result was not bound, or late. The border's Train turns are the opposite case: early, every season, in the fiefs that fight, and spent on a stat where we trail by 800 points whatever we do. Chris's doubt (*maybe training turns don't offer any value*) was the lead. The Give's split was derived from the ROM's formula rather than searched by races, and its one race confirmed it on both seed sets. Next: the parity window (strike the future giant while he is our size), with `rulefork` as the test; and whether a hire that blends skill down should be priced by the enemy's bonus it feeds. Tools from `tools/`: `py -3.14 -m na1sim.timeline OUT.json --pairs ARM --race RACE.jsonl [--both-won N]`; the scratch work in `traces/refill/` (`ak.jsonl` holds every arm above).

### #132 — The reserves spent, the bribe and the formation, and a rule right about one battle and wrong about tempo; measuring a decision (Chris, 2026-12-03/04)

Chris (Suruga 7013, old age at year 30 on 2 fiefs): *it always kept 1 gold in reserve; when giving rice, 2 were held back. I am not aware of any mechanism where 1 gold was needed … at 0 rice they don't even count your men. Keeping 1 rice at the Summer give is fine, but not 2, and maybe we can spend all the gold? … I don't want to leave anything on the table.* And on that board: *Spring 1569, hire 93 (gold 691), Summer, hire 8, Fall, assign 4/24×4, Winter, attack Shinano with 165: won, then lost on the crackback … this early an attack has to go well.*

**The reserves, promoted.** The ROM needs no gold kept (a defender at 0 gold is clamped, not beaten); 0 rice is the instant loss. `policy.GOLD_RESERVE` (now 0) and `policy.RICE_EXACT` (now on: the Summer give leaves max(keep, 1), not keep + 1) replace the `gold - 1` / `keep + 1` sites in policy, reaction and expand (the AI model's own `gold - 1` lines are untouched). Raced: G0 −11 (z −0.82), R1 −5 (z −0.47), both −17 (z −1.36) of 1,920. `diverge` (below) finds no mechanism behind it: the first difference is the opening's give, one unit more, and the bad endings are symmetric (the arm's in 9 of its losses, base's in 12 of its gains). Adopted on the ROM, Fishtest-style (a change correct in principle passes if not shown worse). **The preset is now #132 = #130 + both: the GR rows, 1,593 of 1,920 (83.0%)**; flags off reproduce GR 16 of 16 sampled games. New base for races: `traces/refill/base132.jsonl`.

**Suruga 7013's Shinano battle, replayed** (`traces/s7013/`, 200 dice per cell). In Winter, with the defender at 62 gold, every split wins 200 of 200 at 165 men; survivors: spread 61, heavy 108, solo 82. In Fall, with the defender at 426 gold after the harvest, heavy and solo win 0 of 200 at every size up to 330; spread wins 113 of 200 at 165 and 200 of 200 at 265. The cause is the defender's gold alone: re-run with only Shinano's gold set back to Winter's, Fall plays like Winter; with only its rice, it does not. **The AI bribe** (`ai_rng_resolve_combat_apply_casualties` $A721 → $9E73): gate AI gold > AI men, AI men ≤ half ours, our morale ≤ 100 × skill, rng_mod(skill + 1) ≠ 0; it targets our strongest unit and needs gold − men ≥ that unit; the defectors are unit × (att − def) / att and join the AI. A heavy or solo split puts the army in one unit, so a bribe takes most of it; at skill 2 morale must pass 200 to close the gate. **Split lab** (68 pairs, 4,896 battles): survivors favour heavy for Shinano, Yamato, Yamashiro, Mino, Suruga, Kaga, and spread for Noto, Hida, Iga, Iseshima; those boards rarely open the bribe gate.

| `--preset best` (#130), 1,920 games | won | vs #130 | games identical | gained / lost |
|---|---|---|---|---|
| `expand.BRIBE_AWARE` (the what-if adds the defectors) | 1,595 | −15, z −1.18 | 202 | 76 / 91 |
| `SUMMER_ASSIGN` (Assign the split in Summer for the Fall target) + BA | 1,594 | −16, z −1.26 | 196 | 76 / 92 |
| `STRIKE_HARVEST` (a Spring/Summer strike hire spends the War gold the harvest will refill) | 1,598 | −12, z −1.18 | 692 | 42 / 54 |
| all three | 1,605 | −5, z −0.39 | 195 | 71 / 76 |

SA + BA unified Suruga 7013 (1589); across the benchmark it is −16. All flags off. Of the 10 arms raced across #131-#132, 8 are negative, 1 zero, 1 +2, and old age rises in each (104 → 111-124): likely **the winner's curse**, since the preset was chosen as the best of many arms on these same 1,920 games, so any perturbation re-rolls toward the mean. A holdout seed set (8000+) is the check; not run.

**Measurement.** One changed decision re-rolls the rest of a game: G0 changes 1,808 of 1,920 games, though it spends one gold. A race flip is one draw; the sign test is net / √(gained + lost). Two tools, both from `tools/`:
- **`na1sim.diverge`** replays each flipped pair and reports the first turn whose board differs, the command each side gave (`trace.Spy`), when the dice part, and the attacks after. BA's first change is a train where base hired (35% of losses, 36% of gains) or gave; the dice part at that turn in 72 of 91 losses. GR's dice part ~20 turns after its first difference. In every set, the side that won the pair attacked more, whichever arm it was: attack counts after a flip are the outcome, not the rule.
- **`na1sim.rulefork`** (#118's fork, generalized): per board, the first turn the rule chooses differently is the site; the site is played both ways, then the base player continues both over K dice, stopping at unification. `--reseed 1` reseeds the three rngs (play, machine, merchant) each season; `--reseed 2` also each fief's turn and the season's tail.

| BA, 40 sites × 10 dice | pairs whose result differs | BA's decision − base | next attack, BA − base (seasons) | sites with BA's next attack later / earlier |
|---|---|---|---|---|
| stock dice after the site | 13% | −3.75%, z −2.09 | +0.77 | 21 / 13 |
| reseed per season (same sites) | 10% | +2.25%, z +1.37 | +0.04 | 14 / 17 |
| reseed per turn (its own sites) | 9% | −3.50%, z −2.51 | +0.70 (later in 146 pairs, earlier in 55) | 23 / 10 |

**Quieting the dice buys little: about 9-10% of pairs still differ.** That floor is the game, not the rng: once two boards differ, both sides choose differently. The fork's value is isolation and mechanism, not lower noise. **BA pooled is about −1.5% per decision**, and two of three readings say how: it trains or hires less where base would strike sooner, so the next attack slips most of a season. It is right about one battle and wrong about tempo. Not airtight: the sites where BA struck earlier also lost slightly in two modes. Chris: *we are fighting time, and we need to know what costs us tempo.* Next: what costs tempo as a macro pattern (Chris is thinking on it); the fork as the test for a fix (e.g. BA, but never delay a ready strike).

### #131 — Empty-and-refill measured, the gate scoped, Assign ahead: all null; the dice-race overwrite trap (Chris, 2026-12-03)

Chris: *refill this season; drop only the keep against enemies that have already acted; grinding is a separate arm. Empty-and-refill is mainly a late-game tactic, for when the caps stop one fief from holding the gold and rice to send directly. The intent to attack is known, which gives a turn to assign, but not too soon: the 30 gold has a price for a fief just starting development or one that has to stay SAFE. The gate should not be "all SAFE" but more like "not COMING", and a fief that cannot act (too far away), or one already handled by another fief, should not block. The capital matters only if it is not connected to any of our fiefs (the daimyo can flee). A Send lands on the receiver's turn; a Move is immediate, with a reach of 1.*

**`expand.REFILL`** (off) prices a walled strike (send + keep over the header) at send + the keep against enemies still to act, where a refill this season covers the rest. Moves come from owned neighbours that have not acted, and after the strike `score`'s own test must pass. **It almost never applies: in the old-age games the header wall rarely binds.** Priced attacks under / over the wall: fief 15 seed 7009 2,782 / 19; fief 6 seed 7000 1,645 / 0; fief 4 seed 7012 2,521 / 0; fief 7 seed 7012 3,030 / 104 (2 ledger wall seasons). The rare refill strike also failed `split_ready` and spent its turn on Assign, which closed the window. #130's class B is men in reach, not men over the cap. Parked behind its flag.

**What blocks a striker that holds its ledger line** (war seasons; fiefs 15/7009, 6/7000, 4/7012): another of our fiefs not quiet 6 / 16 / 7; split not ready, so it Assigns 3 / 3 / 2; struck 6 / 7 / 20. **`expand.GATE_SCOPE`** (off; the gate already reads "not COMING", since `quiet` passes HUNTABLE). Before the strike, a not-quiet fief blocks only (a) a striker it neighbours, unless it is handled, or (b) the striker itself; or it is a capital with no owned neighbour. Handled means quiet against enemies still to act, or, if it hasn't acted, quiet after hiring to its header. After the strike, the gate asks only "no worse than before", with the capital checked only if it was fine before. This applies in `best_attack`, `strike_plan`, `wave_strike` and the ledger. **`--assign-ahead 3`** (new) assigns at the full line in any season; `expand.ASSIGN_SAFE` skips a striker that is not quiet.

| `--preset best` (#130), seeds 6000-6019 + 7000-7019, 4 streams | won | vs #130 | games changed | won-game unification year |
|---|---|---|---|---|
| #130 | 1,610 of 1,920 | | | |
| `GATE_SCOPE` | 1,610 | +0, z 0.0 (45 old-age losses won, 46 wins lost) | 1,652 | **−0.78 years, z −7.9** |
| assign ahead 3 + safe | 1,612 | +2, z +0.2 | 1,235 | −0.02 |
| assign ahead 2 (Summer) + safe | 1,607 | −3, z −0.6 | 671 | −0.04 |

**`GATE_SCOPE` reaches unification about a year sooner in the games both win, but doesn't win more:** the old-age losses end at the same depth (8.93 fiefs at death against 8.95). The stalls that end in old age are not the gate's. Nothing is promoted; the flags stay off.

**The trap:** the first assign race was identical to #130 in 1,920 of 1,920 games. `dicerace`'s `@expand.ASSIGN_AHEAD=…` is set before `long_game.one`, which then assigns the job's own `ASSIGN_AHEAD` / `ASSIGN_AT` / `ASSIGN_SUMMER` from its flags, so the arm raced as the preset. Its own docstring example, `@reaction.SUMMER_AIM`, had been the same trap since #124. **`dicerace` now refuses any `@module.ATTR` that `long_game.py` assigns** and names the long_game flag to use instead. Next: per-target formation (100/0 through a chokepoint, 4/24×4 on open ground; no chokepoint classifier yet), and grinding as its own arm.

### #130 — The logistics ceiling, and a capital at output 0: the recovery rung promoted (Chris, 2026-12-02)

Chris: *logistics will close the games we do not win early; required was larger than cap, so we never chipped at a fief by attrition; send everything from a fief and refill it before anyone can use the empty fief (turn order); grind even at 10:1; graph theory (Shinano, once it has Echigo and Musashi, takes Echizen or Suruga with no new front).* (#62: a lost attack feeds the defender nothing if it goes in 100/0, so grinding is possible.) **The ceiling** (`traces/fork/logistics.py`, the #128 player, seeds 7000-7019, stock dice; war seasons with 2+ fiefs; optimistic, every Move and Send landing in time): the best (our fief, enemy neighbour) pair classed **A** men(S) + its owned neighbours' spare ≥ send + keep; **B** ≥ send only (strike, then refill S); **W** our fiefs bordering T together ≥ win (waves); **C** ≥ win only; **D** a season's hire at S reaches A; **E** none.

| games | fiefs | A (attacked) | B (attacked) | C | D + E |
|---|---|---|---|---|---|
| won (203) | 2-5 / 6-10 / 11+ | 31% (47%) / 54% (53%) / 74% (61%) | 49% (20%) / 34% (27%) / 19% (27%) | 14 / 8 / 3% | 6 / 4 / 3% |
| old age (10) | 2-5 / 6-10 / 11+ | 20% (45%) / 62% (39%) / 90% (34%) | 64% (13%) / 33% (15%) / 8% | 6 / 3 / 0% | 9 / 1 / 1% |

W is ~0 (one of our fiefs borders the best target); D and E are rare. **In 9 of the 10 old-age games the longest spell without an attack is mostly B: the men to win and hold are in reach, the striker's own keep on top is not** (Takeda 7009: win 69, keep 368, 425 in reach; Suruga 7019, 33 war seasons: send 779, keep 456, 873 in reach): Chris's empty-and-refill.

**The tenth, Hida 7019: 78 war seasons (1586-1612) in class A at 10-13 fiefs, no attack.** Every attack failed `capital_ok`: the capital, Hida, held about 120 men under a line of 343-729 for 25 years. Its output fell 52 → 0 in seven events (typhoons 1561, 1569, 1586; plagues 1564 twice, 1571, 1580; dams 61 cover only the typhoons, and near 0 the rounding takes the rest, 1 × 90% = 0) while loyalty and wealth sat at the 1,820 cap and no turn Grew it; at 0 the cartridge wiped both, and every capital turn after was a gift to the peasants refused for no output; 60 gold a Winter could not pay the upkeep (386 → 120 men). Chris: *we do not notice when a fief gets hammered economically until it is too late; early, they do not expand; later, they stall.* #98's recovery rung (`--recover 1`: an output-0 fief Grows first, donors fund it through the ledger) against an output floor (`OUTPUT_FLOOR` N: a fief under N output Grows first; raced and removed):

| `--preset best` (#128), seeds 6000-6019 + 7000-7019, 4 streams | won | vs #128 | games changed | old age |
|---|---|---|---|---|
| #128 | 1,603 of 1,920 | | | 109 |
| **recovery rung** | **1,610** | **+7, z +2.7** (+3, +4) | 26 | 104 |
| floor 10 | 1,599 | −4, z −0.6 | 453 | 116 |
| floor 20 | 1,586 | −17, z −1.6 | 979 | 124 |

The floor saves 6 of the 7 games the rung saves, and pays for it in hundreds of others (#121 again: insurance everywhere against a rare event). **Promoted: `--preset best` adds `--recover 1`** (83.9%); the preset reproduces the raced arm, `--recover 0` #128. Next: empty-and-refill.

### #129 — The backfield census: what the late empire throws away (Chris, 2026-12-02)

Chris: *a maxed fief has max loyalty, gold and rice, so more output or dams buys little; maxed fiefs end up in the backfield where no army is needed; maybe build a large army in Summer to absorb the Fall harvest, move it to the front, and rebuild with the extra gold while sending the rice away. This is late-game logistics, where most growth is expansion.* `traces/fork/factory.py` (48 games of the #128 player, seeds 7000-7003, counted until unification): each Fall, every one of our fiefs' harvest with no treasury cap minus what it kept, and every turn's command. **The clamp grows with the empire:** at 1 / 2-5 / 6-10 / 11+ fiefs, 2 / 17 / 30 / 44% of fief-Falls clamp, losing 0 / 12 / 41 / 88 gold and 0 / 4 / 57 / 211 rice a fief-Fall; at 11+ fiefs about **1,200 gold and 2,900 rice an empire-Fall**. By distance to the front (fief-Falls; gold; rice): on it 685; 99,000; 49,000, one step back 402; 68,000; 209,000, two or more 542; 107,000; 313,000. Topped-out fiefs took 1,773 of 20,323 player turns, mostly busy (hire 637, give to the men 362, send 345, move 243, refused 122): the refused Trains are mostly in fiefs with no men whose peasants still have room, not in topped-out ones. 44% of 11+ fief-Falls clamp but only 19% are topped out, so some treasuries fill while the peasants could still take gold. Chris: *we can close games when we get out ahead early; logistics will close the ones where we do not.* Next: the ceiling for a logistics planner, measured in the stalled games.

### #128 — The first turn's hire and the Fall's men before rice, together: 83.5%, promoted; and what a Dam is worth (Chris, 2026-12-02)

Chris: *these are theoretical gains, hard to measure, but I think they are real.* #125's `T1_HIRE` and #127's `FALL_MEN_FIRST` touch different turns, so their gains should add: **1,603 of 1,920** against #124's 1,587 (+16, z +1.7; +8 on each of seeds 6000-6019 and 7000-7019, 4 streams; 369 games changed), year-1 invasions 144 → 127, the second fief +0.08 years (z +2.2). **Promoted: `--preset best` adds `--t1-hire 1 --fall-men-first 1`**; the preset reproduces the raced arm game for game, and with both at 0 #124.

**Suruga 7017** (the #124 player, invaded in year 10): Summer 1569 a plague (181 → 102 men), then Tokugawa attacked with 102 (won, at the cost of 50 left) and Hojo picked the 50-man fief at an 86% share (189 committed): the plague-and-cascade of Mikawa 7001 and Musashi 7000. Its slow first expansion was not harvest luck (every Fall within ±10 of the mean roll) nor the typhoons (output 45 → 29 → 18 → 16 in 1566, 1567, 1569): the rice formula's output term is output × dams × tax, about 18 rice a year at output 45 against a base of about 770 from loyalty and wealth, so the three hits cost about 11 rice a year. `econ_lab` from its real states (Spring 1565, output 45; Spring 1568, output 18; dams 73) never Grows, Builds or Dams. **A Dam's worth** (Chris: *is it worthless at 70+ and good at 30−?*): a point adds output × tax / 10,000 rice a year at any level and costs √output / 2 gold, so its return per gold is 2√output × tax / 10,000 a year (tax 55: 8% a year at output 50, 22% at 400, 44% at 1,600) against a gift's 10-20% a season; the typhoon insurance adds a 3.75% yearly chance (50% a Summer × 3 in 40 a fief) of saving 0.9% of output a point. The level sets only the room (Noto 36 and Mino 31 start low; the rest 52-90) and the output-0 trap (output under 10 in 40 of 4,553 of our fief-seasons in the stepper games, never 0). So a Dam can pay only in a developed, topped-out fief: the same fiefs that spend about 10% of player turns on a refused Train.

### #127 — Men before rice in the Fall; and a won game that was only the dice (Chris, 2026-12-02)

Chris, stepping Mikawa 7001 (the #124 player): *Fall 1561 bought rice, Winter hired to 82 men and read SAFE; if 82 men is enough to be SAFE, that is the better Fall buy, as the rice gate does not matter.* `fall_hire` buys the rice first when the rice cannot feed the hire, and hires a turn later. Fall's harvest and upkeep are paid before the Fall turns, so the rice only weakens the gate (min(rice, men)) and next year's upkeep. `expand.FALL_MEN_FIRST` (off): hire now, rice as it is, if that reads SAFE by `aimed_state`; else the rice first. Race (seeds 6000-6019 + 7000-7019, 4 streams): **1,595 of 1,920** against #124's 1,587 (+8, z +1.3; +4 on each set; 147 games changed), later invasions 69 → 61, the second fief unchanged (+0.02 years).

The same game, two lessons in reading one board. **The loss:** Spring 1566 a second plague (106 → 58 men) before anyone moved, then Oda's 38 (morale 221, skill 852, arms 85; 60% in his commander's unit) killed our lord's unit (outcome 5), our 58 split 20/20/20/20/20. On the same dice, Winter 1565's Train spent on Assign 100/0 (30 gold) holds the battle (outcome 6) and the game is won; from that Winter on 8 other dice streams Train and Assign each win 7 of 8 (the plague and the attack together are rare), so the Assign is priced out by staying SAFE, as Chris expected. **The win under men-first:** the rule fired once (Fall 1561), and the different command drew different rolls: the 1566 plague never came. A board that flips says nothing about the rule; the race does. The trace's command log showed eight rice buys in Fall 1561: `harvest_after`'s trial buys (it snapshots memory itself, not `forecast.held`), now ignored; one buy was made.

### #126 — The Fall hire budgeted to the threat: the men are strike capital, not only insurance (Chris, 2026-12-02)

Chris: *fall-hire should not kill growth unless we spend too much gold on it; maybe a Fall hire leaves no gold for the peasants; budget the buy properly.* #114's `fall_hire` hires the whole gap to the fief's own line (`own_need`). Budgeted (`FALL_BUDGET`, raced and removed): the fewest men at which the AI's own war choice (`aimed_state`, with the look-ahead) reads **1** SAFE / **2** not COMING; the gold left waits for the next turn's gift; the old gap when no affordable hire reaches it.

| `--preset best` (#124), seeds 6000-6019 + 7000-7019, 4 dice streams | won | vs #124 | old age | invaded after year 1 | 2nd fief |
|---|---|---|---|---|---|
| #124 (the whole gap) | 1,587 of 1,920 | | 105 | 69 | |
| 1: to SAFE | 1,560 | −27, z −2.0 (−16, −11) | 135 | 71 | −0.18 years (z −3.6) |
| 2: out of COMING | 1,507 | **−80, z −4.9** (−35, −45) | 149 | 103 | −0.06 (z −1.1) |

The gold saved reaches the economy (the second fief a little sooner) and the game still slows: old age rises by 30-44, so the later conquests come later. The men the whole-gap hire buys stand ready when an attack line opens; a hire priced as defence alone undervalues them, and "not COMING" also leaves a fief that one neighbour's hire turns COMING (later invasions 69 → 103). Any calculated hire (Chris: *this should be predictable; can it not be calculated?*) has to price the men as both: the defence they buy and the next strike's line they fill.

### #125 — The first turn under a COMING neighbour: hire, tax on T2 (Chris, 2026-12-02; kept, off)

Chris, stepping Musashi 7000 (the #124 player): COMING from the first turn, it raised the tax 20 → 51 and was taken that Spring by Takeda, 107 men against 19. #87's threat-first hire reads the old share-and-budget threat, not #113's aim, so it did not fire. **It was a dogpile:** the attack log shows two attacks that Spring, the first (share 54, 55 committed) won by us at the cost of 70 → 19 men, and Takeda then picked a 19-man fief at an 89% share (the turn-order cascade of #114, on turn 1); no hire buys 107 men. Musashi was invaded on 9 of seeds 7000-7019, nearly all in year 1. `expand.T1_HIRE` (`@expand.T1_HIRE=1` in `na1sim.dicerace`; off): on the first turn (Spring 1560) a fief COMING by `aimed_state` hires with all its gold; the tax waits for the second turn; searched openings (Noto) are untouched.

| `--preset best` (#124), 12 starts, 4 dice streams | won | vs #124 | year-1 invasions |
|---|---|---|---|
| #124, seeds 6000-6019 + 7000-7019 | 1,587 of 1,920 (82.7%) | | 144 |
| + T1_HIRE | 1,594 | +7, z +1.0 (+3 and +4 on the two sets) | 131 |

229 games changed (Musashi 107, Echigo 56). Echigo's −3 (Chris: *the easiest fief to defend; maybe the hire leaves too many men to upkeep after a win*) is a hire of 1-8 men on its first-turn gold; 46 of its 56 changed games are wins either way, and the 9 that flip go both ways (3 saved; 3 old age at year 41, 2 revolts, 1 year-2 invasion), so it reads as the dice after a small change. Without Echigo +10 (z +1.6), an exclusion chosen after the fact. Kept off, to combine with whatever else turns a first-turn survivor into a win.

### #124 — The tax bug, and the Summer rice by the AI's aim: 80% → 82% (Chris, 2026-12-01)

Chris, stepping through Suruga 6001 (now that `na1sim.trace` spells out each command, `Spy`): *in Spring 1567 it says tax from 30 to 55: what happened?* **A sim bug.** In Winter 1566 Suruga held off Hojo, and the won defence reset its tax to 30. `apply_conquest_outcome` $E03C ends in `cap_honganji_fief_tax_rate_at_30` $DFBC, which holds only the fiefs Honganji owns (owner 3, `defender_owner_is_honganji` $DB12) at 30. The sim capped the defending fief for every owner, won or lost, in the tactical path, the off-screen resolver and the faction handover (chapter 21's stale line), so every conquest and every won defence cost the player its tax and the turns, loyalty and charisma to raise it again. `game.cap_honganji_tax`; `oracle_vm.combat_conquest_check` now compares every fief's tax (MISMATCH tax8 in all six cases before, MATCH after; `oracle_vm` 21/21). **Every result before #124 was measured with the bug in.** The fixed baseline: **768 of 960** against 736 on the same boards and dice (seeds 6000-6019, 4 streams; +32, z +2.6; old age 105 → 74).

Chris's three opening points from the same game: **A**, the tax raised 20 → 53 (loyalty held at the cliff) and spent the next turn on 53 → 55; straight to the cap in one raise: 769 (+1, z +0.1), dropped. **B**, the Summer rice (Suruga gave 0 / 8 / 43 / 60 / 0 of 64 / 111 / 146 / 193 / 132 rice in its first five Summers, SAFE in four): *if you are SAFE you can give the Summer rice down to 1; if hunted you have to match men; we can calculate it.* `reaction.SUMMER_AIM` (`--summer-aim`): a fief SAFE by `expand.aimed_state` (the AI's own war choice, now and after the look-ahead, which harvests first in Summer) keeps only the least rice at which it still reads SAFE, and this Fall's upkeep, not a year's; a fief that is not SAFE keeps the shield's (mode 6) amount. **C**, the Fall order (gift in the Fall, hire in Winter; a neighbour fresh from its Fall hire attacks in Winter): the closest existing rule, #114's `--fall-hire`.

| `--preset best`, 12 starts, 4 dice streams | won | vs fixed baseline | 2nd fief (year) | invaded | old age |
|---|---|---|---|---|---|
| fixed baseline, seeds 6000-6019 | 768 | | 9.57 | 108 | 74 |
| B | 785 | +17, z +1.5 | **9.05** | 108 | 61 |
| C | 777 | +9, z +1.0 | 9.76 | 95 | 79 |
| A + B + C | 789 | +21, z +1.7 | 9.16 | 103 | 60 |
| fixed baseline, seeds 7000-7019 | 756 | | | 123 | 74 |
| B | 769 | +13, z +1.4 | | 128 | 58 |
| **B + C** | **788** | **+32, z +3.1** | | 117 | 49 |

B over both sets: +30 of 1,920 (z +2.0), the second fief **0.50 years sooner** (paired, z −9.1). C defends (later invasions 39 → 28) and costs tempo (the second fief +0.15 years, z +2.5), because it hires the whole gap to the fief's own line and leaves no gold for the peasants (Chris: *budget the hire properly*; next). **Promoted: `--preset best` adds `--summer-aim 1 --fall-hire 1`** (82% on seeds 7000-7019); the preset reproduces the raced B + C arm game for game, and with both flags at 0 the fixed baseline. `na1sim.dicerace` arms may set module flags (`@module.ATTR=VALUE`). Also seen stepping: 588 of the 16 stepper games' 5,728 player turns were a Train refused for no men (empty interior fiefs), open.

### #123 — What stops expansion: the price wall, and behind it the line (Chris, 2026-12-01)

Chris: *the main question is whether we are pricing invasion against growth properly, or if such a thing is possible; picking max MIRR is completing in the shortest time, so it is the lever against old age; the enemy growth rate is the interest, the pace of the game; the goal is to beat it.* **The pace** (`traces/fork/pace.py`, 36 games): enemy neighbours' men grow 3.6 / 3.9 / 2.5% a year (pooled, at 1 / 2-5 / 6+ fiefs), our harvest 30 / 12 / 9%, and r (MIRR's finance, reinvestment and terminal rate: the best small gift's IRR anywhere in the empire) 97 / 73 / 66% a year; at r = 0.15 a season a fief's income forever is worth 1.34 years of it. **The pace as the terminal discount** (lasting income at 4% a year, or for the lord's years left; `expand.PACE`, removed): 724 and 729 of 960 against the baseline's 736 (z −1.1, −0.65; the second fief 9.71, 9.72 against 9.64). A common rate rescales a gift's terminal value and a conquest's alike, so the ranking held.

**The walls census** (`na1sim.walls`, 48 games, seeds 7000-7003, 3,969 owner-seasons; every pair of our fief and an enemy neighbour put to the ledger's tests in order): the season has an attack line 22 / 54 / 68 / 81-83% of the time at 1 / 2-3 / 4-6 / 7+ fiefs; without one, **the price wall** (MIRR ≤ r) 59 / 37 / 25 / 13-16%; the gate (a fief COMING; under `--aim 4` HUNTABLE is quiet, #113) 1-4%; the header and staging past 8 seasons ≤ 1% (3% of pairs at 11+ fiefs). In spells of 4+ seasons with no attack line, 901 of 1,010 seasons were the price wall. With one fief the best attack yields a median 11% a season against r's 20%. (The ledger's `R_LOG` keeps an attack only above r, so "priced but under r" never shows there; a reading of it in this session that said price "never binds" was wrong.) **The hurdle lowered** (`expand.ATTACK_HURDLE`, removed): an attack line above 4% a year **731**, above 30% **738**, against 736 (z −0.4, +0.2); the second fief 9.48 / 9.51 against 9.64. With the price wall gone the same games wait on the same thing: men for the line.

**The line, split** (`na1sim.trace` now records `walls.probe` once a season; the stepper shows it): win (`fought_need`), hold (the extra the survivors need to hold the prize), keep (what the source keeps against its other neighbours). Suruga 6001 (Imagawa, 41): one fief for 18 years; Spring 1566, Shinano at 41 men costs 580 = 97 + 211 + 272 against our 132, and the keep grows 202 → 361 by 1576. Musashi 6008: from 1564 to 1574 the attack on Suruga passes every wall, but our men grow 97 → 486 while the line grows 259 → 821 (the keep alone 155 → 432): the line recedes faster than we close on it. **The keep is the largest share of a one-fief line**, and it grows with the neighbours. Six cases traced into the NA1 Season Stepper (`na1sim.stepper`, `stepper_cases.json`). Next (Chris): step through them.

### #122 — The SAFE hires off: risk pricing ties the baseline (Chris, 2026-12-01)

Chris: *it is fair to do the no-hire for SAFE test, but the hire is more deterministic than the testing shows.* **The fork test with the AI's aims** (`fork.py` records `ai_war_aim` before and after the hire): of 379 forks, **373 had no neighbour aiming at us**, now or after its biggest recruit; in 348 of them neither branch lost the fief early on any of 6 dice. The 6 aimed forks are too few to read (the baseline already hires for COMING). **r3 with SAFE's hazard 0** (a SAFE hire buys nothing, so it never fires; 10 hires a game against 16): **737 of 960** against the baseline's 736 on seeds 6000-6019 (z +0.1); old age 102 (r3: 126, baseline 105), later invasions 42 (43). r3 itself 725 (−11, z −0.75; −27 on seeds 3000-3059). Imagawa (start 6, 41 at the start) is the one start every risk arm costs, on both seed sets (baseline 49 of 80, the arms 34-45). `--mirr-risk` stays off.

### #121 — One hire forked: what insurance buys and costs (Chris, 2026-11-24)

Chris: *the more insurance one buys the longer the clock; starting age is a real parameter; insurance costs economy, and at higher levels the AI grows faster.* **The clock**: the natural death roll starts at 70 (78 old-age losses died at 69-73, 9 earlier at health 0); starting ages run 15 (Omi) to 41 (Imagawa). P(win) given alive, one fief: .97 / .94 / .88 / .65 / .11 with 50+ / 40-49 / 30-39 / 20-29 / 10-19 years left. **`na1sim.fork`**: the baseline plays; at a one-fief turn where r3's `risk_hire` would hire and the baseline would not, the turn is replayed both ways on the same 6 dice (240 games, seeds 5000-5019, 379 forks, 2,274 pairs). **One hire costs 1.9 points** (88.9 → 87.0%, z −2.3): old age +2.3, invasions −0.5 (z −1.1); the second fief 0.33 years later (z +5.3); harvest 5-9% behind for 8 years; **our men fewer from the second year** (184 → 179 at 3 years, 336 → 319 at 6: the economy that buys men compounds). By years left: −0.8 / −1.1 / **−5.0** at 45+ / 35-44 / under 35 (z −1.8 for the split). 90% of the forks were SAFE fiefs, where the hire bought −0.1 points of invasion (±0.4).

### #120 — The dice: #118's gains were noise (Chris, 2026-11-24)

Chris: *r3 and r5 were best, and some seeds worked better for r3, others for r5; get the best of both.* **The control** (`na1sim.dicerace`: the same 240 boards, the play and machine rng reseeded): the same player wins **172-192 of 240** on four dice streams; one arm on two streams disagrees on ~73 games, r3 against r5 on the same stream on 39-50. The r3-over-r5 boards do not repeat (the difference correlates 0.03 across dice). Over 1,440 games (four streams of seeds 3000-3019, fresh seeds 3020-3059): baseline **1,107 (76.9%)**, r3 1,080 (−27, z −1.7), r5 1,086 (−21, z −1.25); both trade later invasions (63 → 38, 36) for old age (137 → 191, 187). Insurance only while one fief is held, through 1563: 1,098 (−9, z −0.4). **A 240-game race moves ±10 on the dice alone**; a promotion needs paired multi-dice races. The baseline's true rate is about 77%.

### #119 — The hazard from the cartridge: it ranks the risk, it overprices the top (Chris, 2026-11-23)

Chris: *the game is fairly deterministic (some RNG: the attack-anyway roll, the 10% it does not attack, plague and typhoons); much of these players is getting the AI to focus on someone else; we just have to price what we can really insure against.* `MIRR_RISK & 8` (`hazard_formula`; off): for each enemy neighbour on a board with our men set to the candidate, aimed at us now or after the look-ahead → it attacks with 0.9 (the military pass) × the relations veto failing ($8271); our pick with only the commit-ratio gate shut → the 1-in-100 wildcard; it commits 59.5% of min(2 rice, men, gold) (67% from a capital, $9040); we lose 1 − `ev.p_held` (#45's defence table, reused); plague a mixture (q = 1/4 or 1/8 of seasons × 3/40 a fief; men to 74.5%). **Calibration** (`calib.py`, 36 games, 11,514 border fief-seasons): predicted 162 losses, 191 lost; monotone (predicted ~0: 0.45% lost; 1-3%: 7.4%; 60%+: 48%), but a floor of ~0.5% it cannot see (cascades, the wildcard, the border moving), the middle under by 3-5x (picks flip on other fiefs' moves within the season) and the top over by 1.7x (an aimed attacker gets us about half as often). **177 of 240** (`--mirr-risk 9`; against #113's 189: saved 20, lost 32, z −1.7): later invasions 5, old age 34, revolts 6: the top's overprice is where a hire's value comes from, so it over-insures. Next: the turn order (who moves before the aimed attacker, whether its pick survives to its slot) for the top, from the cartridge, not a fitted scale.

### #118 — Risk in MIRR: the hire priced as insurance, and the tables' limit (Chris, 2026-11-23)

Chris: *MIRR is supposed to pick the turn command with the speediest return; maybe we are not including risk? That raises the question whether our MIRR can see what #101 did.* It could not: MIRR priced gifts, transfers and attack lines, only the attacks carried risk (p_win, p_hold, RISK_SRC), a gift in a fief about to fall counted every harvest, and the defensive hire was no option at all (#101's secure rung fired it off the old COMING). **The hazard census** (`hazard.py`, 48 games of #113's player, 67,000 fief-seasons; the chance a fief is lost before our next turn there): COMING under 50% of its line 49%, 50-80% 34%, 80-100% 2.6%, at the line 4.0%; HUNTABLE 3.9 / 1.9 / 1.1 / 0.26%; SAFE with a line 4.5 / 0.94 / 0.11 / 0.37%; interior 1.1% (514 of the 784 losses, by count). One fief SAFE: 0 lost in 1,566 seasons.

`expand.MIRR_RISK` (`--mirr-risk N`, a bitmask; off): **1** a gift's harvests count at (1 − h)^k (`own_irr`, `reinvest_rate`), and `risk_hire` makes the hire an option: n men to 80% of the line or to it, their gold now and upkeep each Fall, against the survival bought times the fief's worth (its harvest annuity and stores; the game, `GAME_P` = 189/240 of the board's harvest annuity, when its loss ends it: Chris, *with retreats the capital is not as load bearing; if there is nowhere to run, it is*, so the capital with no owned neighbour to Flee to); it hires when that IRR beats the fief's own risky gift and r. **186 of 240** (against #113's 189: saved 19, lost 22): later invasions 14 → 6, old age 17 → 28; Takeda 15 11 → 14, Ashikaga 13 13 → 16, Imagawa 6 11 → 7. **+2** the hire's rival includes the best attack line's MIRR (the cost of not attacking): **191** (saved 21, lost 19, z +0.3; Imagawa 13). **+4** the hazard split by empire size (Laplace-smoothed, monotone in men): **192** (saved 23, lost 20, z +0.5; Takeda 16). **7**, both: **183** (z −0.9; invasions back to 12: the opening's insurance priced low and outbid by the attack line, it stopped hiring). Paired races move about ±6 games on seed noise (√(saved + lost)); the tables tune inside it. Chris: *turn these tables into principles; the game is fairly deterministic; much of these players is getting the AI to focus on someone else; we just have to price what we can really insure against.* Next: the hazard from the cartridge (the AI's pick with the look-ahead and plague's expected cut, × 0.9 military pass × the relations veto × the attacker's battle odds on its commit), the census as its check.

### #117 — Two questions in one label: the split, and the trade it cannot escape (Chris, 2026-11-23)

Chris: *we lost something with the new codes; I am not sure it is lord-specific yet; we need to see how the old games made the winning moves and why the new classification missed them.* Of #113's 14 later invasions, 13 were one-fief openings in years 2-7 and 9 were wins for #101. **The traces** (`--aim 0` now replays #101: the preset fills only flags not given, `--strike` excepted since it defaults to 0): Suruga 6/3017 under #101 read COMING all opening (a neighbour's share over 47) and the secure rung spent every Fall's harvest on men, 73 → 109 → 129 → 177 → 196 → 226, its line; under `--aim 4` it was nobody's pick, SAFE, the Fall gold piled up (118, 196, 263, 379) and went to the peasants each Spring, 124 men when Hojo (Musashi, fief 2) turned with 180. Hida 5/3011 the same (64 → 85 → 118 against 54 → 75). The label answered two questions: *will they attack us this season* (the AI's own pick: the gates) and *if they turn to us, can we hold* (the share and budget test: the fief's own line, since picks flip).

`AIM = 5` (`--aim 5`, `gate_empire`; off): the empire-wide gates and the post-strike check read `aimed_state` with its look-ahead; each fief's own responses keep #101's states. The four traced games all won, sooner (Suruga 1587, Hida 1582, Echizen 4/3002 1589, Iseshima 12/3000 1583). **181 of 240** (against #113's 189: saved 20, lost 28, z −1.2): later invasions 14 → 5, old age 17 → 34; Suruga 11 → 4 (3003, 3005, 3013 died at 14, 14 and 11 fiefs: the old lines cost the tempo of the shortest clock). `--aim 5 --aim-min 2` (#101's local states only while one fief is held): **183** (invasions 6, old age 31). Per start against `--aim 4`, the opening's line helps Uesugi 1, Asakura 4, Hida 5, Tokugawa 7 (+6) and costs Hojo 2, Imagawa 6, Kitabatake 12, Ashikaga 13, Takeda 15 (−12): the trade is the lord's, not the label's.

### #114-#116 — Bad prediction or the dice? Neither: the timing fixes do not pay (Chris, 2026-11-23)

Chris: *SAFE can go COMING on a flip too: the lowest fief hires and makes us lowest, or it is invaded so it is no longer lowest. Is it rare for the AI to buy outside the Fall? I would think the biggest surprise is a plague. We need to know if it is bad prediction or RNG.* **The census** (`misses.py`, `misses3.py`; 16 games of #113's `--aim 4` player, the four opening losers among them): of 433 AI attacks on our fiefs, the state at our last handover (after our own move) was COMING 189 (54 fell), HUNTABLE 203 (5 fell), SAFE 41 (22 fell). The 41: 20 came from a fief that was ours at the handover (the season's order is shuffled once; a fief taken early takes its own slot later as an AI fief), 12 the 1-in-100 wildcard (the cartridge's own choice said no even then), 7 the attacker's old pick grew, 5 plague on us (117 → 61, 46 → 12), 1 the attacker past the worst-case hire. **The AI hires in the Fall**: 2,063 of 2,516 hires, 57,225 of 63,733 men (90%). The losses are on the response side: 50 of the 54 COMING fiefs that fell were short of their line at the handover, 35 without the gold to close it.

**#114**, `expand.FALL_HIRE` (`--fall-hire 1`; off): in the Fall a flagged fief short of its line hires to it first. **186 of 240** against #113's 189 (saved 10, lost 13, z −0.6); later invasions 14 → 14, old age 17 → 20: the fifth turn taken from the economy that lost (#87, #102, #110, #112). **#115**, `expand.GIFT_RESERVE` (`--gift-reserve 1`, a guard in `policy.give_peasants` covering every gold gift; off): a flagged fief's gold gifts keep its line's hire cost (cliff gifts exempt). **187** (saved 10, lost 12, z −0.4). **#116**, `expand.CASCADE` (`--cascade 1`; off): a fief aimed at by an enemy yet to move this season (`m.acted`), short of its line, is reinforced first, by a Move if adjacent, else a Send of the gold its shortfall costs less what it holds. **185** (saved 5, lost 9, z −1.1). Echizen 4/3010 shows the limit: both attackers moved before our Fall turn. What is left is mostly the dice and the turn order; #113's `--aim 4` stands alone.

### #113 — The states read off the AI's own war choice: SAFE, HUNTABLE, COMING as Chris meant them (Chris, 2026-11-23)

Chris: *why does SAFE toggle on and off so much, and why does a COMING fief so rarely get attacked? I might be missing a gate. The states were: SAFE, we are not the smallest target of any neighbour; HUNTABLE, we are someone's smallest but a gate (men, rice, gold) holds, a precarious state, since a harvest or a windfall can lower it quickly; COMING, someone's smallest and every gate clear, only the dice hold them back. COMING can be eternal (Kaga under Noto, or a late pocket with one enemy left), and there "safe" is the other gates. All SAFE should be not COMING, and we need to look ahead: the flip between HUNTABLE and COMING is tenuous.* **The census** (`toggles.py`, `toggles2.py`; 12 games of #101's player, 17,664 player fief-seasons): `fief_state` tested share of provisioned men > 47 and budget >= shield, which says "could be picked", not "is picked": SAFE 17,280 fief-seasons attacked 6 times, COMING 303 attacked 41 (13.5%); the 105 flips out of SAFE were a neighbour's men growing (39), both sides (31), our own men falling (20), a conquest moving the border (15). **`ai_vm.ai_war_aim`**, `ai_try_war_attack` $949A without its dice (the commit gate at its widest roll, the relations skip and veto not firing, the 1/100 wildcard left out): AIMED (picked, every gate clear) 71 fief-seasons attacked 39 (55%); picked but gated 1,073 attacked 2; not picked 16,520 attacked 6. The target is always the weakest: `pick_ai_attack_target_fief` $9423 starts at the first fief of the attacker's neighbour row and walks to a weaker one only while it stands on a player fief, stopping at the first AI fief, so it never picks the player over a weaker AI neighbour (Owari's row is Mikawa, Mino, Iseshima: Tokugawa's 71 men lose the pick to Mino's 48, which is why Oda opens on Mino). What the player gets is a lower commit bar: a player fief so picked is hit at over 47% of the men, against ratio − 10 − rng(skill×3) > 60 for an AI fief; a row that starts with an AI fief never takes the player branch.

`expand.AIM` (`--aim N`; off): **1**, an old COMING nobody aims at is SAFE: **186 of 240** (against #101's 185: saved 24, lost 23), old age 29 → 13 but later invasions 5 → 18, every one a one-fief opening. **3**, the three states read off `ai_war_aim` (`aimed_state`): first **0 of 240**, the eternal HUNTABLE (fiefs 12 and 7 always someone's pick) froze the empire through every all-SAFE gate (955 men beside a 257-man target for twenty years); `quiet()` lets HUNTABLE pass the empire-wide gates (the fief's own line still answers it): 69; `grade()` in the post-strike check (the source that just sent its army reads HUNTABLE): **186** (old age 19, later invasions 15). **4**, the look-ahead: a harvest alone never moved a label (the gates bind on men: the ratio, and min(2 rice, men, gold)); each neighbour's biggest recruit (`forecast.grow_ai` at p=1): 186; then **every** AI fief's recruit, after every fief's harvest in Summer (a neighbour's pick turns on its own neighbours' men; Echizen 4/3010 read SAFE in Summer, and in the Fall fief 8 had harvested and hired 45 → 69, leaving Echizen fief 10's weakest: 10 hit 62 men with 52, 5 took the 8 left): **189 of 240** (saved 25, lost 21, z +0.6; wins 2 years sooner), old age 29 → 17, later invasions 5 → 14. `--aim-min 2` (the old states while one fief is held) 183: the opening holds both halves of the trade. The openings still lost: the alarm rings with nothing in the treasury (the reader gives every Spring's gold and every Summer's rice while SAFE; Echizen sat at 62 men under a line of 101 with 75 gold for a year). The old COMING kept that reserve by accident.

### #112 — Standing fiefs up: unsafe spells are short, and hiring before the tax costs the economy (Chris, 2026-11-23)

Chris: *something is missing in getting new fiefs up and running sooner; it is silly that it thinks it can stand them up faster alone; I get the morale, but rice to feed men? We are drowning in rice. With the other fiefs maxed, new fiefs can be sent gold and rice almost every turn; they should manage two buys of men a year and still give rice for morale and wealth. We should not have to risk the empire to stand up a new fief.* **The census** (`standup.py`, `standup2.py`; 12 games of #101's player): new conquests are mostly SAFE at once (185: seasons to SAFE quartiles 0 / 0 / 1); any fief's spells out of SAFE, 179, quartiles 1 / 1 / 2 seasons (one of 51). On the 258 unsafe turns the fief had the gold and morale to hire 179 times (no gold 52, morale under 55 27) and did: hire 144, **the ladder's tax rung 72**, the reader 38. Donors sent to unsafe fiefs 158 times: 27,399 gold, 5,588 men, **no rice** (the safety line asks only for rice its own harvest cannot feed). `expand.SECURE_FIRST` (`--secure-first 1`; off): an unsafe fief short of its line hires to it before the tax rung. **173 of 240** (against #101's 185: saved 13, lost 25, z −1.9), econ y20 0.69 → 0.66, 11 more games to age. A tax raised now compounds through every harvest after it; a hire a season late costs less. With #87 (every fief), #102 and #110, the fourth time a turn taken from the economy outside the one-fief opening has lost.

### #110-#111 — Owari's logistics: men marched toward unsafe fiefs, and the surplus rice sold (Chris, 2026-11-23)

Chris, stepping through Owari 3001 at skill 2 (#108's stepper; without `--preset best` it plays the plain player): *Omi is taken; ever since, the economy grows while Mino and Omi struggle to stay SAFE; Mikawa hires a lot but never attacks, since Mino and Omi are not SAFE; why can we not transfer men, gold or rice to Mino and Omi? The Mikawa men do very little. Why can the capital not be a true depot, no men, feeding everyone? And we end with lots of rice everywhere: we should be able to do something with it.* The code: in `empire_move` a fief's spare men Move only to an adjacent line; marching a step toward a farther fief was only for the attack line, so a back fief's men never reach an unsafe fief two steps off (gold reaches any fief by Send, #74); the capital's garrison is #92's floor (Chris: *the trouble with only men on the front is that losing one makes an exploitable hole; I would rather stop losing the front than hedge*: later); the surplus rice only went to morale (#88).

**#110**, `expand.MARCH_SAFETY` (`--march-safety 1`; off): spare men march a step a turn toward a COMING or HUNTABLE fief up to 4 steps off, each march pledged against its shortfall. **176 of 240** (against #101's 185: saved 4, lost 13, z −2.2), 8 more games to age; marches 2,842 → 4,113: each takes a turn a fief would have spent on a Send or a hire (#83's and #100's lesson).

**#111**, `expand.RICE_SELL` (`--rice-sell 1`; off; Chris: *it needs a merchant and the fief low on gold so the cap does not hurt it, and not on a Summer turn*): a topped-out fief outside Summer, a merchant here, gold under half its header, sells the rice over its shield and a year's upkeep, only as much as its treasury can take (`effect_sell_rice_for_gold` $8B0A). **183 of 240** (saved 6, lost 8, z −0.5), wins about half a year sooner; 1,073 sales turned 712,000 rice into 1.18 million gold, mostly in fiefs with nothing left to buy. Off.

### #108 — The stepper played an old player: `na1sim.trace` now takes long_game's flags and preset (Chris, 2026-11-23)

Chris: *rerun Suruga 3001 at skill 1: the stepper shows he makes it to 16 by Spring 1577, then collapses, and could finish before old age at Spring 1589; if that is still happening and we can avoid the disaster, we might find a few more wins.* On the current player (`long_game --preset best --skill 1`) Suruga 3001 **unifies in 1580** (year 21): 7 fiefs in 1574, four lost to Oda over two seasons of 1575 (Mino, Shinano, Echigo, Musashi), 9 by 1577, 12 by 1579, all 17 in 1580. The stepper had built its own job with only the #65-era flags (strike, stage, combine, capital first, capital guard, secure, ladder): with them the same seed never unifies and the lord dies in Spring 1589, Chris's game. **`na1sim.trace` now parses `long_game`'s own arguments** (`long_game.parser()` and `jobs_from()`, factored out of `main`), so `py -3.14 -m na1sim.trace FIEF SEED OUT.json --skill 2 --preset best` steps through exactly the raced player, and records every flag in the trace.

### #106-#107 — Hatakeyama's opening wired in: Noto's first unifications; and the attack line's keep that counts its own target (Chris, 2026-11-23)

Chris: *wire in the Hatakeyama opening and race Noto, then look at specifics to see why they never get rolling.* **#106**: `long_game --opening` (default: the searched opening where a start has one; `none`; or a comma list of `policy.OPENING_ACTIONS` steps), `OPENINGS = {0: ("hire", "tax", "rice>peasants")}`: the #4x search's best for Hatakeyama (Spring: hire with all the gold; Summer: the tax to 55; Fall: the harvest's rice to the peasants; skill 1, 12.7% → 30.7% alive at year 3), played by `policy.plan_policy` before the tail. Noto at skill 2, the #101 player, 100 seeds: **alive at year 3, 10 → 32**; over 70 years **3 of 100 unify** (none had in any race). How the 100 ended (`na1sim.triage`): revolts 22 (20 in year 1: 13 before his first command at morale 23, 7 on turns 1-2 as the hire dilutes it, the trade the search accepted to halve the invasions), invaded before turn 1 6, in year 1 36, later 22 (years 2-41), old age 11 (4 never past 5 fiefs, 7 stalled at 7-14). 62 die in year 1; of the 38 survivors 3 unify.

**#107**, why one never got rolling (`whystuck.py`; 3007, one fief for 50 years): Noto's header is 960; by year 20 an attack line on Kaga (Takeda, 153 men) stood 9 men short (542 against 361 + 190); at year 24, 673 men against a line of 513 + 272: **the keep is `own_need`, Noto's share line against its enemy neighbours, and its only one is Kaga, the fief it attacks** (on a win Kaga is ours; a loss is priced by #94's RISK; Kaga kept 1,184 men against Noto the same way in #82). `expand.KEEP_EXCL_T` (`--keep-excl-t 1`; off): the line's keep answers the source's other enemy neighbours, the capital's line and the floor. 3007 takes Musashi and holds two fiefs at year 24. But on the 12 live starts **174 of 240** (against #101's 185: saved 10, lost 21, z −2.0), 11 more games to age; Noto 3 of 100 (saved 2, lost 2). Every source then strikes thinner, where #94's hazards were measured with the old keep. Off.

### #105 — Noto's single entry: two blockers pin the attacker's commander to one cell on every coin; the battle is still lost on numbers (Chris, 2026-11-20)

Chris: *Noto has only one way in, and it is narrow; the leader lands at (1,2) or (1,4), easily covered by two units: if we place (2,3)/(2,4), does it force the leader to a more open spot? There are only 10 setup spots and 10 units in all; we should be able to manipulate this opening.* The atlas (`deploy_case` in `tools/battle-entry-atlas.py`, the ROM's scan $9954 with our units placed first, as the human defender places): Noto (fief 0) is entered only from the west (Kaga), the seat far east at (9,1), the attacker's strip x 0-3 with 10 open cells; on the coin his commander lands at (1,4) (guards (1,3), (2,4)) or (1,2) (guards (1,3), (2,3)). **With ours on (2,3)/(2,4) he lands at (3,1) on all four coins** (guards (2,2), (3,2)): the strip's corner on the open field. Units placed beside (3,1) make the scan fail (a random drop); **every pair two hexes off ((4,0), (4,3), (5,0), (5,1), (5,2)) keeps the landing at (3,1)**. `plans.NOTO` (`long_game --plan strike|hold|trap` at start 0): the lord on the seat, the blockers on (2,3)/(2,4), hitters on (4,0)/(5,1); `trap` sends the blockers away once the landing is done (their work), the hitters strike.

Noto's first three years, 100 seeds, alive: **doctrine 10, strike 4, hold 4, trap 9**. A traced pair: 26 attackers against our 48, held (his commander killed on day 2, as planned); 63 against 39, lost: under the 20 × 5 split each of our units holds about 8 men, the blockers inside his strip take his guards' and drops' blows on day 1, and the 8-man hitters cannot kill a 19-man commander. The landing is ours to choose; the battle is decided by the year-1 armies' size, as at Musashi (#104). Off.

**Conditional, and the rebels** (#109, Chris: *8 men each will not kill many invasions, and he has no time or gold to reorganize; force it if the attacker's troops are X or less, otherwise go full defensive; it might work against a rebellion, as those tend to be 50/50s*). `plans.TRAP_RATIO`, `--plan trapif`: the trap only against an attacker with at most our men, else the doctrine. With Hatakeyama's opening (#106), alive at year 3 over 100 seeds: **doctrine 32, conditional trap 25**: even against a weak attacker the doctrine, its five units kept near the castle, beats the trap's two blockers in his strip. Rebels (attacker 50) at Noto get the whole board (edge 0): their commander lands in the far east corner beside our castle ((10,4) or (10,3)) on half the coins and in the west on the other half, where the blockers pin him to (3,1) as they pin Kaga's; a rebel plan would need both corners. Noto's tactics are closed: his losses are the dice of year 1 (Chris).

### #104 — Hojo's chokepoints: Musashi's pocket is held as planned, and his early battles are lost on numbers (Chris, 2026-11-20)

Chris: *Hojo has possibilities. From the north the coin flip sets him up in the corners; we cannot fight the leader, but there are two chokepoints, (4,1)/(4,2) covering (3,1) and (6,0)/(6,1) covering (7,0), close together: put 1/3 on one side and 2/4 on the other with the leader in the castle; after the attacker's setup the unused side comes to (5,0)/(5,1) to reinforce the attacked side. From the west the (4,1)/(4,2) choke still holds. I do not think Hojo can win every combat, as space is tight, but this can give better odds.* The sim's Musashi (fief 2) agrees: the castle pocket (columns 4-6, the seat at (6,4)) has two ways in, the west gap (2,1)/(3,1) and the north-east gap (7,0) (column 7 blocked from row 1 down, so the east column is a dead end); from the north his commander lands at (10,0) or (0,0), from the west at (0,4) or (0,0) (`assets/maps/battles/entries/atlas.json`); the north strip covers rows 0-2, so his random drops can land inside the pocket. `plans.MUSASHI` and a `choke` mode on `PlanPlayer` (`long_game --plan choke` at start 2): north, 1/3 at (4,1)/(4,2) and 2/4 at (6,0)/(6,1), the commander on the seat; once his commander's side is known the pair on the quiet side moves to (5,0)/(5,1); west, 1/3 at the choke and 2/4 behind it; each unit strikes what comes next to it (his commander first, else the weakest), our lord fights only at the seat.

Hojo's first three years, 100 seeds (`chokeprobe.py`): alive after three years **43 under the chokepoints, 47 under the doctrine**. By the attacker's men over ours: under 1× from the west the doctrine holds 46 of 55 and the chokepoints 48 of 55; 1-2× 4 of 17 against 1 of 17; **at 2× and more, 0 of 29 and 0 of 32**: most of Hojo's early deaths are battles at twice his men or more, lost under any placement (our commander falls in the castle, outcome 5). Hojo's problem is numbers, not formation: the plan stays available, off; the lever is men in the first year.

Chris: *coming from Suruga and Shinano, do three hitters stand a chance against the leader and guards, or is it too tight? A second hit on the same unit every turn helps, but not enough to beat high odds: at best it beats 1:1+, at worst it slows the attacker.* `plans.MUSASHI_HIT` (`--plan chokehit`): from the west, slots 1-3 on (0,2) (1,1) (1,2), two hexes off both coin landings, striking his commander and the guards in the way, slot 4 holding the choke at (4,1), the lord on the seat; from the north the chokepoints. West battles over the same 100 seeds: under 1× held 47 of 55 (doctrine 46 of 55), 1-1.5× 1 of 8 (2 of 6), 1.5× and more 0 of 13 (0 of 16). A traced battle (54 men against 54): every unit about 11 men under the 20 × 5 split; on day 1 the guards stand between the hitters and his commander, and one exchange with the 15-man guard takes two of the hitters to 1-2 men. Too tight: split five ways the hitters do not survive the guards, and the extra hits do not change the bands. Off.

### #102-#103 — Two opening rules that do not help: hiring for an unpicked COMING fief, and jumping the tax (Chris, 2026-11-20)

**#102**, `expand.THREAT_COMING` (`long_game --threat-coming 1`; off): #87's threat-first hire (the one-fief opening hires to its men line before the tax rung) also for a COMING fief no neighbour has picked yet (4/3008, 5/3015, 15/3016: a man short of the line). With the tax step: **88 of 240** (against #101's 185: saved 6, lost 103), invaded 23 → 102, econ y20 0.69 → 0.56: before anyone picks it, a COMING fief's men line answers every neighbour's budget, and hiring to it every turn starves the opening. #87's rule (only once a neighbour has picked the fief) stands; a narrower rule (only the men missing) is open.

**#103**, Chris: *if fiefs with 70+ loyalty are using tax steps, do not: go straight for 55%; 59+ might get away with a gamble too, but A/B compare: an early loss may be the same as a death.* And: *70+ can jump to 55% with no risk; it is the 45-69 ones that gamble.* `expand.TAX_JUMP` (`long_game --tax-jump N`; off): loyalty at N or more takes the tax straight to the cap. With the tax step: **70: 185, identical game for game** (the rung already takes the largest raise that keeps loyalty over the cliff, so 70 already goes to 55; the creep happens only at the cliff); **59: 180** (saved 12, lost 17), econ y20 0.66, start 14 17 → 13: the gamble from the 45-69 band costs. **Promoted (#101):** `--preset best` adds `--tax-min-step 5`: 185 of 240.

### #101 — The early one-fief deaths, traced turn by turn: the tax rung crept two points a turn. 185 of 240 (Chris, 2026-11-20)

Chris, reading #99's run (183): *we optimized this pretty hard, but concrete examples can fill in details; we only have to play 3-4 years.* `earlydeaths.py`: every death after our first turn and before year 4 (17), each turn's action and state and every battle at our fief. **The tax rung creeps**: Asai 10/3019 raised the tax 20 → 44 on turn 1 (loyalty 58 → 45, just under the cliff 46), then 2 points a turn, 44 → 55 over six turns, because a 2-point raise on 45 loyalty drains 45 × 2% = 0, which keeps the rung's test (loyalty after the drain at least the cliff − 1) true; all the while COMING, a man short of its line (58 against 59), with 58-138 gold to hire him. The same in 4/3004 (six turns), 4/3008, 5/3015, 15/3016. Chris: *you lose stat points each time you raise it, too* (each raise drains loyalty and wealth, `econ.tax_effect`, and costs the lord a point of charisma, `set_tax` $9A1B); *those struggling to get high taxes need a better player that takes their position into account.* `expand.TAX_MIN_STEP` (`long_game --tax-min-step N`): the rung fires only for a raise of N points or more, or to the cap.

| the 12 live starts, 240 games | won | paired | invaded | win year |
|---|---|---|---|---|
| #99 (`--preset best`) | 183 | | 25 | 26 / 30 / 34 |
| **+ tax step 5** | **185** | saved 5, lost 3, z +0.7 | 23 | 25 / 29 / 34 |

10/3019 and 4/3004 survive their first five years. **Promoted:** `--preset best` adds `--tax-min-step 5`. The second pattern in the traces: 4/3008, 5/3015, 15/3016 were COMING and one man short of the line, and #87's threat-first did not fire because no neighbour had picked them yet (`threats` empty): #102.

### #100 — The defensive Assign: a capital out of an attack's split costs more turns than it saves (Chris, 2026-11-20)

Chris, on Hojo 3019 (#99): *poor Hojo, he went with the army and lost; it brings up reassigning if the fief is not SAFE; 100/0 might be fine for now.* `expand.DEF_ASSIGN` (`long_game --def-assign 1`; off): a capital that is not SAFE spends its turn on an Assign to 100/0 (every man in the lord's unit). First with the commander row under half the army: **169 of 240** (against #99's 183: saved 21, lost 35, z −1.9), 416 Assigns in 228 games, nearly all on turn 1: every capital starts in the scenario's 20 × 5 (the split the defence doctrine does best with, #43) and many are COMING on turn 1, which they then spent reshaping instead of hiring (Hojo 3019 died on turn 1 instead of fleeing at year 18). Then only under 10% (an attack's 1/99): **179** (saved 6, lost 10, z −1.0), 203 Assigns in 148 games: a capital that is also the striker swings between the attack's split and the defence's, each swing a turn. With #99's Flee the 1% commander runs instead of dying, which covers the case at no cost of turns. Off.

### #99 — The 180 run read by start: the revolts are the fluke, and the Flee that missed. 183 of 240 (Chris, 2026-11-20)

Chris read #95's run (180) start by start: Uesugi a revolt (a won game that revolted after unifying) and a turn-1 invasion, so maxed if the revolt is the 1-in-1,000; Hojo 8 turn-1 invasions (parked until tactics), a revolt, and a year-18 invasion at 2 fiefs (*were they disconnected so he could not flee?*); Asakura 3013's 5-fief invasion (#97's output wipe); Imagawa's early losses and eight age-outs at 2-12 fiefs; *more revolts than I would like*.

**The revolts** (`capprobe3.py`): past turn 1, all four came to an empire of 1-2 fiefs in years 11-18 (2/3004, 10/3011, 15/3008, 5/3012), at capital morale 52 / 86 / 56 / 401 and charisma 93 / 77 / 125 / 110: neither roll can fail at 45 or more (`_roll_failed`), so each was the 1-in-1,000 draw (#85's estimate, about 5% of games), and a one-fief empire's only fief is its capital, where the rebels' morale (the header less ours, about 1,500) wins.

**Hojo 3019**: Shinano (15) was his and bordered the battle fief, but the Flee never fired (#96's `Fleeing`, on in `h96_fb`). The day-by-day trace: our commander held **9 men** (the capital still in an attack's 1/99 split, #75); the enemy's 21-man commander closed over eight days, and on day 9 the doctrine sent ours to attack him and he died; the lethal test simulated only the enemy's blows. Fixed: units within two cells count (the attacker side acts first each day), and the commander also flees on **the ROM's own flight test for a lord** ($A84D: his men doubled under the enemy men next to him; here 18 against 21, a unit more than twice his strength). Hojo 3019 then flees in year 18, reaches 5 fiefs and lasts to year 43.

| the 12 live starts, 240 games | won | paired | invaded | revolts |
|---|---|---|---|---|
| #95 (`--preset best`) | 180 | | 29 | 6 |
| **+ Flee (lethal, or the ROM's test)** | **183** | saved 5, lost 2, z +1.1 | 25 | 4 |

Tokugawa 20 of 20; start 5 16 → 18. **Promoted:** `--preset best` adds `--flee 1`. **Open:** the capital that keeps an attack's 1/99 split defends with a 1% commander, and at the capital his death is the faction: reshaping it back, priced for the turn it costs.

### #98 — Disaster cliffs: a recovery that works, and cliffs that are rare (Chris, 2026-11-20)

Chris: *the formula is less useful, but we need recovery.* `expand.RECOVER` (`long_game --recover 1`; off): a fief at output 0 Grows first with the gold over its upkeep reserve (after the wipe the drain takes from a loyalty of 0, so it costs nothing; and the ladder no longer spends the wiped fief's every turn on a peasant Give the cartridge refuses); a rank-0 `recover` ledger line has the donors fund its Grow and upkeep; in Spring and Summer a rank-0 `upkeep` line covers any fief whose gold and this Fall's income will not pay the army's upkeep (4/3013's 397 → 20 men). 4/3013: the capital Grew 685 gold in year 31 (output 0 → 210) and the game ends in old age at year 45 instead of an invasion at 31.

Chris: *if loyalty drops to 0, is that not an instant revolt? Pad before the cliff?* Revolts roll on morale and charisma (#85), not loyalty; riots roll on loyalty, but `riot_eligible` ($9DA3) also requires output > 0, so a fief at output 0 cannot riot; once Grown, a loyalty of 0 fails every sweep's roll and the 1-in-4 gate decides, and a capital riot cannot be paid off under 25 loyalty: the recovery must follow its Grow with a gift past 45 at once (the ladder gives 60 a turn). Padding: disasters hit about 10% of fief-years (typhoon 3.75%, output × about dams × 90%; plague about 6%, × 50-99%), so output 2 is one or two hits from 0 and output 50 about ten; the Grow's drain is half its gain's share of output, cheap high and brutal low (100 → 120 drains about 8%, 2 → 50 drains 50%): a floor would be kept with small top-ups before the decay.

On #95's player (180): **179 of 240** (saved 0, lost 1; 239 games identical). **Three fiefs reached output 0 in 240 games** (fief 0 at year 28, Asakura's capital at 31, fief 5 at 20), each Grown back to 210-250; the donor lines sent 5 times (970 gold). At about one game in 80 neither the recovery nor a floor moves the count; the recovery stays as insurance, off (with the post-Grow gift to add before it is used).

### #97 — Asakura's output trap, and an econ lab for one fief's best development path (Chris, 2026-11-20)

One of the six games the 180 player lost that the 92 player won (4/3013) died of its economy. Asakura's capital, 5 fiefs at year 31: its **output (the land) had sat at 1-2 of a 1,740 header for years** while loyalty and wealth were maxed; in Spring of year 31 it reached 0, and the cartridge's `clear_econ_stats_if_no_output` zeroed loyalty and wealth (1,737 → 0); with loyalty 0 there is no income; its gold went on men (822 → 10); at the Fall harvest `consume_province_army_upkeep` cut the army to what the gold could pay (397 → 20 men), and Takeda's 208 took the capital (`capprobe2.py`, `w16` watch). **Our player never develops output**: snapshots every 5 years in 12 games (`outputcensus.py`, 304 fief-years), output under 5% of the header in 37%, 5-25% in 52%, 25%+ in 11%; capitals under 5% 71 times. Typhoons (output × about dams × 90%), plague (× 50-99%) and riots (−10-60%) wear it down, and nothing rebuilds it. The formulas (`vmprims`): a Give to the peasants gains loyalty ∝ gold / √((loyalty + output)/2 + gold) and wealth ∝ gold / √((wealth + town)/2 + gold), each doubled, with no other cost, **and is refused at output 0**; Grow gains output ∝ gold / √(output + gold), doubled, and drains loyalty and dams by half its gain's share of output (**a flat 50% when the gain is over twice the output**); Build gains town the same way and drains wealth. Income: gold = (loyalty × 40% + wealth + town) × tax, rice = (loyalty × 40% + wealth + output × dams) × tax. So at output 2 any Grow halves the maxed loyalty: the price says never, until a disaster takes it to 0 and nothing can be given.

Chris: *start with an econ sim with a longer horizon; Asakura's trap is real but maybe it should not have got that bad; a sim can become a function: given loyalty / wealth / output / town / dams / rice / gold, the best MIRR; we cannot plan for disasters, but we can find the best way out using math. Grow and build gave less than giving to the peasants, and they have downsides, and development makes later gifts dearer; gifts worked because the increase was large and cheap with no downside.* **`na1sim.econ_lab`**: one fief, every turn on development, the real commands (Give gold or rice, Grow, Build, Dam, raise the tax, or export the surplus to the rest of the empire at par), the real year (marks reset at Summer, the harvest at Fall with the mean roll and the upkeep), no disasters; a beam search over H seasons for the plan of most value at r a season (the treasury's real change at each harvest, after the clamp and the upkeep, less the spend, discounted; at the horizon the treasury left and the last harvest as an annuity), against "peasants only" (every turn all the gold over the upkeep to the peasants). 5 years, r 0.08, 400 men unless noted:

| state (loyalty, wealth, output, town, dams) | peasants only | best plan | the best plan |
|---|---|---|---|
| Asakura, year 30 (1,737, 1,737, 2, 44, 71) | 4,352 | 23,832 | develop nothing, export the surplus |
| mid-game (600, 600, 200, 100, 50), 300 men | 4,081 | 9,757 (+139%) | gifts, half-sized in Fall and Winter, export in Summer; never Grow, Build or Dam |
| early (117, 117, 400, 50, 30), 120 men | 2,235 | 2,749 (+23%) | gifts, timed the same way |
| wiped (0, 0, 0, 44, 71) | −1,015 | 2,902 | export; no recovery |

- **Gifts dominate, and their timing is worth as much as their target**: the best plans gift half in Fall and Winter and export in Summer (a Summer gift misses the Fall's marks).
- **Asakura's output 2 was right, absent disasters**: no Grow pays back halving 1,737 loyalty within five years.
- **A wiped fief cannot recover alone while it keeps an army**: a hand-made recovery (Grow 599 gold, output 0 → 198 at no loyalty cost since loyalty was 0, dams 71 → 36; then 1,100 rice to the peasants, loyalty and wealth to 258 and 266) earns about 250 a year against the 400 men's upkeep (200 gold and 200 rice): value −2,106. It needs gold sent in, which is what 4/3013 lacked.
- **Open (the next step):** the lab as a function for the player (gift timing; the cliff's insurance against output 0, or its recovery with imported gold); disasters as expected hazards; the beam ranks nodes by income now, which hides a payoff a turn away (it pruned the Grow from output 0).

### #96 — The lord may Flee: the ROM's verb for the human, lethal-only, and the losing defence burns its gold; neutral (Chris, 2026-11-20)

Chris, on 1/3018 (Uesugi at 11 fiefs, the capital lost in year 31): *we need a flee command; capitals should not get invaded, but if they do we do not have to stick around if we can flee; check adjacency, as the engine may not prevent a flee with nowhere to run; and even then, burning gold and fighting to almost the last man is the best way to damage the attacker.* Then: *the lord must not abandon the capital because one unit shows up; flee when we know the attack will wipe the leader unit*; and *burn gold only if we know we are losing: I do not want the enemy coming at us in a battle we can win, burning all the gold on a bribe that cannot work, and then winning*.

**The ROM's Flee** (verb 3, `combat_flee_to_fief_command` $AAA7, decompiled): the commander only; the destinations are the fleeing side's owner's fiefs among the battle fief's neighbours (`load_fief_neighbor_list` $DAAB, `build_daimyo_province_list` $90BB), none and there is no flight; it sets the winner to the fleeing side's own fief, so `apply_conquest_outcome` ($E03C) hands the fief to the attacker, and on a daimyo-led side it relocates the capital (`end_war_relocate_capital` $8F55), which clears the side's bit, so the faction is not handed over ($E117 tests the loser's bit). `tactical.human_command_loop` now takes `("flee", dest)` (`tactical.flee_destinations`). **`strike.Fleeing`** wraps the defence player: the commander Flees only when the blows waiting for him would kill him (on a copy of the battle, `forecast.held`, which restores memory and the RNG, every enemy unit adjacent to him makes its exchange and his unit is gone), from our capital, to the owned neighbour holding the most men (`--flee 1`); with `--burn 1`, once our men are under half the attacker's (the AI's own weak test) and he is not about to die, he bribes away the gold over our men each day, in any fief we defend.

| on #95's player (180), 240 games | won | paired | invaded |
|---|---|---|---|
| #95 (`--preset best`) | 180 | | 29 |
| Flee (#94's player) | 176 | against 178: saved 2, lost 4 | 27 |
| **Flee + the losing burn** | 179 | saved 10, lost 11, z −0.2 | 26 |

`fleecount.py` (60 games): our capital defended 19 battles to the end; the lethal test fired 10 times, and only once was there an owned neighbour to run to: most capital defences come while the empire is one fief. Correct and harmless, rarely in reach: off.

**Against the 92 player** (#74, on the same 240 games), the best run (180): saved 94, lost 6. Invaded later holding 9+ fiefs 10 → 0; old age stalled at 6-14 fiefs 51 → 14; invaded in year 1 24 → 11; every start better (Uesugi 10 → 19, Hojo 2 → 10, start 5 4 → 16, start 14 7 → 18). Never started 8 → 10. The six lost: 4/3013 (invaded in year 31 at 5 fiefs, our 20 men against 208), 13/3019 (one fief, 121 against 123), 10/3011 (a revolt at 2 fiefs), and three to age (6/3012 at 4, 12/3006 at 13, 15/3004 at 8).

### #95 — Chris's triage, and Tokugawa's one-fief years: a striker stuck in the morale dead zone. 180 of 240 (Chris, 2026-11-20)

`na1sim.triage RUN.json [--start F]` sorts a run the way Chris reads it: unified set aside; then revolts and riots, invasions before the first turn, in year 1, later, and old age by peak fiefs (5 or fewer: never started; 15+: one short). On #94's run (178) Chris read: Uesugi's 3002 and 3018 say too much risk where 3012 shows it paying; Hojo loses only to turn-1 invasions (tactics, not strategy); Imagawa (start 6, the shortest clock: his lord dies at years 30-32) won 9 under #92 and 6 now; 6/3019 is a win (unified 1582, a revolt after); Tokugawa wins all but 3012, never started.

**Tokugawa 3012** (`slowstart2.py`, `owari.py`, `tokuhire.py`): Owari (46 men) priced at MIRR 0.40-0.49 against r 0.09-0.32 in six years (4-10) and was refused every time, for two reasons stacked. (1) The first conquest makes the empire two fiefs and #92's capital floor applies, but the line (`_stage_line`: send + `own_need`) adds the capital's line only from two fiefs: 127 men left against 150, `capital_ok` fails, no attack line forms. (2) With the line fixed, Mikawa sat at 236 men from year 7 to 11 at **morale 50-51**: `striker_hire` needs `MORALE_FLOOR` 55 (recruits arrive at 40-59 and dilute it), the ladder lifts morale only under the cliff (45) and the capital guard only under 50: a dead zone where the striker can neither hire nor raise its morale. `expand.CAPITAL_NEED` (`--capital-need 1`): a lone capital's attack line carries the floor (first tried in `own_need`, where it made every lone capital hoard men: 160, z −3.0). `expand.STRIKER_MORALE` (`--striker-morale 1`): a striker short of its line and under the floor gives rice over its men (else gold) to its men first. Tokugawa 3012 unifies (1598) with both.

| on #94's player, 240 games | won | paired | lord died | invaded |
|---|---|---|---|---|
| #94 (`--preset best`) | 178 | | 31 | 27 |
| both fixes | 166 | saved 18, lost 30, z −1.7 | 36 | 29 |
| capital floor in the line only | 173 | saved 7, lost 12, z −1.1 | 34 | 27 |
| **striker morale only** | **180** | saved 20, lost 18, z +0.3 | **25** | 29 |

**Promoted:** `--preset best` adds `--striker-morale 1`; the line fix stays off.

### #94 — Risk priced, not gated: attacks weighted by measured outcomes, the hazards calibrated from the games. 178 of 240 (Chris, 2026-11-20)

Chris, on #93: *keep the tax fix, it is correct; not assessing risk properly is the stronger signal. The deadline rule is ad hoc. This is like pricing the army size, a wide range of acceptable values; sometimes keeping your neighbours down and the world at war instead of economy lets you grow. The model plays it safe because it can usually find inevitability; many of our hurdles are when inevitability is not there and we do not gamble on our outs. Sometimes starting wars hurts your opponents more than it hurts you.* The principle: price risk as expected cash flows, every probability measured from the sim's own games (as the battle lab priced the battles), and let the price replace the gate.

**The hazards** (#92's player, 3,299 battles): battle lost 4-5%; prize lost within a year by the state it is left in, SAFE about 1%, HUNTABLE 2-5%, COMING 15% / 23% / 27% at 2-4 / 5-8 / 9+ fiefs; the source lost within two seasons, 0.2-1.1% after a won battle, 7-12% after a lost one. `expand.RISK` (`long_game --risk N`): `attack_mirr` weights its flows by outcome: the battle won (`p_win`, the lab's table) and the prize kept (`p_hold`, by its state after the win and the empire's size); won and the prize lost (its income and men gone, the treasury and freed bill kept); the battle lost (every man sent, and the source lost `RISK_SRC` of the time: its harvest annuity and men); the prize at its true tax (#93). In `score` the prize may be left up to COMING when that priced MIRR beats r (`risk_ok`, read on the map before the move); every other fief must still be SAFE.

| the 12 live starts, 240 games | won | paired | invaded | lord died | win year | first conquest | COMING prizes taken (lost in a year) |
|---|---|---|---|---|---|---|---|
| #92 (`--preset best`) | 173 | | 29 | 36 | 27 / 31 / 35 | 12 / 13 / 15 | 346 (80) |
| risk, round 1 (the hazards above) | 175 | saved 24, lost 22, z +0.3 | 34 | 29 | 26 / 30 / 34 | 10 / 12 / 14 | 1,404 (540) |
| **risk, round 2** (round 1's own hazards) | **178** | saved 23, lost 18, z +0.8 | 27 | 31 | 26 / 30 / 34 | 11 / 12 / 14 | 1,353 (475) |

- **The first hazards were biased**, as expected: they came from prizes left COMING by accident. Chosen COMING prizes were lost 24% / 43% / 47% (round 1's games); priced so (round 2, with SAFE 95-97% and the source 12%), the games lost them 24% / 37% / 42%: close to a fixed point.
- **Gambling on the outs**: the first conquest about two years sooner, wins about two years sooner, fewer games to age, and invasions back under the gate's (27 against 29). Start 15 6 → 12; Uesugi 18 → 16, start 6 9 → 6.
- **Promoted:** `--preset best` adds `--risk 2` (the true prize tax with it). **Open:** the other side of Chris's point, the cost of not attacking (the hazard on our own border as the neighbours arm, and what a war costs the rival), measured the same way; the whole-empire SAFE gate for the other fiefs, still a rule.

### #93 — Uesugi's development trap: the windows, and the prize priced at the conquest's tax (Chris, 2026-11-20)

Chris: *MIRR is doing its thing right, but it does not know it is so far behind that it cannot catch up. Was there a window to attack from 8 to 24? Maybe we are not pricing conquests properly?* `pricing.py` (Uesugi 3012, the #92 player): **year 16**, Sagami (Hojo, 92 men): send 217, line 434; the flows invest 1,823 (217 men at 8.4 gold) for 364 at the conquest and 1,194 a harvest, terminal 2,826: **MIRR 0.175 against r 0.13, an attack**; `strike_ok` refused it: after the win Sagami is COMING (Hojo's Shinano beside it). **Year 20**, Sagami at 190 men: send 513 (the hold-sized line 785) invests 5,027 (9.8 gold a man) for **1,020** a harvest, terminal 4,218: MIRR 0.047 against r 0.161 (Echigo's own gift: 564 gold for +259 a harvest). Sagami's harvest as ours is **1,814**: the pricing writes the conquest's tax (min(tax, 30), as the cartridge does on a conquest) and keeps it for the whole horizon, while the ladder's first rung raises it toward 55 within a turn or two, so every conquest's income was priced about 45% low.

`expand.PRIZE_TAX` (`long_game --prize-tax 1`; off): the prize's harvests priced at the ladder's tax (55; Honganji 30) in `attack_mirr`, `attack_price` and `wave_plan`. On #92's player: **163 of 240** (saved 15, lost 25, z −1.6), invaded 29 → 35, revolts 2 → 5, econ y20 0.68 → 0.66; Uesugi 18 → 16, Hojo 11 → 9, start 4 15 → 18. The low price was offsetting the attack price's optimism (no losing branch, the prize always held: `EMPIRE_LOSS` off, #71): corrected alone, the planner attacks more and loses more. Off. **Open:** Uesugi's trap as Chris framed it, being behind: the cost of waiting (the target's growth, 92 → 190 men in four years, is not charged to development) or the deadline (#61: no conquest by about year 12 halves the win rate; the year-16 window died on the hold gate).

### #92 — Uesugi and Hojo read game by game: the empty capital; a capital floor of 150 men. 173 of 240 (Chris, 2026-11-20)

Chris read #90's race (162): *Uesugi 16 wins, 1 turn-1 invasion (dice), 1 revolt, 2 old age at peak 5 (he never got started): fix the revolt, and why he cannot get past 5. Hojo 8 wins, 8 turn-1 deaths (grudges in a big neighbourhood, many coin flips; can his defence improve?), and the age-outs, where he has a winning game he does not convert.* Read from the json: Hojo's losses were 9 invasions in year 1, invasions at years 16 (2 fiefs), **23 and 28 (9 fiefs each, the capital at 0 men, taken by 5 and 38 men)**, and one age-out at 15 fiefs. `capprobe.py`: in 3009 the capital, interior (no enemy two steps out, so `capital_line` 0), sat at 0 men for two years holding 1,980 gold and 1,980 rice; in 3019 the empire's Moves took it from 138 to 0 (its keep was the capital line, 0) and it sat empty with 1,700 gold. Uesugi's revolt (3002, year 33) came at morale 721: the 1-in-1,000 roll (#85). Uesugi 3012 (one fief until year 28; `slowstart.py`): the MIRR attack line stood at years 4-8 but he could not afford a line of 410-545 men on 50-80 gold; from year 12 his own gifts' IRR (r 0.24 a season) beat every attack (0.14-0.18), he grew his peasants 515 → 1,720 while the neighbours armed, and by year 24 every attack priced near 0: #61's deadline, which MIRR does not see; several strikes also failed `strike_ok` (the prize left COMING beside Hojo's other fief, not checked).

`expand.CAPITAL_MIN` (`long_game --capital-min N`): `capital_line` is at least N (capped at the header), so the capital never Moves below it and `capital_hire` hires up to it, past the morale gate when empty (as `CAPITAL_GUARD`, #65, did with no floor).

| the 12 live starts, 240 games | won | paired | invaded | empty-capital invasions after y2 | revolts | first conquest (quartiles) |
|---|---|---|---|---|---|---|
| #90 (`--preset best`) | 162 | | 37 | 5 | 5 | 10 / 12 / 15 |
| **+ capital floor 150** | **173** | saved 30, lost 19, z +1.6 | 29 | 2 | 2 | 12 / 13 / 15 |

By start (#90 → floor): Uesugi 16 → 18, Hojo 8 → 11 (3009, 3014, 3019 unify), 4: 14 → 15, 5: 17 → 16, 7: 16 → 19, 10: 17 → 19, 12: 12 → 14, 13: 10 → 13, 14: 16 → 14, 15: 8 → 6, 6 and 16 unchanged. The floor costs a year of first conquest. **Promoted:** `--preset best` adds `--capital-min 150`. **Open:** MIRR's development trap at one fief (Uesugi 3012), and Hojo's year-1 defence (9 of 20).

### #91 — The rice drain, in the lab: the AI hunts a keep-away force down in days (Chris, 2026-11-20)

Chris: *a capped fief that can be attacked from several fiefs: drain its rice. Come in with a nominal force and play keep-away to burn 30 days of rice (spend your gold, or attack on the last days, so as not to feed it men); attack again the same way; when it no longer has 30 days of rice, go in and wait, and it loses by starvation. Watch that your last battle brings plenty of rice and gold, or that it can be shipped in, so an opponent cannot do the same to you. It might decapitate a capital too: the daimyo might not flee if he does not see the threat.* The mechanism is the morning check (#82, #86: a side with no rice loses, outcome 4), and a big garrison eats ceil(men/15) of its own rice a day (`consume_daily_battle_rice` $830B).

`strike.KeepAway` (an attacker player: deploy on the strip cells farthest from the enemy commander; each day every unit steps to the free neighbouring cell farthest from the nearest enemy unit, never attacking) and `skill_lab --drain N,GM,GR,K [--split solo]` (a garrison of GM men and GR rice, waves of N men each carrying exactly 30 days of ration, up to K waves). Skill 2, 7 pairs × 2 seeds, a garrison of 900 men and 1,800 rice, 4 waves:

| wave of | outcome (all 56) | defender rice per wave | defender men per wave |
|---|---|---|---|
| 60, five-way split | commander killed (5) | −60 | +9 (fed) |
| 60, solo | 5 | −58 | −28 |
| 150, solo | 5 | about flat | −68 |
| 300, solo | 5 | **+20** | **−136** |

**No wave survived to day 30**: the force lasted 1-11 days. `ai_select_unit_combat_action` ($A8CF) advances every non-commander unit toward reachable enemies when the attacker outstrengths the defender, else into free adjacent cells; either way five units hunt one down on the 11 × 5 board. The defender eats a few days of rice, and a lost wave's carried rice garrisons it ($E03C), so a bigger wave raises its rice. (A first build confined the keep-away to the deployment strip and was caught by day 1-10; the whole board did not change the count.) Underneath, the commander-only wave is the siege Chris described (#89): 300 men kill about 136 defenders and give back none, four waves taking 900 to 356, about 0.45 defenders a man sent.

Chris: *if the defender is larger than the attacker he might pursue instead of turtling: so either one guy staying alive as long as possible, or enough guys to keep the defender from pursuing.* (The ROM: the defender's non-commander units charge when the attacker outstrengths it, else step into free adjacent cells.) The same garrison:

| keep-away force | waves to day 30 (outcome 3) | rice burned a surviving wave | the timeout |
|---|---|---|---|
| 600, five-way | 1 of 42 | | |
| 900, five-way | 6 of 14 (wave 1) | about 650 | survivors garrison it: 900 → 1,437 men |
| 1,200, five-way | 6 of 14 | about 650 | 900 → 1,571 |
| 900, solo | 8 of 14 | about 650 | 900 → 1,040 |
| 1,200, solo | 10 of 14 | about 750 | 900 → 1,357 |
| 1,200, solo, charge from day 26 / 20 / 15 (`--charge-at`, 5 waves) | | | fell 2 / 4 / 6 of 14; by starvation (outcome 4) 2 / 4 / 0 battles |

**Chris's size threshold holds**: at about the defender's size the force is not hunted down and lasts the 30 days in half or more of the waves, burning about a third of the stores each. But a survivor at the timeout garrisons the defender, and a wave that is lost returns its carried rice, so the stores refill and the garrison grows; the late charge (Chris's fix for feeding men) must start early enough to reach the castle, and then it is an attack. Starvation took 2-4 garrisons in 70 battles. Per man sent the drain costs about a garrison a wave against plain commander-only waves at 0.45 defenders a man with nothing fed: not wired into the game.

Chris: *we need to drain gold too, which the battle sim will not see: the AI buys rice on its turn, making the plan moot; on the other hand, giving the AI more men is not necessarily bad, it drains their rice faster on the follow-up; the trouble is having enough rice after the battle not to fall to a follow-up attack. Once the mechanics are figured out, test on a capital for the kill.* The AI's rice buying (`ai_vm.gold_to_rice_convert` $B338, in the town handler of most non-war turns) is a random draw against the exchange rate (buy when cheap, otherwise sell), with the gold over its men (`men_surplus` $B2EF: the AI keeps gold and rice equal to its army); so every survivor that joins it raises its reserve. `skill_lab --ai-turn 1` runs the target's own AI turn (`econ_action_state0`, no war) between waves; `KeepAway(dump=True)` has the commander bribe away the side's gold over its men when no enemy is within 2 cells. Five-way, 1,200 men, the same garrison, 4 waves: after a wave the defender's gold sits at the header (1,857); on its turn it spends down to exactly its men (1,571 / 1,571) and its rice falls (1,420 → 1,295): **no rice was bought** in these runs. The refill is our own: the waves caught (outcome 5) carry 30 days of rice for 1,200 men into the garrison (1,295 → 1,694). The dump never fired (the commander was never both 2 cells clear and holding a surplus). Fell 1 of 14 either way. Not wired into the game; the capital test waits on a force that survives the 30 days.

**Who kills the force** (`killprobe.py`, wave 1, 7 pairs × 3 seeds): never the defender's commander; always its field units 1-4 (150 solo: all 21, days 2-12; 1,200 solo: 6 of 21, days 8-25; 1,200 five-way: 12 of 21, days 7-25). The commander stays in the castle. `KeepAway(fight_back=True)` (`--fight-back 1`): strike an adjacent field unit unless their commander is adjacent too, and keep away from the commander only. With the AI's turns between waves the target also **sells** rice when its new men eat its reserve (1,849 → 904 after a 600 solo wave). Solo, fight back, AI turns, the 900 / 1,800 garrison:

| waves | fell | the run (defender men, rice after its turn) |
|---|---|---|
| 600 × 5 | 3 of 21 | 604 / 904 → 327 / 497 → wave 3 lasts the 30 days in all 21: 793 / 265 → wave 4 caught in 18 of 21 |
| **600, 600, 600, 1,200, 1,200** | **19 of 21, all on wave 4, all starved (outcome 4)** | the same three waves, then a 1,200 wave outlasts 793 men on 265 rice |

Chris's shape, measured: small solo waves grind the garrison and make the AI sell its rice, a wave that lasts the 30 days burns the stores and leaves its survivors as more mouths (*giving the AI more men drains their rice faster*), and a bigger wave waits out the starvation. About 3,000 men in waves of at most 1,200, against a one-shot strike's 2,100 plus a keep (the wall). **The kill** (`--kill-test 1`: the target's lord given a second fief): 20 of 21 fell and the faction kept its second fief in all 20: the lord fled. A daimyo-led commander flees when his side's rice is under two days' ration (#44), before the starvation lands; a lord with no fief to flee to (a faction's last fief) cannot. Not wired into the game.

Chris: *one guy: we set up after the defender, so a spot can buy a few days before death, for a gold and a rice, while 900 men burn 60 rice a day; it would take many repetitions, and he restores his rice by then. Maybe it is for when 2-3+ forces are ready to attack the same fief: an opportunist; if a fief's rice to men is low, several attacks in a turn can take advantage.* **The opportunity does not arise on its own** (`ricedays.py`, 14 games, 6,588 sightings of an enemy fief beside us in our war seasons): none under 6 days of ration, 0.2% at 6-10, 37% at 10-20, 63% over 20: the AI keeps rice >= its men (`men_surplus`), about 15 days. Same-season waves (no AI turn between) on 900 men and 900 rice: a 1-man solo wave is caught on day 1 and burns about 35 rice; 1, 1, 1 then 1,200-man waves fell 13 of 21, nearly all to the 1,200s (3 starved on the first of them); five 1-man waves then 1,200, 5 of 21; 600 then 1,200s, 1 of 21 (the 600 wave's lost rice refilled the stores, 900 → 1,274). The starvation play needs forces that last the days of the reserve (13-15), so it is an opportunist only after earlier battles have burned the stores. Closed; not wired into the game.

### #90 — The last fief, again: the source's rice shield asked for all its men. To the share line: 162 of 240 (Chris, 2026-11-20)

Of #88's 21 losses with the bigger economy, seven end at 15-16 fiefs against one rival at 5-28 times its economy. 16/3005 (`lastfief3.py`): year 44, the last rival Noto (0) holds 102 men; Kaga (3) holds 1,081 men, 1,849 gold and **596 rice**, the line is 368 and the MIRR 0.225 against r 0.1, but `strike_ok` refuses and no attack line forms: `score` requires the source to keep **rice >= its men** after the strike (the Tokugawa rule, #48), and Kaga, just filled with men after taking fief 3, cannot also carry its 10 days (#82). That rule guards the AI's gate, which reads min(rice, men) against its share line, so the shield needed is rice up to the share line of the source's enemy neighbours, not all its men (the same reasoning as #86's mode 6; here about 111). `expand.SHIELD_LINE` (`long_game --shield-line 1`): the source keeps rice >= min(its men, its enemies' share line); and `strike_ok`'s top-up now covers the men the fief holds, not the line's (an #82 slip).

| the 12 live starts, 240 games | won | paired | revolts | lost with the bigger economy | attacks won / made |
|---|---|---|---|---|---|
| #88 (`--preset best`) | 158 | | 8 | 21 | 3,073 / 3,248 |
| **+ shield line** | **162** | saved 8, lost 4, z +1.2 | 5 | 15 | 3,100 / 3,267 |

16/3005 unifies (1604). **Promoted:** `--preset best` adds `--shield-line 1`. Over #82-#90 the preset went 93 → 162 of 240 on the live starts; the year-1 coin flips (about 33 games), the old lords of starts 14-15, and the 1-in-1,000 capital revolt are most of what is left.

### #89 — The siege (Chris's 3 → 0): it wears the target down without feeding it, and is rarely needed (Chris, 2026-11-20)

`expand.SIEGE` (`long_game --siege 1`; off): against a target past the header wall (`past_wall`), a rich source (gold at half its header or more; not the capital; every other owned fief SAFE) strikes every war season with all its men over a keep that counts only its OTHER enemies, at no less than `SIEGE_MIN` = 1.5 × the garrison (#79's lab: a lost 1/99 wave with the dump leaves about a quarter, and the defender no gold), carrying the 10-day rice and keeping rice >= men; it re-hires from its surplus (#88) between waves. On #88's player: **26 sieges in 16 of 240 games, 15 won outright, and every lost wave cut the garrison to 15-35%** (565 → 0 won; 275 → 73, 409 → 79, 544 → 197 lost): it wears down without feeding, as Chris said. 156 of 240 (saved 0, lost 2, z −1.4): the wall is rare now that the empire no longer feeds its last rivals starved armies until they cap (#82). Off.

### #88 — The big-economy losses: the harvest clamp throws away a fifth of the gold and half the rice; spending it wins sooner. 158 of 240 (Chris, 2026-11-20)

Chris: *the late-game economy is very telling; at 16 fiefs you generate more than you can spend; at best you max out the men everywhere. And the 3 → 0 case: send the full army each turn knowing 15 other fiefs replace the losses; as long as you do not feed the target (100/0, the gold dump), losing 1:100 does not matter: you wear them down.*

On #87's player, **21 of 87 lost games out-earned every rival combined** in some year. Two groups: starts 14 and 15 (10 of the 21), whose lords die at years 32-35, a clock the planner cannot see; and endings at 15-16 fiefs against one small rival (15/3012: 16 fiefs, economy 8,162 against 697). In 15/3012 (`lastfief2.py`) the fiefs facing the last rivals held 1,175-1,840 gold, most at the header, with 150-380 men, and the strikes failed `strike_ok` for want of the men the idle gold would buy.

**The clamp census** (`clampcensus.py`, real harvests only, not the planner's forecasts): the Fall harvest closes with `cap_fief_stats` ($D836), which clamps gold and rice at the header. In six lost big-economy games the player's harvests threw away **10-22% of the gold income and 42-63% of the rice income** (15/3012: 73,648 gold and 147,499 rice; 4/3007: 120,916 and 412,777).

`expand.CLAMP_SPEND` (`long_game --clamp-spend 1`): on its Summer turn, the last before the harvest, a fief whose gold or rice would clamp (its stores + this Fall's harvest from the marks as they stand − the upkeep > the header) spends the larger excess: gold into men (room under the header, morale at the floor), else to the peasants (capped: the men's morale); rice to the men's morale, keeping rice >= men.

| the 12 live starts, 240 games | won | paired | win year (quartiles) | invaded | lord died | lost with the bigger economy |
|---|---|---|---|---|---|---|
| #87 (`--preset best`) | 153 | | 27 / 31 / 36 | 38 | 40 | 21 |
| **+ clamp spend** | **158** | saved 33, lost 28, z +0.6 | **26 / 29 / 35** | 38 | 36 | 21 |

Spent over 240 games: 9.16 million rice to morale (9,078 Gives), 1.84 million gold to men (2,078 hires). Wins come two years sooner; the 21 losses with the bigger economy stay, so spending alone does not finish them. **Promoted:** `--preset best` adds `--clamp-spend 1`. **Next (Chris's 3 → 0):** the siege, repeated waves that do not feed a target past the wall, refilled from the rest of the empire.

### #87 — Morale against bribes, and the turn-2 invasions: the one-fief opening hires before it taxes. 153 of 240 (Chris, 2026-11-20)

Chris: *bump morale past 100 to stop bribes in combat (morale = men), expensive but maybe a use for excess rice; turn-1 invasions are a coin flip, but some come on turn 2: a delayed attack, or bad policy of not buying men.*

**The bribes** (`bribecensus.py`, the #86 player, 21 games): the AI tried 1,118 battle bribes on our units ($A721: its commander, when its gold > its men, its men <= half ours and our fief's morale <= 100 × skill), 1,107 of them in our attacks (the fief read is the striker's source). 84 worked, flipping 2,914 men (about 140 a game); none came at our morale above 200, and no fief of ours reached 200. A failed (underpaid) bribe still drops our fief's morale by 2-4 ($9E73), about 1,000 times: a drain the morale guard now covers. Lifting a striker past 200 is about 700 rice of Gives, a turn each, undone by recruits: not built.

**The early invasions** (#86's player, 33 deaths in years 1-2): 6 before our first turn, 11 after one, 16 after two to seven. Hojo (start 2), three seeds traced (`early2.py`): turn 1, COMING (Imagawa), 70 men against a men line of 86, 53 gold; the ladder's first rung raised the tax, the turn passed with no men hired, and two attacks came that season (Imagawa held, 70 → 5-24 men; Takeda or Uesugi took the rest). The reader's `line_first` (hire to the men line when threatened) never ran: the ladder takes the turn first. `expand.LADDER_THREAT_FIRST` (`long_game --threat-first N`): a threatened, not-SAFE fief short of its men line hires to it before the tax rung; 2 only while the empire holds one fief.

| the 12 live starts, 240 games | won | paired | early invasions | expanded | invaded | lord died |
|---|---|---|---|---|---|---|
| #86 (`--preset best`, guard + shield 6) | 149 | | 33 | 199 | 46 | 37 |
| threat first, every fief | 149 | saved 22, lost 22 | 20 | 212 | 41 | 43 |
| **threat first, one fief only** | **153** | saved 8, lost 4, z +1.2 | 20 | 212 | 38 | 40 |

Hojo 2 → 5 of 20 (7 in a 20-seed test with the every-fief rule). Every fief: the mid-game threatened fiefs hire before taxing, and the slower economy gave back the gain (6 more games to age). **Promoted:** `--preset best` adds `--threat-first 2`.

### #85-#86 — The revolts and the later invasions: a capital under morale 45, and a Summer gift that left the border on 1 rice. 149 of 240 (Chris, 2026-11-20)

Chris: *revolts and riots look like the easiest fixes that lost games; many early invasions are map coin flips we let go, but there may be later invasions we could have avoided.*

**The revolts** (`revoltprobe.py`: the capital at each fatal rebel battle and its last 8 turns; #84's player, 8 deaths). A revolt or riot staged at the human capital (`game._revolts` / `_riots`, `_rebel_battle`) is a battle that ends the faction when lost. Eligibility rolls `min(stat, 50)^2 < rng_mod(2025)` (`vmprims._roll_failed`): morale or the lord's charisma for a revolt ($9E21), loyalty, 100 − tax or charisma for a riot ($9DA3), **so a stat of 45 or more never fails**, beside a 1-in-1,000 roll; the rebels take 20-89% of the men, with morale = the header − ours (`spawn_uprising_force`). Three kinds: (1) a capital left at morale 46-51 for two years, then an attack from it took it under 45 (2/3007 at 43; 5/3008 at 48); (2) an interior capital emptied to 0 by hire-and-move, then re-hired with 21-57 recruits at morale 41-49 (10/3007, 14/3013); (3) the 1-in-1,000, at morale 89-354 (5/3011's riot: a capital riot cannot be paid off once loyalty is at its cap, since paying settles only a rise over 5). An uprising sweep comes in about 40% of seasons and checks the capital each time: about a 5% chance a game of the fluke, and the rebels' morale near 1,500 is near unbeatable.

`expand.MORALE_GUARD` (`long_game --morale-guard N`): a capital with more than 2 men and morale under N gives to its men first, rice over its men (else gold over 20), up to 300.

**The later invasions** (#84, 54 invasion deaths): 33 in years 1-2 (the coin flips; all fed), 21 later. **Ten of the later ones were 7-11% armies taking a capital** (13 men against 99, 17 against 188, 47 against 575); traced (`tinyprobe.py`, 13/3007 year 12): outcome 4, the defender out of rice, 188 men on **1 rice**. 8 of the 21 later invasion deaths had under 2 days of rice. `riceflow.py`: every Summer the capital gave all its rice but 1 to its peasants (`reaction.economy`'s Summer gift); `shield_rice` mode 4 (Tokugawa's case, #48) keeps rice only while a neighbour is past the share line, and the gate reads min(rice, men), so the test ran on the rice before the gift and every neighbour was past the line after it. New modes (`long_game --shield N`): **5**, a fief with an enemy neighbour keeps rice >= men unless every enemy neighbour has moved this Summer; **6**, only as much as keeps min(rice, men) over the share line of every enemy neighbour that has not moved (its provisioned men × 52/48 + 1), the rest given as before.

| the 12 live starts, 240 games | won | paired | invaded (starved after y2) | lord died | rebellions | econ y20 |
|---|---|---|---|---|---|---|
| `--preset best` (#84) | 140 | | 54 (8) | 38 | 8 | 0.69 |
| + morale guard 50 | 145 | saved 32, lost 27, z +0.7 | 54 (6) | 38 | 3 | 0.69 |
| + guard 50 + #65's capital guard | 142 | z +0.2 | 51 | 42 | 5 | 0.70 |
| + guard 50 + shield 5 | 143 | against guard: z −0.3 | 45 (0) | 45 | 7 | 0.66 |
| **+ guard 50 + shield 6** | **149** | against #84: saved 34, lost 25, z +1.2 | 46 (0) | 37 | 8 | 0.68 |
| + guard 65 + shield 6 | 128 | against shield 6: z −2.6 | 52 | 47 | 13 | 0.65 |

- The guard ends the low-morale revolts (8 → 3 alone); at 65 it fires 6.3 times a game and spends the capital's hire turns. The rebellions left are mostly the 1-in-1,000 roll at high morale (two traced at 89 and 354) and swing 3-13 between runs.
- Shield 5 ends the starved invasions and costs the growth (econ y20 0.66, 7 more games to age); shield 6 keeps the protection (invaded 46, none starved) without the cost.
- **Promoted:** `--preset best` now adds `--morale-guard 50 --shield 6`. Each gain alone is within noise; together with #84's they are 149 of 240.

### #84 — The established rules promoted (`--preset best`; rice and the Echigo plan by default): 140 of 240. Rice after men: closer, still slower (Chris, 2026-11-20)

Chris: *bake in the Echigo defence: in h82 Uesugi was back to losing at the start; we should be able to promote established rules.* `long_game` defaults now: `--rice-days 10` (#82; `0` turns it off) and `--plan default` (#81's strike at Echigo, none elsewhere since Mino's plans did not help; `none` turns it off). **`--preset best`** sets #80's flag set (strike 8, capital first, ladder, empire, empire attack, MIRR, empty morale, donor MIRR, MIRR turns, hire-move, safety donors, dump, waves) where not given, so the measured player is `long_game F 20 70 out.json --skill 2 --preset best`. Checked: Uesugi's 20 seeds under the preset reproduce #82's run with `--plan strike` game for game, once a side-effect of #83 was undone (its `_mirr_donor` refused a donor's top-up under `SEND_MIN` even with rice logistics off; restored when off).

Chris, on #83: *a timing issue: buy men first, only send rice after; it adjusts, as the new men require rice, and it can top out.* `rice_feed` now Sends only when the maxed fief can hire no more (men at the header, or gold at 20 or under).

| the 12 live starts, 240 games | won | paired | invaded | lord died | win year (quartiles) |
|---|---|---|---|---|---|
| rice 10 days (#82) | 135 | | 60 | 37 | 27 / 31 / 35 |
| **`--preset best` (+ the Echigo plan)** | **140** | against #82: saved 6, lost 1 | 54 | 38 | 26 / 31 / 35 |
| + rice logistics 1, men first | 135 | saved 18, lost 23, z −0.8 | 53 | 43 | 29 / 33 / 37 |

Uesugi 15 of 20 under the preset (16 with the rice). Men first cut the cost from 22 games (#83) to 5, within noise, but the wins still come two years later: 1,502 rice Sends (417,000 rice) took turns a maxed fief with no gold left would spend marching men to the front (`depot_move`). Off.

### #83 — Rice logistics: rice to the attack line is within noise; a maxed fief feeding rice costs its hire turn (Chris, 2026-11-20)

Chris, on #82: *the rice gate will slow some attacks, but Send carries rice and gold in one command: do to rice what we do for gold. Summer rice can all be spent but 1 if SAFE, all of it with no enemy neighbour (the harvest refills it); rice >= men if a target / COMING. And a maxed fief is free to send rice over its men to the smallest fief or a staging fief; its only other use is morale.* Before this the donors' Sends to the attack line carried gold only (`_mirr_send` rank 3, `_mirr_donor`); only the safety Sends carried rice, and every donor kept a year's upkeep. `expand.RICE_LOGISTICS` (`long_game --rice-logistics N`; off), `rice_spare(m, i)`: rice rides beside the gold to the attack line (a rice-only Send when only rice is short); a maxed fief (`capped`) spares all its rice over its men; `rice_feed`: a maxed fief whose Send found no line Sends its spare rice to the owned fief furthest under a year's upkeep for its men; level 2 adds Chris's Summer rule for every fief (interior all, SAFE all but 1, threatened only over its men). On the #82 player (135 of 240):

| | won | paired | invaded | lord died | win year (quartiles) | rice |
|---|---|---|---|---|---|---|
| rice 10 days (#82) | 135 | | 60 | 37 | 27 / 31 / 35 | |
| rice to the attack line + the Summer rule (first build) | 129 | saved 11, lost 17, z −1.1 | 62 | 41 | 28 / 31 / 35 | 54,664 to attack lines |
| level 1 (+ the maxed fief's feed) | 118 | saved 18, lost 35, **z −2.3** | 61 | 52 | 28 / 32 / 37 | 682,457 fed by maxed fiefs |
| level 2 (+ both) | 117 | saved 17, lost 35, z −2.5 | 61 | 53 | 28 / 33 / 37 | 689,346 |

- **The cost is the turn, not the rice.** A maxed fief that Sends rice spends the turn it would hire men with half its gold (the army builder); fiefs under a year's upkeep are common, so it found a receiver about every turn it had nothing else (2,800 rice a game). Wins came 1.5 years later and 15 more games ran out of years. Attacks won and made hardly moved (2,741 / 3,155 against 2,749 / 3,108).
- **Rice to the attack line alone does not add wins**: it flows (54,664) and attacks won rise (2,802), within noise of #82. The rice gate's delay was not binding at 10 days. All off; the #82 player stands.

### #82 — Attacks went out without rice: 40 of 78 lost attacks were starved, every army handed to the defender. Carrying 10 days: 93 → 135 (Chris, 2026-11-20)

Chris, on #81: *total econ is a better measure than the average; I am concerned about the games where the player has a greater econ than the rest of the board and still loses: we are not spending well.* In #80's race (240 games), **51 of 147 lost games had our total economy (fiefs × the mean index) above every rival's combined** in some Winter, for 1-18 years; 13 lost games reached 16 of 17 fiefs, six ending at 16 against one rival. One followed through (`lastfief.py`, `kaga.py`, `kaga2.py`; 12/3012): the last rival held Noto (0), a capital whose one owned neighbour was Kaga (3), Chris's single-entry 0-3 border. Year 32: Noto 242 men, Kaga 1,842, line 872, MIRR 0.136 against r 0.091, `strike_ok`; Kaga struck three times and lost three: Winter y32, 570 men and 228 rice against a lord-led castle at **morale 363**, our strikers ground down, the 30-day timeout (outcome 3); Spring y33, 236 men with **1 rice**, starved (outcome 4) and all 236 joined Noto (40 → 276); Fall y33, 650 with 1 rice, the same (276 → 926 = 276 + 650). Noto capped at 950 against Kaga's header 1,980 and the planner never could again. In the lab Kaga → Noto wins 28-30 of 30 at 2.35× with the spread split (the 1/99 split loses all 30 by our commander's death on Noto's map: Chris's open map that corners the 1).

**The census** (`ricecensus.py`, 375 real attacks in 21 games, rice as days of ration, rice / ceil(men/15)): **under 2 days, 31, all lost by starvation**; 2-10 days 17 won, 16 lost (9 starved); 10-30 days 280 won, 31 lost. **40 of the 78 lost attacks starved**, and a starved army garrisons the defender whole ($E03C). The what-if battle (`player_war` with no rng) never read rice, `candidates` let the rice run down to 1, and the only rice rule was the shield the source keeps.

`expand.RICE_DAYS` (`long_game --rice-days N`; off): `score` refuses a move carrying under N days (`rice_for(men)` = N × ceil(men/15); the War command carries at most a rice a man, about 15 days); `strike_ok` tests the line with that rice in hand beside the shield; the MIRR attack line asks the donors for the rice shortfall with the gold; the two-wave strike and its pledged second wave need it too. At 10 days, the 21 games: 331 attacks, 284 won, none starved.

| the 12 live starts, 240 games, skill 2 | won | paired | invaded | lord died | lost with the bigger economy | lost at 16 fiefs | attacks won / made |
|---|---|---|---|---|---|---|---|
| #80 (dump + waves) | 93 | | 71 | 68 | 51 | 13 | 2,775 / 3,332 |
| **+ rice 10 days** | **135** | **saved 48, lost 6, z +5.7** | 60 | 37 | 23 | 1 | 2,749 / 3,108 |

By start (#80 → rice): Uesugi 7 → 10, 2: 2 → 2, 4: 8 → 13, 5: 6 → 15, 6: 6 → 9, 7: 18 → 19, 10: 11 → 15, 12: 8 → 11, 13: 4 → 7, 14: 7 → 10, 15: 5 → 5, Owari 11 → 19. Uesugi with the Echigo plan (#81) as well: **15 of 20**. Much of what #69-#80 read as the late stall was the empire feeding its last rivals whole starved armies until they capped. **Open:** the defender's morale (363 here) is not in the 2.35× sizing; the mid-game revolts; the 23 games still lost with the bigger economy.

### #81 — Uesugi's openings: the Echigo plan was never in the whole-game runs; with it, 7 of 8 year-1 invasions are held (Chris, 2026-11-20)

Chris, reading Uesugi's 20 games in #80's race: *7 won (the text says 'lord died'), 8 invaded before he could play, Hojo with a grudge; we have a specific strategy for Echigo, hitters 2 squares from his 2 possible leader starts, which should execute the leader or at least win with plenty of men: why is it not lucky? The other 5 die of age at 3-16 fiefs. We can get most of that 40% to survive; what we have been working on is the last 5.* (A won game is reported by its end, the lord's death at year 41-45, with `unified` the year it held all 17.) The 8 invasions: Hojo (attacker 2) in Spring of year 1 before Uesugi's first command, 91-128 men committed against 59-74 (3003, 3005, 3007, 3016), and attacker 15 or 7 against a garrison of 7-35 (3013, 3014, 3015, 3019).

**`long_game` fought every defence with `strike.Doctrine("control", "contact")`; #44's fixed Echigo plan (`plans.PlanPlayer`, `plans.ECHIGO`) was only ever wired into `deaths.py --combat plan1:MODE`.** `long_game --plan MODE` installs it as `tactical.HUMAN` for a start that has one (Echigo 1, Mino 8); it falls back to the same doctrine for any other battle (the player's attacks, other fiefs, edges without a plan). Uesugi, the #80 player, 20 seeds:

| | won | invaded in year 1 | 
|---|---|---|
| doctrine (#80) | 7 | 8 |
| **plan strike** | **11** | 1 |
| plan hold | 10 | 1 (and one at year 10) |

Under strike the year-1 invasions came out: won 3003 (y26), 3005 (y27), 3019 (y20); lord died 3013 (2 fiefs), 3014 (14), 3015 (9); revolt 3007 (y26); 3016 still falls (Hojo, 128 against 59). 3018 also turned from age (11 fiefs) to a win (y28); hold lost 3017 at year 10, which strike won. **Mino's plans do not rescue it**: gate 19 of 20 invaded in year 1, hold 20 of 20 (doctrine 20 of 20). Uesugi's remaining losses are early stalls more than late ones: lord died at 1, 2, 6 and 9 fiefs (3009, 3013, 3006, 3015) beside 10-15 (3002, 3012, 3014).

### #80 — The dump and two waves in the game: both neutral; the waves are priced right and rarely possible (Chris, 2026-11-20)

From here on the races run on the **12 live starts** (Chris: some starts are unrecoverable; 0, 3, 8, 9 and 11 were never won by any of 26 races since #70 and are invaded before year 20 in 17-20 of 20 seeds, so they never flip a paired game): 240 games, the 92 player winning 92 of them.

**The lab with the dump** (`skill_lab --dump 1 --waves …`, both first-wave splits, skills 2 and 3, 210 a cell; added to `waves_q.json` as `heavy+dump` and `solo+dump`, with the one-wave controls). One wave: skill 2 at 2.0× 73% → 85% (kept 0.19 → 0.33 a man sent), skill 3 at 2.0× 19% → 51%, at 2.25× 43% → 58%. Two waves, 1/99 + dump: 1.5 + 1.5 **100% at skills 2 and 3** (90% / 78% without), 1.5 + 1.0 96% / 74%, 1.8 + 1.8 100% / 100%; a weak 1/99 first wave still feeds men (0.75× → the garrison 1.32, 21% / 8% won). Solo first wave (no dump: its commander fights, so a lost solo wave still leaves its gold): 1.0 + 2.0 100% / 98%, 0.75 + 1.5 83% / 47%, 1.5 + 1.5 85% / 71%. So: 1/99 with the dump from about 1.5×; under it a commander-only first wave and a 2.0× second.

**`--dump 1` alone** (on the 92 player): 94 of 240 (saved 32, lost 30, z +0.3), invaded 67 (74). The attacks won 2,772 of 3,256 (85.1%; 85.3% before): at skill 2 the planner sends 2.35× (`CHARGE_NEED` 2.0 × the skill scale 1.18), where the lab wins all with or without the dump.

**`--waves 1`** (`expand.WAVES`, `wave_plan`, `wave_strike`; Chris: *if the spare is over 0.5, see if the MIRR is good with a helper*): a SAFE fief, in a war season, with no solo attack (`best_attack` None), whose spare over its own line (`own_need`, the capital's line) is at least `WAVE_MIN` = 0.5 × a target's garrison, pairs with an owned neighbour of the target that has not acted this season, from its own spare; P and the kept share from the best lab cell no stronger in either wave (`wave_odds`, `WAVE_TABLE` = heavy+dump); the prize with the survivors must leave everything within the gate; one MIRR (both waves' men invested at the hire rate; on a win, P × the treasury, the freed army bill, the income and the garrison's upkeep; the terminal value) above r. The first wave attacks; the helper's attack is pledged (`_PLEDGE`, kind `wave`, not re-checked against `fought_need`: the table priced it). With the dump: **93 of 240** (against the 92 player: saved 37, lost 36, z +0.1; against the dump alone: z −0.2), invaded 71. It fired 90 times in 61 of 240 games; the target fell that season 69 times (77%); second waves won 37 and lost 21; P's quartiles 0.75 / 0.96 / 1.0. **Rare by geometry** (`waveprobe.py`, per game): a fief unsafe somewhere 132-138 seasons; interior 64-181; no spare 85-87; **no unacted second owned neighbour of the target 82-178**; the helper's spare under every lab cell 28-64; priceable 7-8; fired 0-1. The fiefs keep few men over their own lines, and a target with two owned neighbours that both still have their turn is rare. **Next:** an attack line that is a pair (both fiefs hire toward their share over a season or two, as the solo line does), so the waves are built, not found.

### #79 — The timeouts are a bribe paid with the first wave's gold; the held-back commander dumps it (Chris, 2026-11-19)

Chris, on #78: *timeout makes sense, but not with proper setup: battlefields are 11 × 5 and no castle is over 30 steps from the nearest start cell; go from the start cell nearest the capital straight for it, attacking anything in the way; a short run to see if they still time out.* That is the doctrine already (`strike.Charge`: units 1-4 on the strip cells nearest the enemy commander, the shortest path, blockers attacked). A traced timeout (`traceprobe.py`, Owari → Mikawa, 1.5 + 1.5, seed 5000; wave 2 from fief 6, 7 steps out): **day 1, the defender's commander goes 14 → 81 men and our striker 240 → 173**; days 3-12 the striker kills the four small units one by one (173 → 120); days 13-14 it attacks the commander on the castle seat and dies (120 → 0 against 81 → 37); days 15-30 our 1% commander holds back, outcome 3. Day 1 is the AI's Bribe (`ai_rng_resolve_combat_apply_casualties` $A721: the commander, when its gold > its men, its men ≤ half ours and our fief's morale ≤ 100 × skill, pays gold − men to our strongest unit, $9E73: defectors join its commander). Its gold: **178 before wave 1, 421 after**: the War command carries a gold per man sent, and a lost army's gold garrisons the defender ($E03C). So the first wave pays for the bribe that breaks the second, and the worn-down garrison always meets the "half ours" test.

Chris's earlier idea (*bribe as much as you can even at 0 results so you dump gold*): `strike.Charge(dump=True)` (`expand.DUMP`, `skill_lab --dump 1`; off): the held-back commander's idle day is a Bribe of the side's gold over its men (0 at the start, since War carries a gold per man; the surplus is what the dead leave behind) on the strongest enemy unit, paid win or lose. `endprobe2.py`, skill 2, 1.5 + 1.5, the second wave after a lost first, 30 seeds:

| wave 2 against | without the dump | with the dump |
|---|---|---|
| Mikawa (16 → 7) | 14 won, 16 timed out | **30 of 30 won** |
| Omi (8 → 10) | 17 won, 6 timed out | **22 of 22 won** |

The full wave grid with the dump (both first-wave splits, skills 2 and 3) was stopped by the host for low memory before it wrote anything; not rerun. **Next:** that grid; then the dump as a plain doctrine change on the 92 player (it applies to every 1/99 attack against a weak, gold-rich garrison); then the two-wave planner (Chris: a fief whose spare is over 0.5 × the garrison looks for one or two unacted helpers, priced from the table, taken when its MIRR beats growth and the solo strike).

### #78 — The two-wave losses are the 30-day clock, not the commander (Chris, 2026-11-19)

Chris, on #77's leftover losses (Mikawa, Omi): *the 1/99 results are from being careless; you should be able to hide the leader so it never gets attacked; on a very open map the defender may get round the 99 and corner the 1, but that is a problem with the split.* `strike.Charge(hide=True)` (`expand.HIDE`, `skill_lab --hide 1`; off): the held-back commander steps to the free neighbouring cell farthest from the nearest enemy unit whenever one is within 3 steps. `endprobe.py` (the battle's outcome code through `tactical.dispatch_battle_resolution`), skill 2, 1.5 + 1.5, wave 2 after a lost wave 1, 30 seeds: Owari → Mikawa 14 won, **16 lost, every one outcome 3, the 30-day timeout (the attacker withdraws)**; Mino → Omi 17 won, 6 lost, all outcome 3. Not one was lost by our commander's death, and with hiding the 60 battles came out the same, battle for battle. `distprobe.py`: wave 2 comes from a different neighbour (fief 6 into Mikawa, 4 into Omi), so the battle map is entered from another side; into Mikawa the nearest strip cell is 7 steps from the defending commander (from Owari 0). So **the map decides** (Chris): the second wave fights the clock on a long or hard approach, against a garrison of about 0.27 of the first. Why a 99% striker cannot reach and kill a 20-40-man commander in 30 days there is not traced (terrain, the castle cell, the path). The hiding stays off (neutral).

### #77 — Two waves in the battle lab: a weak 1/99 wave feeds the defender, a commander-only first wave does not, and two waves cost more than one (Chris, 2026-11-19)

#76 found that past the header wall the striker's capped men cannot win at all. Chris: the double attack fits, *but we have to price it from the lab*; two half-strength attacks likely take more than one full one; ways not to feed the defender (100/0 or 1/99, holding the attack until the rice drains, dumping gold on bribes) are each tactical work of their own; *even so, go at no less than 1:2 odds.* `skill_lab --waves r1+r2[,…] [--split solo]`: wave 1 from the source at r1 × the garrison; if it loses, wave 2 from a second neighbour of the target, the same season, at r2 × the ORIGINAL garrison (made ours, with the source's morale, skill and arms as they were before wave 1: a lost wave empties the source and `clear_military_stats_if_no_men` zeroes them, which the first run missed); against one wave of r1 + r2 from the source on the same board and seed. The doctrine's split for wave 2 and the one-wave control; `--split solo` sets wave 1 to 100/0 (reachable by Assign in all 3,360). 7 pairs × 30 seeds = 210 per cell. The table is saved as `na1sim/waves_q.json` (p, kept per man sent, garrison after a lost wave 1, by skill, wave-1 split, r1+r2).

| r1 + r2 | garrison after a lost wave 1: 1/99 / solo (skill 2) | skill 2 two waves won: 1/99 / solo | one wave of r1 + r2 | skill 3 two waves: 1/99 / solo | one wave |
|---|---|---|---|---|---|
| 0.5 + 1.5 | **1.21** / 0.82 | 9% / 51% | 73% | 0% / 6% | 19% |
| 0.75 + 1.5 | — / 0.69 | — / 82% | 100% | — / 35% | 43% |
| 1.0 + 1.0 | 0.90 / 0.54 | 42% / 60% | 73% | 1% / 3% | 19% |
| 1.0 + 1.5 | 0.90 / 0.54 | 73% / 86% | 100% | 40% / 54% | 97% |
| 1.0 + 2.0 | 0.90 / 0.54 | 75% / **100%** | 100% | 70% / **99%** | 100% |
| 1.5 + 1.0 | 0.27 / 0.28 | 86% / 81% | 100% | 28% / 46% | 97% |
| 1.5 + 1.5 | 0.27 / 0.28 | 90% / 83% | 100% | 78% / 72% | 100% |
| 1.8 + 1.8 | 0.16 / 0.16 | 93% / 89% | 100% | 85% / 80% | 100% |

- **A weak 1/99 wave feeds the defender**: at 0.5× the garrison ends 21% larger (both armies' survivors garrison the defender, $E03C); #62's "no loss fed" was measured at 1.5× and up. Under 1/99 a wave wears the garrison down only from about 1.5×.
- **A commander-only (solo) first wave never feeds** (0.5× → 0.82) and wears twice as hard per man at 1.0× (0.54 against 0.90): the battle ends at the commander's death and no 1% is left to be captured. From 1.5× the two splits wear alike, and solo wins wave 1 outright more often (25% against 3% at skill 2).
- **Two waves always cost more than one of the same total** (Chris): 1.5 + 1.5 wins 83-90% where one 3.0× wave wins all; but at the wall one wave does not exist, so the comparison is against no attack. The best mix is a solo first wave of about 1.0× and a 1/99 second of 2.0× (100% / 99%), or 0.75 + 1.5 at skill 2 (82%).
- **What is left is per target**: nearly every two-wave loss is against Mikawa (16 → 7) and Omi (8 → 10), capitals with the lord in the garrison, where wave 2's 1% commander can be killed however few defenders remain (at skill 3, 1.5 + 1.5 solo: 0/30 and 2/30; every other pair 30/30). Wave 2's split per target is open, as #62 left solo against heavy.
- **Next:** the wall attack in the planner, priced from `waves_q.json`: two owned fiefs adjacent to a target past the wall, first wave solo at no less than 0.5× (Chris's floor), the second from a fief that has not acted, both in one season; MIRR with p and kept from the table and both waves' men as the investment.

### #76 — The coordinated attack: follow-ups that mend the prize lose; past the header wall the wall is the win, not the hold (Chris, 2026-11-19)

Chris, on #75 (34% of the ready striker's refusals were the prize left COMING or another fief unsafe after): *the result = unsafe might have to be solved with a double attack.* `expand.COORD` (`long_game --coord 1|2`; off): a winning move that `score` would refuse is accepted if the owned fiefs that have not yet acted this season (`m.acted`; the season order is shuffled) can mend the map on their turns, tested by playing their commands on the forecast: Moves of their spare men (over their own line on the post-conquest map) into the fief over the gate (1), and failing that a winning attack on the threat from a SAFE neighbour of it (2). `coord_fix` is greedy, at most `COORD_MAX` = 4 commands, the map re-read after each; a clean move outranks a mended one. After the real battle the plan is recomputed on the real map and the helpers' commands are pledged (`_PLEDGE`), executed first on their turns (`coord_act`). `--coord-min N`: only for an empire of N+ fiefs; `--coord-margin P`: the plan must hold with the prize at P% of the forecast's men; `--coord-wall 1` (Chris: *use it when you have to: when your capped men cannot beat the target; below that, growth, as the ROI of an unachievable invasion is 0*): only for a target past the header wall (every owned neighbour's hold-sized `_stage_line` over its header), and `attack_mirr` prices such a target at the striker's capped line when the survivors plus the neighbours' spare men reach the hold line.

| on the 92 player (#74), 340 games | won | paired | invaded | follow-ups pledged / unmended | pledged prize lost within a year |
|---|---|---|---|---|---|
| safety donors (#74) | 92 | | 170 | | |
| coord 1 (Moves), any size | 55 | saved 12, lost 49, z −4.7 | 227 | 673 / 427 | 11% |
| coord 2 (+ attack the threat), any size | 54 | saved 15, lost 53, z −4.6 | 231 | 683 / 442 | 12% |
| coord 2, 9+ fiefs | 67 | saved 11, lost 36, z −3.6 | 185 | 367 / 122 | 17% |
| coord 2, 9+ fiefs, margin 75 | 74 | saved 13, lost 31, z −2.7 | 181 | 335 / 97 | 16% |
| coord 1, 9+ fiefs, margin 75 | 70 | saved 12, lost 34, z −3.2 | 181 | | |

- **Every variant loses.** At any size half the lost games died by invasion in years 8-24: under 6 fiefs the real battle kept fewer men than the forecast's mean and the plan could not mend the prize as often as it could (226 unmended, 217 pledged). Of 867 pledged Moves, 192 found the prize already taken (the threat's turn came first). Even the prizes left SAFE were lost more (3% within a year → 6-9%): the helpers' Moves thin their own lines. Gated at 9 fiefs and with a margin it costs less, and still costs. The follow-up attack itself wins (13-19 of 15-24) but rarely has the chance.
- **The header wall, measured** (`wall_probe.py`, three stalled games): of 1,700-1,800 priced attacks a game, 0-186 had a hold-sized line over the striker's header; past the wall (every neighbour over), the header could not even **win** in 143 of 156 (header − own keep < `fought_need`), and the follow-up help fell short of the hold in the other 13. In 4/3012 no attack was over the header at all. So Chris's case (*capped men cannot beat the target*) is a win wall: Moves into the prize cannot help it. With the wall gate the follow-ups never fire in the smoke games and the game is the 92 player's.
- **Next (Chris's double attack, literally):** two waves on one target in one season. #62: a lost battle shrinks the garrison (0.37-0.58 men per man sent), so a first wave from one fief wears the target down and a second from another fief wins and holds; priced as one MIRR with the first wave's men as the cost (Chris: two half-strength attacks likely take more than one full one; measure the sequence in the battle lab first).

### #75 — The stall audited: the striker holds its line and does not strike; the hold line and Assign-ahead do not fix it (Chris, 2026-11-19)

Chris: *we know how to grow safely, but then we stall; we need an audit.* **`audit.py`** (in the session scratchpad, the #74 player, 17 starts × 6 seeds) classifies every owned fief's turn, from the season the empire first holds 9 fiefs to the end, by its effect on the board (men, gold, rice, wealth, loyalty, morale and tax before and after the turn, other fiefs' gains for Moves and Sends).
- **Turns split the same way in won and stalled games:** front fiefs hire about 30% of the time and develop about 20%; interior fiefs Send and Move about 45%.
- **The striker differs.** In the stalled games it attacks 16% of its turns (26% when won), hires 38%, and does nothing or gives to its peasants 36%.
- **MIRR finds no attack line** in 29% of the attack seasons (19% when won). The rivals left: median 3 (2 when won).

**`audit3.py`, the ready striker.** In the 15 games the lord's age ended, the striker held its full line in a War season 177 times and struck 49:

| why the ready striker did not strike (128) | share |
|---|---|
| another fief unsafe (the whole-empire gate) | 36% |
| the prize left COMING, or another fief unsafe after | 34% |
| its turn spent reshaping the army for the target (Assign, `split_ready`) | 22% |
| the capital's line, other | 8% |

Two cheap fixes, on the #74 player (92):
- **`--hold-all 1`** (#70): 90 (saved 30, lost 32, z −0.3). More conquests (attacks after 9 fiefs 1.45 → 1.55 a year, prizes left SAFE 1,075 → 1,238), fewer invasions (15 → 8 among the 9+ empires), more lost to age. Prizes left COMING unchanged (171).
- **`--assign-ahead 1`** (`expand.ASSIGN_AHEAD`): the striker reshapes on any turn it holds 80% of its line. **70 (saved 21, lost 43, z −2.8)**, invaded 170 → 187. The split is also the fief's defence: a striker sitting in its attack shape (heavy: 1% on the commander) defends badly while it waits.
- **`--assign-ahead 2`** (Chris: *only once, on a down turn*): only in Summer, at the full line. 81 (saved 16, lost 27, z −1.7), invaded 164. About 1 a game, and still worse; not yet traced why (the spread split's target reads the current one, `desired_split`, so a reshaped army may not stay ready).
- Both fixes together: 88 (z −0.5).

- **The Assign at the strike stays as it was.** Reshaping earlier costs more than the War turn it saves.
- **Next (Chris):** the prize left COMING is a **double attack**. Either strike and then reinforce (SAFE fiefs adjacent to the prize that have not acted Move men in before the rivals' turns, so `score` may accept a COMING prize whose hold gap they can cover), or strike the threat first (a two-target plan priced as one MIRR).

### #74 — Safety donors: any SAFE fief funds the unsafe ones first. 92, and the local gate does not help (Chris, 2026-11-19)

Chris: *a fief that is not SAFE is one that can be lost, and fixing it is usually just sending enough gold to make the hire. Nothing is wrong with one maxed fief sending to the unsafe fief while another sends to stage an attack, or with fixing several problems a year (Fall a hire after its transfers, Winter more transfers or more men). Late, an underdeveloped fief has 8 others to feed it and should be stood up very quickly.* **The unsafe census** (`unsafe_census.py` in the session scratchpad, the #73 player, 17 starts × 6 seeds): 340 unsafe fief-seasons at 9+ fiefs, gap median 92 men.
- The next season: 59% SAFE, 25% still unsafe (+46 men median), **16% lost**.
- The hire cost more than the fief's own gold in 66%, and only about half received a transfer that season.
- Even a full treasury could not buy the gap in one turn in 42%; in 19 the line exceeds the header (no hire makes it SAFE).
- Rice was never the limit.

The cause: only topped-out fiefs Sent to the safety lines, and #72's donor gate let growing fiefs fund only the attack line. The ledger already marks what is done: it is built once a season, and each Send or Move shrinks its line, so donors fill one receiver and move on.

- **`--safety-donors 1`** (`expand.SAFETY_DONORS`, `_safety_send`): any SAFE fief Sends its spare gold and rice to the COMING, then HUNTABLE, lines before anything else, receivers that have not acted first, clamped to the receiver's header room. No MIRR test: an unsafe fief can be lost.
- **`--local-gate 1`** (`LOCAL_GATE`): an attack must leave its source SAFE, the prize within the tolerance, the capital's line, and every other fief no worse than before (`score`). `best_attack`, `strike_plan` and the MIRR attack line no longer require the whole empire SAFE.

| every start, seeds 3000-3019, 70 years, skill 2, the #73 player (MIRR + empty-morale + donor gate + turns + hire-move) | won | paired against #73 | invaded | age |
|---|---|---|---|---|
| #73 | 82 | | 168 | 80 |
| + safety donors | **92** | saved 25, lost 15, z +1.6 | 170 | 67 |
| + safety donors + rescue (#70) | 84 | z +0.2 | 168 | 79 |
| + safety donors + rescue + local gate | 74 | z −1.1 | 172 | 85 |
| + safety donors + local gate | 88 | against safety donors: z −0.6 | 174 | 65 |

Against the ladder (#66) the safety-donor player is saved 57, lost 25, **z +3.5**; against MIRR (#69) z +4.1. Of the empires that reach 9 fiefs, 92 of 156 win (82 of 149 before).

- **Funding the weak fief is the gain:** the safety Sends double (COMING lines 2.1 → 4.1 a game), and the lord's age falls from 80 to 67.
- **Moving men in hurts** (rescue: 92 → 84). It strips SAFE fiefs that are also the strikers, as in #67.
- **The local gate does not help** (−4 alone, −10 on top of rescue). Attacks after 9 fiefs stay at 1.4 a year and fiefs lost rise from 0.18 to 0.3 a year: attacking past a weak fief costs the weak fief.
- **Still open:** the late tempo (1.4 attacks a year after 9 fiefs, unchanged since #72), and the 47 games the lord's age ends.

### #73 — The striker's turns priced, and the hire-and-Move: honest timing alone costs games, the capacity wins them back (Chris, 2026-11-19)

Chris, on #72's not-ready strikers: *it is usually quicker to send gold and rice and let the front fief hire. But donors near the front can hire and Move, which saves the front fief's turns. A new fief must not get more men than it can feed past the harvest. MIRR should have been the signal for what to do in any situation; maybe the pricing is bad.* **The logistics census** (`logi_census.py` in the session scratchpad, 17 starts × 6 seeds, the donor-gate player):
- Feeding is not a problem: about 20 men a game were lost to unpaid upkeep, and none at 9+ fiefs.
- In 129 of 235 not-ready seasons the striker's shortfall (median 163 men, about 2,100 gold) cost more than its header (median 1,780). Its gold sat at the header in 105 of them.
- Its SAFE neighbours' spare men covered the shortfall in only 69 (median 60 men).

The striker is short of **turns**, not gold: one hire per command, a treasury per hire, the attack another command, no War in Summer. **The pricing was wrong in that way.** `attack_mirr` struck at the first War season as if the men already stood there. And a turn has no price, so hire-in-place and send-gold could not be compared.

- **`--mirr-turns 1`** (`expand.MIRR_TURNS`, `strike_season`): the strike season is played out a season at a time. SAFE neighbours Move their spare men in before the striker's turn. The striker hires a header's worth on each turn it is still short. It strikes on the first War season it holds the line without having spent that turn. The target's growth and the line are re-sized to that season, and a strike that cannot be built within the horizon is dropped.
- **`--hire-move 1`** (`HIRE_MOVE`, `_hire_for_striker`): a SAFE donor adjacent to the striker, with no spare men, hires toward the striker's shortfall with its own gold when the attack line's MIRR beats its own gift (the donor-gate test). The hire is pledged against the line, and the donor Moves the men on its next turn (`empire_move`'s spare-men rule). In the pricing, each adjacent donor adds half its treasury in men a season (two commands).

| every start, seeds 3000-3019, 70 years, skill 2, MIRR + empty-morale + donor gate | won | paired | invaded | age | attacks/yr after 9 fiefs |
|---|---|---|---|---|---|
| donor gate (#72) | 79 | | 169 | 84 | 1.42 |
| + turns | 71 | saved 36, lost 44, z −0.9 | 179 | 80 | 1.38 |
| + turns + hire-move | **82** | against #72: saved 42, lost 39, z +0.3; against turns: z +1.5 | 168 | 80 | 1.43 |

Against the ladder (#66) 82 is saved 53, lost 31, z +2.4; against MIRR (#69) z +2.9.

- **Honest timing alone costs games (−8):** an attack that needs hiring is now priced at its real, later season, so fewer lines beat r. Attack-line Sends fell from 20.5 a game to 15.3, and hires from 13.0 to 9.7.
- **The capacity wins them back (+11 over turns alone):** 6.4 hire-and-Moves a game. The best count of the line, but within noise of the donor gate.
- **The picture is unchanged after 9 fiefs:** 1.4 attacks a year in all three, and the lord's age still takes 52-59. The corrected price moves *which* attacks are chosen, not how many the empire can mount.

### #72 — Why 9+ fief empires stall, and the empty army's last turn: 76, the first significant gain of the line (Chris, 2026-11-19)

Chris: *once a player has 9+ fiefs they should be able to force a win; only age stops them. Why we stall and stay alive is strange.* Across the races, 129-141 of 340 games reach 9 fiefs and about 45% of those win. The rest peak at 13 (median), make 0.8-1.0 attacks a year, win 75-80% of them, and lose about 0.45 fiefs a year: about +0.2 fiefs a year with four left. **The census** (`big_census.py` in the session scratchpad, MIRR + empty-morale, 17 starts × 6 seeds): at the first player turn of every attack season with 9+ fiefs, how far the attack pairs get.

| attack seasons at 9+ fiefs | won (20 games) | not won (17) |
|---|---|---|
| an attack made | 38% | 24% |
| no target fits a header | 5% | 24% |
| no striker holds its line | 15% | 20% |
| a fief not SAFE (median 1) | 20% | 20% |
| `strike_ok` refuses / approved but not made | 22% | 13% |

In 79 of the 105 no-fit seasons even the bare win (2.35× at skill 2) exceeds every adjacent header: the garrisons left are 800+ (the wall). In the not-ready seasons the striker lacked the gold for its shortfall (median 161 men) in 66 of 88 while the empire held 558 spare men and 12,500 gold and a MIRR attack line stood in 65: only topped-out fiefs Sent. The rivals face the same wall against our fronts, so both sides trade small border fiefs and the clock ends it.

- **The other two Gives to an empty army** (#71's remainder, `--empty-morale` now closes all three): the reader's Summer rice to the men of a capped empty fief, and the topped-out hire, which under its morale floor Gave to the men instead of hiring. An empty army has morale 0, so every empty topped-out fief Gave forever and never hired. In 10/3003 the refused Gives fall 324 → 0.
- **`--donor-mirr 1`** (`expand.DONOR_MIRR`): a SAFE fief still growing Sends to the attack line when the line's MIRR beats its own gift's IRR (`own_irr`: the harvest formulas, as r) and r. 26,700 gold a game.

| every start, seeds 3000-3019, 70 years, skill 2 | won | paired | invaded | age | fiefs y20 / y30 / y45 | econ y20 / y30 |
|---|---|---|---|---|---|---|
| ladder (#66) | 60 | | 179 | 93 | 4.7 / 7.7 / 7.4 | 0.70 / 0.61 |
| MIRR (#69) | 57 | | 182 | 90 | 4.8 / 8.8 / 9.2 | 0.67 / 0.64 |
| MIRR + empty-morale, one site (#71) | 63 | z +0.9 | 183 | 84 | 5.0 / 9.1 / 8.9 | 0.70 / 0.69 |
| **MIRR + empty-morale, all three sites** | **76** | against #69: saved 36, lost 17, **z +2.6** | 176 | 78 | 4.9 / 9.0 / 9.5 | 0.70 / 0.66 |
| + donor gate | **79** | against the row above: saved 37, lost 34, z +0.4; against the ladder: z +2.3 | 169 | 84 | 4.9 / 9.1 / 9.1 | 0.70 / 0.66 |

- **The empty topped-out fief that now hires is worth 13 games**: the outposts make men again and the depots march them to the front. The first significant gain over both #66 and #69.
- **The donor gate moves the gold (26,700 a game) but not the count.** Its census (17 × 6): attacks in 32% of the not-won seasons (24% before), the wall down to 4%, but **not ready rises to 25%**, and the striker still lacks the gold for its shortfall (median 216 men) in 123 of 152 of them. Not yet checked: a Send is clamped to the striker's header room, so a shortfall worth more than one treasury (216 men × 18 gold is about 3,900 against a header near 1,900) needs several hire turns whatever the donors send.
- **Next:** check the header-bound hire; then waves for the wall, fought as a two-wave sequence in the battle lab (Chris: two half-strength attacks likely cost more than one at full strength, so the odds are measured, not assumed).

### #71 — The battle picker's two branches and the empty army's turn: the economy rises, the count stays in noise (Chris, 2026-11-19)

Three items from #70. **`--hub W`** (`expand.EMPIRE_HUB`, `HUB_W`): the big play in reverse. An attack's MIRR also counts the rise in every AI fief's share line when T falls (`ai_bill`: each AI fief against its non-own neighbours, ours included; before the battle with T grown and S at its line, after with T ours at the kept men and S at line − send), at the hire rate × W%. That their cost is our gain is a modelling choice, not a cartridge formula. Because the bill charges a fief's largest neighbour, not the sum, the term is selective: in 5/3009 it lifted 111 of 1,132 attacks priced, by 0.005 / 0.014 / 0.033 a season (quartiles; max 0.076, r about 0.10). **`--loss 1`** (`EMPIRE_LOSS`): the flows are the win's and the loss's weighted by P(win) from the battle lab (`keep_q.json`: won battles of 7 pairs × 30 seeds, so wins / 210, by skill and raw ratio; under 2.0 a linear fall to 0 at 1.0, assumed). A loss keeps the hire's cost and the upkeep to the battle and loses every man sent. At skill 2 the strikes go at about 2.35×, P(win) 0.92. **`--empty-morale 1`** (`reaction.EMPTY_MORALE`): found tracing #70's idle outposts (10/3003, fiefs 9, 13, 16). With no men the cartridge clears morale to 0 (`clear_military_stats_if_no_men`), the reader's first rule read it as a cliff and Gave 60 gold to the men, and `driver_give` refused it (no men): no gold spent, the turn lost, every season, so the outpost never reached its Spring gift (peasants at 868-869 of 1,800 for years, the treasury at the header). The fix is the ladder's own rule (an empty army's morale is no cliff). In 10/3003 the refused Gives fall 324 → 139; the rest are two more sites, not fixed: the reader's Summer rice to the men of a capped empty fief (126) and the topped-out hire's morale floor, which Gives instead of hiring when morale is 0 (13).

| every start, seeds 3000-3019, 70 years, skill 2, strike 8 + capital first + ladder | won | paired | invaded | age | fiefs y20 / y30 / y45 | econ y20 / y30 |
|---|---|---|---|---|---|---|
| ladder (#66) | 60 | | 179 | 93 | 4.7 / 7.7 / 7.4 | 0.70 / 0.61 |
| ladder + empty-morale | 57 | saved 16, lost 19, z −0.5 | 182 | 94 | 4.7 / 7.9 / 7.6 | 0.71 / 0.66 |
| MIRR (#69) | 57 | | 182 | 90 | 4.8 / 8.8 / 9.2 | 0.67 / 0.64 |
| MIRR + empty-morale | 63 | saved 25, lost 19, z +0.9 | 183 | 84 | 5.0 / 9.1 / 8.9 | 0.70 / 0.69 |
| MIRR + loss | 54 | saved 25, lost 28, z −0.4 | 180 | 95 | 4.9 / 9.2 / 9.9 | 0.68 / 0.59 |
| MIRR + hub 100 | **66** | saved 29, lost 20, z +1.3 | 180 | 88 | 4.9 / 9.2 / 8.2 | 0.70 / 0.61 |
| MIRR + all three | 55 | saved 29, lost 31, z −0.3 | 184 | 93 | 4.7 / 8.5 / 10.1 | 0.70 / 0.64 |

(fiefs: the mean over the games alive then; econ: the median of the player's to the AI's.)

- **The empty army's turn lifts the economy as Chris expected**, in both players: at year 30, 0.61 → 0.66 (ladder) and 0.64 → 0.69 (MIRR). The win count does not follow (−3, +6).
- **The hub term is the best single result of the line (66, z +1.3)**, not significant, and it does not stack: all three together are 55. The losing branch (P(win) 0.92 at the strike ratio) moves little and what it moves is down.
- **Logistics (Chris):** Gold to the front beats men when the front is 2+ steps away: one Send against a hire and a Move per step. The depots already do this once an outpost is empty. A backline fief needs about two commands a year until its peasants top out, then one. A Summer Send can fill the receiver past what its harvest will bring and lose that harvest, unless it spends the Send before the harvest. To check next: how often Summer Sends push a receiver's next harvest over the header. The cap is calculable: header − (gold + forecast Fall income).

### #70 — The stall, looked at: idle outposts, a hold line blind to the rival's own fiefs, and a rescue; all within noise (Chris, 2026-11-18)

Chris, on #69's stall: *what do the investments look like when we stall? Are the fiefs maxed out, can we not field an army big enough, how many outposts?* Four of `mirr3`'s stalled games (lord died, short of 17: 4/3012, 5/3009, 7/3013, 10/3003), every owned fief and every attack, in Winter of years 30/35/40/45:

| year 45 | fiefs | interior (all 0 men) | interior treasuries at the header | idle interior gold | men (need) |
|---|---|---|---|---|---|
| 4/3012 | 13 | 9 | 4 (8 at y35) | ~15,000 | 3,248 (1,833) |
| 5/3009 | 11 | 4 | 2 | 5,965 | 2,102 (5,152) |
| 7/3013 | 13 | 9 | 8 | 16,242 | 1,485 (1,202) |
| 10/3003 | 11 | 7 | 7 | 12,140 | 2,645 (1,294) |

- **The investment is idle gold in the outposts.** The depots empty the interior of men; its treasuries sit at the header (where the harvest is clamped away), 600-850 men's worth at the late hire rate (18-20 gold a man). Half to three quarters of the fiefs have peasants at 95% of the header or more; in 10/3003 five of seven interior fiefs sit near 50% with full treasuries, not giving (the ladder gives at most 60; `own_gift`, MIRR's model of a fief's own gift, assumes all its gold above the upkeep, and `harvest_value` empties the stores, so the clamp is not seen: not changed).
- **Fielding an army: two blocks.** (1) The header caps a fief's men at 1,600-1,980; the last rival's big fief wants a line of 2,150-2,500 (4/3012 fief 1, 5/3009 fief 8, 7/3013 fief 0): no single fief can take it. (2) The targets that fit are refused by `score` because the prize would be left COMING (4/3012 6→2: 66 of 72 candidates; the 6 that pass send more than the line) or because an emptied interior capital fails `capital_ok` (10/3003). **The cause of (2):** `hold_line` read `enemy_neighbours(T)`, T's neighbours its owner does not hold, so it left out that owner's other fiefs, the very ones facing the prize once it is taken. With one rival left the hold line was 0, `_stage_line` sized the strike to win only, MIRR priced it as held, and the planner built toward an attack `score` refused every season.
- **Not a stall but churn.** 5/3009 swung 7-12 fiefs; 10/3003 reached 16 of 17 at year 36 and lost 5 within two years; 5-7 failed attacks a game after year 30. In 5/3009 the hub (8, Mino: seven neighbours) sat COMING for several seasons while its men drained 263 → 97, then attacked 7 with 580 men and lost (its survivors join the defender, $E03C, though a lost battle still leaves the garrison smaller, #62: the 580 were mostly just gone), and rival 2 took it with 644: 4, 5, 10, 12 went COMING at once (Echizen, Hida, Omi, Iseshima, Shinano, several of them backline before) and the army bill went from 2,025 at year 40 to 4,484 at year 45. Chris: *these big plays make or break games; our job is to make sure they happen on our side.*

Built, each behind a flag (off): `HOLD_ALL` (`long_game --hold-all 1`): the hold line counts every AI-held neighbour of T not ours (also changes `strike_plan`'s hold). `EMPIRE_RESCUE` (`--rescue 1`): a SAFE fief's first command, ahead of its gift and ladder: Move its spare men (over its own line, the capital's line for the capital) into an adjacent owned fief that is COMING or HUNTABLE and short, receivers that have not acted first; and in Spring and Summer Send rice to a fief whose rice will not carry the Fall's upkeep and the next (the ledger's feed line, the reader's Summer purchase test), so it is spared a rice-buying turn.

| every start, seeds 3000-3019, 70 years, skill 2, strike 8 + capital first + ladder | won | paired | invaded | age | fiefs y20 / y30 / y45 (mean over the games alive then) |
|---|---|---|---|---|---|
| ladder (#66) | 60 | | 179 | 93 | 4.7 / 7.7 / 7.4 |
| ladder + hold-all | 66 | saved 31, lost 25, z +0.8 | 190 | 76 | 5.0 / 7.6 / 8.8 |
| MIRR (#69) | 57 | | 182 | 90 | 4.8 / 8.8 / 9.2 |
| MIRR + hold-all | 58 | saved 32, lost 31, z +0.1 | 190 | 82 | 5.1 / 8.8 / 9.4 |
| MIRR + rescue | 64 | saved 34, lost 27, z +0.9 | 177 | 92 | 5.0 / 8.4 / 9.2 |
| MIRR + both | 57 | saved 31, lost 31, z 0.0 | 174 | 103 | 5.2 / 9.1 / 9.6 |

- **Nothing moves the win count past noise.** The hold line wins its games sooner (the games both versions win: 2.4 years earlier under MIRR) and loses more to invasion (182 → 190); the rescue made 5.2 Moves a game.
- **The feed line never fired:** in three games over 40 years, 1,142 Spring/Summer fief-seasons, not one fief was short of the rice for the Fall and the next, and there was one Summer rice purchase. The ladder already hires only what the rice feeds (`_feedable`); there is no rice turn to save.
- **The single games scramble:** under the four flag sets the four stalled games came out (won y32 / invaded / age at 9 …) with no pattern; one change reshuffles a whole game. Only the paired 340 counts.
- **Next (Chris):** not more protection (*a SAFE fief is safe barring a disaster; extra is insurance*), but the big play in reverse in the battle picker: a target's value includes what its fall costs its owner, the jump in the owner's army bill as its other fiefs turn exposed, beside the harvest and the men it frees for us; and the losing branch of an attack (the men lost and the source left short) priced into its MIRR.

### #69 — The ledger priced by MIRR: the accounting is right, and it plays level with the ladder (Chris, 2026-11-18)

Chris, on #68: *we are not calculating MIRR correctly. Everything into attack gets outgrown in the later half, so men → attack is not always better than development; it is better early, when the armies on the board are small, and the ROI of everything falls as the game ages. The gift's value was supposed to be marginal over the fief's own gifting, and priced by turn order (the donor first: one combined gift; the receiver first: two separate gifts). It is all calculable from the formulas, no empirical data. MIRR costs in time, so if the predictions are right it is the least time; if attack is better, MIRR shows it and does it anyway.* Old age is beyond control, not a thing to optimise.

`expand.EMPIRE_MIRR` (`long_game --mirr 1`; off), on #68's ledger. Every option is a stream of cash flows over `MIRR_H` = 8 seasons, from the formulas:
- **gift**: `develop_stat`'s gain, amount × (6 − skill) / √(level + amount), the amount under the root, so one gift of 1,000 at level 400 gains 26.7 per point of the factor where two of 500 gain 33.2; income is the harvest's (`harvest_value`: gold, and rice at the exchange rate; marks reset; stores emptied, so the header's clamp clips nothing); a Summer gift misses the Fall after it;
- **transfer**: at the margin over the receiver's own gift (its gold above the year's upkeep): one combined gift if it has not yet acted this season, else a second, separate gift on its next turn; a receiver that would cap prices at −1;
- **attack**: the target's men grown to the strike season (`growth()`), the hold-sized line; **men are capital**: every man sent is invested at the hire rate (a hire only turns gold into men) and the survivors return at the horizon; the defender's treasury is taken (`_conquest`), the men freed by the army bill (or the new front's cost) at the conquest, the upkeep (men/2 gold and men/2 rice at each Fall) on the men held, the prize's income from the Fall after;
- **terminal value** at the horizon: an income stream from then on at r, men at the hire rate;
- **MIRR** = (FV of the inflows at r ÷ PV of the outflows at r)^(1/8) − 1 a season, inflows and outflows kept **gross** in each season; **r**, the reinvestment rate, the best IRR of an owned fief's own gift that season (the last one known when none can give). Safety lines first; then the donor's gold goes to the highest MIRR above r, attack or growth; none above r, it keeps its gold. The attack line is the best MIRR above r (kept unless a new one compounds 25% more over the horizon).

Two accounting errors on the way, each found in the numbers: with the men already held counted free (only new hires invested, the lost men netted at the horizon), a quarter of the attacks priced at the cap of 1.0; with men as capital but an attack that lands this season netting its men against the treasury it takes in the same season, 20% still did. Gross flows: 8 of 16,793.

| every start, seeds 3000-3019, 70 years, skill 2, strike 8 + capital first + ladder | won | invaded | age | y20 fiefs | y30 | y45 | econ y20 |
|---|---|---|---|---|---|---|---|
| ladder (#66) | 60 | 179 | 93 | 5.1 | 7.7 | 7.4 | 0.70 |
| ROI ledger (#68) | 34 | 198 | 101 | 4.5 | 7.9 | | 0.71 |
| MIRR, the army's men free | 54 | 189 | 89 | 5.5 | 8.7 | | 0.66 |
| MIRR, men as capital, netted | 62 | 180 | 87 | 5.3 | 9.4 | | 0.69 |
| **MIRR, men as capital, gross** | **57** (saved 36, lost 39, z −0.3; against #68: saved 39, lost 16, z +3.1) | 182 | 90 | 5.2 | 9.2 | 9.5 | 0.67 |

Per game (gross): the donors chose the attack 13.6 times and growth 4.9 (by gold, 5,500 to the attack and 2,200 to growth); the striker hired 13.7 times and drew 15 Moves and 8 marches. r's quartiles 0.08 / 0.11 / 0.15 a season; the attack line's MIRR 0.15 / 0.20 / 0.27; an attack line stood in 66% of seasons. In the probe game development beat every attack in 1566 (best 0.12 against r 0.13-0.17) and the attacks took over by 1570 (0.26 against 0.09): the switch Chris described, from the formulas, untuned.

- **MIRR repairs the ledger** (34 → 54-62 across the three accountings, all within noise of each other) and plays **level with the ladder** (57-62 against 60). The empire it builds is larger (9.2-9.5 fiefs from year 30 on, against 7.4-8.3), at the same invasion count.
- **The stall is still there, one fief further on.** Past year 30 the surviving empires sit at about 9 fiefs with 3.4 rivals left, in both players, and the lord's age (90) takes them. MIRR prices the next attack and the next gift correctly; it does not see past the horizon of one conquest, and the late conquests are the ones a single fief's line cannot reach.
- **Open:** r jumps with whichever fief can give (1% in a season when only a poor fief could); the defender's men that join on a win (half the survivors) are not counted (a battle would have to be run); each fief's own command still follows the ladder and `strike_plan`, MIRR only directs the donors' gold and the attack line.
### #68 — Attacks on the ledger, priced by ROI: gold is the wrong currency, the clock is (Chris, 2026-11-18)

**Corrected in #69 (Chris):** the conclusion below is wrong. The fault was the metric, a perpetuity yield with no timing, upkeep, terminal value or reinvestment, and a transfer priced without the receiver's own gift. It was not the currency. Priced by MIRR, the same ledger wins 57 (against 34).

Chris: *see if we can add attacks and price their ROI, to see how they fit in the model.* `expand.EMPIRE_ATTACK` (`long_game --empire-attack 1`; off), on #67's ledger. For each owned S and enemy neighbour T: the hold-sized line (`_stage_line`); the **return** is T's harvest gold as ours (the conquest's writes in a `forecast.held` copy: owner, Direct, not a capital, tax at most 30, the survivors in it); the **cost** is the gold to hire the men S lacks, plus the men the battle uses up (`fought_keep`), less the men freed by the fiefs it turns interior (the army bill before and after, T's own need aside). ROI = return ÷ cost, the growth lines' scale (gold a year per gold). The best attack (kept unless beaten by 25%; `strike_ok` while the empire is all SAFE) is a rank-3 line beside the growth lines, taken in ROI order: S hires toward it keeping the War gold, its neighbours Move men in, farther fiefs march a step, topped fiefs Send the gold.

**A valuation bug, which #67 carried.** The growth lines read exactly 1.0 every season. `gold_income(reset=False)` (start index 7, seed 3000, skill 2, years 12-20, a 100-gold gift):

| fief | as the ledger read it | with the Summer reset | unclipped (the real gain) |
|---|---|---|---|
| peasants at 1959 of 1960 | 100 | 100 | 3 |
| 16, Fall | 0 | 38 | 38 |
| 6, Fall | 100 | 100 | 20 |

A treasury near its header made the gift look like it paid back in full (it only made room under the clamp, `cap_fief_stats`), and in Fall and Winter the marks it read were the low ones (the next harvest follows a Summer reset). `year_gold` (reset, no upkeep, treasury emptied first) now prices both the gifts and the prize. #67's growth row ranked receivers by the artifact; it is rerun below. `strike_plan`'s grow plan uses `gold_income(gift=…)` with the reset and may carry the clip; not changed.

| every start, seeds 3000-3019, 70 years, skill 2, strike 8 + capital first + ladder | won | invaded | age | y15 fiefs | y20 | y30 | econ y20 |
|---|---|---|---|---|---|---|---|
| ladder (#66) | **60** | 179 | 93 | 3.0 | 5.1 | 7.7 | 0.70 |
| + safety transfers (#67, `--empire 2`) | 49 (z −1.4) | 170 | 114 | | 5.0 | 8.4 | 0.70 |
| + growth, valued right (`--empire 1`) | 26 (saved 12, lost 46, z −4.5) | 180 | 126 | 2.4 | 3.9 | 6.8 | 0.70 |
| + growth + attack lines (`--empire 1 --empire-attack 1`) | 34 (saved 20, lost 46, z −3.2) | 198 | 101 | 2.9 | 4.5 | 7.9 | 0.71 |

Per game, the full model sent ~9,600 gold to growth (17.6 Sends) and ~5,000 to the attack (10.1 Sends), made 12 Moves and 6.4 marches into the striker, and the striker hired 16 times. Attack ROI quartiles 0.13 / 0.23 / 0.59, growth 0.20 / 0.24 / 0.29: the attack ranked higher in 53% of seasons. **The two do compete on one scale**, and the planner splits the gold between them about 2:1.

- **The growth gifts do not grow the economy.** At the same fief count, econ per fief moves 0-7% (y20: 301 ladder, 322 growth, 312 full) while men per fief fall (281 → 242 in the full model) and conquest slows (5.1 → 3.9-4.5 fiefs at y20). The receiver's own turn already gives to its peasants (the reader); the donor's gold mostly replaces that gift, at falling returns, and was the gold that hired the army.
- **Pricing in gold misses the objective.** A gold-a-year return is a perpetuity; the game has a deadline. At skill 2 the binding loss is the lord's age (93-126 of 340), and anything that moves the next conquest later loses the race no matter its yield: growth at 0.24 a year needs four years to repay, the lord rarely has the years. The attack's real return is not T's harvest but **the seasons it brings the following conquests forward** (T's men and gold join, fronts close, the next target is nearer).
- So the ROI model is the right shape and the wrong unit. **Next:** price every line in time: how many seasons it moves the empire's next conquest (and the one after) forward, from the strike planner's own X (`strike_plan`'s earliest season); a growth gift is worth what it saves in X, which at these returns is usually nothing.
### #67 — The empire planner's transfers, built: safety transfers are neutral, growth transfers slow the conquest (Chris, 2026-11-18)

#66's design made concrete (`expand.EMPIRE`, `long_game --empire 1`; `--empire 2` without the growth lines; off), on top of the ladder. Once a season, on the owner's first turn, a **ledger** of what each owned fief still lacks after spending its own gold (the projected year): COMING then HUNTABLE fiefs the gold for their cliffs plus the hire to their own line, and the rice to feed those men (`_feedable`); fiefs under a cliff the gold for the Give (costed at 60); from Fall to Spring, the fiefs still growing, ranked by the Fall gold a 100-gold gift returns (`gold_income`). On its turn a SAFE fief with men over its own line **Moves** them into an adjacent COMING fief (the emergency move); a SAFE, topped-out fief **Sends** to the top open line, receivers that have not yet acted this season first (Move and Send land at the command, #66). Each Send shrinks its line, so several donors fill one fief and a filled fief drops out; growth gold is **earmarked** and given to the receiver's peasants on its own turn ahead of anything else. Emptying outposts was already the depots' job.

| every start, seeds 3000-3019, 70 years, skill 2, strike 8 + capital first + ladder | won | invaded | age | y20 fiefs | y30 fiefs | econ y20 |
|---|---|---|---|---|---|---|
| ladder (#66) | **60** | 179 | 93 | 5.1 | 7.7 | 0.70 |
| + safety transfers (`--empire 2`) | 49 (saved 26, lost 37, z −1.4) | 170 | 114 | 5.0 | 8.4 | 0.70 |
| + growth transfers (`--empire 1`) | 44 (saved 22, lost 38, z −2.1) | 186 | 100 | 4.4 | 7.6 | 0.73 |

**Corrected in #68:** the growth lines here were ranked by a valuation artifact (the header clip, and no Summer reset); valued right, growth transfers win 26, not 44.

Per game the safety planner made ~3.6 emergency Moves (96 men each) and ~2.6 Sends (unsafe 530 gold, huntable 360); the growth planner added ~24 growth Sends (460 gold each), nearly all given away by the receivers.

- **Growth transfers work as an economy and lose as a strategy.** The economy rises (0.73, the highest of this line), but the gold is what the topped-out fiefs hired the striking army with: fiefs held at year 20 fall 5.1 → 4.4 and the lord's age takes the difference. Growing the weak fiefs is a real return; it is not a bigger one than the next conquest, which the ledger does not price.
- **Safety transfers are neutral to slightly worse.** They cut invasions (179 → 170) and the empire is *larger* at year 30 (8.4 against 7.7), but the games it loses are late (29 of 37 to the lord's age, 11-16 fiefs at the peak): the emergency Move takes spare men from a SAFE fief, which is also the fief that would strike, and each Send spends a topped fief's hire. The ledger has no line for "the next attack".
- So Chris's #66 caution holds: **attacks have an ROI too**, and a planner that ranks only growth and safety starves them. The next step is to put the attack on the ledger: the campaign's men and War gold (`_stage_line` / `strike_plan`) as a line competing with the others, ranked by return per gold, so a donor gives to whichever is worth more.
### #66 — The empire planner, designed: a fiscal year, a fief ladder, and transfers that solve several problems at once (Chris, 2026-11-18)

Chris: *keep safety over dying of old age; the hope is that controlling many interior fiefs makes up for the slowness, if logistics get better.* Every fief keeps growing, which includes sending gold, rice and men to weak fiefs so they get up and running faster. Attacks have an ROI too, but are the hardest to price, and are left out of the first planner.

**The cartridge's year** (appendix-formulas, cartridge-checked, #54). Gold and rice arrive once, at the Fall harvest, before Fall's commands, and the army's upkeep is paid there. Each Fall's income reads the lower of each stat's Summer snapshot and its Fall value, so a gift pays at the coming harvest only if it lands before Summer. One Give to the peasants lifts loyalty **and** wealth (`driver_give`); morale is a separate Give to the men. A Send is clamped to the receiver's header room. So:

| Season | The year's job |
|---|---|
| Fall | the harvest in hand: transfers out of the rich fiefs, urgent fixes |
| Winter | the receivers spend: gifts, hires; more transfers |
| Spring | the last season a gift pays this harvest |
| Summer | the upkeep: can each fief feed its men through Fall (buy rice or hire); no gifts (they pay a year late) |

What is scarce is not transfers but **gold, which arrives once, and each fief's four commands a year**.

**The fief ladder** (Chris; each fief alone, one command a season): tax to 55 as loyalty bears it; morale under 45 (an army revolt is worse than a riot); loyalty or wealth under 45 (one Give fixes both; the fief in trouble fixes one cliff a turn); men while not SAFE, only as many as its rice can feed (a non-SAFE fief whose economy cannot carry the army is taken anyway), buying rice if needed; the gift; then hire.

**The planner** (Chris): rank on the **projected** year, not the current state. Each fief is first played alone through its ladder with what it holds; the transfers then fill the gaps that projection shows (unsafe first, then cliffs, then the best gift that can still land before Summer). A fief covered by a transfer drops out of the queue, so the weakest fief does not absorb everything. Re-planned every season (events, battles, the shuffled order).
- **Send** reaches any owned fief; **Move** only an adjacent one. Gold is the general tool. Men still matter in two cases: an **emergency move** (a COMING fief, and a SAFE neighbour that acts before the attacker in the season's order, `m.acted`: better than waiting for the fief's own turn, especially if it comes after the attacker's), and **emptying an outpost** to put its army where it is used.
- **Several donors, one receiver, one season**: X sends gold for the morale or peasants problem while Y moves men for the shortage, so the fief most in need gets several problems solved at once.
- **Send/spend cycles** get past the header cap: send to the header, the receiver spends (a gift, a hire), send again. Turn order decides how fast: if Y moves after X for two seasons, the cycle completes in those two.
- **Move and Send land at the command, checked on the cartridge** (2026-11-18, `tools/check-transfer-timing.py`, headless Mesen): Owari given Mino as a conquest writes it; Mino Sent 10 gold in Summer 1560, Owari's gold went 100 → 110 at once, and Owari's own Summer turn, later that season, had the 110 to spend. A Move (Owari → Mino, 10 men) wrote both fiefs' men when the command completed (after the *arrived safely* message; `effect_move` at $97A7). Chris had recalled end of turn. So a donor acting before its receiver in the season's shuffled order saves a season, which the emergency Move and the same-season send/spend cycle rely on; the sim's `move_men` and `send` already behave this way.

**Step 1, the ladder alone** (`expand.LADDER`, `long_game --ladder 1`; off): the rungs above, ahead of the depots and the strike hire, after the attack and the capital's hire. Results below.

| every start, seeds 3000-3019, 70 years, strike 8 + capital first | skill 1 | skill 2 |
|---|---|---|
| capital first (#64) | 166 (invaded 149, age 12; econ y20 0.75) | 45 (invaded 214, age 73; 0.72) |
| + secure (#65) | 170 | 46 (invaded 183, age 99; 0.66) |
| **+ ladder** | 171 (saved 44, lost 39) | **60** (saved 41, lost 26, z +1.8; invaded 179, age 93; 0.70) |

**The ladder is the best skill-2 player of this line** (#61's base was 40): it keeps secure's cut in invasions (214 → 179) and gives back most of its economy (0.70 against 0.66), because men while not SAFE stop where the rice stops and the cliffs come first. The lord's age still takes 93. Skill 1 is unchanged.

**Skill 3** (same harness): 1 unified against 0, but the shape changes: invaded 275 → 207, **starts that expand 77 → 141**, the lord's age 58 → 123, first conquest year 14 → 17, econ at year 20 0.50 → 0.32. The ladder keeps skill-3 starts alive and lets them expand; their economies then stall at a third of the AI's, which is the planner's job.

**Next:** the planner's transfers on top of the ladder (the projected year, Send from the topped-out fiefs, the emergency Move); the Move/Send timing checked on the cartridge.

### #65 — Eight stalled games stepped through: the gate is local fiefs that never secure themselves, and the lord's empty capital (Chris, 2026-11-17)

Eight stalled games traced (`na1sim.trace`, capital-first player; skill 1: Omi s3010, Settsu s3001, Musashi s3005, Suruga s3001; skill 2: Iseshima s3009, Hida s3011, Mikawa s3016, Echizen s3001). Seasons with 2+ fiefs, by what held the player back: **some fief not SAFE, so no attack anywhere: 27-47%**, the largest cause in every game; Summer 25%; attacked 8-25%; an attack would have passed but the fief spent the turn on Assign 5-10% (all 85 cases: `split_ready`); blocked by no winning split, another fief or the prize 2-25%.

- **COMING fiefs do not secure themselves.** Median 73 men against a 113-man neighbour, with 747 gold and morale 72; on their own turn the reader's economy or a gift 321 times of 442, a hire 121. The same 1-3 border fiefs each game. One fief's local choice freezes every front: its safety is priced locally and costs empire-wide.
- **The empty capital.** Two of the four skill-1 invasions lost the lord's fief with 1 and 0 men (to 25 and 15). With no enemy within two steps `capital_line` is 0, the depots march every man out, `clear_military_stats_if_no_men` sets morale 0, and the capital hire needs morale at the cliff, so it never refills.
- Topped-out fiefs hire in up to 46% of their turns while a neighbour stays COMING (Chris's frame: their surplus should jump-start the others).

Switches (off): `--capital-guard 1` (`CAPITAL_GUARD`: the capital line reaches three steps when nothing is within two; an emptied capital hires past the morale gate); `--secure 1` (`SECURE`: a fief not SAFE hires toward `own_need` before anything else). Against the capital-first player, every start, seeds 3000-3019, 70 years:

| | skill 1 | skill 2 |
|---|---|---|
| capital first (#64) | 166 (invaded 149, age 12) | 45 (invaded 214, age 73) |
| + capital guard | **180** (saved 26, lost 12, z +2.3; invaded 127, age 20) | 37 (5 / 13, z -1.9; invaded 202, age 91) |
| + secure | 170 (48 / 44; invaded 141) | 46 (35 / 34; invaded 183, age 99, expanded 199 vs 162, first conquest 12 vs 9) |

The guard saves skill-1 empires from the walk-in and slows skill 2 (men held at home, the lord's life runs out). Secure trades invasions for age at skill 2: 31 fewer invaded, 37 more starts expand, three years later, and the clock takes them; the safe fief does not grow (econ at year 20 0.66 vs 0.72). The rush/boom trade in one switch. The runs of both together and skill 3 were stopped by the machine (memory) and not rerun.

**Open:** both switches together, and skill 3; secure only after the opening (it delays the first conquest); a topped-out neighbour sending men or gold to the COMING fief instead of its own hire; the Assign turn.

### #64 — Stepping through a game: the trace, and a capital that gave its gold away (Chris, 2026-11-17)

Chris: aggregates do not show the bottleneck; step through games fief by fief, season by season. `na1sim.trace FIEF SEED out.json` reuses `long_game.one` unchanged and records, at every player turn, the board (every fief's owner, men, gold, rice, wealth, loyalty, town, output, header, morale) and, for the fief moving, its state, own line, topped-out flag, the command and the rule that took it, its cheapest target (hold-sized send, shortfall, gold), and, when the empire is all SAFE, each target's blocker. A swimlane viewer (fiefs × seasons, coloured by command) was published as a private artifact from the session.

**The first game traced found a bug.** Owari s3001, skill 2: from 1577 to 1587 five fiefs, all SAFE, 1,400 → 4,755 men (Mikawa 1,920, short 0 against Shinano and Suruga), no attack, lost to a revolt. Every target's blocker was `capital`: the depot rule ran before the capital's own hire in `expand_policy`, so the interior capital (147 men, line 229-310, morale 204) sent its gold to the front every season and never hired, and `capital_ok` vetoed every attack. `expand.CAPITAL_FIRST` (`long_game --capital-first 1`, off so earlier results reproduce) hires to the capital line first. In the traced game the attacks resume (11 fiefs by 1581), then the capital is emptied to 0 and the empire falls apart by 1583 (not yet traced).

| 340 games, strike 8 | skill 1 | skill 2 | skill 3 |
|---|---|---|---|
| as committed | 164 | 40 | 0 |
| capital first | 166 (saved 7, lost 5) | 45 (12 / 7, z +1.1) | 0 |

A real fault, and a rare one: it decides about one game in thirty, so it is not the general mid-game stall.

**Open:** trace more stalled games (with the fix) to classify the stalls; the emptied capital in the fixed game; Chris's rush/boom frame, a per-fief return-on-investment choice each season between developing, closing the cheapest target's shortfall (with the back fiefs it creates), and sending the surplus to a growing fief, keyed on whether the empire is ahead of the largest rival.

### #63 — Staging toward a hold-sized strike works, and the gate is the whole empire's SAFE (Chris, 2026-11-17)

Chris: *mid to late game is generally where AIs stall, because the coordination to do large campaigns is harder; we can try staging.* #62 found the men beside the striker too few in 37% of stalled pairs, while the empire held hundreds over its lines.

**Staging** (`expand.STAGE`, `long_game --stage N`; off). Each season with everything SAFE and no campaign on, the empire picks one striker and target that the striker cannot take alone. The strike is sized so the survivors hold the prize's share line (as `--combine 1`), the striker's own line on top. The pool is every connected owned fief's men over its own line, counted out to `STAGE_ETA` 4 steps. The choice is the nearest pool, then the smallest shortfall, and it must pass `strike_ok`. The campaign is kept until the target falls, the plan breaks, or N seasons pass, re-sized to the target's men each season. Every other fief marches its spare men a step toward the striker; one with none to march Sends gold if the striker lacks the War gold; the striker hires the rest, keeping the War gold. `best_attack` makes the strike. This differs from #48's `STAGING` (always on, sized to win, re-picked each season). The tally has `stage` events.

| 340 games, strike 8, stage 8 | skill 1 | skill 2 | skill 3 |
|---|---|---|---|
| no staging (#62's base) | 164 | 40 | 0 |
| staging | 168 (saved 31, lost 27) | 39 (23 / 24) | 1 (1 / 0) |
| campaigns ended with the target taken | 1,041 of 1,325 (79%) | 761 of 1,145 (66%) | 141 of 244 (58%) |

**The mechanism works and the count does not move.** In the games both sides lose (peak 5+ fiefs at skill 2, 87 games), staging makes the middle game slightly worse: 10.6 attacks after year 15 against 12.1, and 8.7 won against 10.0. At skill 1, campaigns that reached their line sat stuck at the striker's turn for 2,115 fief-turns: **1,031 because another owned fief was not SAFE**, 795 in Summer (waiting), 265 rejected by `score`, 24 short of gold.

**The binding gate: the whole empire must be SAFE** (`best_attack`, `score`, `strike_plan`, `combine_plan`, `stage_plan` all ask it). The census (`safe_census.py` in the session scratchpad, 17 starts × 4 seeds, the strike-8 player, the first own turn of each attack season):

| fiefs held | 1 | 2-3 | 4-6 | 7-9 | 10-13 | 14-15 | 16-17 |
|---|---|---|---|---|---|---|---|
| all SAFE, skill 1 | 52% | 60% | 36% | 51% | 44% | 71% | 99% |
| all SAFE, skill 2 | 37% | 59% | 45% | 44% | 41% | ~70% | 92% |

Through the middle game, from 4 to 13 fiefs, **one or more fiefs is short in more than half the attack seasons**, and any one of them vetoes every attack anywhere in the empire. Under staging the share falls (skill 2, 3-8 fiefs: 24-42%), and only 7-20% of the unsafe fiefs are ones it drained in the last four seasons. Concentrating men on one striker raises the odds that some other fief is short. The rule dates from #48 (*a player who cannot hold one fief will not hold two*), written when empires were small.

**Open:** a local gate, where an attack must leave the fiefs it touches SAFE (the source, the prize, the fiefs whose borders change, the capital) and must not worsen any other fief, instead of requiring the whole empire SAFE; then staging and combining again under it; the rest of #62's open list.

### #62 — The mid-game stall: lost attacks do not feed the defender, the stall is the hold, and the adjacent pool is too small (Chris, 2026-11-17)

Chris: at 9 fiefs, back-line chances are target selection; the interesting lever is **2+ fiefs coordinating one attack**, where the men each holds above its hold line combine to reach the odds. And two kinds of combined attack: several fiefs on the same turn (turn order matters), or the same fief over several years (the enemy may recover faster).

**The season's mechanics** (sim, from the ROM): the command order is shuffled every season and the player sees who has acted (`game.command_pass`, `m.acted`); a Move lands at once (`expand.move_men`, effect_move $8CA5), so men moved into a fief that has not acted yet fight in its attack that season.

**The combined attack** (`expand.COMBINE`, `long_game --combine 1`; off). Only when no fief can attack alone: the owned fiefs beside a striker Move it the men they hold over their own line (`own_need`, with margin), before its turn, and `best_attack` makes the strike. `--combine 2` pools to the win line; `1` (`COMBINE_HOLD`) to the prize's hold line (survivors at its share line, by the keep table).

**Do lost attacks feed the defender?** `apply_conquest_outcome` ($E03C) garrisons the defender with both armies' survivors, win or lose, so the plan first assumed waves feed the target. Chris: *not if done right*: go in 100/0/0/0/0 so the battle ends with the commander's death and no men to capture (a unit goes at 0 men, $9D03; the battle ends when slot 0 is gone, $AB87); or keep the cavalry striker (it has bonuses the commander lacks) and *suicide the 1% leader after the cavalry is spent*. `skill_lab --split solo | sacrifice` (`strike.Charge(solo=, sacrifice=)`, `expand.SPLIT_MODE`) now also reports each lost battle's garrison change per man sent. 7 pairs × 10 seeds:

| win % (kept on a win) | skill 1 heavy / solo | skill 2 | skill 3 |
|---|---|---|---|
| 1.5× | 46% / **66%** | 4% / **26%** | 0% / **13%** |
| 2.0× | **100%** / 84% | 74% / 76% | 17% (0.24) / **43% (0.34)** |
| 2.5× | 100% / 100% | **100%** / 89% | **94%** / 73% |
| 3.0× | 100% / 100% | 100% / 100% | **100%** / 89% |

- **No lost battle fed the defender, under any split**: over 400 losses, the garrison fell by 0.37-0.58 men per man sent. Under the heavy split the striker dies before the commander, so the 1% is all that is left; **sacrifice is identical to heavy** to the digit (the switch never fires). So waves wear a target down, and the same fief over several years (Chris's second kind) is open.
- **Solo against heavy is a per-target, per-ratio choice**: solo wins far more under 2× (skill 3 at 2×: 43% against 17%), heavy is surer from 2.5×, and pairs split hard (Owari → Mikawa: solo 0/10 at every skill; Omi → Yamashiro, Settsu → Yamato, Iseshima → Iga: solo 10/10 at skill 3, where heavy wins 4, 0 and 3). Not yet traced why.

**The stall, measured** (8 stalled skill-2 games, years 22-34, 6+ fiefs held): the empire holds **465-1,475 men over its own lines and 6,000-18,000 gold** while the cheapest target needs 95-311 men. Not a shortage. With everything SAFE (62% of those seasons), of 372 fief-turns: 154 have no winning move within that fief's own war cap, **114 would leave the prize COMING** (beside a large rival), 29 leave another fief unsafe, 13 the capital short, 61 attack. **The stall is the hold, not the win.**

| 340 games, strike 8 | skill 1 | skill 2 | skill 3 | combined strikes (won), skill 1 / 2 / 3 |
|---|---|---|---|---|
| no combine | 164 | 40 | 0 | |
| combine to the win line | 171 | 43 | 0 | 82 (75) / 125 (101) / 21 (14) |
| combine to the hold line | 173 | 41 | 0 | 85 (81) / 138 (123) / 31 (21) |

**Neutral: it fires about once in the games that use it**, and three in four contributing moves do not become a strike that season. In the stalled seasons, of 645 striker-target pairs: **the adjacent pool is too small for 37%** (the spare men sit elsewhere in the empire), the striker has already acted for 20%, the striker could go alone for 11%, its gold is under the men to send for 8%, the line exceeds its header for 3%; 22% are feasible, and of those `score` passes two in three (the rest: another fief left unsafe, or the prize still COMING).

**Open:** bring the empire's spare men to the striker over several seasons (staging toward a hold-sized strike: #48's `STAGING` was measured worse at skill 1, before this objective existed) and its gold (a Send before the strike); why the striker so often reshapes first (`split_ready` → Assign spends its turn); solo or heavy chosen per target and ratio; the same fief over several years, now that a lost battle weakens the defender.

### #61 — Grow or strike: the economy has a floor, and a targeted strike beats a lower threshold (Chris, 2026-11-16)

Chris: at skill 3 the opponents outgrow us and we stagnate, so expand sooner by forgoing growth. *How much econ can we give up without putting us at risk?* Nail the principles at skill 1 first. It is context-sensitive: some fiefs can strike sooner because their neighbours are weak.

**The uniform dial: `--topped`** (hire the attack army before the economy is full; #58 swept it at skill 3 only). Skill 1, 340 games, 70 years; econ = the Economic Index per own fief over the AI's, median (**#156:** the index reads the player's fiefs low; the economy is the harvest):

| topped at | unified | alive at 6 | first conquest, year quartiles | econ, years 5 / 10 / 20 |
|---|---|---|---|---|
| 100% (#48's player) | 155 | 216 | 9 / 9 / 10 | 1.11 / 0.86 / 0.76 |
| 70% | 168 | 216 | 8 / 9 / 9 | 1.11 / 0.81 / 0.71 |
| 50% | 172 | 219 | 7 / 8 / 8 | 1.11 / 0.85 / 0.66 |
| 30% | **178** | 227 | 6 / 7 / 8 | 1.05 / 0.79 / 0.61 |
| 15% | 117 | 232 | 5 / 7 / 10 | 0.85 / 0.65 / 0.52 |
| 0% | 86 | 236 | 7 / 9 / 14 | 0.76 / 0.54 / 0.48 |

- **Tempo pays until a floor, then falls off a cliff.** About 8 unifications per year of earlier first conquest, down to roughly 0.6 of the AI's economy at year 20; then 178 → 117 in one step. At 0% even the first conquest comes later: an army without an economy cannot fund the War gold, and the men sit.
- **Survival and winning separate.** Alive at 6 rises all the way down (216 → 236); unification does not. Hiring everything makes you hard to kill and unable to win.
- **The metric is P(win), and the safe choice is the plateau, not the peak** (Chris: even with the fastest unification found by EV, % win argues for a safer approach). 168 / 172 / 178 are within noise at 340 games; the cliff at 15% is not. The edge moves with skill, the start, and shocks: plague halves a fief's men before anyone moves (#46: 7 of 38 one-fief deaths), and losing a fief is only fatal while you hold one. So the risky window belongs to the one-fief → two-fief step, and holding one fief longer is itself the exposure.

**The targeted dial: earliest-X strike hire** (`expand.STRIKE`, seasons; `long_game --strike 8`). Chris: *we know the growth rate of all neighbours and what we can afford; compare how quickly we could hire men to invade by time X, and decide grow vs hire by whatever makes X smallest. The targets are moving, but we can calculate lead.* Each season a fief that is not topped prices every enemy neighbour over N seasons, the neighbour's men growing at its observed slope (`record_men`, `growth`: the last 4 seasons), under two plans: **save** (hire the gold into men) and **grow** (give it to the peasants first; the gift pays from the first Fall after the next Summer mark reset). X is the first season the gold covers the hire to the line plus the War gold, the line being the men sent (fought_need on the projected garrison; with `HOLD`, enough that the survivors stand at the prize's share line) plus the fief's own gate. The fief follows whichever plan strikes sooner, ties to grow. The attacking fief need not be SAFE before (at skill 1 the opening sits COMING for about 9 years, under its own line, while every gold goes to the peasants; the line includes its gate, so hiring to it is how it gets SAFE). `--tol EARLY,LATE,YEARS` lets the conquered fief be left HUNTABLE or COMING (the rest stay SAFE) early.

**Banking deadlocked, and is gone** (Chris: *the player should not be banking at all; enough buys at max econ should either max his army or put it to a tolerable attack*). The first version let a short fief pass its season to bank gold. All five variants (SAFE with or without hold, HUNTABLE or COMING for 10 years, HUNTABLE always) unified only **107-123**, and the lord's death by age rose from 11 to 35-53. Traced on 8 games: the plan called a strike ready now for 30-55 seasons that `best_attack` never approved (the prize or the home left unsafe), and the fief sat on its gold. Those five rows measured the deadlock, not the tolerance. Now gold that cannot hire this season develops.

| 340 games, 70 years | unified | expanded | invaded | lord died | first conquest | econ, years 5 / 10 / 20 |
|---|---|---|---|---|---|---|
| skill 1, control | 155 | 205 | 163 | 11 | 9 / 9 / 10 | 1.11 / 0.86 / 0.76 |
| skill 1, strike 8 | **167** | 215 | 144 | 15 | 6 / 8 / 10 | 1.06 / 0.85 / **0.77** |
| skill 1, strike 8 + topped 30% | 161 | 219 | 150 | 18 | 6 / 7 / 8 | 1.04 / 0.78 / 0.62 |
| skill 1, tolerance only (HUNTABLE 10 years) | 154 | 205 | 162 | 13 | 9 / 9 / 10 | 1.11 / 0.87 / 0.78 |
| skill 2, control | 32 | 140 | 231 | 69 | 11 / 12 / 13 | 0.93 / 0.79 / 0.73 |
| skill 2, strike 8 | **47** | 163 | 209 | 76 | 9 / 12 / 13 | 0.92 / 0.82 / 0.73 |
| skill 3, control (#58's row: 1, 62) | 1 | 62 | 284 | 49 | 15 / 17 / 19 | 0.73 / 0.62 / 0.42 |
| skill 3, strike 8 | 0 | 79 | 271 | 62 | 14 / 16 / 19 | 0.73 / 0.62 / 0.52 |

- **Skill 1: the targeted strike matches the threshold and keeps the economy.** 167 against topped 30%'s 178 (not separated), but at 0.77 of the AI's economy at year 20 against 0.61: the same win rate, far from the cliff. It spends the economy only where a neighbour is soft. The two do not stack (161).
- **Skill 2: +15 unified (32 → 47), 23 more expanders, 22 fewer invasions,** economy unchanged. The fast quartile's first conquest comes two years sooner; the median does not move.
- **Skill 3: 17 more expanders and a better economy at year 20 (0.52 against 0.42), still no one finishes.** The median first conquest is still year 16. The race is lost by construction where a target's garrison grows faster than the gold can hire: no X exists inside the horizon.
- **Tolerance alone is neutral at skill 1** (154): the control rarely attacks before topping, so the window never binds.

**The safety check, and tolerance by fiefs held.** The planner now returns the soonest strike that `score` itself would pass (`strike_ok`: on today's map with the line's men and gold in hand; the prize within the tolerance, the rest SAFE, the capital's line, the rice shield), so a planned strike is one `best_attack` makes. `--tol EARLY,LATE,N` now keys on fiefs held (EARLY while fewer than N), not years (Chris: losing a fief is fatal only while you hold one). Chris's question: *do the games just take longer, or do we lose more?* Win year is years from the start, quartiles:

| strike 8, 340 games | skill 1 won | win year | invaded | lord died | skill 2 won | win year | invaded | lord died |
|---|---|---|---|---|---|---|---|---|
| control (no planner) | 155 | 21 / 24 / 27 | 163 | 11 | 32 | 28 / 33 / 37 | 231 | 69 |
| planner, no safety check | 167 | 18 / 20 / 25 | 144 | 15 | 47 | 26 / 30 / 34 | 209 | 76 |
| a: + safety check, SAFE | 164 | 18 / 21 / 24 | 147 | 17 | 40 | 25 / 28 / 34 | 211 | 80 |
| b: HUNTABLE at 1 fief | 167 | 19 / 21 / 24 | 150 | 10 | 37 | 28 / 31 / 37 | 212 | 80 |
| c: HUNTABLE at 1-2 fiefs | **179** | 19 / 22 / 25 | 139 | 10 | 38 | 27 / 31 / 35 | 216 | 78 |
| d: COMING at 1 fief | 167 | 19 / 21 / 24 | 150 | 10 | 37 | 28 / 31 / 37 | 212 | 80 |
| e: COMING at 1-2 fiefs | 175 | 18 / 21 / 25 | 142 | 11 | 41 | 28 / 30 / 36 | 212 | 76 |
| f: HUNTABLE always | 172 | 18 / 21 / 25 | 144 | 15 | 34 | 25 / 28 / 32 | 218 | 77 |

- **Neither.** No tolerance setting makes games longer (win years within a year of each other) or loses more (invasions 139-150 at skill 1, 211-218 at skill 2). As Chris had found before: above a minimum, the chance to win barely moves. Skill 1's best, HUNTABLE through the second fief, is +15 over SAFE, at the edge of the noise (about ±10 on paired seeds); skill 2 does not separate at all (34-41).
- **At the first step, COMING and HUNTABLE are the same game** (b = d, row for row, at both skills): the first prize is never left COMING when it is not already HUNTABLE.
- **The safety check costs nothing measurable** (164 vs 167, 40 vs 47, both inside the noise) and removes the class of plan that deadlocked; it stays.
- **Skill 2's losses are the clock and the invasion, not the risk setting**: about 80 lords die of age and the median win is year 28-31. Tolerance does not reach that.

**Why tolerance does not move outcomes: walking one start through the skills** (Chris: *the data shows it does not impact win % or game length, but why? Do we trade a fief over and over because we cannot hold, or are we missing a mechanism? Aggregates do not tell the whole story; tally key metrics so we can dig in*). `long_game` now returns a per-game tally: every real attack (`expand.CONQ`: won, the prize's state right after, fiefs held) and every owned fief lost (checked on each of our turns). Owari (Oda), 50 seeds, 70 years; churn = a conquest lost again within 4 seasons:

| Owari | won | attacks / game | fiefs lost / game | conquests left SAFE (churned) | left HUNTABLE or COMING (churned) | lord died |
|---|---|---|---|---|---|---|
| skill 1, control | 40 | 16.8 | 3.3 | 717 (2%) | 46 (9%) | 2 |
| skill 1, planner | 42 | 16.0 | 2.6 | 701 (1%) | 51 (16%) | 1 |
| skill 1, planner + HUNTABLE to 2 fiefs | 41 | 16.7 | 3.2 | 747 (2%) | 49 (8%) | 2 |
| skill 2, control | 11 | 14.2 | 5.2 | 523 (4%) | 95 (16%) | 16 |
| skill 2, planner | 18 | 15.2 | 5.2 | 566 (3%) | 93 (14%) | 15 |
| skill 2, planner + HUNTABLE to 2 fiefs | 15 | 13.9 | 4.3 | 522 (2%) | 90 (14%) | 22 |
| skill 3, control | 0 | 3.7 | 1.7 | 138 (4%) | 30 (10%) | 30 |
| skill 3, planner | 0 | 3.8 | 1.4 | 129 (1%) | 47 (13%) | 31 |
| skill 3, planner + HUNTABLE to 2 fiefs | 0 | 4.5 | 2.1 | 155 (4%) | 36 (31%) | 35 |

- **Not trading fiefs.** A SAFE conquest is lost again within a year 1-4% of the time; fiefs lost run 1.4-5.2 a game against 4-17 attacks.
- **The dial covers one or two attacks a game.** About 45 conquests in 50 games leave the player holding 2 fiefs and 50 holding 3; everything after (500-700) is at 4 or more, where "to 2 fiefs" has expired. The risky window is the opening step, a small share of a game's decisions.
- **The missing mechanism: the battle sets its own tolerance.** Conquests end HUNTABLE or COMING under every setting, the SAFE-only control included: 6% of them at skill 1, 15% at skill 2, 18% at skill 3, and those churn 8-31%. `score` forecasts the survivors from the keep table's mean; the battle map has a long low tail. Traced (Owari, skill 2, seed 3012): Mino → Omi 1580, 280 men against 112 (2.5×), forecast 142 survivors and SAFE, the battle left **55** and COMING, and the fief was gone the next season. The same game in 1572: 115 forecast, 111 left, HUNTABLE (a line-edge case). The dial being tuned is smaller than the risk the battle hands out uncontrolled, and the share rises with skill as the keep falls (#58's battle lab: 0.42 at 2.5× on skill 2, 0.19 on skill 3).
- **Skill 3 is not a risk problem.** 4 attacks a game against 16 at skill 1, and the lord dies of age in 30-35 of 50. The tempo wall again.

**Sizing for a bad battle: it fixes the churn and costs the tempo.** `skill_lab --quantiles --out keep_q.json` (30 seeds × 7 pairs, every won battle's kept share; the means reproduce #58's). Kept per man sent, q10 / q25 / median:

| ratio | skill 1 | skill 2 | skill 3 |
|---|---|---|---|
| 2.0× | 0.24 / 0.37 / 0.44 | 0.10 / 0.11 / 0.15 | 0.05 / 0.12 / 0.19 |
| 2.5× | 0.38 / 0.50 / 0.52 | 0.23 / 0.31 / 0.42 | 0.09 / 0.13 / 0.20 |
| 3.0× | 0.47 / 0.57 / 0.68 | 0.35 / 0.47 / 0.51 | 0.22 / 0.33 / 0.40 |
| 4.0× | 0.59 / 0.68 / 0.71 | 0.50 / 0.60 / 0.70 | 0.40 / 0.51 / 0.60 |

The old forecast was wrong twice at skill 2: the tail is wide, and even its mean was high (it divides the ratio by the skill scale and reads the skill-1 table: 0.51 at 2.5×, against a measured 0.41). `expand.KEEP_Q = q` (`long_game --keep-q`, off) prices the survivors, in `score`'s forecast and the planner's hold, at the lab's q-quantile for the game's skill. Every start, strike 8, SAFE:

| 340 games | won | expanded | invaded | first conquest | attacks / game | fiefs lost / game | conquests left non-SAFE | of those, lost within a year |
|---|---|---|---|---|---|---|---|---|
| skill 1, mean (as before) | 164 | 215 | 147 | 6 / 8 / 10 | 10.5 | 2.3 | 253 of 3310 (8%) | 13% |
| skill 1, median | 164 | 217 | 153 | 6 / 8 / 10 | 10.4 | 2.2 | 174 (5%) | 12% |
| skill 1, q25 | 175 | 216 | 141 | 6 / 8 / 10 | 10.0 | 1.4 | 111 (3%) | 8% |
| skill 1, q10 | 166 | 214 | 156 | 7 / 9 / 10 | 9.5 | 1.6 | 54 (2%) | 7% |
| skill 2, mean (as before) | **40** | 162 | 211 | 9 / 12 / 13 | 7.1 | 2.6 | 293 of 2069 (14%) | 15% |
| skill 2, median | 24 | 146 | 232 | 11 / 12 / 13 | 5.8 | 2.3 | 162 (9%) | 14% |
| skill 2, q25 | 30 | 144 | 234 | 11 / 12 / 13 | 5.4 | 1.8 | 79 (5%) | 11% |
| skill 2, q10 | 37 | 143 | 224 | 11 / 12 / 13 | 5.0 | 1.5 | 22 (1%) | 9% |

- **The mechanism is real and the fix works on it**: non-SAFE conquests fall 8% → 2% at skill 1 and 14% → 1% at skill 2; fiefs lost fall by about 40%.
- **Win rate does not follow.** Skill 1 does not separate (164-175). At skill 2 every honest pricing loses (24-37 against 40): the first conquest moves from year 9 to 11 in the fast quartile, 16-19 fewer starts ever expand, and 13-23 more are invaded. An attack sized to hold through a bad battle is one the opening cannot afford yet.
- **So the optimistic forecast was a risk tolerance, and a good one.** Chris's reading, measured: a low-odds conquest still pays, because a fief lost a year later costs the rebalancing of everyone around it too, while a year of waiting costs tempo the opponents use to grow. Across #61 one quantity tracks the outcome: when the first conquest comes earlier (topped down to 30%, the planner), the win rate rises; when it comes later (topped 0%, banking, honest sizing), it falls. Holding what you take is second-order while the opening is open. `KEEP_Q` stays off; the table stays as the instrument.

**The tempo reading, tested: it is a deadline, and missing it leads to a mid-game stall** (first written as "the deadline is the lord's life"; corrected below). Every #61 run (25 configs × 340 games at skill 1, 12 at skill 2; the same starts and seeds), three cuts, each controlling more:

- **Pooled, P(win | first conquest year), skill 1:** ≤5 years 74%, 6-7 77%, 8-9 76%, 10-12 72%, **13-16 44%, 17+ 24%**, never 0% (3,158 of 8,500 games never expand). Flat, then a cliff.
- **Within each start** (first conquest at or before that start's median vs after): skill 1, 76% vs 65%, early ahead on 12 of 15 starts; skill 2, 27% vs 15%, 10 of 12.
- **Paired** (the same start and seed under two configs whose first conquests differ by 2+ years):

| | pairs | earlier won | later won |
|---|---|---|---|
| skill 1, both by year 12 | 20,996 | 75% | 76% |
| skill 1, the later one after year 12 | 8,352 | 72% | **34%** |
| skill 1, both after 12 | 610 | 49% | 15% |
| skill 2, both by year 12 | 1,710 | 29% | 34% |
| skill 2, the later one after year 12 | 1,537 | 22% | **13%** |
| skill 2, both after 12 | 177 | 16% | 2% |

**Earlier buys nothing before about year 12 (at skill 2 rushing costs a little); missing it halves the win rate or worse.** How the expanders lose:

| | games | won | lord died | invaded | losers' median peak / end year |
|---|---|---|---|---|---|
| skill 1, first conquest by year 12 | 4,807 | 75% | 8% | 15% | 10 fiefs / year 28 |
| skill 1, after year 12 | 535 | 35% | **38%** | 20% | 7 / 37 |
| skill 2, by year 12 | 1,353 | 28% | **43%** | 27% | 9 / 35 |
| skill 2, after year 12 | 546 | 12% | 59% | 27% | 9 / 37 |

Invasion barely moves; the lord dying of age is what a late opening buys (8% → 38% at skill 1), and at skill 2 even punctual expanders die of age 43% of the time.

**Age ends those games; it does not decide them (Chris: age is a hard cap, but it cannot force an earlier start. The cliff caps how early anyone can strike, and if a 41-year-old can start early, so can a 20-year-old. A time clock might justify more risk, but we already know the minimum).** Checked: these are old-age deaths (`natural_death`: health 0, or the roll from age 70; starting health is 65-109 and falls about 1.35 a year with the capital's plague, so health never runs out first; Fief 5, starting at age 20, dies in years 51-54). Across every #61 run, **1,390 of the 1,417 expanders lost to the lord's death were 69 or older** at their last yearly row. The 27 earlier deaths are health reaching 0 (Chris asked about AI ninjas and sickness: Appendix D has the AI's ninja sweep as economic harassment whose rare all-miss fallback chips the daimyo's Charisma or Health by rng(0-4), and illness flags the lord weak without taking health, so those, and the capital's plague, are the candidates for the 2%). Mind the trap: "lord died" is also logged for 3,224 *winners* (after unification the yearly rows stop and the reader plays on until the lord dies), so cut by won first. Young lords die of age too (skill 2: 33% of age-15 expanders, 51% of age-20), so these are games that ran 40-50 years without finishing. The expanders lost to the lord's death:

| | games | peak, reached in | held at death | rivals left | death year |
|---|---|---|---|---|---|
| skill 1 | 604 | 9 fiefs, year 29 | 7 of 17 | 3 | 40 |
| skill 2 | 905 | 9 fiefs, year 32 | 7 of 17 | 4 | 40 |

They reach half the map, stall against three or four consolidated rivals, slide back, and the clock ends it. The year-12 deadline predicts who stalls (a late opening meets bigger rivals); it is not a lifespan race, so the opening's policy stays "as early as the economy floor allows" at every age. What is missing is the mid-game: the expander attacks one fief from one fief, and that stops working against a few large neighbours. This is the original complaint (*the opponents grow faster than us, so we stagnate*), placed: it is the mid-game, not the opening.

**Open (next session): the mid-game war against consolidated rivals,** measured on the stalled games (peak about 9 fiefs, 3-4 rivals left). Chris: two kinds of combined attack. **(1) Several fiefs on the same turn**: the order in which fiefs act within a season matters. **(2) The same fief over several years**: you need not win on the first try, but the enemy may recover faster than you. A time-clock risk dial only after that; size by quantile only after the opening (the late game, where Chris expects holding to matter); count the targets with no X at skill 3 (how often the race is lost before it starts); and the general fix for skill 3, raising our side of the race: men from several fiefs into one attack, the multi-turn war (#59), the back-line economy (#60).

### #60 — The pocket planner: the map has pockets, the greedy expander already finds them, and the opening is the wall (Chris, 2026-11-16)

Chris: a planner that looks far enough ahead to see whether conquest can make **pockets** of fiefs with no enemy neighbour, so the army can focus on one front (#59's open thread).

**The map, read statically** (`py -3.14 -m na1sim.pockets table | walks | trace`). Every start can reach back line, but it takes 3-5 conquests. Best case is the Kinki corner: Settsu, Yamato, Yamashiro, Iga, then Omi or Iseshima gives 4 interior fiefs behind a 2-fief front facing 3 rivals. Noto/Kaga and the east get there in 4-5. The adjacency matrix A has no zero entry from **A⁵** (the diameter is 5; triangles such as Mino-Omi-Iseshima make the map non-bipartite). Its row sums and its top eigenvector (λ ≈ 4.59) rank exposure: Mino 1.00 and Shinano 0.88 at the top, Settsu 0.15 and Noto 0.13 at the bottom. The unique 5-walk Noto ↔ Settsu is the one 1 in A⁵.

**Chris's correction: hubs are strong owned, weak alone.** Holding Kaga, Shinano and Echigo, then taking Musashi, Suruga, Mikawa and Noto, adds a back fief with every conquest while the front stays at 3 fiefs (Kaga, Shinano, Mikawa) and the enemies faced fall from 7 to 4. It works because `share_line` charges a fief the men for its **largest** enemy neighbour, not the sum: a hub facing three rivals pays one garrison and covers the borders of everything behind it. Degree is a liability for a one-fief start (the opening) and an asset inside an empire. Centrality ranks how hard a fief is to hold alone, not what it is worth to own.

**The planner** (`expand.POCKET`, off; `long_game --pocket N`). Each season it lists every connected empire within N conquests and prices each in men per back-line fief gained: the men to take it (`fought_need`, skill-aware) plus the change in the army bill, over the interior fiefs gained. The cheapest is the goal, sticky unless a new one is 25% cheaper (`POCKET_KEEP`). `best_attack` attacks only goal fiefs (`--pocket-strict 0`: the greedy pick while none is ready), and `campaign` stages toward it. `--line` forces an opening line (nothing else is attacked until it is done or broken). `long_game` now sets `POCKET` on every job: the process pool reuses workers, so a setting could leak between jobs (no earlier run was affected).

**Skill 3** (340 games, 20 seeds, 70 years, all with gate hire; the control reproduces #59's row exactly):

| | expanded | peak ≥ 10 | unified | economy, yours / AI's per fief, years 5 / 10 / 20 |
|---|---|---|---|---|
| gate hire (#59) | 116 | 10 | 0 | 0.58 / 0.51 / 0.37 |
| + pocket 4, strict | 109 | 6 | 1 | 0.58 / 0.51 / 0.34 |
| + pocket 4, greedy fallback | 116 | 14 | 1 | 0.58 / 0.51 / 0.36 |
| + pocket 4 + staging | 109 | 9 | 0 | 0.58 / 0.51 / 0.34 |

Neutral, because there is nothing to plan with: **only 4 of 340 games hold a second fief by year 10**, the median first conquest is year 19 (quartiles 17 / 19 / 23), and no game has an interior fief before year 20. The one-fief player sits under its own army bill until about year 13 (median men vs bill: 96 / 116 at year 3, 120 / 165 at year 9, 162 / 199 at year 12) while the AI's garrisons grow. Opening lines raced from Echigo, Shinano and Kaga (60 seeds) change nothing before the first conquest (year 17-24 in every line); Honganji is dead whatever the line (1 of 60 alive at year 6).

**Skill 2, where the first conquest comes at year 13** (`pockets race 2`). On seeds 3000-3059, Chris's trio line Echigo → Kaga → Shinano led with 11 unified against greedy's 6. **On 200 fresh seeds (3060-3259) it did not hold:**

| Echigo, unless noted | peak ≥ 10 | unified | back line at year 30 | invasion deaths |
|---|---|---|---|---|
| greedy | 87 | 48 | 3.9 | 83 |
| pocket planner | 89 | 46 | 4.0 | 83 |
| Shinano only | 85 | 50 | 3.4 | 84 |
| Kaga → Shinano | 82 | 39 | 3.6 | 103 |
| Shinano → Kaga (hub first) | 75 | 38 | 2.9 | 97 |
| Shinano start, greedy | 53 | 16 | 2.3 | 59 |
| Shinano start, pocket planner | 58 | 17 | 2.8 | 64 |

- **The planner ties the greedy expander** (46 vs 48, 17 vs 16). The greedy expander was never blind to shape: `score` ranks a move by the interior fiefs it creates first, and `LOOKAHEAD` adds a second conquest priced by the army bill. On a 17-fief map with diameter 5, 1-2 conquests of shape plus "attack whatever is ready and SAFE" catch what 4 conquests do.
- **A forced two-step line costs about 10 unifications in 200,** mostly through invasion: waiting on one target while the neighbours grow. Hub first was worst in both samples (Chris doubted "hub first" too), but weakly against the noise; at about 50 unified in 200, lines within ±10 are not separated.

So the planner's horizon is not the bottleneck. What separates outcomes is tempo: being able to strike as soon as something is takeable. At skill 3 that is the one-fief opening, the same wall as #58-#59.

**Open:** the opening tempo (what lets a one-fief player strike before year ~10 at skills 2-3: hire to the attack and accept being huntable for a few seasons?); the multi-fief, multi-turn late war (#59).

### #59 — Gate hire at skill 3: it saves openings and costs the economy, and the economy is the wall (Chris, 2026-11-13)

Chris: hire before the economy tops out, but *top-out is probably too long, and ASAP might be too short*; and *be conscious that our economy does not stall: if your economy recovers slower than your enemy, this stalls too*. (On the late war's gold: a capped fief cannot even be sent gold, so the answer is attacking from several fiefs or over several turns; you do not have to win on the first try. Not built yet.)

**The rule** (`expand.GATE_HIRE`, off by default; `long_game --gate-hire 1`): a fief that is not topped and is under its gate line (`own_need`: the share line with margin, the capital's line) hires toward that line with at most `ARMY_SHARE` (half) of its gold, and otherwise develops as before. The attack army still waits for the topped economy. **The instrument:** `long_game`'s yearly rows now carry Chris's Economic Index, ∛(town·output·wealth), per own fief and per AI fief.

| 340 games (every start, 20 seeds, 70 years) | alive at 6 | expanded | peak ≥ 10 | unified | men at year 8 | economy, yours / AI's per fief, years 5 / 10 / 20 |
|---|---|---|---|---|---|---|
| skill 1, the #48 player | 216 | 205 | 184 | 155 | 291 | 1.10 / 0.86 / 0.76 |
| skill 3, skill-aware attacks (#58) | 133 | 62 | 4 | 1 | 78 | 0.71 / 0.59 / 0.46 |
| skill 3 + gate hire | **172** | **116** | 10 | 0 | 109 | 0.58 / 0.51 / **0.37** |
| skill 3 + gate hire, topped at 70% | 172 | 116 | 4 | 0 | 109 | 0.58 / 0.51 / 0.34 |

- **Gate hire saves 39 openings** and nearly doubles expansion. It runs before the reader's fallback, so it does reach the opening (#58's "none of these knobs reach it" was true of the attack and topping knobs only).
- **It costs the economy**, as Chris warned: by year 20 your fiefs are at 0.37 of the AI's, from 0.46. The gold that holds the gates did not develop.
- **The economy is the wall at skill 3.** (**#156:** read with the Economic Index, which scores the player's peasant-shortcut fiefs low and the AI's town and output high; under the harvest the #151 preset's fiefs out-harvest the AI's from year 2, about twice from year 5.) Without gate hire you start at 0.71 of the AI's per fief and slide to 0.46; at skill 1 you start ahead (1.10) and drift to 0.76. Every develop gain is × (6 − skill) on the player's √ curve (`$8814`-`$89EE`), and the AI's cascade does not pay it. Neither topping earlier nor holding the gates sooner can close a gap that opens from year 5.

The skill-1 control reproduces 155 exactly. (Checked: the AI's town and output grow through `effect_send` at $B3FB / $B4B7, a clamped one-for-one transfer of surplus gold with no √ and no skill term.)

**The skill wall (Chris).** *The game relies on human advantages to carry logical play.* The skill dial removes them one by one: your units' battle strength 100% → 70% ($9CF4), the morale hit per exchange 5 vs 1 → 3 vs 3 ($9FEE), your develop multiplier ×5 → ×3, the AI's stats +5 → +15 ($83E2). At skill 1 those edges carry a greedy expander to unification in about half the games; at skill 3 they are gone. Grant is no way round: the AI's develop path is the AI's alone, and the Grant states are a few fixed choices. **The greedy expander has met its limits.** What is left is shape: targeted expansion that turns your own fiefs into back line (no enemy neighbour, no army, all the gold into the economy), so a few interior fiefs out-develop the AI 2:1 even on the cut curve. `army_bill` already prices a back-line fief at 0, but `best_attack` picks by what is winnable now, not by what it makes interior; the planner (`expand.PLANNER`, neutral at skill 1 where the game is saturated) is the natural home for that objective, untried at skill 3. Then the multi-fief, multi-turn attack for the late war.

### #58 — Skill 3, the predictors checked: the attack odds were skill-blind, and the hire rule waits a decade (Chris, 2026-11-13)

Chris: look whether any gates change at skill 3 (*they should still move*), whether the predictors miss something that can be avoided, and whether the attack choice can be tuned so the game does not stall.

**Every `skill_level` read in the ROM**, against the sim. About 25 sites; the battle engine (`tactical.py`) and the AI (VM) carry them all. The ones that move expansion:
- **`$9CF4`: every human unit's battle strength × (115 − 15·skill)%** (AI units 100%): 100, 85, 70, 55, 40% at skills 1-5. The largest, and the one the predictor missed.
- `$9FEE`, the morale hit per exchange: a human side 6 − skill, an AI side skill (5 vs 1 at skill 1, 3 vs 3 at skill 3).
- Develop gains × (6 − skill) (`$8814`-`$89EE`, `$D8E9`): your economy builds at 3/5 of the skill-1 rate. The AI recruits on (skill + 3)/10 of turns (`$B519`), 60% at skill 3.
- **The gates do not move against you.** The AI's commit (`$9505`) is ratio − 10 − rng(3·skill) > 60 (higher skill, slightly *less* eager) and the pick line (`$952E`) is a men share over 47 with no skill term, as `reaction.GRUDGE` has it. "Past its gates" means the same at every skill.

**The miss: the expander's attack odds.** It prices a fought attack as a win at `CHARGE_NEED` 2.0× the defender's men ("~90%") and keeps `CHARGE_KEEP` of the men, from #48's replays at skill 1. `na1sim.skill_lab` fights the same attacks (7 attacker/target pairs, 20 seeds, the doctrine's Assign and charge) at each skill:

| ratio | skill 1 win / kept | skill 2 | skill 3 |
|---|---|---|---|
| 1.5× | 44% / .18 | 4% / .08 | 0% |
| **2.0×** | **100%** / .44 | 76% / .18 | **21%** / .20 |
| 2.5× | 100% / .53 | 100% / .42 | 97% / .19 |
| 3.0× | 100% / .66 | 100% / .51 | 100% / .42 |
| 4.0× | 100% / .72 | 100% / .68 | 100% / .58 |

At skill 3 the expander attacked at 2.0× believing 90% and lost four in five. **Fix** (`expand.SKILL_AWARE`, on; a no-op at skill 1): the need × 100/(115 − 15·skill), from the ROM site, not a fit (2.0, 2.35, 2.86×), and the keep read at the effective ratio. It moved little: 1 of 340 unified (Asai), 286 attacks instead of 352, 62 expanded instead of 63.

**The stall: the hire rule.** The survivors' armies sit at 74-78 men for 8-10 years while the men their gates need climb from about 100 to 200+. The expander buys men only once a fief is topped ((wealth + loyalty)/2 ≥ header, `expand.capped`), and at 3/5 the gift gain that takes about a decade. Topping earlier (`--topped`):

| skill 3, 340 games | expanded | peak ≥ 10 fiefs | attacks | median men at year 8 | unified |
|---|---|---|---|---|---|
| skill-aware, topped 100% | 62 | 4 | 286 | 78 | 1 |
| topped 70% | 74 | 10 | 467 | 78 | 0 |
| topped 50% | 85 | 7 | 428 | 168 | 0 |

More expand and the armies double, but no one finishes: the lords still die of age (33-56 years) part way. **Alive at 3 and 6 years is 173 and 133 in all four runs:** the opening (the reader's policy) decides every early death and none of these knobs reach it, so the five weak starts stay at zero.

**Open:** an opening tuned for skill 3 (it was tuned at skill 1, #45-#47); a skill-aware hire rule (buy men by the gate's need, not by a topped economy); and the late war's gold, since War costs a gold per man sent and 2.86× the AI's year-20 garrisons is more gold than a fief holds. Defence costs more too (your garrison fights at 70%), but the gates keep you from being picked, so that is the ev odds table's problem (`odds_f8.json`, measured at skill 1), not the expander's.

### #57 — Skill 3, where assassination stops working: the game is playable, but no one finishes it (Chris, 2026-11-13)

Chris: skill 3 is where assassinate does not work (#56: the chain collapses to at most 5 fiefs). *Can one actually play the game at this point, or has the difficulty spiked so nothing is possible?* And Saito's ev player, which he guessed is dead at this level.

**Setup.** `long_game` gained `--skill` and `--ev` (#48's tuned weak-start opening as `expand.BASE`: the ev player with riots priced while holding one fief, then the reader; it had not been committed). Checked first at skill 1 on Saito, 300 seeds, 40 years: ev 11 unified, alive 27 / 24 at 3 / 6 years, 22 expanded; reader 5, 17 / 16, 13. #48 had 13, 29 / 27, 23 and 6, 16 / 15, 12, so the setup reproduces. The #48 player is not retuned for skill 3.

**Every start, skill 3** (20 seeds, 3000-3019, 70 years, all battles fought, merchant rolled; skill 1 on the same seeds: 155 of 340 unified):

| | skill 1 | skill 3 |
|---|---|---|
| never hold a second fief | 137* | 277 |
| expanded | 203* | 63 |
| unified | 155 (#53, these seeds and settings) | **0** |

\* from #48's planner study on 340 games, a different run (186 of its 203 expanders unified); not rerun here.

- **Playable, not winnable.** Half the starts are alive at year 3 (173 of 340) and 133 at year 6. Miyoshi (20 / 17), Oda (18 / 17), Kitabatake, Takeda and Asai survive the opening as well as at skill 1. But 49 of the 63 expanders end with **the lord dying of age** (years 33-56), holding a median of 4 fiefs. The best reached 16 of 17 (Asai, seed 3000, invaded at year 48), then 12, 11 and 10. The difficulty does not shut the game; it slows conquest until the clock (the lord's life) runs out.
- **The weak starts are gone.** Hatakeyama, Honganji, Saito, Tsutsui and Rokkaku: 0 alive at year 3 in 100 games.
- **Saito with the ev opening, skill 3** (300 seeds, 40 years): 7 alive at 3 years, 5 at 6, **none expands**; invasion 273, revolt 27. Chris guessed it: dead.

Read with #56: skill 1 is where the exploit takes the map and the honest player unifies in about half the games; skill 3 is where neither works and the strong starts can only hold on. A retuned player (earlier attacks, a faster economy) is the open question: whether the limit at skill 3 is the policy or the game.

### #56 — The assassinate-and-buy chain: who sits nearest the vulnerable fiefs (Chris, 2026-11-13)

Chris: *if you win the fief, you can then chain it to another connected fief, so it is about finding all the vulnerable ones, and who sits near them, more than actual play.* A static read of the map (`py -3.14 -m na1sim.chain`), not a game. The AI's own wars are left out, so this is the upper bound of the pure line.

**The rules it chains:** the kill is not limited by the map ("Send where" takes any fief), but the purchase is: only the owners bordering a dead fief bid, and with fewer than two of them a new lord is seated (#55). Each fief you hold gets its own command every season, and the ninja carries your lord's stats from any of them, so every fief bought is another assassin next season. Order matters: a fief must be bought while someone else still borders it. Noto borders only Kaga, so only a Noto start can ever buy it. The chain buys what is about to close first, then the bigger garrison, and never kills what it cannot buy.

**Results** (killable = a certain kill on the first try, Luck gate open at its mean):
- **Perfect roll (109/109/109), skill 1:** from Echigo, Mikawa or Shinano, **11 of 17 fiefs and 577 men in 5-6 seasons** (about 18 gold of ninjas plus the bids). The best starts are the three lords no roll can kill. Playing one of them removes an untouchable rival, and the other two, Miyoshi (79%), Anekoji (15%) and Noto are all that is left. Every central start (Owari, Settsu, Hida, Noto) reaches 9 fiefs, the rest 8. Musashi and Suruga are boxed in by Uesugi and Takeda and reach 2.
- **Skill 2, the same roll:** at most **5 fiefs** (Omi or Iseshima: Yamashiro, Iga, Yamato, Mino). Most starts reach 1-3. Skill 3 is the same shape. The +5·skill on the AI's Cha and IQ is what breaks the chain.
- **A 95s roll at skill 1, kill at ≥ 90%:** 8 fiefs from Echizen, Hida or Shinano in 3-5 seasons.

So the exploit is a skill-1 game: roll high, sit next to the soft middle (Mino, Omi, Iseshima, Yamato, Yamashiro, Iga, Echizen, Kaga, Saito's and Asai's lands), and in about a year and a half own two thirds of the map, garrisons included, without a battle. Chris: *out of the spirit of good play*. This is a map of the exploit, not a policy for the player.

### #55 — Assassination priced: three fixed gates and one Charisma roll, and a landed hit always kills (Chris, 2026-11-13)

Chris: assassination is the one that is OP and decides games on a die roll; price it as expected cost by circumstance (sometimes too dear, sometimes impossible). The last of the unused verbs (#49-#54).

**The rules** (`effect_ninja_sabotage` $A2D2 → `ninja_mission_resolve_vs_defender` $918D), in order:
1. The target fief must be a daimyo's **capital** ($A349: else "The daimyo is out", nothing spent) and run by the AI ($9192: `ai_state` 0, so a human's fiefs are immune; the AI never assassinates anyway, #1).
2. **Luck gate** ($A36C): target Luck < your Luck + 30. A fixed compare, as in #50.
3. **Contest** ($91A2): target Cha + IQ ≤ your Cha + IQ. Also fixed.
4. **Counterattack** ($91D5): target Cha − rng(10·skill) > your Cha − rng(10·skill). Your lord loses rng(health/2)+1 health and 1 Charisma. The target is untouched.
5. Otherwise the hit lands and **kills**. At $9293 the test is `230 > health` (`cmp_sgt` is regA > regB, ch.8), so any landed hit that is not a counter sets health to 0, and `find_fiefs_of_owner` empties the faction. The `rng(health)+1` deduction before it only matters on a counter.
- The empty-fief defensive roll ($9213, men ≤ rng(10)+1) blocks only if rng(Luck/100) ≠ 0, which needs Luck ≥ 200. It never blocks, so **the ninja count never matters**: one ninja does it, at (rate + 9)/10 gold, 1-2 in 1560. A failure at gate 2 or 3 costs 1 Charisma, as in #50.

**The cost of a success, every variable** (`na1sim.assassin.cost_of_success`). Inputs: your Cha *C*, IQ *I*, Luck *L*, health *H*; the target's Cha *c*, IQ *i*, Luck *l* (ROM table + 5·skill, below); the difficulty *s*; the year *y*.

- **Gates** (no die): *l* < *L* + 30, and *c* + *i* ≤ *C* + *I*. Shut, and every try costs a try's gold and 1 Cha for nothing.
- **Kill chance per try:** *p* = 1 − *P*<sub>counter</sub>, with *n* = 10·*s* and *d* = *C* − *c*:

  | *d* | *P*<sub>counter</sub> |
  |---|---|
  | *d* ≥ *n* − 1 | 0 (a certain kill) |
  | 0 ≤ *d* < *n* − 1 | (*n* − *d* − 1)(*n* − *d*) / 2*n*² |
  | −*n* < *d* < 0 | 1 − (*n* + *d*)(*n* + *d* + 1) / 2*n*² |
  | *d* ≤ −*n* | 1 (never) |

  (Checked against enumeration for skills 1-5 and every *d*.) At equal Charisma the kill is (*n* + 1)/2*n*: 55% at skill 1, 52.5% at 2, 51.7% at 3. Each point of Charisma moves it most near *d* = 0, and a lead of *n* − 1 makes it certain.
- **What a try costs:** one season command, and one ninja's gold, (rate + 9) // 10 with rate = (rng(101) + 10(*y* − 1560) + 4) // 4: on average 1.8 gold in 1560, 3.0 in 1565, 4.2 in 1570, 6.8 in 1580, 9.2 in 1590.
- **What a counter costs** (probability 1 − *p*): rng(*H*/2) + 1 of your lord's health, on average (*H*//2 + 1)/2, about 23 for *H* = 90, and 1 Charisma. The lost point lowers *d* for the next try and can shut the contest (*C* + *I* − 1 < *c* + *i*).
- **The campaign** (try each season until the kill or the contest shuts): P(kill ever), expected tries, gold, health and Charisma lost follow from the recursion on (*C*, *H*). Without the Charisma loss it would be geometric: 1/*p* tries, (1 − *p*)/*p* counters.

Examples (your 109/109, health 90, skill 2, 1560): Saito, Hatakeyama, Honganji 1 try, 1.8 gold, nothing lost; Hojo 1.1 tries, 2 gold, 2 health; Miyoshi 43% a try, 96% ever, 3 tries, 5.4 gold, 26 health, 2 Cha; Anekoji 14% a try, 23% ever (the contest shuts after about two counters), 33 health. At 90/90, skill 3, 1570: Honganji 36% a try, 88% ever, 11.5 gold and 28 health; nine lords shut.

**This overturns #1's "attrition, about two hits"**: there is no attrition. Checked in the cartridge (`tools/na1_play.py`, Oda 1560, the player's stats written into his record, one ninja, mission 4, seeded at the mission prompt):

| case | prediction | cartridge |
|---|---|---|
| you 109/109 vs Saito (Cha 36, skill 1), a counter impossible | kill every time, in one hit | 30/30 dead, health 101 → 0, "Fief 9 lost its leader" |
| you Cha 36 vs Saito, d = 0 | 55% kill | 14/30 kill, 16 counter (your health −2..−30, Cha −1, Saito untouched) |
| you 109/109 vs Miyoshi (Cha 112), skill 2 | 38% kill | 27/60 (z ≈ 1.1) |
| you 109/109 vs Anekoji (Cha 115), skill 1 | 10% kill | 0/20 (P = 12%), all counters |
| you 68+64 = 132 vs Saito 36+97 = 133 | contest lost | 20/20 "Your ninja failed", Cha −1, 1 gold |
| you 218 vs Uesugi 235 | contest lost | 20/20 failed |

**The AI's lords are stronger than `17Diamyo.txt` by 5·skill.** In the cartridge their health, Drive, Luck, Charisma and IQ are the ROM table ($D5xx, which the file matches) + 5 at skill 1, + 15 at 3, + 25 at 5 (`apply_scenario_starting_stat_boosts` $83E2, AI fiefs only; the sim already runs it on the VM). Luck then drifts rng(11) − 5 every season (`drift_daimyo_luck` $A2ED). The player's lord gets no boost: each of his five stats is rolled rng(50)+60, re-rollable without limit ($85FC).

**The price by circumstance** (`py -3.14 -m na1sim.assassin`; your Cha/IQ/Luck as rolled, AI at ROM + 5·skill, Oda left out):

| you (Cha/IQ/Luck) | skill | contest lost | certain (100% first try) | a die roll |
|---|---|---|---|---|
| 109/109/109 | 1 | Uesugi, Tokugawa, Takeda | 12 lords | Miyoshi 79%, Anekoji 15% |
| 109/109/109 | 2 | Uesugi, Tokugawa, Takeda | 8 | Hojo, Imagawa 91%, Asakura 98%, Kitabatake 96%, Miyoshi 43%, Anekoji 14% |
| 109/109/109 | 3 | + Hojo, Anekoji | 6 | Honganji 87%, Asai 85%, Asakura 79%, Kitabatake 77%, Imagawa 69%, Miyoshi 31% |
| 95/95/95 | 1 | 8 lords | 6 | Kitabatake 90%, Imagawa 72% |
| 85/85/85 | 2 | 10 lords | 4 (Hatakeyama, Saito, Tsutsui, Ashikaga) | Rokkaku 98%, Honganji 30% |

- **The cost is one command and a gold or two.** No men, no rice, no risk to your fief. The only real price is in a counter: your lord's health (rng(health/2)+1, which raises his death roll, `rng(300) < age − 10 − health/4`) and a Charisma point, which can close the contest for the next try.
- **"Impossible" is the contest, and the roll screen decides it.** Uesugi, Tokugawa and Takeda carry Cha + IQ of 233-245 at skill 1, above any roll (218 at most), so they can never be assassinated. Everyone else is reachable by a lord who re-rolls for Cha + IQ, and against most of them it is not a die roll at all: when your Cha is 10·skill or more above theirs, the counter is impossible and the kill is certain.
- **Difficulty is the armour.** Every skill level adds 5 to the AI's Charisma and IQ and widens the counter roll, so the list of certain kills shrinks from 12 (skill 1) to 6 (skill 3) for a perfect roll, and to 4 by skill 2 for an 85s lord.
- **What a kill buys:** every fief of the faction, **army intact**. `neutralize_fief` $E459 sets `ai_state` 255, clears the capital flag, resets tax to 20 and the arms record, and leaves the fief record (men, rice, gold, town, dams) untouched. At the next period each is auctioned to its neighbours (`auction_ownerless_fief_to_bidders` $8C75; appendix-formulas §10). An AI bids only if its gold beats the current bid, and then rng(its gold), which can be 0; the winner pays the last bid made. So when the neighbours are broke a fief with its garrison goes for 1 gold. Fewer than two neighbouring owners, or no bid, and a new lord is seated instead. Chris: *for almost nothing you get an entire fief with the army intact*. This is the TAS and speedrun line: start among weak lords, roll high, assassinate, and buy their land early. He reads it as an exploit of known mechanics, outside the spirit of good play: the battle that should price that army never happens.

**Verdict (Chris):** *yup, OP*. Not in the player: he is not comfortable playing with it. The formula above is what he wanted priced. Left open, as a curiosity: how fast a game goes with it (the #48 player with an assassinate-first policy on `long_game`; the sim has no assassination verb, and its `natural_death` empties fiefs without the auction). Caveat: the Luck column assumes the gate at its mean; with the ±5 seasonal drift a lord within 10 of your Luck + 30 is open some seasons and shut in others.

### #54 — Loans priced: an advance on the next harvest, and the turn it costs is the price (Chris, 2026-11-13)

Chris: *the same investment problem any CAPM planner would do: is the rate of growth from the extra gold higher than the interest?* And: *the √ is the killer here again.*

**The rules** (bank 1): `effect_loan` $9F04 refuses with the treasury full (gold ≥ header) or debt at the town; the most it lends is min((town − debt)·10/(loan_rate + 10), header − gold). `effect_take_loan` $8B40 adds ⌈(loan_rate + 10)·N/10⌉ to debt, a **one-time fee of 10-100%** (loan_rate rolled 1-10 a year, nudged +2 per loan; no running interest). The harvest (`$A2C5`) takes **all the gold up to the debt before the upkeep**. It is a Trade service, so it needs the merchant (#53). At the most it lends, the debt lands at about the town whatever the rate; a bad rate only lends less against it. On the opening boards (skill 1, seed 3000): 15-75 gold, 12-62 men at that year's 1.2 gold.

**As an investment** (the opening board, borrow the most and give it to the peasants, the first Fall's extra harvest at rice 1.8): 6-10× the fee at rate 1, about 1× at rate 10, before two corrections that both cut it. (1) The √: a gift's gain is amount·(6 − skill)/√((stat + partner)/2 + amount), so borrowed gold added to one's own lands at the top of the curve (Hatakeyama: his 43 gold about 0.6 a point a gold, the loan's 27 on top about 0.37). (2) The timing: the Summer marks are copied before the Summer command (below), so only a Spring gift pays this Fall; the opening's loan takes Spring, its gift lands in Summer and pays a year later, while the debt is collected at the first Fall.

**As men** (`policy.take_loan` and the opening steps `loan` / `loan_cheap`, merchant rolled; `deaths`, skill 1, 300 seeds, the reader tail with the #48 flags, alive at year 3):

| start | best opening | loan first | loan at rate 1-3 only |
|---|---|---|---|
| Hatakeyama (hire, tax, rice → peasants) | 48.3% | 8.0% | 13.3% |
| Rokkaku (hire) | 1.0% | 0.0% | |
| Saito (hire) | 1.0% | 2.0% | |
| Tsutsui (hire) | 11.0% | 7.3% | |
| Honganji (hire) | 14.0% | 9.7% | |

Hatakeyama, separated: a wasted Spring (train, then the opening) 17.0%, so the command is most of it (the hire lands after Honganji's Spring); a Summer loan 11.0%, worse than wasting the turn, because the tax moves back and the first Fall collects the debt from all his gold before the upkeep of the army he just hired; a Fall loan 46.0%, neutral, its debt due a year later. **Verdict:** not in the player. The return beats the fee on paper; the turn, the √ and the first-Fall collection take it back. Rokkaku stays moveless.

Also: `policy.OPENING` had no `shield_rice` default, so `deaths --tail reader` crashed unless the flag was passed (`reaction.economy`); the default is now 0 (off, what a missing key meant).

**The marks, timed** (Chris: the watermark has been misunderstood; real play seems to show a Summer gift helps). `ai_strategic_turn_planner` advances the season ($A483), then runs `per_period_fief_daimyo_update_driver` ($A498), whose banner `draw_current_season` names season 1 "Summer" ($D6A9) and which copies live → marks there ($A066) and harvests in Fall ($A26F, min(mark, live) at $A0A9); the fiefs' commands come after. So Fall income reads loyalty and wealth as min(entering Summer, entering Fall): a Spring gift pays this Fall; a Summer gift does not raise this Fall's marks but pays in full next year, protects against riots now (rolled on live loyalty) and adds 1 Charisma; a Summer dip (a tax raise) does cost this Fall. **Checked in the running cartridge** (Chris: tax/give against tax/train, someone with 70+ loyalty and not hunted; headless Mesen through emu-harness `NES` + `live.run`, reading SRAM, no screen capture). New game, 17 fiefs, 1 player, Oda (fief 17), skill 1; Spring 1560 tax 20 → 55 (loyalty 71 → 47, wealth 72 → 48). At the Summer menu, before any command, the marks (`$6003 + 8·fief`: output, dams, loyalty, wealth) already read 80/80/47/48. Arm A gave 50 gold to the peasants: live loyalty/wealth 97/98, **marks stayed 47/48**, Fall gold 50 → 92, rice 80 → 136. Arm B trained: marks 47/48, gold 100 → 137, rice 80 → 113. Both harvests fit marks 47/48 to the unit (gold 66 + roll 15 / 10, rice 70 + roll 2 for train, upkeep 39; the gift arm's rice is the outlier below); with marks 97/98 the gold before the roll would have been 104, above A's 81. **A Summer gift does not reach this Fall's harvest; it pays at the next one** (the next Summer copies the live 97/98). The jumps seen in play after a Summer gift are the tax (pct of 55 against 20) and last year's gift landing.

Driving NA1 headless, so it is not re-derived: screen text is the nametables through tile = ASCII − 0x2F (capitals 4 further; a digit d shows as d + '7' in that map); Y/N and two-way choices are Left / Right; number entry starts each digit at 0, Up adds 1, Right opens the next digit at 0, A confirms (`input_number_digits` $D3ED); the command menu is a cursor from item 1, 12 to a page with wrap, Right flips to 13-21 (Build, Give, Bribe, Assign, Rest, Map, Grant, Other, Pass). Setup from power-on: `wait*600,start,wait*240,left` (new game), `left` (17 fiefs), `right` (no AI battles), the player count, the fief, `left`, five presses for the abilities, `left`, the skill, `left`. Now a tool: `tools/na1_play.py` (Chris: it will help solve problems). **With 20 rolls** (`summer-gift --runs 20`; each run seeds the RNG at the Summer menu, since the wall-clocks $0083-$0088 do not advance there and waiting changes no roll): give, Fall gold +36.0 (28-45) and rice +39.9 (31-48); train, +35.0 (27-43) and +39.5 (31-48); the marks 47/48 in every run. The formula on marks 47/48 gives gold +27..+45 (mean 36) and rice +31..+49 (mean 40); on 97/98 it would be +65..+83 and +69..+87. The first single pair (+42/+56 against +37/+33) was two different rolls; its rice +56 sits 7 above the range and is not reproduced in 40 runs (an event in that game, not identified). Oda's Charisma is 68 (the roll is 0-18), not the 108 read through the first charmap.

### #53 — Rice: the merchant is there half the time, the price hardly moves, and the player rarely needs either (Chris, 2026-11-13)

Chris: *the runner assumes it can always buy rice when it needs it, and this is untrue; it will probably sink games when rice is needed after a successful defence brings in lots of troops.* And: buy cheap and sell dear makes sense, but it costs a turn, a gift is √, not 1:1, and the caps bind once the economy is large.

**The merchant** (`ai_per_fief_command_driver` $B8B1-$B8EB): at every fief's turn, present when rng_mod(100) < 55 − 5·skill (50% at skill 1), plus 1 in 4 when the lord carries the weakness mark; `effect_trade` $8A15 admits Trade where he is, and always at fiefs 13/14 (Yamashiro, Settsu). Only the player's Trade reads the flag; the AI trades in its own develop handler. The sim never rolled him. Now `game.roll_merchant` does, for the player's turns, from a separate stream seeded off the game's (so every other roll is unchanged), and `policy.MERCHANT` (default on) gates the player's rice buys; absent, Trade does not spend the turn and the policy plays something else.

**Measured** (`na1sim.long_game`, every start, seeds 3000-3019, 70 years): merchant always there **150** (#48's figure exactly), rolled **155** (8 saved, 3 lost, z +1.5, noise). It cannot matter much: in 85 of those games the player bought rice **25 times in 1,448 player-years**, all in Summer (the shield and upkeep rules). After a successful defence the attacker's surviving men join the fief with whatever rice and gold his purse still holds (`apply_conquest_outcome` $E03C writes both armies' purses into the fief). **Chris: the deadly case is the defence won because the attacker ran out of rice:** his purse is 0, so the fief gains his men and gold and no rice, and cannot feed the army at the Fall upkeep; Summer rice buys were the answer, found on Saito under the EV planner (#45's turtle against a short-fed attacker wins exactly this way). On the #48 player it is rare: in 170 games (every start, 10 seeds, merchant rolled) the player won 329 defences, **1 with the attacker out of rice**, and only 6 (2%, all Summer battles, none in years 0-5) left the fief with rice under men/2 for the Fall. The expander's doctrine fights rather than waiting out the attacker's food, and later every invader carries enough rice. So the merchant matters most for a turtling defender early; it did not move the whole-game count.

**The price in games, not in the roll.** The yearly roll alone (80% drift ±5 within 10-30, 20% a jump to 5-10 or 30-39) puts 27% of years at 1.0 gold or less and 28% at 3.0 or more. Chris: the AI buys and sells every turn, so prices are steadier. In all-AI games (skill 1, 60 × 30 years, every season): **1.1-1.9 gold 83% of seasons, 2.0-2.9 17%, 3.0+ 0.1%, never under 1.0; mean 1.77.** Each AI trade nudges the rate by 1 (`cycle_economy_rate`), and the trading pulls it back to the middle within the year. Buy-low, sell-high has no spread to work with; with the turn, the √ on gifts and the header cap on top, it is not a strategy. Rice is a steady ~1.8 gold that the player seldom has to buy.

### #52 — Morale over 100 against more men: the AI's bribes stop, the outcome does not move (Chris, 2026-11-13)

Chris: *push your morale 100+ and it stops* (the AI's battle bribe, #51); *is morale under 100 losing too many battles? Maybe a morale bump beats more men, then again maybe not.*

**The gate, from the ROM** (`ai_try_bribe_strongest_enemy_unit` $A721): the AI's commander bribes only when rng_mod(skill + 1) ≠ 0, its battle gold exceeds its men, it has at most half the human's men, and the human fief's morale is at most skill × 100 (`$A780`, unsigned). At skill 1, morale 101 closes it, as Chris plays it.

**Tested:** `expand.MORALE_FLOOR`, under which the expander's topped-out gold goes to the men's morale instead of hiring, at 101 against the default 55. The #48 player and harness of #51 (bribes off), every start, seeds 3000-3019, 70 years, paired:

| | unified | saved / lost | unified in both: mean year | AI-bribed men | AI attacks survived |
|---|---|---|---|---|---|
| floor 55 | 154 | | 24.7 | 13,540 | 89.5% of 1,586 |
| floor 101 | 150 | 27 / 31 (z −0.5) | 23.6 (67 sooner, 48 later; t −1.9) | 2,163 | 88.2% of 1,387 |

**The bribe drain stops** (84% fewer men taken), and the games that unify in both finish about a year sooner, borderline. **The count does not move**, nor does defence: the gold that buys morale is gold not spent on men, and the two come out even. Deaths stay invasions (167 / 164). Floor 101 is a defensible style, not a stronger player; the default stays 55.

### #51 — Bribe priced: cheap men when the gate is open, and it almost never is (Chris, 2026-11-13)

Chris: *an efficient way to spend your gold and kill an army, or overpriced?* The battle Bribe (#29: commander only, once a side a day, `resolve_attack_apply_casualties` $9E73, oracle-checked) is priced here; the strategic Bribe command (#19) is not.

**The price, from the formula.** The contest is nearly a stat check: your fief morale + your Charisma + rng(0..5 − skill) against theirs + 2·skill, gold paid win or lose. The best payment is exactly the target unit's men, and it turns pct_op(unit, 100(s − e)/(2s − e)), at most half. A 100-man unit at skill 1: Oda at morale 100 turns 29 of Saito's (3.4 gold a man) and 9 of Honganji's (11.6); against Uesugi or Takeda (morale about 150, Charisma 101-113) he never wins. Each turned man is a swing of two, and the price is one gold per target man in any year while men climb from about 3 to 10-20 gold, so where it works it is the cheapest army in the game. It costs no season command, only the commander's day, which the Charge holds back anyway.

**Chris: how much gold can you bring?** `driver_war` sets the army's gold to exactly the men sent (`war_attacker_gold = war_attacker_men`, $995C), and the bribe budget is gold − men, so **an attacker starts every battle with no bribe budget**; it grows only as his own men die, and each turned man uses it up again. The defender's purse is the whole treasury (`battle_init_defender` $92CA). After the battle both purses go to the fief with the winner (#48's garrison write); bribe gold is simply gone, the enemy does not receive it.

**Tested in whole games.** The ROM verb is now in `tactical.human_command_loop` (`("bribe", slot, gold)`, budget-checked). A scratch harness wrapped the #48 player (skill 1, `no_retreat`, `summer_rice_first`, `line_first`, `shield_rice=4`; Charge attacking, `Doctrine("control", "contact")` defending; the 11-12 `long_game.py` settings): each day the commander bribes the largest affordable enemy unit with exactly its men when the contest wins even at rng 0 and a man would turn. Every start, seeds 3000-3019, 70 years, paired:

| | unified | saved / lost | gate open, attacking | defending | gold → men turned |
|---|---|---|---|---|---|
| bribes off | 154 (#48: 150) | | | | |
| bribes on | 152 | 9 / 11 | 389 of 27,787 days (1%) | 484 of 10,185 (5%) | 16,870 → 2,169 (7.8 gold a man) |

**No effect.** Chris: *the trouble is you need to win the gate first.* The player's fiefs rarely out-score the AI's morale + Charisma: the AI feeds morale every military pass and sits near 150, and the attacker's budget is zero until he bleeds. Where it opened the price was about 8 gold a man turned (4 a man of swing), above the table's best cases because real margins are thin. An earlier run on a weaker reconstruction (skill 2, the AI's own defence; 27 unified) gave 27 → 36 (24 saved, 15 lost, z ≈ 1.4) with the gate open 9-11% of days: the bribe helps a little where the player is weak and the gate is open more, and nothing on the real player.

**The other side of the verb.** The AI bribes the human whenever its commander's roll passes (`ai_rng_resolve_combat_apply_casualties` $A721): with probability skill/(skill + 1), when its gold is over its men, it is under half the human's men, and the human fief's morale is at most 100·skill. It turned **13,540 of the player's men** in the 340 control games, about 40 a game, a cost every #48 game already paid. At skill 1 a player fief with morale over 100 shuts that gate entirely (per the sim's port of $A721; worth a direct check against the bytecode before acting on it).

Verdict: not in the player. The verb is priced right; its gate makes it a defender's tool against weak, low-morale attackers, and the AI rarely is one.

### #50 — Sabotage priced: one opponent tied up costs more than making yourself better against all of them (Chris, 2026-11-13)

Chris: the four non-lethal ninja missions are probably overpriced; price them. Assassination is left out on purpose: a single roll that removes a lord, priced separately as expected cost by circumstance (sometimes too dear, sometimes impossible).

**The rules** (`effect_ninja_sabotage` $A2D2, `source/4-c/bank_01.c`):
- **Price per ninja:** `hire_gold_rate` = (rng(101) + (year − 1560)·10 + 4) / 4, rolled once a year (`roll_period_market_rates` $92A5), nudged by each mission (`cycle_economy_rate(5)`). The cost of n ninjas is (rate·n + 9)/10: on average 1.8 gold a ninja in 1560, 4.2 in 1570, 9.2 in 1590. It is paid win or lose.
- **Gate:** the mission runs only if target Luck < your Luck + 30 ($A36C). There is no roll, so each pair of lords is always open or never. Of the 17, Imagawa (Luck 31) and Anekoji (46) are blocked by 14 lords each, Rokkaku (52) by 13, Saito (77) by Tokugawa and Oda, Hatakeyama and Ashikaga by Tokugawa; the other eleven reach everyone.
- **Failure costs your lord 1 Charisma** (`effect_ninja_failed` $A29B: `deduct_byte_at(charisma, 1)`) as well as the gold. A mission fails at the gate, or when its field is already 0. So a mission against a lord who blocks you is a certain loss of gold and Charisma. This was not in #1/#2 or `ninja.md`.
- **Drain:** (rng(max(1, pct_op(field, isqrt(n)))) + 1) × 5, clamped to the field. Because of the integer square root, only square counts pay. For a field of 100 or less (morale, loyalty, dams) anything under about 16 ninjas drains a flat 5. Only town and large rice stocks drain well per ninja. Missions: 1 loyalty and wealth, 2 morale, 3 dams and rice, 5 town.
- **Each mission is the season's command**, the same price as a pact (#49).

**What the drains buy.** All-AI games, skill 2, 200 paired seeds, 6 years. One AI capital is drained every season after the command pass (Luck gate assumed passed, cost not charged to anyone). Faction dead by year 6, and dead by a revolt at that capital:

| Target | control | Revolt n=1 | Revolt n=25 | Revolt n=100 | Dams n=100 | Uprising n=25 | Arson n=25 |
|---|---|---|---|---|---|---|---|
| Honganji (Kaga) | 76% (1.5%) | 80% (7%) | 93% (21%) | 99% (32%) | 80% | 76% | 76% |
| Uesugi (Echigo) | 5.5% (0%) | 6% (0%) | 32.5% (27%) | 67% (62%) | 14.5% | 6.5% | 3% |
| Takeda (Shinano) | 25% (0%) | 24% (0%) | 43.5% (19.5%) | 64.5% (43.5%) | 36.5% | 27% | 25% |
| Saito (Mino) | 98.5% (20%) | 99.5% (25%) | 99.5% (26%) | 100% (29.5%) | 99.5% | 99.5% | 98% |

- **Only Revolt moves outcomes**, through the morale-45 cliff: a capital with morale ≥ 45 and Charisma ≥ 45 is never revolt-eligible (eligibility fails both min(x,50)² < rng(2025) rolls). Even at morale 0 the ceiling is about 12-15% a non-Summer season (the uprising branch × the 3%-per-fief planner gate × the revolt coin × the rebels' win roll). The AI feeds morale back every military pass, so one ninja is repaired (Summer morale 153 → 111 on Uesugi, never under the cliff). 25 a season gets Uesugi's capital to 70 and topples him in a third of games. 100 gets it to 55 and two thirds.
- **The price of that:** 25 ninjas cost about 33 gold a season in 1560 and 64 by 1565; 100 cost about 130 and 256. Every command for six years goes to one capital, and a revolt does not give you the fief: the ROM installs a new daimyo there (`install_new_daimyo`). Chris: 130 a season is 520 a year in 1560, an economy nobody has, and it takes every turn, *all for a chance to revolt one fief*. Men bought with the same gold and commands work against every neighbour.
- **Uprising, Dams, Arson** cut their fields hard (Uesugi's loyalty 206 → 80, town 113 → 36) and change nothing that matters within six years. The AI's income has slack, and its Spring boon refills loyalty and wealth.
- **Saito, the low-Charisma test:** he is revolt-eligible about half the time at any morale (Charisma 31 fails its own roll), but he is already dead in 98.5% of AI games, so there is nothing to snipe. Low Charisma helps sabotage only against a lord who would otherwise live.
- **Dams as defence** (a hunter at rice 0 cannot start an attack, and its men count as 0 to its neighbours): 100 ninjas a season held Uesugi's Summer rice at 46 against 106, nowhere near 0, and his death rate rose only 5.5% → 14.5%. Not a lever.

**Verdict (Chris):** not baked into the player. Tying up one opponent costs more than making yourself better against all of them. At best a cheap Revolt snipes a lord who is already failing; the experiment found no case where that changes the game.

Caveats: the drain hits every season including Summer, with no cost to the attacker, so these are upper bounds on the effect; the Summer means are over games where the target still held the capital. The experiment was a scratch script, not a tool.

### #49 — Diplomacy priced from the formulas: a pact is a stall, a marriage is an army you could have bought (Chris, 2026-11-13)

Chris: *does it really even affect anything? Can a pact or marry deal with a hard gate; isn't it easier to just buy men?* Priced from the rules, no full runs. First of the unused verbs to price (Pact/Marry, Bribe, Trade, sabotage, then Assassinate, the OP one that "decides games on a die roll").

**What a relation does.** One reader matters: the AI's war commit (`ai_commit_attack_deduct_resources` $9040) calls `relations_rng_predicate` $8271 after the budget checks, and calls the attack off that season if rng(100) < the owner relation, or else rng(100) < the fief relation. A blocked roll leaves the relation alone; a committed attack zeroes both cells (`effect_war_a` $8201). A timid lord (Drive < 50) also skips liked targets when picking (`ai_relations_and_low_drive_skip_gate` $93DD). Of the 17 lords only Rokkaku (36) is under 50, so `ai.py`'s "all scenario lords are bold" is nearly but not quite right. Your own War on an ally gets "They are your allies!" (#20, not rechecked).

**Two cells, two decay rates** (corrects #20 and `na1sim/diplomacy.py`):
- **Pact** writes 70 into the *fief* cell, your fief to the target fief (`set_pact_relation` $DA4F, the upper triangle). `decay_relations_matrix_upper` runs **every season**: 4 in season 0 ($9F9C, skipped in 1560) and 2 in the others ($A06C, $A275, $A392), **10 a year**. A pact is gone in about seven years and guards one border.
- **Marriage** writes 90 into the *daimyo* cell, owner to owner (`set_marriage_relation` $DA7D, the lower triangle). `decay_relations_matrix_lower` runs in season 0 only ($9FA1), **2 a year**, and covers every fief both lords own.
- A daimyo's death clears his capital's whole row and column (`clear_fief_pair_matrix` $E1E7, called only from `announce_daimyo_death` $E275 and the natural death `check_and_process_daimyo_natural_death` $9194). Nothing else clears a fief's row, so a pact on a non-capital fief survives a change of owner.
- `diplomacy.py` (unwired, nothing measured with it) said relations never decay, and its marriage writes the fief cell. Both are flagged in its docstring.

**The price.** Pact: offered when rng_mod(skill_level) == 0 (always at skill 1), refused 2 in 3 when the asker carries the weakness mark, which is health-based ((100 − health)/400 a pass), not army size as #20 read it. The demand is pct_op(gold, 50) + pct_op(gold, rng(50)) + 20 of *your* fief's gold, paid from gold in hand, plus 1 Drive. Spend the treasury the season before and it costs about 20. Marriage: gold > 200 to ask, dowry pct_op(gold, rng(30) + 50) + 200, so 300 or more; refusal costs −1 Drive, Luck and Charisma for good. Either one costs **the season's command**, the real price in a 4-command year.

**Against a hard gate** (a hunter who reaches the commit with chance q each season; blocks independent each season; decay by season as above):

| | expected safe seasons, q = 0.9 | q = 0.5 | P(no attack in year 1), q = 0.9 | year 2 |
|---|---|---|---|---|
| nothing | 1.1 | 2.0 | 0.00 | 0.00 |
| pact 70 | 3.0 | 5.0 | 0.21 | 0.02 |
| marriage 90 | 8.4 | 13.2 | 0.66 | 0.40 |
| both | 13.4 | 18.5 | 0.86 | 0.69 |

The roll repeats every season, so the blocks multiply: a 70 pact is about two extra seasons, not 70% safety. Men in 1560 cost 1.4-4.9 gold (`GOLD_MEN_HIRE_RATE` = pct_op(20 + rng(51), 70), ×10), so a marriage's 300 gold is about 100 men, enough to close most early gates for good (Saito's mean killing blow is 144 men against 37). **Buying men is easier wherever the gold exists.** A pact is a stall: about 20 gold and a command for two seasons.

**Where it could live (Chris): only early.** Late, the men are there, the plan is expansion, and a marriage blocks it. Early, a pact closes one border, and the weak starts have several: of the 17 starts only Noto (Hatakeyama) has one border (Kaga), and Kaga has five. So Hatakeyama is the only clean test, and he may have fixed his problems by Winter 1560 / Spring 1561 (Chris), which is the window two stalled seasons would buy. Against it:
- His opening (Spring hire all, Summer tax 55, Fall gift; 12.7% → 30.7% alive at year 3) already uses three commands; a pact displaces one of them.
- The hire empties his gold, which makes the pact cheap but needs about 20 in hand.
- Honganji is rarely the killer (22 of 243 invasion deaths at skill 1): whoever takes Kaga is. The pact is the Noto–Kaga fief cell, so it would roll against Kaga's next owner too, unless taking Kaga kills Honganji (it is his only fief, so his capital) and his death clears Kaga's row first. Which happens is the first thing to check.

**To test before it becomes a tool:** Hatakeyama, skill 1, 300 paired seeds, alive at year 3: the opening against the opening with a pact in each slot (and a Winter 1560 pact after the gift); log whether the Noto–Kaga cell survives Kaga's fall.

### #48 — Expansion: attack only when everything owned stays past its gates (Chris, 2026-11-12)

**The rule** (Chris): if you cannot keep your first fief past its gates, you will not keep two. An attack is worth making only if, afterwards, every owned fief, the one the army left and the one it took, is still SAFE. A fief with no enemy neighbours needs no army, and taking the biggest neighbour lowers the gates of every owned fief beside it, so the choice is a graph question as much as a battle one. Start simple: the calculated battle prices the attack (a fought-battle attack player comes later and only moves the odds).

**The War command as the cartridge runs it for a human** (`driver_war $9850`): men up to min(men, gold), a weak lord a quarter of that and never from his capital; one gold per man sent, carried; rice up to min(rice, men sent); lead only from the capital (the daimyo-present bit, 3x men). On a win half the defender's men join the survivors, the carried gold and rice add to the fief's, tax drops to 30; on a loss the defender absorbs half the attackers; a fallen capital can hand over its whole faction (1 in drive/10). The strengths are `game.siege_strengths` (factored out of `resolve_siege`, outcomes unchanged).

**The player** (`na1sim.expand`): from a position where every owned fief is SAFE, in Fall, Winter or Spring, price every target x men (the fewest that win up to the cap) x rice x lead; keep the moves that win and leave every owned fief SAFE; prefer more interior fiefs, then the target's harvest, then fewer men. Else, once the peasants are full ((wealth + loyalty) / 2 >= header), buy men with half the gold (Chris: when wealth tops out, buy men; the other half pays the War command's gold per man). Else the reader's season.

**Why the topped-out rule matters.** The reader's income "fell" after year 6 (Oda 1840 to 702 by year 10). It did not: loyalty and wealth hit the header (1660), the gold followed, and `cap_fief_stats` clamps gold at the header, so every harvest into a full treasury is thrown away. A full treasury makes men free.

Bench, skill 1, 10 years, 20 seeds, both players shield 4 (fiefs and income are means over the living; income = what the harvest adds, `ev.income_capacity` summed over the owned fiefs):

| fief | player | alive | fiefs y6 | y10 | income y6 | y10 | attacks/game |
|---|---|---|---|---|---|---|---|
| Oda | reader | 18 | 1.1 | 1.3 | 1840 | 702 | 0 |
| Oda | expand | 18 | 1.6 | **2.8** | 2095 | **2983** | 1.50 |
| Tokugawa | reader | 19 | 1.1 | 1.1 | 1905 | 517 | 0 |
| Tokugawa | expand | 19 | 1.4 | **3.0** | 2050 | **3246** | 1.75 |
| Hojo | reader | 11 | 1.0 | 1.1 | 1579 | 450 | 0 |
| Hojo | expand | 12 | 1.3 | **2.8** | 1803 | **2876** | 1.00 |
| Imagawa | reader | 10 | 1.0 | 1.3 | 1685 | 812 | 0 |
| Imagawa | expand | 12 | 1.5 | **2.9** | 1921 | **3096** | 1.15 |

Expansion costs no survival (equal or better on every start) and speeds up once the economy tops out: most first attacks come in 1565-1568, and the holdings nearly double between years 7 and 10. Without the topped-out rule the same player reached only 1.6-1.9 fiefs. Saito never gets past being hunted, so it never attacks. The reader sometimes ends with 2-3 fiefs without attacking: something hands it territory (a faction collapsing into it, not yet traced).

**Can they win? Out to 70 years** (Chris). The five strongest starts, 20 seeds each, skill 1, until the player holds every live fief or the lord dies. The first run unified 9 of 100 and lost 79 to revolts, most in years 10-20: the topped-out hires pulled the capital's morale down season after season (recruits arrive low; Oda 77 to 31) until a revolt fired, and a human capital's revolt is a staged battle that ends the faction. The fix: a topped-out fief under 55 morale gives the gold to the men instead of hiring (`expand.MORALE_FLOOR`). The carried rice now counts too (the value prefers the most rice that keeps everything SAFE; gold is fixed at one per man).

| start | unified /20 | years to unify (median) | lord's age then (median) | failed |
|---|---|---|---|---|
| Miyoshi | 9 (2 before) | 29 | 67 | lord died 10, invaded 1 |
| Oda | 14 (1) | 25.5 | 51.5 | invaded 3, lord died 3 |
| Asakura | 12 (2) | 26.5 | 53.5 | invaded 5, lord died 3 |
| Kitabatake | 12 (1) | 22.5 | 55 | invaded 3, lord died 5 |
| Tokugawa | 16 (3) | 26 | 44.5 | invaded 3, lord died 1 |

**63 of 100 unify (9 before), and no game is lost to a revolt.** The clock is the lord's age now: 22 of the 37 failures are a lord dying of old age mid-conquest (Miyoshi's lord starts old: 10 of 20), the other 15 invasions. Speed is the next lever, which is what the graph terms below are for.

**The invasions that remained were two holes, not the gates.** (1) An interior capital passes SAFE with no men; an AI took a neighbouring owned fief, the capital became a border with 0-8 men, and its fall handed over the faction (late empires of 6-14 fiefs). Now, holding two fiefs or more, the capital answers to every enemy within two steps through owned ground (`expand.capital_line`): the attack check requires it and the capital hires to it on its own turn. Invasion deaths on the strong five fell 15 to 8 (64/100 unified). (2) The rice preference let an attack carry the home fief's rice away: Tokugawa's capital sat at rice 1 beside 276 men and a 6-man attack at 4% share took the faction (a fief at rice 1 is depleted before the battle; the AI's rare off-gate attack found it). Now the fief the army left keeps rice >= men.

**Every start, 70 years** (20 seeds each, the current player):

| start | unified /20 | median years | median lord's age | failed |
|---|---|---|---|---|
| Asakura | 15 | 30 | 57 | lord 2, invaded 2, revolt 1 |
| Tokugawa | 15 | 28 | 46 | lord 3, invaded 2 |
| Asai | 13 | 27 | 42 | invaded 3, lord 3, revolt 1 |
| Hida | 12 | 35.5 | 55.5 | invaded 6, lord 2 |
| Kitabatake | 11 | 25 | 57 | lord 6, invaded 2, revolt 1 |
| Oda | 10 | 24.5 | 50.5 | lord 8, invaded 2 |
| Hojo | 9 | 25 | 47 | invaded 8, lord 3 |
| Takeda | 9 | 25 | 64 | lord 8, invaded 3 |
| Ashikaga | 7 | 35 | 58 | invaded 9, lord 2, revolt 1, riot 1 |
| Uesugi | 6 | 28 | 58 | invaded 7, lord 7 |
| Miyoshi | 5 | 24 | 62 | lord 15 |
| Imagawa | 4 | 26 | 67 | invaded 8, lord 8 |
| Tsutsui | 2 | 44 | 55 | invaded 18 |
| Hatakeyama | 1 | 31 | 52 | invaded 12, lord 5, revolt 2 |
| Saito, Honganji, Rokkaku | 0 | | | invaded 19 / 15 / 20 |

**119 of 340 unify.** Fourteen of the seventeen starts can win; the three that cannot are the ones that never get past being hunted (#45-#47). The outcome is bimodal: a start either clears the opening and then usually conquers everything (median peak 16-17 fiefs), or dies in it (median peak 1). The strong five read 56/100 here against 64 before the rice rule: the full home shield makes the attacks fewer and later, and Miyoshi's old lord (15 of 20 lost to old age) feels it most. Speed is the lever now.

**The three that never win** never clear the opening under the reader's: Saito and Rokkaku die in year 1 in 19 and 20 of 20 games, Honganji in 12. Honganji's survivors expand to 9-13 fiefs and stall: the Tax command caps every Honganji-owned fief at 30 (`number_input(1, defender_owner_is_honganji() ? 30 : 100)`, the owner, not the fief), so conquest does not lift it. Hatakeyama's third that clears the opening goes the distance (one unified, six lasted to year 50-51).

**Depots** (Chris: the basics before we can plan). `expand.move_men` is the Move command (`driver_move $96D1` + `effect_move $8CA5`): men to an adjacent owned fief, at most min(men, the destination's header room), morale/skill/arms blended by men (`weighted_average_capped`), an emptied source loses its military stats, a lord-led move takes the capital. `expand.send` is Send (`driver_send $9A62`, `effect_send $8BE5`): rice and gold to any owned fief (`build_eligible_province_list(1)`: owned, not ownerless, not itself), each at most min(the receiver's header room, the sender's stock). A fief with no enemy neighbour is a depot: its command marches its spare men one step toward the front, else sends spare gold and rice to the front fief least able to field its army (attacking costs a gold per man and rice up to the men), else hires once topped out (the recruits march next season). The front's commands stay free for attacking. Interior fiefs keep no garrison: revolts and riots need more than 2 men (`revolt_eligible $9E21`, `riot_eligible $9DA3`), so an empty interior fief cannot rise (Chris); a 20-man garrison gave 190 unified, none 188, the same.

Every start, 70 years, 20 seeds each: **188 of 340 unify** (119 before depots). The median unification comes in about year 20 (25-35 before), so old age is almost gone as a failure (3 lords of 340, all Oda); what is left is invasion, nearly all of it in the starts that never clear the opening. Per start, unified /20 before -> after: Tokugawa 15 -> 19, Asakura 15 -> 18, Kitabatake 11 -> 18, Miyoshi 5 -> 18, Takeda 9 -> 17, Asai 13 -> 16, Oda 10 -> 15, Hida 12 -> 15, Uesugi 6 -> 12, Imagawa 4 -> 12, Hojo 9 -> 11, Ashikaga 7 -> 9, Honganji 0 -> 3 (despite its tax cap), Tsutsui 2 -> 3, Hatakeyama 1 -> 2, Saito and Rokkaku 0.

**The shape of an empire: its army bill** (`expand.army_bill`; Chris: 5 fiefs with 4 on the front beats 5 all exposed). For the owned set: the men every owned fief needs to stay SAFE by share against its enemy neighbours (`share_line`), the capital against every enemy two steps out. Charted over 50 depot games (Oda, Tokugawa, Asakura, Hojo, Imagawa, 10 seeds, 30 years), by fiefs held before unification:

| held | exposed / held | army bill | men held | bill per fief |
|---|---|---|---|---|
| 2 | 1.00 | 201 | 384 | 101 |
| 4 | 0.98 | 590 | 1337 | 148 |
| 6 | 0.92 | 855 | 2250 | 142 |
| 8 | 0.89 | 1011 | 2895 | 126 |
| 10 | 0.62 | 935 | 2808 | 93 |
| 12 | 0.47 | 762 | 2715 | 64 |
| 14 | 0.34 | 482 | 2933 | 34 |
| 16 | 0.18 | 421 | 3233 | 26 |

Two readings. Up to eight fiefs the greedy empire is nearly all frontier, and its bill per fief climbs; interior appears only once the map is mostly eaten. And the men held run two to four times the bill: the army is there, but spread over many front fiefs, each attacking alone with its own men (the War command sends from one fief). So the planner's work is shape early (conquests that make interior sooner) and concentration (the depots marching to the fief that will attack, not merely the nearest front).

**Two conquests deep** (`expand.LOOKAHEAD`, `plan_value`): for each first conquest that passes the all-SAFE check, the best follow-up the empire could then make (from the owned neighbour with the most men, at the fewest that win), scored by fiefs gained then by the smaller army bill; the first move of the best pair is played. Every start, 70 years, paired against the greedy value: unified 186 vs 188 (6 saved, 8 lost), median year 20 vs 21, exposed per fief held at 4 / 6 / 8 fiefs 0.94 / 0.88 / 0.85 vs 0.98 / 0.92 / 0.89. A year faster and slightly more compact, no more unifications. The shape barely moves because there is rarely a choice to make: the all-SAFE check usually leaves one target, and the map, not the planner, decides what is adjacent. The measured slack is elsewhere: the men held run two to four times the bill while each attack comes from one fief.

**When to stop growing** (Chris: once the economy is big enough, less need to grow). Two readings, every start, 70 years, paired against the full-cap switch (186 unified, median year 20):
- *Each fief switches to men at half its cap* (`expand.TOPPED = 50`): 171 unified (17 saved, 32 lost). Stopping growth early starves the conquest; the economy pays for itself over twenty years.
- *Every fief switches once the empire holds half the live fiefs* (`expand.WAR_AT = 50`, Chris's meaning: by then the economy outweighs every rival's together): 176 unified (1 saved, 11 lost), and the games both unify finish 0.77 years sooner on average. Faster when it works; the 11 it loses stall at 9-16 fiefs for decades until the lord dies (7) or a capital revolts (3; war footing puts hired men, and their diluted morale, in every fief at once), one to an empty capital. The likely cause is the blunt switch: newly taken fiefs stop growing before their economy is worth anything. A war footing for developed fiefs only is the next reading. Both knobs default off.

**One campaign at a time is worse** (`expand.STAGING`, off). The empire picks the enemy fief its bordering fief is closest to beating; every other owned fief marches its men above its own line (+15%) along the shortest owned path to that stager, and topped-out fiefs send it gold and rice (letting every fief send starved their growth: the smoke game fell from 16 fiefs to 11). Every start, 70 years, paired: **133 unified against 186** (13 saved, 66 lost), and the games both unify finish 2.04 years later. Chris: one fief is too much focus once the economy can fill several fronts to their caps; the targets must be several, and the planner needs thought before more code. The principles so far, from what the runs measured:
- survival is a floor, not a trade: every owned fief SAFE, the capital two steps out; every relaxation lost empires;
- economy first, then the army: stopping growth early (half cap, or sends from every fief) cost 15 to 53 unifications;
- concentrate only as far as the targets need: a stager holds at most its header in men and a target needs only enough to win and stay SAFE, so the number of campaigns should follow the surplus;
- a likely shape: a flow on the owned graph (sources with spare men or gold, sinks at the chosen stagers, capacities at the headers, men a step a season against gold in one Send), with the set of campaigns chosen together for winnability, map-opening value (the army bill) and capitals; re-planned each season.

**The planner, as math** (Chris: graph theory; design recorded 2026-11-12, not built). Each season:
1. *Free army* = the men owned + what the topped-out fiefs' gold would buy - the army bill (every fief's gate line; the back line needs 0). `expand.free_army`.
2. *Price each attackable fief t*: need(t) = the fewest men that win from its best bordering source + what the new fief needs to stay SAFE; gain(t) = the army bill it removes + its income + a capital's chance of collapsing a faction. The bill term is the "holes" effect: an enemy fief the empire nearly surrounds turns several owned front fiefs interior when taken, so its gain counts them; a greedy picker that grabs easy edge fiefs leaves those holes and pays for a longer front.
3. *Choose the attacks*: targets matched to distinct sources (one command per fief a season: a source bordering two chosen targets launches one, the other is reassigned or waits), maximising total gain with total need <= the free army, each source holding gold >= the men it sends and rice up to them. A max-weight matching under a budget; at most about ten targets by ten sources, so exact enumeration is cheap.
4. *Logistics*: free men a step a season through owned ground and gold and rice in one Send, to the assigned sources; a loaded source attacks, the rest keep gathering.
5. *Re-plan* the next season. The number of campaigns falls out of the free army.

**Measured first: the greedy player leaves the army idle and the holes open.** The current player (depots + lookahead), 10 starts x 10 seeds, 40 years, each year before unification, by fiefs held: the free army (`expand.free_army`), the men actually sent to war that year, and the holes (`expand.holes`: enemy fiefs with two or more neighbours, at least half of them owned) with how long each has stayed enemy.

| held | men | buyable | bill | free army | sent / year | free unused | open holes | hole age (years) |
|---|---|---|---|---|---|---|---|---|
| 2 | 409 | 47 | 192 | 264 | 52 | 72% | 0.6 | 2.6 |
| 4 | 1121 | 70 | 466 | 724 | 119 | 77% | 2.1 | 3.7 |
| 6 | 3364 | 211 | 943 | 2632 | 157 | 87% | 3.1 | 8.4 |
| 7 | 3781 | 263 | 819 | 3226 | 145 | 89% | 3.3 | 7.5 |
| 9 | 3108 | 203 | 1017 | 2295 | 376 | 82% | 2.6 | 5.8 |
| 11 | 3215 | 312 | 925 | 2603 | 642 | 72% | 3.2 | 3.7 |
| 13+ | 3225 | 449 | 528 | 3146 | 1807 | 51% | 1.8 | 4.0 |

Both halves of the hypothesis hold. Through the middle game the free army runs 2,000-3,000 men while 150-650 a year go to war: 70-89% of it idles. And the empire carries two to three enemy holes at a time, which stay enemy four to eight years (longest at six to seven fiefs, the stall zone). The matcher has room: the men exist, the targets exist, the attacks do not happen because each is priced from one fief alone and the holes are never chosen.

**The planner, built** (`expand.PLANNER`, `plan`, `plan_move`; off by default). Each season: for every owned source and enemy target, the men to send (`send_needed`: win the calculated battle, and the new fief, survivors plus the defecting half of the garrison, clears its own share line); the gain (`target_gain`: the army bill removed, a quarter of the target's harvest, 300 for a capital); then an exact search for distinct sources, total men within the free army, the most gain. A source attacks once loaded and SAFE after, else takes the greedy best, else (topped out) hires toward its number; every other fief marches its spare men toward the nearest source and, topped out, sends gold and rice to the source furthest from loaded. Every start, 70 years, paired: **185 unified against 186** (12 saved, 13 lost), 0.2 years faster where both unify. Neutral.

**Why: the expansion game is nearly saturated.** Of 340 games, 137 die in the opening without ever holding a second fief; of the 203 that expand, 186 unify (92%), and only 17 expand and fail (8 to old age, 7 invaded). No planner can add many unifications to that; it can only add speed, and the median is already about year 20, much of it the economy topping out (first attacks come in years 5-8). **The lever is the opening:** 137 of the 154 failures are starts that never clear it, which is the weak-start openings (#45-#47, the ev player) built into the expanding player. The planner stays in as the foundation for fought battles, where attacks cost men and the free army will bind.

**Fought attacks** (Chris: the attack doctrine is next; the defence is easier to predict). The cartridge fights every human attack on the battle map; the expander had priced and resolved them with the calculated formula. `expand.player_war(fought=True)` runs `tactical.run_tactical_battle` (the engine already hands side 0 to `tactical.HUMAN` when the player attacks).

*The odds, measured* (22,792 replays of the expander's real attacks fought, 7 starts x 6 seeds, our side on the AI's own logic or `strike.Doctrine`, the two indistinguishable at these sizes). A fought battle is decided by men, not by the quality and morale that dominate the calculated one (the calculated minimum wins only 72% fought: sometimes far too many men, sometimes too few). By men sent over the defender's men:

| attacker | target | 1-1.25 | 1.25-1.5 | 1.5-2 | 2-2.5 | 2.5-3 | 3-4 |
|---|---|---|---|---|---|---|---|
| general | fief | 9% | 22% | 71% | 89% | 90% | 92% |
| general | capital | 1% | 12% | 32% | 82% | 88% | 93% |
| daimyo-led | fief | 35% | 62% | 73% | 89% | 100% | 100% |
| daimyo-led | capital | 9% | 51% | 76% | 89% | 94% | 99% |

Under 1x, essentially never. Leading (the daimyo-present bit counts the men again) shifts the curve half a step, but a led loss hands the whole faction to the defender (`$DED4`: the losing side was daimyo-led), and a led win moves the capital onto the conquest (`$E1B1`). Taking a capital whose daimyo stays hands over his faction in a fought battle; an AI daimyo flees when out-strengthened (`ai_claim_province_when_strong_enough`). A win leaves the fief 40% of the men sent at 1.5-2x, 49% at 2-2.5x, 61% at 2.5-3x, 67% at 3-4x, 77% at 4-6x, 87% beyond (both sides' survivors). (A bug fixed on the way: `player_war` judged a win by the target sharing the source's owner, which a led loss also produces once the faction is handed over; it now compares against the attacker's owner before the battle. The calculated results are unaffected: a calculated loss moves no fiefs.)

*The fought player* (`expand.FOUGHT`, off): a general sends 2.25x the defender's men for a fief, 2.75x for a capital (about 90%), never leads; the planner's what-ifs use the measured outcome instead of fighting (`fought_need`, `fought_keep`); real attacks are fought. Checked against 601 real fought attacks: 90% won, as priced; the garrison after a win came out at 0.99 of the prediction; 509 of 542 new fiefs were SAFE as predicted. **Every start, 70 years: 132 unified against 186 calculated** (6 saved, 60 lost; shared wins 1.8 years later). The prediction is not the gap: the war is. A fought conquest costs a quarter to a third of the men sent and one attack in ten fails (half the attackers join the defender), where the calculated one cost nothing; the losses land as invasions of expanded empires. 132 is the honest figure for a human's game, and the room for the doctrine is the attrition: win at lower ratios and with fewer losses.

**The attack doctrine, first try: worse than the AI's own logic** (`strike.Charge`, experimental, used nowhere by default). Chris's doctrine: the AI defender puts its commander on the castle seat with the others around him; we put our commander at the back of the strip and units 1-4 as close to the castle as possible in slot order, march in, kill what is in the way, and pursue the commander until he dies. Replays of the expander's real attacks (7 starts x 3 seeds), won / share of the men sent the fief keeps:

| | fief 2-2.5x | fief 2.5-3x | capital 2-2.5x | capital 2.5-3x |
|---|---|---|---|---|
| AI's own logic | 78%, 0.42 | 95%, 0.55 | 79%, 0.33 | 93%, 0.56 |
| Charge (v2: focused on the unit most of ours already touch) | 55%, 0.56 | 73%, 0.63 | 25%, 0.65 | 65%, 0.67 |

The charge keeps more men when it wins and never lost its commander, but wins far less: its losses are 30-day timeouts. Traces: the column breaks on the castle commander one unit at a time (home bonus 3x, each exchange costs the attacker 100-p%), and the pathing sometimes marches the wrong way (a detour, or chasing guards; not yet resolved). The AI's own logic wins the same battles by killing the commander too, so it gets there differently: possibly clearing the guards and striking together (the +20% per extra attacker momentum, `$7BEE`) rather than in single file. Open, with Chris.

**Why the charge lost: the unit split.** A battle lab (one attacker against one fief, fixed men, 16-20 seeds, both arms; Chris: study specific fiefs) showed the charge winning where the harvest said it lost: at 2.5x across 33 attacker/target pairs, 633 wins of 660 against the AI logic's 581 (Musashi -> Echigo 19 to 0; Mikawa, the slog Chris described, hard for both). The difference was the army: the lab's attacker had the scenario's 20x5 split, and in real games a conquered fief inherits the defender's (`province_unit_type_pct` $76A9): of 38 real attacks the commander held 20% of the men in 8, 30-33% in 21, 50% in 7, 55-65% in 2. "The commander holds back" then sits out half the army. With the Assign command (`effect_assign` $AC11, 30 gold and the fief's command: the commander row down to 1, row 2 up to arms/50 + 20) the commander becomes a token and the strikers carry the army. Wins of 16 at 2.5x, ten battles:

| our split | AI logic | charge |
|---|---|---|
| 20x5 | 106 | 140 |
| inherited 50/15/10/15/10 | 114 | **22** |
| Assign 1 / strikers | 101 | **158** |

**Assign + charge wins 158 of 160** (the AI logic 101-114 whatever the split). The doctrine is the pair: assign the commander down to a token before a fief's first campaign, then charge (Musashi -> Echigo 16/16, Owari -> Mikawa 14/16). Next: re-measure the fought odds under Assign + charge (the ratio needed should fall), then the expander assigns each source once before its first attack and fights with the charge.

**The split per map** (Chris). Same ten battles, wins of 16 at 2.5x, charge: Chris's 4/24/24/24/24 (row 2 capped at 20-21 by arms, so about 4/25/21/25/25) **154 of 160**, the token assign 158, the inherited split 22: the losses were the assignment, not the doctrine. The single heavy striker 1/99/0/0/0 (empty rows are not fielded) wins 144: **every Mikawa battle (16/16 from Owari, where the spread split took 10)** and every chokepoint map, but **none at Iga (0/16)**, the open map with the castle in the middle, where a lone ball meets the whole garrison and no momentum stacks. So the split is a per-map choice: heavy through a one-lane approach, spread where the castle can be surrounded. And the mirror for our own defence (Chris): 100/0/0/0/0, the whole army in the commander on the castle seat with the home bonus, against which a big ball comes and dies; to be tested against the AI's attacks.

**The doctrine in whole games** (`expand.CHARGE`, on; `desired_split`, `SPLIT_FOR`). Per map, heavy against spread from the lab (each fief from every neighbour, 2x and 2.5x, 12 seeds): heavy for Mikawa (95/96 vs 45), Owari, Echigo, Musashi, Echizen, Omi; spread for Noto (0/24 vs 24), Hida (24 vs 96), Iga (48 vs 96), Iseshima, Settsu; ties spread. Before a campaign a source whose split does not fit its target spends the season on an Assign (30 gold); its fought battles use the charge. Odds under the doctrine (12,708 replays): a fief 46% at 1.25-1.5x, 82% at 1.5-2, 93% at 2-2.5; a capital 22 / 54 / 91%; so the pricing is 2x for both (`CHARGE_NEED`, `CHARGE_KEEP`). **Every start, 70 years, all battles fought: 150 unified**, against 132 fought on the AI's own logic (45 saved, 27 lost) and 186 calculated (shared wins 2.9 years later). The doctrine wins back about a third of what fighting costs; the rest is attrition (a win still leaves the fief about half the men sent) and the Assign's season and 30 gold per campaign.

**Fought by default** (Chris: a human cannot auto-resolve; the calculated battle gave free wins): `expand.FOUGHT = True`. The ratio the doctrine prices at hardly matters: every start, 70 years, paired against 2.0x (150): 2.5x 150 (29 saved, 29 lost; shared wins 0.7 years sooner), 1.75x 154 (30 / 26). More men per attack fails less and garrisons more; fewer men attacks more often; it nets out. Echizen per direction (Chris): heavy holds from both edges, clearly from the south (Mino at 2x 13/16 vs 8, Omi at 1.5x 11 vs 0). Saito's ~8-9% stands: the AI's attacks on a human are always fought (the commit sets the redispatch flag for a player defender), and that work was all defence.

**Saito can unify** (Chris: run the tuned start with the expander). `expand.BASE` takes the season's policy when the expander has nothing to do; for Saito it is the ev player (8-season horizon, growth, marks, riots) while he holds one fief, then the reader. All battles fought, the doctrine on, skill 1, 300 seeds, 40 years, against the reader's opening on the same seeds:

| opening | alive at 3 years | at 6 | expanded | unified | years to unify |
|---|---|---|---|---|---|
| reader | 16 | 15 | 12 | 6 | 23-31 |
| ev (tuned) | 29 | 27 | 23 | **13** | **14**-31, median 23 |

The opening is the whole game for Saito: 9% get past it (the #46 figure, unchanged with fought battles), and of those 27, 23 expand and 13 take all of Japan, against a lord who dies in about year 38 (the "lord died" deaths at 38-40 come after unification). **4.3% of Saito games unify**, with every battle fought.

**Honganji and Rokkaku, same test** (300 seeds, 40 years, all fought):

| start | opening | alive at 3 years | at 6 | expanded | unified | deaths |
|---|---|---|---|---|---|---|
| Honganji | reader | 83 | 72 | 55 | 9 (21-39 years) | invasion 236, revolt 47 |
| Honganji | ev | 105 | 92 | 59 | 5 (18-37) | invasion 214, revolt 64 |
| Rokkaku | reader | 8 | 8 | 7 | 4 (18-29) | invasion 295 |
| Rokkaku | ev | 14 | 13 | 13 | 1 (32) | invasion 290 |

**Every start can now unify**, Rokkaku included (Chris had no hope for it; 4 of 300 under the reader). The ev opening keeps more of both alive (Honganji 92 vs 72 at six years, Rokkaku 13 vs 8) but unifies fewer, inside the noise at these counts. Honganji is the different case: it expands as often as anyone (55-59 of 300), and few of those finish, because revolts end them (47-64): its fiefs revolt on a 1-in-20 roll where every other lord's is 1 in 1000 (`revolt_eligible`). Out-expanding beats its 30% tax cap; the revolt rate is what stops it (Chris: Honganji wins by out-expanding).

**The bottom five, ranked** (300 seeds each, 40 years, all fought; unified, reader opening / ev opening): **Hatakeyama 23 / 28** (9.3% at best), **Tsutsui 15 / 17** (5.7%), **Saito 6 / 13** (4.3%), **Honganji 9 / 5** (3.0%), **Rokkaku 4 / 1** (1.3%). The ev opening helps the hunted starts (more clear the opening) except where few survive either way. Honganji with a morale floor of 100 (`expand.MORALE_FLOOR`): 7 / 8 unified, revolt deaths 49 / 59, no change: a human capital's revolt is a staged battle, lost about a third of the time whatever the morale (#45), and Honganji's flat 1-in-20 eligibility ignores morale, so the special rule is its ceiling, not its tax. The win rates of the twelve stronger starts, all fought (20 seeds, 70 years): Oda and Asai 80%, Asakura 75%, Hida and Tokugawa 70%, Kitabatake and Takeda 65%, Uesugi 60%, Miyoshi 50%, Hojo 45%, Ashikaga 40%, Imagawa 30%.

**A player's lord dying is game over** (Chris asked about an heir). `check_and_process_daimyo_natural_death` $9194 calls `retire_human_player_check_game_over` for a player's lord (the AI-player count rises; with no human left, the game-over flag), then `find_fiefs_of_owner` neutralises every fief he held ("lost its leader"). Each goes to `auction_ownerless_fief_to_bidders` $8C75 (neighbours bid gold), and with fewer than two bidders `install_new_daimyo` seats a generated lord (`assign_unique_daimyo_face_code` marks him) in the AI's seat. The heir exists, but not for the player, so the "lord died" losses are counted right. The sim's `natural_death` empties the fiefs without the auction, which does not matter once the player's game is over. Also: a player's five stats are rolled at the new game (450+ in the sim), only the age is historical, so the second variable after the opening is the lord's runway: Anekoji is 20, Miyoshi 38 (Miyoshi is the safest opening but runs out of years).

**Next (Chris, 2026-11-12), by expected gain:**
1. ~~**The other verbs: interior fiefs as depots.**~~ **Done (above).** A fief with no enemy neighbour needs no army, and today it spends its command training. `driver_move $96D1` moves men only, to an adjacent owned fief, up to min(men, the destination's header room), blending morale/skill/arms; led by the daimyo it moves the capital too (the king can retreat inward). `driver_send $9A62` moves rice and gold to an owned fief, capped by the receiver's header (eligibility `build_eligible_province_list(1)`, not yet read). So the interior marches its men one step toward the front each season and sends its surplus forward; the front hires and attacks with what gathers.
2. **Faction collapse.** A fallen capital hands over the whole faction on a 1-in-(drive/10) roll (`game._conquest`, the calculated battle). Cornering the daimyo is the hard part: in a fought battle the lord usually flees if he can, so this term is worth less once battles are fought.
3. **The weak starts' openings, baked in:** Saito-type fiefs need their special opening (#45-#47, ev) to reach the expansion phase at all.
4. Speed knobs: the home shield at the budget line rather than the men; "biggest neighbour removed" in the value. Check plague's share of the invasion deaths.
5. Fought-battle odds for the attacker (an attack doctrine); the 70-year runs use calculated battles throughout.

### #47 — A second objective: survival first, then income (Chris, 2026-11-11)

**`ev.ECON`.** Among moves within EPS of the best survival, take the most harvest income at the horizon's end (`ev.income_capacity`: gold + rice a harvest brings in before upkeep, the marks re-seeded, mean rolls), then the most gold and rice kept. The economy step is scored applied, so tax-then-give plans compete with it. The measure is income, not the Economic Index: the vault records that the index rewards balance and misses the peasant shortcut (#36). Bench (Chris: strong fiefs, longer games; no expansion, so not full games): skill 1, 6 years, 50 seeds, doctrine battles; `evS` = survival only with riots and tax moves, `evE` = + plans, peasants and ECON. Income is the mean over the living.

| fief | player | alive | income y1 | y2 | y3 | y4 | y6 |
|---|---|---|---|---|---|---|---|
| Oda | reader | 47 | 257 | 455 | 726 | 1075 | 1833 |
| | evS | 48 | 257 | 455 | 726 | 1068 | 1817 |
| | evE | 49 | 341 | 580 | 863 | 1258 | 1758 |
| Tokugawa | reader | 41 | 255 | 450 | 709 | 1028 | 1801 |
| | evS | 42 | 246 | 381 | 571 | 837 | 1539 |
| | evE | 41 | 340 | 520 | 790 | 1091 | 1691 |
| Hojo | reader | 29 | 233 | 359 | 546 | 828 | 1628 |
| | evS | 33 | 154 | 273 | 381 | 549 | 1097 |
| | evE | 33 | 178 | 335 | 489 | 721 | 1368 |
| Imagawa | reader | 34 | 210 | 344 | 540 | 823 | 1688 |
| | evS | 42 | 137 | 284 | 400 | 572 | 1131 |
| | evE | 39 | 247 | 407 | 583 | 848 | 1468 |

- **The margin thesis holds** (vault: *The Margin Sets the Intelligence*): on the strong fiefs survival does not depend on the player (47-49, 41-42); on the mid fiefs the EV players keep 4-8 more.
- **The second objective works for four years**: ev-econ leads on income through year 4 on every fief (Oda +33% in year 1, +17% in year 4), and on the mid fiefs it wins back most of what survival-only spends on men. Imagawa: more survivors than the reader (39 against 34) and more income through year 4.
- **The reader overtakes by year 6 everywhere, and the trace says why: defence, not myopia** (my first guess, that the projection never reinvests, was wrong). Oda, 6 games, moves by season. Reader, every year: Spring gold to the peasants (tax +35 once), Summer rice to the peasants, Fall and Winter train. ev-econ, years 1-3: the same gifts, but the gold gift moves to the Fall, straight after the harvest, plus tax-then-give plans. **ev-econ, years 4-6: Fall hire (11 of 18), Winter morale (10 of 18).** The hire dilutes morale and the morale buy repairs it. The growth schedule lifts every neighbour's target 40 men a year, and survival scores those hires above the gift by more than EPS. Real survival barely differs (49 against 47), so either the defence is worth about two games, or the threat is overstated: the projection grows the neighbours without their wars or losses, and it prices battles on Saito's odds table. Per-fief odds tables, and a test without the late hires, would separate the two.

**The hunted gate: economy by rule, defence by forecast** (Chris: the economy was well tuned; the hard part is knowing when to react to neighbours getting larger; once past being hunted, the route to maximum economy is straightforward). `ev.HUNT_GATE = N`: when no neighbour picks him now and `forecast.threats_in` finds none within N seasons, the reader plays the season; otherwise the scorer (survival, then income) decides. Same bench, against the reader. Income is paired (games alive at year 6 under both), so a player that keeps weaker games alive is not charged for their lower income:

| player | alive /200 | Oda | Tokugawa | Hojo | Imagawa |
|---|---|---|---|---|---|
| reader | 151 | | | | |
| **gate N=2** | **158** | -0% | -2% | -5% | -6% |
| gate N=4 | 163 | -1% | -5% | -15% | -12% |
| ev-econ, no gate | 162 | -3% | -6% | -15% | -11% |
| ev-survival | 165 | -1% | -14% | -32% | -30% |

The warning horizon is a dial between survival and income. Strong fiefs pay almost nothing either way (Oda keeps the reader's income at every setting). The mid fiefs buy survivors with income, more dearly at each step: N=2 gives +7 for about 5%, N=4 +5 more for about 10% more, pure survival +2 more for about 30%. N=4 ties ev-econ on both axes, so ev-econ acted on warnings it did not need. **N=2 is the efficient point:** most of the survival gain at almost the reader's income. Which point is best depends on what income buys later; with expansion, income becomes conquest.

**What is left is the opening, and one self-inflicted gate** (2026-11-12). Every death on the bench, under every player, is an invasion. Of the reader's 49, 31 come in year 1 and 18 later; the scorers cut the later ones to 7-9 but year 1 only to 28, and 12 of those 28 fall before the player's first command. Three deaths every player shared were rice 1 beside a full army (Tokugawa Summer 1560 twice, Oda Summer 1562): the Summer gift gave the rice above the upkeep to the peasants (75 -> 1), the fief was not hunted when it gave, and an AI moving later that season passed the budget gate (min(rice, men) = 1) and won against an army with a day of rice. The gift opened the gate it was outside of.

`policy.OPENING["shield_rice"]` (reaction.economy and the reader's cliff gift, Chris): the gift never takes the shield down; hunted and short, buy rice back to the men first (`_rice_slack(targeted=True)`). Mode 1 keeps rice at the men; **mode 2** keeps only past every enemy neighbour's budget (capped at the men). Paired, same 200 games:

| player | alive | saves/losses | income y1 (Oda/Toku/Hojo/Imag) | y6 |
|---|---|---|---|---|
| reader -> reader + shield 2 | 151 -> 155 | 5/1 | -35/-27/0/0% | -2/-3/-6/-7% |
| gate N=2 -> + shield 2 | 158 -> 161 | 4/1 | -35/-27/-1/0% | -2/-7/-12/-7% |
| gate N=4 -> + shield 1 | 163 -> 164 | 3/2 | | -4/-12/-22/-14% |
| ev-survival -> + shield 1 | 165 -> **169** | 4/0 | | -4/-23/-28/-20% |

Mode 2 against mode 1: same survivors, 1-2% more income. The year-1 cost is the strong fiefs' first gift, which was feeding their first harvest; by year 6 it is mostly paid back. Against the reader, gate N=2 + shield 2 saves 11 and loses 1.

**Mode 3: three states, not two** (Chris). *Safe*: no enemy neighbour's share of men passes 47, nobody can pick him, give freely. *Huntable*: some neighbour passes it, picked today or not; the gift stops at the budget gate, and short rice is bought back. *Hunted*: the threat rows. `hunted_by` (picked now) was the wrong test for the gift: Tokugawa was nobody's pick when it gave, Imagawa's share was 52. Paired:

| | alive | saves/losses | y1 income | y6 income |
|---|---|---|---|---|
| reader -> reader + shield 3 | 151 -> 156 | 6/1 | -35/-26/0/0% | -1/-3/-5/-6% |
| reader + shield 2 -> 3 | 155 -> 156 | 1/0 | 0/+1/0/0% | +1% each |
| gate N=2 + shield 2 -> 3 | 161 -> **162** | 1/0 | ~0 | -1..+3% |
| ev-survival + shield 1 -> 3 | 169 -> 166 | 1/4 | ~0 | +3/+12/+35/+5% |

The year-1 cost does not move: the strong fiefs start huntable (Oda and Tokugawa within the share line of each other), so their first gift really was the risk, not caution. Mode 3 is the rule for the reader and the gate; ev-survival keeps mode 1 if survival is all that counts (3 games is inside the noise either way). Against the reader: gate N=2 + shield 3 saves 12, loses 1 (162/200).

**What the gate leaves after mode 3, by cause** (gate N=2 + shield 3: 38 deaths; 12 before the first command). At the player's last turn before each of the other 26, the attacker had the same men in 25 of them: the rival does not hire then strike (once). The player's men fell instead: **16 pile-ons** (an attack held, the battle bled men, a second attack the same or next season finished him), **7 plague** (events, before anyone moves: men to 50-99%; a huntable neighbour passes the share line and comes that season), 3 straight losses at 67-86% share. Chris: neither is a policy problem. A pile-on is decided at the gate (do not get gated) or in the battle (win men); plague insurance is a doubled army at a 50% hit, and the 1-in-50 baked in adds 0.6-2% that does not save you when it hits. Variance, left as it is. The EV scorer misses both by design: it counts only neighbours picking him now, a held battle costs no men in its forecast, and plague is not in it, so a longer horizon could not have helped.

**Mode 4: turn order** (Chris). The player sees who has moved (`m.acted`). Huntable, but every neighbour past the share line has already moved this Summer: the next move that can punish the gift comes after the Fall harvest, so the gift goes as low as the harvest (every roll at its floor) still lifts the rice back to the men (`after_harvest_room`). Paired:

| | alive | saves/losses | income y1 | y2 | y6 |
|---|---|---|---|---|---|
| reader + shield 3 -> 4 | 156 -> 157 | 1/0 | +12/+6/0/0% | +6/+4/+7/+9% | +1/+2/+2/+2% |
| gate N=2 + shield 3 -> 4 | 162 -> 162 | 0/0 | +12/+5/0/0% | +6/+4/+6/+8% | +1/+2/+3/+1% |
| reader -> reader + shield 4 | 151 -> **157** | 6/0 | -27/-22/0/0% | | -0/-1/-3/-4% |
| reader -> gate N=2 + shield 4 | 151 -> **162** | 12/1 | -27/-21/-8/0% | | -1/-7/-11/-11% |

Free income, no survivors lost. **Shield 4 is the rule.** The reader with it keeps 6 more alive at the old reader's year-6 income.

**Typhoons do not need a model** (Chris asked whether dams should be chased as flood insurance). The typhoon (appendix-events) hits each fief 3/40 in half the Summers, 3.75% a year: output x= 0.9*dams % (dams 100 still loses 10%), wealth -1..4. Priced with the harvest itself (`ev.income_capacity`, tax 55, the bench starts): expected cost **0.2-0.5 income a year** out of ~170-215, and dams 100 only halves it. Per gold, a year's income: give 1.5-2.1, build (town) 0.3-0.6, dam 0.07, grow 0-0.13. Output x dams feeds only the rice term, and the reader's income comes from the loyalty and wealth marks the gifts lift. Dams matter only after the gifts cap ((wealth+loyalty)/2 >= header), and even then Build pays about 5x more at these outputs. The typhoon's cost scales with output (dams' value with sqrt(output)), so it matters only for a fief grown into the hundreds, and only for income, never survival.

### #46 — The EV player: Saito's commands priced, not ordered (Chris, 2026-11-11)

**`na1sim/ev.py`, `deaths.py --tail ev`.** Each command is chosen by the survival it buys over the next four seasons, from #45's parts: revolt by the formula, invasion by `reaction.threats` (the ROM's own pick), with each threatening neighbour attacking **65% of seasons** (measured: 1 threat .65, 2 .89, 3+ 1.00), committing its budget × 60-89% (daimyo-led, a coin from a capital) or 50-69%, against the odds table (`na1sim/odds.py` → `odds_f8.json`). A horizon that crosses a Fall runs every fief's real harvest at mean income. A future Summer command buys the least rice; rice 0 after it scores 0. The candidates are morale, hire all, hire to the picker line, Summer rice, or nothing (then the reader's economy step, `reaction.economy`, factored out of `reader_policy` with no change to it). Ties within 0.003 go to the move that keeps the most gold and rice.

Saito, skill 1, 3 years, doctrine battles, against `reader` with `summer_rice_first` + `line_first`:

| | tuning 3000-3299 | fresh 4000-4299 | total |
|---|---|---|---|
| reader | 22 | 18 | 40 (6.7%) |
| **ev** | **26** | **24** | **50 (8.3%)** |
| ev, the reader's move as candidate and fallback | 21 | 20 | 41 |

Nothing was fitted. The parts are formulas or one-off measurements, and the fresh seeds gain as much as the tuning ones. **What the scorer sees that the rule order did not:** spending all the Spring gold (on morale *or* men) leaves nothing for the Fall upkeep (men/2 from gold), so the upkeep dismisses men and more neighbours pick him (seed 3093: 3 threats become 6); hiring just to the line kept 22 gold and left no threat. **What it still misses:** 4-5 revolt deaths against the reader's 0-3. Morale lasts beyond a four-season horizon, so the morale fix is undervalued, and the income that loyalty and wealth buy is not in the score at all (4240, 4275: morale on turn 1, then the economy never grew and the year-2 upkeep cut him to 12 men). The 157-172 games decided before his first command are untouched.

**End-of-horizon value by a longer horizon: it does not work, and why** (same seeds). `HORIZON = 8` reaches the second harvest, where loyalty and wealth pay as income and next year's upkeep dismisses unpaid men; `PEASANTS` adds the gold-to-peasants move. ev8 44, ev8 + peasants 44 (peasants never chosen), against ev 50. Separately, a relative tie tolerance (`EPS × top`) gave 46: shrinking the tolerance at small scores starved the keep-most tie-break, so it stays absolute. The cause shows in 4240: the 8-season score for the turn-1 morale buy was 0.93, and he died at the second Fall. **The projection holds the world still.** The neighbours harvest but never hire or develop, so the far end of a long horizon looks safe, and a long horizon cannot price what pays late (income, peasants). A longer horizon needs the neighbours to move: either a measured growth rate, or their real commands (the ROM's own AI, which the sim runs exactly). Defaults stay `HORIZON = 4`, `PEASANTS = False`.

**The neighbours moved: the AI recruit schedule in the projection** (Chris: hiring runs on a schedule). `GROWTH` applies `ai_vm.recruit_arm_train`'s recruit in expectation each projected season: about 90% take the military pass; below min((year−1559)×40, cap) men, recruit with probability (skill+3)/10, hiring min(half the gold surplus ×10/rate, room to (year−1559)×100) and paying the half-surplus; the year rolls at Spring. First, what the late attacks are (300 games, ev, 149 attacks after his first command): 95 were already threats at his last command (73 right after the first), 30 a pick flip or the 1-in-100, 14 his own shield falling, 10 the attacker's budget growing. **Only 1 came with the attacker hiring men**: the 1560 cap is 40, so early on the AI barely recruits. The schedule works through *relative* standing. In 4240 the killer (budget 77) was not picking him in the frozen projection; two years of everyone else growing made him its weakest neighbour. Results, alive of 600: ev 50; ev + growth 52; **8 seasons + growth 53** (the frozen 8 seasons gave 44); + peasants 53 (never chosen). The gains over 50 are a few games, inside the noise; the clear effect is that growth turns the long horizon from worse (44) to level or better (53). Revolt deaths rise to 6-7 of 300: with the neighbours growing, men gain value over morale. New defaults: `HORIZON = 8`, `GROWTH = True`. Still open: income is never worth buying (peasants never chosen), so the economy is not yet priced.

**The projection is shared plumbing now: `na1sim/forecast.py`** (Chris: growth matters for every fief; an economy that builds while the neighbours grow gets invaded). `step` advances one projected season (the year roll, the AI recruit schedule, every fief's harvest at mean income); `held` undoes anything done inside; `projected(m, n)`, `threats_in(m, idx, n)` and `neighbours_in(m, idx, n)` answer *who picks me, and how big are they, n seasons from now if I stand still*. `ev.survival` runs on it (regression: 28/300, identical causes). On Saito's start, the three big neighbours' budgets shrink over three years (fief 4: 124 to 64): their men stay level while the upkeep outruns the harvest. The forecast does not model AI building, arming or wars, so that part is approximate.

**Pricing income (Chris: price income properly).** Why the peasants move was never chosen: **a projection bug.** Harvest income is computed from low-water marks that Summer re-seeds from the live stats (`game.reset_marks`, $A066), and `forecast.step` did not re-seed them, so loyalty or wealth bought in the projection never paid. Fixed (`marks=True`). With it, on Saito's start (income 17 gold / 12 rice, upkeep 19): 28 gold to the peasants makes 28/23 a year; tax 55 alone 41/27; **tax 55 then the give 72/58, against give then tax 61/47** (Chris: the gift lands on a lower base; the tax cut is a percentage). The same holds from loyalty 50 (74/60 against 64/50) and 70 (76/62 against 66/52), and from 70 the season between costs nothing (loyalty 46). **Riots, measured on his capital** (`game._riots`): the sim's human pays all his gold (`RIOT_PAY`), which settles a riot only if loyalty ends above 25 having risen more than 5; unpaid, the staged battle is fought against the fief's **output** (plus up to half the men when charisma < 70 + rng(skill)). With output 28 against 38 men he wins 99-100%, so a riot costs Saito his treasury, not his fief. It turns deadly where output outgrows the army, and on the second riot, when the gold is gone (Chris). New `ev` switches: `RIOTS` (riot risk priced, tax moves offered), `RIOT_SETTLE` (the settle rule and an output-sized battle on the odds table), `PLANS` (two-move plans: tax now and give next season, or the reverse), `PEASANTS`. Results, alive of 600 (8 seasons + growth): marks fix 53; + peasants 54; **+ riots and tax moves 57** (32 + 25); + settle, + plans, + peasants: 57, the same games. **Why the refinements cannot show on Saito:** of 553 decisions in 300 games, 267 had a best score ≥ 0.99 (every move survives, so they tie and the reader's economy step decides, which already taxes as loyalty allows and gives in Spring), 139 ≤ 0.01 (nothing helps), and only 147 lay between. Income moves were taken 22 times and changed no outcome. A survival score is blind exactly where the position is safe: the margin thesis inside one game. The fix is a second objective for when survival saturates (economic value at the horizon's end, e.g. Chris's Economic Index Σ∛(town·output·wealth)), judged on longer games or a stronger fief. Defaults: `MARKS` on (no change at 53), the rest off.

### #45 — Saito's choices priced from the formulas: revolt, rice 0, battle odds, and the daimyo's doubling (Chris, 2026-11-11)

**Chris: every early choice is an expected value on the current state; derive it, and use the sim to check.** These are the parts. Saito at start: 38 men, morale 21, 29 gold, 25 rice, charisma 102 (so morale alone sets his revolt eligibility).

- **Turn 1.** Gold into morale gives 41 at any rate; a hire blends in recruits (morale 40-59) and reaches about 31 at the cheapest rate (+20 men) and 25 at the dearest (+6).
- **Revolt.** The chance a revolt lands on him is about 0.15 × eligibility per season (Summer half); Appendix D is corrected. That is 12% at morale 21, 8% at 31 and 2.6% at 41. For a human capital a revolt is a staged battle, which he loses about a third of the time **whatever his morale** (24% at 24 men, 36% at 38, 42% at 58, 200 fights each): the rebels' stats are 40-59% of his, so he takes every comparison anyway. Morale only decides whether the revolt fires. Dying of revolt per year, until the first one: about 15% at morale 21, 10% at 31, 3% at 41. A won revolt lifts morale 30+, which ends the risk.
- **Rice 0 after the Fall harvest is death**, not a smaller army. Upkeep takes min(gold, rice) when short, so short rice goes to 0; the attack gate (`min(defender rice, men)` against the attacker's budget) then passes for every neighbour; and `battle_init_defender $92CA` makes a rice-0 defender lose before the battle starts. Forcing his rice to 0 after the year-1 harvest (gold untouched, 300 seeds): **52 of 52 dead that Fall**. Rice 1-9 lost 2 of 5. Rice is a hard limit, not a trade: the EV is only over the gold left once the harvest is safe.
- **Battle odds** (200 real starts on Saito, his men 20-130 × the committed men 20-250, his rice at 30 days, the doctrine, no retreat; 19,800 battles). The ratio decides it. Holds, by attacker/his men:

  | ratio | <0.75 | 0.75-1 | 1-1.25 | 1.25-1.5 | 1.5-2 | 2-2.5 | 2.5-3 | 3+ |
  |---|---|---|---|---|---|---|---|---|
  | daimyo-led | 100% | 87% | 51% | 23% | 15% | 12% | 13% | 12% |
  | a general | 100% | 100% | 89% | 63% | 25% | 10% | 1% | 0% |

  Weighted by the real commits (40-120 men, mostly 80-100): he holds 19% at 30 men, 26% at 40, 35% at 50, 50% at 60, 65% at 75, 80% at 90. About a point of holding per man in the 40-60 range, so the cheap hire (38 to 58) is worth about 20 points if he is attacked. A first estimate puts the turn-1 crossover at a hire of about 10 men (a rate of about 25-30), to be checked by the EV player.
- **Why a daimyo-led attack does better at close odds.** Not his stats: both kinds take 92 of the 100 weight points against Saito. It is the strength formula. `ai_eval_battle_strength_total $9C88` adds a unit's men again when its **side's** bit7 is set. The defender's bit is "this fief is a capital"; the attacker's is the daimyo-led bit, a coin (`rng_mod(2)`) when the AI attacks from a capital. Oracle `combat_tactical_check` gained two daimyo-led cases: a 10-man attacker unit is 29 without the bit and 39 with it, ROM = sim (21/21). Ch.17 said the bit was the defender's only (written before the attacker's meaning was known) and is corrected. Clearing the attacker's bit on the same starts (his men 50) takes Saito's holds from 56% to 92% against 50 men, and from 31% to 82% against 60. So the daimyo cancels a capital's doubling, and against a non-capital he doubles outright. His cost is the kill or the flight (ch.21). That cost sets the 12% floor, and an AI daimyo flees before it costs him his faction. **When to bring the daimyo:** odds close to even, against a capital. Against a 2:1 edge he adds little and risks everything.

**Next.** An `ev` tail on these parts: rice first as the hard limit; then revolt (formula), the picker line (`men_line`) and this odds table for the leftover gold. Compared with `reader` (22 tuning / 18 fresh) on the same seeds.

### #44 — The setup can be steered: the entry atlas, two endings the sim had wrong, Echigo and Mino (Chris, 2026-11-11)

**Why the attackers' setups looked so varied** (Chris: more variety than the rules implied). The rules hold; most of the variety is built in. By entry side, on the 299 captured Saito invasions and 50 redraws of each start's dice: **north, south and west**, the commander and two guards form a fixed three-cell block at one of two places, chosen by `rng_mod(2)` (the other flip is forced by the side); **east**, all five units drop at random (the mirrored scan of #43 never finds a cell, and the guards are only placed after a successful scan); **slots 3-4 always drop at random**. The coin is a plain draw, not terrain. Terrain moves the landing instead: on **12 of the 28** scanned entries in the 17-fief scenario, water, mountains or the castle ring cover a corner and push the commander along the scan (Noto from the west lands on (1,4) or (1,2); Iseshima from the north on (9,0) or (0,2)). In the real game the dice are frame-driven (`syscall_rng_next` $C1C3), so the attacker's whole setup depends on the frame of the player's last placement press: a TAS lever, not a player's.

**The entry atlas** (`tools/battle-entry-atlas.py`, `assets/maps/battles/entries/`): every fief, every side it can be invaded from (with the neighbours using it), every coin outcome, drawn on the fief's true-colour map with the units as the game draws them (`tools/render-battle-setup.py`; `draw_unit_count_digits` $89DF stamps a 4x2-tile overlay: the slot digit, or tile 178/179 on the commander for a daimyo or a general, the side's 3-tile flag, the men). Everything comes from the sim's ROM transcriptions run with the flips scripted; the one real start in `traces/` (`b2-startbattle.dmp`, Mino from the east) matches the east rule.

**Two endings the sim had wrong** (both oracle-checked against the bytecode; `oracle_vm` 21 / 21):
- **A daimyo-led attacker who loses hands his whole faction to the defender.** `apply_conquest_outcome` $E117 tests the *loser's* daimyo-led bit, and `reassign_fiefs_to_conqueror` $DED4 works in both directions; the sim had only the attacker-won half (`conquest[atk-lost-daimyo-led]`). Killed, starved or timed out, any defender win against a leading daimyo takes his faction (Chris's experience: kill a daimyo who leads his army and his fiefs come with him).
- **AI daimyos never fled.** The flight builds its destination list in `$6F4F` after `load_fief_neighbor_list` $DAAB of the defending fief; the sim read the buffer stale, so no AI daimyo ever left a battle (`combat_flee_check`, 4 / 4). The rule: at the start of his own action, a daimyo-led commander flees when **his unit's men doubled are under the men of the enemy units adjacent to him** (`build_reachable_enemy_target_list` $A0F3, the six neighbouring cells), **or** his side's rice is under two days' ration (`side_has_rice_for_day` $836A, ceil(men/15)). A flight clears the bit (`end_war_relocate_capital` $8F55), so it never pays the faction; both armies' survivors, rice and gold still garrison the defender.

What that means, measured at Echigo: the AI commits rice equal to its men, 30 days, so a daimyo-led attacker **flees for rice around day 28 and never reaches day 30**; the faction comes only from a kill. Per daimyo-led invasion, the mean change in Uesugi's holdings: killed, +1 fief (Musashi), +65 men, +185 rice, +111 gold; fled, +32 men, +62 rice, +80 gold. Crowding his commander is what makes him flee (Chris's practice: hold the killing blow until the strike can come in one round).

Every whole-game figure before this entry (#36-#43) was measured without both rules. Rerun: Saito, skill 1, 3 years, 300 seeds, default **1.7%** (was 0.3%), `reader_policy` **3.7%** (was 1.3%), reader with the doctrine fighting his battles 5.0%. All 17, 6 years, 300 seeds: skill 1 mean **68.1%** (Uesugi 91.3, Hojo 69.3, Hatakeyama 14.7, Honganji 15.3, Tsutsui 15.7, Saito 1.7, Rokkaku 0.0, the other ten 86-99); skill 2 **63.3%** (Hojo 45, Honganji 6, Hatakeyama 2, Tsutsui 1, Saito 1, Rokkaku 0, the rest 82-100).

**Echigo: the defender decides the setup** (ring terrain: the castle (5,2) inside a corridor along row 1, the attacker's strips outside it). From the **south** (Hojo, 120 of 129 invasions) only (0,2) and (10,2) are open in the scanned row: commander on the seat, units on (8,1) (7,1) and (2,1) (3,1), and whichever way the coin falls two of ours are 2 hexes from his commander along row 1, which his random drops can never reach (it is outside his strip). From the **west** (Kaga, Shinano), all five on (0,1) (0,2) (1,1) (2,1) (3,1) fix the **whole** enemy layout (commander (0,4), guards (0,3) (1,4), random drops on (2,4) (3,4)), sealed in his corner (Chris); our commander walks home from (3,1) in 2 days, since the cover only matters while he deploys. `na1sim.plans.PlanPlayer` and `na1sim.plantrial` (paired replays, the attacker's men and rice scaled), 116 captured invasions on the fixed sim, held / fiefs gained:

| attacker | AI no retreat | strike | hold | run |
|---|---|---|---|---|
| x0.5 | 96 / 15 | 97 / 7 | 96 / 7 | 94 / 11 |
| x1 | 92 / 19 | 93 / 7 | 93 / 14 | 73 / 6 |
| x1.5 | 72 / 15 | 80 / 13 | 78 / 14 | 43 / 2 |
| x2 | 58 / 6 | 58 / 4 | 58 / 5 | 21 / 1 |
| x3 | 24 / 2 | 32 / 3 | 32 / 3 | 3 / 0 |
| x4 | 9 / 1 | 17 / 2 | 17 / 2 | 2 / 0 |

For holding the fief there is **no size at which decapitation gets too risky**: strike is best or tied everywhere and its edge grows with the attacker; running never wins (30 days of rice outlast the clock). For the faction it goes the other way: strike makes the Hojo daimyo flee (35 of 51 at x1); *hold* (a unit steps next to him only while our adjacent men stay at or under twice his) doubles the kills; the AI's own, less crowding play kills the most at x1. A weak daimyo-led attacker (x0.35) flees from any single unit next to him, so only staying away keeps him in the battle. About a seventh of the daimyo-led battles are lost to Echigo's own rice running out, whatever the plan.

**Mino: the spiral and the gate** (Chris: a counter-clockwise spiral ending at the castle; force the attacker to start far for a starve plan). Days of march to the castle (6,1): the top right is 20, then down column 10, west along row 4, up column 0, east to the castle. His commander's landing on the two coins, by side: north (0,0) 6 days or (10,0) 20; south (0,2) 7 or (10,2) 18; west 3-10 everywhere; east random, 14-20. **Three units force the far end on both coins**: north (0,1) (2,2) (3,0) puts him on (10,0)/(9,0), 20 days; south (0,0) (0,1) (2,2) on (10,2), 18 days; the fourth unit must stand east (e.g. (6,3)) or a near landing reopens; the west tops out at (3,4), 10 days. And **(3,0) is the castle's one gate**: its only outside neighbour is (2,0), so the castle is fought one unit at a time. The starve plan as built (far push, then hold the gate) at the 20x5 start holds 51 of 317 against the strike script's 55. It delays the loss (north from day 18 to 25), but only the commander and his guards are pushed (slots 3-4 drop 8-11 days out, in the north even inside the gate on (4,0)/(4,1)), the west attacker starts at the gate, and these armies outnumber Saito 2-3x with 30 days of rice. **What works is one-man units as scan tokens**: the scan reads where units stand, not their size, so with the 96/1/1/1/1 Assign four one-man units steer the landing while the commander keeps the army on the castle. Held of 317: AI 39, strike script 96, gate 108, **far push + hold 114** (west 40 against 22; at 2-3x men 45 against 27), the best Saito battle figure yet. **But the Assign does not pay in whole games** (Chris expected it to lose to buying men). Saito starts with 29 gold on every board, so a turn-1 Assign (30) is impossible. Assigning 96/1/1/1/1 at the first command that can afford it, with a battle player that uses the far-push hold plan once the split is heavy and the doctrine otherwise (`plans.BySplit`, `deaths.py --tail reader_assign --combat plan8:hold:bysplit`): skill 1, 3 years, 300 seeds, **1.7%** alive against **5.0%** for the same player without the Assign; all the gold into men on turn 1 gives 1.0%. The turn and the 30 gold cost more than the better battles return.

Half of Saito's invasions are daimyo-led (150 of 318): Tokugawa from the south 41, Takeda from the east 34, Asakura from the north 32, Oda from the west 30. The AI defence never kills one (its 20 holds against Takeda are all his flights, mostly for rice), so every leader kill is a faction left on the table.

**Open.** Pushing slots 3-4 back in the north (they land behind the gate). A decapitation chokepoint against Oda from the west. A hold rule that estimates a one-round kill. The run plans by side (Chris: from the west at Echigo, slide everyone right in step; from the south, circle the castle away from him).

### #43 — The pocket, tested: decapitation pays to about 2:1, and the sim had the wrong armies (Chris, 2026-11-10)

**The sim's unit split was wrong for every fief.** `setup.build_board` seeded `province_unit_type_pct` $76A9 with 50/5/5/5/5 (sum 70), half of `ai_reinforce` $960C's rare reseed (which adds 30 and sums to 100). The scenario's record is **20/20/20/20/20**: every SRAM dump in `traces/` (six, 1560-1562) has the player's fief at 20x5 and the AI's at about 32/27/20/10/11, which is $83E2's `init_daimyo_arms_record` $839A (rows 3-4 into 0-1, AI fiefs only) applied to 20x5 (Chris: the player starts 20x5 until an Assign, which turn 1 cannot spend). Fixed by seeding 20x5 before the ROM's own $83E2 runs; its RNG draws are unchanged, and a built board now matches the dumps. **Every tactical-battle figure before this entry was measured on the wrong armies**, including #36-#42: Saito, skill 1, 3 years, 300 seeds is now **0.3%** default (was 2.0%) and **1.3%** with `reader_policy` (was 4.7%), with his battles still fought by the AI logic.

**The harness.** `na1sim.battles` saves the start of every battle the human defends and replays it bit for bit (Saito, recaptured on the fixed board: 357 / 357). `na1sim.strike` adds a human player: `tactical.HUMAN`, gated where the ROM hands a side to the player (`battleside_not_state5_or_resting`), deploying as `player_interactive_unit_move_loop` $9A18 (any free, unblocked cell, slot order) and fighting through `human_command_loop`, a transcription of `combat_command_dispatch_loop_per_unit` $AC7F with Move / Attack / Pass. Move and Attack each return 0, so a unit gets one of them a day (Chris: attack is moving into the enemy's cell). Off by default; the default path replays bit-exact.

**Correction to #42: the scan reflects off the strip's max.** `rng_search_combat_rect_for_unit_cell` $9954 reverses with `x = flip ? xi : x_max - xi` (C and transcription agree). From the **east** (x 7-10, flip_x forced 0) every scanned column is 3..0, outside the strip, so an eastern commander *always* falls to the random drop, uniform over the free strip cells and with no check for our units. From the **south** (y 2-4, flip_y forced 0) only row 2 is scanned. North and west scan from one of two corners. On the captured Saito invasions: E 87 / 87 random (14 cells), N 60 / 60 on (0,0) or (10,0), S 69 / 69 on (0,2) or (10,2), W 83 / 83 on (0,0) or (0,4) (one (0,3)). #42's east pocket and blanket at Mino assumed a scan and do not apply. The exposure differs by fief and entry (Chris: Noto can only be attacked from the south); a cross-fief sweep is open.

**The arms** (299 invasions, paired, the human never retreats): *control* (the AI's placement plus the strike script: a unit next to the enemy commander attacks him, a striker otherwise steps toward a free cell next to him, anything else runs the AI logic); *single* (one striker placed to engage by day 2 from either corner, the rest beside the seat); *contact* (maximise P(any unit engages by day 2)); *pocket* (force one landing cell on scan edges, maximise the units that engage it); *lead* (the pocket with Saito's commander striking too).

| held | AI | AI, no retreat | control | single | contact | pocket | lead |
|---|---|---|---|---|---|---|---|
| all 299 | 18 | 31 | 51 | 24 | 28 | 27 | 8 |
| days of food under 20 (34) | 11 | 23 | 28 | 9 | 3 | 3 | 1 |
| 30 and up (265) | 7 | 8 | 23 | 15 | 25 | 24 | 7 |
| attacker 60-80 men (50) | 0 | 0 | 7 | 0 | 6 | 6 | 0 |

**The doctrine, measured: 53 of 299 against the AI's 18.** Short-fed: hold the castle (control: strike only what comes next to you). Long-fed: contact. The best arm per battle would hold 65. Pocket vs single, paired: +14 / -11 overall, +13 / -4 on long food, +5 / 0 from the north (Chris's resilience reading: several units around the landing outlast one striker). Sending the commander out (*lead*) loses the castle and him.

**How far decapitation reaches** (long-fed attackers, doctrine vs AI, by attacker:defender men): under 1:1, 6 / 9 vs 4; 1-1.5, 7 / 20 vs 3; 1.5-2, 6 / 38 vs 0; 2-3, 6 / 163 vs 0; 3 and up, 0 / 35. Even or better wins most, the defender's edge stretches it to about 2:1, and past 3:1 starvation is the only hope (Chris's expectation for big armies).

**Assign is the big lever** (Chris: a player has 20x5 until he spends a turn on it; the AI reshapes for free). Grounded and oracle-checked: `effect_assign` (bank 1 $AC11) edits $76A9 + fief*5, the split the battle deals men by; the editor moves points between rows (the commit, `commit_arms_record_from_buffer` $ABBD, is cancelled unless the pool is 0), keeps row 0 at 1 or more, and lets row 2 rise only under arms/50 + 20. Now in the sim as `vmprims.driver_assign` (men > 0, 30 gold debited on a commit), `assign_reachable`, `commit_arms_record` (`oracle_vm.assign_commit_check`: 4 / 4 MATCH vs the bytecode). The same audit found the sim's `apply_conquest_outcome` missing the musket cap the ROM applies after merging the forces (`cap_arms_at_index` $E08B; also after Move and Hire, which the sim had): fixed, and `combat_conquest_check` now diffs the split (5 / 5 MATCH, 20 / 20 routines). **The AI's free reshapes:** `init_daimyo_arms_record` at setup (AI fiefs only, about 32/27/20/10/11) and `ai_reinforce` $960C's reseed (50/5/5/5/5 plus six +5s, 1% a turn); the player gets neither.

The sweep (`strike.py --split`, the 299 starts, held):

| split | AI, no retreat | control | single | contact | pocket |
|---|---|---|---|---|---|
| 20/20/20/20/20 (start) | 31 | 51 | 24 | 28 | 27 |
| 40/15/15/15/15 | 35 | 63 | 47 | 36 | 29 |
| 60/10/10/10/10 | 50 | 76 | 61 | 49 | 43 |
| 80/5/5/5/5 | 61 | 85 | 79 | 79 | 64 |
| **96/1/1/1/1** | 78 | 83 | **96** | 80 | 77 |
| 70/10/20/0/0 | 69 | 68 | 83 | 64 | 61 |
| 1/40/20/20/19 | 25 | 36 | 21 | 26 | 38 |

Everything in the commander on the castle seat wins most: 96/1/1/1/1 with one one-man striker holds **96 of 299, five times the AI's 18** (66 of the 265 long-fed). The castle commander is the piece the battle turns on (Chris: the castle is a big defence piece). The pocket is best only when the men are in the strikers (1/40/20/20/19: pocket vs single +25 / -8 on long food, Chris's multi-unit resilience), but an empty commander loses more than the pocket saves. The catch is the turn: an Assign costs an action and 30 gold, and Saito is attacked before his first action in about half his games.

**Wired into whole games:** `strike.Doctrine` (short-fed `control`, long-fed `contact` by default; rebels and the player's own attacks `control`) as `tactical.HUMAN`, with the human never retreating: `deaths.py --combat doctrine` (or `--combat SHORT,LONG`). Smoke-tested only (Chris: no reruns needed; he expects little from no-retreat alone: a retreat is an instant loss, but fighting on often ends to the man, or so small the fief falls that turn or the next).

**Open.** A policy that spends the Assign (when, and to what: 96/1/1/1/1 against a wait-and-see 20x5). Bribe (`resolve_attack_apply_casualties`: morale + Charisma + rng vs morale + Charisma + 2·skill, defectors join the commander; it re-prompts, so possibly once per turn at no action cost): parked (Chris: little hope for Saito's poor troops and gold, probably worse; worth knowing exactly). The landing model ignores his random slots 3-4. The setup's variety and how far it can be steered: #44.

### #42 — The battle is chess: deployment, the AI retreat, and decapitation (Chris, 2026-11-10)

**Deployment, from the ROM.** The defender sets up first (`battle_init_defender` ends `cur_combat_side = 1`, $935C; `deploy_both_sides_units_loop` $9B07 starts from it), and since each day's loop flips the side twice, the defender also acts first every day. A human side places interactively (`player_interactive_unit_move_loop` $9A18); an AI side runs `ai_place_combat_units_random_or_smart` $99D2:
- **AI defender:** the commander (slot 0) on the castle seat (`find_free_tactical_placement_cell`, the first castle-bit cell). If the attacker out-strengths it, the rest ring the seat; otherwise they drop on random cells.
- **AI attacker:** confined to an entry strip set by the compass bearing between the fiefs (`set_combat_arena_rect_by_approach`: 3-4 columns or 2-3 rows), and barred from the six cells around the seat (`tile_blocked_for_placement`). Its commander takes the **first cell with no defender unit adjacent**, scanning the strip from a corner chosen by two coin flips, one of them fixed by the approach edge; up to two units fan out around it, the rest drop at random inside the strip.

So against an AI attacker, a human defender knows the strip, knows the commander lands at one of two scan corners, can push that landing cell along the scan with his own placement, and moves first.

**The AI retreat.** `ai_claim_province_when_strong_enough` $A84D is not a conquest trigger: when a daimyo-led commander's own men doubled are under the men of the enemy units next to him, or his side's rice is under two days' ration, he relocates the capital and gives the battle up (the exact rule, and the sim's missing neighbour list, in #44). The ROM runs it only for an AI side; the sim fought the human's battles with the AI logic, so Saito's battles were mostly ended by his own retreat (83 of 100 seeds, days 6-26). Knob `no_retreat` (tactical.py; off by default). It saves nothing: 2.0% → 2.3% (1 / 0) at skill 1, 0.3% → 0.3% at skill 2, because without it 75 of those 83 battles end with **his commander killed** instead, and the wins stay at about 27 in 100. The retreat was pre-empting a decapitation. The battle is decided by the commanders, in both directions.

**How Saito wins** (300 seeds, skill 1, the AI fighting his side; 363 battles). Rebels (his own revolts and riots): 40 of 63. Invasions: 36 of 300, and by the attacker's men: under 40, 7 / 24; 40-60, 10 / 42; **60-80, 1 / 61**; 80-120, 6 / 150; **120 and up, 12 / 23**. 19 of the 36 are against Takeda's coin-doubled army (about 164 men): an army eats men/30 rice a day (`consume_daily_battle_rice` $830B), so 164 men arriving with about 50 rice run dry near day 18 and lose (code 4) with **about 55 men still standing**, and those survivors garrison Saito's fief with no rice: the 38 → 141 of #41. The other wins are decapitations (15), mostly of small, short-supplied attacks. The 60-80 band is the attacker's sweet spot: big enough to win, small enough to stay fed. Not a bug: Echigo's ring (#36) seen from inside the castle. Starving them out wins the battle but not the Fall.

**Doctrine for a combat player (Chris).** Read the attacker's days of food, its rice over men/30. Short (Takeda's 9 days): turtle, the commander in the castle, and win on the clock. Better still, spend Saito's own men in attacks along the way: the garrison's morale blends by men (`transfer_force_triplet` $DF73), so fewer of his low-morale troops raise it, each side burns only its own men/30, so his losses save his rice, and the attacker's losses are fewer mouths joining him; the price is a slower starvation and a longer exposure of his commander. Long: go for the commander, steering where it lands (above). The small battles (under 60 men: 17 of 66 won now, mostly by decapitation) are where deliberate play should gain most. Movement is one hex a day, no more, no less (Chris); the grid's columns are offset by half a row, six neighbours (`step_coord_by_direction`).

**Gaming the setup (Chris: one hex a day, units act in slot order, 55 cells and 30 days, so the setup's dice decide most of it; the rice rule sets the tone first, delay or decapitate).** The lever is the attacker's commander rule: it takes the first strip cell with no defender unit adjacent, and if there is none it falls to the random drop inside the strip, which can land next to a defender, and the defender moves first. Blanketing the strip (every valid cell a unit's or next to one; the commander on the seat, four units free): Mino, 60 seeds of battles, Takeda from the east 14 cells, **3 units**; Asakura from the north 18, Oda / Kitabatake / Asai from the west 17, Tokugawa from the south 25, **more than 4**. So a full blanket works only against Takeda, the attacker the rice rule says to starve. A partial blanket still steers the landing to the first uncovered cell in the scan (one of two corners), which puts a strike unit two hexes off: step in on day 1, strike on day 2.

**The pocket (Chris).** Cover all but one or two strip cells, so the commander must land in the hole; nothing of the defender's is next to it, so place the strikers at exactly two hexes, step in first on day 1, and win the race. Mino, four units at most, the commander on the seat: a **1-cell pocket exists against 5 of 6** attackers. Takeda (E) at (7,4) with 3 units, 2 of them two hexes off, 3 open neighbours; Oda, Kitabatake and Asai (W) share one placement, (3,4), 2 strikers, 2 open neighbours; Asakura (N) at (7,2), 3 open neighbours but no striker two hexes off; Tokugawa (S, 25 cells) none. A one-cell pocket takes the corner coin out of it. **The snag: bodyguards seal a tight pocket.** The attacker places slots 1-2 on the commander's first free neighbours (`ai_place_unit_in_free_slot_resolve_coords`, which does not check for defenders), so a hole with 2 open neighbours, like (3,4), is filled by his own escort: he cannot run, and he cannot be reached until a guard dies. A pocket wants **3 or more open neighbours**, one left after the guards. Untested in battle: his day-1 move and the strike odds against a commander holding about 70% of the army.

**Open, for a combat player:** what it takes to kill a commander that holds most of the army (the base split is 50/5/5/5/5, so about 70% of the men; Assign can change it), and whether steering the attacker's commander to a known cell and striking first turns the 27 wins into more. A battle harness that replays the captured start of every player-defended battle would measure a placement policy far faster than whole games.

**The harness, step 1 (2026-11-10).** `na1sim.battles` (capture / replay / verify): Saito, skill 1, 3 years, seeds 3000-3299, the expand tail: 376 human-defended battles, a plain replay **bit-exact on 376 of 376**, 1.6 s for all of them. Baseline held: rebels 36 / 55, invasions 43 / 321; by the attacker's committed men under 40, 10 / 34; 40-60, 13 / 43; **60-80, 0 / 52**; 80-120, 8 / 168; **120 and up, 12 / 24**; by days of food (rice x 30 / men) 10-19, 25 / 28, 30 and up, 18 / 293. The shape is the one above; the counts differ (376 vs 363) because the probes behind the figures above were not saved, so their settings are unknown. These records are the baseline from here. "Held" = the fief keeps its owner (the engine's winner flag names the DEFENDING province when the attacker wins).

### #41 — Rice for targets only, Saito is decided at T1, and search on one seed set (Chris, 2026-11-10)

**#40's upkeep rule on all 17** (`upkeep_rice=1`, default tail, 300 seeds paired, 6 years). The mean did not move (skill 1 66.3% → 66.6%, skill 2 61.5% → 60.4%) because it was two effects cancelling. Split by whether the seed was attacked with the rule off: attacked games 97 saved / 6 lost (skill 1), 66 / 6 (skill 2); never-attacked games 3 / 72 and 5 / 121. Imagawa fell 90.7% → 77.0% and 84.7% → 69.0%, Hida and Kitabatake fell too, all by invasion in years 1-2 with fewer men at death (Imagawa 52 → 41): spending Summer on rice left them under the grudge line and **made them targets**. Chris's reading: off target, tax/give is the standard and sets up the harvest; a target hires first (Men, then Tax if that lifts it out of range); only a target still in range buys rice, to rice = men before and after the harvest, and sees to the economy after.

**The upkeep is read after payday.** The harvest sweep runs income, debt, then upkeep (`harvest_income_sweep_all_fiefs`, appendix §harvest), and mode 1 judged the rice before the harvest. `upkeep_rice=2` (`policy._gate_rice`) forecasts the harvest by running `game.harvest_fief` itself on a snapshot with every income roll at 0 (`policy.harvest_after`; memory and RNG restored, checked). 13 fiefs, 300 seeds, 3 years: attacked games 45 saved / 4 lost (skill 1) and 20 / 1 (skill 2), never-attacked 0 / 6 and 0 / 7; Imagawa 0 / 0. Takeda +4.3 and +4.0 (13 and 12 saved, 0 lost), Uesugi +5.0 at skill 1. Mode 1's Tokugawa and Ashikaga gains died in years 4-6 off, outside the window; Chris: the early game is this rule's job, later the economy fixes it. Still off by default.

**Saito is decided at T1.** Default, 300 seeds, skill 1: 270 games attacked in the first Spring (36 survive, share 80), 19 in Summer, 27 in Fall (1 survives, share 93); 160 of 298 deaths come **before his first action** (169 of 299 at skill 2). The T1 survivors hold the blended armies (seed 3100: 38 → 141 men) on a harvest of about 26 rice against an upkeep near 65, so the Fall upkeep zeroes the rice and the share-100 attack follows: **winning too well** (Chris). Mode 2's 1-rice line kept that army and moved the death to year 2; mode 1 spent all the gold, made gold the short one, and the upkeep cut the army to what it could feed. Buying rice beats a Summer economy here because a tax raise scales a 26-rice harvest, while the purchase is ~35 rice now (two traced seeds). The opening search (`hatakeyama.py --fief 8`, Spring men moves, depth 3, 100 seeds) found men/tax at 25-67% on boards with 0-1 doubled neighbours and rice on 2+; **on 300 fresh seeds** that fell to: default 2.0%, default / rice / tax40 4.0%, hire 3/4 / tax 2.0% (20% / 5% / 0% by 0 / 1 / 2+ doubled). About 8% of games end in a revolt from the morale-21 start. What is left is the T1 battle itself.

**Method: search on one seed set, validate on another.** The 100-seed beam fit its own seeds (one board class 25% → 5% fresh); Hatakeyama's 30.7% held because it was confirmed on fresh seeds.

**Extended combat (Chris), tried and dropped for T1.** A won defence garrisons both armies' survivors, rice and gold (`apply_conquest_outcome` $E03C), so a player who is winning fights on: `tactical._extend_won_defence`, X men a day in all (half each side), each side burning men/30 rice (`consume_daily_battle_rice` $830B), until the garrison passes the post-harvest feed line; knobs `extend_x`, `extend_stop` (1 rice above 0, 2 also next year's upkeep), `extend_floor`. Saito, 300 fresh seeds, paired, X 20 / 40 / 60: without a floor 2.0% → 0.0-0.3% (X=40 sustain: 0 saved, 6 lost), every loss cut to 0-22 men and taken by a **second neighbour the same Spring**: the big blended army is his shield until the hunters have moved. With the men floor (never below the size `hunted_by` passes over: *big enough not to be the runt, no bigger than he can feed*, Chris) 2.0% → 1.0-1.3% (1 saved, 3-4 lost), the rate irrelevant. The reach is the problem: of 300 games 161 die before his first action and only 28 win a T1 battle (6 already alive at year 3). The cut belongs at the Fall upkeep, after the hunters move, not in the battle. Off by default.

**Saito as a new player: `reaction.reader_policy`** (Chris). The T1 battle can come before or after his first command, so a turn-numbered opening cannot tell a fief that just won a big garrison from one that did not, and a Spring hire on top of a won battle makes the upkeep worse. The reader takes the first that applies each season: cliffs (morale, then loyalty); the runt (a neighbour would pick him and can pay: hire to `men_line`, no further); Summer, an army that cannot be fed through this upkeep and the next buys the least rice that can (`policy.buy_rice_to`; when gold is then the short one, the upkeep dismisses the rest); else the economy (tax as loyalty bears it, Summer rice, Spring gold, train). Saito, 300 fresh seeds, year 3, paired: **skill 1 2.0% → 4.7% (8 saved, 0 lost), skill 2 0.3% → 3.0% (8 / 0)**, the best Saito figure on fresh seeds and the first with nothing lost. `deaths.py --tail reader`. Its ceiling is the board: 161-165 of 300 games end before his first action and 23-26 in a revolt. Untested on the other 16 (Chris, 2026-11-10: the gains are marginal and the cases it adapts to are few; stop here, apply it if it generalises).

**Rokkaku has no move** (Chris: no hatred, just a small economy and army, fighting uphill). Reader and default, 300 fresh seeds, both skills: 0 alive, the rows identical, so no choice it made changed an outcome. Every game ends in the first Spring: 205 of 300 (211 at skill 2) before his first command, the other 95 after it that same season, 43 of them attacked twice. At his first command he has 36 gold, 24 rice and 21 men, and four neighbours pick him (Tsutsui, Asai, Kitabatake, Ashikaga, 38-74 men). All his gold buys 7-25 men at the year's rate of 1.4-4.6 gold a man, so 28-46 men, and not being the runt is out of reach. A pact (relations 70, the attack-abort gate of #34) demands at least half his gold plus 20, 38 or more against his 36, and would cover one hunter of four. Hatakeyama, Saito and Rokkaku are the three ways a start fails: the order of fixes (playable), the morale and the battle (marginally), and the size of the position (not at all).

### #40 — Picked, then paid: the two gates, the Summer window, and Hatakeyama (Chris, 2026-11-09)

**One rice is as good as a thousand, but only for being picked.** The June doctrine (keep 1 rice, give the rest) read only half of an attack. An AI attack passes two gates, and they read rice differently:

1. **Pick.** Every targeting comparison (the weakest-prey scans, the usual ratio gate, the grudge past 47) goes through `fief_men_ratio_pct` → `fief_men_if_provisioned` ($9382): your men if you hold any rice, else 0. Here 1 rice is a full army and 0 is none, which makes you the softest target on the map.
2. **Pay.** Once picked, `ai_commit_attack_deduct_resources` attacks only if its budget `min(2 × rice, men, gold)` reaches your shield `min(rice, men)` (#39). Here rice counts unit for unit: at 1 rice any picker with a budget of 5 gets through.

So the order of play (Chris): ideally nobody picks you, and then rice past 1 does nothing, so spend it. When someone does pick you, which you often cannot prevent, rice and men must both stand above that attacker's budget, since the shield is the lower of the two. **Men work on both gates, rice only on the second**, and on the fight that follows. The matrix already reads both gates (`reaction.threats` is `hunted_by` filtered by budget ≥ shield); the default's Summer rice gift ignores the second.

**The Summer window (Chris).** The gates are read only when the attacker moves. `shuffle_fief_turn_order_array` ($A742) reshuffles `daimyo_turn_order` every round, between the planner and the command phase, and the player sees who has moved. The harvest runs before Fall's command. So in a Summer where every hunter has already moved, the shield can drop to 1 and the harvest refills it before anyone looks again. In any other season, rice spent after the hunters move is still missing at their next turn. The sim now records who has moved (`m.acted`; it shuffles uniformly, while the ROM makes n random swaps, close but not uniform). Measured on Hatakeyama: below.

**The matrix on all 17 fiefs** (`reaction_policy` against the default tail, 300 seeds each, paired by seed). It never costs anything: no fief falls significantly at either skill. It gains where a hunter's gate can be closed with gold:

| Skill | Default | Matrix | Significant (paired \|z\| ≥ 2) |
|---|---|---|---|
| 1 | 66.3% | 67.0% | Uesugi +4.7 (16 saved, 2 lost), Tsutsui +3.0, Honganji +1.7 |
| 2 | 61.5% | 62.1% | Hojo +5.7 (18 saved, 1 lost) |

The other twelve fiefs do not move: either nobody picks them or nothing saves them. As expected of a board read (Chris): it helps only where it can, and marginal gains are the kind there are.

**Hatakeyama: what to fix first.** Noto starts at morale 23 and loyalty 24, both under 45; it has one neighbour, Honganji, whose grudge picks it. The menu, priced on its turn-1 board (skill 2):

| Turn 1 | Effect | Revolt roll fails | Riot roll fails | Shield |
|---|---|---|---|---|
| (start) | | 74% | 72% | 44 |
| gold → peasants | loyalty 24 → 60, wealth +36 | 74% | 0% | 44 |
| rice → men | morale 23 → 44 | 4% | 72% | 1 |
| gold → men | morale → 39 | 25% | 72% | 44 |
| rice → men, half | morale → 35 | 40% | 72% | 23 |
| hire, all gold | men +21 at 1.5 a man | 64% | 72% | 44 |
| tax to 55 / to 40 | loyalty −8 / −4 | 74% | 87% / 80% | 44 |

An uprising season comes about 30% of the time (15% in Summer), half of them revolts, so morale 23 costs about an 11% chance a season of a rebel battle; a riot is about 3% and gold in hand settles it. Gold and rice are separate purses and each fixes one cliff, but the rice fix drops the shield. Taxing after the peasant gift undoes it (60 less 35% is 39); tax to 40 keeps 51.

Where Noto's games end (default tail, 300 seeds):

| Skill | Before his first turn | Year 1, after moving | Year 2 | Later | Alive at year 6 |
|---|---|---|---|---|---|
| 1 | 10% | 55% | 22% | 2% | 11% |
| 2 | 11% | 76% | 12% | 1% | 0% |

Year 1 is the game, and invasion ends most of them: in a traced sample, Honganji hits in Spring, Noto survives at 13-29 men, and Honganji finishes it in Fall once the harvest has refilled his budget too. The Summer move fired as designed (Honganji had moved first in 5 of 6 Summers) and changed nothing, because Fall comes anyway.

**The search** (`na1sim/hatakeyama.py`: every two-move opening over 14 moves, full and half gifts, tax 40, the Summer rice move, then the best six extended to a third; skill 1, 100 seeds a plan, alive at year 3; default 10%). Morale first is close to suicide: rice to men 1%, gold then rice to men 2%, because the shield drops to 1 and invasions rise to 90 of 100, while revolt deaths barely fall (8 against 8-17). The leaders all open hire, tax: men first, then the tax that pays for them at the harvest. Hire alone, without the tax, is 8%, below the default. **The best risk is the revolt** (Chris: keep rolling the dice): hire / tax doubles revolt deaths (8 to 17) and cuts invasions from 81 to 57.

**Hire raises morale.** Recruits arrive at morale `rng(20) + 40` (skill `rng(20) + 60`, arms `rng(10) + 50`), blended by headcount (`apply_hire_unit_stats` $8BF4), so Noto's full opening hire takes morale 23 to 30-33 with no rice spent and the shield whole. It works on the revolt cliff and the gate at once.

**How much to hire** (Chris: an undershoot is fatal, an overshoot pays upkeep). At skill 1 the line is about 50 men, 2 over the start (`reaction.men_line`). Confirmed on 300 fresh seeds, skill 1, alive at year 3, paired by seed:

| Spring / Summer / Fall | Alive y3 | Riot deaths |
|---|---|---|
| default | 12.7% | 7 |
| hire to the line / tax | 25.0% | 2 |
| a quarter of the gold / tax | 24.7% | 2 |
| hire half / tax | 23.0% | 3 |
| hire all / tax | 22.0% | 10 |
| hire all / tax / **rice → peasants** | **30.7%** | 4 |
| hire all / tax / gold → peasants | 30.0% | 4 |
| hire half / tax / rice → peasants, half | 25.0% | 0 |

On two moves the size barely matters (small hires edge it, z about 1), and the overshoot's cost shows in one column: riots, 2 against 10, since an empty purse cannot pay one off. The third move settles it: **hire all, tax, then give the harvest to the peasants** beats the default by 73 games saved to 19 lost (z +5.6), the same plan without the gift by 47 to 21 (z +3.2), the hire to the line by 43 to 26 (z +2.0), and the half version by 39 to 22 (z +2.2). Rice or gold for the gift is a wash (z 0.3); gold keeps the shield. **The overshoot pays when loyalty is mended right after the harvest**: the big hire buys a margin over Honganji and 8 points of morale, and the Fall gift covers the purse it emptied.

**Hatakeyama's opening, skill 1:** Spring, hire with all the gold; Summer, tax to 55; Fall, give the harvest to the peasants. 12.7% → 30.7% alive at year 3. What is left is mostly invasion, and it is the board: with 0 / 1 / 2+ of Honganji's coin neighbours doubled (Uesugi, Asakura, Takeda), 39% / 34% / 25%. The coin hurts him, and Honganji is rarely the killer (Chris asked whether someone takes Kaga and comes on): of Noto's invasion deaths on the default tail, 300 seeds, Honganji dealt 22 of 243 at skill 1 and 38 of 268 at skill 2; the rest were Uesugi, Takeda, Asakura and Hida, mostly in year 1. Noto borders only Kaga, so each had taken it first. A doubled neighbour of Honganji's takes Kaga sooner and arrives with a bigger army; the real opponent is whoever wins Kaga. Skill 2 and year 6 are not yet run.

**Saito's clear boards, answered** (the #39 blind spot). Of the 21 boards that read clear and died: 9 had a revolt first (morale 21; five died before his first turn, gold untouched), 6 had spent rice to 0-1, and 6 were snapshots gone stale as neighbours' shares crossed the line. Holding rice (`keep_rice`) saved none: his shield of about 25 is under any budget that kills him. 56% of Saito's games end before his first turn, and the mean killing blow is 144 men against 37. Chris's chain for avoiding every attack (move first, men at 1.7 gold or less, dodge the revolts and the coins) prices near 1 in 3,500 just to reach Fall.

**But the sim's survivors did not avoid the attack: every one was hit in Spring of year 1 and won the castle fight.** `apply_conquest_outcome` ($E03C) garrisons the defender's fief with the survivors of both armies, their gold and their rice, and `transfer_force_triplet` ($DF73) blends morale, skill and arms by surviving men on a win or a loss, so a doubled attacker's army brings its morale too (Chris guessed it; the session first said otherwise, wrongly). Seed 3032 survives in every run: 38 men, a 123-man attack beaten, 122 men at the year's end.

Most such wins then died in Fall at a 100% share with rice 0 and gold in hand (all 37 such blows, both skills): the upkeep (`consume_province_army_upkeep` $A15B) takes men/2 from gold and rice, and when the smaller cannot cover it, takes all of it and cuts men to twice it. A 120-man army on Mino's harvest ends at rice exactly 0, which opens both gates at once. The fix: in Summer, buy rice with all the gold it takes. Gold is in neither gate, so if gold is then the short one, the upkeep zeroes the gold and trims men, and the rice survives (a first version that kept gold for the upkeep fixed nothing). Saito, 300 seeds paired: skill 1, alive at year 6, 2 → 12 (10 saved, 0 lost); skill 2, 1 → 5 (4 / 0). It is `policy.OPENING["upkeep_rice"]`, off until it is measured on all 17. **Saito has no economic way through; his one way is the defensive battle, then feeding the army.** The battle is a human's to win: the sim defends with AI logic.

**Firing men (Chris).** There is no dismiss command, but the upkeep is one: spend gold down before the harvest until gold plus the harvest's gold is about the army you want over 2, keep the rice high, and the harvest dismisses the rest. That keeps a won battle's morale and rice without its payroll. A longer battle to thin the attackers costs rice (each side burns about men/30 a day, `consume_daily_battle_rice` $830B, and a side out of rice loses) and morale blend (fewer survivors), so thin them, then end it. Not yet measured: a post-battle trim to the line plus a margin is the sim's stand-in, optimistic by the days of rice.

**Fixed on the way:** the player's Tax command (`policy.set_tax`, and `econ.set_tax`) still drained loyalty and wealth on a cut, the June model the oracle had retired for `econ.tax_effect`. Now as `driver_tax`: a cut gives back, charisma +1 on a cut and −1 on a raise (not below 0), the rate 1-100. No policy cuts the tax, so no earlier figure moves.

### #39 — What kills a start, and reading the board (Chris, 2026-11-06)

**The sim's boards were wrong until now.** `apply_scenario_starting_stat_boosts` flips a coin for each listed AI fief (17 fiefs: 1, 2, 4, 7, 10, 15, 16; 50 fiefs: 5, 9, 13, 14, 19, 21, 23, 24, 26, 38, 42, 49). A win doubles gold, loyalty, morale and men and multiplies rice by 3 (4 at 50 fiefs), after the skill bonus, so Takeda is (72 + 10) x 2 = 164. The sim runs that routine on the VM, whose stand-in generator is a 16-bit LCG with an alternating low bit, so `rng_mod(2)` was no coin: 40 of 40 boards had all of them doubled or none. Chris caught it by doubting a 164-man Takeda. The VM now has the ROM's generator (`syscall_rng_next $C1C3`, 500 of 500 states against the 6502) and setup uses it; `oracle_vm` stays on the stand-in, whose sequence it depends on. **Every survival figure before this section came from those boards**, #38's tables included. The mean barely moved (60.7% to 61.5%, different seeds); individual fiefs did.

**Who sets the starting relations:** the same routine. Every pair of coin winners is married (relation 90). Saves agree: Uesugi, Hojo, Asai married and all three doubled; the 50-fief save has 6 winners and all 15 pairs. The sim had each board's winners all allied or none, so AI-against-AI war was off as well.

**An AI needs two things to attack a human.** Share: its men past 47% of the two armies (the grudge). Budget: `min(2 x rice, men, gold)` at least the defender's shield, `min(rice, men)` (`ai_commit_attack_deduct_resources`). The coin matters because it doubles the gold: plain Hojo already has a 51% share of Uesugi but a budget of 73 against a shield of 74, shut by one; doubled, 146. Chris's "coin flips create new grudges". At skill 3 plain Hojo reaches 83 and opens it with no coin.

**How the game ends** (`na1sim/deaths.py`; 17 fiefs, 300 seeds, skill 2, 1,964 deaths). Invasion 96%, revolt 78, riot 8. The last blow is usually overwhelming (71%+), but 61% of invasion deaths *began* with a grudge-band hit: Hojo, 70 men against Uesugi's 84, wins the first fight, falls to about 27, and the next attacker finishes it. 44% of deaths come before the player's first turn (Uesugi 23 of 39, Honganji 211, Rokkaku 203), out of any opening's reach.

| Skill | Mean | Hojo | Tsutsui | Hatakeyama | Saito | Rokkaku |
|---|---|---|---|---|---|---|
| 1 | 66.3% | 63.7% | 12.0% | 11.3% | 0.7% | 0% |
| 2 | 61.5% | 36.3% | 1.0% | 0% | 0.3% | 0% |

**Tested, paired by seed, skill 2 unless noted.** No men on turn 1: Uesugi 87.0% to 58.7%, Hojo 36.3% to 14.7%; the default already opens that way, which is why a men-first plan seemed to do nothing. Men then tax: Hojo +6, Hatakeyama 0 to 5% (21% at skill 1, from the tax), Uesugi +4 at skill 1 only, Ashikaga -10, because it starts at morale 36 and loyalty 38 and breaks from inside (revolt deaths 9 to 22). Keep rice at or above men: Takeda 90.3% to 95.3%, nothing else moves. Buy rice first: Imagawa 84.7% to 54.0%, Hida 92.3% to 80.0%. Forecast picker (+30 on every AI army): Hojo +8, Takeda -8, measured on the old boards.

**The read** (`na1sim/reaction.py`). At the start of a game, each neighbour that would pick this fief by the ROM's own choice and can pay. The row predicts the game with no game played (default player, alive at year 6):

| Turn-1 row | Skill 2 | Skill 1 |
|---|---|---|
| Clear | 3,166 games, 92% | 3,166, 94% |
| Shut: gold can close it | 651, 31% | 1,012, 39% |
| Repel: only a fight | 214, 15% | 0 |
| Can't | 1,069, 0% | 922, 3% |

Repel and can't together rise from 18% of boards to 25%, Chris's point that skill adds unplayable starts. A first version that counted every neighbour able to attack failed: it had Hatakeyama playable and Takeda not. An AI hits one target, chosen by who else it could hit. Blind spots: revolts (Ashikaga reads clear at 82%), 21 clear Saito boards that all die, later turns, turn order; Uesugi at skill 1 inverts slightly.

**The matrix** (`reaction_policy`), first row that applies: fix morale and loyalty; if a gate is open, all the gold into men; hold rice if a gate may open at harvest; else play on. **The read decides whether to buy, not how much.** Buying exactly to the line lost (Uesugi 87.0% to 79.3%, Hojo at skill 1 63.7% to 56.3%), as the picker did: the line is read before the neighbours move. All the gold, on the seven fiefs tried: Hojo 42.0% (18 saved, 1 lost), Uesugi at skill 1 94.3% (16 saved, 2 lost), Tsutsui at skill 1 15.0%, nothing significantly worse. Chris: it saves a turn and adds padding. Not yet run on all 17; Hatakeyama's tax jump is a missing row.

**Method** (Chris). Monte Carlo finds principles, not plans: a plan answers a board. Some boards are dead, so the measure is how many playable ones a player wins, and what you do depends on the position, not a rail. Averages over a fief hide the board, and a "best" describes the player that found it.

### #38 — Openings: fix the weakness, tax by turn 2, and the picker (Chris, 2026-11-04)

**Measured on boards with a broken coin: see #39.** The goal is not a high win rate; it is the best chance of getting to play. Most of a game is decided by year 2. Numbers are the sim, skill 2, 17 fiefs, its human defending with AI logic, so a bottom-tier fief's figure is a floor. The table below was measured before the real riot went in; rerun with it, the default moved from 57.1% to 57.8% and no low-loyalty fief moved much (Ashikaga 74 to 72, Asakura 79 to 81, Asai 96 to 94; Hojo 37 to 30, the largest fall, about two standard errors at 150 seeds).

**The tax line.** The revolt roll is `min(stat, 50)^2 < rng(2025)`: 45 or more cannot fail, and it runs on loyalty and on `100 - tax`, so 55% is the highest rate that adds no risk of its own. Raising 20 to 55 takes 35% off loyalty and wealth, so **loyalty 70 is the no-risk line** (70 x 0.65 = 45.5). Below it, tax then give: a gift after the tax is not cut by the 35%, and the lower stat makes each unit buy more, about half the cost of give then tax. The exposure is one event roll. Income is linear in tax, so 55% against the opening 20% is 2.75x on the 1560 Fall harvest. Tax takes any rate in one turn.

**Give.** `gain = amount x (6 - skill) / sqrt((stat + partner) / 2 + amount)`; peasants take 2 x gain into loyalty and wealth alike, men take gain into morale, and gold and rice are the same (Appendix A section 10).

**Uprisings.** The roll runs at the start of any season, but one only happens if a fief passes a 3% roll (about 40% of seasons over 17 fiefs, Summer's typhoon and plague aside); then a coin picks riot or revolt, falling to the other if no fief qualifies. A riot needs a failed roll of loyalty, 100 - tax or charisma, then a 1-in-4 with output and more than 2 men.

A human capital facing a **riot** is asked for gold: yes gives all of it to the peasants, in a weaker form than a Give (a sum of roots, not doubled), and settles it only if loyalty ends above 25 and rose by more than 5. Otherwise it is a battle, and the rebel army is the fief's **output**, joined by up to half the men if charisma is under about 70, with 50-80% of the rice. Beaten, it leaves nothing and output loses 10-19%. A **revolt** on a human capital is a battle too: 20-89% of the men defect, with the rice; beaten, the survivors rejoin. If the rebels win, a new daimyo takes the fief and a capital takes the faction with it. An AI or non-capital fief instead has a riot contest, sqrt(output) + sqrt(wealth) + rng(20) + 10 against the men, or the revolt roll (Appendix A section 10). Uprisings are fatal and rare: 0.13 rebel battles per 6-year game for Ashikaga, 0.05 for Hida, once stats pass 45; forced, Hida lost the fief 25 times of 30 to a riot and about half the time to a revolt, on the sim's AI-logic defence. Chris: always pay; better all the gold than the game.

**The market.** Rates are rolled before turn 1. Men cost `70% of ((year - 1560) / 2 + 2) x 10 + rng(51)`, in tenths of a gold: 1.4 to 4.9 gold a man in 1560, averaging 3.2, about +0.35 a year after (29 captured 1560 saves span 14-47). Each purchase adds 1, whatever its size. A build order can branch on the roll.

**Creation.** A human rolls five abilities at `rng(50) + 60`, refusing the set at will; age stays. It barely moved survival (40.1% either way), and Imagawa at health 109 did no better than at 52: his trouble was never his lord.

**Alive at year 6, 150 fresh seeds.** Default = tax to the 45 line, gold for emergency gifts. The search tried all 64 two-turn plans over tax, gold or rice to peasants or men, hire, train and default, with a 6-turn beam for the troubled fiefs, and confirmed the leaders on seeds it had not seen.

| Fief | Default | Best plan | Plan |
|---|---|---|---|
| Hatakeyama | 0% | 7% | hire / tax / rice to peasants |
| Uesugi | 81% | 81% | default |
| Hojo | 37% | 41% | hire |
| Honganji | 1% | 1% | none helps |
| Asakura | 79% | 87% | hire / tax |
| Hida | 79% | 79% | default |
| Imagawa | 68% | 69% | hire / tax |
| Tokugawa | 79% | 81% | default / tax |
| Saito | 0% | 3% | gold to peasants |
| Tsutsui | 0% | 0% | none helps |
| Asai | 96% | 97% | hire |
| Rokkaku | 0% | 0% | none helps |
| Kitabata | 92% | 95% | default / tax |
| Ashikaga | 74% | 83% | tax / rice to men |
| Miyoshi | 99% | 99% | default |
| Takeda | 87% | 87% | default |
| Oda | 99% | 99% | default |

Mean 57.1% for the default, 59.3% for each fief's best plan, from about 45% before these rules. Beyond turn 2 the beam added little, though it was narrow (30 seeds).

**The picker.** You need not be the strongest, you just cannot be the weakest, and the grudge tilts it. An AI's choice depends on who else it could hit, so it is a second-order question on the adjacency graph, and the order of a neighbour's list counts (the sim's lists match the ROM on all 17). `policy.hunted_by` and `picker_line` run the real selection. At the start, 10 fiefs are hunted by nobody. Men short of the line, and the cost at an average market: Hatakeyama 8 (26 gold of 33), Uesugi 13 (42 of 63), Hojo 18 (58 of 53), Saito 17 (55 of 29), Honganji 25 (80 of 42), Tsutsui 28 (90 of 42), Rokkaku 32 (103 of 36). Uesugi is hunted by Hojo, Hojo by Imagawa, Tsutsui by Miyoshi, Hatakeyama by Honganji.

As a standing rule it lost: 54.7% against the default's 57.1%, and margins of 25% and 50% barely moved it (55.2, 55.3), so "no margin" is not the reason. The fiefs that lost most (Asakura, Imagawa, Hida) start unhunted, so it bought nothing. Leading guess, not traced: it answers who is a target today, and they become one later. The open question is Chris's: how to stay ahead of being the weakest, at the least cost, which the largest in an area get for free and the rest must skate between army and economy. Uesugi is the sharp case: too much army and he cannot boom, too little and Hojo comes. Two things have moved since that was first tried: the shortcut's income loosens the trade, and the AI's army may be forecast, since `ai_state2_recruit_arm_train` recruits only under `min((year - 1559) x 40, stat_cap)`. Untested: ask who will be weakest next year on that schedule, not who is now. Measure the real curve first; a dice gate, gold and wars hold it below the schedule.

**A human turns it round.** Chris survives Uesugi by taking Hojo's men in combat: being hunted can pay. The sim scores that as danger.

**Watching battles** (Chris). The calculated battle is gentler than the fought one, so the "Watch other daimyos battle" option wears the AI down. Measured over 6 fiefs, 100 seeds: AI armies 25% smaller by year 6, 33% by year 10, about 1.5 fewer clans. This player's survival barely moves (75% to 77%, within noise), but it barely expands; a human who attacks should gain more. Chris recalls the SNES port fixing this; unchecked.

**Challenge runs.** Hatakeyama: every problem has a price (43 rice for morale, 26 gold for men, separate purses), one way in, one hunter; but morale-first and men-first lines without tax both went 0 of 700, while hire / tax / rice to peasants reached 7%. Saito needs men at 1.7 gold or less and the luck to move first: 0 of 1,500 in the sim, which cannot fight for him. Tsutsui's way out is a cheap market and one hunter. Rokkaku has none.

### #37 — Save RAM is the game's memory (Chris, 2026-11-04)

The memory map at the top of `source/4-c/all_banks.c` shows a design shape of the bytecode titles: every table it lists sits in `$6000-$7FFF`, the battery save RAM. The game keeps its state there and treats NES RAM as the machine's: the VM's stack and frames (about `$05xx`), the syscalls and the kernel. Logic passes data as parameters rather than through globals, and the syscalls take care of the hardware. So the save file is close to a dump of the live game, which is why one table reads so well, and why the snap protocol works. It reads like a program written for a machine with a heap, ported to a NES.

### #36 — The peasant shortcut and the ring at Echigo (Chris, 2026-11-04)

**The shortcut.** Leave town and output alone, and give gold and rice to the peasants. The harvest's base term holds wealth and loyalty and feeds *both* gold and rice, where town feeds only gold and output only rice. One Give raises two stats, each doubled, costs no other stat, and adds 1 charisma; Grow and Build each cut a stat, and their price climbs with the stat. Two seasons do what took three. Year-10 income on Hida at skill 2: 1,539 against 443 for the June rotation (600 seeds).

**The sequence.** Gold in Spring, rice in Summer (the army keeps its rice for battle every season but the one before the harvest), Fall and Winter train. If a neighbour is in reach, Fall is men, not peasants: a large army deters. When the economy tops out, that is the signal to buy men and expand. Measured over all 17 starts at skill 2: Spring beats Fall; slack over the grudge line costs growth and buys no survival; one big buy and a yearly top-up come out even. Bad fiefs do not recover (six starts survive 0-2% in the sim, where the human defends with AI logic, so that is a floor).

**The grudge path** (`$952E`) is why: an AI attacks a human neighbour past a 47% share of provisioned men, skipping its usual coin, and it counts men alone. Skill deters nobody; soldiers do. A strong economy has to become soldiers.

**A further step, not modelled:** sell rice and give the gold when a rice fetches more than 1 gold, or buy rice when it fetches less. It costs a turn, the merchant is not always there, and caps bite when large.

**Expansion is a graph problem, not an odds problem** (Chris, 2026-11-04). Taking a fief is the small part; it takes enough left over to hold it. Three ways to pay less for that:
- **Decapitation.** Corner and capture the daimyo and all his fiefs come with him, so a lord who cannot run is worth more than his fief.
- **Pump fiefs.** Capture enough that some fiefs have no enemy neighbour. Those cost nothing to hold and only feed the economy, so making one often beats an easier battle: the hold cost goes to 0.
- **Backfield attacks.** Attack out of a fief that a win would leave behind your front, and you need leave nobody home.
- **Cascades.** The picker turned round: hit a third party until it falls below a neighbour's attack line, and that war may tip the next, so the AIs fight each other while the player develops. Hard to pull off and maybe too dear: AI against AI needs a share past about 70% and a coin, where a human draws an attack at 47% with none.

The sim's player picks the weakest neighbour it can take. None of the three is modelled; each needs the adjacency graph (a fief's enemy-neighbour count before and after a capture), not a strength comparison. A good battle AI is a project of its own.

**The ring at Echigo (fief 2, one-based).** The map is a doughnut with the castle set like a diamond in the ring. The AI splits and deploys on both sides, so the defender goes straight for the general and ends the battle with more men than it began. If the AI sets up on one side, run the opposite way and reach the general at its tail; if it splits to counter, take the weaker half. The ring lets the defender control the engagement: circle to time them out, or strike the weak side. The sim's human fights with AI logic, so none of this is in its numbers.

### #35 — Player doctrine from the May 2026 playthroughs, promoted from memory — 2026-11-02
> Chris's strategy, worked out playing Tokugawa in Mikawa (May 2026), held until now only in session memory. It is **play-observed doctrine, not ROM-certified**; where the bytecode has since corrected a premise, the correction is inline. The general theses it rests on (the turn economy, the Winning-Position Theorem, the Economic Index, ~10% CAGR) are the vault's [NA1 Turn Economy](https://github.com/chrisaacson69/Vault/blob/master/research/gaming/na1-turn-economy.md).

**The five-step compounding loop.** (1) Develop each fief to its cap (`stat_cap`, record +24; randomized per game, ~1500–2000, so read it at the start). (2) Once output saturates, convert the surplus into men. (3) Train *after* buying: a session's total gain scales with the army, so buy first, then train. (4) Strike the weakest neighbour while force × quality is far ahead. (5) A conquest with no hostile fief beyond it becomes **backfield**: no garrison needed, its whole output a subsidy to the front, and a reservoir to Move men from (the capital is mobile too, #19). Each backfield conquest raises the sustainable army; the frontier migrates outward. Tax: set ~55% early and leave it (the riot roll, appendix-events; a cut *raises* loyalty and wealth, appendix-formulas §Tax).

**Staging with Move.** A fief's men are garrison, not committed force: a multi-fief clan concentrates at the attack vector before striking, and can feint (observed: Asakura took Kaga after Hojo shifted men toward Musashi). A single-fief clan cannot stack beyond its garrison.

**Anti-backfield fiefs.** A fief every neighbour wants is a drain, not an engine: Mino (7 neighbours in the ROM adjacency table, bank 4 $8300, `tools/adjacency.py`; the May notes said 5) changes hands instead of compounding. Net value ≈ cap − contestation, so a high-cap contested fief can be worth less than a modest isolated one; isolation beats raw stats ([Hollow Opponent](https://github.com/chrisaacson69/Vault/blob/master/research/gaming/hollow-opponent-perceived-depth.md)).

**Army composition is asymmetric.** Offense: strip the leader unit thin and put the strength in rifle and cavalry. Defense: pour everything into the leader and keep him in the castle; the town may be wrecked, but the battle ends on the commander (ch.21). Map geometry is a strategic variable: doughnut maps let a defender circle until the attacker's rice runs out (ch.17 supply clock), chokepoint maps funnel the attacker.

**Starting positions (17-fief), beyond #33's viability map.** Tier is two axes, the fixed starting stats × the per-game cap roll (Owari had the lowest cap of one game despite Oda's stats). Per start:
- **Omi (Asai)** is the average fief, every stat mid-distribution: the baseline to test a doctrine on (if it works for Omi it generalizes).
- **Settsu (Miyoshi)** is the favorable challenge: modest stats in a soft pocket (puppet-shogun Yamashiro, weak Yamato, Iga), charisma 101.
- **Suruga (Imagawa)** runs on its daimyo's health (52, the lowest): a mortality clock, not an economy (illness odds, appendix-events).
- **Noto ↔ Kaga** is one coupled puzzle: Kaga gates Noto's escape, and the Honganji hard mode (#34) decides when that gate weakens.
- **Hida** and **Yamashiro** are tier-in-neighbourhood cases: Hida should not take Mino (it inherits the contest) and waits on Kaga or a distracted Echizen; Yamashiro has one real threat (Settsu) and weak prey around it.
- Superseded May premises, kept out: revolt keyed on loyalty ≈35 (it keys on morale < 45 and charisma, #33); Iga safe from revolt at loyalty 46 (same); Honganji stable for 10–15 years (#34 gives it a revolt floor).

### #34 — The "KEYED DAIMYO" (Honganji / Ikkō-ikki) hard-mode + a 4th invade gate (relations) + the COULD-vs-WILL caveat — 2026-06-15
Chasing Chris's playthrough reads ("Kaga's tax is capped at 30%"; "Shinano isn't invaded as often as the map says") surfaced three things:
- **`defender_owner_is_keyed_daimyo` ($DB12) = `owner == 3` (17-fief) / `== 20` (50-fief) = Honganji (Kaga), the historical Ikkō-ikki.** One flag, three coded handicaps: (1) **30% tax ceiling** (`driver_tax $999A`: `number_input(1, keyed ? 30 : 100)`) → ~half a rival's harvest since income scales with tax (appendix §4) — *the* reason Kaga can't keep up economically, distinct from its military softness; (2) **50× base revolt floor** — the revolt random term is `rng(20)` for Honganji vs `rng(1000)` for everyone (`$9E21`); (3) combat/diplomacy quirks (the flag is also read at `$DFC9` and in the war path). So Kaga is **triple-doomed** (soft men + capped economy + revolt-prone) — hard-mode encoded.
- **A 4th AI invade gate found: `relations_rng_predicate $8271`** (called in `ai_commit_attack_deduct_resources $90C0`, *after* the men-share + logistics gates): aborts the attack when `rng(100) < relation[owner(def),owner(atk)]` OR `rng(100) < relation[def,atk]` — i.e. **abort probability ∝ relations**. **BUT it's moot at turn-1**: the `$6193` relations matrix only ever takes event-driven writes (combat→0, pact→70, marriage→90); no non-zero init found, so relations start ~0 and the gate grows teeth only as pacts/wars accrue. Not Shinano's turn-1 savior.
- **WEAKEST-TARGET fix (Chris's structural catch, applied):** the AI's `pick_weakest_men_fief $93B3` targets only its **weakest** neighbour, so a neighbour `n` threatens fief `F` **only if F is n's weakest** — a strong fief that isn't anyone's weakest is ignored regardless of the men/logistics gates. The viability map's `human_threats` now requires that, and it snaps to play: **Mikawa → PLAYABLE** ("never invaded"), **Shinano → hard(1)** ("rarely"), Suruga/Echigo/Musashi/Iseshima → PLAYABLE; **only Iga(4) and Mino(5) stay UNPLAYABLE** — the weakest-of-many. **Reconciles Mino:** safe in the all-AI map (no single 2.3× neighbour) yet unplayable as a human (the weakest of its neighbours (7 in the ROM adjacency table, bank 4 $8300; corrected 2026-11-02 from 5) pile on at the 47% grudge line) — Chris's "central = patsy" intuition was right, *for the human*, via weakest-of-many. The revolt overlay uses the same gate with men/2 (a revolt can make F *become* a neighbour's weakest). (Residual: the grudge override `$952E` and a gold-rich start buying rice turn-1 are secondary effects; relations gate moot at t=0.)
**Open:** confirm the `$6193` t=0 init is really zero (vs a ROM/SRAM seed via `load_daimyo_relation_row $DAAB`); model realized-vs-potential (a light turn simulation) if we want true invasion rates.

**Honganji, complete (2026-11-05).** Every use of the flag: tax ceiling 30 on each fief he owns, re-applied after any war, so what he conquers is capped too (`cap_honganji_fief_tax_rate_at_30`); AI tax 16-30 against 35-64; a revolt floor of 1-in-20 against 1-in-1000; and **riots cannot happen** on his land, since every riot branch requires not-Honganji. It keys on the owner, so Kaga taken from him taxes normally. No diplomatic penalty found: no 17-fief save from 1560 has a relation touching him. Relations do not always start at zero, though (0-6 cells by game), so the "moot at turn 1" above wanted a recheck: answered in #39, they are the setup coin's marriages.

**Kyoto, not Honganji.** Chris recalled that only high-Drive lords will attack Honganji. The rule is real, but `ai_try_war_attack` keys it on fief 30: an AI attacks only if its Drive beats rng(80) + 90, so under 90 never, 100 about 14%, 115 about a third. Fief 30 at 50 fiefs is Yamashiro, Ashikaga's Kyoto. At 17 fiefs Yamashiro is 13, and the check does not cover it, though the label table covers both: likely an oversight.

**Zealots and Monks.** `select_uprising_message` names the rebels by province, in both scenarios: Mikawa (7 / 23) Zealots, Yamashiro (13 / 30) Monks, others plain. Cosmetic, and history: the Mikawa Ikko-ikki, Mt. Hiei. Chris met them once as Tokugawa with high stats: with every roll safe, only the floor is left (1-in-1000, then 1-in-4, after the event gate), about 1 in 25,000 a season.

### #33 — STARTING-FIEF VIABILITY MAP built (grounds #32) + the revolt→war coupling + human-playability verdict — 2026-06-15
`tools/viability-map.py` computes, for both scenarios at t=0 (every fief its own daimyo → all adjacencies hostile), each fief's invade math. It both **confirmed and corrected** the intuition; it's the first **Pages "generated data" page** (`docs/data/viability.html`, view #5).
- **The AI does NOT coordinate → vulnerability is a *single* overwhelming neighbour, not degree.** Each attacker independently needs share > ~70% (2.3×) *alone*. So **Mino** (central, 7 neighbours, 38 men) is **safe** turn-1 — its biggest neighbour Owari (78) is < 2.3·38≈87. **Iga** (21 men) is the real 17-fief patsy: 3 neighbours (Omi 58 / Iseshima 74 / Yamashiro 52) each clear 2.3×21. Only **3/17 fiefs attack turn-1** (all onto Iga) → the map is **~80% frozen**, the deterrence frontier visible in data. (50-fief: 9/50 attack; **Tanba** (20 men) is the patsy.)
- **The event system FEEDS the war system (revolt→war coupling).** A fief safe by men can be pushed under its threshold by a **revolt** (low morale → `MEN/2`, appendix-events). `m_safe` = own men so no neighbour clears 2.3×. **Mino is the worked example:** safe at 38, but **morale 21 (lowest board)** → revolt → 19 men → Owari (78) invades. *This is the early-Mino invasion Chris saw.* (Yamato/Kaga/Yamashiro/Hida/Omi also `revolt→VULN`, but Mino's morale makes it likeliest.)
- **HUMAN playability ≠ the AI-vs-AI map — and needs BOTH gates** (refined 2026-06-15 after Chris's "I play Mikawa, never invaded turn-1" falsified the men-only model). Against the *player* the AI uses the harsher grudge gate (stage-1: share > **47%** ≈ 0.89× you) — BUT a neighbour only actually attacks if it ALSO clears **stage-2 logistics** (`$9046`): its gold/rice-capped `attack_budget = min(2·rice, men, gold)` must cover your `min(rice,men)`. Budgets are **gold-capped (~40–70 at start)**, so a high-men, well-supplied fief makes most "threats" abort — **Mikawa (71 men + supply) → only 1 real threat ("hard"), not 3.** The DRIVE/relations skip-gate is a **red herring at start: every daimyo has drive ≥ 50** (Tokugawa 102, weakest Anekoji 85), so it never fires. With both gates: **Iga & Mino still UNPLAYABLE**, but the **PLAYABLE set is broad** (Noto, Settsu, Echigo, Echizen, Omi, …) — matching live play.
- **Revolt overlay (the RNG-death tail):** a PLAYABLE start with **low morale** can still die turn-1 — a revolt halves men and may open a threat absent at full strength. **Noto** (PLAYABLE, but morale **23**) is the case: revolt → 24 men → Kaga (41) clears 47%. Flagged `REVOLT→dies`; high-morale playables (Settsu 70, Echigo 74) are not.
- **Event-trigger walk DONE (2026-06-15) — exact revolt cutoff = morale 45** (`square_over_2025 $9D86`: `min(morale,50)² < rng(2025)`, P=`(2024−morale²)/2025`; Noto-23 ≈ 74%, ≥45 → 0). Full gate (`morale_variant $9E21`): `square_roll(morale) OR square_roll(charisma) OR rng(1000)`, gated `men>2`; **low CHARISMA is a second revolt path**. Per-season compound = ~75% uprising branch × 3% planner inclusion-gate × 50% revolt-vs-riot × eligibility ⇒ a low-morale fief's turn-1 revolt ≈ elig×~0.3 (~10–25%). **Illness** (daimyo) = `rng(400)<100−health` = `(100−health)/400`/season. Riot = the loyalty/high-tax twin. All written to **appendix-events.md → "Trigger probabilities (exact)"**; the viability page's revolt column now shows the eligibility %.
- **Open / refinements:** add the **charisma** revolt path + per-season compound into the viability flag (currently morale-only); cross-check men vs `rom-defaults.txt` for t=0; relations/DRIVE matter on *later* turns (grudges accrue) though not turn-1; per-start strategy prose (view #4, "the detailed human-starts walk").

### #32 — THE AI INVADE PREDICATE quantified from bytecode → the "deterrence frontier" win (Chris's playthrough thesis, certified) — 2026-06-15
Chris's Pass-2 playthrough win (7→9 fiefs vs a richer, stat-capped Oda) made the thesis; the bytecode now certifies and quantifies it. **The AI's decision to invade is a MEN-COUNT ratio, NOT the 8-stat combat strength** — the 8-stat (`$8E7D`, ledger #31) only resolves *who wins the battle*, not *whether the AI starts one*. `fief_men_ratio_pct(a,b) = math32_2arg(men(a),men(b)) = ⌊100·men(a)/(men(a)+men(b))⌋` (a's men-share %; `fief_men_if_provisioned` zeroes a fief with no rice).

**Two-stage AI war flow:**
- **Stage 1 — `ai_try_war_attack $949A` (decide + pick):** precondition = attacker daimyo not weakness-flagged AND has men (record+16) AND rice (record+6) — *no rice, no war*. Target = weakest-men enemy (`pick_weakest_men_fief $93B3`). Then:
  - **vs another AI:** attack iff `men_ratio_pct(atk,tgt) − 10 − rng(0..3·const_two) > 60` → share > ~70–72% → **atk men > ~2.3–2.6× target** (overwhelming-force rule — why AI houses sit frozen vs each other).
  - **vs a PLAYER fief (grudge path $952E):** attack weakest *player* neighbor (`pick_ai_attack_target_fief $9423`) iff `men_ratio_pct > 47` → **atk men > ~0.89× yours** (near parity → the AI WILL come at you with up to ~11% fewer men; Chris saw this). Gated by relations + **DRIVE** (`ai_relations_and_low_drive_skip_gate $93DD`: low-drive <50 + good relations → skip; **drive ≥ 50 → wars regardless** — confirms ai-war-experiment H2 from code).
  - plus a flat **1-in-100** random attack.
- **Stage 2 — `ai_commit_attack_deduct_resources $9046` (logistics + commit):** `attack_budget = min(2·rice, men, gold)` (logistics cap — broke/starving fiefs can't deploy). Abort if budget < 5. **Second defender gate: abort if `min(def.rice, def.men) > attack_budget`.** Commit only **~50–70%** of budget (60–90% if the capital/rng flag set), deducting men+gold+rice from home → the attacker keeps a reserve and its home fief is weaker right after (counterattack window).

**THE WIN (deterrence frontier), now exact:**
- Vulnerability is **per-edge, men-relative** ("only as weak as your neighbors"). **Interior fiefs (no enemy adjacency) need ZERO men** — pure economy, untouchable.
- **Two ways a border fief is unattackable:** (1) men ≥ ~1.13× the strongest adjacent AI (their share < 47% → fails stage 1); OR (2) `min(your rice, your men)` > each adjacent AI's `attack_budget` (fails stage 2). **Rice/gold are a defensive lever**, not just economy.
- **Offense = "take what you can hold":** you commit a chosen force (player `driver_war $9850`: `number_input`), leaving a home garrison; after winning, your residual in the new fief must keep *its* new neighbors below their thresholds. Strategic position can beat weakness (Noto = central/high-degree → needs "gusto").
- **Economy is capability-without-leverage for the AI:** it never reinforces/transfers to the front and never buys men, so an economic lead can't be converted — you out-tempo a "winning" economy despite the AI's 210 stat cap (you at 140–150).

**Promotes:** Chris's playthrough specimen → thesis; a clean worked example of vault [[capability-without-leverage]] and [[dominance-frontier-lens]] ("random-start viability as the design verdict"). **Unblocks:** (a) `army-bv.lua` invade-risk column (men-share 47%, separate from BV); (b) the **starting-fief viability/patsy map** (per fief: any adjacent AI men-share > 47% at t=0? Noto-17fief = hypothesis-zero patsy) — Pages data artifact #5 + how-to-play #4.
**Open:** exact `fief_men_if_provisioned` rice-gating; `relations_rng_predicate`/`$6E7F` minority-owner override specifics; `const_two` (difficulty) effect on the +rng spread.

### #29 — The combat MENU walked verb-by-verb + a CORRECTION to #28's "damage formula" — 2026-06-12
Chris's focus: the per-unit tactical menu (turn loop is well-understood: each side orders units 0→4 in succession, then rice drains, next day). Ground-read the 6-verb jumptab `combat_command_jumptab $B9F8` and every handler; verb labels confirmed from `combat_command_menu_str_ptrs $B4F0` strings.
- **THE 6 VERBS (index → handler → real semantics):**
  - **[0] Move** `$A90E player_move_unit_until_placed_loop` — prompt a direction, `place_unit_at_tile_if_free`; reposition to a free in-bounds tile.
  - **[1] Attack** `$A96C player_move_unit_with_occupancy_check_loop` — step **into** an enemy-occupied tile → **`resolve_attack_apply_mutual_casualties $9E20`** (the MELEE resolver).
  - **[2] Bribe** `$A9FB combat_command_select_target_resolve_attack` (misnamed) — pick a target unit (1–5) + spend an amount of gold → **`resolve_attack_apply_casualties $9E73`**.
  - **[3] Flee** `$AAA7 combat_flee_to_fief_command` — pick a fief to retreat to; if attacker (`test_6f65_bit7`) `end_war_relocate_capital` + set dest `ai_state=5`; dispatch loop hard-codes `local11==3 → battle_over=1`.
  - **[4] Pass** `$AB37 redraw_combat_side_window` — returns 0 (consumes the unit's turn, no action).
  - **[5] View** `$AB6A prompt_hit_any_key_and_redraw_combat_screen` — roster + hit-any-key; returns 1 (re-prompts same unit).
  - Dispatch (`combat_command_dispatch_loop_per_unit $AC7F`): per slot 0–4, `do { handler } while(handler returns truthy)` (truthy = re-prompt same unit; falsy = turn consumed, advance); after each, `battle_over = check_commander_alive_both_sides` (commander-death = unit 0 gone → ends battle).
- **⛔ CORRECTION to #28: `$9E73` is NOT the player's Attack formula — it's the BRIBE/defection resolver (also the AI's attack path).** #28 walked `resolve_attack_apply_casualties $9E73` and called it "THE REAL DAMAGE FORMULA." Re-grounded: `$9E73` is called by **Bribe [2]** (`$AA9B`) and the **AI** combat path (`ai_rng_resolve_combat_apply_casualties $A721`, `$A7E4`) — NOT by the player's Attack. And its casualties **DEFECT**: `local11` men are subtracted from the enemy unit and **ADDED to the attacker's commander unit** (`unit_strength[cur][0] += local11`, `side_resource[cur]+4 += local11`). So `$9E73` = "spend gold/surplus → enemy men switch sides," a morale+Charisma+rng contest (the `+2·const_two` favors the defender) — the #28 write-up of that contest is the BRIBE math, not melee.
- **THE REAL ATTACK (melee) = `resolve_attack_apply_mutual_casualties $9E20` — MUTUAL proportional attrition.** `p = calc_battle_strength_pct_one_side(enemy)` (0..100 = attacker's share of combined strength); YOUR unit loses `(100−p)%` (`apply_pct_reduction_to_unit_strength(cur, slot, 100−p)`), ENEMY loses `p%`. Return 0 if p==50, 1 if p>50 (you won the exchange), 2 if p<50. Both sides bleed every exchange — there is no "free" attack. (`reduce_defending_province_town_chaos` also halves the town/`$7005` value when fighting on a town/castle cell — bit 8 — "the town is in complete chaos.")
- **THE STRENGTH CORE `ai_eval_battle_strength_total $9C88` (shared by melee + the AI heuristic) consumes — answering Chris's "is terrain more than passable?": YES.** `base_strength(men) + [attacker-bit ? +base again] + ai_terrain_strength_term (TERRAIN feeds combat power — where the 16-byte terrain_attr_table $B11E records get consumed) + ai_province_stat_diff_term (morale/skill/arms differential) + ai_strength_term_gated_table_word (the 3-type Rifles/Infantry/Cavalry MATCHUP, takes BOTH units' types) + ai_score_strength_term_40pct (the 40% 8-stat term from #28) + pct_op(base, prior_contest_count·20) (+20% momentum per prior contest this turn)`, then `× (province is AI/granted ? (115−const_two·15) : 100)%`. `calc_battle_strength_pct_one_side` = `math32_2arg(my_total, enemy_total)` (≈ `my·100/(my+enemy)`, the share-percent — CERTIFY the exact op).
- **BRIBE — THE EXACT FORMULA (`resolve_attack_apply_casualties $9E73`, primitives ROM-certified: `math32_2arg(a,b)=a·100/(a+b)`, `pct_op(a,b)=a·b/100`, `rng_mod(n)=rng%n` uniform 0..n−1, daimyo `+4`=Charisma, `const_two`=skill 1–5 from `number_input(1,5)`).** Bribe is COMMANDER-ONLY (`cur_combat_unit_slot==0`; non-0 slots rejected). You pick an enemy unit (1–5) and an amount of gold `g` from 1..budget, where **budget = your_gold − your_men** (`side_resource[+0]=gold, [+4]=men`). The gold `g` is **deducted in full immediately**, win or lose. Then a contest:
  - **att_score = `rng(0..5−skill)` + your_fief_morale (`$7013`) + your_daimyo_Charisma**
  - **def_score = enemy_fief_morale + enemy_daimyo_Charisma + `2·skill`**
  - **Gate 1 (the roll):** proceeds only if **att_score > def_score** (strict) AND not already resolved this side-turn (`combat_casualty_skip_flag_7bf3`). Fail → nothing happens (gold already spent, "no effect").
  - **Gate 2 (the gold threshold):** `g / enemy_unit_men` (integer) must be **> 0**, i.e. **you must spend ≥ the enemy unit's man-count (1 gold per soldier).** ⚠ The ratio's *magnitude is never used again* — **overpaying past `enemy_men` buys NOTHING.** Below threshold → no defection, only a morale chip: `enemy_morale −= (you ? 6−skill : skill)` (and you still lose `g`).
  - **The payoff (both gates pass): defectors = `enemy_men × (att−def)/(2·att−def)`** [= `pct_op(enemy_men, math32_2arg(att−def, att))`], capped so your total men ≤ 9999. Those men **leave the enemy unit and JOIN your commander unit** (`unit_strength[cur][0] += defectors`) — you are literally buying troops.
  - **ANSWERS to Chris's Qs:** (1) *How much gold?* — exactly `enemy_unit_men` is optimal; less = wasted on a morale nick, more = wasted entirely. (2) *The roll?* — only the attacker's `rng(0..5−skill)` is random (vanishes to 0 at skill 5); defender gets a flat `+2·skill` → **bribing is far weaker at high difficulty.** (3) *Morale so high it's ineffective?* — **YES:** if `enemy_morale+enemy_Cha+2·skill ≥ your_morale+your_Cha+rng`, the bribe fails outright. And even on success a single bribe defects **at most ~50%** of a unit (fraction `(att−def)/(2·att−def)` → 0.5 only when def_score=0). High-morale + high-Charisma defenders are bribe-proof; only the commander can bribe, one resolution per side per day. **[Emulator-grade modulo the `side_resource` field offsets — confirm `[+0]=gold,[+4]=men`.]**
- **★ THE FULL ATTACK FORMULA — "what makes an army strong" (all sub-terms read; weights bytecode-confirmed).** Melee `$9E20` does mutual attrition on `p = calc_battle_strength_pct_one_side = math32_2arg(S_you, S_enemy) = S_you·100/(S_you+S_enemy)` (you lose `(100−p)%`, enemy loses `p%`). Each side's per-unit **effective strength S** (`ai_eval_battle_strength_total $9C88`, `m` = unit men):
  ```
  S = ( m                                              // base men
      + (your side is the DEFENDER ? m : 0)            // +100% — war_side_state_flag[side] bit7: the defender's when it defends a capital, the attacker's when daimyo-led [CORRECTED 2026-11-11, #45: was "defender only"]
      + terrain_bonus                                  // = m · mult/100 · 3   (ai_terrain_strength_term $9BB4)
      + province_stat_diff                             // Σ over fief skill/arms/(+24): if yours>enemy, += m·(Δ/100)/100·3   (small; ai_province_stat_diff_term)
      + (wrap(your_slot) > wrap(enemy_slot) ? m : 0)   // +100%  — unit position/type advantage (ai_strength_term_gated_table_word; wrap: slots 0,1,2,3,4→0,1,2,0,0)
      + m·(1 + 0.4·W/100)                              // the 8-STAT term (ai_score_strength_term_40pct) — NOTE this re-adds one ·m
      + m·0.2·(enemy_unit's prior-contest count)       // +20% momentum per prior exchange this turn (7BEE counter)
      ) × difficulty_scale
  difficulty_scale = (your fief is AI-Home state0) ? 100% : (115 − 15·skill)%   // player/Granted fiefs: skill1=100% … skill5=40%
  ```
  - **W = Σ weights of the 8 stats you BEAT the enemy on** (`ai_sum_battle_strength`, into `$7BEA[0]=attacker-wins / [1]=defender-wins`; **bytecode-confirmed alignment via the pre-increment idiom**): daimyo **health 5, drive 10, luck 10, charisma 5, iq 20**; fief **morale 10, skill/training 25, arms 15** (Σ=100 → win-all = +40% S). The decisive stats are **fief SKILL/training (25) and daimyo IQ (20)**; charisma & health are the WEAKEST here (5 each — charisma's combat value is in BRIBE, not strength). Skill & arms ALSO re-enter via `province_stat_diff` → they double-dip. **ARMS triple-duty (Chris):** beyond the two combat terms, last session established that a fief's **arms count caps the % of the army that can be RIFLES** — so arms gates your access to the strongest unit type AND feeds strength directly. **★ THE UNIFICATION (Chris flagged as the surprise): `ai_sum_battle_strength` is NOT just the AI's attack-decision heuristic (#28's framing) — the SAME 8-stat contest machinery is baked into the real resolver** (`ai_eval_battle_strength_total` calls it and folds `$7BEA[side]` into every unit's strength via the 40% term). So the AI's "is that fief weak enough to attack?" scorer and the actual battle engine share one stat-comparison core — and that core pulls in **all five daimyo personal stats**, not just the fief's military stats. Refines #28: the 8-stat heuristic is a *component of* the resolver, not separate from it.
  - **TERRAIN multipliers** (`terrain_strength_mult_table $B9C2`, term = `m·mult/100·3`, so bonus = +2.7m / +0.6m / +0.3m / 0): cell `&254`: **bit32 → 90 (+270%!)**, bit16 → 20 (+60%), **bit8 → 10 (+30%)**, else(128/4/64/plains) → 0. Grounded reads on the bits: **bit32 = castle/fortification** (an attacker standing on it = "breached" → `halve_defender_morale_for_breaching_attackers`), **bit8 = town** (fighting here triggers "the town is in complete chaos" + halves the town value), **bits 64 & 128 = IMPASSABLE** (`is_map_cell_blocked` tests mask 194 = bits 1/6/7). So terrain is FAR more than passable/not — a castle cell nearly quadruples a unit. **bit16 (+60%) = FOREST** (Chris: it's the only passable terrain left once castle/town/plains/and the two impassable water+mountain are accounted for — a clean by-elimination ID). (The +24 fief stat in the diff term still wants a confirm.)
  - **UNIT TYPES (`unit_type_name_table $F9AF` = Rifles/Infntry/Cavalry).** slot→type = `(wrap(slot)+1)%3`: slot0→Infntry, slot1→Cavalry, slot2→Rifles, slots3/4→Infntry. The matchup term gives **+100% m to whichever unit sits in the higher wrap(slot)** (2>1>0) — a fixed hierarchy (Rifles-slot2 > Cavalry-slot1 > Infntry), NOT cyclic rock-paper-scissors. So types/positions matter, but as a ladder.
  - **⚠ THE DIFFICULTY HANDICAP (big, certify direction on emulator): AI Home(0) fiefs compute at 100%; PLAYER Direct(5)/Granted(1–4) fiefs at `(115−15·skill)%` → 40% at skill 5.** Only bites player-vs-AI (player-vs-player cancels in the ratio; AI-vs-AI both 100%). Consistent with the established difficulty-dial subsidy/tax pattern (#11/#24 Spring rubber-band) — a hidden combat tax on the player that grows with difficulty.
  - **NET "strong army" ranking:** men (base, counted ~2×+) → terrain (castle = +270%, the single biggest lever) → the daimyo bonus (+100%: a capital's defender, or a daimyo-led attacker; #45) → unit-position advantage (+100%) → win the stat contest (+≤40%, dominated by training & IQ) → momentum (+20%/exchange) → minus the player difficulty tax. **Primitives ROM-certified; weights bytecode-confirmed; EMULATOR-CERTIFY the difficulty-scale direction + the casualty amounts.**

### #30 — EMULATOR RUN #1: Oda(Owari fief16) → Mino(fief8), 17-fief, watched tactical battle — 2026-06-13
First live battle via `tools/lua/combat-certify.lua` (Mesen frame-poll of the unit-men array + full input snapshot). Log: assets/Saves/MinoBattle.txt. (The many spurious "BATTLE START"s = the per-fief AI "scope enemies" eval setting `battle_defending_province`; real fight = the men-changing block.)
- **SIDE MAPPING NAILED (`get_battle_side_province $838F`): side 0 = `selected_province_idx` = ATTACKER; side 1 = `battle_defending_province` = DEFENDER.** Log: side0 (Oda) deployed 25/22/16/8/8 = 79 men (war_attacker_men split); side1 (Mino) 5/5/5/5/5 = 25 (home garrison split).
- **✅ MUTUAL ATTRITION CONFIRMED.** Each Oda attack (`cur_combat_side=0`): the Mino (enemy) unit loses **p%**, the Oda (attacking) unit loses **(100−p)%**, sum ≈ 100. Samples: Oda16→Mino5 = Mino −4 (80%)/Oda −3 (18.8%); Oda22→Mino5 = Mino −4 (80%)/Oda −5 (22.7%); Oda17→Mino5 = Mino −4 (80%)/Oda −3 (17.6%). `p≈80%` (Oda's strength share) every exchange — lopsided matchup, stable.
- **✅ BREACH MORALE-HALVING CONFIRMED, exact:** Mino fief morale **63 → 31** mid-battle (`63/2`, integer) once an Oda unit reached the castle cell.
- **⛔ CORRECTION to #29: `test_6f65_bit7` is the DEFENDER (home) bit, NOT the attacker.** Live flags: side0/attacker `$6F65=0x1F` (units, no bit7); side1/defender `$6F66=0x9F` (bit7+units). So the strength `+base` term is a **DEFENDER HOME-GROUND doubling** → **combat FAVORS THE DEFENDER**; an attacker must overpower it (Oda did: 79 men+morale164+elite daimyo vs 25+morale63). Reverses the earlier "attacker advantage" reading.
- **Daimyo stats >100 are legit** (Oda 107/120/121/111/113) — Chris: max STARTING stats can theoretically reach ~120, so these are high base values (Oda/Nobunaga), not a bad table read (Mino's Saito reads a sane 62/52/38/48/56). 17-fief daimyo table `$752F` confirmed correct.
- **STILL OPEN (run #2):** numeric `p = S_you/(S_you+S_enemy)` needs the per-cell TERRAIN bit + ideally logging the computed `S` (add to the lua); the `115−15·skill` player difficulty tax; and the OFF-SCREEN resolver (`resolve_siege_assault_outcome`) — this run was WATCHED (tactical engine), so the off-screen path is still untested.

### #31 — EMULATOR RUN #2: Iseshima(fief12 atk) → Iga(fief11 def), 17-fief, ✅ MELEE FORMULA CERTIFIED — 2026-06-13
v2 logger (positions+momentum, spurious starts suppressed). Log: assets/Saves/IgaBattle.txt. Mostly clear-terrain battle (so the terrain MULTIPLIERS are still untested), but the rest of the strength core is now **numerically certified** by hand vs the exact casualty counts (melee is deterministic — no rng):
- **✅ Exchange #23/#24** (Iga u2 def 6 men vs Ise u4 atk 6 men, both plains): S_Iga = base6+home6+rank6+t5(6)+mom1 = **25**; S_Ise = base6+t5(8) = **14**; `p = 25·100/39 = 64`. Casualties: enemy `pct_op(6,64)+1 = 4` (obs −4), own `pct_op(6,36) = 2` (obs −2). **EXACT.**
- **✅ Exchange #29/#30** (Ise u2 atk 10 men vs Iga u0 def 8 men home, plains): S_Ise = 10+rank10+t5(14)+mom2 = **36**; S_Iga = 8+home8+t5(8) = **24**; `p = 60`. Casualties: target `pct_op(8,60)+1 = 5` (obs −5), attacker `pct_op(10,40) = 4` (obs −4). **EXACT.**
- **CONFIRMED live:** the strength terms base + DEFENDER-home(+base) + unit-rank ladder(+base if wrap(slot)>wrap(other)) + the 8-stat 40% term (`pct_op(pct_op(base,40),W)+base`, W from the won-weights — here attacker won all 8 → W0=100/W1=0) + momentum (`pct_op(base, mom·20)`); the casualty rounding `pct_op(men,pct) + (pct≥50?1:0)`; and `p = math32(S_atk,S_def) = S_atk·100/(S_atk+S_def)`. AI-vs-AI → difficulty scale = 100 (no player tax this run).
- **TOOL note:** `tools/combat-check.py` auto-checker has a terrain-position bug (resolves a non-plains tile at some logged positions → inflates S → wrong p); the HAND calcs above (t2=0) match exactly. Fix the checker's terrain lookup (stale attacker pos / row-col orientation) + log the CUR unit's position too.
- **✅ DAIMYO STAT ACCUMULATION CONFIRMED (Chris): all daimyo read ABOVE their starting values** (e.g. Iseshima's lord 120/115/111/91/93, Iga's 95/41/60/66/86) → the **+1-per-win `daimyo_stat_transfer` + AI `random_daimyo_stat_increment` ARE accruing live** (revises #30's "just high starting stats"; it's both — high starts AND ongoing growth). Stats are constant within a battle, so this didn't affect the per-exchange certification.
- **⚠ ANOMALY — TERRAIN BONUS DID NOT APPLY in melee (Chris spotted the town/castle tiles).** #29/#30 was NOT clear ground: Iga's map (mapid `$F70E[11]=0x1B`, confirmed via `fief_to_mapid`) has the **castle at (4,2)** (Iga u0 defender stood there) and the **town at (5,2)** (Ise u2 attacker). WITH the terrain term the formula predicts S_Ise=39 / S_Iga=45 → p=46 → casualties **3/6**; the game gave **5/4** = the NO-TERRAIN result (p=60). So `ai_terrain_strength_term` is effectively ZERO in the real melee — even though (a) its bytecode is correct (switch fall-through 32→90/16→20/8→10 confirmed at `$9BD3`, NOT the §1.6 defect), (b) `read_map_cell` works in combat (the run-#1 Mino breach needed `read_map_cell&32`), and (c) the map/mapid are right. **LEAD (bytecode-narrowed):** `ai_eval_battle_strength_total $9C88` bytecode DOES call+sum `ai_terrain_strength_term` ($9CC0, in the `POPR/ADD` chain $9CD2–DB), so the formula path genuinely includes terrain. The defender's castle bonus is the SMOKING GUN: had it applied (+21 → Sd 45), Iga u0 loses ~3, not the observed 5 — independent of the attacker's tile. So either (A) my OFFLINE (col,row)→cell lookup is wrong — orientation (`row*11+col` vs transposed) or the combat-grid→cell-pool mapping differs from the strategic render, so Iga u0 was actually on CLEAR ground (no anomaly, just a checker bug); or (B) terrain really is suppressed in the live melee despite the bytecode. **RESOLVE NEXT RUN:** capture the LIVE `read_map_cell` byte at each unit's position at attack time (compare to ROM), AND/OR do a deliberate attacker-INTO-castle run and watch the breach fire to cross-check the (col,row) orientation.
- **RUN #3 (Oda fief16 atk → Iseshima fief12 def, log assets/Saves/OdaIseshimaBattle.txt): PLAINS RE-CERTIFIED, terrain STILL OPEN, and a methodology fix.** Orientation re-confirmed (Iseshima castle (4,2); no attacker there → breach correctly didn't fire, defMor 77). Plains exchanges exact again (#17/18 p=59→3/1; #19/20 p=75→3/3). Castle exchanges ambiguous: #24/25 (Ise u0 castle, 3 men) inconclusive; #22/23 (Ise u0 castle, 7 men) observed (4,4) — flat predicts (5,3), full-terrain (3,7), truth BETWEEN.
- **⛔ RETRACTED: the "$8AD6 = counterattack path" idea was NOISE.** v2 logged vmpc at FRAME-END (where the VM happened to be at the poll), NOT at the write — so those PCs were meaningless and the #22/23 mis-pair couldn't be diagnosed from them. **Terrain's role in melee is cleanly UNRESOLVED** (plains all match flat; the two castle data points disagree — Iga's matched flat, Iseshima's landed between). Likely the castle exchanges were mis-paired by v2's frame-batching.
- **LOGGER v3 (write-callback based, like ai-war-logger):** catches each men write AT the write with the TRUE vmpc (casualty apply ~$9D4A), in execution order → the two halves of one exchange are consecutive = clean automatic pairing, no controlled-battle needed. Next run with v3 should resolve terrain (pairs will be unambiguous; the real vmpc separates apply vs removal vs deploy).
- **RUN #4 (Omi fief10 atk → Iseshima fief12 def [now Oda's], v3 write-callback, log OmiIseshimaBattle.txt): PLAINS re-confirmed; CASTLE exposed TWO mechanics the decompile missed.** v3 works great — accurate write PCs (`$9D4B`=apply, `$926B`=deploy) in execution order. Plains exchange #23/24 (Ise u1 vs Omi u0, both plains): p=62 → 5/2 EXACT. But:
  - **★ ASYMMETRIC DEFENSIVE TERRAIN.** The unit on the castle (Ise u0 @(4,2)) repeatedly DEALS 4–5 and TAKES only 1. (5,1) for two 8-men units is **mathematically impossible** under the symmetric `resolve_mutual` (`p` for enemy / `100−p` for cur): enemy=5 needs p∈[50,62], cur=1 needs p∈[76,87] — disjoint. Confirmed `$9E20` bytecode IS symmetric (no hidden terrain term) and `apply_pct_reduction $9D03` is clean. So terrain protects the OCCUPANT via a path OUTSIDE `resolve_mutual` — NOT the symmetric strength-term I'd modeled. The terrain-as-`ai_eval`-term may only feed the AI heuristic; the real in-combat terrain effect is a defensive casualty reduction we haven't located.
  - **THE +1 INCREASES — likely NOT reinforcement (Chris's correction).** Chris: total men only move via combat or bribe (no army-wide growth over a battle), so the +1s are most likely **deployment redistribution** (`distribute_men` rebalancing across the 5 slots, total conserved — they cluster in the early setup records) and/or the **bribe defection** that adds to the COMMANDER (unit 0) — consistent with #6 `s1u0`/#20 `s0u0` being unit-0. Walk back the "per-action reinforcement" reading; confirm by tracking the per-side TOTAL men across +1 events (should be conserved if redistribution).
  - **REVISES the terrain story:** plains melee = the certified symmetric formula (men + home + rank + 8-stat-40% + momentum, p=share). Terrain & reinforcement are ADDITIONAL combat-loop mechanics not in the per-exchange strength math. Static decompile missed both — emulation found them.
- **UNIT-RANK / COMMANDER CHECK (Chris):** the rank term gives `+base` to the higher wrap(slot) (2>1>0); slot 2 = Rifles gets it, but slot 0 = the COMMANDER = Infantry gets wrap=0 = NO rank bonus. Verify that's intended (the commander/Infantry forgoes the positional bonus that Rifles/Cavalry get) and not a slot↔type mislabel in `draw_unit_type_label`.
- **RUN #5 (Yamato fief9 atk → Iseshima fief12 def, v4 self-checking logger): TERRAIN DOES NOT AFFECT MELEE CASUALTIES — the "asymmetric defensive" anomaly was a PAIRING/SCRIPT ARTIFACT.** v4 computes the flat (no-terrain) prediction live. Result: every TARGET-loss exchange matches flat EXACTLY, **including forest-vs-forest** (#10: Yamato u2 (4,for) vs Ise u1 (3,for,home), p=54 → −2/−2). The apparent `DIFF -2` lines were all the CUR's OWN-loss records, where the script wrongly computed strength self-vs-self (Scur=Schg→p=50); plugging the exchange's real p (54) makes the own-losses match too (`pct_op(4,46)=1`, `pct_op(6,46)=2` — all exact). So the earlier #4 "castle occupant deals 5/takes 1 = impossible" was my MANUAL mis-pairing of the same own-loss/target confusion, NOT a real terrain effect. **Conclusion: `ai_terrain_strength_term` feeds only the AI attack-decision heuristic; the live melee casualty math has NO terrain term** (consistent with the symmetric `$9E20`/`$9D03` bytecode). Still want ONE clean castle-OCCUPANT fight to nail it 100% (this battle's castle cells held only deploys/+1s, no occupant exchange), but forest=no-effect + the bytecode make terrain-in-melee very unlikely. v4 self-check bug FIXED (predict on the target write, confirm the cur's own-loss against it).
- **RUN #6 (Yamashiro fief13 atk → Yamato fief9 def, v4 self-check FIXED) — RE-OPENS terrain; run #5's "no effect" was PREMATURE.** With the own-loss bug fixed, complex multi-terrain exchanges show real DIFFs the flat formula does NOT explain (±1–2): #13 castle→forest target −1 (flat −3); #15 forest→forest target −4 (flat −2, DIFF **+2**); own-losses consistently −1 under flat. Hand-check of #15: defender took 4 → needs p≈67, but flat gives p=45 and a forest strength-boost only reaches ~46 → **neither flat nor a simple terrain term explains it.** Also #14: the castle defender GAINED +1 right after attacking → the mystery +1 happens MID-COMBAT and corrupts the men used in prediction. So: **the flat formula is exact only on SIMPLE, low-contest exchanges; it diverges in complex battles, cause UNRESOLVED** (candidates: the momentum term's exact form, the +1 mechanic, or a real terrain effect). Run #5's clean forest match was a low-complexity coincidence — do not treat terrain as resolved either way.
- **RUN #7 (v5 dual-prediction: flat vs +terrain) — ✅ TERRAIN CONFIRMED IN MELEE. The original full formula was right; "flat" was my error.** v5 dumps each unit's S term breakdown and predicts under BOTH flat and +terrain. On castle exchanges the +terrain model wins decisively on BOTH halves:
  - #15: cur(clear) → defender on CASTLE. Castle adds `terr=12` (`pct_op(5,90)·3`) to the defender's S, flipping p 60→46. `flat: target −4 ✗ / own −2 ✗` ; `+terr: target −2 OK / own −4 OK` (#16). Both halves match +terr, neither matches flat.
  - #17/#18: castle defender attacks → own-loss `flat −2 ✗ / +terr −1 OK`.
  So `ai_terrain_strength_term` (castle +270%, forest +60%, town +30% of men, ·via `terrain_strength_mult_table`) DOES feed the live melee strength — exactly the bytecode. **This resolves the saga: the run-#4 "tanky castle" was REAL; runs #4–#6 failed only because I predicted FLAT (omitting terrain) and mis-paired own-losses.** The melee formula is: `S = men + DEFENDER-home + unit-rank + 8stat-40% + momentum + TERRAIN`; `p = S_atk/(S_atk+S_def)`; casualties `pct_op(men,pct)+(pct≥50?1:0)`.
  - **Residual ±1 noise** on some exchanges is the deploy/combat WRITE-INTERLEAVE (#13: `cur base=0` because its deploy write landed AFTER the exchange) and small-unit rounding/momentum — NOT a formula gap. (Not script lag: write callbacks are synchronous.)
- **RUN #8 (Shinano fief15 atk → Mino fief8 def [Oda's]) — TERRAIN RULE NOT a simple symmetric term; SCRIPT RELIABILITY is now the blocker (Chris distrusts the tool, correctly).** This run contradicts run-#7's "symmetric +terrain confirmed": #17 castle on the TARGET (attacked) → +terr matches, flat misses (castle reduced the target's losses); #23 castle on the CUR (attacker) → FLAT matches, +terr over-predicts (castle did NOT boost the attacker's output). So the leading hypothesis is now a **DEFENSIVE terrain bonus — it helps the unit being ATTACKED, not the one attacking** (reconciles #7's #15 + #8's #17 vs #23). BUT #18 (forest cur took MORE than flat) muddies it, and the script can't be trusted to settle it because of:
  - **Deploy/combat WRITE-INTERLEAVE**: exchanges fire before a unit's deploy write (e.g. #19 `cur base=0`, deploy at #20) → poisoned men → garbage prediction. Not all 5v5 deploys are cleanly captured before combat starts.
  - **The mystery mid-combat `+1`** changing men used in S.
  - **Low fidelity** on 1-man units (predictions collapse to one rounding bucket).
- **DON'T re-flip the terrain conclusion again.** STABLE & TRUE across all runs: terrain DOES affect melee (every castle/forest exchange diverges from the flat no-terrain prediction). UNRESOLVED: the exact rule (defensive-to-the-attacked-unit is the current best read, NOT the symmetric strength-term). **BLOCKER: harden the logger first** — (a) guard against exchanges whose units were just deploy/+1-written (flag/skip), (b) track per-side TOTAL men to classify the +1 (conservation = redistribution), (c) flag low-fidelity (≤~2-man) exchanges. Then re-run on a high-men battle.
- **RUN #9 (v7 full-array recorder + diff-based analyzer, Mino fief8 atk → Iseshima fief12 def) — ✅ TERRAIN IS A DEFENSIVE BONUS (the `def` model, confirmed by DISCRIMINATING evidence).** The offline analyzer scored each exchange under flat / sym / def. The two castle situations split the models cleanly:
  - castle unit **ATTACKING** (`cur(s1u0)@CAS → s0u1@.`, obs tgt−2): `flat OK, sym ✗(−4), def OK` → terrain gave the attacker NO boost.
  - castle unit **BEING ATTACKED** (`cur(s0u1)@. → s1u0@CAS` and `cur(s0u2)@. → s1u0@CAS`, obs tgt−1/−2): `flat ✗(−3), sym OK, def OK` → terrain reduced the defender's casualties.
  `flat` fails the second, `sym` fails the first; **only `def` survives both.** So **terrain strengthens the unit BEING ATTACKED (reduces its casualties), and does nothing for the attacker** — `ai_terrain_strength_term` enters as a DEFENSIVE term, NOT the symmetric strength-term. This is the discriminating result the earlier runs lacked (it's why flat#5, sym#7 each "confirmed" wrongly). RESOLVED.
  - **The "log now, calc later" rearchitecture is what cracked it:** v7 recorder logs the full men[10]/col[10]/row[10] arrays (the write-LABEL desyncs during bursts, so the analyzer DIFFs the arrays); analyzer pairs exchanges with target = OPPOSITE side from cur (fixed a same-side mis-pairing). Low-fidelity (≤2-man) exchanges flagged & ignored.
  - Remaining tiny: one `+1` gain at `$9D4B` (conservation: classify redistribution vs reinforcement); forest/town defensive multipliers (castle confirmed).
- **RUN #10 (high-men forest, Musashi fief2 atk → Noto fief15 def) — exposes a TOOL problem: per-casualty ATTACKER ATTRIBUTION is unreliable, so high-men scoring can't be trusted yet.** Smoking gun: an exchange `cur(s1u2,2 men) -> s0u2(15 men), obs tgt−8` — a 2-man unit's S is ~6, max ~2 casualties; it CANNOT deal 8. So the `cur` registers (`$7BE8/$7BE4`) are STALE — they don't reliably name the unit that dealt a given casualty (a bigger defender hit s0u2 while `cur` still pointed at s1u2). This poisons every model prediction at high men (wrong attacker → wrong p), and explains the inconsistencies here (#2 big forest unit takes ⅓ of predicted; #5 castle-defender matches FLAT not def; #10 castle-attacker "deals double"). **Implication: run-#9's clean `def` result was clean by LUCK (few units, little interleave → `cur` happened to be right); it is NOT a high-men certification.** The men/pos ARRAYS remain ground truth; WHO attacked is the missing piece.
- **NEXT (before any more terrain conclusions): recover the real attacker per casualty** — (a) infer it from positions (the trusted arrays: the enemy unit ADJACENT to the target), or (b) trace the combat loop for where the true attacker is held vs the stale `cur`; (c) interim guard: analyzer flags physically-impossible exchanges (attacker too weak for the observed casualties) and discards them. Terrain rule (defensive vs exact magnitudes) stays OPEN until the attacker is trustworthy.
- **PAUSED 2026-06-13.** Combat CORE (men+home+rank+8stat40+momentum, p=share) is first-order-correct (matches clean/low-interleave exchanges). Terrain affects melee (deviates from flat) but the exact rule is NOT certified — blocked on the attacker-attribution tool issue above. Off-screen resolver + player tax still untested.
- **NEXT:** (a) locate the defensive terrain casualty-reduction (re-read `validate_phase_unit_cells_draw_cursor $9B4A` at the top of `resolve_mutual`, `ai_select_unit_combat_action`, the move handlers — NOT in `resolve_mutual`/`apply_pct_reduction` themselves, both confirmed clean/symmetric); (b) verify the +1 = redistribution by tracking per-side total men; (c) confirm the unit-rank/commander bonus; (d) more castle/forest data; (e) OFF-SCREEN resolver (watch OFF); (f) player difficulty tax.
- **STAGE-5 = BATTLE CLEANUP — WALKED (`dispatch_battle_resolution $AF3B` → two cleanup calls).** Resolution announces the outcome, then runs succession + conquest.
  - **A. Succession / daimyo-death (`transfer_owned_fiefs_and_announce_succession $AE2C`).** If a capital fell, `announce_daimyo_death`; the fallen lord's ENTIRE holdings are enumerated and announced "fief NN has passed from lord X to lord Y"; AI elimination tracked via `increment_ai_player_count`.
  - **B. Resource disposition (`apply_conquest_outcome $E03C`) — CHRIS'S "men/rice/gold → the fief?" CONFIRMED, and richer:** the conquered fief (`battle_defending_province*26+0x7001`) receives the **SUM of BOTH sides' survivors**: `gold = war_attacker_gold + war_defender_gold` (`+0`), `rice = att+def` (`+6`), `men = att+def` (`+16`). So the winning army **garrisons the captured fief with everything that survived from both sides — your men move FORWARD into the conquest, they do NOT return home** (a real strategic cost: winning relocates your force).
  - **`transfer_force_triplet $DF73`** — the conquered fief's morale/skill/arms (`$7013/15/17`) become a **men-weighted blend** of attacker vs defender (`scaled_force_transfer`, weighted by `war_attacker_men`/`war_defender_men`).
  - **`cap_arms_at_index $DFFE`** — rifles re-capped to the NEW arms level (**rifle cap = `arms/50 + 20`**; excess rifles in `$76AB` spill back to `$76A9`). The arms→rifle-cap (Chris) is enforced post-conquest too — and this is the exact cap formula.
  - **`daimyo_stat_transfer $DF3D` — battles PERMANENTLY shift daimyo stats: the WINNER's daimyo +1 Drive/Charisma/IQ (record `+2/+4/+5`); the LOSER's daimyo −1 each.** (A feedback loop: winners snowball their personal stats, losers decay — independent of the AI-only `random_daimyo_stat_increment`.)
  - **Faction absorption:** if the capital fell (`test_6f65_bit7(local9)`) → `reassign_fiefs_to_conqueror $DEC1` transfers ALL the loser's fiefs to the victor, clears capital flags, each inheriting `ai_state(attacker)?5:0` (re-confirms #27: player conquest → Direct(5)). Single-fief win: `fief_owner[def]=attacker; ai_state[def]=ai_state(attacker)?5:0`.
  - **Extras:** `clamp_field_6d2d_to_30` caps the conquered daimyo's tax rates at 30; `cap_fief_stats` clamps both fiefs; **uprising case** (`selected_province_idx==50`): the rebel "attacker" contributes nothing and the fief takes a **10–20% loyalty hit** (`pct_op(loy, rng(10)+10)`).
  - **★ OFF-SCREEN RESOLUTION — there are TWO different combat formulas (Chris's question).** An AI-vs-AI battle (AI invasion OR uprising) is gated at bank-1 `$9130`: **`if (ui_confirm_flag_6e7d || ai_state(defender)==5)`** → run the full tactical engine (`ai_turn_loop_redispatch_flag=1` → master loop `call_bank_wrap(2)` → `battle_init_driver`, both sides AI-played); **ELSE** (watch-battles OFF and the player isn't the defender) → **skip bank 2 entirely** and call the abstract one-shot resolver **`resolve_siege_assault_outcome $8DFD` (bank 1).**
    - **The off-screen strength formula is SIMPLER & DIFFERENT:** `strength = men·(2 + [attacker-bit | defender-is-capital]) + arms + skill + morale`, then **+10% morale to whichever daimyo has higher DRIVE** (record `+2`). Higher strength wins (single comparison, no day-loop). The loser's surviving men split (winner absorbs ½); capital capture rolls a **Drive-based escape** (`rng(drive/10)` → flee to another fief vs die); outcome → `announce_daimyo_death`; then it calls **the SAME `apply_conquest_outcome`** (men/rice/gold sum into the fief, faction absorption, daimyo ±stat, rifle cap — cleanup is shared).
    - **So among daimyo stats, ONLY DRIVE matters off-screen** — vs the tactical engine's full 8-stat contest (all 5 daimyo stats), terrain, unit-type ladder, and momentum. **CONSEQUENCE (emulator-testable, possibly exploitable): the "Watch Battles" setting changes which formula resolves AI-vs-AI wars** — ON routes them through the men+terrain+stats tactical sim (AI plays both sides), OFF through this men-dominated abstraction — so a purely cosmetic-looking option can alter how the strategic map evolves.
  - **TWO POSITIONAL MECHANICS (Chris's follow-ups):**
    - **Castle breach halves morale (`halve_defender_morale_for_breaching_attackers $AD86`, run at the TOP of every combat day).** Scans the attacker's 5 units; the first one found standing on a **Castle cell (bit 32)** → **defender fief morale `= morale/2`** (then break) + "morale is falling." Because it re-fires each day the castle is held, morale **decays geometrically** (50%→25%→…). Morale is load-bearing (the weight-10 stat in the strength contest + a flat strength add + the bribe-defense score), so a breach rapidly collapses the garrison. This is the payoff for reaching the castle tile.
    - **Town chaos is a PER-EXCHANGE town-value reduction, NOT an end-of-battle one-shot (`reduce_defending_province_town_chaos $9DA8`, called from the melee resolver on EVERY attack).** If either combatant's cell has **bit 8 (town)** → "the town is in complete chaos" and the fief's **town/commerce value (`$7005`)** is cut: `c = casualties/2; town -= pct_op(town, math32_2arg(c, town−c))·10` (saturating to 0). The arithmetic folds to a drop of ≈ **5× that exchange's casualties** each time. So repeated fighting on the town tile progressively razes commerce — a bloody town capture leaves it economically gutted. (The ·10 digit-math wants an emulator spot-check.)
  - **BANK 2 / COMBAT ENGINE = STRUCTURALLY COMPLETE** (both the watched tactical engine AND the off-screen `resolve_siege_assault_outcome` sibling). Remaining = emulator certification only: the casualty amounts, the `115−15·skill` player difficulty-scale direction, the bribe `side_resource [+0]/[+4]` offsets, and the off-screen-vs-tactical outcome divergence.

### #28 — COMBAT opened (bank 2): the 8-stat strength formula + supply + the unit-type ambiguity — 2026-06-12
First walk of the combat bank (its own bank, bank 2; entry `effect_war_a` bank 1 → bank 2). Grounding the ch.14 trace-map against the decompiled C.
- **THE STRENGTH FORMULA (`ai_sum_battle_strength $8E5C`) is the AI's ATTACK-DECISION HEURISTIC, NOT the combat resolver (Chris, 2026-06-12).** It compares **8 stats**: 5 daimyo (health/drive/luck/charisma/iq, +1..+5) + 3 fief (morale+18/skill+20/arms+22), winner of each taking its `battle_strength_stat_weights` weight into `$7BEA[side]`; side score = `men × (1 + 0.4 × stat%)` (`ai_score_strength_term_40pct`); `ai_attacker_outstrengths_defender` = `score(att) > score(def)`. **Chris: this does NOT predict actual combat** — the real outcome is the per-round casualty math (below, to be walked). → **EXPLOIT FODDER:** the gap between this heuristic and the real resolution means you can *look* strong (game the 8 stats to deter/bait the AI) vs *be* strong (game what the casualty math actually rewards) — two different optimizations.
- **UNIT MODEL (Chris-corrected): 3 TYPES, up to 5 UNITS in FIXED POSITIONS.** Each of the ≤5 slots has a **fixed type** (Rifles/Infntry/Cavalry, the `(wrap_0_2(slot)+1)%3` mapping in `draw_unit_type_label`); **Assign distributes the men-% across the slots** (`render_arms_edit_screen` over the 5-entry `$76A9`); **0% is allowed for every slot except #1 (the commander).** `distribute_men_into_unit_strengths $91D5` splits total men by those %s. So *not* "5 types" — 3 types in 5 fixed-position slots. (Treat the toml's "5 unit types" label as loose.)
- **SUPPLY / the DOUGHNUT (confirmed).** `consume_daily_battle_rice` drains each side's rice every combat day (≈`rice/30` + remainder carry, hitting the strength when starved); `side_has_rice_for_day` gates another day on remaining rice. So a defender who avoids battle **starves the attacker out** → "you have no rice!" (ch.14's doughnut, now mechanized). Exact tick rate (rice/30 vs the /15 day-check) wants a clean read.
- **CAPITAL RELOCATES ON A WIN** (`end_war_relocate_capital`): conquering relocates the victor's capital flag to the conquered fief — ties to the mobile-seat thread (ledger #19) and the conquest-state inheritance (ledger #27: conquered fief = `ai_state(attacker)?5:0`).
- **Tactical layer:** 5 verbs (Attack/Bribe/Flee/Pass/View, `combat_command_menu_input_loop`); a 5×11 tile grid (`is_tile_in_bounds`: x≤10,y≤4); per-unit move/attack; 4 endings (commander-killed / exhausted-morale / no-rice / annihilation) + retreat.
**TOP-DOWN WALK (Chris's method: setup → menu → terrain → formulas; treat NOTHING as fact). Spine = `battle_init_driver $AFE1`:**
```
SETUP:  map_populate (terrain) → render → battle_init_defender (read defended fief's
        gold/rice/men; if rice≤0 OR men≤0 → undefended → INSTANT resolution, no battle;
        else split men into the ≤5 slots) → deploy_both_sides_units_loop (deployment)
DAY LOOP (max 30 days, $B05B): if a side's strength ≤0 → resolution(4) annihilation;
        run_both_sides_combat_turn(day) → if it returns nonzero, resolve; else
        consume_daily_battle_rice (supply tick) → day++
RESOLVE: dispatch_battle_resolution(code)   [3 = 30-day timeout (selected/attacker set
        as winner_sel), 4 = annihilation, 7/8 = defender had no rice/men]
```
- **Combat is capped at 30 DAYS**; rice drains once per day — the doughnut has a hard clock (outlast 30 days OR starve the attacker's rice → he leaves).
- **STAGE-1 SETUP — the "4 setup restrictions" DEBUNK Pass-1's "4 round outcomes" (Chris was right it was misinfo).** `set_combat_arena_rect_by_approach` restricts the **ATTACKER** to a 4-deep edge band by approach direction (from the strategic-map fief positions): **N→rows0-2 (code1), S→rows2-4 (code2), W→cols0-3 (code3), E→cols7-10 (code4)** on the 11×5 (x≤10,y≤4) grid. The **DEFENDER deploys anywhere** → a real positional edge. AI places via `ai_place_combat_units_random_or_smart`; the player via `player_interactive_unit_move_loop`.
- **STAGE-2 TERRAIN (one step at a time).** `map_populate $8903` builds the 11×5 grid (each cell → a 4×4 metatile block in the `$7BFD` staging buffer). Per-cell terrain = `lookup_terrain_attr_record` → `read_map_cell & 254` maps the bitmask `32/16/8/128/4/64 → terrain index 0..5` → a **16-byte record in `terrain_attr_table $B11E`** (6 terrain types; **the record fields = the combat modifiers are still UNANALYZED** — extract them where the day loop consumes them). The per-cell data is a **per-fief 55-byte map** (11×5) in `tactical_map_cell_pool $A57E` (bank 4), selected by `province_to_mapid_table $F70E` — every fief has its own baked tactical map (the doughnut/chokepoint topology). Water/border = `map_water_cell_tile`.
- **STAGE-3 THE DAY (`run_both_sides_combat_turn $ADD1`).** Each day: (1) `halve_defender_morale_for_breaching_attackers` — if attackers have **breached**, the defender's morale is **halved** (a positional/castle mechanic); (2) each side acts in `cur_combat_side` order — **AI → `ai_run_all_units_combat_actions`**, **player → `combat_command_dispatch_loop_per_unit`** (the per-unit 5-verb menu); (3) returns nonzero when the battle resolves. Both paths converge on per-unit attacks → the casualty math (the REAL damage formula, next).
- **STAGE-4 THE MENU = 6 VERBS (ch.14 missed "Move").** `combat_command_menu_str_ptrs` = **Move / Attack / Bribe / Flee / Pass / View** (`combat_command_dispatch_loop_per_unit`: per unit slot 0–4, pick a verb via `combat_command_jumptab`; a handler returning truthy re-prompts the same unit, falsy advances; **verb 3 = Flee ends the battle**; commander-death also ends it).
- **STAGE-4 THE REAL DAMAGE FORMULA (`resolve_attack_apply_casualties $9E73`) — and it is NOT the 8-stat heuristic (proves Chris's point).** Each attack exchange is a contest:
  - **attacker_score = `rng(6−const_two) + attacker.morale(fief +18) + attacker.daimyo.Charisma(+4)`**
  - **defender_score = `defender.morale + defender.daimyo.Charisma + 2·const_two`**
  - If `attacker_score > defender_score`: **defender-unit casualties = `defender_unit_strength × (margin / attacker_score)`** where `margin = attacker_score − defender_score` (`pct_op(strength, math32_2arg(margin, attacker_score))`), capped at 9999; else just a **morale chip** (`defender.morale −= attacker-is-AI ? (6−skill) : skill`).
  - **So actual combat is a MORALE + CHARISMA contest** (+ an rng and a difficulty term that **favors the DEFENDER**, `+2·skill`) — NOT the `ai_sum_battle_strength` heuristic (which weighs all 8 stats incl. health/luck/iq/drive). **THE EXPLOIT, grounded:** the AI decides to attack on the 8-stat *look*, but battles are decided by **morale + charisma**. Pump morale (feed troops, ledger #26) + a high-Charisma lord → win battles the AI thinks it can take; conversely a high-luck/iq lord *looks* strong to the AI heuristic but may fold in the real exchange.
  - **⚠ NEEDS EMULATOR CERTIFICATION** (this area had the most Pass-1 misinfo): the casualty *amount* bookkeeping (the `arg2 / defender_strength` divide; the `+local11` write back to the attacker's unit-0/resource; the side_resource `+4` field) reads murkily from the decompiler — derive the exact casualty count on the emulator before promoting to a chapter. The CONTEST (morale+cha+rng vs morale+cha+2·skill) and the difficulty-favors-defender direction are clear. A second path `resolve_attack_apply_mutual_casualties` (head-on clashes, `calc_battle_strength_pct_one_side`) splits casualties both ways — to walk next.
- **NEXT:** the second casualty path + terrain's 16-byte modifier consumption + the Bribe/Move/Flee verb handlers; then an emulator harness to certify the casualty numbers. Treat ch.14-17 + toml as suspect throughout.

### #27 — The ACTION-ECONOMY asymmetry + Grant policies = alternate AI behaviors (Chris's threads) — 2026-06-12
Chris's follow-ups cracked open the biggest AI advantage and the real meaning of Grant.
- **THE ACTION-ECONOMY ASYMMETRY (the headline).** Player `issue_province_command` = *"Your orders?"* → pick ONE command → the loop breaks as soon as a command **consumes the turn** (returns 1). So the **player gets ONE action per fief-turn** (info looks are free). The AI's `ai_econ_action_state0` runs the **whole `ai_econ_command_dispatch` cascade** — recruit + feed + arm + train + (town + dam + grow) + trade — **plus** `random_daimyo_stat_increment` **plus** a 25% arms bump: **~6–8 sub-actions in ONE fief-turn.** So Chris's "free action" instinct is exactly right — the AI's train/trade/recruit/develop are all *bundled free* into one turn. This is a **structural action-economy advantage** independent of the stat subsidies — arguably the main reason the AI keeps pace. Kept exploitable only because each AI action is **small** (surplus-bounded) and **unstrategized** (random tax, never Assign, weakest-target wars): broad-but-shallow vs the player's one focused, optimized move.
- **"Same routine as the player" was WRONG.** The AI calls the player's **effect handlers** (`effect_grow`/`effect_dam`/`effect_train`/`effect_send`) but **not** the player's **drivers** (no prompts; it self-sizes via the surplus). And it never touches some player verbs at all (Assign). Same *effects*, totally different orchestration + a different action economy.
- **GRANT POLICIES = alternate AI behaviors = how the player buys back the action economy.** Each Grant state runs ONE handler per turn, multi-action within its focus: **Industrial(1)** `ai_develop_town_handler` (town+trade+tax), **Military(2)** `ai_state2_recruit_arm_train` (war+recruit/arm/train), **Farming(4)** `ai_develop_dam_and_grow` (dam+grow), **Balanced(3)** the full cascade (NO subsidies), **Direct(5)** = player manual (1 action). So Granting trades manual control for **AI-style multi-action throughput** in one focus.
- **Home(0) is strictly better than Balanced(3)** — Home = cascade + 10% daimyo-stat-boost + 25% arms-bonus + the Spring boon (ledger #24); Balanced = cascade only, and (state≠0) it takes the Spring decay.
- **⛔ CORRECTION (Chris, 2026-06-12) — the PLAYER CANNOT GET HOME(0) FIEFS.** My earlier "leave conquered fiefs at Home" was WRONG. **Conquest inherits the ATTACKER's state:** `apply_conquest_outcome $E194` and `reassign_fiefs_to_conqueror $DF2B` both set `ai_state(conquered) = ai_state(attacker) ? 5 : 0`. The player always attacks from a Direct(5) or granted(1–4) fief (all nonzero) → **every player conquest, single or whole-faction-absorption, comes out Direct(5)** — you micro it (or Grant it to 1–4). The player starts with one Direct fief and has **no Home(0) bootstrap**, so player fiefs are *only ever* 5 or 1–4 — **never 0**. (The "victory {Home 33,...}" were AI/unconquered fiefs, not the player's.) "You conquer the way you fight": attack from a hands-on fief → a hands-on prize.
  - **This makes the asymmetry STARKER:** the AI's fiefs are all Home(0) = full cascade + ALL subsidies; the player's are Direct(5) (1 action, no subsidy, takes Spring decay) or granted(1–4) (focused, no subsidy, decay). **The player can never replicate the AI's multi-action-Home-with-subsidies mode** — and conquest *adds Direct fiefs to micro*, so the action-economy burden GROWS with the player's success while the AI auto-manages.
- **The daimyo stat-bump is AI-ONLY and holdings-scaled (Chris).** `random_daimyo_stat_increment` is gated `ai_state==0` with **no capital gate** — so it rolls on *every* Home fief a daimyo owns (a sprawling AI daimyo balloons), and since the player never owns a state-0 fief, **the player's daimyo never gets it** (stats fixed at roll, only drained by marry/events). Pure AI subsidy that snowballs with AI conquest.
- **The market IS moved by AI trading.** Each AI rice trade nudges the global `$6E0B` rate ±1 (`cycle_economy_rate`), accumulating intra-year, reset by the yearly reroll. With many fiefs trading (75% of develop turns), the rate drifts — likely **net-down from AI rice-selling to fund development**, so AI activity tends to make rice cheap for the player. (Quantify: an emulator sweep of the rate over a year.)
- **THE GAME CLOCK (Chris: "the hire mechanic sets a real clock").** Hire/develop caps scale with the year: men cap `(year−1559)·40`, town `(year−1559)·100+100`, grow `(year−1559)·50+250`. The AI is **weak early, strong late** — a built-in escalation that, with the early Luck-assassination window, is the engine's "**win early**" pressure. The hire clock is the spine of it.

### #26 — The AI turn, top to bottom (decision order · probabilities · stat influence) — 2026-06-12
Chris's brief: a full top-to-bottom walk of the AI's turn — order, odds, and whether daimyo stats move them. Written into ch.12 as "The AI turn, top to bottom." Findings:
- **Decision order (`ai_econ_command_dispatch`):** seed rice if 0 → token-garrison an undefended capital → **~90% MILITARY** (war→recruit→arm→train), STOP if it acted → else **~90% develop town + ALWAYS dam/grow**. Attack-first, build-second.
- **The probabilities:** military entry `rng(10)≠0` (~90%); recruit `rng(10)<const_two+3` (≈(skill+3)/10, **rises with difficulty**); town `rng(3)≠0` (2/3); train `rng(2)` (50%); reinforce `rng(100)==0` (1%); war commit needs a men-ratio advantage (`ratio−10−rng(skill·3)>60`) or 1/100.
- **Spend-sizing without a prompt:** `ai_calc_men_surplus = {gold−men, rice−men}` (clamped ≥0) — the AI keeps a reserve = its army size, spends the surplus; caps scale with the **game year** (AI strengthens as the campaign ages). It even **plays the rice market**.
- **War targeting (`ai_try_war_attack`):** target = **weakest enemy by *provisioned* men** (`pick_weakest_men_fief`; a fief with no rice = 0 men → starved fiefs are magnets); needs men AND rice to attack; risk-averse commit. → bank-2 combat. The "no real scorer" thesis is literally true: the scorer is men-ratio.
- **DO DAIMYO STATS ALTER THE ODDS? — only DRIVE.** The cascade reads difficulty/year/market/province-stats, **not** the daimyo's personal stats — EXCEPT **Drive = the aggression dial** (`ai_relations_and_low_drive_skip_gate`: `Drive<50` respects relations & won't attack liked fiefs; `Drive≥50` ignores them; also gates the monk-fief attack). Charisma/IQ/Luck/age/health are inert on *decisions* (they matter in combat/events/assassination). So the AI plays the same opening regardless of who the lord is; only aggression (Drive) and battle strength vary.
- **Partial answer to Q1 (what relation buys):** relation **gates AI attacks, but only for Drive<50 daimyo** — a bold (Drive≥50) lord rolls over your pacts/marriages. So diplomacy's deterrence is Drive-conditional. (Still open: the decay-vs-deterrence quantification.)
- **Tie-back noted in ch.12 for combat (ch.14-17):** AI wars (`effect_war_a`) and uprisings (`spawn_uprising_force`) both resolve in **bank 2**; combat should close the men-ratio/`$8EB8` strength compare (Drive re-enters), rice/supply exhaustion, and the uprising-attacker resolution.

**DEEPER PASS (Chris pushed — the first walk was too shallow), 2026-06-12:**
- **The cascade is NOT military-XOR-develop.** `ai_state2_recruit_arm_train` returns 1 only on a launched WAR, so the `&&` falls through: **military-prep runs ~90% of turns AND develop also runs whenever no war fired** — an AI fief does a little of everything each turn. Military spends gold FIRST.
- **WHY the AI under-develops (Chris #2):** surplus = `{gold−men, rice−men}` (reserve = army size) and the **military pass eats it first** → develop gets scraps. A big army leaves ~0 gold over `men`, so military fiefs stay economically stunted. Real, mechanism nailed.
- **WHY few wars despite 90% military (Chris #1):** entering the pass ≠ attacking; a war needs the men-ratio gate (`ratio−10−rng(skill·3)>60`) to pass — most fiefs have no soft-enough neighbour. **No per-year attack counter** — the limiter is opportunity. Flip side: a fief that goes weak (esp. starved → 0 provisioned men) gets piled on by every adjacent stronger daimyo. Weakness summons wars, not a timer.
- **TAX:** the AI never strategizes it — `ai_seed_fief_tax_rate` re-randomizes to `rng(30)+35 = 35–64` every develop turn, so AI tax **wanders 35–64** (never the 90s that self-trigger riots).
- **ASSIGN (army comp):** the AI **NEVER** uses it — `effect_assign` has only the player's `driver_assign` as caller; AI sets unit-type composition at hire only, can't re-mix. Player-only lever.
- **TRADE:** on a develop turn, 75% it rebalances surplus by price (sell rice dear / buy cheap) → moves the *global* `$6E0B` market the player shares.
- **HIRE/TRAIN:** hire when `men < min((year−1559)·40, header)` at prob `(skill+3)/10` (barely early-game, grows late); train flat 50%/military turn.
- **AI daimyo STAT GROWTH:** `random_daimyo_stat_increment` — AI fiefs only, 10%/turn, a random daimyo stat +2 (wrap 200). AI lords' stats drift UP over the campaign; the player's are fixed at roll. Another anti-player subsidy.
- **AI develop uses the player's √-curve** (`effect_grow`, the `(6−skill)` term) — not a cheat; one decompiler bookkeeping ambiguity in the AI grow (`output += spend` alongside `effect_grow`) flagged for bytecode-check.

### #25 — The EVENT SYSTEM enumerated → new appendix-events.md (the deep dive, not a glance) — 2026-06-12
Chris's push: the bank-0 glance (#24) was reconnaissance; walk the events properly. Did, and it corrected my own #24 labels. Built **`appendix-events.md`** (season · trigger · result). Findings:
- **The 75% common event is the UPRISING dispatcher (Riot/Revolt), not a "boon"** (my #24 mislabel). Two eligibility variants drive it: **RIOT = loyalty variant** (low loyalty / **high tax** / low Charisma → "The people are rebelling!", player can quell by spending) vs **REVOLT = morale variant** (low **morale**, the army stat → ownership **flips**; at an AI capital the rebels can win → `announce_daimyo_death` + `find_fiefs_of_owner` = **faction collapse, same as assassination**). Confirms Chris's "military uprising if morale too low" — it's the morale-variant revolt.
- **The "zealot" label is a confirmed MISLABEL** (Chris's suspicion). Uprising flavor is cosmetic, keyed by **fief index** (`select_message_string_by_flags_and_arg`: fiefs **7/23 → "zealots"**, **13/30 → "monks"**, else rebels/rioters). The spawner `spawn_zealot_uprising_force_from_province` serves all three → should be `spawn_uprising_force_from_province` (flagged for rename). Chris's in-game "religious zealot uprising" = a revolt that landed in fief 7/23.
- **Other events grounded (real names via `announce_seasonal_event`):** **TYPHOON** (Summer, 50%, *"Summer brings typhoons"*): `output ×= (0.9·dams)%` — **dams are typhoon insurance** (no dams → output wiped); + wealth loss. **PLAGUE** (25%, *"Lord, plague has come"*): men & output ×50–99%, **and at a capital the daimyo loses `rng(9)+1` health** (the only province event that hits a life pool). [These were my #25 mislabels "flood/ravage" — corrected to typhoon/plague when Chris asked "did we find plague?" — yes, it's the ravage event.] **Illness/sickness** (every season, `rng(400)<100−health`, "has taken ill") is a SEPARATE personal event. **Natural death** (every season, age≥70). **Aging** (Spring, age+1/health−1/yr).
- **BIG — the Spring rubber-band (BYTECODE-VERIFIED).** In the aging pass, **state-0 (AI) fiefs get a wealth/loyalty BOON** (`event_boost_province_wealth_loyalty`, 50%), while **state-≠0 (player Direct + Granted) fiefs DECAY 3 stats by `rng(const_two)`** at difficulty>1. The gates are confirmed in `$9F8C` bytecode (boost⟺ai_state==0 `$9FD8`; decay⟺ai_state!=0 & const_two!=1 `$9FF7`/`$9FFF`). So the AI is *subsidized* and the player *taxed*, scaled by difficulty — and **Granting a fief off Home(0) exposes it to the decay** (a hidden cost of delegation; leaving it at Home earns the boon instead). The exact 3 stats (all readings hit wealth +14; decompiler says wealth/men/skill, hand-trace says loyalty/wealth/morale) want an emulator diff — the structural finding doesn't depend on it.

### #24 — THE MAIN GAME LOOP grounded (bank 0): vm_bootstrap + the seasonal task rotation — 2026-06-12
Walked ch.12/13's subject in the grounded C. The turn loop lives in **bank 0** (its own bank, as Chris noted; commands=bank 1, combat=bank 2). Closes ch.13's #1 open item ("the top-level loop hides").
- **Master loop `vm_bootstrap $A778`** (bank 0): `init_new_game_state` then forever, each SEASON: (1) `ai_strategic_turn_planner` (season change); (2) `call_bank_wrap(2)` → **bank 2 combat** if a war/revolt is staged; (3) `shuffle_fief_turn_order_array` randomizes the `$6F1B` order; (4) `call_bank_wrap(1)` → `ai_per_fief_command_driver` = the **command phase** (walks `daimyo_turn_order`; player's Direct/ai_state-5 fiefs → `issue_province_command` interactive, AI fiefs → the cascade; a war launched mid-phase re-enters bank 2); (5) game-over on `ai_turn_flags` bit 7 → victory/defeat graphic. So ONE driver dispatches player-or-AI by `province_ai_state` (ch.13's structural guess, now grounded).
- **`ai_strategic_turn_planner $A455` (season change):** deferred SRAM save (`write_sram_save_checksum_and_signature`, the Other→Save flag); advance `current_season` (`&3`, 4/year) → **at the year wrap: `current_game_year++` + `roll_period_market_rates`**; `per_period_fief_daimyo_update_driver`; cap all stats; pick + fire ONE random event (~7.5%/fief); illness sweep (low-health daimyo: `rng(400) < 100−health` → flagged, "has taken ill").
- **THE SEASONAL TASK ROTATION** (`per_period_fief_daimyo_update_driver` → `switch(current_season)`): **S0 = aging** (`per_turn_age_daimyo_decay_health_and_province_stats`), **S1 = highwater marks**, **S2 = HARVEST** (`harvest_income_sweep_all_fiefs`), **S3 = relations decay** (`normalize_relations_matrix_lower`). Plus EVERY season: `drift_daimyo_luck` per fief + `check_and_process_daimyo_natural_death` per fief. So harvest is **annual (Fall)**, relations decay **annual (Winter)**, aging **annual (Spring)**; Luck drift + death checks are **per-season**.
- **The Fall harvest (`harvest_income_sweep_all_fiefs`):** per fief — if loyalty>0, `gold += calc_fief_gold_income`, `rice += calc_fief_rice_income` (appendix §4, tax%-scaled); **AI/Home fiefs (ai_state==0) get a bonus `event_boost_province_gold_output`** (economic rubber-banding — the AI is subsidized); **debt auto-repays from harvested gold** (`repay_province_debt_from_gold`); armies eat upkeep (`consume_province_army_upkeep`). A fief in full revolt (loyalty 0) earns nothing.
- **Events (`ai_strategic_turn_planner`):** one per season by RNG — see the new **`appendix-events.md`** (ledger #25). [Correction to my first glance: the 75% branch is the **uprising dispatcher (Riot/Revolt)**, NOT a "boon".]

**RECONCILIATIONS this forces (fixing earlier ledger/doc claims):**
- **Market rates reroll YEARLY, not per-season** (`roll_period_market_rates` only at the year wrap) → fix the Trade docs (ledger #23 / appendix / trade.html said "each season").
- **The per-turn loyalty decay fires at HIGH tax, not low** (`per_period_fief_daimyo_update_driver`: `tax ≥ 90−skill → loyalty ×0.9`) → **resolves ledger #17's open `$A32A` puzzle** (the "fires at LOW tax — counterintuitive" read was inverted; it's a high-tax penalty, every season).
- **Relations decay is ANNUAL (Winter, season 3)**, not per-turn → refine ledger #20 (a Pact's 70 erodes once/year, far slower than implied; deterrence lasts longer).
- **Luck drifts EVERY season** (`drift_daimyo_luck`, 4×/year) → the "Luck decay → early-game window" thread now has its cadence (sign/magnitude still to read in `$A2ED`).

### #23 — Trade: a global commodity/credit market with real synthesis impacts — 2026-06-12
The last non-combat command, and the richest (Chris: "simple interface, lots of impacts"). `driver_trade $A1B6` → 6 services via `jumptab_b9dc`. Market prices = the **period-rolled rate table `$6E0B`** (5 entries, re-rolled once per **year** by `roll_period_market_rates $924A` — see #24), which **also drifts ±1 per transaction** (`cycle_economy_rate`). Helpers CERTIFIED: `ratio_times10_capped = min(⌊a·10/rate⌋,cap)`, `math32_muladddiv = ⌈rate·N/10⌉` → rates are stored ×10 (price = rate/10).
- **Presence (`effect_trade $8A15`):** always at the two commercial capitals (fiefs **13/14**, or 30/32 at 50-fief); elsewhere only when `ai_turn_flags & 1` (set per-turn at prob **(55−5·skill)%** — ~45% at skill 2, rarer at higher difficulty). A concrete reason to hold Kyoto/Sakai.
- **Credit (Loan `$9F04` / Repay `$9FAF`):** borrow against **town collateral** — debt ceiling = `town`; borrowing N gives `gold+=N` but `debt += ⌈(loan_rate+10)·N/10⌉`. So **`loan_rate` IS the interest, baked into the gold-per-debt ratio** (`10/(loan_rate+10)` = 0.91→0.50 as loan_rate 1→10). This reconciles the toml's "sizes the loan, not interest" (it's the implicit cost). Repay is 1:1. **The only way to spend beyond your treasury** — a leverage lever for an early-game rush (borrow cheap when loan_rate is low, fund development/army, repay from harvest).
- **Rice market (Sell `$A003` / Buy `$A068`):** convert gold⟷rice at `gold_rice_exchange_rate`; selling nudges the price down, buying up. Lets you **liquidate rice for gold or stockpile rice (= combat supply) for gold** — ties the harvest economy to the war economy. Caps are the `header` ceiling.
- **Arms (`$A113`):** buy weapons; gain is **diluted by force size** (`N / math32_3arg(arms+men,5,header)`) — diminishing returns like the develop commands, and capped at `header`. An alternative arms source to Build/Train, but merchant-gated.
- **SYNTH IMPACTS:** (1) **Leverage** — loans break the treasury ceiling for a tempo rush; (2) **rice↔gold arbitrage** couples harvest and war economies, and rice doubles as combat supply; (3) the **rates are GLOBAL shared state** — `gold_men_hire_rate`/`hire_gold_rate` in the same `$6E0B` table price **Hire and Ninja** (ledger #1/#2), so the merchant table reaches the assassination economy; (4) the seasonal re-roll + per-transaction drift make **timing** a lever (borrow/buy when cheap). *(Open: quantify the period-roll distribution + whether AI trading moves the global rice price under the player.)*
- **Wiki corrections (`trade.html`):** the spec's open "precise divisor per good" follow-up is now CLOSED (÷10, certified); fixed "debt += N" → the loan-rate-scaled debt; fixed "arms += N" → the force-diluted gain; added the per-transaction price drift the spec missed.

### #22 — Grant = the player's AI-automation dial; Other = the settings, grounded — 2026-06-12
- **Grant (`driver_grant $AF66`) — benign writer, deep meaning in the turn order (Chris's framing).** Capital-gated; writes `province_ai_state[fief]` to a chosen policy. The payoff is the turn engine: `ai_per_fief_command_driver $B89B` `switch`es on the policy each turn to pick the fief's auto-action:
  | state | policy | turn-engine handler → behavior |
  |--|--|--|
  | 0 | Home | `ai_econ_action_state0`→`ai_econ_command_dispatch` — general econ (the **AI default**; conquered/AI fiefs sit here. NOT manual) |
  | 1 | Industrial | `ai_develop_town_handler` — develop town (gold) |
  | 2 | Military | `ai_state2_recruit_arm_train` — **tries `ai_try_war_attack` FIRST**, then recruit/arm/train → an autonomous aggressor |
  | 3 | Balanced | `ai_econ_command_dispatch` — general econ dispatch |
  | 4 | Farming | `ai_develop_dam_and_grow` — Dam+Grow (rice/output) |
  | 5 | Direct | `issue_province_command` — **manual player control** (your capital starts here) |
  - **Fixed a backwards wiki error:** `grant.html` had Home(0)="manual" and Direct(5)="hands-off/aggressive" — exactly inverted (0 = AI-run default, 5 = you-run-it). Also missed Military's auto-war. Now corrected from the `$B89B` switch.
  - Delegated fiefs auto-set their own tax (`ai_seed_fief_tax_rate` = rng(30)+35 = 35–64%).
  - **SYNTH ANGLE:** per the SRAM census the AI never uses states 1–4 (all AI fiefs = 0/Home) — so the themed loops are a **player automation affordance**: conquer → Grant rear fiefs Farming/Industrial to self-develop, set frontier fiefs **Military to wage war for you**, micro only your Direct capital. A late-game force multiplier the AI itself never employs (ties the **AI-exploitability** thread).
- **Other (`driver_other $B23E`) — the options menu, grounded (Chris: "iding the options is grounding for what uses them").** 7 items via `jumptab_b9e8`; the 5 settings + their variables: **Sound**→`audio_wait_gate`; **Animation**→`ai_turn_flags` bit 2 (gates every `ui_helper_e80c` command animation); **Wait**→`delay_loop_count = 2·n²` (n 1–10, times every text box); **Save**→`sram_save_pending_flag` (saves at season end); **Battle**→`ui_confirm_flag_6e7d` (gates whether AI-vs-AI battles are shown; read at `$9130` in the combat/ninja path). Index 5 = End (the only option that ends the turn), 6 = back out.

### #21 — Five atomic commands (Rest / Pass / Map / View / Assign) — 2026-06-12
Pushed out the clean-to-finish atoms. Findings:
- **View (`driver_view $A6C7`) — espionage is a Luck+IQ contest.** Your own fiefs view free; **spying an enemy costs 10 gold** per look (`selected.gold −= 10`, gated `gold < 10` → "You have no gold!"). Spy success = `effect_view_d $A6B3 = rng(daimyo.Luck[+3]) + daimyo.IQ[+5]`, **you vs target**: beat them AND `rng_mod(skill)==0` → clean; else a 2/3 fallback succeeds, the remaining 1/3 (vs an owned target) → "Our spy was caught." → **new stat-table legs: IQ and Luck both gate spying.** View also bundles the vassal list (the "99" sub-option) and the same map-browse renderer as Map.
- **Assign (`driver_assign $AD67` → `effect_assign $AC11`) — confirms ledger #12 + SYNTH BAIT.** Arms-allocation editor: needs men (`+16>0`, else "no soldiers") + **flat 30 gold**; interactive 5-unit-type redistribution over `edit_buffer` (cursor across 5 rows, a `units_delta` pool). Unit-type **row 2 is capped at `arms/50+20`** — the SAME ceiling as Move's `cap_arms_at_index`. No formula, no animation; commits via `commit_arms_record_from_buffer`.
  - **⚑ SYNTH BAIT (Chris):** row 2 = the **rifle/musket** unit type — the highest-damage class (×3 in the combat model). So the province **`arms` stat (+22) gates your rifle ceiling** (`arms/50 + 20` → at arms 100 you cap ~22% rifles, at arms 250 ~25%, …). Arms quality isn't just a battle multiplier — it **buys access to the strongest unit type**, and it's enforced in THREE places (Assign editor, Move's `cap_arms_at_index`, conquest). → a combat-economy lever for the synthesis: pump `arms` (via Build/Train? — verify) to unlock more rifles, the dominant unit. [thread: confirm the row→unit mapping + the ×3 in the damage model when ch.14-17 lands]
- **Rest (`driver_rest $ADB3`) — capital-gated multi-turn lock.** Must be at your capital (`$6DA2`, else "not home"); `rest_turns_remaining[owner] = number_input(1,10)` (per-daimyo, 1–10 seasons). The driver ONLY sets the counter — the actual recuperation (health) is applied **downstream in the per-turn tick**, not here (open thread). Cost = pure tempo (several action-slots).
- **Map (`driver_map $AF38`) — pure view, no effect, no cost.** Renders the section holding your selected fief, then an arrows-to-pan / A-to-exit browse loop (`browse_map_sections`); writes no state and **returns 0** (does not consume the turn). Uses `province_to_map_section_17/50` lookup tables.
- **Pass (`driver_pass $B2A1`) — trivial.** "What a waste" → confirm → return 1 (ends the turn). No state change. Exactly as ch.11 had it.
- **Wikis:** View spec's spy-contest pinned to the closed form (`rng(Luck)+IQ`, was "not yet pinned"); Rest/Map/Pass/Assign specs were already accurate. ch.11 + stat table updated.

### #20 — Diplomacy pair (Pact + Marry): the price scales to YOUR treasury + DRIVE is the diplomacy stat — 2026-06-12
Walked the two diplomacy atoms. Both are **fully formulaic** (ch.11 had Pact's cost as "—"; the appendix had neither) and both **pay the gold TO the target daimyo's fief** (peace is literally bought — the enemy pockets it).

- **Pact (`driver_pact $9C4F` → price `prompt_diplomacy_pact $E3A4`) — BYTECODE-CERTIFIED.** vs an AI target (`ai_state==0`): the AI **offers a pact only with probability 1/skill** (`rng_mod(const_two)==0`) AND, if you're militarily weak (`fief_owner_weakness`), refuses 2/3 of the time. When it offers, **price = `pct_op(gold,50) + pct_op(gold, rng_mod(50)) + 20` ≈ 50–99% of YOUR OWN treasury + 20.** vs a human target (`ai_state!=0`) the other player just types a demand (1–9999). Effect on accept: gold transfers to target, `set_pact_relation $DA4F` = **70**. Verified: bytecode `$E3A4` matches C line-for-line (pct_op is ROM-certified → numbers are emulator-grade).
- **Marry (`driver_marry $9DC4` → dowry `marriage_pact_handler $E314`) — DERIVED (sibling-confirmed).** Capital-gated (`show_not_home_fief` otherwise). AI dowry = `pct_op(gold, rng_mod(30)+50) + 200` ≈ **50–79% of treasury + 200**, gated on **your gold > 200**, same 1/skill-offer + weakness machinery as Pact. Effect on accept: gold→target, `set_marriage_relation $DA7D` = **90** (the strongest tie); rolls a bride portrait (`rng%22+53`).
- **DRIVE (+2) is the diplomacy-attempt currency — promotes the stat-table row from TO-VERIFY to confirmed.** Every Pact/Marry attempt costs the player daimyo **−1 Drive** (`daimyo[+2]−1`). Pact: **−2 Drive** if you decline the price or get refused. **Marry refusal is harsh — `daimyo[+2]−1 (Drive), [+3]−1 (Luck), [+4]−1 (Charisma)`** (net refused = −2 Drive, −1 Luck, −1 Charisma; permanent stat loss). Marry *decline* (after seeing the dowry) costs nothing extra. The toml daimyo-record comment already hinted "+3=LUCK … marry-drained" — now grounded in the driver.
- **CORRECTIONS found in the existing wikis:** `pact.html` claimed *"No formula … the price is read out of the relations state"* — **false** (it's a curve on your own gold, at 1/skill odds). `marry.html` said refusal drops "+3 (skill)" — **wrong, +3 is Luck**. Both fixed.
- **Synthesis read (TENSIONED — see open Qs):** the price scales to your treasury (so it never feels cheap *at full coffers*), the AI gates the offer on 1/skill and refuses the weak, and the product is a relation number (70/90) that **decays once a year** (Winter, ledger #24). *[Corrected by #49: the pact's fief cell decays every season, 10 a year; the marriage's daimyo cell 2 a year, in season 0.]* First read: a regressive sink the strong don't need and the weak can't get. BUT the price formula is **gameable** (below) and relation **does** gate AI aggression — so whether diplomacy is a dead sink or a cheap shield is genuinely open and hinges on quantifying decay-vs-deterrence.

**OPEN QUESTIONS raised by the diplomacy pair (added 2026-06-12, Chris):**
1. **Resolved 2026-11-13 → #49** (one roll in the war commit, blocks multiply per season; decay 10/yr pact, 2/yr marriage). **What does the `relation` value actually buy?** Readers found (ledger #20 grep): `$9422` AI war-target selection spares a target when `rng(100) < relation(target,you)` AND `daimyo.Drive < 50`; `$827C` ally-cooperation roll → War's *"They are your allies!"* block; decay `$9103/$9139` each turn. OPEN: the **decay rate/period**, the effective **deterrence threshold** (is 70 enough to reliably stop a war? how many turns before it bleeds below useful?), the `order_flag` (directional vs symmetric) semantics, and whether the AI ever *raises* relation (only Pact/Marry/normalize seen). Map the full reader set + emulate a pact→decay→AI-attack-roll sequence.
2. **Resolved 2026-11-13 → #49** (the cheese works, about 20 gold, but buys about two seasons against a hard gate). **The gold-cheese (price ∝ current gold).** Because Pact price = `~50–99%·gold + 20`, **spending your treasury down first collapses the cost to ~20** (Grow/Build/Dam/Give convert gold→development, then Pact for pocket change — Drive, not gold, becomes the limiter). Marry is partly cheese-proof: the **floor `gold > 200` + flat `+200`** keeps its dowry ≳ 300 even at the floor. Neither the weakness gate nor the 1/skill offer odds depend on gold, so emptying the treasury doesn't reduce *availability*. → IF relation buys meaningful AI-aggression deterrence (Q1), the spend-down-then-Pact line is a **cheap defensive lever** bounded only by Drive (−1/−2 per attempt) and per-turn decay. Quantify: cost-per-turn-of-deterrence via the cheese vs. the value of the deterrence.

### #19 — ch.11 walk opens: Move deep-dive + the CAPITAL is MOBILE + Bribe is a Charisma contest — 2026-06-12
Resumed the linear chapter walk at **ch.11** (the structural "21 commands" chapter; effect formulas deferred there).
Walking the first non-economic command, **Move (`driver_move $96D1` → `effect_move $8CA5`)**, against the grounded C (`source/4-c/bank_01.c`):
- **Move = capacity-limited troop transfer between OWN fiefs.** Amount capped at `min(src.men[+16], dest.capacity[+24] − dest.men[+16])`. `effect_move` shifts `amount` men donor→target AND blends the **3 military quality stats — morale(+18)/skill(+20)/arms(+22)** — as a men-weighted average (`scaled_force_transfer $DA24` = same dilution math as Hire, capped at the `header` ceiling); `clear_military_stats_if_no_men(src)` zeroes them if the source is emptied; `cap_arms_at_index` separately re-caps the 5-entry unit-type-composition table `$76A9` (the thing Assign edits — distinct from the quality stats). Precondition `effect_war_combat_prep_b` = "you have no soldiers" gate (src.men>0).
- **HEADLINE — the daimyo's CAPITAL is a MOBILE flag.** Move's *"Will you lead them personally"* (`$9757`, offered only when **src IS the capital AND lord not too-weak** — `fief_is_daimyo_capital[src] && !fief_owner_weakness(src)`) does `fief_is_daimyo_capital[src]=0; [dest]=1; province_ai_state[dest]=5`. **The lord physically relocates his seat.** ch.11 line 19 called this merely "a combat modifier" — the real mechanic is moving the capital.
- **Capital representation reconciled (closes a ledger-#1 imprecision).** The seat is **`fief_is_daimyo_capital` = `$6DA2`** (a per-fief 0/1 flag; census-confirmed bijection: exactly one capital per living daimyo). DISTINCT from `province_ai_state` = `$6CF7` (the Grant governance byte: 0=Home,1=Industrial,2=Military,3=Balanced,4=Farming,**5=Direct**,0xFF=unowned; census: AI fiefs all sit at 0=Home, only the player's own fief is 5=Direct). The assassination capital gate **`$A349` keys on `$6DA2`** (mission 4 only → "The daimyo is out." otherwise) — the SAME flag Move writes. So ledger #1's "capital is ai_state==0" conflated the two ninja-path gates: `$9192` (ai_state) and `$A349` (capital flag). **Synthesis consequence: assassination targets a MOVABLE seat — a player can relocate the capital (lead-personally Move from the capital) to dodge; conquest also relocates it (`apply_conquest_outcome`). NEW writer found: driver_move `$9782` is not in the $6DA2 census-comment's writer list (only conquest was).** The capital flag ALSO gives a **+1 defensive multiplier** in `ai_sum_battle_strength $8E5D` (`(capital+2)·men`) — so relocating the seat fortifies the destination too.
- **BONUS — Bribe's success gate is a CHARISMA CONTEST** (`bribe_success_check $8D02`, confirming `effect_bribe $8D4D` = gold→sqrt(gold) peasants defect from target.output → your wealth, ledger #12): success iff `your(loyalty[+12]+daimyo.Charisma[+4]) > target(loyalty + daimyo.Charisma) + rng(10)·skill` **AND** a coin flip. → **closes the "Charisma→bribe" leg the dominance lens had marked PARTIAL/unverified.** Also another `const_two`/skill difficulty-dial site (the rng penalty lands on the briber).
- **BONUS — diplomacy relation matrix** (for the Pact/Marry deep-dives next): `$6193`, a full **54-stride fief×fief matrix** (`relations_matrix_cell_addr $8C35` = `arg1*54+arg2+$6193`). `set_pact_relation $DA4F` writes **70**; `set_marriage_relation $DA7D` writes **90** (marriage > pact) into the canonical (sorted-index) cell. Concrete values for what ch.11 deferred as the "diplomacy subsystem" (which is data, not a code subsystem).

### #18 — The develop SINKS are REGRESSIVE (Chris flagged the under-examined drains) — 2026-06-11
The `pct` in Grow's `loyalty/dams -= pct_op(field, pct)` is **live-computed, not constant**:
`pct = ⌊100·gain/(gain+output)⌋/2`, capped 50. Pass-1's "20%" was a coincidence of one test fief (output≈80).
Characterized via econ_sim (Grow amount=100, skill 2): drain% = **32% @ output 40 → 21% @ 80 → 11% @ 160 →
~1% @ 800**. So the sink **punishes early development hardest and vanishes as a fief matures** (gain shrinks,
output grows). Implications for the synthesis:
- A young fief loses **~25 dams + ~25 loyalty per 100-gold Grow** (catastrophic: most of its dams + revolt-risk
  loyalty); a mature fief loses ~0. → the **Grow↔Dam rebuild loop (ledger #17) is an EARLY-GAME tax, self-
  resolving as output climbs**. At high skill it's doubly brutal (Grow 5× slower *and* drain % is output-based,
  not skill-scaled).
- Same shape = **Build's wealth drain**; **Give/Dam have NO drain** (Give's "widest command" edge).

### #17 — Tax verified + the Grow↔Dam↔skill synthesis interaction — 2026-06-11
- **Tax (verified, wiki accurate):** the command just *sets the rate* (1-100) + an immediate penalty —
  loyalty AND wealth each drain `|Δtax|%` (econ_sim: Δ20 → −20% of each), −1 charisma. The rate's real
  weight is **downstream**: it's the harvest income multiplier (`gold/rice ≈ tax% of the economic base`,
  `fief_tax_rate $6D2D`). RESOLVED (ledger #24): the per-period loyalty `×0.9` decay fires at **HIGH tax**
  (`tax ≥ 90−skill`), every season — the "LOW tax" read was inverted. Overtaxing bleeds 10% loyalty/season.
- **SYNTHESIS — the Grow↔Dam↔skill interaction (Chris):** harvest ∝ output×dams. Marginal rice/gold:
  Grow ∝ `dams·(6−skill)/√output`, Dam ∝ `√output` → **crossover output ≈ (6−skill)·dams** (skill 1 → 5×dams,
  skill 5 → 1:1). Since **Grow drains dams**, at high skill (crossover ≈ 1:1) you're forced into a
  **Grow→rebuild-Dam loop**. A genuine dominance lever for the synthesis chapter. *(TODO: reconcile —
  `dam.html` states the crossover as `output² > ~38·dams`, a different shape than this skill-linear one.)*

### #16 — Develop family deep-dive complete (Grow/Build/Give/Dam) — DONE 2026-06-11
The economic-command sweep. Each re-verified by RUNNING the (now skill-aware) `econ_sim`:
- **Grow/Build/Give** — the `(6−skill)` develop curve confirmed (Grow 76/60/46/30/14, Build 82/66/50/32/16,
  Give 50/40/30/20/10 @ skill 1-5) and the **skill-level dial surfaced** in each wiki (was framed as "≈1, ×5").
- **Dam — SKILL-IMMUNE finding:** its gain is `2·amount/√output`, NO `(6−skill)` term (econ_sim: dams +25 at
  skill 1 and 5). The one development command the difficulty dial doesn't slow → **relatively more valuable at
  high difficulty** (a real dominance lever for the synthesis). Noted in dam.html.
- All animations clean (the batch). Pages regenerated. **Next: Tax** (first non-develop economic command).

### #15 — Animation-clipping fix (run-animation.py) — DONE 2026-06-11
Goal-6 (animations). The renders came out fullscreen (256×240, mostly empty) — **root cause: the crop used
`im.getbbox()`, which keys on non-BLACK pixels, but the backdrop is palette entry 0 (grey for Grow), so
getbbox returned the whole frame → no crop.** Fixed: clip to the **sprite bounding region computed from OAM
positions** (= the bank-14 `draw_sprite_grid` window). Grow: 768×720 → 384×645 (clipped to peasant+meter);
grow.html 62KB → 52KB. Applies to ALL animations.
- **Bank-14 engine grounded** (the 4 helpers): `cutscene_delay $8003`, `draw_sprite_grid $801D` (cols×rows
  grid at base x,y — the clip rect), `run_cutscene $80AD` (script interpreter), `cutscene_table $AF80`
  (5-byte descriptors: SRAM bank + palette/CHR/script ptrs — **the asset-tag source**).
- **Crop refined:** clip to the bbox of actually-DRAWN pixels (not OAM slots — active-but-blank sprites were
  loosening it). grow 768×720 → 198×186 (×3); train 77×62; ninja 37×62; war 148×48. Tight to content.
- **BATCH DONE:** all 18 command anims re-rendered clipped + every page rebuilt, via new reusable
  `tools/batch-render-anims.py` (pulls command→anim_id from the page specs; promotes to `<command>.gif`).
- **The 5 "broken" anims — DIAGNOSED 2026-06-11 (NOT broken).** Ground-truthed `run_cutscene $80AD` + decoded
  both streams (the command stream always lives in **bank 14**, read directly from the mapped window; data is in
  the descriptor's bank 12/13/14). Command set = ASCII letters: `V`=pos+draw+delay (4 args), `D`=draw+delay (2),
  `L`=setpos, `X`=moveX, `C`=delay+CLEAR (0 args), `R/E`=loop, `S`=sound, `0x00`=terminator(→default→`return`).
  - **grow (works):** leads with `R 3 [V D D S D] E` — a loop over *varying* grid indices (0→1→2) = animation.
  - **build (flat):** `S V(grid0) C 0x00` — draw one scene, clear, **terminate**. Bytecode-confirmed: `C` takes no
    arg so the `0x00` ends it. So the bank-14 anims are a **different authoring style** (single-scene-then-clear),
    not broken. Frame 1 = the full scene (build = lumber/scaffolding), frame 2 = the clear.
  - **FIX LANDED 2026-06-11:** `run-animation.py` now drops trailing clear/blank frames (trim from the end while
    sprite-count < 30% of peak). build/hire/dam/bribe/rest → 1 clean scene frame; looped anims shed their trailing
    clear (grow 17→16, train 21→20). All 18 re-batched + pages rebuilt. **IN-GAME CONFIRMED 2026-06-11 (Chris):
    build shows the still scene + plays music — exactly the single-draw + `S` sound + terminate diagnosis.**
  - **STILL TODO (asset thread):** tag each anim's CHR/palette from the descriptor `data_src`; the `S` command
    marks sound (`call_bank10`).

### #14 — Asset reorg: flat dumping ground → structured `assets/` — DONE 2026-06-11
Goal-3 (assets) infrastructure. `atlas/` (180 flat files mixing 5+ asset kinds) + `commands/assets/`
(duplicated the command GIFs; same anims existed 3× — atlas numeric + commands-named + base64-in-HTML).
- **New `assets/` taxonomy** + **`assets/README.md` registry** (predetermined structure + anti-dup rules):
  `animations/`(+`frames/`), `maps/{fiefs,strategic}/`, `portraits/`, `screens/`, `rom/`. ~181 files migrated.
- **Dedup**: command anims canonical = `animations/<command>.gif` (byte-identical numeric `atlas/anim-N.gif`
  removed, md5-verified). `atlas/` + `commands/assets/` retired.
- **Repointed 10 render tools + `build-command-page.py`** (syntax-checked); fixed broken `commands/map.html`
  image links + CONTEXT/appendix paths. **Pipeline re-verified** (grow.html regen through the new path). 0 stale refs.

### #13 — Command Deep-Dive opened + econ_sim fixed/verified — 2026-06-11
Chris expanded the command work into a 6-goal deep-dive over all 21 commands (formulas/re-investigate/
assets/code-coverage/wikis/animations; "sprawl is good"). The linear chapter sweep pauses at ch.11.
- **Fixed a stale testing asset:** `econ_sim.py`'s develop family (`grow`/`build`/`give_peasants`) was
  hardcoded at `×5` = skill-1, predating the 2026-06-02 skill discovery. Made it skill-aware
  (`SKILL`/`_dev_mult()=(6−SKILL)`, 4 sites).
- **Re-verified by RUNNING it:** Grow gain at output=80/amount=100 = **76/60/46/30/14 for skill 1-5**,
  matching the ROM-confirmed curve exactly. The higher-fidelity "test the formula" approach, demonstrated.

### #12 — Chapter 10 fact-check (Command Families) — DONE 2026-06-11
The √-develop-template insight (Grow/Build/Dam share one parameterized command) is real, but session 10
over-fit two commands and missed the skill dial. Fixed against the verified `commands/` pages + appendix:
- **Bribe (idx 14, `effect_bribe $8D4D`)** — NOT a develop-√ command; it's gold-for-spy **peasant defection**.
- **Assign (idx 15, `effect_assign $AC11`)** — the **arms-allocation editor**, not "assign a retainer / men-store".
- **Skill dial** — same `(6−skill)` correction as ch.9, universal to the develop family.
- **`$879F`/`$804C`** = generic province-target-select helpers (War/Bribe/Pact/View/Ninja), not a "diplomacy subsystem".
- **Method note:** the mechanics chapters have *semantic* errors (not just naming) — reconcile against the
  verified `commands/*.md` pages + `appendix-formulas.md`, and TEST (econ_sim/emulator) rather than trust a
  session's "confident characterization." (Chris's higher-fidelity steer for chs.10+.)

### #11 — Chapter 9 fact-check (Command System / Grow) — DONE 2026-06-11
First game-logic chapter. The calling convention, province idiom, √-returns find, and §5d field
reconciliation all **hold** — but it MISSED the headline mechanic (Chris predicted it):
- **`const_two $6D63` = the SKILL LEVEL / difficulty knob (1-5, default 2)**, not a constant "2". Chosen at
  new-game. The chapter read it as a literal constant.
- **Complete Grow formula:** `output gain = 2·⌊amount·(6−skill)/√(output+amount)⌋` (emulator-verified). The
  `(6−skill)` multiplier was the missing piece — and the **"×5 mystery"** solved (skill 1 → ×5 … skill 5 → ×1,
  a 5.4× economic-speed swing; higher skill = harder).
- **`const_two` is a pervasive anti-player DIFFICULTY DIAL** (a major hidden global mechanic): scales the 5
  develop commands, AI-only stat boosts, uprising magnitude `(skill+1)·10`, and combat casualties `rng(6−skill)`.
  → a top candidate for the synthesis (the engine's "why it's hard" lever, invisible in the UI).
- Drain pct is live-computed (`⌊100·gain/(gain+output)⌋/2`, flat-50 ceiling), not "flat 100". Opcode §7 → Appendix C.

### #10 — Chapter 8 fact-check (VM Instruction Set) — DONE 2026-06-11
Solid session-8 chapter — the ALU decode + compare-then-branch idiom + the **9999-cap → economy-location**
find all **hold**. Two real opcode errors fixed (the ch.6 length-bug family) + name reconciliation:
- **$30-$3F = `PUSH_quick`** (push a frame local to the stack), NOT "store regB to frame" — the quick grid
  is LOADL/LOADR/STORE/PUSH, not loadA/loadB/storeA/storeB.
- **$D8 = `JUMPF_abs`** — a 2-byte **absolute** branch target, not the relative "branch_z +sbyte" shown (the
  relative branches are $E3-$E8; the clamp example's "+89" was that mis-render).
- `regA/regB` = canonical `regL/regR`; descriptive mnemonics → Appendix C. Its own $8A/$8C word-load fix is right.

### #9 — Chapter 7 fact-check (SRAM Save Layer) — DONE 2026-06-11 (the queued body rewrite)
The messiest chapter: a 2026-05-14 erratum sat on top of an un-rewritten body full of the exact "old junk"
Chris flagged. Did the rewrite the chapter itself said was "queued":
- **Province table:** `$6000/$601A` + "BE in SRAM" + `$60B6` example → all wrong (mislabeled-offset reads).
  Corrected to **`province_table_live $7001`, 17×26, little-endian**; **gold IS at +0** (refuting "gold stored
  separately"); no "footer" (last field = `header` +24).
- **Arrays-first map** (Chris's unlock): documented the SRAM as parallel index-keyed arrays with grounded
  bases — `fief_history_table $6003`, `fief_tax_rate $6D2D`, `fief_to_daimyo_map $6E15` (the explicit owner
  array the body said didn't exist), `daimyo_table_17 $752F`, `daimyo_name_table $77A8`.
- **Daimyo `+6`** = original-vs-generated portrait flag (not "dead").
- **Cleanup DONE:** retired the toml's dead `province_table_OLD $601A` label (was kept only to flag this
  chapter) — regen-clean (empty C diff, unreferenced). "The toml maps live code, not dead code" (Chris).

### #8 — Chapter 6 fact-check (VM Disassembler) + NEW Appendix C — DONE 2026-06-11
Session-6 chapter: the disassembler tool is real (rebuilt pass-1 = `na1dream.vm_disasm`), but its opcode
*reference* was a partial, partly-wrong first pass. **Spawned a new artifact** (Chris's call):
- **NEW: `appendix-vm-opcodes.md`** — the canonical 256-opcode reference, **generated** by
  `tools/gen-opcode-appendix.py` from `vm-opcodes-v2.toml` (pops/pushes/semantics) + `nobunaga_vm.OPCODE_INFO`
  (execution-validated mnemonic + operand length). 193 opcodes verified; 2 illegal ($80,$CE). Registered as
  README Appendix C; chs.6 & 8 cite it. Regenerate, don't hand-edit.
- **CORRECTED:** the old operand *lengths* for ~10 opcodes ($84/$86/$88 = `*_far` = 2 bytes, not 4; +$A0-$A3/$AA/$AF/$DE/$DF).
- **REFUTED:** the "37 trigger_syscall BRK opcodes" — they're the illegal/undefined-opcode **trap**, not a syscall
  path; only `CALL_abs`/`CALL_abs_imm1`→$F226 call out (reconciles with ch.4 "real BRK unused").

### #7 — Chapter 5 fact-check (Bytecode VM) — DONE 2026-06-11
VM-discovery chapter (session 5) — **architecturally correct** (it's the whole engine), needed the renames Chris predicted.
- **RENAMED** the pre-grounding ZP pointers: `ptr0→scratch_ptr` ($00/01), `ptr1→vm_sp` ($02/03),
  `ptr2→vm_fp` ($04/05), `ptr3→vm_ip` ($06/07). Added a name-map banner; asm blocks keep old names + map.
- **REFINED:** the chapter called `ptr1` "the VM frame pointer" — grounded = `vm_sp` (operand-stack
  pointer; frame = a slice of the stack). Surfaced the piece it **missed**: `vm_fp` ($04/05) = the separate
  frame-base for local/arg access (`vm_fp+offset` → decompiler `local0..N`/`arg1..N`).
- Sub names already matched grounded (`vm_entry $E823`, `vm_dispatch $E867`, `vm_call_native $EB57`,
  `vm_opcode_lo/hi_table`). host-call opcodes = `vm_op_E9_host_call`/`_AC_` (mnemonics `CALL_abs_imm1`/`CALL_abs`).

### #6 — Chapter 4 fact-check (Syscall API) — DONE 2026-06-11 (VERIFIED, holds)
The most-grounded early chapter (pass-1 updated it). No corrections needed:
- All 23 catalog entries match the grounded `[prg.bank15]` labels; `$F226` `PHP+JMP($FFFE)` mechanism correct;
  rows 12/20 carry hand-decoded arg-maps.
- It was effectively the **oracle** for the chs.1-3 errata — its "Errata to chapters 1-3" table is exactly
  the set I applied inline this session; noted as now-fixed-at-source.
- Confirmed cross-link: `syscall_rng_next $C1C3` runs a 48-bit transform over wall-clock state `$0083-$0088`
  → game-time + RNG pause together under `skip_wallclock` (ties chs.1/2/4 into one story).

### #5 — Chapter 3 fact-check (NMI pipeline) — DONE 2026-06-11
First runtime-correlated chapter — **largely holds** (NMI handler, PPU shadow API, palette pipeline,
controller poll, two-pass music driver all correct; it's where the `$0734`=audio-voices fix originated).
- **REFUTED:** the "4-byte song header at `$0730-$0733`" — that region is the tail of the 5×3-byte
  **per-voice config array** (`$0725-$0733` = v0..v4_config, each tempo_div/song_ptr_lo/song_ptr_hi,
  written by `audio_load_voice $C3AD`). The trace snapshot misaligned v3/v4 config as a header.
- **RESOLVED its open-for-ch4 list:** `$90-$AF`=`palette_alt`, `$1C-$1F`=`ppu_queue_a/b`,
  `$C757`=`reset_ppu_init`; the "dispatcher is a syscall surface, not a scheduler" inference confirmed.
- Grounded sub names: `music_trigger_pass $C7AC`, `music_sequencer_pass $C817`, `p1/p2_buttons $6E/$6F`.

### #4 — Chapter 2 fact-check (Zero-page map) — DONE 2026-06-11
Static-only session-1 map, predates the VM decode.
- **HEADLINE FILL:** `$02-$07` = the VM's core registers (`vm_sp $02/03`, `vm_fp $04/05`, `vm_ip $06/07`) —
  the busiest RAM in the ROM is the interpreter register file, not "generic subroutine pointers." Ties ch.2 → ch.5.
- **REFUTED:** `$90-$AF` "attribute table buffer" guess — it's `palette_alt` (the fade/swap target paired
  with `palette_shadow $0700-$071F`). Resolves the chapter's main runtime-open question.
- **CONFIRMED:** `$1C-$1F → $0020/$0030` PPU upload queues; the two byte-meaning-by-context findings
  (`$68/$69`, `$83-$86`) — the session-1 analysis method was sound.
- **GROUNDED:** `$74 palette_dirty`, `$80 skip_vblank_wait`, `$7A music_ptr`, `$71/$72 ppu*_shadow`.
- Small ch.1 residual fixed: NMI `$C54F` is `nmi_off` (re-entry guard), not "deferred PPU updates."

### #3 — Chapter 1 fact-check (Boot/dispatch) — DONE 2026-06-11
First chapter of the by-chapter sweep. Session-1 chapter, written before the kernel was grounded.
- **REFUTED:** the "BRK dispatcher" framing — game/VM code calls `jsr syscall_dispatch ($F226)`, which
  fakes a BRK via `PHP + JMP ($FFFE)`; the IRQ handler ($C139) dispatches on the B flag. The "1-byte BRK
  saves bytes" rationale is backwards (the trampoline is larger). Chapter retitled "…Syscall Dispatcher".
- **REFUTED:** "5×9-byte records at $0734 = 5 daimyo slots" — it is the **music voice-state array** (5
  voices × 9 bytes, `music_driver` + `syscall_audio_load_voice`). A clean-but-wrong guess.
- **FILLED:** the 23-entry dispatch table now carries grounded names (19 kernel syscalls + 4 RTS no-ops).
- **CONFIRMED:** the bytecode-VM hypothesis (`$8000 bank0_entry → $A778` = VM); the two wall-clocks
  (`clock_a/b $0083-86`, gated by `skip_wallclock $0089`); the NMI gate flags + `nmi_busy` semaphore.
- Synced README chapter-map title. No code/label changes needed (chapter-only).

### #2 — The 4 sabotage missions + ninja economics — CONFIRMED 2026-06-11 (C + bytecode `$A255`/`$A2D2`)
The other four ninja missions and the answer to "is it economical to sabotage?". Fixed a real error in
`commands/ninja.md` (page now corrected + filled).
- **Drain formula** `hire_stat_drain_rng $A255`: `drain = (rng_mod(max(1, ⌊field × √(unit_count) ÷ 100⌋))
  + 1) × 5`, clamped to the field. `arg1=field`, `arg2=unit_count` (bytecode `$A25B`/`$A261`).
- **WIKI ERROR FIXED:** the page had the √ over `your_skill+30` — wrong. It's `√(unit_count)`; the `+30`
  is the separate **Luck** attempt-gate (record +3 = Luck, not "skill"). Two mechanics had been fused.
- **Economics = denial with √-diminishing returns.** Cost ∝ `unit_count` (linear,
  `math32_muladddiv(hire_gold_rate, units)`); drain ∝ `√unit_count` (and ∝ field magnitude). Doubling
  ninjas doubles cost for ~1.41× drain → small batches are most gold-efficient. You gain nothing
  material — it's pre-war softening: Uprising(loyalty+wealth), Revolt(**morale**→desertion), Dams(dams+
  **rice**→starvation feeds the combat day-loop), Arson(town). Best vs already-high fields, in small doses.
- **Resolved two open Qs on the page:** the assassination "`$6DA2` present" gate = the **capital**; and
  "Tokugawa's mystery health loss" = the assassination **counterattack** hitting the attacker's own daimyo.

### #1 — The Ninja / Assassination keystone — CONFIRMED 2026-06-11 (C + bytecode `$918D`/`$A2D2`)
`effect_ninja_sabotage $A2D2` → `ninja_mission_resolve_vs_defender $918D`. Five missions sharing one
cost and one gate: `1 Uprising / 2 Revolt / 3 Dams / 4 Assassinate / 5 Arson`. Corrects the scout
read on every load-bearing point:

- **Assassination requires the target be the daimyo's CAPITAL** (`$A349`): non-capital → "The daimyo
  is out." return. The capital is `ai_state==0` (directly-run), which is *why* the `$9192` gate admits
  it — the scout's "player-only" read was a misread; **enemy AI daimyo ARE assassinable at their seat.**
- **Outer attempt-gate, ALL 5 missions (`$A36C`): `target.Luck < attacker.Luck + 30`.** The +30 is the
  attacker's edge — high attacker Luck nearly always passes; the target needs Luck ≥ attacker+30 to block.
- **Resolution contest = `attacker(Charisma+IQ) ≥ target(Charisma+IQ)`** (`$91BF–$91D2`, bytecode-
  confirmed). Distinct from the Luck attempt-gate. ("Cha+IQ seemed odd but is right.")
- **Counterattack** (`$91D5`): a defender whose noisy Charisma beats the attacker's repels — attacker's
  own Charisma −1, the kill is blocked that turn, and the health damage is **halved** (divisor 1+counter).
- ~~**Kill = ATTRITION, not one-shot**~~ **Overturned by #55 (cartridge-checked): any landed, un-countered hit kills; `$9293` is `230 > health` → kill.** Original read (`$9264–$92B5`): on success, deduct `rng(1 .. health/(1+counter))`
  from target `health (+1)`; the daimyo **dies when health reaches 0** (avg ~2 un-countered hits). At a
  capital, death → `find_fiefs_of_owner` neutralizes EVERY fief the daimyo owns (faction collapse). The
  `230 >` constant at `$9290` is vestigial (health ≤115).
- **Garrison does NOT protect** (`$9213`, field = **men**, record +16): `if men ≤ rng(1-10)` an extra
  defensive roll runs (using target **Luck**/10 & /100 — the C's `local7` mislabeled IQ; bytecode `+3`=
  Luck); otherwise (men > ~5) it jumps **straight to the success path**. A defended capital gets *no*
  defensive roll. Counterintuitive; flagged for an emulator sanity-check. **#55:** the empty-fief roll never blocks either (it needs `rng(Luck/100) ≠ 0`, Luck ≥ 200), so the ninja count never matters.
- **Cost paid win or lose** (`math32_muladddiv(hire_gold_rate, unit_count)`, `$A452`/`$A2CB`).

**Synthesis takeaway:** the dominant pick is **high-Luck AND high-Charisma** (Luck gates the attempt +
defends the empty-fief roll; Cha+IQ wins the resolution + counterattack). No guard stat exists — the
only defense is the target's own probabilistic Luck/Cha/IQ. Cheap + repeatable + removes a whole
faction = the engine half of the README thesis, now grounded.

**RNG surface of the kill path (the TAS exploit, measurable) — enumerated from the `$918D` bytecode:**
7 `rng_mod` draws between attempt and kill. **#55:** only the two counter draws matter; a landed hit is already a one-shot kill, with no RNG to force.

| # | draw | addr | what the TAS forces |
|---|------|------|---------------------|
| 1-2 | counterattack `rng_mod(20)`×2 | `$91DB`,`$91EB` | NO counterattack (kill not blocked/halved) |
| 3 | men-check `rng_mod(10)+1` | `$9216` | route the men branch favorably |
| 4 | charisma factor `rng_mod(Cha)+50` (cap 100) | `$9226` | pass the kill sub-roll |
| 5-6 | kill-roll `rng_mod(Luck/10)`, `rng_mod(Luck/100)` | `$923B`,`$9257` | pass both gates |
| 7 | health deduction `rng_mod(health/(1+counter))+1` | `$926C` | MAX it → deduct = full health → **instant kill** |

Plus the **character roll is RNG** (`prompt_roll_stat_value $85FC` = `rng_mod(50)+60`, 60-109) → the TAS
rolls L/Ch/IQ ≈ max at creation; targeting *weaker* daimyo means their low Cha+IQ always loses the
resolution contest. The exploit is a chain of gamed `rng_mod` calls. *UNVERIFIED as a runnable exploit —
next step is to drive `$918D` from the ROM with a fixed RNG stream and demonstrate health→0 in one mission.* **Done in #55:** health → 0 in one mission, 30/30 against Saito.

**Decompiler defect found (logged tech-debt §1.6):** the C renders `case 4` (assassinate) falling
through into `case 5` (arson); bytecode `$A50D` is `JUMP $A41D` (shared tail) — a switch emit mis-render.

---

## Meta-game artifact: what each daimyo stat affects (accumulating — CONFIRMED only)
The player-facing "what to look for when rolling a character / facing the AI" reference. Add a row only
when bytecode-confirmed; the scout pass proposed more (Drive→combat, Charisma→bribe/harvest, Luck+IQ→
train) but those are PROBABLE until verified.

| stat (offset) | confirmed effects | source |
|---|---|---|
| Health (+1) | the daimyo's **life pool**: 0 = death. A landed assassination sets it to 0 at once; a counter costs the *attacker* rng(health/2)+1 | #1, #55 |
| Luck (+3) | ninja **attempt-gate** (`target.Luck < attacker.Luck+30`, all 5 missions); empty-fief assassination kill-roll defense (`rng(Luck/10)`,`rng(Luck/100)`); **−1 on Marry refusal**; **View spying** (`rng(Luck)+IQ` contest) | #1, #2, #20, #21 |
| Charisma (+4) | assassination **resolution** (Cha+IQ contest); **counterattack** duel; kill sub-roll factor (`rng(Cha)+50`); **bribe success** (`your(loy+Cha) > target(loy+Cha)+rng·skill`); **−1 on Marry refusal** | #1, #19, #20 |
| IQ (+5) | assassination **resolution** (Cha+IQ contest); **View spying** (`rng(Luck)+IQ` contest vs target) | #1, #21 |
| Drive (+2) | the **diplomacy-attempt currency** (Pact/Marry cost −1, −2 on refusal); **the AI's AGGRESSION dial** — `Drive<50` respects relations (won't attack liked fiefs), `Drive≥50` ignores them; gates attacking the monk fief; compared daimyo-vs-daimyo in combat (`$8EB8`) | #20, #26 |
| Age (+0) | — *(aging/event interactions — TO VERIFY)* | — |

## Pass-2 sweep — BY CHAPTER, in order (the method, Chris 2026-06-11)

Walk the 20 mechanics chapters `01`→`20` in order; fact-check + fill each against the grounded C; fold
wiki / command-page / stat-table / appendix findings in as they surface. Linear doc coverage — nothing missed.

**Per-chapter procedure** (one chapter at a time):
1. **Read the chapter**; list its claims, formulas, and cited sub-names as **suspects**.
2. **Verify each against the grounded C (primary)** → bytecode `na1dream.vm_disasm` (backup, when the C
   reads oddly) → emulator (`value-oracle.py`/`econ_sim.py`, for numbers). Confirm / amend / **refute**.
3. **Correct + fill** the chapter (deepen where it only scratched). Tag claims `[LEVEL STATUS DATE]`.
4. **Fold in downstream**, editing the SOURCE not the artifact:
   - command/wiki pages (`commands/*.html`) → edit the **`tools/build-command-page.py` spec + regenerate**
     (`py -3 build-command-page.py build <cmd>`); the `.md` companions are hand-edited.
   - `appendix-formulas.md` (hand-edited) where a formula drifts.
   - **stat-effect table** above — add any newly-confirmed daimyo-stat edge.
   - `mesen-labels.toml` (+ regen) for any slot/label corrected in passing (label-as-you-go).
5. **Ledger** the findings here + mark the chapter row in the tracker.

## Coverage tracker (chapters 1-20)
Status: `todo` / `WIP` / `done` (= every claim verified, corrections applied). Prior errata noted.

| ch | title | status | notes |
|----|-------|--------|-------|
| 01 | Boot, vectors, Syscall dispatcher | **done** | 2026-06-11 — BRK framing refuted; 23-table named; $0734 daimyo-guess refuted (music voices); VM hypothesis confirmed (ledger #3) |
| 02 | Zero-page memory map | **done** | 2026-06-11 — $02-$07 grounded as VM regs (vm_sp/fp/ip); $90-$AF=palette_alt (not attr table); $74/$80/$7A/$1C-$1F grounded; 2 byte-context findings confirmed (ledger #4) |
| 03 | NMI/VBlank pipeline | **done** | 2026-06-11 — runtime-verified chapter, mostly holds; refuted the $0730 "song header" (= per-voice config array); resolved its open-for-ch4 items (ledger #5) |
| 04 | Syscall API (23 entries) | **done** | 2026-06-11 — VERIFIED, holds (pass-1 grounded it); all 23 match labels; was the oracle for chs.1-3 errata (ledger #6) |
| 05 | Bytecode VM | **done** | 2026-06-11 — model correct; renamed ptr0-3 → scratch_ptr/vm_sp/vm_fp/vm_ip; surfaced vm_fp ($04/05) the chapter missed (ledger #7) |
| 06 | VM disassembler | **done** | 2026-06-11 — tool real (na1dream.vm_disasm); opcode table superseded → **new Appendix C** (generated); wrong-lengths + trigger_syscall refutation (ledger #8) |
| 07 | SRAM save layer | **done** | 2026-06-11 — did the queued body rewrite: $6000/$601A/BE junk → $7001/LE; gold@+0; daimyo +6 = generated-flag; fief_to_daimyo_map owner array; array-base map (ledger #9); retired dead `province_table_OLD $601A` label (regen-clean) |
| 08 | VM instruction set | **done** | 2026-06-11 — 9999-cap/ALU/control-flow hold; fixed $30-$3F (PUSH not store-regB) + $D8 (JUMPF_abs, absolute not relative); names→Appendix C (ledger #10) |
| 09 | Command system & Grow | **done** | 2026-06-11 — Grow/idiom/convention hold; added the MISSING skill-level dial (`const_two`=difficulty 1-5; gain ×(6−skill), 5.4× swing); ch.7 reconciliation closed (ledger #11) |
| 10 | Command families | **done** | 2026-06-11 — develop-template real, but fixed 2 misclassifications (Bribe=peasant-defection not √-grow; Assign=arms-editor not retainer) + skill dial + the "target-select≠diplomacy-subsystem" over-read (ledger #12) |
| 11 | Strategic engine (21 commands) | **done** | 2026-06-12 — ALL 20 non-combat commands walked through the 6-goal checklist (Move/diplomacy/atoms/Grant/Other/Trade); only War deferred to the combat chapters (ledger #19-#23) |
| 12 | Daimyo AI | **done** | 2026-06-12 — full top-to-bottom AI-turn walk (order/probabilities/Drive-only stat influence) + the decompiled model + AI-exploitability synthesis; old pre-decompiler body superseded (ledger #24, #26) |
| 13 | Turn loop & harvest | **done** | 2026-06-12 — grounded `vm_bootstrap` master loop + the seasonal task rotation (S0 age/S1 highwater/S2 harvest/S3 relations-decay); closed the "top-level loop hides" + harvest-misID open items (ledger #24) |
| 14 | Combat overview | todo | erratum 2026-06-01 |
| 15 | Tactical map | todo | |
| 16 | Render pipeline | todo | errata 2026-05-20 |
| 17 | Damage formula | todo | Drive + combat stat-weights verify here |
| 18 | Window updates | todo | pass-1 added UI-primitive section |
| 19 | Bank 15 layered map | todo | written fresh in grounding pass |
| 20 | Strategic map render | todo | written fresh in grounding pass |

## Command Deep-Dive — ACTIVE workstream (Chris, 2026-06-11)
The linear sweep **pauses at ch.11**; chs.9-10 opened the commands, and now we run the ch.8→9 method
(test the code → derive/verify the formula) across **all 21 lord commands**. The deep-dive feeds ch.11 +
the appendix + the wikis. **Sprawl is GOOD here — this is exploration.** Per command, six goals:
1. **Formula correct + in `appendix-formulas.md`** — spot-verify on emulator/`econ_sim`; flush out gaps.
2. **Re-investigate** the handler for missed mechanics.
3. **Assets** — label the data/graphics it touches; look for a generalizable approach.
4. **Full code coverage** of the command bank (bank 1).
5. **Wiki up to date** — `commands/*.html` (fix the `build-command-page.py` spec + regen, like Ninja).
6. **Animations** (bonus) — fix fullscreen-vs-clipped-region framing; repair broken ones; maybe add sound.

**Testing assets must be faithful too:** `econ_sim.py` was hardcoded at skill-1 (`×5`) — fixed 2026-06-11
to be skill-aware (`SKILL` / `(6−SKILL)`); now reproduces the ROM curve (Grow gain 76/60/46/30/14 @ skill 1-5).

**Worklist** (21 lord commands; ✓ = formula already in appendix). Fill status as we go:
`Move · War · Tax · Send✓ · Dam✓ · Pact · Grow✓ · Marry · Trade · Hire✓ · Train✓ · View · Build✓ · Give✓ ·
Bribe(emu✓) · Assign · Rest · Map · Grant · Other · Pass`   (+ **Hire▸Ninja done**, ledger #1/#2)

**Develop family deep-dive — COMPLETE 2026-06-11** (ledger #16): **Grow / Build / Give** all econ_sim-verified
+ skill-dial surfaced in their wikis (curves 76.., 82.., 50.. across skill 1-5). **Dam = SKILL-IMMUNE** —
its gain is `2·amount/√output` with NO `(6−skill)` term (econ_sim: dams +25 at skill 1 *and* 5), so it's the
one develop command the difficulty dial doesn't slow → relatively stronger at high skill (a dominance lever).
**Tax ✓** (ledger #17: sets the rate + `|Δtax|%` loy/wlt drain + −1 cha; the rate = the harvest income
multiplier). **Economic core (Grow/Build/Give/Dam/Tax) DONE.** NEXT: the non-economic commands (War/Pact/
Marry/Trade/View/Move/Send/…) + the Grow↔Dam crossover reconciliation (ledger #17 TODO).

**Grow (the pattern command):** goal 1 formula ✓ (econ_sim re-verified the skill curve); goal 5
wiki ✓ (skill dial surfaced in grow.html); goal 6 animation rendered (id 9, peasant+output-meter, renders
clean) — needs the **clipping fix** (clip render to the game's animation window, not full 256×240 / sprite-bbox;
a `run-animation.py` change, applies to ALL command animations). Goals 2/3/4 (re-investigate/assets/coverage) light — ch.9 traced it.
**Animation-clip is a shared sub-task** for the whole command set, not Grow-specific.

**Side tasks (do when convenient, not blocking):** census the §1.6 switch mis-render; emulator-certify
entry #1's surprises if a number is ever disputed.

**Emerging artifacts / frontier ideas:**
- **Engine-architecture synthesis writeup** (Chris, video-worthy): the chs.1-8 story — native bank-15 kernel
  + custom Sea-16 bytecode VM (ISA/syscalls/save) — *plus* the decompiler/DREAM journey (its own arc, not yet
  a chapter). A candidate standalone narrative once the sweep finishes.
- **Global difficulty dial** `const_two`/skill-level (ledger #11): a pervasive hidden anti-player mechanic;
  belongs in the synthesis as a top-level "why the game is hard" lever (distinct from the daimyo-stat table).
