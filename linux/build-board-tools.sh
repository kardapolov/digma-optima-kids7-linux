#!/bin/sh
set -eu
project=$(cd "$(dirname "$0")/.." && pwd)
host=$(realpath "$1")/host
dest="$project/build/buildroot"
mkdir -p "$dest"
"$host/bin/arm-linux-gcc" -O2 -Wall -Wextra -Werror "$project/linux/gsl-touch.c" -o "$dest/gsl-touch"
# pkg-config is Buildroot's host wrapper targeting the ARM staging directory.
"$host/bin/arm-linux-gcc" -O2 -Wall -Wextra -Werror -fPIC -shared "$project/linux/auto-rotate.c" \
    $("$host/bin/pkg-config" --cflags --libs libweston-14 wayland-server) -o "$dest/digma-auto-rotate.so"
