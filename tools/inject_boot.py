#!/usr/bin/env python3
"""
Inject a built Android/TWRP ramdisk into a stock TomTom NAV5 boot.bin or recovery.bin,
preserving exact offsets, dt.img, and the trailing DER-encoded Android BootSignature.

Usage:
  python3 inject_boot.py <stock_image.bin> <ramdisk.img> <output.img> [--trim-f2fs] [--patch-adb]
"""

import argparse
import gzip
import io
import struct
import sys


def pad4(n: int) -> int:
    return (n + 3) & ~3


def process_ramdisk(rd_bytes: bytes, trim_f2fs: bool, patch_adb: bool) -> bytes:
    if not trim_f2fs and not patch_adb:
        return rd_bytes
    raw = gzip.decompress(rd_bytes)
    out_cpio = bytearray()
    pos = 0
    while pos < len(raw):
        assert raw[pos : pos + 6] == b"070701", f"Invalid CPIO magic at {pos}"
        hdr = raw[pos : pos + 110]
        filesize = int(hdr[54:62], 16)
        namesize = int(hdr[94:102], 16)
        name_end = pos + 110 + namesize
        name = raw[pos + 110 : name_end - 1].decode(errors="replace")
        data_start = pad4(name_end)
        data_end = data_start + filesize
        rec_end = pad4(data_end)
        if trim_f2fs and name == "sbin/mkfs.f2fs":
            print(f"  Trimmed {name} ({filesize} bytes)")
            pos = rec_end
            continue
        if patch_adb and name == "default.prop":
            content = raw[data_start:data_end].decode()
            content = content.replace("ro.adb.secure=1", "ro.adb.secure=0").replace(
                "ro.secure=1", "ro.secure=0"
            )
            cb = content.encode()
            new_hdr = bytearray(hdr)
            new_hdr[54:62] = f"{len(cb):08x}".encode()
            out_cpio.extend(new_hdr)
            out_cpio.extend(raw[pos + 110 : name_end])
            out_cpio.extend(b"\x00" * (data_start - name_end))
            out_cpio.extend(cb)
            out_cpio.extend(b"\x00" * (pad4(len(cb)) - len(cb)))
            print("  Patched default.prop (ro.adb.secure=0, ro.secure=0)")
        else:
            out_cpio.extend(raw[pos:rec_end])
        pos = rec_end
        if name == "TRAILER!!!":
            break

    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9) as gz:
        gz.write(out_cpio)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stock_img", help="Path to stock boot.bin or recovery.bin")
    ap.add_argument("ramdisk_img", help="Path to built ramdisk.img or ramdisk-recovery.img")
    ap.add_argument("output_img", help="Output injected image path")
    ap.add_argument("--trim-f2fs", action="store_true", help="Remove sbin/mkfs.f2fs to fit stock slot")
    ap.add_argument("--patch-adb", action="store_true", help="Force ro.adb.secure=0 and ro.secure=0 in default.prop")
    ap.add_argument("--extra-cmdline", default="androidboot.selinux=permissive")
    args = ap.parse_args()

    with open(args.stock_img, "rb") as f:
        data = bytearray(f.read())
    with open(args.ramdisk_img, "rb") as f:
        rd = f.read()

    magic, ksize, kaddr, rsize, raddr, ssize, saddr, taddr, psize, dt_size, unused = struct.unpack(
        "<8s10I", data[:48]
    )
    assert magic == b"ANDROID!", f"Bad boot image magic: {magic}"
    align = lambda x: ((x + psize - 1) // psize) * psize
    ramdisk_off = psize + align(ksize)

    rd = process_ramdisk(rd, trim_f2fs=args.trim_f2fs, patch_adb=args.patch_adb)
    print(f"Ramdisk size: {len(rd)} bytes (stock slot: {rsize} bytes)")

    old_rd_slot = align(rsize)
    if len(rd) <= rsize:
        data[ramdisk_off : ramdisk_off + old_rd_slot] = b"\x00" * old_rd_slot
        data[ramdisk_off : ramdisk_off + len(rd)] = rd
    else:
        print("  Repacking boot image with expanded ramdisk slot (updating header & shifting DT/signature)...")
        orig_len = len(data)
        old_tail_off = ramdisk_off + old_rd_slot
        tail_len = align(ssize) + align(dt_size)
        # Preserve trailing DER BootSignature (up to 4096 bytes after DT) if present
        sig_area = data[old_tail_off + tail_len : old_tail_off + tail_len + 4096]
        sig_end = len(sig_area.rstrip(b"\x00"))
        tail = bytes(data[old_tail_off : old_tail_off + tail_len + sig_end])
        new_rd_slot = align(len(rd))
        new_total = ramdisk_off + new_rd_slot + len(tail)
        if new_total > orig_len:
            sys.exit(f"ERROR: repacked image ({new_total}) exceeds partition image ({orig_len})")
        out = bytearray(orig_len)
        out[:ramdisk_off] = data[:ramdisk_off]
        struct.pack_into("<I", out, 16, len(rd))
        out[ramdisk_off : ramdisk_off + len(rd)] = rd
        out[ramdisk_off + new_rd_slot : ramdisk_off + new_rd_slot + len(tail)] = tail
        data = out

    if args.extra_cmdline:
        cmdline = data[64:576].rstrip(b"\x00").decode()
        if args.extra_cmdline not in cmdline:
            cmdline = f"{cmdline} {args.extra_cmdline}"
            cb = cmdline.encode()
            assert len(cb) < 512
            data[64:576] = cb.ljust(512, b"\x00")

    with open(args.output_img, "wb") as f:
        f.write(data)
    print(f"Wrote {args.output_img} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
