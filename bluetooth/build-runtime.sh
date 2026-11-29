#!/bin/bash
# Package a private, on-card Bluetooth runtime from a clean Buildroot tree.
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(realpath "$1")
src=$(realpath "$2")
rev=8dba68d3456106a995a9ee1c0b6fdfaa61965a42
test "$(git -C "$src" rev-parse HEAD)" = "$rev"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
root="$stage/runtime"
mkdir -p "$root" build/buildroot
tar xzf "$out/images/rootfs.tar.gz" -C "$root"
test -x "$root/usr/bin/bluealsa" && test -e "$root/usr/lib/libasound.so.2"
test -x "$root/usr/bin/aplay" && test -x "$root/usr/bin/bluetoothctl"
mkdir -p "$root/lib/firmware/rtlbt" "$root/usr/local/bin"
simg2img stock/rev2/vendor.bin "$stage/vendor.img"
for part in fw config; do
    debugfs -R "dump /etc/firmware/rtl8703bs_$part $root/lib/firmware/rtlbt/rtl8703b_$part" "$stage/vendor.img"
done
(
    cd "$root/lib/firmware/rtlbt"
    sha256sum -c <<'HASH'
9f08324bc2dab7ac881efb394efce3e7348323f6f7e42bfc788383b6543544ef  rtl8703b_fw
80c10eeb19070e91e0acbc9d7d379fb902c2587881d7c621f6763a33379aa3ef  rtl8703b_config
HASH
)
for file in hciattach.c hciattach.h hciattach_rtk.c; do
    git -C "$src" show "$rev:$file" > "$stage/$file"
done
# This kernel supplies H4. Hand the initialized UART to the H5 bridge before
# the upstream utility attempts to register the unsupported H5 line discipline.
sed -i 's/\r$//' "$stage/hciattach.c" "$stage/hciattach_rtk.c"
patch -d "$stage" -p1 < bluetooth/rtk-init.patch
cc="$out/host/bin/arm-linux-gcc"
"$cc" -D_GNU_SOURCE -O2 "$stage/hciattach.c" "$stage/hciattach_rtk.c" -o "$root/usr/local/bin/rtk-init"
"$cc" -O2 -Wall -Wextra -Werror bluetooth/h5-bridge.c -o "$root/usr/local/bin/h5-bridge"
tar czf build/buildroot/digma-bluetooth.tgz -C "$root" .
