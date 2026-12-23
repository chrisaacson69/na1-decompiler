"""The scare as an option, not a rule (Chris, 2026-12-22): when a game offers one, is it worth taking THERE?
option.py save OUT.pkl SKILLS SEEDS(first:n) DICE   play the preset without the scare; each time it is first offered at 1, 2-3 and
                                                    4+ fiefs (the honest odds rule would commit), save that season's start
option.py run IN.pkl OUT.jsonl DICE [PER_CELL [ARMS]]      from each saved board, on the same dice: `pass` (never), `once` (this one, then
                                                    the preset), `keep` (this one and any later one), `ev` (scare_ev decides each time;
                                                    `ev0`: with scare_ev.FLOOR = 0). BANDS=1,2 in the environment: only those
Only what a player can see goes into the offer (scare.BLIND); the battle itself is fought against his real split."""
import collections as C, json, os, pickle, random, sys, time, zlib
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import dicerace, scare, expand as X, memmap as M, game, deaths as Dz
scare.one_step()              # written for the rule before MIRR (scare.ONE_STEP); @scare flags still apply on top

HONEST = dict(ODDS=16, BLIND=1, SELL=1, FROM_SKILL=1)
FL, LAST = "--recover 1 --skill %d", 1590       # offers later than LAST are not looked for
WINDOW = 8                                      # `once`: seasons the commitment waits for its strike
YEARS = 30                                      # played on after the offer
o_turn, o_step, o_play, o_priced = scare.turn, game.step_season, Dz.play, scare.priced
G = lambda m, i, o: m.r16(m.fief(i) + o)
band = lambda n: 1 if n == 1 else 2 if n < 4 else 4
PR = []


class Stop(BaseException):
    pass


def setup_worker():
    for k, v in HONEST.items():
        setattr(scare, k, v)


def priced(m, idx, got):
    """scare.priced, keeping the odds it used."""
    out = []
    for x in got:
        p = scare.odds(m, idx, x[0], x[1]) * (1 - scare.heavy(m, x[0]))
        ev = p * x[3] - (1 - p) * x[1]
        if ev > 0:
            out.append((ev, p, x))
    out.sort(key=lambda e: -e[0])
    PR[:] = out
    return [x for _, _, x in out]


def mine(m):
    return [i for i in range(m.r16(M.SCENARIO_FIEF_COUNT)) if m.province_ai_state(i) == M.PLAYER_DIRECT]


def save(t):
    sk, start = [None], []
    seen, out = set(), []

    def step(m, s, rng, pol=None):
        if m.r16(M.CURRENT_GAME_YEAR) > LAST:
            raise Stop
        start[:] = [pickle.dumps((m, rng, s))]
        return o_step(m, s, rng, pol)

    def turn(m, idx, rng):
        n = len(mine(m))
        if m.province_ai_state(idx) == M.PLAYER_DIRECT and band(n) not in seen:
            c = pickle.loads(pickle.dumps(m))
            PR.clear()
            scare.LOG.clear()
            if X._sealed(c, lambda: o_turn(c, idx, random.Random(5))) and PR:
                seen.add(band(n))
                ev, p, (tg, men, cmd, D) = PR[0]
                at = M.PROVINCE_UNIT_TYPE_PCT + tg * 5
                split = [m.r8(at + j) for j in range(5)]
                lord = m.fief_owner(tg)
                out.append((start[0], dict(sk=t[1], f=t[3], s=t[4], d=t[2], idx=idx, tg=tg, p=p, ev=ev, men=men, D=D, held=n,
                    y=m.r16(M.CURRENT_GAME_YEAR), q=m.season, steps=scare.routes()[idx, tg], ours=G(m, idx, M.F_MEN),
                    gold=G(m, idx, M.F_GOLD), exposed=scare.exposed(m, idx, tg, men), lead=split[0] / max(1, sum(split)),
                    his=sum(m.fief_owner(i) == lord for i in range(m.r16(M.SCENARIO_FIEF_COUNT))),
                    econ=G(m, idx, M.F_TOWN) + G(m, idx, M.F_OUTPUT), prize=G(m, tg, M.F_TOWN) + G(m, tg, M.F_OUTPUT),
                    first=scare.LOG[-1][-1] == "sale" and "sale" or scare.LOG[-1][0] == "assign" and "assign" or "strike")))
        return False
    game.step_season, scare.turn, scare.priced = step, turn, priced
    try:
        dicerace.run((t[0], FL % t[1], *t[2:]))
    except Stop:
        pass
    finally:
        game.step_season, scare.turn, scare.priced = o_step, o_turn, o_priced
    return out


def cont(a):
    n, arm, k, (blob, z) = a
    m, rng, s0 = pickle.loads(blob)
    from na1sim import scare_ev
    scare.EV, scare_ev.FLOOR = int(arm[:2] == "ev"), int(arm != "ev0")
    years, army, R = [], [], dict(took=False, struck=None, won=None, gone=None)
    st = dict(at=False, off=False, q=0)

    def seed(*key):                             # both arms roll the same dice from each season's start
        b = zlib.crc32(repr((z["f"], z["s"], z["d"], k) + key).encode())
        rng.seed(b + 1)
        m.rng.seed(b + 2)
        if hasattr(m, "merchant_rng"):
            m.merchant_rng.seed(b + 3)

    def turn(mm, idx, r):
        if not st["at"]:
            if idx != z["idx"]:
                return False
            st["at"] = True
            seed("site")
        if arm == "pass" or st["off"]:
            return False
        n0 = len(scare.LOG)
        did = o_turn(mm, idx, r)
        if st["q"] == 0 and idx == z["idx"]:
            R["took"] = did
        for e in scare.LOG[n0:]:
            if e[0] != "assign":
                R["struck"] = R["struck"] or [st["q"], e[4], bool(e[-1])]
                st["off"] = arm == "once"
        return did

    def play(*_, **__):
        q = s0
        for i in range(1, 4 * YEARS + 1):
            if i > 1:
                seed(i)
            if arm == "once" and i > WINDOW:
                st["off"] = True
            o_step(m, q, rng, lambda a, b, c: X.expand_policy(a, b, c))
            st["q"] = i
            q = (q + 1) % 4
            if q == 0:
                m.w16(M.CURRENT_GAME_YEAR, m.r16(M.CURRENT_GAME_YEAR) + 1)
            h = mine(m)
            live = sum(m.province_ai_state(j) != M.EMPTY for j in range(m.r16(M.SCENARIO_FIEF_COUNT)))
            if i % 4 == 0:
                years.append(len(h))
                army.append(round(sum(G(m, j, M.F_MEN) for j in h) / max(1, sum(G(m, j, M.F_MEN) for j in range(m.r16(M.SCENARIO_FIEF_COUNT))
                                                                               if m.province_ai_state(j) != M.EMPTY)), 3))
            if len(h) == live:
                R["won"] = i
                break
            if not h:
                R["gone"] = i
                break
        return dict(fatal=None)
    scare.LOG.clear()
    Dz.play, scare.turn = play, turn
    try:
        dicerace.run(("c", FL % z["sk"], 0, z["f"], z["s"]))
    finally:
        Dz.play, scare.turn = o_play, o_turn
    ss = [e for e in scare.LOG if e[0] != "assign"]
    return dict(n=n, arm=arm, k=k, **R, years=years, army=army, strikes=len(ss), worked=sum(bool(e[-1]) for e in ss))


if __name__ == "__main__":
    t0 = time.time()
    with Pool(17, setup_worker) as pool:
        if sys.argv[1] == "save":
            a, n = map(int, sys.argv[4].split(":"))
            J = [("P", sk, d, f, s) for sk in map(int, sys.argv[3].split(",")) for d in range(int(sys.argv[5]))
                 for f in dicerace.FIEFS for s in range(a, a + n)]
            B = [x for g in pool.imap_unordered(save, J, chunksize=1) for x in g]
            B.sort(key=lambda x: [x[1][c] for c in ("sk", "f", "s", "d", "held")])
            pickle.dump(B, open(sys.argv[2], "wb"))
            print(len(J), "games", len(B), "offers; skill, band:", sorted(C.Counter((x[1]["sk"], band(x[1]["held"])) for x in B).items()))
        else:
            B, D = pickle.load(open(sys.argv[2], "rb")), int(sys.argv[4])
            cap = int(sys.argv[5]) if len(sys.argv) > 5 else 10 ** 9
            arms = sys.argv[6].split(",") if len(sys.argv) > 6 else ("pass", "once", "keep")
            order, got, use = list(range(len(B))), C.Counter(), []
            random.Random(1).shuffle(order)
            only = os.environ.get("BANDS", "1,2,4").split(",")
            for i in order:
                if str(band(B[i][1]["held"])) not in only:
                    continue
                c = B[i][1]["sk"], band(B[i][1]["held"])
                got[c] += 1
                if got[c] <= cap:
                    use.append(i)
            with open(sys.argv[3], "w") as o:
                o.writelines(json.dumps(dict(n=i, site=B[i][1])) + "\n" for i in use)
                J = [(i, a, k, B[i]) for i in use for k in range(D) for a in arms]
                for r in pool.imap_unordered(cont, J, chunksize=2):
                    o.write(json.dumps(r) + "\n")
            print(len(use), "boards", len(J), "runs")
    print(round(time.time() - t0), "s")
