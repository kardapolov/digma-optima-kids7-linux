# TS7203RW 的蓝牙支持

[Русский](README.md) · [English](README.en.md) · [简体中文](README.zh-CN.md) · [平板构建指南](../README.zh-CN.md)

板载控制器识别为 RTL8703BS。加载原厂固件后，它通过 ttyS1 使用 H5 协议通信，波特率为 1,500,000，并启用硬件流控。4.4.103 内核支持 H4。用户态程序将 H5 串口桥接到内核的 H4 伪终端，使 BlueZ 5.79 可以使用 hci0。H5 协商的发送窗口为一个数据包，未启用 H5 CRC。

| 实测项目 | 结果 |
|---|---|
| Galaxy Buds Core 播放 | 已听到声音。使用 A2DP、SBC、44.1 kHz、双声道。配对密钥已保存在 microSD 上。重启蓝牙服务和控制器后，耳机成功重新连接，无需再次配对。 |
| Galaxy Buds Core 麦克风 | 控制器拒绝了 eSCO 连接（0x09）。试验中成功建立了 8 kHz CVSD 的 SCO 连接。双向测试通过 HCI 发出 440 个语音包，收到 0 个。录音可使用平板内置麦克风（`digma_mic`）。 |
| A4Tech FB10C | 通过 USB OTG 接入原配 2.4 GHz 接收器（`09da:0025`）后，内核收到了鼠标移动事件。此鼠标的蓝牙模式使用 LE。 |
| Oklick 845M | 通过 USB OTG 接入原配接收器（`3151:3020`），按 Fn+1 选择 2.4 GHz 模式后，内核收到了 Shift 键事件。在蓝牙模式下，Windows 通过 LE 发现了键盘。平板内置控制器支持 BR/EDR。 |

这台平板的 RTL8703BS 使用原厂固件时仅报告支持 BR/EDR。内核已启用 `CONFIG_BT_LE` 和 `CONFIG_UHID`，BlueZ 也已包含 HID over GATT。使用外接 USB 适配器时，需确认驱动已绑定，并在该控制器的 `btmgmt info` 输出中检查是否支持 `le`。原厂内核注册了 `rtk_btusb`，通用驱动 `btusb` 未启用。这台平板尚未测试外接 BLE 适配器。

## 构建并安装到 microSD

先按主指南准备原厂文件，再用独立的 Buildroot 输出目录构建可选蓝牙环境。脚本会校验两个 Realtek 文件的 SHA-256。针对外部工具的补丁沿用上游许可证。本地生成的归档包含原厂固件。 [Realtek UART](https://github.com/seuscq/rtk_hciattach/tree/8dba68d3456106a995a9ee1c0b6fdfaa61965a42) · [BlueALSA](https://github.com/arkq/bluez-alsa) · [A4Tech FB10C](https://a4tech.com/product.aspx?id=285) · [Oklick 845M PDF](https://static.oklick.ru/data/download/manuals/845m_manual.pdf)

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

将 `build/buildroot/digma-bluetooth.tgz` 和 `bluetooth/digma-bt` 复制到平板的 `/tmp/` 中，保留原文件名。对比电脑和平板上归档的 SHA-256。在 USB root 控制台中执行以下命令，将蓝牙环境安装到当前启动的 microSD 系统上。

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

蓝牙命令在卡上的独立运行环境中执行，配对密钥保存在该环境的 `/var/lib/bluetooth` 目录。测试成功后，可执行 `ln -s /usr/bin/digma-bt /etc/init.d/S99zdigma-bt` 启用开机自启动。在交互式 `bluetoothctl` 中依次执行 `agent on`、`default-agent`、`pairable on` 和 `scan on`。找到自己的设备后，执行 `pair ADDRESS`、`trust ADDRESS` 和 `connect ADDRESS`。完成后执行 `scan off` 和 `pairable off`。

```sh
digma-bt bluetoothctl
digma-bt bluealsa-cli list-pcms
digma-bt stop
digma-bt start
```
