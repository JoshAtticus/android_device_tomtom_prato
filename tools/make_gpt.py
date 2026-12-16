#!/usr/bin/env python3
"""
Generate repartitioned Primary & Backup GPT images for TomTom NAV5 (prato)
by shrinking 'userdata' and adding a dedicated 'system' partition (default 2048 MB).

Usage:
  python3 make_gpt.py <input_gpt_main0.bin> <output_dir> [--system-mb 2048]
"""

import argparse
import json
import os
import struct
import uuid
import zlib

SECTOR_SIZE = 512
# Linux filesystem data GUID: 0FC63DAF-8483-4772-8E79-3D69D8477DE4
LINUX_FS_GUID = uuid.UUID("0FC63DAF-8483-4772-8E79-3D69D8477DE4").bytes_le


def build_gpt_pair(orig_gpt_main: bytes, system_mb: int = 2048):
    assert len(orig_gpt_main) == 34 * SECTOR_SIZE, f"Unexpected gpt_main0 size: {len(orig_gpt_main)}"
    system_sectors = (system_mb * 1024 * 1024) // SECTOR_SIZE

    mbr = orig_gpt_main[:SECTOR_SIZE]
    hdr = bytearray(orig_gpt_main[SECTOR_SIZE : 2 * SECTOR_SIZE])
    entries = bytearray(orig_gpt_main[2 * SECTOR_SIZE : 34 * SECTOR_SIZE])

    sig, rev, hsize, orig_crc, res, my_lba, alt_lba, first_lba, last_lba = struct.unpack(
        "<8sIIIIQQQQ", hdr[:56]
    )
    assert sig == b"EFI PART", f"Bad GPT signature: {sig}"
    part_lba, num_parts, part_sz = struct.unpack("<QII", hdr[72:88])
    assert num_parts == 128 and part_sz == 128

    userdata_idx = None
    first_empty_idx = None
    for i in range(num_parts):
        off = i * part_sz
        ptype = entries[off : off + 16]
        if ptype == b"\x00" * 16:
            if first_empty_idx is None:
                first_empty_idx = i
            continue
        name = entries[off + 56 : off + 128].decode("utf-16le").rstrip("\x00")
        if name == "system":
            raise ValueError("GPT already contains a 'system' partition!")
        if name == "userdata":
            userdata_idx = i

    assert userdata_idx is not None, "userdata partition not found in GPT"
    assert first_empty_idx is not None, "No empty partition slot available in GPT"

    u_off = userdata_idx * part_sz
    u_start, u_end, u_attrs = struct.unpack("<QQQ", entries[u_off + 32 : u_off + 56])
    assert u_end <= last_lba and (last_lba - u_end) <= 2048, (
        f"Expected userdata end ({u_end}) at or near last_lba ({last_lba})"
    )
    for i in range(num_parts):
        if i == userdata_idx:
            continue
        off = i * part_sz
        if entries[off : off + 16] == b"\x00" * 16:
            continue
        p_start, p_end = struct.unpack("<QQ", entries[off + 32 : off + 48])
        assert p_end < u_start, f"Partition {i+1} ({p_start}..{p_end}) is not before userdata"

    # Carve system partition from the end of userdata, 1 MB (2048-sector) aligned
    sys_end = last_lba
    sys_start = ((sys_end - system_sectors + 1) // 2048) * 2048
    new_u_end = sys_start - 1
    assert new_u_end > u_start + (2 * 1024 * 1024 // SECTOR_SIZE), "userdata too small"

    struct.pack_into("<Q", entries, u_off + 40, new_u_end)

    s_off = first_empty_idx * part_sz
    sys_guid = uuid.uuid4().bytes_le
    sys_name = "system".encode("utf-16le").ljust(72, b"\x00")
    entries[s_off : s_off + 16] = LINUX_FS_GUID
    entries[s_off + 16 : s_off + 32] = sys_guid
    struct.pack_into("<QQQ", entries, s_off + 32, sys_start, sys_end, 0)
    entries[s_off + 56 : s_off + 128] = sys_name

    entries_crc = zlib.crc32(entries) & 0xFFFFFFFF

    pri_hdr = bytearray(hdr)
    struct.pack_into("<I", pri_hdr, 88, entries_crc)
    struct.pack_into("<I", pri_hdr, 16, 0)
    pri_crc = zlib.crc32(pri_hdr[:hsize]) & 0xFFFFFFFF
    struct.pack_into("<I", pri_hdr, 16, pri_crc)

    bak_hdr = bytearray(hdr)
    struct.pack_into("<Q", bak_hdr, 24, alt_lba)
    struct.pack_into("<Q", bak_hdr, 32, my_lba)
    struct.pack_into("<Q", bak_hdr, 72, alt_lba - 32)
    struct.pack_into("<I", bak_hdr, 88, entries_crc)
    struct.pack_into("<I", bak_hdr, 16, 0)
    bak_crc = zlib.crc32(bak_hdr[:hsize]) & 0xFFFFFFFF
    struct.pack_into("<I", bak_hdr, 16, bak_crc)

    gpt_main_out = bytes(mbr) + bytes(pri_hdr) + bytes(entries)
    gpt_backup_out = bytes(entries) + bytes(bak_hdr)

    info = {
        "userdata_idx": userdata_idx + 1,
        "userdata_start": u_start,
        "userdata_end": new_u_end,
        "userdata_mb": round((new_u_end - u_start + 1) * SECTOR_SIZE / (1024 * 1024), 1),
        "system_idx": first_empty_idx + 1,
        "system_start": sys_start,
        "system_end": sys_end,
        "system_mb": round((sys_end - sys_start + 1) * SECTOR_SIZE / (1024 * 1024), 1),
        "alt_lba": alt_lba,
        "backup_start_sector": alt_lba - 32,
    }
    return gpt_main_out, gpt_backup_out, info


def main():
    ap = argparse.ArgumentParser(description="Repartition TomTom NAV5 GPT to add a dedicated system partition")
    ap.add_argument("input_gpt", help="Path to original gpt_main0.bin from your EDL backup")
    ap.add_argument("output_dir", help="Directory to write gpt_main0_repart.bin & gpt_backup0_repart.bin")
    ap.add_argument("--system-mb", type=int, default=2048, help="Size of new system partition in MB (default: 2048)")
    args = ap.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)
    with open(args.input_gpt, "rb") as f:
        orig_gpt = f.read()

    gpt_main, gpt_backup, info = build_gpt_pair(orig_gpt, system_mb=args.system_mb)

    with open(os.path.join(args.output_dir, "gpt_main0_repart.bin"), "wb") as f:
        f.write(gpt_main)
    with open(os.path.join(args.output_dir, "gpt_backup0_repart.bin"), "wb") as f:
        f.write(gpt_backup)
    with open(os.path.join(args.output_dir, "gpt_info.json"), "w") as f:
        json.dump(info, f, indent=2)

    print("Generated repartitioned GPT:")
    print(f"  [{info['userdata_idx']:2d}] userdata: {info['userdata_start']}..{info['userdata_end']} ({info['userdata_mb']} MB)")
    print(f"  [{info['system_idx']:2d}] system:   {info['system_start']}..{info['system_end']} ({info['system_mb']} MB)")
    print(f"  Backup GPT start sector: {info['backup_start_sector']}")


if __name__ == "__main__":
    main()
