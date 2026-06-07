#!/usr/bin/env python3
"""certify-v2.py — independent post-hoc certifier for the committed decompiled C.

The CFG gate (vm-cfg-gate.py) checks control-flow ORIENTATION but not EMIT
INTEGRITY. This catches the two bug classes that slip past it:

  1. DANGLING GOTO  — `goto L_XXXX;` with no matching `L_XXXX:` label in the
     same function  => the C does not compile. (The "compilable -> uncompilable"
     regression.)
  2. DROPPED STATEMENT — a host-call / assignment present in v1 (bank_NN.c) but
     absent in v2 (bank_NN.v2.c)  => the structurer silently discarded logic
     (e.g. effect_view_a's hardcoded redraw_window(msg_empty) eating a
     branch-dependent message selection).

Also reports ORPHAN labels (defined, never referenced) — cosmetic, not a bug,
shown only in --verbose.

Usage:
  py -3 tools/certify-v2.py                 # all 4 banks, summary + failing subs
  py -3 tools/certify-v2.py --bank 1        # one bank
  py -3 tools/certify-v2.py --verbose       # include orphan labels + per-sub detail
"""
import re, sys, argparse, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
DEC = os.path.join(HERE, "..", "decompiled")
BANKS = ["00", "01", "02", "15"]

HDR = re.compile(r'^// \$([0-9A-Fa-f]{4}) (\w+)')
GOTO = re.compile(r'\bgoto\s+(L_[0-9A-Fa-f]+)\b')
LABEL = re.compile(r'^\s*(L_[0-9A-Fa-f]+):')

# a "statement" for preservation = a line carrying real logic, not scaffold.
SCAFFOLD = re.compile(r'^\s*(\}|\{|\}\s*else\s*\{|else\s*\{|do\s*\{|'
                      r'L_[0-9A-Fa-f]+:|case\b.*:|default:|//|/\*|\*/)\s*$')
CTRL_ONLY = re.compile(r'^\s*(if|while|do|switch|for)\b')


def split_subs(path):
    """Return {name: (addr, [lines])} for each // $ADDR name function."""
    txt = open(path, encoding='utf-8').read().splitlines()
    idx = [i for i, l in enumerate(txt) if HDR.match(l)]
    out = {}
    for k, i in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(txt)
        m = HDR.match(txt[i])
        out[m.group(2)] = (m.group(1), txt[i:end])
    return out


def norm_stmt(line):
    """Strip the trailing `// $addr` provenance comment + whitespace so the same
    logical statement matches across v1/v2 regardless of address annotation."""
    line = re.sub(r'\s*//\s*\$[0-9A-Fa-f]+.*$', '', line)
    return line.strip()


def _is_restructuring(s):
    """True for statements that loop-rotation / return-folding legitimately
    move or remove (so a v1-vs-v2 delta on these is NOT data loss)."""
    return (s.startswith('} while') or s.startswith('while ') or
            s.startswith('return') or s == 'break;' or s == 'continue;')


def statements(lines, high_signal_only=False):
    """Multiset of real statements in a function body. Excludes scaffold and
    control-flow keyword lines. high_signal_only drops return/loop-tail lines,
    isolating dropped CALLS/ASSIGNMENTS (the real data-loss signal)."""
    out = collections.Counter()
    for l in lines:
        s = norm_stmt(l)
        if not s or SCAFFOLD.match(l) or CTRL_ONLY.match(l):
            continue
        if s in ('{', '}', '} else {', 'else {', 'do {'):
            continue
        if re.match(r'^goto\s+L_[0-9A-Fa-f]+;?$', s):
            continue
        # switch dispatch `case N: goto L_X;` / `default: goto L_X;` is legitimately
        # consumed by rung-5 switch inlining (the case BODY moves elsewhere) — not loss.
        if re.match(r'^(case\b.*?|default):\s*goto\s+L_[0-9A-Fa-f]+;?$', s):
            continue
        if high_signal_only and _is_restructuring(s):
            continue
        out[s] += 1
    return out


def certify_sub(lines_v2, lines_v1):
    gotos = set()
    labels = set()
    for l in lines_v2:
        for g in GOTO.findall(l):
            gotos.add(g)
        m = LABEL.match(l)
        if m:
            labels.add(m.group(1))
    dangling = sorted(gotos - labels)
    orphan = sorted(labels - gotos)
    dropped = added = collections.Counter()
    if lines_v1 is not None:
        # high-signal: dropped CALLS/ASSIGNMENTS only (exclude return/loop-tail
        # restructuring, which is legitimate and noisy).
        s2 = statements(lines_v2, high_signal_only=True)
        s1 = statements(lines_v1, high_signal_only=True)
        dropped = s1 - s2   # in v1, missing from v2 (real data loss)
        added = s2 - s1     # in v2, not in v1
    return dangling, orphan, dropped, added


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    banks = [args.bank.zfill(2)] if args.bank else BANKS

    tot = dict(subs=0, dangling=0, dropped=0, clean=0)
    for b in banks:
        v2p = os.path.join(DEC, f"bank_{b}.v2.c")
        v1p = os.path.join(DEC, f"bank_{b}.c")
        if not os.path.exists(v2p):
            print(f"[skip] {v2p} missing"); continue
        v2 = split_subs(v2p)
        v1 = split_subs(v1p) if os.path.exists(v1p) else {}
        print(f"\n=== bank {b}  ({len(v2)} subs) ===")
        for name, (addr, lines) in v2.items():
            tot["subs"] += 1
            l1 = v1[name][1] if name in v1 else None
            dangling, orphan, dropped, added = certify_sub(lines, l1)
            bad = bool(dangling) or bool(dropped)
            if dangling:
                tot["dangling"] += 1
            if dropped:
                tot["dropped"] += 1
            if not bad:
                tot["clean"] += 1
            if bad or (args.verbose and orphan):
                flags = []
                if dangling:
                    flags.append(f"DANGLING goto (non-compilable): {dangling}")
                if dropped:
                    flags.append(f"DROPPED {sum(dropped.values())} stmt vs v1: "
                                 f"{list(dropped)[:3]}")
                if added and args.verbose:
                    flags.append(f"added {sum(added.values())}: {list(added)[:2]}")
                if orphan and args.verbose:
                    flags.append(f"orphan labels: {orphan}")
                if flags:
                    print(f"  ${addr} {name}")
                    for f in flags:
                        print(f"       - {f}")

    print(f"\n=== SUMMARY ===")
    print(f"  subs certified : {tot['subs']}")
    print(f"  DANGLING goto  : {tot['dangling']}  (non-compilable subs)")
    print(f"  DROPPED stmt   : {tot['dropped']}  (data-loss vs v1)")
    print(f"  clean          : {tot['clean']}")


if __name__ == "__main__":
    main()
