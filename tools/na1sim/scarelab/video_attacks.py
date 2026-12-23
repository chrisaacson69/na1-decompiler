"""The runner's attacks and how each ended, from a video_read log with the battle messages (full.log.txt in the current folder).
Usage: video_attacks.py OUT.json. steps = scare_routes (0-based there, 1-based here); -1 = neighbours with no route row."""
import re, json, sys, pathlib
sys.stdout.reconfigure(encoding="utf-8")
L = [l.rstrip("\n").split("  ", 1) for l in open("full.log.txt", encoding="utf-8")]
L = [l for l in L if len(l) == 2]
R = {(r["src"] + 1, r["tgt"] + 1): r["steps"]
     for r in json.load(open(pathlib.Path(__file__).resolve().parents[1] / "scare_routes.json"))}
END = [("fled", "turned tail and fled"), ("killed him", "annihilated"), ("lost: commander", "command unit has been destroyed"),
       ("killed him", "enemy command"), ("lost: retreat", "Kitabata has retreated")]
A, cur, fid, when, split = [], None, 13, "", {}
def close(why):
    global cur
    if cur and cur["b"]:
        cur.setdefault("end", why)
        A.append(cur)
    cur = None
for t, x in L:
    m = re.search(r"== (\d+) (\w+) ==", x)
    if m:
        close("?"); when = f"{m[1]} {m[2][:3]}"; continue
    m = re.match(r"fief +(\d+)(?: \w+ \(Kitabata\)| Kitabata):", x)
    if m:
        close("?"); fid = int(m[1]); continue
    if x.startswith("order:"):
        close("?"); continue
    m = re.match(r"unit shares: (.*)", x)
    if m:
        split[fid] = "/".join(re.findall(r"(\d+)%", m[1])); continue
    m = re.match(r'"?War  Fiefs.*Attack where\? (\d+)', x)
    if m:
        close("?"); cur = dict(t=t, when=when, src=fid, tgt=int(m[1]), b=[], msg=[], split=split.get(fid, "")); continue
    if not cur:
        continue
    m = re.search(r"How many men \(1-(\d+)\)\? (\d+)", x)
    if m: cur["home"], cur["men"] = int(m[1]), int(m[2])
    m = re.search(r"take \(1-(\d+)\)\? (\d+)", x)
    if m: cur["rice"] = int(m[2])
    m = re.match(r"battle, \w+ \(fief +(\d+)\) day (\d+): (\w+) Gold (\d+) Rice (\d+) Men (\d+)  vs  (\w+) Gold (\d+) Rice (\d+) Men (\d+)", x)
    if m and m[7] == "Kitabata" and int(m[1]) == cur["tgt"]:
        cur["foe"] = m[3]; cur["b"].append((int(m[2]), int(m[6]), int(m[10]), int(m[9]))); continue
    if x.startswith('"') and cur["b"]:
        cur["msg"].append(x)
        for e, k in END:
            if k in x: cur.setdefault("end", e)
        m = re.match(r'"Fief ([\d ]+) has passed from Lord (\w+) to Lord (\w+)', x)
        if m and m[3] == "Kitabata": cur["got"] = m[1]
close("?")
json.dump(A, open(sys.argv[1], "w"))
for a in A:
    b = a["b"]
    print(f"{a['t']:>10} {a['when']} {a['src']:>2}->{a['tgt']:<2} steps {R.get((a['src'], a['tgt']), -1):2} {a['foe']:9} {b[0][2]:>3} v {b[0][1]:>3} ({b[0][2]/max(1,b[0][1]):4.1f}x) rice {a.get('rice','?'):>3}"
          f" days {b[-1][0]:2} men lost {b[0][2]-b[-1][2]:>3} | {a['end']:16} {'took '+a['got'] if 'got' in a else '':10} {a['split']:14}" + (" ".join(a["msg"][:3])[:110] if a["end"] == "?" else ""))
