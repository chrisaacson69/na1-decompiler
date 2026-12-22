"""Race the gated scare rule (fleefork v5b) as a player rule, through dicerace. Arm "FS" gets the rule; any other arm
is the preset. The rule, in a War season (X.SEASONS) of a player fief while the player holds ONE fief and the preset
would not attack this turn (X.best_attack finds nothing): if a flee target is in reach (an AI daimyo's capital with an
owned escape fief, on a route <= 2 steps from strip to castle, gold for the Assign and the men, cavalry > 2 x his
commander), Assign 3/95/2 and attack it unled with 0.85 x its garrison, (steps + 3) days of rice, Guard with the
never-attack striker; that is the turn. Otherwise the preset's turn.
Usage (from anywhere): py -3.14 fsrace.py OUT.jsonl --arm FS="--recover 1 @expand.HIRE_EMPTY=1 --skill 4" --seeds 6000:20 --dice 4"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
_argv = sys.argv
sys.argv = [sys.argv[0], "--gate"]
import fleefork as FFK
sys.argv = _argv
import os as _os
FFK.MAX_STEPS, FFK.TRADE, FFK.SAFE = int(_os.environ.get("FS_STEPS", "2")), False, False
from na1sim import dicerace, expand as X, memmap as M

import os
NOPLAN = os.environ.get("FS_NOPLAN") == "1"
STATE = dict(active=False, fired=0, log=[])
_o_policy = X.expand_policy


def _reach(m, idx):
    """Cheapest preset attack from idx: men send_needed asks for, over the men and the header we have."""
    from na1sim import reaction
    f = m.fief(idx)
    need = [X.send_needed(m, idx, t) for t in reaction.enemy_neighbours(m, idx)]
    need = [n[0] for n in need if n]
    return dict(min=min(need) if need else None, men=m.r16(f + M.F_MEN), header=m.r16(f + M.F_HEADER))


def policy(m, idx, rng):
    if (STATE["active"] and m.season in X.SEASONS and m.province_ai_state(idx) == M.PLAYER_DIRECT
            and len(X.owned(m, m.fief_owner(idx))) == 1):
        if not X._sealed(m, lambda: X.best_attack(m, idx)) and not (NOPLAN and X.plan(m, m.fief_owner(idx))):
            got = FFK._targets(m, idx)
            if got:
                t, men, cmd, dmen = got[0]
                STATE["fired"] += 1
                f = m.fief(idx)
                pre = dict(y=m.year, se=m.season, t=t, sent=men, men=m.r16(f + M.F_MEN), gold=m.r16(f + M.F_GOLD),
                           rice=m.r16(f + M.F_RICE), need=X.own_need(m, idx), tmen=dmen, cmd=cmd, reach=_reach(m, idx))
                ok = FFK._strike(m, idx, rng, t, men)
                pre.update(ok=ok, home=m.r16(f + M.F_MEN), b=dict(FFK.FF.get("battle", {})),
                           tleft=m.r16(m.fief(t) + M.F_MEN) if ok else 0)
                STATE["log"].append(pre)
                return
    return _o_policy(m, idx, rng)


X.expand_policy = policy
_o_run = dicerace.run


def run(t):
    STATE["active"] = t[0] == "FS"
    STATE["fired"] = 0
    STATE["log"] = []
    row = _o_run(t)
    row["fs_fired"] = STATE["fired"]
    row["fs_log"] = STATE["log"]
    return row


dicerace.run = run

if __name__ == "__main__":
    dicerace.main()
