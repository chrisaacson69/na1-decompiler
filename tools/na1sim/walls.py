"""walls.py - why no attack is priced (2026-12-01, #123).

`probe(m, owner)` puts every (S owned, T enemy neighbour) pair to the walls in the order the empire ledger meets
them (attack_line_mirr), without changing the game (rng, ledger cache, logs restored):
  header   the hold-sized line (_stage_line) exceeds S's header: attack_mirr refuses it
  staging  strike_season finds no strike within MIRR_H (8 seasons); k40 = the first one within 40 (the crossing
           of our hires with the target's growth), or None
  price    MIRR <= r (r: the empire's best own-gift IRR, reinvest_rate)
  safety   strike_ok fails (an owned fief left un-quiet, the prize past its tolerance)
  ok       priced and safe
and the season's gate (some fief COMING). The line is split: win = fought_need(T) (men to win), send = what
the survivors must be to hold T (hold_line / the keep ratio, at least win), keep = what S keeps for itself.
na1sim.trace records it at every player turn; the census runs it on whole games:

  py -3.14 -m na1sim.walls OUT.jsonl SEED0 NSEEDS      (baseline player, --skill 2 --preset best)

The census on seeds 7000-7003 (48 games, #123): one fief held, 59% of our seasons had no attack line for the
price wall (best attack MIRR median 11% a season against r 20%); the gate 1%, header and staging ~0.
"""
import copy
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import expand as X, forecast, memmap as M

FIEFS = (1, 2, 4, 5, 6, 7, 10, 12, 13, 14, 15, 16)


def probe(m, owner):
    rs, sel = m.rng.getstate(), m.selected
    logs = [(x, len(x)) for x in (X.R_LOG, X.MIRR_LOG, X.ROI_LOG)]
    emp, rok = copy.deepcopy(X._EMPIRE), copy.deepcopy(X._RISK_OK)
    out = []
    try:
        with forecast.held(m):
            r = X.reinvest_rate(m, owner)
            bill0 = X.army_bill(m, owner)[0]
            gate = not all(X.quiet(s) for s in X.gate_empire(m, owner).values())
            for S in X.owned(m, owner):
                fs = m.fief(S)
                for T in X.targets(m, S):
                    send, line = X._stage_line(m, S, T, owner)
                    row = dict(S=S, T=T, line=line, win=X.fought_need(m, T), send=send, keep=line - send,
                               hdr=m.r16(fs + M.F_HEADER), menS=m.r16(fs + M.F_MEN), menT=m.r16(m.fief(T) + M.F_MEN))
                    if line > row["hdr"]:
                        row["w"] = "header"
                    else:
                        k8 = X.strike_season(m, owner, S, line)
                        h = X.MIRR_H
                        X.MIRR_H = 40
                        try:
                            row["k40"] = X.strike_season(m, owner, S, line)
                        finally:
                            X.MIRR_H = h
                        p = X.attack_mirr(m, owner, S, T, bill0, r)
                        if k8 is None or p is None:
                            row["w"] = "staging" if k8 is None else "header"
                        else:
                            row["mirr"] = round(p["mirr"], 4)
                            row["w"] = ("price" if p["mirr"] <= r else
                                        "safety" if not gate and not X.strike_ok(m, S, T, p["line"]) else "ok")
                    out.append(row)
    finally:
        m.rng.setstate(rs)
        m.selected = sel
        X._EMPIRE.clear()
        X._EMPIRE.update(emp)
        X._RISK_OK.clear()
        X._RISK_OK.update(rok)
        for x, n in logs:
            del x[n:]
    return dict(r=round(r, 4), gate=gate, pairs=out)


def run(fs):
    f, s = fs
    from . import long_game as L
    rows, seen, o_ep = [], set(), X.expand_policy

    def ep(m, idx, rng):
        own = m.fief_owner(idx)
        if own == m.fief_owner(f) and m.province_ai_state(idx) == M.PLAYER_DIRECT:
            key = (m.r16(M.CURRENT_GAME_YEAR), m.season)
            mine = X.owned(m, own)
            live = [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) != M.EMPTY]
            if key not in seen and len(mine) < len(live):
                seen.add(key)
                rows.append(dict(y=key[0], q=key[1], held=len(mine), age=m.r8(m.fief_daimyo(f) + M.D_AGE), **probe(m, own)))
        o_ep(m, idx, rng)
        if rows and own == m.fief_owner(f):             # the ledger's attack line this season, as the game built it
            e = X._EMPIRE.get(own) or {}
            if e.get("t") == X._tick(m):
                best = next((d for d in e.get("lines", []) if d["kind"] == "attack"), None)
                if best:
                    rows[-1]["best"] = [best["fief"], best["T"]]
    X.expand_policy = ep
    try:
        a = L.parser().parse_args([str(f), "1", "70", "--skill", "2", "--preset", "best"])
        job = list(L.jobs_from(a)[0])
        job[1] = s
        r = L.one(tuple(job))
    finally:
        X.expand_policy = o_ep
    return dict(f=f, s=s, won=any(y[1] == y[2] for y in r[3]), fatal=r[2], yr=r[3], rows=rows)


def main():
    out, s0, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    with ProcessPoolExecutor(18) as ex, open(out, "a") as fh:
        for fu in as_completed([ex.submit(run, (f, s)) for f in FIEFS for s in range(s0, s0 + n)]):
            fh.write(json.dumps(fu.result()) + "\n")
            fh.flush()


if __name__ == "__main__":
    main()
