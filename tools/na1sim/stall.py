"""stall.py - the stall census (#134, 2026-12-08): why stalled empires do not grow.

Chris: *maybe the predictor calculates we cannot reach the goal because it is past the cap, so it sees a non-hire*;
then *focus on why we can't hire men … it is a matter of coordinating the hires and sends*. Replays raced games
(dicerace.run: the same player, board and dice as a race row; checked against the row's yr) on the timeline's hooks
and records, read-only (forecast.held, the expander's caches restored where nothing holds them):
  at each season's end, per border pair (S ours, T an enemy neighbour): S's header, men, gold, own_need, #107's keep
      without T, fought_need(T), the hold-sized send and the predictors' line (_stage_line), capped, T's men, header,
      capital, owner; the hire rate, the gate, the empire's attack line (_EMPIRE) and r, attack_mirr for every pair;
  every turn of ours: the fief, its men and gold before, its commands (the timeline's turn log);
  on live turns, expand.empire_move (the line, the fief's state, capped, gold, men, keep) and expand._mirr_donor (why it
      Sent or not); every battle (who, men, won); expand.CONQ (every attack of ours and the state the prize was left in).
From tools/:
  py -3.14 -m na1sim.stall OUT.json --race RACE.jsonl [--random N | --old N --won N] [--flags "--recover 1"]
  py -3.14 -m na1sim.stall OUT.json --report
#134 ran it on #133 (`--race ../traces/refill/base133.jsonl --flags "--recover 1 --risk 2"`): --old 43 --won 60 for
the stalls, --random 240 for the hold table.
"""
import argparse
import collections as co
import contextlib
import copy
import json
import random
import re
import statistics as st
from concurrent.futures import ProcessPoolExecutor

C = {'rows': [], 'log': [], 'depth': 0, 'cur': None}
STALL = 8                                   # seasons since the last new high in fiefs held


def census(m):
    from . import expand as X, reaction, memmap as M, timeline
    me = timeline.R['me']
    n = m.r16(M.SCENARIO_FIEF_COUNT)
    mine = [i for i in range(n) if m.province_ai_state(i) != M.EMPTY and m.fief_owner(i) == me]
    rows = []
    for S in mine:
        en = reaction.enemy_neighbours(m, S)
        if not en:
            continue
        fs = m.fief(S)
        hdr, men, gold = (m.r16(fs + o) for o in (M.F_HEADER, M.F_MEN, M.F_GOLD))
        keep, cap = X.own_need(m, S), int(X.capped(m, S))
        for T in en:
            need = X.fought_need(m, T)
            send, line = X._stage_line(m, S, T, me)
            others = [e for e in en if e != T]
            kx = max([m.fief_men_if_provisioned(e) * 52 // 48 + 1 for e in others] or [0]) * X.MARGIN // 100
            if m.is_capital(S) and len(mine) > 1:
                kx = max(kx, X.capital_line(m, S))
            if X.CAPITAL_MIN and m.is_capital(S):
                kx = max(kx, min(X.CAPITAL_MIN, hdr))
            ft = m.fief(T)
            rows.append([S, T, hdr, men, gold, keep, kx, need, send, line, cap,
                         m.r16(ft + M.F_MEN), m.r16(ft + M.F_HEADER), int(m.is_capital(T)), m.fief_owner(T)])
    return rows


def _frozen(m, fn):
    """fn() on a board and caches thrown away after (only where no caller holds an _EMPIRE entry)."""
    from . import expand as X, forecast
    caches = [d for k, d in vars(X).items() if k.startswith('_') and k[1:2].isupper() and isinstance(d, dict)]
    saved = [(d, copy.deepcopy(d)) for d in caches]
    try:
        with forecast.held(m):
            return fn()
    finally:
        for d, v in saved:
            d.clear()
            d.update(v)


def _install():
    if C.get('on'):
        return
    C['on'] = True
    from . import timeline, game, expand as X, forecast, memmap as M
    timeline._hooks()                       # first: its Spy patches forecast.held
    o_held = forecast.held

    @contextlib.contextmanager
    def held(m):
        C['depth'] += 1
        try:
            with o_held(m) as x:
                yield x
        finally:
            C['depth'] -= 1
    forecast.held = held
    o_po = game.process_ownerless

    def ownerless(m, rng):
        out = o_po(m, rng)                  # the timeline's rec_season runs inside: one row per season
        me = timeline.R['me']
        with forecast.held(m):
            gate = X.gate_empire(m, me)
            unquiet = sum(int(not X.quiet(v)) for v in gate.values())
            line = (X._EMPIRE.get(me) or {}).get('attack')
            pairs = census(m)

        def probe():                        # reinvest_rate writes _EMPIRE[me]["r"], read next season: frozen
            mirr, r = {}, None
            if X.EMPIRE_MIRR and X.owned(m, me):
                r = X.reinvest_rate(m, me)
                bill0 = X.army_bill(m, me)[0]
                for S in X.owned(m, me):
                    for T in X.targets(m, S):
                        q = X.attack_mirr(m, me, S, T, bill0, r)
                        mirr[f"{S}>{T}"] = None if q is None else [round(q['mirr'], 4), q['line'], q['short']]
            return mirr, r
        mirr, r = _frozen(m, probe)
        C['rows'].append([m.r16(M.CURRENT_GAME_YEAR), m.season, pairs,
                          dict(rate=m.r16(M.GOLD_MEN_HIRE_RATE) or 50, unquiet=unquiet, line=line,
                               r=None if r is None else round(r, 4), mirr=mirr)])
        return out
    game.process_ownerless = ownerless
    o_em, o_md = X.empire_move, X._mirr_donor

    def empire_move(m, idx):
        if C['depth']:
            return o_em(m, idx)

        def probe():
            owner = m.fief_owner(idx)
            e = X._empire(m, owner)
            ln = next((d for d in e['lines'] if d['kind'] == 'attack'), None)
            f = m.fief(idx)
            keep = X.own_need(m, idx)
            if m.is_capital(idx) and len(X.owned(m, owner)) > 1:
                keep = max(keep, X.capital_line(m, idx))
            return dict(y=m.r16(M.CURRENT_GAME_YEAR), s=m.season, i=idx,
                        line=ln and [ln['fief'], ln['T'], ln['gold'], ln['men']], state=X.fief_state(m, idx),
                        capped=int(X.capped(m, idx)), gold=m.r16(f + M.F_GOLD), men=m.r16(f + M.F_MEN), keep=keep)
        rec = _frozen(m, probe)
        C['cur'] = rec
        out = o_em(m, idx)
        rec['ret'] = bool(out)
        C['log'].append(rec)
        C['cur'] = None
        return out

    def mirr_donor(m, idx, e, spare):
        if C['depth']:
            return o_md(m, idx, e, spare)

        def probe():
            f = m.fief(idx)
            lines = [d for d in e['lines'] if d['kind'] == 'attack' and d['fief'] != idx and d['gold'] > 0]
            if not lines:
                return dict(why='no attack line wanting gold')
            gs = m.r16(f + M.F_GOLD) - 20 - (X._hire_gold(m, -spare) if spare < 0 else 0)
            if max(0, gs) < X.SEND_MIN:
                return dict(why='own keep short' if spare < 0 else 'no spare gold', gold_spare=gs)
            d = max(lines, key=lambda d: d['roi'])
            own, r = X.own_irr(m, idx), e.get('r', 0.01)
            why = 'sends' if d['roi'] > max(own, r) else 'own gift beats the line' if own >= r else 'r beats the line'
            return dict(why=why, roi=round(d['roi'], 4), own=round(own, 4), r=round(r, 4), gold_spare=gs)
        with forecast.held(m):              # no cache swap: the caller holds `e` (a swapped copy orphans its Sends)
            info = probe()
        out = o_md(m, idx, e, spare)
        info['sent'] = bool(out)
        if C.get('cur') is not None:
            C['cur']['donor'] = info
        return out
    X.empire_move, X._mirr_donor = empire_move, mirr_donor


def play(job):
    from . import timeline, dicerace, setup, expand as X
    f, s, d, flags = job
    _install()
    C['rows'], C['log'] = [], []
    R = timeline.R
    R.update(ev=[], seasons=[], harv={}, vacated={}, cmd=[], turns=[])
    if not dicerace._st['init']:
        dicerace._init()
    ob = setup.build_board

    def bb(*a, **k):
        m = ob(*a, **k)
        R['me'] = m.fief_owner(f)
        return m
    setup.build_board = bb
    try:
        g = dicerace.run(('stall', flags, d, f, s))
    finally:
        setup.build_board = ob
    me = R['me']
    seasons = [dict(y=x['y'], s=x['s'], fiefs=x['c'].get(str(me), [0])[0], men=x['c'].get(str(me), [0, 0])[1],
                    idle=x['idle'], keep=x['keep'], clan=x['c'].get(str(me)), harv=x['h'].get(str(me), 0),
                    turns=[[t[0], t[3], t[1]] + [c] for t, c in zip(x['turns'], x['cmd'])]) for x in R['seasons']]
    battles = [[e[0], e[1], e[3]['a'], e[3]['d'], e[3]['ao'], e[3]['do'], e[3]['men'], e[3]['dmen'], e[3]['won']]
               for e in R['ev'] if e[2] == 'battle']
    return dict(f=f, s=s, d=d, me=me, won=g['won'], yr=json.loads(json.dumps(g['yr'])), fatal=g['fatal'],
                seasons=seasons, wall=C['rows'], battles=battles, donor=C['log'], conq=[list(c) for c in X.CONQ])


# --- the report ---------------------------------------------------------------------------------------------------
def _won_year(g):
    return next((y[0] for y in g['yr'] if y[1] == y[2]), None)


def _walk(g, inclusive_end=False):
    """-> [(season record, census row, phase)] up to unification: 'one fief', 'growing' or 'stalled'."""
    wy, top, since, out = _won_year(g), 0, 0, []
    for se, w in zip(g['seasons'], g['wall']):
        if wy and (w[0] > wy if inclusive_end else w[0] >= wy):
            break
        n = se['fiefs']
        if n > top:
            top, since = n, 0
        else:
            since += 1
        out.append((se, w, 'one fief' if n <= 1 and top <= 1 else 'stalled' if since >= STALL and top >= 2 else 'growing'))
    return out


def _kind(g):
    return 'won' if g['won'] else 'old age' if (g['fatal'] or {}).get('cause') == 'lord died' else 'other loss'


def _lost_at(g, order):
    lost = co.defaultdict(list)
    for b in g['battles']:
        if b[5] == g['me'] and b[8] and (b[0], b[1]) in order:
            lost[b[3]].append(order[(b[0], b[1])])
    return lost


def report(D):
    kinds = sorted({_kind(g) for g in D})
    print(f"{len(D)} games: " + ', '.join(f"{k} {sum(_kind(g) == k for g in D)}" for k in kinds))
    names = ['open', 'keep counts T', 'hold wall', 'win wall', 'no border']
    print("\n1. The header wall: each season's best pair (line = send + keep vs S's header)")
    for k in kinds:
        cnt = co.defaultdict(co.Counter)
        for g in D:
            if _kind(g) != k:
                continue
            for se, (y, s, pairs, ex), ph in _walk(g, inclusive_end=True):
                c = min((0 if p[9] <= p[2] else 1 if p[8] + p[6] <= p[2] else 2 if p[7] + p[6] <= p[2] else 3
                         for p in pairs), default=4)
                cnt[ph][c] += 1
        for ph in ('one fief', 'growing', 'stalled'):
            n = sum(cnt[ph].values())
            if n:
                print(f"   {k:10} {ph:9} {n:5} seasons: " + ', '.join(f"{names[c]} {100 * cnt[ph][c] / n:.0f}%" for c in range(5) if cnt[ph][c]))
    print("\n2. The short front fief's year (short of its line after its Fall turn; Fall to Summer)")
    send_re = re.compile(r'send (\d+) rice (\d+) gold to (\d+)')
    for k in kinds:
        yrs = []
        for g in D:
            if _kind(g) != k:
                continue
            walk = _walk(g)
            idx = {(w[0], w[1]): i for i, (se, w, ph) in enumerate(walk)}
            for se, (y, s, pairs, ex), ph in walk:
                if s != 2 or ph != 'stalled':
                    continue
                lines = {}
                for p in pairs:
                    if p[9] <= p[2]:
                        lines[p[0]] = min(lines.get(p[0], 1e9), p[9])
                for S, line in lines.items():
                    if next(p[3] for p in pairs if p[0] == S) >= line:
                        continue
                    buys = sent = 0
                    for key in ((y, 2), (y, 3), (y + 1, 0), (y + 1, 1)):
                        if key in idx:
                            for t in walk[idx[key]][0]['turns']:
                                for c in t[3]:
                                    mm = send_re.match(c)
                                    if mm and 'refused' not in c and int(mm.group(3)) == S:
                                        sent += int(mm.group(2))
                                    if t[0] == S and c.startswith('hire'):
                                        buys += 1
                    yrs.append((buys, sent))
        if yrs:
            b = co.Counter(min(x[0], 3) for x in yrs)
            print(f"   {k:10} stalled, {len(yrs)} fief-years: buys " + ', '.join(f"{i if i < 3 else '3+'} {100 * b[i] / len(yrs):.0f}%" for i in range(4))
                  + f"; no gold Sent in {100 * sum(1 for x in yrs if not x[1]) / len(yrs):.0f}%")
    print("\n3. The attack line (attack_line_mirr) in stalled seasons")
    for k in kinds:
        c = co.Counter()
        for g in D:
            if _kind(g) != k:
                continue
            for se, (y, s, pairs, ex), ph in _walk(g):
                if ph != 'stalled':
                    continue
                c['n'] += 1
                vals = list(ex['mirr'].values())
                c['line stands' if ex['line'] else 'no target' if not vals else
                  'every target out of reach' if all(v is None for v in vals) else
                  'the gift beats it' if max(v[0] for v in vals if v) <= ex['r'] else 'refused (gate / strike_ok)'] += 1
        if c['n']:
            print(f"   {k:10} {c['n']} seasons: " + ', '.join(f"{n} {100 * v / c['n']:.1f}%" for n, v in c.most_common() if n != 'n'))
    print("\n4. Churn in stalled seasons: conquests by the state the prize was left in, lost within a season")
    for k in kinds:
        c = co.Counter()
        for g in D:
            if _kind(g) != k:
                continue
            walk = _walk(g)
            order = {(w[0], w[1]): i for i, (se, w, ph) in enumerate(walk)}
            stalled = {(w[0], w[1]) for se, w, ph in walk if ph == 'stalled'}
            lost = _lost_at(g, order)
            for y, s, S, T, men, won, state, held in g['conq']:
                if won and (y, s) in stalled:
                    t0 = order[(y, s)]
                    c[(state, 'n')] += 1
                    c[(state, 'lost')] += any(t0 <= t <= t0 + 1 for t in lost[T])
        tot = sum(v for (a, b), v in c.items() if b == 'n')
        if tot:
            print(f"   {k:10} {tot} conquests: " + ', '.join(f"{s_} {100 * c[(s_, 'n')] / tot:.0f}% (lost {c[(s_, 'lost')]} of {c[(s_, 'n')]})"
                                                       for s_ in ('COMING', 'HUNTABLE', 'SAFE')))
    print("\n5. The prize kept a year, by state and fiefs held (all games, all phases), and the source lost within a year")
    band = lambda n: 0 if n <= 4 else 1 if n <= 8 else 2
    c = co.Counter()
    for g in D:
        order = {(w[0], w[1]): k for k, w in enumerate(g['wall'])}
        last = len(g['wall']) - 1
        lost = _lost_at(g, order)
        for y, s, S, T, men, won, state, held in g['conq']:
            if (y, s) not in order:
                continue
            t0 = order[(y, s)]
            if t0 + 4 > last and not g['won']:
                continue                    # the year not seen
            src = any(t0 <= t <= t0 + 4 for t in lost[S])
            key = (state if won else 'lost battle', band(held))
            c[key + ('n',)] += 1
            c[key + ('src',)] += src
            if won:
                c[key + ('kept',)] += not any(t0 <= t <= t0 + 4 for t in lost[T])
    for s_ in ('SAFE', 'HUNTABLE', 'COMING', 'lost battle'):
        cells = []
        for b in range(3):
            n = c[(s_, b, 'n')]
            kept = '' if s_ == 'lost battle' else f"kept {c[(s_, b, 'kept')] / max(1, n):.2f}, "
            cells.append(f"{('2-4', '5-8', '9+')[b]}: {kept}source lost {c[(s_, b, 'src')] / max(1, n):.2f} ({n})")
        print(f"   {s_:11} " + ';  '.join(cells))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('out')
    ap.add_argument('--race')
    ap.add_argument('--flags', default='--recover 1', help="the arm's flags (the preset is applied first)")
    ap.add_argument('--old', type=int, default=43)
    ap.add_argument('--won', type=int, default=60)
    ap.add_argument('--random', type=int, default=0, help='N random rows of any outcome instead (a representative sample)')
    ap.add_argument('--workers', type=int, default=18)
    ap.add_argument('--report', action='store_true')
    a = ap.parse_args()
    if a.report:
        report(json.load(open(a.out))['games'])
        return
    rows = [json.loads(x) for x in open(a.race)]
    rows = [r for r in rows if r['arm'] == 'base'] or rows
    random.Random(8).shuffle(rows)
    if a.random:
        pick = random.Random(9).sample(rows, a.random)
    else:
        pick = ([r for r in rows if not r['won'] and (r['fatal'] or {}).get('cause') == 'lord died'][:a.old]
                + [r for r in rows if r['won']][:a.won])
    race = {(r['f'], r['s'], r['d']): r for r in pick}
    with ProcessPoolExecutor(a.workers) as ex:
        games = list(ex.map(play, [k + (a.flags,) for k in race]))
    ok = sum(g['yr'] == race[g['f'], g['s'], g['d']]['yr'] for g in games)
    print(ok, 'of', len(games), 'reproduce their race rows')
    json.dump(dict(games=games), open(a.out, 'w'), separators=(',', ':'))


if __name__ == '__main__':
    main()
