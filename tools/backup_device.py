#!/usr/bin/env python3
"""
Full EDL backup helper for TomTom NAV5 devices.

Wraps bkerler/edl to dump all partitions with --genxml and verifies that every
critical partition needed to unlock or restore to stock was backed up cleanly.

Usage:
  python3 backup_device.py [--edl "python3 /path/to/edl.py"] [--out tomtom_backup]
"""

import argparse
import os
import shlex
import shutil
import subprocess
import sys

CRITICAL_FILES = [
    ("gpt_main0.bin", 17408),
    ("gpt_backup0.bin", 16384),
    ("aboot.bin", 65536),
    ("boot.bin", 1048576),
    ("recovery.bin", 1048576),
    ("misc.bin", 65536),
    ("rawprogram0.xml", 500),
]


def detect_edl_cmd(explicit: str):
    if explicit:
        return shlex.split(explicit)
    if shutil.which("edl"):
        return ["edl"]
    if os.path.exists("edl.py"):
        return [sys.executable, "edl.py"]
    sys.exit("ERROR: Could not find 'edl' on PATH or './edl.py'. Pass --edl \"python3 /path/to/edl.py\".")


def main():
    ap = argparse.ArgumentParser(description="Make a verified full EDL backup of your TomTom NAV5")
    ap.add_argument("--edl", default="", help="Command to invoke bkerler/edl (default: auto-detect 'edl' or './edl.py')")
    ap.add_argument("--out", default="tomtom_backup", help="Backup output folder (default: tomtom_backup)")
    args = ap.parse_args()

    edl_cmd = detect_edl_cmd(args.edl)
    if os.path.exists(args.out) and os.listdir(args.out):
        sys.exit(f"ERROR: Output folder '{args.out}' already exists and is not empty. Choose a new --out folder.")

    os.makedirs(args.out, exist_ok=True)
    print(f"Dumping all partitions to '{args.out}' (this takes several minutes because userdata is ~15 GB)...")
    print("Make sure your TomTom is in Qualcomm EDL 9008 mode.\n")

    cmd = edl_cmd + ["rl", args.out, "--genxml"]
    print(">", " ".join(cmd))
    subprocess.check_call(cmd)

    print("\nVerifying critical backup files...")
    ok = True
    for name, min_sz in CRITICAL_FILES:
        p = os.path.join(args.out, name)
        if not os.path.exists(p):
            print(f"  [MISSING] {name}")
            ok = False
        elif os.path.getsize(p) < min_sz:
            print(f"  [TOO SMALL] {name} ({os.path.getsize(p)} bytes)")
            ok = False
        else:
            print(f"  [OK] {name} ({os.path.getsize(p):,} bytes)")

    if not ok:
        sys.exit("\nERROR: Backup verification failed! Do NOT flash anything until you have a complete backup.")

    print(f"\nBackup verified! Keep '{args.out}' safe in at least two places before flashing anything.")


if __name__ == "__main__":
    main()
