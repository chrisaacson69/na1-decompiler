"""odds_an BASE.jsonl:ARM NEW.jsonl:ARM ...: wins of each against BASE on the boards both played, z, years sooner, strikes, ends."""
import sys, json, math, statistics as st, collections as C
def load(x):
    f, a = x.rsplit(":", 1)
    return {(r["d"], r["f"], r["s"]): r for r in map(json.loads, open(f)) if r["arm"] == a}
u = lambda r: next(y[0] for y in r["yr"] if y[1] == y[2])
b = load(sys.argv[1])
for x in sys.argv[2:]:
    g = load(x); K = [z for z in g if z in b]
    up = sum(g[z]["won"] and not b[z]["won"] for z in K); dn = sum(b[z]["won"] and not g[z]["won"] for z in K)
    w = [u(b[z]) - u(g[z]) for z in K if g[z]["won"] and b[z]["won"]]
    s = [e for z in K for e in g[z].get("sc_log", []) if e[0] != "assign"]
    print(f"{x}: {len(K)} games, won {sum(g[z]['won'] for z in K)} against {sum(b[z]['won'] for z in K)} (+{up} -{dn}, "
          f"z {(up-dn)/math.sqrt(max(1,up+dn)):+.2f}), {st.mean(w) if w else 0:+.2f} years sooner in {len(w)}; strikes {len(s)}, "
          f"worked {sum(bool(e[-1]) for e in s)/max(1,len(s)):.0%}; ends {dict(C.Counter('won' if g[z]['won'] else g[z]['fatal']['cause'] for z in K))}")
