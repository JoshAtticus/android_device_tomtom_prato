# LineageOS 12.1 & TWRP for TomTom GO Basic 6" (`prato`)

Turn your TomTom GO Basic 6" (and GO Classic 6", `1BA6` / Qualcomm Snapdragon 210 `APQ8009`) into a full **LineageOS 12.1 (Android 5.1.1)** tablet with **TWRP 2.8.7.0** recovery!

> **Disclaimer:** This involves opening your device, shorting motherboard EDL test points, patching the bootloader, and repartitioning internal storage. Always keep your full backup in at least two safe places. Proceed at your own risk.

---

## What Works

- **Display & GPU**: Full hardware-accelerated **Adreno 304 OpenGL ES 3.0** + Qualcomm MDP3 (60 fps)
- **Touchscreen**: Working with automatic factory calibration (`tsc2007_cal` reads `/proc/device-tree/options/touchscreen/pointercal`)
- **Wi-Fi**: Native in Android Settings (Qualcomm Prima / WCNSS)
- **GPS / GNSS**: Full **3D Fix** (GPS + GLONASS)
- **Bluetooth**: Working (`A2DP`, `Headset`, `PBAP`)
- **Audio**: Native internal speaker audio
- **Battery**: Accurate percentage via `vm_bms`
- **TWRP 2.8.7.0**: Working display, touch, MTP, and root ADB
- **ADB & `scrcpy`**: Root ADB out of the box over USB and TCP/IP

### Known Limitations
- **Hardware video encode/decode**: Disabled in the stock prebuilt kernel (`msm_vidc` / Venus absent). Software H.264 works (`OMX.google.h264.encoder`, patched to Level 3.1 so `scrcpy` runs at full resolution — use `scrcpy -m 640 -b 1M --max-fps 15` for smooth streaming).
- **Tested Hardware**: Verified on **TomTom GO Basic 6" Wi-Fi** (`1BA6.002.00` / `X6`). Should also match **GO Classic 6"** (`1BA6.002.00` / `1BA6.002.01`, serial prefix `X6` / `X8`) and other unfused APQ8009 NAV5 `prato` units (such as `4PN60` GO 620 / GO Essential 6", though capacitive touch models may need minor touch config tweaks). **Do not** use on GO Classic 2nd Gen (`4BG...`).
- **Be gentle with the LCD flex ribbon**: The 6" LCD flex creases easily near the fold. The workflow below is designed so you only need to open the case **once**!

---

## What You Need

### Hardware
- TomTom GO Basic 6" (or compatible unfused NAV5 `prato` device)
- Fine tweezers (for shorting the EDL test points)
- MicroUSB data cable
- T4/T5 Torx & Phillips #00 screwdrivers + plastic pry picks

### Software
- **Python 3** (no extra pip packages needed for the scripts in `tools/`)
- **[bkerler/edl](https://github.com/bkerler/edl)** (Qualcomm EDL flashing tool)
- **Android Platform Tools (`adb`)**
- Download the latest **GitHub Release** files from the [Releases](../../releases) tab into a folder (e.g. `release_files/`):
  - `lineage-12.1-prato-v0.1-system.img.gz`
  - `lineage-12.1-prato-v0.1-ramdisk.img`
  - `twrp-2.8.7.0-prato-v0.1-ramdisk-recovery.img`
  - `misc_recovery.bin`

---

## Step-by-Step Installation Guide

### Step 1: Enter EDL Mode (9008)
1. Disassemble your TomTom, gently disconnect the screen and **unplug the battery**.
2. Locate the **EDL test points** on the back of the motherboard ([GPSURL NAV5 test point guide](https://www.gpsurl.com/tomtom-nav5/251377-guide-patch-nav5-devices.html)).
3. Hold your fine tweezers across the two EDL test points, plug in the MicroUSB cable to your computer, wait 2–3 seconds, then release the tweezers.
4. Your computer should now see a **Qualcomm HS-USB QDLoader 9008** device.

*(Tip: If you have an AMD AM5 desktop and EDL is flaky, use a laptop or a USB 2.0 hub.)*

---

### Step 2: Back Up Your Entire Device (Do NOT Skip!)
Run the backup helper script:
```bash
python3 tools/backup_device.py --out tomtom_backup
```
*(If `edl` is not on your PATH, add `--edl "python3 /path/to/edl.py"`.)*

This dumps every partition (including the ~15 GB `userdata.bin`) and verifies all critical files (`gpt_main0.bin`, `gpt_backup0.bin`, `aboot.bin`, `boot.bin`, `recovery.bin`, `misc.bin`, `rawprogram0.xml`).

**Copy `tomtom_backup/` to a second drive or cloud backup before continuing.**

---

### Step 3: Unlock Bootloader, Repartition & Install TWRP (One EDL Session)
Stock TomTom has no dedicated `/system` partition (it hides `system.img` inside `userdata`). This single script automatically:
- Patches **your own** `aboot.bin` to bypass the boot/recovery signature check (no Ghidra needed!)
- Shrinks `userdata` (~12.5 GB) and creates a real **2 GB `system` partition**
- Injects TWRP into **your own** `recovery.bin` (preserving the required BootSignature)
- Flashes `aboot`, `recovery` (TWRP), Primary & Backup GPT, and `misc_recovery.bin`

Keep your TomTom in EDL mode and run:
```bash
python3 tools/install_twrp_and_repart.py --backup tomtom_backup --release release_files
```
Type `yes` when prompted to flash.

Once finished:
1. Unplug USB, carefully reconnect the screen and battery, and **reassemble the case** (you will not need to open it again!).
2. Power the TomTom on — it will boot straight into **TWRP**. *(Wait ~4 seconds after the TomTom logo; TWRP automatically resets the display so it renders cleanly.)*

---

### Step 4: Flash LineageOS 12.1 Over ADB
Plug your TomTom (running TWRP) into your computer via USB and check that `adb devices` shows `recovery`. Then run:
```bash
python3 tools/flash_lineage.py --backup tomtom_backup --release release_files
```
This automatically formats `/system` and `/data` as `ext4`, flashes `lineage-12.1-prato-v0.1-system.img.gz`, injects the LineageOS boot ramdisk into **your own** `boot.bin`, clears `misc`, and reboots into LineageOS 12.1!

Wait ~30–60 seconds for first boot, complete the Setup Wizard, and then run these three commands once over ADB to lock in landscape orientation (keeps touch 100% aligned and preserves the side navigation bar):
```bash
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 1
adb shell settings put system lockscreen_rotation 1
```

---

## Going Back to Stock TomTom OS

You can revert to 100% factory stock at any time using the backup you made in Step 2:

1. Put the TomTom back into **EDL 9008 mode** (Step 1).
2. Run:
   ```bash
   python3 tools/restore_stock.py --backup tomtom_backup
   ```
   *(Pass `--edl "python3 /path/to/edl.py"` if `edl` is not on your PATH.)*
3. Type `yes` when prompted. It restores your original Primary & Backup GPT, `aboot`, `boot`, `recovery`, `misc`, `cache`, and `userdata` (~15 GB, takes ~10 minutes).
4. Unplug USB, reconnect the battery, and power on — your TomTom will boot straight back into stock TomTom software as if nothing happened.

---

## Building From Source & Technical Docs

- **Vendor Blobs**: [JoshAtticus/proprietary_vendor_tomtom](https://github.com/JoshAtticus/proprietary_vendor_tomtom) (`cm-12.1` branch)
- **Build Guide**: [`docs/BUILDING_FROM_SOURCE.md`](docs/BUILDING_FROM_SOURCE.md)
- **Hardware & Reverse-Engineering Notes**: [`docs/TECHNICAL_FIXES.md`](docs/TECHNICAL_FIXES.md)

## Credits
- **MSTMS team** for discovering the NAV5 hardware EDL test points
- **bkerler** for `edl`
- **LineageOS / CyanogenMod** and **TeamWin (TWRP)**
