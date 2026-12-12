#!/usr/bin/env python3
"""
Restore a TomTom NAV5 device back to 100% stock firmware from your EDL backup.

Restores Primary & Backup GPT, aboot, boot, recovery, misc, cache, and (by default) userdata.

Usage:
  python3 restore_stock.py --backup tomtom_backup [--edl "python3 /path/to/edl.py"] [--skip-userdata]
"""

import argparse
import os
import shlex
import shutil
import struct
import subprocess
import sys


def detect_edl_cmd(explicit: str):
    if explicit:
        return shlex.split(explicit)
    if shutil.which("edl"):
        return ["edl"]
    if os.path.exists("edl.py"):
        return [sys.executable, "edl.py"]
    sys.exit("ERROR: Could not find 'edl' on PATH or './edl.py'. Pass --edl \"python3 /path/to/edl.py\".")


def get_backup_gpt_sector(gpt_main_path: str) -> int:
    with open(gpt_main_path, "rb") as f:
        hdr = f.read(1024)[512:]
    sig, rev, hsize, crc, res, my_lba, alt_lba = struct.unpack("<8sIIIIQQ", hdr[:40])
    assert sig == b"EFI PART", f"Invalid GPT header in {gpt_main_path}"
    return alt_lba - 32


def main():
    ap = argparse.ArgumentParser(description="Restore TomTom NAV5 back to stock OS from EDL backup")
    ap.add_argument("--backup", required=True, help="Path to your original EDL backup folder")
    ap.add_argument("--edl", default="", help="Command to invoke bkerler/edl")
    ap.add_argument("--skip-userdata", action="store_true", help="Skip flashing userdata.bin (faster, only restores GPT/boot/recovery/aboot)")
    args = ap.parse_args()

    edl_cmd = detect_edl_cmd(args.edl)
    gpt_main = os.path.join(args.backup, "gpt_main0.bin")
    gpt_bak = os.path.join(args.backup, "gpt_backup0.bin")
    aboot = os.path.join(args.backup, "aboot.bin")
    boot = os.path.join(args.backup, "boot.bin")
    recovery = os.path.join(args.backup, "recovery.bin")
    misc = os.path.join(args.backup, "misc.bin")
    cache = os.path.join(args.backup, "cache.bin")
    userdata = os.path.join(args.backup, "userdata.bin")

    required = [gpt_main, gpt_bak, aboot, boot, recovery, misc]
    if not args.skip_userdata:
        required.append(userdata)
    for p in required:
        if not os.path.exists(p):
            sys.exit(f"ERROR: Missing required backup file: {p}")

    bak_sector = get_backup_gpt_sector(gpt_main)

    print("=" * 60)
    print("RESTORE TO STOCK TOMTOM FIRMWARE VIA EDL:")
    print(f"  - Primary GPT (sector 0)           <- {gpt_main}")
    print(f"  - Backup GPT  (sector {bak_sector}) <- {gpt_bak}")
    print(f"  - aboot, boot, recovery, misc      <- {args.backup}")
    if os.path.exists(cache):
        print(f"  - cache                            <- {cache}")
    if not args.skip_userdata:
        print(f"  - userdata (~15 GB, takes ~10 min) <- {userdata}")
    print("=" * 60)
    ans = input("Make sure your TomTom is in EDL 9008 mode. Type 'yes' to restore stock firmware: ").strip().lower()
    if ans != "yes":
        sys.exit("Aborted by user.")

    steps = [
        ["ws", "0", gpt_main],
        ["ws", str(bak_sector), gpt_bak],
        ["w", "aboot", aboot],
        ["w", "boot", boot],
        ["w", "recovery", recovery],
        ["w", "misc", misc],
    ]
    if os.path.exists(cache):
        steps.append(["w", "cache", cache])
    if not args.skip_userdata:
        steps.append(["w", "userdata", userdata])

    for s in steps:
        cmd = edl_cmd + s
        print("\n>", " ".join(cmd))
        subprocess.check_call(cmd)

    print("\nStock TomTom firmware restored! Disconnect USB, reconnect battery, and power on.")


if __name__ == "__main__":
    main()
