# Building LineageOS 12.1 & TWRP From Source (`tomtom/prato`)

## 1. Prerequisites

- Linux build machine (or WSL2 Ubuntu with an Ubuntu 14.04/16.04 Docker container such as `cm121-builder`, OpenJDK 7/8, Python 2.7, `make`, `ccache`).
- Synced **LineageOS / CyanogenMod 12.1** (`cm-12.1`) source tree.

## 2. Clone Device, Vendor, and TWRP Trees

From the root of your `cm-12.1` source directory:

```bash
git clone -b cm-12.1 https://github.com/JoshAtticus/android_device_tomtom_prato.git device/tomtom/prato
git clone -b cm-12.1 https://github.com/JoshAtticus/proprietary_vendor_tomtom.git vendor/tomtom
git clone --depth=1 -b android-5.1 https://github.com/TeamWin/android_bootable_recovery.git bootable/recovery-twrp
```

### Optional Patch (Full-Resolution `scrcpy`)
Apply the included `SoftAVCEncoder` Level 3.1 patch so `OMX.google.h264.encoder` supports full `480x800` / `800x480` instead of downscaling to `112x176`:
```bash
git -C frameworks/av apply ../../device/tomtom/prato/patches/SoftAVCEncoder-level31.patch
```

## 3. Build TWRP & LineageOS 12.1

```bash
source build/envsetup.sh
lunch cm_prato-eng
rm -f out/target/product/prato/system/build.prop
mka systemimage bootimage recoveryimage
```

Outputs are created in `out/target/product/prato/`:
- `system.img` (sparse ext4 — convert to raw + gzip with `simg2img system.img system.raw && gzip -9 system.raw`)
- `ramdisk.img` (inject into your stock `boot.bin` with `tools/inject_boot.py --trim-f2fs --patch-adb`)
- `ramdisk-recovery.img` (inject into your stock `recovery.bin` with `tools/inject_boot.py --patch-adb`)

> **Important note on `-DQCOM_BSP` display/OMX ABI**: See `docs/TECHNICAL_FIXES.md` Section 5 & Section 11. Stock `hwcomposer.prato.so` expects `sizeof(hwc_layer_1_t) == 112` (`-DQCOM_BSP` `libsurfaceflinger.so` + `libgui.so` + `libstagefright_omx.so`) paired with non-`QCOM_BSP` `libui.so` (matching `gralloc.prato.so`'s `alloc_device_t` vtable) and the 1-byte `0xb966` patch in `hwcomposer.prato.so`. The prebuilt GitHub Release `system.img.gz` already includes the verified matching libraries and updated Mozilla Root CA certificates (see [AndroidRootCAUpdater](https://github.com/JoshAtticus/AndroidRootCAUpdater)).
