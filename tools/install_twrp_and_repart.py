#!/usr/bin/env python3
"""
All-in-one EDL script for TomTom NAV5 (prato):
  1. Patches your stock aboot.bin to bypass boot/recovery signature verification.
  2. Generates repartitioned Primary & Backup GPT (adds a 2 GB 'system' partition).
  3. Injects the TWRP ramdisk into your stock recovery.bin (preserving BootSignature).
  4. Flashes aboot, recovery (TWRP), Primary & Backup GPT, and misc_recovery.bin in one EDL session.

After running this script, reassemble your TomTom and power it on — it will boot
straight into TWRP with ADB enabled so you can run flash_lineage.py without opening the case again.

Usage:
  python3 install_twrp_and_repart.py --backup tomtom_backup --release release_files [--edl "python3 /path/to/edl.py"]
"""

import argparse
import glob
import os
import shlex
import shutil
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import make_gpt
import patch_aboot as aboot_patcher


def detect_edl_cmd(explicit: str):
    if explicit:
        return shlex.split(explicit)
    if shutil.which("edl"):
        return ["edl"]
    if os.path.exists("edl.py"):
        return [sys.executable, "edl.py"]
    sys.exit("ERROR: Could not find 'edl' on PATH or './edl.py'. Pass --edl \"python3 /path/to/edl.py\".")


def find_file(folder: str, patterns):
    for pat in patterns:
        matches = sorted(glob.glob(os.path.join(folder, pat)), reverse=True)
        if matches:
            return matches[0]
    return None


def main():
    ap = argparse.ArgumentParser(description="Unlock aboot, repartition GPT, and install TWRP in one EDL session")
    ap.add_argument("--backup", required=True, help="Path to your EDL backup folder (from backup_device.py)")
    ap.add_argument("--release", required=True, help="Path to folder containing downloaded GitHub Release files")
    ap.add_argument("--work", default="prepared_edl", help="Folder to store generated images (default: prepared_edl)")
    ap.add_argument("--system-mb", type=int, default=2048, help="System partition size in MB (default: 2048)")
    ap.add_argument("--edl", default="", help="Command to invoke bkerler/edl")
    ap.add_argument("--prepare-only", action="store_true", help="Generate images without flashing")
    args = ap.parse_args()

    # Locate required inputs
    stock_aboot = os.path.join(args.backup, "aboot.bin")
    stock_gpt = os.path.join(args.backup, "gpt_main0.bin")
    stock_recovery = os.path.join(args.backup, "recovery.bin")
    twrp_rd = find_file(args.release, ["twrp-*-ramdisk-recovery.img", "ramdisk-recovery.img"])
    misc_rec = find_file(args.release, ["misc_recovery.bin"])

    for label, p in [
        ("backup aboot.bin", stock_aboot),
        ("backup gpt_main0.bin", stock_gpt),
        ("backup recovery.bin", stock_recovery),
        ("TWRP ramdisk-recovery.img", twrp_rd),
    ]:
        if not p or not os.path.exists(p):
            sys.exit(f"ERROR: Missing {label} (checked: {p})")

    os.makedirs(args.work, exist_ok=True)

    print("=== Step 1/3: Patching aboot.bin ===")
    patched_aboot = os.path.join(args.work, "aboot_patched.bin")
    aboot_patcher.patch_aboot(stock_aboot, patched_aboot)

    print("\n=== Step 2/3: Generating repartitioned GPT ===")
    with open(stock_gpt, "rb") as f:
        gpt_main, gpt_bak, info = make_gpt.build_gpt_pair(f.read(), system_mb=args.system_mb)
    gpt_main_path = os.path.join(args.work, "gpt_main0_repart.bin")
    gpt_bak_path = os.path.join(args.work, "gpt_backup0_repart.bin")
    with open(gpt_main_path, "wb") as f:
        f.write(gpt_main)
    with open(gpt_bak_path, "wb") as f:
        f.write(gpt_bak)
    print(f"  userdata: {info['userdata_mb']} MB | system: {info['system_mb']} MB | backup_sector: {info['backup_start_sector']}")

    print("\n=== Step 3/3: Injecting TWRP ramdisk into recovery.bin ===")
    twrp_img = os.path.join(args.work, "twrp_injected.img")
    subprocess.check_call([
        sys.executable,
        os.path.join(SCRIPT_DIR, "inject_boot.py"),
        stock_recovery,
        twrp_rd,
        twrp_img,
        "--patch-adb",
    ])

    # Generate misc_recovery.bin if not provided
    if not misc_rec:
        misc_rec = os.path.join(args.work, "misc_recovery.bin")
        buf = bytearray(1048576)
        buf[:14] = b"boot-recovery\x00"
        with open(misc_rec, "wb") as f:
            f.write(buf)

    if args.prepare_only:
        print(f"\nPrepared all images in '{args.work}'. Skipping flash (--prepare-only).")
        return

    edl_cmd = detect_edl_cmd(args.edl)
    print("\n" + "=" * 60)
    print("READY TO FLASH VIA EDL (this will repartition userdata!):")
    print(f"  1. aboot    <- {patched_aboot}")
    print(f"  2. recovery <- {twrp_img}")
    print(f"  3. sector 0 <- {gpt_main_path}")
    print(f"  4. sector {info['backup_start_sector']} <- {gpt_bak_path}")
    print(f"  5. misc     <- {misc_rec}")
    print("=" * 60)
    ans = input("Make sure your backup is safe and the TomTom is in EDL 9008 mode. Type 'yes' to continue: ").strip().lower()
    if ans != "yes":
        sys.exit("Aborted by user.")

    steps = [
        ["w", "aboot", patched_aboot],
        ["w", "recovery", twrp_img],
        ["ws", "0", gpt_main_path],
        ["ws", str(info["backup_start_sector"]), gpt_bak_path],
        ["w", "misc", misc_rec],
    ]
    for s in steps:
        cmd = edl_cmd + s
        print("\n>", " ".join(cmd))
        subprocess.check_call(cmd)

    print("\nDone! Disconnect USB, reconnect battery/screen, reassemble your TomTom, and power it on.")
    print("It will boot straight into TWRP. Next, run flash_lineage.py over USB ADB!")


if __name__ == "__main__":
    main()
