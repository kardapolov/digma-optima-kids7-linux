# Native Linux on the DIGMA Optima Kids 7

[Русский](README.md) · [English](README.en.md) · [简体中文](README.zh-CN.md)

The TS7203RW with board YK86VW-3126C-V1.0 and an RK3126C cold-boots from microSD to a Weston 14.0.1 touch desktop. Its factory U-Boot loads kernel 4.4.103 #23 and an initramfs from the card. Buildroot 2025.02.20 mounts the card’s ext4 partition as root. Shut down, remove the card and press Power to boot Android.

![Start and the open windows on the tablet](docs/desktop.png)

Tap the four-square **Start** icon at the top left. Choose Terminal, Midnight Commander, the editor, Python, SSH or SFTP, or open the brightness and power controls.

![Programs menu](docs/programs.png)

Open windows appear to the right of Start. Tap a title to switch to that window. A ↓ marks a minimized window. If the titles span multiple pages, tap the page counter on the right.

Tap the text area in a terminal to show the on-screen keyboard. Tap the text area again to hide it.

## Hardware tested

| Component | Observed on this unit |
|---|---|
| Display and input | 1024×600 LVDS, GSLX680 single touch, on-screen keyboard and backlight controls. The SC7A20 accelerometer drives automatic rotation. Typing `uname` in portrait returned `Linux`. |
| Network | 2.4 GHz Wi-Fi, WPA2, DHCP and TLS. Public-key SSH and an SFTP file transfer were verified. |
| Terminal | Run `mc` to open the Midnight Commander two-panel file manager (F10 to quit), or `python3` for an interactive Python prompt. From the tablet, use `ssh user@host` to log in to another computer or `sftp user@host` to transfer files. |
| USB and power | CDC ACM console, battery readings, orderly shutdown and cold boot on battery. |
| Built-in microphone | Verified with a hand clap. The `digma_mic` input selects Main Mic and uses the right channel of the RK312x codec. Record five seconds to WAV with `arecord -D digma_mic -f S16_LE -r 16000 -c 1 -d 5 mic.wav`. |
| Bluetooth | The RTL8703BS answered over H5 on ttyS1. Factory firmware was loaded into controller RAM. An experimental transport bridge registered hci0. Audible A2DP/SBC stereo playback was verified on Galaxy Buds Core. HFP microphone input is still unavailable. The integrated controller reports BR/EDR without LE. [Bluetooth guide](bluetooth/README.en.md). |

## Identify a compatible unit

The boot partition contents and active device tree on the tested unit matched the rev2 factory inputs. Board markings and the Android build number alone do not establish a match. This revision uses internal NAND with the Rockchip FTL. On the SD copy of the DTB, `emmccd-gpios` for `dwmmc@10214000` points to GPIO2_7 for card detection. The SD boot area contains the factory kernel, corrected resource and two copies of the rebuilt image. Hardware testing on rev1 is still needed.

## Build a microSD image

Use an x86-64 Linux host with the standard Buildroot dependencies, Python 3, dpkg-deb, simg2img, e2fsprogs, cpio, rsync, bc, unzip and GNU tar. Download the three inputs into `downloads/` using the filenames in the commands below. Use Debian busybox-static armhf version `1:1.35.0-4+deb12u1+b1`. Check the SHA-256 hashes before building. [DIGMA rev2](https://www.ddixlab.com/public/digma/tabletpc/optima/optima_kids7_ts7203rw/rev2/) · [Buildroot](https://buildroot.org/downloads/buildroot-2025.02.20.tar.xz) · [Debian BusyBox](https://snapshot.debian.org/file/a90d4d0faf10938cfa9b5287663e4ad910a81287) · [rkdeveloptool](https://github.com/rockchip-linux/rkdeveloptool) · [Denver TAQ-102](https://github.com/spectalive/taq102)

```
rev2.zip                 88afdac7aec1077affbc8ddc98d9a150ee36e7b6a3504294eca6e030aa3f6cdf
buildroot-2025.02.20.tar.xz fa79fa606387b3d485a6cfd30eb2302b2cc30775ffb668f2a1269ff4c9674b6b
busybox-static armhf     2f68dbeaebeda49f3cde34ac421d5add85fb1c837ff7c4a4971945340d9d66ff
stock recovery.bin       34f2c48ae27e5788ee670f138e032b9c2eb4c2fd52db2e191b2a6cd8298c44ce
stock board.dtb          37697c05986ed4e4510a7ad39dfc5d811751f590dd38e8a3113d7475e0e7c1ba
```

Run from the repository root. Place the build directory on a Linux filesystem. The tested SD16G has `30253056` sectors of 512 bytes. Substitute the actual sector count for your card. On Linux, `lsblk -bd -o NAME,SIZE,MODEL,TRAN` shows the capacity in bytes. Divide it by 512.

```sh
P="$PWD"
OUT="$HOME/build-digma/out"
BR="$HOME/build-digma/buildroot-2025.02.20"
mkdir -p "$HOME/build-digma"
tar -xJf downloads/buildroot-2025.02.20.tar.xz -C "$HOME/build-digma"
python3 prepare-inputs.py downloads/rev2.zip downloads/busybox-static-armhf.deb
make -C "$BR" O="$OUT" BR2_DEFCONFIG="$P/linux/buildroot_defconfig" defconfig
make -C "$BR" O="$OUT" BR2_GLOBAL_PATCH_DIR="$P/linux/patches" -j"$(nproc)"
sh linux/build-board-tools.sh "$OUT"
sudo bash linux/prepare-sd-rootfs.sh "$OUT/images/rootfs.tar.gz" build/buildroot/sd-rootfs.tar.gz
python3 build_sd_buildroot.py --sectors 30253056
sudo bash linux/make-card-image.sh
```

The output is `build/buildroot/digma-sd.img`. Use an image writer with read-back verification and a dedicated microSD. The selected card’s contents will be overwritten. Insert it with the tablet off, disconnect USB and press Power. The clean build was checked on the host. The cold-boot result is from the system previously installed on the original SD16G.

## Verify the boot and return to Android

Connect USB and open its CDC ACM serial port. On a PC with Python and pyserial, run `python linux_console.py`. The physical USB console grants root access. Use `python wifi_setup.py` with Tk to configure Wi-Fi. For SSH, provision your public key in `/home/digma/.ssh/authorized_keys`. Use owner digma, mode 0700 for the directory and 0600 for the file.

```sh
uname -a
head -n 12 /proc/cpuinfo
cat /proc/cmdline
awk '$2 == "/"' /proc/mounts
printf 'DIGMA-SHELL-OK\n'
```

Look for `storagemedia=sd`, `/dev/mmcblk0p1` and `DIGMA-SHELL-OK`. To boot Android, run `poweroff`, remove the microSD after shutdown and press Power. A separate, earlier experiment replaced internal recovery on this unit after backing it up. Android can restore factory recovery at startup. The SD image build requires no internal partition writes. Restoring internal recovery requires your own backup, verified partition map and tested Loader entry.

## License and credits

Original project code is available under [MIT + NO CLAUDE (MITNC-1.0)](LICENSE). Weston excerpts retain the [Weston terms](docs/COPYING-Weston). Extract the factory kernel, DTB, firmware and modules locally. The Denver TAQ-102 project informed the test procedure. Partition geometry and wiring were verified on the DIGMA.

Earlier versions published under MIT remain available under their original terms. [Previous license](https://github.com/kardapolov/digma-optima-kids7-linux/blob/815c2bb5e5cdc2c106fc2c686f66291b85b32622/LICENSE)
