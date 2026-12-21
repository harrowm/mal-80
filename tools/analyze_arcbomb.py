#!/usr/bin/env python3
"""Analyze arcbomb CMD files to find keyboard input routines.
Uses z80dasm for disassembly — requires z80dasm on PATH.

Usage:
  python3 tools/analyze_arcbomb.py [file1.cmd] [file2.cmd] ...
  Default: arcbomb1.cmd arcbomb2.cmd
"""

import sys
import os
import subprocess
import tempfile

Z80DASM = 'z80dasm'
CONTEXT = 48  # bytes before/after each find to disassemble


def load_cmd(path):
    """Parse a CMD file into a 64KB memory image.
    Uses the same parser logic as analyze_calls.py / analyze_svc_calls.py.
    Returns (mem: bytearray, exec_addr: int|None, loaded_ranges: list of (lo,hi))
    """
    with open(path, 'rb') as f:
        raw = f.read()

    mem = bytearray(65536)
    loaded_ranges = []
    exec_addr = None
    i = 0

    while i < len(raw):
        rt = raw[i]; i += 1
        if rt == 0x01:  # load record
            if i + 2 >= len(raw):
                if exec_addr is not None: break
                break
            ln = raw[i]; i += 1
            addr = raw[i] | (raw[i+1] << 8); i += 2
            cnt = (ln - 2) if ln > 0 else 254
            cnt = max(cnt, 0)
            chunk = raw[i:i+cnt]; i += cnt
            mem[addr:addr+len(chunk)] = chunk
            if cnt > 0:
                loaded_ranges.append((addr, addr + cnt - 1))
        elif rt == 0x02:  # exec record
            if i + 1 >= len(raw): break
            exec_addr = raw[i] | (raw[i+1] << 8)
            i += 2
            break  # last exec wins — ignore trailing garbage
        elif rt == 0x05:  # module name record: length byte + payload
            if i >= len(raw): break
            ln = raw[i]; i += 1 + ln
        else:
            if exec_addr is not None: break  # trailing garbage after exec
            break

    return mem, exec_addr, loaded_ranges


def disasm(mem, start, end):
    """Disassemble mem[start:end] using z80dasm with --origin=start."""
    chunk = bytes(mem[start:end])
    with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as tmp:
        tmp.write(chunk)
        tmp_path = tmp.name
    try:
        cmd = [Z80DASM, '-a', '-l', '-t', f'--origin={hex(start)}', tmp_path]
        result = subprocess.run(cmd, capture_output=True, text=True)
        out = result.stdout
        if result.stderr:
            out += '\n; STDERR: ' + result.stderr.strip()
        return out
    finally:
        os.unlink(tmp_path)


def find_interesting(mem):
    """Find addresses of keyboard reads and $KEY/$KBD calls."""
    finds = []
    code_start = 0x4000

    for addr in range(code_start, 0xFFFF - 2):
        b = mem[addr]
        # LD A,(0x38xx) — direct keyboard matrix read
        if b == 0x3A:
            nn = mem[addr+1] | (mem[addr+2] << 8)
            if 0x3800 <= nn <= 0x3BFF:
                row = nn & 0xFF
                label = {0x01:"row0(@ABCDEFG)", 0x02:"row1(HIJKLMNO)",
                         0x04:"row2(PQRSTUVW)", 0x08:"row3(XYZ)",
                         0x10:"row4(01234567)", 0x20:"row5(89:;,-./)",
                         0x40:"row6(ENT/CLR/BRK/arrows/SPC)", 0x80:"row7(SHIFT)",
                         0xFF:"all-rows"}.get(row, f"sel={row:#04x}")
                finds.append((addr, f"LD A,(0x{nn:04X}) ; KB {label}"))

        # CALL 0x0049 — ROM $KEY (blocking wait-for-key)
        if b == 0xCD and mem[addr+1] == 0x49 and mem[addr+2] == 0x00:
            finds.append((addr, "CALL 0x0049 ; ROM $KEY"))

        # CALL 0x002B — ROM $KBD (non-blocking key scan)
        if b == 0xCD and mem[addr+1] == 0x2B and mem[addr+2] == 0x00:
            finds.append((addr, "CALL 0x002B ; ROM $KBD"))

    return finds


def main():
    files = sys.argv[1:] if len(sys.argv) > 1 else ['arcbomb1.cmd', 'arcbomb2.cmd']

    combined_mem = bytearray(65536)

    for path in files:
        if not os.path.exists(path):
            print(f"Not found: {path}")
            continue
        mem, exec_addr, ranges = load_cmd(path)
        print(f"=== {os.path.basename(path)} ===")
        print(f"  Exec addr: 0x{exec_addr:04X}" if exec_addr else "  No exec addr")
        for lo, hi in ranges:
            print(f"  Loaded: 0x{lo:04X}–0x{hi:04X}  ({hi-lo+1} bytes)")
        # Merge into combined image (later files win on overlap)
        for a in range(0x4000, 0x10000):
            if mem[a] != 0:
                combined_mem[a] = mem[a]
        print()

    finds = find_interesting(combined_mem)

    print(f"=== Found {len(finds)} keyboard-related locations ===")
    for addr, desc in finds:
        print(f"  0x{addr:04X}  {desc}")
    print()

    # Deduplicate overlapping regions before disassembling
    regions = []
    for addr, _ in finds:
        lo = max(0x4000, addr - CONTEXT)
        hi = min(0xFFFF, addr + CONTEXT)
        # Merge with last region if overlapping
        if regions and lo <= regions[-1][1] + 4:
            regions[-1] = (regions[-1][0], max(regions[-1][1], hi))
        else:
            regions.append([lo, hi])

    for lo, hi in regions:
        print(f"{'='*60}")
        print(f"Disassembly 0x{lo:04X}–0x{hi:04X}")
        print(f"{'='*60}")
        # Mark which addresses in this range are interesting
        interesting = {addr: desc for addr, desc in finds if lo <= addr <= hi}
        asm = disasm(combined_mem, lo, hi + 1)
        # Annotate lines that correspond to interesting addresses
        for line in asm.splitlines():
            addr_mark = None
            for iaddr in interesting:
                label = f'{iaddr:04x}'.lower()
                if label in line.lower()[:20]:
                    addr_mark = interesting[iaddr]
                    break
            if addr_mark:
                print(f"{line}   ; *** {addr_mark}")
            else:
                print(line)
        print()


if __name__ == '__main__':
    main()
