# Architecture
TARGET_ARCH := arm
TARGET_ARCH_VARIANT := armv7-a-neon
TARGET_CPU_ABI := armeabi-v7a
TARGET_CPU_ABI2 := armeabi
TARGET_CPU_VARIANT := cortex-a7

TARGET_CPU_SMP := true
TARGET_BOARD_PLATFORM := prato
USE_OPENGL_RENDERER := true
WITH_DEXPREOPT := true
TARGET_SCREEN_WIDTH := 480
TARGET_SCREEN_HEIGHT := 800

# Bootloader
TARGET_BOOTLOADER_BOARD_NAME := prato
TARGET_NO_BOOTLOADER := true

# Prebuilt kernel & QCDT from tomtom_backup_nav24
TARGET_PREBUILT_KERNEL := device/tomtom/prato/prebuilt/kernel
BOARD_KERNEL_PAGESIZE := 2048
BOARD_KERNEL_BASE := 0x80000000
BOARD_KERNEL_CMDLINE := console=ttyHSL0,115200,n8 androidboot.console=ttyHSL0 androidboot.hardware=tomtom msm_rtb.filter=0x3F ehci-hcd.park=3 androidboot.bootdevice=7824900.sdhci lpm_levels.sleep_disabled=1 earlyprintk msm_show_resume_irq.debug_mask=1 androidboot.selinux=permissive
BOARD_MKBOOTIMG_ARGS := --kernel_offset 0x00008000 --ramdisk_offset 0x02000000 --second_offset 0x00f00000 --tags_offset 0x00000100 --dt device/tomtom/prato/prebuilt/dt.img

# Partitions (matches repartitioned GPT: 2GB system + ~12.5GB userdata)
BOARD_BOOTIMAGE_PARTITION_SIZE := 33553920
BOARD_RECOVERYIMAGE_PARTITION_SIZE := 33554432
BOARD_SYSTEMIMAGE_PARTITION_SIZE := 2147483648
BOARD_CACHEIMAGE_PARTITION_SIZE := 33554432
BOARD_USERDATAIMAGE_PARTITION_SIZE := 13145784320

# Filesystem settings
TARGET_USERIMAGES_USE_EXT4 := true
BOARD_FLASH_BLOCK_SIZE := 131072 # (BOARD_KERNEL_PAGESIZE * 64)

# TWRP Recovery Configuration (fb0 is 480x800 @ 32bpp)
TARGET_RECOVERY_FSTAB := device/tomtom/prato/recovery.fstab
BOARD_SUPPRESS_SECURE_ERASE := true
TARGET_USE_CUSTOM_LUN_FILE_PATH := "/sys/class/android_usb/android0/f_mass_storage/lun/file"

# Wi-Fi (Qualcomm Prima / Pronto)
BOARD_WLAN_DEVICE := qcwcn
WPA_SUPPLICANT_VERSION := VER_0_8_X
BOARD_WPA_SUPPLICANT_DRIVER := NL80211
BOARD_WPA_SUPPLICANT_PRIVATE_LIB := lib_driver_cmd_qcwcn
BOARD_HOSTAPD_DRIVER := NL80211
BOARD_HOSTAPD_PRIVATE_LIB := lib_driver_cmd_qcwcn
WIFI_DRIVER_MODULE_PATH := "/system/lib/modules/wlan.ko"
WIFI_DRIVER_MODULE_NAME := "wlan"
WIFI_DRIVER_FW_PATH_STA := "sta"
WIFI_DRIVER_FW_PATH_AP := "ap"

# Bluetooth (Qualcomm WCNSS SMD / MCT)
BOARD_HAVE_BLUETOOTH := true
BOARD_HAVE_BLUETOOTH_QCOM := true
BLUETOOTH_HCI_USE_MCT := true
# Marshmallow / CM 13.0 flags
BOARD_USES_QCOM_HARDWARE := false
TARGET_KEYMASTER_WAIT_FOR_QSEE := false
POLICYVERS := 28

# Stock Lollipop audio.primary.prato.so uses pre-Marshmallow struct pcm_config (no silence_size)
TARGET_TINY_ALSA_IGNORE_SILENCE_SIZE := true

# Nougat compatibility for stock Lollipop Qualcomm vendor blobs
TARGET_NEEDS_PLATFORM_TEXT_RELOCATIONS := true
