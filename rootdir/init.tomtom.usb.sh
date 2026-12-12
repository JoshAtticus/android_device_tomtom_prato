#!/system/bin/sh
setenforce 0
setprop persist.sys.usb.config adb
setprop sys.usb.config adb
