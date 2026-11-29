#!/bin/bash
# Build a regular disk image from the checked boot prefix and rootfs archive.
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/buildroot
image="$out/digma-sd.img"
test ! -e "$image" && test ! -L "$image" || { echo "$image already exists" >&2; exit 1; }
sectors=$(python3 - "$out/sd-boot-area.img" <<'PY'
import struct, sys
with open(sys.argv[1], "rb") as file:
    mbr = file.read(512)
start, length = struct.unpack_from("<II", mbr, 454)
if mbr[510:] != b"\x55\xaa" or start != 524288 or length < 262144:
    raise ValueError("Unexpected partition layout")
print(length)
PY
)
stage=$(mktemp -d)
work=$(mktemp -d "$out/.image.XXXXXX")
trap 'rm -rf -- "$stage" "$work"' EXIT
tar --numeric-owner -xzf "$out/sd-rootfs.tar.gz" -C "$stage"
features=has_journal,ext_attr,resize_inode,dir_index,filetype,extent,64bit,flex_bg,sparse_super,large_file,huge_file,uninit_bg,dir_nlink,extra_isize
truncate -s "$((sectors*512))" "$work/root.ext4"
mke2fs -q -F -t ext4 -O "none,$features" -b 4096 -m 0 -L DIGMA_LINUX -d "$stage" "$work/root.ext4"
e2fsck -fn "$work/root.ext4"
cp --sparse=always "$out/sd-boot-area.img" "$work/card.img"
dd if="$work/root.ext4" of="$work/card.img" bs=1M seek=256 conv=sparse,notrunc status=none
truncate -s "$(((524288+sectors)*512))" "$work/card.img"
ln "$work/card.img" "$image"
ls -lh "$image"
