LOCAL_PATH := device/tomtom/prato

DEVICE_PACKAGE_OVERLAYS += $(LOCAL_PATH)/overlay

# Prebuilt Kernel
ifeq ($(TARGET_PREBUILT_KERNEL),)
    LOCAL_KERNEL := $(LOCAL_PATH)/prebuilt/kernel
else
    LOCAL_KERNEL := $(TARGET_PREBUILT_KERNEL)
endif

PRODUCT_COPY_FILES += \
    $(LOCAL_KERNEL):kernel \
    $(LOCAL_PATH)/prebuilt/dt.img:dt.img \
    $(LOCAL_PATH)/prebuilt/tsc2007_cal:system/bin/tsc2007_cal \
    $(LOCAL_PATH)/prebuilt/TSC2007_Touchscreen.idc:system/usr/idc/TSC2007_Touchscreen.idc \
    $(LOCAL_PATH)/prebuilt/media_codecs.xml:system/etc/media_codecs.xml \
    $(LOCAL_PATH)/prebuilt/bootguard:root/sbin/bootguard

PRODUCT_PACKAGES += \
    wpa_supplicant \
    libwpa_client \
    libshim_adreno

# Rootdir (init, fstab, ueventd, USB)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/rootdir/fstab.tomtom:root/fstab.tomtom \
    $(LOCAL_PATH)/rootdir/init.tomtom.rc:root/init.tomtom.rc \
    $(LOCAL_PATH)/rootdir/init.target.rc:root/init.target.rc \
    $(LOCAL_PATH)/rootdir/init.tomtom.usb.rc:root/init.tomtom.usb.rc \
    $(LOCAL_PATH)/rootdir/ueventd.tomtom.rc:root/ueventd.tomtom.rc \
    $(LOCAL_PATH)/rootdir/init.tomtom.sh:root/init.tomtom.sh \
    $(LOCAL_PATH)/rootdir/init.tomtom.bms.sh:root/init.tomtom.bms.sh \
    $(LOCAL_PATH)/rootdir/init.tomtom.usb.sh:root/init.tomtom.usb.sh

# Permissions
PRODUCT_COPY_FILES += \
    frameworks/native/data/etc/android.hardware.touchscreen.multitouch.jazzhand.xml:system/etc/permissions/android.hardware.touchscreen.multitouch.jazzhand.xml \
    frameworks/native/data/etc/android.hardware.wifi.xml:system/etc/permissions/android.hardware.wifi.xml \
    frameworks/native/data/etc/android.hardware.wifi.direct.xml:system/etc/permissions/android.hardware.wifi.direct.xml \
    frameworks/native/data/etc/android.hardware.bluetooth.xml:system/etc/permissions/android.hardware.bluetooth.xml \
    frameworks/native/data/etc/android.hardware.bluetooth_le.xml:system/etc/permissions/android.hardware.bluetooth_le.xml \
    frameworks/native/data/etc/android.hardware.location.gps.xml:system/etc/permissions/android.hardware.location.gps.xml \
    frameworks/native/data/etc/android.hardware.usb.host.xml:system/etc/permissions/android.hardware.usb.host.xml \
    frameworks/native/data/etc/android.hardware.usb.accessory.xml:system/etc/permissions/android.hardware.usb.accessory.xml \
    frameworks/native/data/etc/android.hardware.audio.output.xml:system/etc/permissions/android.hardware.audio.output.xml \
    $(LOCAL_PATH)/prebuilt/android.hardware.microphone.xml:system/etc/permissions/android.hardware.microphone.xml \
    frameworks/native/data/etc/android.software.app_widgets.xml:system/etc/permissions/android.software.app_widgets.xml \
    frameworks/av/media/libstagefright/data/media_codecs_google_audio.xml:system/etc/media_codecs_google_audio.xml \
    frameworks/av/media/libstagefright/data/media_codecs_google_telephony.xml:system/etc/media_codecs_google_telephony.xml \
    frameworks/av/media/libstagefright/data/media_codecs_google_video.xml:system/etc/media_codecs_google_video.xml

# Proprietary blobs
$(call inherit-product-if-exists, vendor/tomtom/prato/prato-vendor.mk)

# Default properties (go into ramdisk /default.prop for early ADB)
PRODUCT_DEFAULT_PROPERTY_OVERRIDES += \
    ro.adb.secure=0 \
    ro.secure=0 \
    ro.debuggable=1

# Device properties
PRODUCT_PROPERTY_OVERRIDES += \
    ro.product.device=prato \
    ro.product.name=tops_prato \
    ro.product.brand=qcom \
    ro.board.platform=prato \
    qemu.hw.mainkeys=0 \
    ro.sf.lcd_density=160 \
    log.tag.launcher_force_rotate=VERBOSE \
    ro.opengles.version=196608 \
    debug.sf.hw=1 \
    debug.egl.hw=1 \
    debug.composition.type=gpu \
    debug.hwc.dynThreshold=2.5 \
    debug.sf.swaprect=0 \
    debug.sf.hwc.canUseABC=0 \
    qcom.bluetooth.soc=smd \
    ro.config.zram=true \
    ro.config.low_ram=false \
    dalvik.vm.heapstartsize=8m \
    dalvik.vm.heapgrowthlimit=64m \
    dalvik.vm.heapsize=128m \
    dalvik.vm.heaptargetutilization=0.75 \
    dalvik.vm.heapminfree=512k \
    dalvik.vm.heapmaxfree=2m \
    persist.sys.usb.config=mtp,adb \
    ro.sys.usb.default.config=mtp,adb \
    ro.adb.secure=0 \
    ro.secure=0 \
    ro.debuggable=1 \
    persist.sys.strictmode.disable=1 \
    persist.sys.strictmode.visual=0 \
    service.adb.tcp.port=5555

PRODUCT_AAPT_CONFIG := normal mdpi
PRODUCT_AAPT_PREF_CONFIG := mdpi

PRODUCT_COPY_FILES += device/tomtom/prato/prebuilt/media_profiles.xml:system/etc/media_profiles.xml
PRODUCT_PACKAGES += libperipheral_client

PRODUCT_PROPERTY_OVERRIDES += ro.sf.hwrotation=90
