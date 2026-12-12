#!/usr/bin/env python3
"""
Pure-Python bootloader patcher for unfused TomTom NAV5 (APQ8009 / ARMv7) aboot.bin.

Locates the "boot_verifier: Signature decrypt failed" error string in the ELF32 PT_LOAD
segment, finds the ARMv7 movw/movt cross-reference that loads its address, verifies the
immediately preceding conditional branch (beq, 0x0Axxxxxx), and patches it to an
unconditional branch (b, 0xEAxxxxxx) so aboot accepts modified boot/recovery ramdisks.

Zero external dependencies (no Ghidra or capstone required).
"""

import argparse
import struct
import sys


def decode_movw_movt(word: int):
    op = word & 0x0FF00000
    if op in (0x03000000, 0x03400000):
        rd = (word >> 12) & 0xF
        imm16 = (((word >> 16) & 0xF) << 12) | (word & 0xFFF)
        return ("movw" if op == 0x03000000 else "movt", rd, imm16)
    return None


def find_pt_load(data: bytes):
    if data[:4] != b"\x7fELF" or data[4] != 1 or data[5] != 1:
        raise ValueError("Input is not a 32-bit little-endian ELF binary")
    e_phoff = struct.unpack("<I", data[28:32])[0]
    e_phentsize, e_phnum = struct.unpack("<HH", data[42:46])
    for i in range(e_phnum):
        poff = e_phoff + i * e_phentsize
        p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz = struct.unpack(
            "<6I", data[poff : poff + 24]
        )
        if p_type == 1:  # PT_LOAD
            return p_offset, p_vaddr, p_filesz
    raise ValueError("No PT_LOAD program header found in ELF")


def patch_aboot(in_path: str, out_path: str) -> bool:
    with open(in_path, "rb") as f:
        data = bytearray(f.read())

    load_off, load_vaddr, load_fsz = find_pt_load(data)
    print(f"ELF PT_LOAD: file_offset={hex(load_off)}, vaddr={hex(load_vaddr)}, size={hex(load_fsz)}")

    needle = b"Signature decrypt failed"
    s_off = data.find(needle, load_off, load_off + load_fsz)
    if s_off == -1:
        raise RuntimeError("Could not find 'Signature decrypt failed' string in aboot")

    # Walk back to start of null-terminated C string
    c_start = data.rfind(b"\x00", load_off, s_off) + 1
    c_end = data.find(b"\x00", s_off)
    c_str = data[c_start:c_end].decode(errors="replace")
    s_va = load_vaddr + (c_start - load_off)
    lo, hi = s_va & 0xFFFF, (s_va >> 16) & 0xFFFF
    print(f"Found string at {hex(c_start)} (VA {hex(s_va)}): {c_str!r}")

    # Find ARM movw/movt pair loading s_va
    xref_off = None
    for off in range(load_off, load_off + load_fsz - 24, 4):
        w = struct.unpack("<I", data[off : off + 4])[0]
        dec = decode_movw_movt(w)
        if dec and dec[0] == "movw" and dec[2] == lo:
            rd = dec[1]
            for k in range(1, 6):
                w2 = struct.unpack("<I", data[off + 4 * k : off + 4 * k + 4])[0]
                if decode_movw_movt(w2) == ("movt", rd, hi):
                    xref_off = off
                    break
            if xref_off is not None:
                break

    if xref_off is None:
        raise RuntimeError(f"Could not find ARM movw/movt xref to {hex(s_va)}")

    xref_va = load_vaddr + (xref_off - load_off)
    print(f"Found xref at file {hex(xref_off)} (VA {hex(xref_va)})")

    # Scan backwards up to 8 instructions for the signature-check branch (beq -> 0x0Axxxxxx)
    branch_off = None
    already_patched = False
    for step in range(1, 9):
        b_off = xref_off - 4 * step
        word = struct.unpack("<I", data[b_off : b_off + 4])[0]
        top_byte = (word >> 24) & 0xFF
        if top_byte == 0x0A:  # ARM BEQ
            branch_off = b_off
            break
        if top_byte == 0xEA:  # ARM B (already patched)
            branch_off = b_off
            already_patched = True
            break

    if branch_off is None:
        raise RuntimeError("Could not find conditional branch (beq) before error string")

    orig_word = struct.unpack("<I", data[branch_off : branch_off + 4])[0]
    b_va = load_vaddr + (branch_off - load_off)
    s24 = orig_word & 0xFFFFFF
    if s24 & 0x800000:
        s24 -= 0x1000000
    target_va = b_va + 8 + (s24 << 2)

    if already_patched:
        print(f"Already patched at file {hex(branch_off)} (VA {hex(b_va)}): b {hex(target_va)} ({orig_word:08x})")
    else:
        data[branch_off + 3] = 0xEA
        new_word = struct.unpack("<I", data[branch_off : branch_off + 4])[0]
        print(f"Patched file {hex(branch_off)} (VA {hex(b_va)}): beq {hex(target_va)} ({orig_word:08x}) -> b {hex(target_va)} ({new_word:08x})")

    with open(out_path, "wb") as f:
        f.write(data)
    print(f"Wrote {out_path} ({len(data)} bytes)")
    return True


def main():
    ap = argparse.ArgumentParser(description="Patch TomTom NAV5 aboot.bin to bypass boot/recovery signature check")
    ap.add_argument("input", help="Path to stock aboot.bin from your EDL backup")
    ap.add_argument("output", help="Path to write patched aboot_patched.bin")
    args = ap.parse_args()
    try:
        patch_aboot(args.input, args.output)
    except Exception as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
