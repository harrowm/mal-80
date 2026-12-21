#!/usr/bin/env python3
"""Disassemble specific regions from combined arcbomb CMD files using z80dasm."""
import os, subprocess, tempfile, sys

def load_cmd(path):
    with open(path, 'rb') as f:
        raw = f.read()
    mem = bytearray(65536)
    i = 0
    while i < len(raw):
        rt = raw[i]; i += 1
        if rt == 0x01:
            if i + 2 >= len(raw): break
            ln = raw[i]; i += 1
            addr = raw[i] | (raw[i+1] << 8); i += 2
            cnt = (ln - 2) if ln > 0 else 254
            cnt = max(cnt, 0)
            chunk = raw[i:i+cnt]; i += cnt
            mem[addr:addr+len(chunk)] = chunk
        elif rt == 0x02:
            i += 2; break
        elif rt == 0x05:
            if i >= len(raw): break
            ln = raw[i]; i += 1 + ln
        else:
            break
    return mem

def disasm(mem, start, end):
    chunk = bytes(mem[start:end])
    with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as tmp:
        tmp.write(chunk)
        tmp_path = tmp.name
    try:
        r = subprocess.run(
            ['z80dasm', '-a', '-l', '-t', f'--origin={hex(start)}', tmp_path],
            capture_output=True, text=True)
        return r.stdout
    finally:
        os.unlink(tmp_path)

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
mem = bytearray(65536)
for fname in ['arcbomb1.cmd', 'arcbomb2.cmd']:
    path = os.path.join(root, fname)
    if os.path.exists(path):
        m = load_cmd(path)
        for a in range(0x4000, 0x10000):
            if m[a]:
                mem[a] = m[a]

regions = [
    (0x6410, 0x6490, "key-scan routine 0x6425"),
    (0x6490, 0x6570, "0x64ca caller"),
    (0x6350, 0x6412, "0x6355 support"),
    (0x641b, 0x6430, "0x641b cursor/init"),
    (0x6135, 0x61D0, "0x6135 name-entry outer loop"),
]

if len(sys.argv) >= 3:
    # Accept explicit range from command line: start end
    regions = [(int(sys.argv[1], 16), int(sys.argv[2], 16), "custom range")]

for start, end, label in regions:
    print(f"\n{'='*60}")
    print(f"=== {label}  [0x{start:04X}–0x{end:04X}]")
    print(f"{'='*60}")
    print(disasm(mem, start, end))
