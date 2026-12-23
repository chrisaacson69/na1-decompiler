"""evfit OUT.json|- DATA.pkl ... [--p]: fit scare_ev's two values per skill (ridge logistic on the numbers, squares and products), each game
weighing the same; `-` only prints; --p
adds the fit of games without the scare (key "<skill>p") to OUT.json. Checked on held-out games: five folds by game, calibration and ranking (AUC)."""
import json, pickle, sys, zlib
import numpy as np
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from na1sim import scare_ev as E


def fit(X, y, w, lam):
    A = np.hstack([np.ones((len(X), 1)), X])
    b = np.zeros(A.shape[1])
    R = np.eye(A.shape[1]) * lam
    R[0, 0] = 1e-6
    for _ in range(40):
        p = 1 / (1 + np.exp(-np.clip(A @ b, -30, 30)))
        g = A.T @ (w * (y - p)) - R @ b
        H = (A * (w * np.maximum(p * (1 - p), 1e-6))[:, None]).T @ A + R
        d = np.linalg.solve(H, g)
        b += np.clip(d, -2, 2)
        if abs(d).max() < 1e-5:
            break
    return b


pred = lambda b, X: 1 / (1 + np.exp(-np.clip(b[0] + X @ b[1:], -30, 30)))


def auc(p, y):
    r = np.argsort(np.argsort(p)) + 1
    a = y.sum()
    return (r[y > 0].sum() - a * (a + 1) / 2) / max(1, a * (len(y) - a))


if __name__ == "__main__":
    P = "--p" in sys.argv
    if P:
        sys.argv.remove("--p")
    D = [r for f in sys.argv[2:] for r in pickle.load(open(f, "rb"))]
    out = json.load(open(sys.argv[1])) if P else {}
    for sk in sorted({r[0] for r in D}):
        d, key = [r for r in D if r[0] == sk], f"{sk}p" if P else str(sk)
        gid = [repr(r[1]) for r in d]
        cnt = __import__("collections").Counter(gid)
        w = np.array([20 / cnt[g] for g in gid])                    # a game counts as 20 positions
        fold = np.array([zlib.crc32(g.encode()) % 5 for g in gid])
        X = np.array([E.expand(r[2])[1:] for r in d])
        mu, sd = X.mean(0), X.std(0) + 1e-9
        Z = np.clip((X - mu) / sd, -4, 4)
        out[key] = dict(mean=mu.tolist(), sd=sd.tolist(), names=E.NAMES)
        for nm, y in (("win", np.array([r[3] for r in d], float)), ("army", np.array([r[4] for r in d], float))):
            best = None
            for lam in (3, 10, 30, 100, 300):
                p = np.zeros(len(y))
                for k in range(5):
                    p[fold == k] = pred(fit(Z[fold != k], y[fold != k], w[fold != k], lam), Z[fold == k])
                q = np.clip(p, 1e-4, 1 - 1e-4)
                ll = -(w * (y * np.log(q) + (1 - y) * np.log(1 - q))).sum() / w.sum()
                if best is None or ll < best[0]:
                    best = ll, lam, p
            ll, lam, p = best
            out[key][nm] = fit(Z, y, w, lam).tolist()
            base = np.average(y, weights=w)
            cal = []
            for ch in np.array_split(np.argsort(p), 5):
                cal.append(f"{np.average(p[ch], weights=w[ch]):.2f}/{np.average(y[ch], weights=w[ch]):.2f}")
            r2 = 1 - np.average((y - p) ** 2, weights=w) / max(1e-9, np.average((y - base) ** 2, weights=w))
            print(f"skill {sk} {nm:4} games {len(cnt)} mean {base:.3f} lam {lam:3} R2 {r2:.2f}"
                  + (f" AUC {auc(p, y):.2f}" if nm == "win" and 0 < y.sum() < len(y) else "") + "  said/came by fifths " + " ".join(cal))
    if sys.argv[1] != "-":
        json.dump(out, open(sys.argv[1], "w"))
