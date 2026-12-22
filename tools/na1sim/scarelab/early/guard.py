"""Guard: the speedrunner's doctrine (Chris, 2026-12-20, from OriArrow's skill-5 run) as a strike.Charge variant.
  - the commander is kept safe: deployed on the strip cell farthest from EVERY enemy unit (Charge only looks at
    the enemy commander, which a scattered defence makes meaningless), and each day steps away from any enemy
    within reach (Charge's hide, with the threat measured against all enemy units);
  - ONE striker: the largest non-commander unit (the 95% cavalry) does Charge's strike on the enemy commander,
    deployed on the strip cell nearest him;
  - the other units are bodyguards: deployed beside our commander; each day attack an enemy next to our commander,
    else an adjacent enemy within 2 of him, else step to a free cell next to him on the nearest enemy's side.
Install: import guard; guard.install()  (expand.player_war then fights with Guard instead of Charge)."""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[3]))
from na1sim import strike as S, tactical as T, memmap as M

HIDE_R = 4


def _foes(m, es):
    return {S._cell(m, es, s): s for s in range(5) if m.is_unit_present(es, s)}


def _free(m, c):
    if STRIP_ONLY and not T.is_coord_in_combat_rect(m, *c):
        return False
    return 0 <= c[0] < 11 and 0 <= c[1] < 5 and not T.is_map_cell_blocked(m, *c) and not T.is_any_unit_at_tile(m, *c)


STRIP_ONLY = True       # v1's bug: after deployment a unit may move to any free cell, not only the strip


def guard_steps(m, src, blocked):
    return _steps(m, src, blocked)


def _steps(m, src, blocked):
    """Steps from src over unblocked cells, our units counted as walls (their cells themselves reachable)."""
    dist, frontier = {src: 0}, [src]
    while frontier:
        nxt = []
        for c in frontier:
            for n in S.NB[c]:
                if n in dist or T.is_map_cell_blocked(m, *n):
                    continue
                dist[n] = dist[c] + 1
                if n not in blocked:
                    nxt.append(n)
        frontier = nxt
    return dist


STEP_AWAY = False
SCARE_ONLY = False      # the striker never attacks: walk around defenders to a cell next to the lord and stand there


class Guard(S.Charge):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.striker = None

    def deploy(self, m):
        side = m.cur_combat_side
        es = side ^ 1
        T.set_combat_arena_rect_by_approach(m)
        strip = [c for c in S.CELLS if T.is_coord_in_combat_rect(m, *c) and not T.is_map_cell_blocked(m, *c)
                 and not T.tile_blocked_for_placement(m, *c) and not T.is_any_unit_at_tile(m, *c)]
        if not strip or not m.is_unit_present(es, 0):
            T.ai_place_combat_units_random_or_smart(m, T.set_combat_arena_rect_by_approach(m))
            return
        target = S._cell(m, es, 0)
        dt = S._distances(m, target)
        foes = list(_foes(m, es))
        dfo = [S._distances(m, f) for f in foes]
        threat = lambda c: min(d.get(c, 99) for d in dfo)
        present = [s for s in range(1, 5) if m.is_unit_present(side, s)]
        self.striker = max(present, key=lambda s: m.r16(m.unit_strength_ptr(side, s)), default=None)
        plan = {}
        if m.is_unit_present(side, 0):
            plan[0] = max(strip, key=lambda c: (threat(c), -dt.get(c, 99), c))
        left = [c for c in strip if c not in plan.values()]
        if self.striker is not None and left:
            plan[self.striker] = min(left, key=lambda c: (dt.get(c, 99), c))
            left.remove(plan[self.striker])
        home = plan.get(0)
        for s in present:
            if s == self.striker or not left:
                continue
            c = min(left, key=lambda c: (0 if home and c in S.NB[home] else 1, -threat(c), c))
            plan[s] = c
            left.remove(c)
        for slot in range(5):
            if slot in plan:
                m.cur_combat_unit_slot = slot
                if not T.commit_unit_dest_tile_if_valid(m, *plan[slot]):
                    for c in list(left):
                        if T.commit_unit_dest_tile_if_valid(m, *c):
                            left.remove(c)
                            break
        self.log.append(dict(target=target, plan=plan))

    def act(self, m, day, slot):
        side = m.cur_combat_side
        es = side ^ 1
        if not m.is_unit_present(es, 0):
            return None
        foes = _foes(m, es)
        if slot == 0 and STEP_AWAY:
            # v2 (Chris, the Mikawa invasion): every day, step to the neighbour that is best by
            # (nearest enemy's steps, second nearest's, ...), counting steps around OUR units (a guard on the
            # path costs him a detour or a fight), even when surrounded and the gain is one step.
            here = S._cell(m, side, 0)
            ours = {S._cell(m, side, s) for s in range(1, 5) if m.is_unit_present(side, s)}
            dfo = [_steps(m, f, ours) for f in foes]
            score = lambda c: tuple(sorted(d.get(c, 99) for d in dfo))
            now = score(here)
            best = max(((score(n), n) for n in S.NB[here] if _free(m, n)), default=None)
            if best and best[0] > now:
                return ("move",) + best[1]
            return ("pass",)
        if slot == 0:
            here = S._cell(m, side, 0)
            dfo = [S._distances(m, f) for f in foes]
            near = lambda c: min(d.get(c, 99) for d in dfo)
            now = near(here)
            if now <= HIDE_R:
                best = max(((near(n), n) for n in S.NB[here] if _free(m, n)), default=None)
                if best and best[0] > now:
                    return ("move",) + best[1]
            return ("pass",)
        if slot == self.striker and SCARE_ONLY:
            return self._scare(m, side, es, slot, foes)
        if slot == self.striker or self.striker is None or not m.is_unit_present(side, 0):
            return super().act(m, day, slot)
        # bodyguard
        home = S._cell(m, side, 0)
        here = S._cell(m, side, slot)
        dh = S._distances(m, home)
        if BLOCK:
            return self._block(m, here, home, dh, foes)
        adj = [n for n in S.NB[here] if n in foes]
        for n in sorted(adj, key=lambda n: dh.get(n, 99)):
            if dh.get(n, 99) <= 2:
                return ("attack", foes[n])
        if foes:
            nearest = min(foes, key=lambda f: dh.get(f, 99))
            dn = S._distances(m, nearest)
            ring = [n for n in S.NB[home] if _free(m, n)] + ([here] if here in S.NB[home] else [])
            if ring:
                best = min(ring, key=lambda c: (dn.get(c, 99), c))
                if best != here:
                    path = S._distances(m, best)
                    steps = [n for n in S.NB[here] if _free(m, n) and path.get(n, 99) < path.get(here, 99)]
                    if steps:
                        return ("move",) + min(steps, key=lambda n: (path.get(n, 99), n))
        return ("pass",)


    def _scare(self, m, side, es, slot, foes):
        """Chris (2026-12-20): a scare needs the cavalry beside the lord at full strength when he checks
        ($A7E5: 2 x his men < the men beside him). Never attack; route around every unit; stand once adjacent."""
        lord = S._cell(m, es, 0)
        here = S._cell(m, side, slot)
        if here in S.NB[lord]:
            return ("pass",)
        ours = {S._cell(m, side, s) for s in range(5) if m.is_unit_present(side, s)} - {here}
        walls = set(foes) | ours
        goals = [n for n in S.NB[lord] if _free(m, n)]
        if not goals:
            return ("pass",)
        best = None
        for g in goals:
            d = guard_steps(m, g, walls)
            for n in S.NB[here]:
                if _free(m, n) and n in d and (best is None or d[n] < best[0]):
                    best = (d[n], n)
        if best is not None and best[0] < 99:
            return ("move",) + best[1]
        return ("pass",)

    def _block(self, m, here, home, dh, foes):
        """Chris (2026-12-20, the run's gun unit): never attack; stand in the way. Take the enemy nearest our
        commander; the cells on a shortest path from him to our commander are where a body costs him days.
        Go to the one of those we reach soonest (ties: nearer the enemy, to hold him further out); if we are
        already on one, hold (pass)."""
        if not foes:
            return ("pass",)
        e = min(foes, key=lambda f: (dh.get(f, 99), f))
        de = S._distances(m, e)
        total = dh.get(e, 99)
        path = [c for c in S.CELLS if c != e and c != home and de.get(c, 99) + dh.get(c, 99) == total
                and not T.is_map_cell_blocked(m, *c)]
        if here in path:
            return ("pass",)
        dme = S._distances(m, here)
        cands = [c for c in path if not T.is_any_unit_at_tile(m, *c)]
        if not cands:
            return ("pass",)
        goal = min(cands, key=lambda c: (dme.get(c, 99), de.get(c, 99), c))
        dg = S._distances(m, goal)
        steps = [n for n in S.NB[here] if _free(m, n) and dg.get(n, 99) < dg.get(here, 99)]
        if steps:
            return ("move",) + min(steps, key=lambda n: (dg.get(n, 99), n))
        return ("pass",)


BLOCK = False


def install():
    S.Charge = Guard
