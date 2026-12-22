"""Rebuild NA1 PRG+CHR from the committed disassembly's byte comments; diff against a candidate .nes."""
import hashlib, re, sys
from pathlib import Path

asm = Path(__file__).resolve().parents[1] / "source" / "1-asm-6502"
cand = Path(sys.argv[1]).read_bytes()
prg = bytearray(16 * 0x4000)
seen = bytearray(len(prg))
pat = re.compile(r";\s*([0-9A-Fa-f]{1,5}):\s+((?:[0-9a-f]{2}\s?)+)\s*$")
for n in range(16):
    for line in (asm / f"bank_{n:02d}.asm").read_text(encoding="utf-8", errors="replace").splitlines():
        m = pat.search(line)
        if not m:
            continue
        off = int(m.group(1), 16)
        for i, h in enumerate(m.group(2).split()):
            if off + i < len(prg):
                prg[off + i] = int(h, 16)
                seen[off + i] = 1
chr_ = (asm / "chr_rom.bin").read_bytes()
print("covered PRG bytes:", sum(seen), "of", len(prg), "| chr", len(chr_))
body = cand[16:]
cprg, cchr = body[:len(prg)], body[len(prg):]
diffs = [i for i in range(len(prg)) if seen[i] and prg[i] != cprg[i]]
print("PRG diffs (covered bytes):", len(diffs))
banks = {}
for i in diffs:
    banks[i // 0x4000] = banks.get(i // 0x4000, 0) + 1
print("by bank:", dict(sorted(banks.items())))
print("first diffs:", [(hex(i), hex(prg[i]), hex(cprg[i])) for i in diffs[:10]])
print("CHR equal:", chr_ == cchr, len(cchr))
hdr = cand[:16]
if all(seen):
    print("rebuilt sha1 w/ candidate header:", hashlib.sha1(hdr + bytes(prg) + chr_).hexdigest())
