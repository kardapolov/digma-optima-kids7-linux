#!/bin/bash
# Run in the Linux build environment. Arguments are a Buildroot rootfs and an output archive.
set -euo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
src=$(realpath "$1")
out=$(realpath -m "$2")
staging=$(mktemp -d)
trap 'rm -rf -- "$staging"' EXIT
tar -xzf "$src" -C "$staging"
cp -r "$project/linux/rootfs-overlay/." "$staging/"
find "$project/linux/rootfs-overlay" -type f -printf '%P\n' | while IFS= read -r file; do
    chmod 0644 "$staging/$file"
done
mkdir -p "$staging/config"
install -m 755 "$project/build/buildroot/gsl-touch" "$staging/usr/bin/"
if test -x "$staging/usr/bin/weston"; then
    install -D -m 0755 "$project/build/buildroot/digma-auto-rotate.so" "$staging/usr/lib/weston/digma-auto-rotate.so"
fi
install -D -m 644 "$project/build/buildroot/8723cs.ko" "$staging/lib/modules/4.4.103/extra/8723cs.ko"
chmod 755 "$staging/usr/bin/digma-wifi-scan"
chmod 755 "$staging/usr/bin/digma-connect"
ln -sf digma-connect "$staging/usr/bin/digma-sftp"
chmod 755 "$staging/etc/init.d/S45digma-wifi"
if test -x "$staging/usr/sbin/sshd"; then
    if grep -Eq '^(digma:|[^:]+:[^:]*:1000:)' "$staging/etc/passwd" "$staging/etc/group"; then
        echo "Account or ID already in use" >&2
        exit 1
    fi
    echo 'digma:x:1000:1000:DIGMA Linux:/home/digma:/bin/sh' >> "$staging/etc/passwd"
    echo 'digma:x:1000:' >> "$staging/etc/group"
    echo 'digma:*:::::::' >> "$staging/etc/shadow"
    install -d -m 0750 -o 1000 -g 1000 "$staging/home/digma"
fi
chmod 755 "$staging/etc/init.d/S00digma-boot" "$staging/etc/init.d/S99digma-ui" "$staging/usr/bin/digma-console"
# PID 1 inherits devtmpfs, sysfs, proc and the active USB gadget from the SD initramfs.
sed -i '\|^::sysinit:/bin/mount -t proc proc /proc$|d' "$staging/etc/inittab"
printf '%s\n' 'ttyGS0::respawn:/usr/bin/digma-console' >> "$staging/etc/inittab"
if test -f "$staging/etc/init.d/S70seatd"; then
    sed -i '2i export SEATD_VTBOUND=0' "$staging/etc/init.d/S70seatd"
fi
tar -czf "$out" --numeric-owner -C "$staging" .
