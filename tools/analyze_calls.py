#!/usr/bin/env python3
import sys
from collections import Counter

path = sys.argv[1]
with open(path, "rb") as f:
    data = f.read()

# Parse CMD format: load records into a memory image.
# Mirrors the fixed C++ parser: stop at exec record but don't break early
# on truncated trailing garbage if we already have exec.
mem = bytearray(65536)
loaded_ranges = []
i = 0
exec_addr = None
while i < len(data):
    if i >= len(data): break
    rec_type = data[i]; i += 1
    if rec_type == 0x01:  # load record
        if i+2 >= len(data):
            if exec_addr is not None: break  # graceful truncation
            break
        length = data[i]; i += 1
        addr   = data[i] | (data[i+1] << 8); i += 2
        count  = (length - 2) if length > 0 else 254
        count  = max(count, 0)
        chunk  = data[i:i+count]; i += count
        mem[addr:addr+len(chunk)] = chunk
        if count > 0:
            loaded_ranges.append((addr, addr+count-1))
    elif rec_type == 0x02:  # exec record
        if i+1 >= len(data): break
        exec_addr = data[i] | (data[i+1] << 8)
        print(f"Exec addr: 0x{exec_addr:04X}")
        break  # done — ignore any trailing garbage
    elif rec_type == 0x05:  # name record: length byte + payload
        if i >= len(data): break
        ln = data[i]; i += 1 + ln  # skip length + payload bytes
    else:
        if exec_addr is not None: break  # trailing garbage after exec
        break

print(f"Loaded ranges ({len(loaded_ranges)}):")
for lo, hi in loaded_ranges:
    print(f"  0x{lo:04X} - 0x{hi:04X}  ({hi-lo+1} bytes)")

# Find all CALL nn (0xCD) where target >= 0x4000 and first 4 bytes are 0x00
calls_to_zero = []
for addr in range(0, 65533):
    if mem[addr] == 0xCD:
        target = mem[addr+1] | (mem[addr+2] << 8)
        if target >= 0x4000 and mem[target] == 0x00 and mem[target+1] == 0x00:
            calls_to_zero.append((addr, target))

print(f"\nCALL instructions into zero-filled (unloaded LDOS) territory:")
targets = Counter(t for _, t in calls_to_zero)
for target, count in sorted(targets.items(), key=lambda x: -x[1])[:20]:
    callers = [a for a, t in calls_to_zero if t == target][:5]
    print(f"  target 0x{target:04X}  ({count}x)  callers: {[hex(c) for c in callers]}")

# Also show all direct-scan reads of 0x3800 keyboard area (LD A,(nn) = 0x3A)
kbscans = []
for addr in range(0, 65534):
    if mem[addr] == 0x3A:  # LD A,(nn)
        nn = mem[addr+1] | (mem[addr+2] << 8)
        if 0x3800 <= nn <= 0x3BFF:
            kbscans.append((addr, nn))
print(f"\nDirect keyboard matrix reads (LD A,(0x38xx)):")
for addr, nn in kbscans[:20]:
    print(f"  0x{addr:04X}: LD A,(0x{nn:04X})")

# IN A,(n) port reads (keyboard can also be read via port in some configs)
in_reads = []
for addr in range(0, 65535):
    if mem[addr] == 0xDB:  # IN A,(n)
        port = mem[addr+1]
        in_reads.append((addr, port))
if in_reads:
    print(f"\nIN A,(port) instructions:")
    for addr, port in in_reads[:10]:
        print(f"  0x{addr:04X}: IN A,(0x{port:02X})")
