# Technical Root-Cause Log & Hardware Fixes

Every non-obvious quirk and bug we root-caused on TomTom NAV5 (`prato`, APQ8009 / Snapdragon 210) so we never have to re-debug them.

---

## 1. Bootloader (`aboot`) Secure-Boot Patch & Trailing BootSignature

- **Mandatory `aboot` patch (must be done per unit / firmware version)**:
  - **Never** blindly flash another device's `aboot.bin` onto a new unit (e.g., `4PN60`) — always dump the new unit's own `aboot.bin` via EDL and patch it directly.
  - Because the APQ8009 is unfused (Hardware Secure Boot OFF), `sbl1` accepts a modified `aboot`.
  - **Manual Ghidra method** (also documented in `TomTom_ADB_Unlock_Guide.md`):
    1. Import `aboot.bin` into Ghidra as `ARM:LE:32:v7` and analyze.
    2. Open **Window -> Defined Strings** and search for `Signature decrypt failed`.
    3. Follow the cross-reference to the code that uses that error string.
    4. Immediately before the error path is a conditional branch (`beq`, top byte `0x0A` in 32-bit ARM LE) that branches to the success path when signature verification passes.
    5. Right-click -> **Patch Instruction** -> change `beq` to `b` (unconditional branch, top byte `0xEA`), then export as **Original File** (`aboot_patched.bin`).
  - **Automated script**: `tomtom_workspace/patch_aboot.py` automates finding `Signature decrypt failed`, disassembling backwards via `capstone`, and flipping the `beq` (`0x0A`) byte to `b` (`0xEA`). Verify its disassembly output before flashing.
  - Flash via EDL: `python3 edl.py w aboot aboot_patched.bin` (if the screen stays completely black on boot, the `aboot` patch failed — restore original `aboot.bin` via EDL).

- **Trailing BootSignature requirement (`boot.bin` / `recovery.bin`)**:
  - **Symptom**: Flashing raw `mkbootimg` output (`recovery.img` or `boot.img`) causes the TomTom logo to flash for a split second and immediately power off (no USB, no reboot).
  - **Root cause**: Stock `boot.bin` and `recovery.bin` have a **1253-byte DER-encoded Android BootSignature** (`0x30 0x82 0x04 0xf4 ...`) appended immediately after `dt_end` (`0x12bd800` in `recovery.bin`). Even with `aboot`'s `Signature decrypt failed` branch patched (`beq` -> `b`), `aboot`'s ASN.1 parser aborts *before* reaching the patched branch if the DER structure is absent or shifted.
  - **Fix**: Inject the built ramdisk directly into a copy of stock `boot.bin` / `recovery.bin` at the exact original ramdisk offset (`psize + align(ksize)`), zero-padded to the original aligned slot size, keeping `ksize`, `rsize`, `dt_size`, `dt.img`, and the trailing BootSignature untouched (`repartition/inject_boot.py`).
  - **Slot limits (nav24)**:
    - `recovery.bin`: `ksize=6470664`, `rsize=5998996`, `dt_size=7176192`, `psize=2048`
    - `boot.bin`: `ksize=6470664`, `rsize=889991`, `dt_size=7176192`, `psize=2048`
    - CM 12.1 `ramdisk.img` is ~917 KB; stripping unused `sbin/mkfs.f2fs` (~174 KB) and recompressing with `gzip -9` brings it to ~802 KB, safely under `889,991` bytes.

---

## 2. Block Device Paths & `/dev/block/bootdevice`

- **Symptom**: `mount_all fstab.tomtom` hangs at TomTom logo; later, `rmt_storage` fails `failed to open partition /dev/block/bootdevice/by-name/modemst1 err 2`.
- **Root cause**: This kernel's `ueventd` creates partition symlinks at **`/dev/block/platform/soc.0/by-name/*`**, not `/dev/block/bootdevice/by-name/*`. Creating the symlink in `on early-init` fails silently because `/dev/block` does not exist yet.
- **Fix**:
  - Use `/dev/block/platform/soc.0/by-name/*` in `fstab.tomtom`, `recovery.fstab`, and `twrp.fstab`.
  - Create `symlink /dev/block/platform/soc.0 /dev/block/bootdevice` inside **`on fs`** in `init.target.rc` (after `ueventd` populates `/dev/block/platform/soc.0`) so Qualcomm binaries like `rmt_storage` find `/dev/block/bootdevice/by-name/*`.

---

## 3. TWRP Display & Pixel Format (`MDP3` rev 305)

- **Symptom 1**: Black screen in TWRP, `recovery.log` loops `failed to put fb0 info: Invalid argument`.
- **Root cause**: Physical panel is **480×800 @ 32bpp** (`stride=1920`, `GiantPlus gpm1711b0` `ILI9806E` DSI video mode). TWRP 2.8.7's `minuitwrp/graphics.c` sets `vi.transp.offset = 0` for `RGBX_8888`, which Qualcomm MDSS rejects with `EINVAL`.
- **Fix**: Set `TARGET_RECOVERY_PIXEL_FORMAT := "RGBA_8888"`, `RECOVERY_GRAPHICS_USE_LINELENGTH := true`, and `TW_THEME := portrait_mdpi` in `BoardConfig.mk` (and clean `libminuitwrp_intermediates` when changing).
- **Symptom 2**: TWRP displays 3 repeated/scrambled copies until the screen blanks and unblanks once.
- **Root cause**: `aboot` leaves continuous splash active on `mdp3` until `fb_blank(1)` -> `fb_blank(0)` triggers `mdp3_ctrl_off` and re-initializes the DSI panel cleanly. Running `write /sys/class/graphics/fb0/blank` in `on boot` happens too early (before TWRP opens `fb0`).
- **Fix**: Added a 3-second delayed `oneshot` service `fix_display` in `recovery/root/init.recovery.tomtom.rc`:
  ```rc
  service fix_display /sbin/sh -c "sleep 3; echo 1 > /sys/class/graphics/fb0/blank; sleep 1; echo 0 > /sys/class/graphics/fb0/blank"
  ```

---

## 4. ADB Over USB in CM 12.1 (FunctionFS)

- **Symptom**: ADB worked in TWRP, but in CM 12.1 either USB failed to enumerate ("USB device not recognised"), or enumerated as MTP only without ADB, or showed `unauthorized`.
- **Root causes**:
  1. CM 12.1's `adbd` requires **FunctionFS** (`/dev/usb-ffs/adb`) mounted and `write /sys/class/android_usb/android0/f_ffs/aliases adb` in `on fs`.
  2. `/system/build.prop` sets `persist.sys.usb.config=mtp,adb`, which triggers `setprop sys.usb.config mtp,adb`, but AOSP `/init.usb.rc` has **no** `on property:sys.usb.config=mtp,adb` handler (only `adb`, `accessory`, `audio_source`).
  3. Building `cm_prato-userdebug` overrides `ro.adb.secure=1` and `ro.secure=1` in ramdisk `/default.prop` despite `PRODUCT_DEFAULT_PROPERTY_OVERRIDES`.
- **Fix**:
  - `rootdir/init.tomtom.usb.rc` mounts FunctionFS in `on fs` and defines `on property:sys.usb.config=mtp,adb` using Google VID/PID `18D1:4EE2` (matching TWRP's working `init.recovery.usb.rc`) without duplicating `/init.usb.rc`'s `adb` handler.
  - `inject_boot.py --patch-adb` forces `ro.adb.secure=0` and `ro.secure=0` directly in ramdisk `default.prop`.

---

## 5. Adreno 304, `SurfaceFlinger`, and `hwcomposer.prato.so` (`-DQCOM_BSP`)

This was a 4-layer onion — every piece is now understood down to the ARM Thumb instruction level:

1. **Missing OpenGL ES implementation**: `prato-vendor.mk` initially lost its trailing `\` continuations, so `lib/egl/egl.cfg` and `vendor/lib/egl/libEGL_adreno.so` weren't copied into `system.img`.
2. **`open(/dev/kgsl-3d0) failed: errno 12 (Out of memory)`**: Kernel `kgsl-3d0` calls `request_firmware("a300_pfp.fw")` / `a300_pm4.fw`. Without `/system/etc/firmware/a300_*.fw`, `kgsl-3d0` returns `ENOMEM`. Extracting full `etc/firmware/` from `stock_system.img` fixed it and brought up **Adreno (TM) 304 OpenGL ES 3.0**.
3. **`E/qdhwcomposer: Unknown display attribute 0` -> `SurfaceFlinger` SIGSEGV in `HWComposer::getWidth()`**:
   - Disassembling `hwcomposer.prato.so` (`hwc_getDisplayAttributes` at `0xb888`) showed a hardcoded 6-iteration loop (`0xb966: cmp r4, #24`, `0x18 0x2c`), expecting 6 QCOM_BSP attributes (`1..5` + `HWC_DISPLAY_SECURE`).
   - Patching 1 byte at offset **`0xb966`** from `0x18` (`#24`) to `0x14` (`#20`) makes it loop over the 5 standard attributes (`VSYNC_PERIOD`, `WIDTH`, `HEIGHT`, `DPI_X`, `DPI_Y`) cleanly (`out/hwcomposer.prato.patched.so`).
4. **`E/qdhwcomposer: configure: No pipes available to configure fb for dpy 0` (even though `/sys/class/graphics/fb0/mdp/caps` reports `mdp_version=3`, `hw_rev=305`, `dma_pipes=1`)**:
   - Disassembling `FBUpdateNonSplit::configure` (`0x11772: movs r1, #112`) and `Overlay::getPipe` (`0x5840`) revealed that stock `hwcomposer.prato.so` was compiled with **`-DQCOM_BSP`**, where `hwc_layer_1_t` includes `hwc_rect_t dirtyRect` (+16 bytes -> **`sizeof(hwc_layer_1_t) == 112`** instead of `96`).
   - Non-`QCOM_BSP` `libsurfaceflinger.so` passed 96-byte structs, so `hwcomposer` read garbage for `HWC_FRAMEBUFFER_TARGET`, thought `needsScaling() == true`, and rejected the lone DMA pipe!
   - **Subtle catch**: Rebuilding `libui.so` with `-DQCOM_BSP` changed `alloc_device_t`'s vtable (`allocSize` added before `free`), causing `GraphicBufferAllocator::alloc` to jump into `gralloc.prato.so::gralloc_free` with `width=480 (0x1e0)` as the handle pointer!
   - **Working combination** (verified: `Overlay State: Pipes=1`, 60 fps, zero HWC errors):
     - `libsurfaceflinger.so` + `libgui.so`: built with `-DQCOM_BSP` (`out/qcom_libsurfaceflinger.so`, `out/qcom_libgui.so`)
     - `libui.so`: built **without** `-DQCOM_BSP` (matches `gralloc.prato.so` vtable)
     - `hwcomposer.prato.so`: 1-byte patched (`0xb966: 0x18 -> 0x14`)
     - `gralloc.prato.so`, `copybit.prato.so`, `liboverlay.so`, `libqdutils.so`, `libmemalloc.so`, `libqdMetaData.so`, `libqservice.so`, `libhdmi.so`: from `stock_system.img`.

---

## 6. 51.6-Second Kernel Panic / Reboot Loop

- **Symptom**: System booted cleanly to UI, then hard-panicked and rebooted at **exactly 51.6 seconds** uptime (`console-ramoops`: `Rebooting in 5 seconds..`).
- **Root cause**: Modem/Q6 (`pil-q6v5-mss`) started at `11.5s`, `rmt_storage` failed to open `/dev/block/bootdevice/by-name/{modemst1,modemst2,fsg,fsc}` (because `/dev/block/bootdevice` didn't exist), modem timed out ~40s later, and default `restart_level` was `SYSTEM` (kernel panic).
- **Fix** (`rootdir/init.target.rc`):
  - `symlink /dev/block/platform/soc.0 /dev/block/bootdevice` inside `on fs`.
  - `write /sys/bus/msm_subsys/devices/subsys{0,1,2}/restart_level related` inside `on boot`.

---

## 7. Battery 0% Shutdown (`vm_bms`)

- **Symptom**: Immediately after UI appeared, battery icon showed `0%` and Android displayed "Shutting down...".
- **Root cause**: Qualcomm's `/system/bin/vm_bms` daemon was missing, so `/sys/class/power_supply/battery/capacity` stayed at `0`.
- **Fix**: Extracted `/system/bin/vm_bms` (14 KB, no proprietary `.so` deps) from `stock_system.img` and included in `vendor/tomtom/prato/`. Battery immediately reports `92–100%`.

---

## 8. Framework, Dexpreopt, UI & Boot Animation

- **512 MB RAM OOM in `zygote`**: Without `WITH_DEXPREOPT := true`, on-device `dex2oat` of `boot.oat` stalled/OOM-killed `zygote` until `zygotemaxfailedboots` rebooted to TWRP. Setting `WITH_DEXPREOPT := true` pre-compiles `boot.oat` (52 MB) + all `.odex` files on the PC.
- **`MountService` crash (`Failed to find storage device at /storage/emulated/0`)**: Fixed by adding `overlay/frameworks/base/core/res/res/xml/storage_list.xml` and `DEVICE_PACKAGE_OVERLAYS += $(LOCAL_PATH)/overlay`.
- **Trebuchet Launcher crash (`IAppWidgetService.deleteHost` NPE)**: Fixed by copying `frameworks/native/data/etc/android.software.app_widgets.xml` to `/system/etc/permissions/`.
- **Navigation bar**: Added `qemu.hw.mainkeys=0` to `device_prato.mk` (TomTom has no hardware nav buttons).
- **Lockscreen wallpaper, translucent shade, and Recents thumbnails**: Setting `ro.config.low_ram=true` causes Android 5.1.1 SystemUI to draw a solid black lockscreen, solid black notification shade, and title-only Recents cards. Setting `ro.config.low_ram=false` restores all three cleanly (~138 MB `MemAvailable` on 454 MB RAM).
- **Dalvik/ART heap size (`WallpaperCropActivity` OOM)**: Without explicit `dalvik.vm.heap*` properties, ART defaulted to `-Xmx16m`, causing `OutOfMemoryError` when decoding wallpapers (and hurting heavy apps like Google Maps). Added `dalvik.vm.heapstartsize=8m`, `dalvik.vm.heapgrowthlimit=64m`, `dalvik.vm.heapsize=128m`, `heaptargetutilization=0.75`, `heapminfree=512k`, `heapmaxfree=2m` to `device_prato.mk` / `build.prop`.
- **Boot animation**: CM's build generated `bootanimation.zip` with blank width/height (`  60`) because `TARGET_SCREEN_WIDTH`/`HEIGHT` were unset. The PNG frames are `1620x540` (3:1); with `ro.sf.hwrotation=90` (native 800×480 landscape), `desc.txt` set to `800 266 60` (uncompressed `ZIP_STORED`) renders crisp 60 fps unstretched landscape.

---

## 9. Wi-Fi (Qualcomm Prima / Pronto)

- **Root causes**:
  1. `modem` partition (`mmcblk0p1`) wasn't mounted at `/firmware`, so WCNSS couldn't load `/firmware/image/wcnss.mdt` (`wcnss.b00..b12`) and power-collapsed.
  2. `/system/lib/modules/pronto/pronto_wlan.ko` (`wlan.ko`), `/system/bin/wcnss_service`, `/system/etc/wifi/*`, and NV symlinks (`WCNSS_qcom_wlan_nv.bin` -> `WCNSS_qcom_wlan_nv_prato.bin`, `WCNSS_qcom_cfg.ini`) were missing.
  3. `libhardware_legacy.so` and `wpa_supplicant` needed `BOARD_WLAN_DEVICE := qcwcn`, `WIFI_DRIVER_MODULE_PATH := "/system/lib/modules/wlan.ko"`, `WIFI_DRIVER_MODULE_NAME := "wlan"`, `WPA_SUPPLICANT_VERSION := VER_0_8_X`, `BOARD_WPA_SUPPLICANT_DRIVER := NL80211`, `BOARD_WPA_SUPPLICANT_PRIVATE_LIB := lib_driver_cmd_qcwcn` in `BoardConfig.mk`.
- **Result**: With `/firmware` mounted in `fstab.tomtom` and all blobs + `wpa_supplicant` + `libhardware_legacy.so` in place, Wi-Fi loads automatically from Android Settings and scans live APs.

---

## 10. Landscape Rotation & Touchscreen Calibration

- **Preferred landscape setup (side nav bar + 100% aligned physical touch)**:
  - Keep `ro.sf.hwrotation` **unset** (`160 dpi`, native `480x800` portrait framebuffer) and set `settings put system accelerometer_rotation 0`, `settings put system user_rotation 1`, and `settings put system lockscreen_rotation 1`.
  - This keeps physical touch 100% aligned with the UI *and* keeps the crisp right-hand side navigation bar (`42x480`) intact.
  - `overlay/frameworks/base/core/res/res/values/config.xml` sets `config_enableLockScreenRotation=true` and `config_allowAllRotations=true` so the lockscreen rotates to landscape.
  - Trebuchet Launcher rotation enabled via `log.tag.launcher_force_rotate=VERBOSE` in `device_prato.mk` / `/system/build.prop` (checked by `Utilities.isRotationEnabled()`) plus `overlay/packages/apps/Trebuchet/res/values/config.xml` (`allow_rotation=true`).
  - `out/bootanimation.zip` frames are resized & rotated `-90°` to `266x800` (`desc.txt`: `266 800 60`) so the boot animation renders visually upright in landscape at 60 fps on the `480x800` framebuffer.
  - *(Alternative: setting `ro.sf.hwrotation=90` + `ro.sf.lcd_density=120` gives a bottom tablet nav bar, but requires rotating physical touch coordinates in `frameworks/native/services/inputflinger/InputReader.cpp` `TouchInputMapper::configureSurface`.)*
- **Resistive `TSC2007` calibration (GO Basic 6" only)**:
  - Stock TomTom patched `EventHub` in `libinputflinger.so` to run `tslib` reading `/proc/device-tree/options/touchscreen/pointercal` (`8499 -61 -909612 9 13596 -1717936 65536 480 800`, corresponding to raw ADC `X: 107..3808`, `Y: 126..3982`).
  - Without calibration, raw `0..4095` cuts off ~30 px on every edge, making the navigation bar unreachable.
  - `prebuilt/tsc2007_cal` reads `pointercal` at boot and applies the exact min/max bounds to `/dev/input/event0` via `ioctl(EVIOCSABS)` (safe no-op if `pointercal` is absent on capacitive `4PN60`).
  - `prebuilt/TSC2007_Touchscreen.idc` sets `touch.deviceType = touchScreen` and `touch.orientationAware = 1`.
- **Capacitive `4PN60` (GO 620 / GO Essential 6")**: Uses Parade `TT21401` / Atmel `mXT308U` capacitive touch (firmwares already in `etc/firmware/`). Check `getevent -lp` on first boot to see whether raw touch axes are portrait (`480x800`) or landscape (`800x480`) under `ro.sf.hwrotation=90`.

---

## 11. `scrcpy` & Software MediaCodecs

- **Missing codecs**: Google software codec `.so` libs (`libstagefright_soft_h264enc.so`, etc.) are built by default, but `media_codecs_google_{audio,telephony,video}.xml` must be copied to `/system/etc/` and `<Include>`d by `media_codecs.xml` (added to `device_prato.mk`).
- **`SoftAVCEncoder` Level 2.0 cap (`112x176` / `AVCENC_LEVEL_FAIL -8`)**: Stock TomTom stripped Qualcomm's `libOmxVenc.so`/`libOmxCore.so`, so only `OMX.google.h264.encoder` is available. Android 5.1.1's `frameworks/av/media/libstagefright/codecs/avc/enc/SoftAVCEncoder.cpp` disables everything above Level 2.0 (`#if 0` around `ConversionTable` entries and `OMX_VIDEO_AVCLevel2` in `kProfileLevels`). Patched `SoftAVCEncoder.cpp` to enable Level 3.1 (`3600` macroblocks), raised `blocks-per-second` (`1-108000`) and `bitrate` (`1-8000000`) in `media_codecs_google_video.xml`, and rebuilt `out/libstagefright_soft_h264enc.so` — verified full native **`480x800`** streaming in `scrcpy -b 2M --max-fps 25`.
- **`Binder_2` SIGSEGV in `GraphicBufferSource`**: Because `libgui.so` is compiled with `-DQCOM_BSP` (which adds fields/methods to `BufferItem` and `IGraphicBufferConsumer`), `libstagefright_omx.so` must also be compiled with `-DQCOM_BSP` (`out/stock_libstagefright_omx.so` from `stock_system.img` matches cleanly).
- **Hardware Venus video codecs**: TomTom disabled `CONFIG_MSM_VIDC_V4L2` in the prebuilt kernel (`/dev/video*` absent) and omitted `venus.mdt` from `/firmware/image/`. Hardware video encode/decode would require building a custom `msm8909` `3.10` kernel + adding generic unfused `msm8909` Venus firmware.

---

## 12. Audio, GPS, and Bluetooth

- **Shared prerequisite (`pm-service` / `per_mgr` + `irsc_util`)**:
  - Without `/system/bin/pm-service` (Qualcomm Peripheral Manager) and `/system/bin/irsc_util` + `/system/etc/sec_config`, neither the modem Q6 audio DSP nor GNSS can register (`PerMgrLib: modem get service fail`).
- **Audio (Working)**:
  - Requires `/system/bin/pm-service`, `/system/bin/audiod`, `/system/etc/acdbdata/*`, `/system/etc/mixer_paths*.xml`, `/system/etc/audio_effects.conf`, and `/system/lib/hw/audio.primary.prato.so`.
  - Registers ALSA sound card `0 [msm8909sndcard]` cleanly and plays loud native speaker audio.
- **GPS / GNSS (Working — 3D Fix, 22 sats in view, 13 in use, ±5m accuracy)**:
  - Requires `/system/bin/pm-service`, `/system/bin/loc_launcher`, `/system/vendor/bin/slim_ap_daemon`, `/system/lib/hw/gps.default.so`, `/system/lib/libloc_{core,eng,api_v02,ds_api}.so`, `/system/lib/libgps.utils.so`, and `/system/etc/{gps,izat,flp,sap}.conf`.
- **Bluetooth (Working — `STATE_ON` / `state: 12`, A2DP + Headset + PBAP)**:
  - TomTom APQ8009 uses Qualcomm WCNSS SMD transport (`/dev/smd2` ACL + `/dev/smd3` CMD, MCT two-channel HCI).
  - Without `libbt-vendor.so`, `bluetooth.default.so` segfaults in `vendor_send_command+7`.
  - Without `BLUETOOTH_HCI_USE_MCT := true`, Bluedroid expects 1 H4 UART fd instead of 2 SMD fds (`userial_write: Bad file number` -> `ENABLE_TIMEOUT`).
  - **Fix**: Set `BOARD_HAVE_BLUETOOTH := true`, `BOARD_HAVE_BLUETOOTH_QCOM := true`, `BLUETOOTH_HCI_USE_MCT := true` in `BoardConfig.mk` and build matching `bluetooth.default.so` + `libbt-vendor.so` from source, paired with `/system/etc/init.tomtom.bt.sh` and `/system/bin/hci_qcomm_init` + `/system/bin/btnvtool`.
