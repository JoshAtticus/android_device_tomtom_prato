# LineageOS 13.0 & TWRP for TomTom NAV5 (`prato`)

Port of **LineageOS 13.0 (Android 6.0.1 Marshmallow)** and **TWRP 2.8.7.0** recovery for unfused **TomTom NAV5** (`prato` / Snapdragon 210 `APQ8009` & `MSM8909`) devices, with prebuilt images, automated Python scripts, and stock restore support.

> **Branches & Versioning:** `v0.1.x` = early dev | `v0.2.x` (`cm-12.1`) = LineageOS 12.1 | `v0.3.x` (`cm-13.0`) = LineageOS 13.0 | `v0.4.x` (`cm-14.1`) = LineageOS 14.1 (WIP).

> **Warning — Risk of Bricking:** Installing this involves disassembling your device, shorting EDL test pins, patching the low-level bootloader (`aboot`), and repartitioning internal flash storage. **Always make a full backup first and keep it in multiple safe places.**
>
> **LLM Disclosure:** A significant portion of the code, scripts, and fixes used to get this working is LLM-generated. Please take that into account when weighing the risks of installing.

---

## Tested & Supported Hardware

- **TomTom GO 620 / GO Essential 6"** (`4PN60`) — **Tested & primary target.** Has capacitive multi-touch and a built-in microphone, making it much nicer for Android.
- **TomTom GO Basic 6" Wi-Fi** (`1BA6.002.00` / `X6`, resistive touch) — **Tested**, but the screen on my test unit broke during development so it won't receive further updates from me unless someone donates a replacement screen/unit. Resistive touch may still have alignment/calibration quirks.
- **Other NAV5 models:** **Completely untested.** Most unfused 6" NAV5 units should at least boot; 5" units may have less luck. You can always revert to stock from your backup if it doesn't work.
- **Do NOT use** on **GO Classic 2nd Gen (`4BG...`)** or any Secure Boot-fused unit.

---

## What Works (on tested devices)

- **Display & GPU**: Adreno 304 OpenGL ES 3.0 + Qualcomm HWC 1.4 (60 fps, flicker-free), native 800×480 landscape (`ro.sf.hwrotation=90`) from boot animation & lock screen to apps, with a vertical right-edge navigation bar
- **Touchscreen**: Capacitive multi-touch (`cyttsp5`) on GO 620; resistive (`tsc2007`) on GO Basic (pixel-aligned for native landscape)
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
- Latest **GitHub Release (`v0.3`)** files from the [Releases](../../releases) tab in a folder (e.g. `release_files/`):
  - `lineage-13.0-prato-v0.3-system.img.gz`
  - `lineage-13.0-prato-v0.3-ramdisk.img`
  - `twrp-2.8.7.0-prato-v0.3-ramdisk-recovery.img`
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

### Step 4: Flash LineageOS 13.0 Over ADB
Plug the TomTom (in TWRP) into your PC, verify `adb devices` shows `recovery`, and run:
```bash
python3 tools/flash_lineage.py --backup tomtom_backup --release release_files
```
*(Upgrading from LineageOS 12.1 (`v0.2.x`) to 13.0 (`v0.3`) requires formatting `/data` — back up your data first! For future `v0.3.x` updates, add `--skip-format-data` to keep your apps/data.)*

Landscape mode, touch alignment, vertical right-edge navigation bar, and modern HTTPS certificates work out of the box on first boot (~45–90 seconds).
- **MTP file transfers**: Android 6.0 defaults USB to *Charging only* — pull down the notification shade, tap **USB for charging**, and choose **File transfers** to browse internal storage from your PC.
- Enable **Settings -> Developer options -> Advanced reboot** for quick reboots to TWRP (or tap Power 3× during boot via `/sbin/bootguard`).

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

- **Vendor Blobs**: [JoshAtticus/proprietary_vendor_tomtom](https://github.com/JoshAtticus/proprietary_vendor_tomtom) (`cm-13.0` branch)
- **Framework Patches**: [`patches/`](patches/) (apply to `cm-13.0` tree before building)
- **Build Guide**: [`docs/BUILDING_FROM_SOURCE.md`](docs/BUILDING_FROM_SOURCE.md)
- **Technical Notes**: [`docs/TECHNICAL_FIXES.md`](docs/TECHNICAL_FIXES.md)

## Credits
- **MSTMS team** for discovering the NAV5 EDL test points
- **bkerler** for `edl`
- **LineageOS / CyanogenMod** and **TeamWin (TWRP)**
