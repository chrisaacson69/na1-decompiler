"""Could the lord flee? Ownership replayed from full.log.txt at each attack in atk.json (video_attacks.py first; same folder)."""
import re,json,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]))
sys.stdout.reconfigure(encoding="utf-8")
from na1sim import setup,memmap as M
m=setup.build_board(skill=5,seed=1,player_fief=12); NB={i+1:[b+1 for b in m.neighbor_rows.get(i,[]) if b<17] for i in range(17)}
L=[l.rstrip("\n").split("  ",1) for l in open("full.log.txt",encoding="utf-8")]; L=[l for l in L if len(l)==2]
own={13:"Kitabata"}; seen={}
A={a["t"].strip():a for a in json.load(open("atk.json"))}; inv=None; rows=[]
for t,x in L:
    if t in A:
        a=A[t]; foe=a["foe"]; oth=sorted(f for f,o in own.items() if o==foe and f!=a["tgt"]); near=[f for f in oth if f in NB[a["tgt"]]]
        unk=[f for f in NB[a["tgt"]] if f not in own]
        rows.append((a,oth,near,unk))
    q=re.match(r'"(\w+) from fief +(\d+) has invaded (\w+) in fief +(\d+)',x)
    if q: own[int(q[2])]=q[1]; own[int(q[4])]=q[3]; inv=(q[1],q[3],int(q[4])); continue
    q=re.match(r'"(\w+) has lost"',x)
    if q and inv and q[1]==inv[1]: own[inv[2]]=inv[0]
    q=re.match(r'"Fief ([\d ]+) has passed from Lord (\w+) to Lord (\w+)',x)
    if q:
        for f in q[1].split(): own[int(f)]=q[3]
    q=re.match(r"fief +(\d+) \w+ \((\w+)\):",x)
    if q: own[int(q[1])]=q[2]
    q=re.match(r"fief +(\d+) (\w+):",x)
    if q: own[int(q[1])]=q[2]
print("when route foe | result | his other fiefs | next to the target | neighbours unknown")
for a,o,n,u in rows:
    print(f"{a['when']} {a['src']:>2}->{a['tgt']:<2} {a['foe']:9} {a['men']:>3}v{a['b'][0][1]:<3} {a['end']:15} {'WON' if 'got' in a else 'lost'} other {o} beside {n} unknown {u}")
