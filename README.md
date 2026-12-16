# LineageOS 12.1 & TWRP for TomTom NAV5 (`prato`)

Port of **LineageOS 12.1 (Android 5.1.1)** and **TWRP 2.8.7.0** recovery for **TomTom NAV5** (`prato` / Snapdragon 210 `APQ8009` & `MSM8909`) devices

> **Warning — Risk of Bricking:** Installing this involves disassembling your device, shorting EDL test pins, patching the low-level bootloader (`aboot`), and repartitioning internal flash storage. **Always make a full backup first and keep it in multiple safe places.**
>
> **LLM Disclosure:** A significant portion of the code, scripts, and fixes used to get this working is LLM-generated. Please take that into account when weighing the risks of installing.

---

## Tested & Supported Hardware

- 🟢 **TomTom GO 620**: **Fully tested** (also the primary target)
- 🟡 **TomTom GO Basic 6"**: **Tested up to v0.2** (the screen on my test unit broke during development so it won't receive further updates from me unless someone donates a replacement screen/unit. Resistive touch may still have alignment/calibration quirks.)
- 🟠 **TomTom GO Classic 6", Professional 6200**: **Likely to work but untested** (the GO Classic 6" is a rebranded GO Basic 6" with a better screen, the Professional 6200 is just a GO 620 with a SIM slot. Open an issue if it works for you and if there's any issues.)
- 🔴 **Other models**: **Completely untested** (Most 6" NAV5 units should at least boot; 5" units may have less luck. You can always revert to stock from your backup if it doesn't work. Open an issue if it works for you and if there's any issues.)

---

## What Works (on tested devices)

- **Display & GPU**: Adreno 304 OpenGL ES 3.0 + Qualcomm MDP3 (60 fps)
- **Touchscreen**: Capacitive multi-touch (`cyttsp5`) on GO 620; resistive (`tsc2007`) on GO Basic
- **Wi-Fi & Wi-Fi Direct**: 2.4 GHz Qualcomm WCN3610 (`flash_lineage.py` auto-matches 2024 and 2017 stock kernels)
- **GPS / GNSS**: 3D fix (GPS + GLONASS) with TomTom QuickGPSFix + Qualcomm XTRA3 + Google SUPL
- **Bluetooth**: A2DP, Headset, PBAP
- **Audio & Microphone**: Internal speaker + built-in mic (on mic-equipped models)
- **Modern HTTPS**: Preloaded with 112 current Mozilla Root CA certificates
- **Battery & Charging**: Working via `vm_bms`
- **TWRP 2.8.7.0 & Root ADB**: Display (backlight fixed after settle), touch, MTP, backups, USB + TCP ADB
- **Boot Safety Net (`/sbin/bootguard`)**: Tap Power 3 times (or hold Power ~4s) during boot to jump straight into TWRP — and if Android fails to finish booting within 120 seconds, it automatically reboots to TWRP (so you don't have to reopen the case!)

### Important Notes & Known Limitations

- **Entering Recovery (TWRP)**: TomTom's `aboot` has no built-in recovery key combo, so this port includes **`/sbin/bootguard`**: tap Power 3 times (or hold ~4s) while booting to enter TWRP, or use `adb reboot recovery`, or enable **Settings -> Developer options -> Advanced reboot** (Power -> Reboot -> Recovery).
- **Don't flash Magisk or GApps**: Use LineageOS's built-in root (*Settings -> Developer options -> Root access*) instead of Magisk, and skip Google Play Services on **512 MB of RAM** — use F-Droid / Aurora Store and lightweight offline map apps (OsmAnd, Organic Maps, Magic Earth).
- **Hardware limits**: 2.4 GHz-only Wi-Fi, no USB OTG host wiring on the board, software H.264 video (`scrcpy -m 640 -b 1M --max-fps 15`).
- **Be gentle with the LCD flex**: The 6" LCD flex creases easily. The steps below only require opening the case **once**.
---

## Requirements

- **Python 3** (no extra pip packages needed)
- **[bkerler/edl](https://github.com/bkerler/edl)**
- **Android Platform Tools (`adb`)**
- Latest **GitHub Release (`v0.2.1`)** files from the [Releases](../../releases) tab in a folder (e.g. `release_files/`):
  - `lineage-12.1-prato-v0.2.1-system.img.gz`
  - `lineage-12.1-prato-v0.2.1-ramdisk.img`
  - `twrp-2.8.7.0-prato-v0.2.1-ramdisk-recovery.img`
  - `misc_recovery.bin`

---

## Installation Guide

### Step 0: Update Stock TomTom OS First (Recommended)
Connect your TomTom to Wi-Fi and install all stock TomTom OS updates before opening it. Older 2016/2017 units have a pre-2019 GNSS modem (before the GPS Week Number Rollover) and older kernel — updating stock first upgrades both automatically.

### Step 1: Enter EDL Mode (9008)
1. Open the device, carefully disconnect the screen and **unplug the battery**.
2. Short the EDL test points ([GPSURL MSTMS NAV5 patching guide](https://www.gpsurl.com/tomtom-nav5/251377-guide-patch-nav5-devices.html)), plug in MicroUSB, wait 2–3 seconds, and release.
3. Confirm your PC detects **Qualcomm HS-USB QDLoader 9008**. *(On AMD AM5 desktops, use a laptop or USB 2.0 hub if EDL is flaky.)*

### Step 2: Back Up Everything (Do Not Skip)
```bash
python3 tools/backup_device.py --out tomtom_backup
```
*(Add `--edl "python3 /path/to/edl.py"` if `edl` is not on your PATH.)*

Copy `tomtom_backup/` to a second drive or cloud storage before flashing anything.

### Step 3: Unlock Bootloader, Repartition & Install TWRP (Same EDL Session)
Without restarting out of EDL mode, run:
```bash
python3 tools/install_twrp_and_repart.py --backup tomtom_backup --release release_files
```
Type `yes` when prompted. This patches your `aboot.bin`, shrinks `userdata` (~12.5 GB) to add a 2 GB `system` partition, injects TWRP into your `recovery.bin`, and flashes everything in one go.

When done, unplug USB, reconnect the screen and battery, **reassemble the device**, and power it on. It will boot into TWRP.
> **Display quirk:** The screen may look garbled for a few seconds and then go dark — wait around **45 seconds** for the display to settle and TWRP will come up cleanly.

### Step 4: Flash LineageOS 12.1 Over ADB
Plug the TomTom (in TWRP) into your PC, verify `adb devices` shows `recovery`, and run:
```bash
python3 tools/flash_lineage.py --backup tomtom_backup --release release_files
```
*(Dirty-upgrading from `v0.1`? Add `--skip-format-data` to keep your apps/data.)*

After first boot (~30–60 seconds) and Setup Wizard, run these once over ADB to lock landscape mode:
```bash
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 1
adb shell settings put system lockscreen_rotation 1
```
Then enable **Settings -> Developer options -> Advanced reboot** so you can reboot to TWRP from the Power menu anytime.

---

## Going Back to Stock TomTom OS

1. Put the TomTom back into **EDL 9008 mode** (Step 1).
2. Run:
   ```bash
   python3 tools/restore_stock.py --backup tomtom_backup
   ```
3. Type `yes` when prompted (~10 minutes to restore `userdata.bin`).
4. Unplug USB, reconnect the battery, and power on into stock TomTom OS.

---

## Building From Source & Docs

- **Vendor Blobs**: [JoshAtticus/proprietary_vendor_tomtom](https://github.com/JoshAtticus/proprietary_vendor_tomtom) (`cm-12.1` branch)
- **Build Guide**: [`docs/BUILDING_FROM_SOURCE.md`](docs/BUILDING_FROM_SOURCE.md)
- **Technical Notes**: [`docs/TECHNICAL_FIXES.md`](docs/TECHNICAL_FIXES.md)

## Credits
- **MSTMS team** for discovering the NAV5 EDL test points
- **bkerler** for `edl`
- **LineageOS / CyanogenMod** and **TeamWin (TWRP)**
