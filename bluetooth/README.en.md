# Bluetooth on the TS7203RW

[Русский](README.md) · [English](README.en.md) · [简体中文](README.zh-CN.md) · [Tablet build](../README.en.md)

The onboard controller identifies as RTL8703BS. After the factory firmware loads, it speaks H5 over ttyS1 at 1,500,000 baud with hardware flow control. Kernel 4.4.103 supplies H4. A userspace bridge connects the H5 UART to a kernel H4 pseudo-terminal, giving BlueZ 5.79 an hci0 adapter. The bridge negotiates a one-packet window and disables H5 CRC.

| Tested on this unit | Result |
|---|---|
| Galaxy Buds Core playback | Audible sound confirmed using A2DP, SBC, 44.1 kHz and two channels. The pairing key persisted on microSD. After restarting the service and controller, the earbuds reconnected without pairing again. |
| Galaxy Buds Core microphone | The controller rejected eSCO (0x09). An experimental SCO connection succeeded with 8 kHz CVSD. The duplex test sent 440 voice packets over HCI and received zero. The tablet's built-in microphone (`digma_mic`) works for recording. |
| A4Tech FB10C | With the original 2.4 GHz receiver (`09da:0025`) on USB OTG, the kernel received pointer motion. This mouse uses LE in Bluetooth mode. |
| Oklick 845M | With the original receiver (`3151:3020`) on USB OTG and Fn+1 selected, the kernel received a Shift press. In Bluetooth mode Windows discovered the keyboard over LE. The tablet’s onboard controller supports BR/EDR. |

The factory RTL8703BS firmware on this unit reports BR/EDR only. The kernel has `CONFIG_BT_LE` and `CONFIG_UHID` enabled, and BlueZ includes HID over GATT. For an external USB adapter, verify that a driver binds and that `btmgmt info` lists `le` for that controller. The stock kernel registers `rtk_btusb` and has generic `btusb` disabled. An external BLE adapter has yet to be tested on this unit.

## Build and install on microSD

Prepare the factory inputs using the main guide first. Use a separate Buildroot output directory for this optional runtime. The script checks both Realtek files by SHA-256. The patch to the external utility retains the upstream license. The resulting local archive includes the factory firmware. [Realtek UART](https://github.com/seuscq/rtk_hciattach/tree/8dba68d3456106a995a9ee1c0b6fdfaa61965a42) · [BlueALSA](https://github.com/arkq/bluez-alsa) · [A4Tech FB10C](https://a4tech.com/product.aspx?id=285) · [Oklick 845M PDF](https://static.oklick.ru/data/download/manuals/845m_manual.pdf)

```sh
P="$PWD"
BT_OUT="$HOME/build-digma/bt-out"
BR="$HOME/build-digma/buildroot-2025.02.20"
mkdir -p build
cat linux/buildroot_defconfig bluetooth/buildroot.fragment > build/bt.defconfig
make -C "$BR" O="$BT_OUT" BR2_DEFCONFIG="$P/build/bt.defconfig" defconfig
make -C "$BR" O="$BT_OUT" BR2_GLOBAL_PATCH_DIR="$P/linux/patches" -j"$(nproc)"
git clone https://github.com/seuscq/rtk_hciattach.git build/rtk_hciattach
git -C build/rtk_hciattach checkout --detach 8dba68d3456106a995a9ee1c0b6fdfaa61965a42
sudo bash bluetooth/build-runtime.sh "$BT_OUT" "$P/build/rtk_hciattach"
```

Copy `build/buildroot/digma-bluetooth.tgz` and `bluetooth/digma-bt` to `/tmp/` on the tablet, keeping their filenames. Compare the archive’s SHA-256 on the PC and tablet. From the USB root console, install onto the running microSD system.

```sh
(
  set -eu
  grep -qx TS7203RW-BUILDROOT-01 /etc/digma-sd-id
  test "$(cat /sys/class/block/mmcblk0/device/type)" = SD
  awk '$1=="/dev/mmcblk0p1" && $2=="/" && $3=="ext4" {ok=1} END {exit !ok}' /proc/mounts
  test ! -e /opt/digma-bluetooth && test ! -e /usr/bin/digma-bt
  mkdir /opt/digma-bluetooth
  gzip -dc /tmp/digma-bluetooth.tgz | tar xf - -C /opt/digma-bluetooth
  cp /tmp/digma-bt /usr/bin/digma-bt && chmod 755 /usr/bin/digma-bt
  digma-bt start && digma-bt status
)
```

Bluetooth commands run inside a dedicated runtime on the card. Its `/var/lib/bluetooth` stores pairing keys. To enable autostart after testing, run `ln -s /usr/bin/digma-bt /etc/init.d/S99zdigma-bt`. In interactive `bluetoothctl`, run `agent on`, `default-agent`, `pairable on` and `scan on`. For your accessory, run `pair ADDRESS`, `trust ADDRESS`, then `connect ADDRESS`. Finish with `scan off` and `pairable off`.

```sh
digma-bt bluetoothctl
digma-bt bluealsa-cli list-pcms
digma-bt stop
digma-bt start
```
