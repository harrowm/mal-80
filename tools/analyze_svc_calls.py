#!/usr/bin/env python3
"""Analyze SVC (RST 28h) and keyboard reads in a CMD file."""
import sys

def load_cmd(path):
    with open(path, "rb") as f:
        raw = f.read()
    mem = bytearray(65536)
    i = 0
    exec_addr = None
    while i < len(raw):
        rt = raw[i]; i += 1
        if rt == 0x01:
            if i + 2 >= len(raw):
                break
            ln = raw[i]; i += 1
            addr = raw[i] | (raw[i+1] << 8); i += 2
            cnt = (ln - 2) if ln > 0 else 254
            cnt = max(cnt, 0)
            chunk = raw[i:i+cnt]; i += cnt
            mem[addr:addr+len(chunk)] = chunk
        elif rt == 0x02:
            exec_addr = raw[i] | (raw[i+1] << 8)
            break
        elif rt == 0x05:
            if i >= len(raw):
                break
            ln = raw[i]; i += 1 + ln
        else:
            break
    return mem, exec_addr

path = sys.argv[1]
mem, exec_addr = load_cmd(path)
if exec_addr:
    print(f"Exec: 0x{exec_addr:04X}")

# Find loaded range
lo, hi = 0xFFFF, 0
for a in range(0x4000, 0xFFFF):
    if mem[a] != 0:
        lo = min(lo, a)
        hi = max(hi, a)
print(f"Code spans 0x{lo:04X} - 0x{hi:04X}")

# RST 28h (0xEF) = SVC calls
SVC_NAMES = {0x1A: "@CLOSE", 0x1C: "@OPEN", 0x21: "@READ", 0x26: "@LOAD"}
print("\nSVC calls (RST 28h):")
for a in range(lo, hi+1):
    if mem[a] == 0xEF:
        svc = mem[a+1]
        name = SVC_NAMES.get(svc, f"0x{svc:02X}")
        # show bytes before (likely LD HL,xx before the RST)
        ctx_before = " ".join(f"{mem[a+j]:02X}" for j in range(-6, 0))
        ctx_after  = " ".join(f"{mem[a+j]:02X}" for j in range(0, 4))
        print(f"  0x{a:04X}: {ctx_before} | {ctx_after}  -> {name}")

# Direct keyboard reads: LD A,(0x38xx)
print("\nDirect keyboard reads LD A,(0x38xx):")
for a in range(lo, hi+1):
    if mem[a] == 0x3A:
        addr2 = mem[a+1] | (mem[a+2] << 8)
        if 0x3800 <= addr2 <= 0x3BFF:
            row_bits = addr2 & 0xFF
            rows = [i for i in range(8) if row_bits & (1 << i)]
            print(f"  0x{a:04X}: LD A,(0x{addr2:04X}) rows={rows}")

# Also check for: LD A,(HL) loops where HL might be keyboard
# Look for sequences that load HL = 0x38xx
print("\nLD HL,0x38xx:");
for a in range(lo, hi+1):
    if mem[a] == 0x21:  # LD HL,nn
        addr2 = mem[a+1] | (mem[a+2] << 8)
        if 0x3800 <= addr2 <= 0x3BFF:
            print(f"  0x{a:04X}: LD HL,0x{addr2:04X}")
