"""many_log FILE: many.py's strikes by the fiefs held."""
import json,sys,collections as C
S=C.defaultdict(list)
for r in map(json.loads,open(sys.argv[1])): S[r["arm"]].append(r)
for a,v in S.items():
    c=C.defaultdict(lambda:[0,0])
    for r in v:
        for e in r["sc"]: k=min(e[5],5); c[k][0]+=1; c[k][1]+=bool(e[-1])
    print(a,"assigns",sum(r["as"] for r in v),"strikes by fiefs held (won/n)",{k:f"{c[k][1]}/{c[k][0]}" for k in sorted(c)})
