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

- **Replays pin `scare.MAX_FIEFS = 1`**, the rule the replayed games were raced under. A strike entry in `sc_log` is
  (year, season, from, target, men, fiefs held, won); files from before 2026-12-21 evening lack *fiefs held*.
- `p3`/`p4.jsonl` were raced under the first rule (0.85 x his garrison, commit `38814ae`). `sites` and `splitlab` replay them, so
  regenerating `sites.pkl` or `lab.jsonl` exactly needs that commit.
- `early/` is the first day's work, before the rule was a module: the flee and route labs, `fleefork` and `fsrace` (the ledger's
  "free Assign" rows; `FS_STEPS=1 ... fsrace.py` still reproduces `f1_3.jsonl`), `guard` (now `scare.Guard`), the skill-2
  diagnosis (`s2*`, `reach`) and the skill-4 stall census (`s4stall`, `onefief`, `converge`). Kept as the record; use the above.
