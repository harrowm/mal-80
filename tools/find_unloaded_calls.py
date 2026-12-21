#!/usr/bin/env python3
"""Find all CALLs to unloaded territory (>= first_unloaded) in arcbomb CMD files."""
import os

def load_cmd(path):
    with open(path, 'rb') as f:
        raw = f.read()
    mem = bytearray(65536)
    loaded = set()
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
            for j in range(len(chunk)):
                if addr + j < 65536:
                    loaded.add(addr + j)
        elif rt == 0x02:
            i += 2; break
        elif rt == 0x05:
            if i >= len(raw): break
            ln = raw[i]; i += 1 + ln
        else:
            break
    return mem, loaded

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
mem = bytearray(65536)
all_loaded = set()
for fname in ['arcbomb1.cmd', 'arcbomb2.cmd']:
    path = os.path.join(root, fname)
    if os.path.exists(path):
        m, lo = load_cmd(path)
        for a in range(0x4000, 0x10000):
            if a in lo:
                mem[a] = m[a]
                all_loaded.add(a)

max_loaded = max(all_loaded) if all_loaded else 0
print(f"Loaded range: 0x{min(all_loaded):04X} - 0x{max_loaded:04X}")
print(f"Unloaded territory starts at: 0x{max_loaded+1:04X}")

# Find all CALL nn (0xCD), JP nn (0xC3) to addresses above max_loaded
print("\nCALLs / JPs to unloaded territory (>= 0x{:04X}):".format(max_loaded+1))
found = []
for addr in sorted(all_loaded):
    if addr + 2 not in all_loaded: continue
    b = mem[addr]
    if b in (0xCD, 0xC3, 0xC4, 0xCC, 0xC2, 0xCA, 0xD2, 0xDA, 0xD4, 0xDC, 0xE2, 0xE4, 0xEA, 0xEC, 0xF2, 0xF4, 0xFA, 0xFC):
        target = mem[addr+1] | (mem[addr+2] << 8)
        if target > max_loaded and target >= 0x4000:
            found.append((addr, b, target))

for addr, op, target in found:
    op_name = {0xCD:'CALL', 0xC3:'JP', 0xC4:'CALL NZ', 0xCC:'CALL Z',
               0xC2:'JP NZ', 0xCA:'JP Z', 0xD2:'JP NC', 0xDA:'JP C',
               0xD4:'CALL NC', 0xDC:'CALL C'}.get(op, f'op={op:#04x}')
    print(f"  0x{addr:04X}: {op_name} 0x{target:04X}  (target has mem=[{mem[target]:02X},{mem[target+1]:02X}])")

# Also look for any CALL or JP to ROM addresses 0x0000-0x3FFF (might be intentional)
print("\nCALLs to low ROM area (0x0000-0x003F) from game code:")
for addr in sorted(all_loaded):
    if addr + 2 not in all_loaded: continue
    b = mem[addr]
    if b == 0xCD:
        target = mem[addr+1] | (mem[addr+2] << 8)
        if target < 0x0060:
            print(f"  0x{addr:04X}: CALL 0x{target:04X}")
