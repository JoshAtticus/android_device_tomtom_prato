$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/languages_full.mk)

# Inherit device configuration
$(call inherit-product, device/tomtom/prato/device_prato.mk)

# Inherit common configuration
$(call inherit-product, vendor/cm/config/common_mini_tablet_wifionly.mk)

# Override device identifiers
PRODUCT_DEVICE := prato
PRODUCT_NAME := lineage_prato
PRODUCT_BRAND := TomTom
PRODUCT_MODEL := TomTom NAV5
PRODUCT_MANUFACTURER := TomTom

PRODUCT_BUILD_PROP_OVERRIDES += \
    PRODUCT_NAME="tops_prato" \
    TARGET_DEVICE="prato" \
    BUILD_FINGERPRINT="qcom/tops_prato/prato:5.1.1/UNKNOWN/a630a2cf:user/release-keys" \
    PRIVATE_BUILD_DESC="tops_prato-user 5.1.1 UNKNOWN eng.svc_hes_user.20190927.031555 release-keys"
