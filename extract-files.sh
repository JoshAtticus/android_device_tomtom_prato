#!/bin/bash

# Define constants
VENDOR=tomtom
DEVICE=prato
OUTDIR=../../../vendor/$VENDOR/$DEVICE/proprietary

SRC=$1
if [ -z "$SRC" ]; then
    echo "Usage: ./extract-files.sh /path/to/extracted/system_dump"
    exit 1
fi

echo "Extracting proprietary files from $SRC..."
rm -rf $OUTDIR/*

# Parse proprietary-files.txt line by line
for FILE in `egrep -v '(^#|^$)' proprietary-files.txt | awk '{print $1}'`; do
    DIR=`dirname $FILE`
    if [ ! -d $OUTDIR/$DIR ]; then
        mkdir -p $OUTDIR/$DIR
    fi
    
    echo "Pulling $FILE..."
    if [ "$SRC" = "adb" ]; then
        adb.exe pull /system/$FILE $OUTDIR/$FILE
    else
        # Copy from the dump folder (e.g. tomtom_system_dump/system)
        cp "$SRC/system/$FILE" "$OUTDIR/$FILE"
    fi
done

echo "Extraction complete! Calling setup-makefiles.sh..."
./setup-makefiles.sh