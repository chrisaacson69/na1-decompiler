# scarelab: the labs behind the scare (ledger #161)

The rule itself is `na1sim/scare.py`; these are the experiments that built it. The code is tracked here; the races and
saved boards are not (`traces/scare/`, gitignored). Every script reads and writes the **current folder**, so run them there:

```
cd traces/scare
py -3.14 ../../tools/na1sim/scarelab/cmp.py 3 m3.jsonl x3.jsonl
```

| Script | What it does | Reads -> writes |
|---|---|---|
| `scdiag` | `dicerace` with every Assign and strike logged on the row (`sc_log`) | -> race `.jsonl` |
| `cmp` | wins, invasions and strikes by arm, paired differences | races |
| `follow` | outcomes by the first scare (won / lost / none) against the preset | races, `fs3`/`fs4.jsonl` |
| `sites`, `tune` | save the first-strike boards; refight them under the rule's settings | `p3`/`p4.jsonl` -> `sites.pkl` -> json |
| `exact`, `exact_an` | the scatter and flee limits, refought at them (`--min`: at the least that scares) | `sites.pkl` -> `exact.json` |
| `splitlab`, `lab_an` | our split refought; the enemy splits seen | `p3`/`p4.jsonl` -> `lab`/`census.jsonl` |
| `stall`, `stall_an`, `stall_an2` | what blocks a won skill-4 scare from growing | `x4.jsonl` -> `stall2.jsonl` |
| `expo` | who can take home in the strike's own season, and whether they did | `x4.jsonl` -> `expo.json` |
| `hold`, `hold_an` | boards after a won scare, resumed with different follow-ups | `x4.jsonl` -> `post.pkl` -> jsonl |
| `wait`, `wait_an` | strike now against waiting until home is safe | `x3`/`x4.jsonl` -> `w3`/`w4.pkl` -> jsonl |
| `many`, `many_log` | the scare from any number of fiefs, on resumed boards (read with `hold_an`) | `post.pkl` -> jsonl |
| `opening` | the first gate that stops the scare on each one-fief home turn to 1564 | plays its own games |
| `video_attacks` | the runner's attacks and defences from a `video_read` log | `full.log.txt` -> json |
| `video_exits` | whether each lord attacked had a neighbour to flee to | `full.log.txt`, `atk.json` |
| `odds`, `odds_big` | the odds of a scare by route length on saved boards; the same with 2x and 3x the men | plays -> `odds.pkl` -> jsonl |
| `option`, `option_an` | each offered scare taken or passed from the same board, by skill and fiefs held | plays -> `opt*.pkl` -> jsonl |
| `funnel` | which condition stops the scare and how often, by skill and fiefs held; both force sizes against his real split (`scare_map`) | plays -> `.jsonl`; `--report` |
| `mirr_an` | the MIRR scare race: strikes, survival and version against version (runs: `traces/scare/mirr_*.sh`) | `scdiag` races |
| `evdata`, `evfit` | training games, and the fit of a position's worth for `scare_ev` | plays -> `.pkl` -> `scare_worth.json` |
| `ev_an`, `ev_trade` | the EV player against passing on shared boards; how often it sends the whole army | `option` runs; `option save` |
| `waste`, `waste_an` | the turns that do nothing, by fiefs held and steps from the front (#162) | `hr3`/`hr4.jsonl` -> `waste.pkl` |
| `idle_conf` | `reaction.IDLE_HIRE` on fresh seeds, the changed games only (#162) | -> `ic3`/`ic4.jsonl` |
| `late_block`, `late_block_an` | why an empire of nine fiefs or more does not attack (#162) | `ic3`/`ic4.jsonl` -> `block9.pkl` |
| `gift_survey` | what a gift, the best gift and a conquest return, by our share of the board (#162) | plays -> `.pkl` |
| `real_survey` | what gifts and attacks pay under each term of the tightened MIRR, on the same boards (#163) | plays -> `.pkl` |
| `men_worth`, `men_worth_an` | 30% more men, their price in gold, or that gold as a gift, from the same boards (#164) | plays -> `mw.pkl` -> `mw.jsonl` |
| `gold_trace`, `gold_an` | where that gold goes, turn by turn, and what the header cap takes (#165) | `mw.pkl` -> `gt.jsonl` |
| `gold_where` | gold lost to the Fall cap by distance from the front, and which turn let it go (#166) | `mw.pkl` -> `gw.jsonl` |
| `idle_men`, `assign_an` | which wall holds each fief's men in a war season, and the Assign turns of ready attackers (#167) | boards `.pkl` -> `im.jsonl` |
| `mix_lab` | the preset's real attacks, each fought with every army mix; the source of `expand.MIX_WIN` (#168) | plays -> `mx.pkl` -> `mx.jsonl` |
| `retake` | when an AI takes one of our fiefs, how soon it is ours again, and the men beside it (#169) | preset games -> jsonl |
| `video_tactics` | the runner's cavalry turn by turn against our attack rule on the same board (#170) | `battles.jsonl` |
| `scare_men` | men hired against men joined by scares, and the scares passed up (#171) | whole games |
| `bait_lab` | a border fief emptied into its neighbour, to be scared back (#171) | `men_worth save` boards |
| `scare_calib` | planned odds of every real scare against how it ended (#171) | whole games |
| `bold` | scares and other attacks made, won and paid for, arm against arm (#172) | `scdiag` rows |
| `slip_lab` | our real attacks with `strike.SLIP` / `WEAK`, at any share of the men (#170) | `mx.pkl` -> jsonl |
| `clock_lab` | saves our real defences; tests waiting out a lone lord (#170) | preset games -> `cl.pkl` -> jsonl |
| `defend_lab` | those defences with the runner's mix, cavalry and walking commander (#170) | `cl.pkl` -> jsonl |
| `late_race` | races a rule that acts only from a share of the board on, replaying only the games it can change (#162) | plays -> race `.jsonl` |
| `odds_an` | wins of any arm against a base on shared boards | races |

- **Replays pin `scare.MAX_FIEFS = 1`**, the rule the replayed games were raced under. A strike entry in `sc_log` is
  (year, season, from, target, men, fiefs held, won); files from before 2026-12-21 evening lack *fiefs held*.
- `p3`/`p4.jsonl` were raced under the first rule (0.85 x his garrison, commit `38814ae`). `sites` and `splitlab` replay them, so
  regenerating `sites.pkl` or `lab.jsonl` exactly needs that commit.
- **The preset's scare changed on 2026-12-22** from the one-step rule to the MIRR rule. Labs written for the one-step rule call
  `scare.one_step()` at import. To race or replay that rule in `scdiag`/`dicerace`, pass `@scare.MIRR=0 @scare.LONE=0 @scare.ODDS=0
  @scare.BLIND=0 @scare.SELL=0 @scare.FROM_SKILL=3`; an arm with fewer of them mixes the two rules.
- `expand.ENDGAME` (#162) is on by default since 2026-12-22, after every race file here but `eg`, `eh` and `el`: replaying older rows
  needs `@expand.ENDGAME=0`.
- `expand.SCARE` is on by default since 2026-12-21. To replay an older arm that raced without it (`AG`, `FS`), pass
  `@expand.SCARE=0`; `early/` was written while it was off.
- `early/` is the first day's work, before the rule was a module: the flee and route labs, `fleefork` and `fsrace` (the ledger's
  "free Assign" rows; `FS_STEPS=1 ... fsrace.py` still reproduces `f1_3.jsonl`), `guard` (now `scare.Guard`), the skill-2
  diagnosis (`s2*`, `reach`) and the skill-4 stall census (`s4stall`, `onefief`, `converge`). Kept as the record; use the above.
