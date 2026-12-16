#!/usr/bin/env python3
"""
Flash LineageOS onto a repartitioned TomTom NAV5 (prato) over ADB while booted in TWRP.

Steps performed:
  1. Verifies the device is connected in TWRP recovery mode via ADB.
  2. Formats the new 'system' and resized 'userdata' partitions as ext4.
  3. Pushes and streams system.img.gz to /dev/block/platform/soc.0/by-name/system.
  4. Injects the LineageOS boot ramdisk into your backup's boot.bin (preserving BootSignature)
     and flashes it to /dev/block/platform/soc.0/by-name/boot.
  5. Clears 'misc' (so it boots Android instead of TWRP) and reboots into LineageOS.

Usage:
  python3 flash_lineage.py --backup tomtom_backup --release release_files
"""

import argparse
import glob
import os
import shutil
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def find_file(folder: str, patterns):
    for pat in patterns:
        matches = sorted(glob.glob(os.path.join(folder, pat)), reverse=True)
        if matches:
            return matches[0]
    return None


def adb(args_list, check=True):
    env = os.environ.copy()
    env["MSYS_NO_PATHCONV"] = "1"
    cmd = ["adb"] + args_list
    print(">", " ".join(cmd))
    return subprocess.run(cmd, env=env, check=check)


def adb_output(args_list) -> str:
    env = os.environ.copy()
    env["MSYS_NO_PATHCONV"] = "1"
    return subprocess.check_output(["adb"] + args_list, env=env).decode(errors="replace").strip()


def main():
    ap = argparse.ArgumentParser(description="Flash LineageOS onto TomTom NAV5 via TWRP ADB")
    ap.add_argument("--backup", required=True, help="Path to your EDL backup folder (needs boot.bin)")
    ap.add_argument("--release", required=True, help="Path to downloaded GitHub Release files")
    ap.add_argument("--work", default="prepared_adb", help="Working folder for injected boot image")
    ap.add_argument("--skip-format-data", action="store_true", help="Skip formatting /data (for dirty updates)")
    ap.add_argument("--wlan-ko", default="", help="Optional path to a custom pronto_wlan.ko matching your stock kernel")
    args = ap.parse_args()

    if not shutil.which("adb"):
        sys.exit("ERROR: 'adb' not found on PATH. Install Android Platform Tools first.")

    stock_boot = os.path.join(args.backup, "boot.bin")
    sys_gz = find_file(args.release, ["lineage-*-prato-*-system.img.gz", "lineage-13.0-prato-*-system.img.gz", "lineage-12.1-prato-*-system.img.gz", "system.img.gz"])
    boot_rd = find_file(args.release, ["lineage-*-prato-*-ramdisk.img", "lineage-13.0-prato-*-ramdisk.img", "lineage-12.1-prato-*-ramdisk.img", "ramdisk.img"])

    for label, p in [("backup boot.bin", stock_boot), ("system.img.gz", sys_gz), ("boot ramdisk.img", boot_rd)]:
        if not p or not os.path.exists(p):
            sys.exit(f"ERROR: Missing {label} (checked: {p})")

    if args.wlan_ko and not os.path.exists(args.wlan_ko):
        sys.exit(f"ERROR: --wlan-ko file not found: {args.wlan_ko}")

    # Verify device is in TWRP recovery
    out = subprocess.check_output(["adb", "devices"]).decode()
    if "\trecovery" not in out:
        sys.exit("ERROR: No device in 'recovery' mode found via 'adb devices'. Boot into TWRP first.")

    os.makedirs(args.work, exist_ok=True)
    boot_img = os.path.join(args.work, "lineage_boot_injected.img")
    print("=== Step 1/5: Injecting LineageOS ramdisk into your stock boot.bin ===")
    subprocess.check_call([
        sys.executable,
        os.path.join(SCRIPT_DIR, "inject_boot.py"),
        stock_boot,
        boot_rd,
        boot_img,
        "--trim-f2fs",
        "--patch-adb",
    ])

    print("\n=== Step 2/5: Formatting /system (and /data) as ext4 ===")
    adb(["shell", "umount /system 2>/dev/null; true"], check=False)
    adb(["shell", "make_ext4fs /dev/block/platform/soc.0/by-name/system"])
    if not args.skip_format_data:
        adb(["shell", "umount /data 2>/dev/null; umount /sdcard 2>/dev/null; true"], check=False)
        adb(["shell", "make_ext4fs /dev/block/platform/soc.0/by-name/userdata"])
    adb(["shell", "mount /data 2>/dev/null; true"], check=False)
    adb(["shell", "rm -rf /data/dalvik-cache/*"])

    print("\n=== Step 3/5: Pushing and flashing system.img.gz (takes ~1-2 minutes) ===")
    adb(["push", sys_gz, "/data/sys.img.gz"])
    # dd may report 'No space left on device' at the exact end of the 2GB partition; verify build.prop after
    adb(["shell", "gunzip -c /data/sys.img.gz | dd of=/dev/block/platform/soc.0/by-name/system bs=4096; rm -f /data/sys.img.gz"], check=False)
    adb(["shell", "mount /system && ls -l /system/build.prop /system/bin/surfaceflinger"])

    # Match pronto_wlan.ko to the device's stock kernel vermagic
    if args.wlan_ko:
        print(f"\nInstalling custom Wi-Fi module from {args.wlan_ko}...")
        adb(["push", args.wlan_ko, "/system/lib/modules/pronto/pronto_wlan.ko"])
        adb(["shell", "cp /system/lib/modules/pronto/pronto_wlan.ko /system/lib/modules/wlan.ko && chmod 644 /system/lib/modules/wlan.ko /system/lib/modules/pronto/pronto_wlan.ko"])
    else:
        kver = adb_output(["shell", "uname -r"])
        print(f"\nChecking Wi-Fi module compatibility for kernel '{kver}'...")
        check_sh = (
            f"if grep -q 'vermagic={kver} ' /system/lib/modules/pronto/pronto_wlan.ko 2>/dev/null; then "
            "echo MATCH_DEFAULT; "
            f"elif grep -q 'vermagic={kver} ' /system/lib/modules/pronto/pronto_wlan_2017.ko 2>/dev/null; then "
            "cp /system/lib/modules/pronto/pronto_wlan_2017.ko /system/lib/modules/pronto/pronto_wlan.ko && "
            "cp /system/lib/modules/pronto/pronto_wlan_2017.ko /system/lib/modules/wlan.ko && "
            "chmod 644 /system/lib/modules/wlan.ko /system/lib/modules/pronto/pronto_wlan.ko && "
            "echo MATCH_2017; "
            "else echo NO_MATCH; fi"
        )
        res = adb_output(["shell", check_sh])
        if "MATCH_DEFAULT" in res:
            print("  Wi-Fi module matches stock kernel (2024 build).")
        elif "MATCH_2017" in res:
            print("  Detected 2017 stock kernel — activated matching pronto_wlan_2017.ko automatically!")
        else:
            print(f"  WARNING: Built-in pronto_wlan.ko does not match your stock kernel ('{kver}').")
            print("  Wi-Fi may not turn on until you either update stock TomTom OS before flashing")
            print("  or re-run with --wlan-ko <pronto_wlan.ko extracted from your stock backup>.")

    print("\n=== Step 4/5: Flashing injected boot image ===")
    adb(["push", boot_img, "/tmp/boot.img"])
    adb(["shell", "dd if=/tmp/boot.img of=/dev/block/platform/soc.0/by-name/boot bs=4096 && rm -f /tmp/boot.img"])

    print("\n=== Step 5/5: Clearing misc and rebooting into LineageOS ===")
    adb(["shell", "dd if=/dev/zero of=/dev/block/platform/soc.0/by-name/misc bs=1024 count=1 && sync"])
    adb(["reboot"])

    print("\nFlashing complete! First boot takes ~30-90 seconds.")
    print("Note: LineageOS 13.0 and 14.1 boot in landscape automatically.")
    print("If you flashed LineageOS 12.1, run these once over ADB after Setup Wizard:")
    print("  adb shell settings put system accelerometer_rotation 0")
    print("  adb shell settings put system user_rotation 1")
    print("  adb shell settings put system lockscreen_rotation 1")


if __name__ == "__main__":
    main()
