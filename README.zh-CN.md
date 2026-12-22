# 在 DIGMA Optima Kids 7 上运行原生 Linux

[Русский](README.md) · [English](README.en.md) · [简体中文](README.zh-CN.md)

已在 TS7203RW 实机上验证从 microSD 冷启动到 Weston 14.0.1 触控桌面。主板型号为 YK86VW-3126C-V1.0，处理器为 RK3126C。原厂 U-Boot 从卡上加载 4.4.103 #23 内核和 initramfs，Buildroot 2025.02.20 将卡上的 ext4 分区挂载为根文件系统。关机后拔出卡，按电源键即可启动 Android。

![平板上的开始图标和已打开的窗口](docs/desktop.png)

点按左上角由四个小方块组成的**开始**图标。可以从菜单启动终端、Midnight Commander、文本编辑器、Python、SSH 和 SFTP，也可以打开亮度或电源控制窗口。

![程序菜单](docs/programs.png)

开始图标右侧显示已打开的窗口。点按标题即可切换窗口，↓ 表示窗口已最小化。如果一页放不下所有标题，点按右侧页码即可翻页。

在终端中，点按文字区域即可显示屏幕键盘，再次点按文字区域即可收起。

## 实机验证结果

| 部件 | 在这台设备上的结果 |
|---|---|
| 显示与输入 | LVDS 屏幕分辨率为 1024×600。已验证 GSLX680 单点触控、屏幕键盘和背光调节。SC7A20 加速度计驱动屏幕自动旋转。在竖屏下用屏幕键盘输入 `uname`，终端返回 `Linux`。 |
| 网络 | 已验证 2.4 GHz Wi-Fi、WPA2、DHCP、TLS、SSH 公钥登录和 SFTP 文件传输。 |
| 终端 | 输入 `mc` 打开 Midnight Commander 双栏文件管理器，按 F10 退出。输入 `python3` 进入 Python 交互环境。在平板上可用 `ssh user@host` 登录其他计算机，或用 `sftp user@host` 传输文件。 |
| USB 与电源 | 已验证 CDC ACM 串口控制台、电池状态读取、正常关机和电池供电冷启动。 |
| 内置麦克风 | 已用拍手声验证。`digma_mic` 输入自动选择 Main Mic，取 RK312x 编解码器的右声道。运行 `arecord -D digma_mic -f S16_LE -r 16000 -c 1 -d 5 mic.wav` 可录制 5 秒单声道 WAV。 |
| 蓝牙 | RTL8703BS 通过 ttyS1 上的 H5 协议响应。原厂固件已加载到控制器 RAM，实验性传输桥已成功注册 hci0。Galaxy Buds Core 已实测可通过 A2DP/SBC 播放立体声。HFP 麦克风尚未取得音频数据。内置控制器报告支持 BR/EDR，不支持 LE。[蓝牙使用说明](bluetooth/README.zh-CN.md)。 |

## 确认硬件兼容性

测试机的启动分区内容和运行中的设备树均与 rev2 原厂固件匹配。仅凭主板丝印或 Android 构建号无法确定硬件版本。本机的内置 NAND 通过 Rockchip FTL 访问。在 microSD 上的 DTB 副本中，`dwmmc@10214000` 的 `emmccd-gpios` 已改为 GPIO2_7，以便启动时检测到卡。卡上的启动区包含原厂内核、修改后的资源和两份重新打包的启动镜像。rev1 仍待实机验证。

## 构建 microSD 镜像

请在 x86-64 Linux 主机上安装 Buildroot 的常规编译依赖，以及 Python 3、dpkg-deb、simg2img、e2fsprogs、cpio、rsync、bc、unzip 和 GNU tar。将三个输入文件下载到 `downloads/`，文件名见下方命令。Debian 的 busybox-static 应选用 armhf 架构、`1:1.35.0-4+deb12u1+b1` 版本。开始编译前请核对 SHA-256。 [DIGMA rev2](https://www.ddixlab.com/public/digma/tabletpc/optima/optima_kids7_ts7203rw/rev2/) · [Buildroot](https://buildroot.org/downloads/buildroot-2025.02.20.tar.xz) · [Debian BusyBox](https://snapshot.debian.org/file/a90d4d0faf10938cfa9b5287663e4ad910a81287) · [rkdeveloptool](https://github.com/rockchip-linux/rkdeveloptool) · [Denver TAQ-102](https://github.com/spectalive/taq102)

```
rev2.zip                 88afdac7aec1077affbc8ddc98d9a150ee36e7b6a3504294eca6e030aa3f6cdf
buildroot-2025.02.20.tar.xz fa79fa606387b3d485a6cfd30eb2302b2cc30775ffb668f2a1269ff4c9674b6b
busybox-static armhf     2f68dbeaebeda49f3cde34ac421d5add85fb1c837ff7c4a4971945340d9d66ff
stock recovery.bin       34f2c48ae27e5788ee670f138e032b9c2eb4c2fd52db2e191b2a6cd8298c44ce
stock board.dtb          37697c05986ed4e4510a7ad39dfc5d811751f590dd38e8a3113d7475e0e7c1ba
```

在仓库根目录执行命令，构建目录应位于 Linux 文件系统中。实测 SD16G 卡有 `30253056` 个 512 字节扇区。使用其他卡时，请代入实际扇区数。Linux 命令 `lsblk -bd -o NAME,SIZE,MODEL,TRAN` 可显示字节数，将其除以 512 即可。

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

生成的文件为 `build/buildroot/digma-sd.img`。用支持写后回读校验的镜像工具，将它写入专用 microSD。所选卡上的数据会被覆盖。平板关机后插卡，断开 USB，再按电源键。已在主机上检查从零开始的构建；冷启动实测结果来自之前安装在原 SD16G 卡上的系统。

## 验证启动与返回 Android

连接 USB，打开 CDC ACM 串口。在安装了 Python 和 pyserial 的电脑上运行 `python linux_console.py`。通过物理 USB 控制台可以获得 root 权限。在带有 Tk 的电脑上运行 `python wifi_setup.py` 可配置 Wi-Fi。如需使用 SSH，将自己的公钥写入 `/home/digma/.ssh/authorized_keys`，将所有者设为 digma，目录权限设为 0700，文件权限设为 0600。

```sh
uname -a
head -n 12 /proc/cpuinfo
cat /proc/cmdline
awk '$2 == "/"' /proc/mounts
printf 'DIGMA-SHELL-OK\n'
```

检查输出中是否包含 `storagemedia=sd`、`/dev/mmcblk0p1` 和 `DIGMA-SHELL-OK`。要返回 Android，执行 `poweroff`，待关机后拔卡，再按电源键。此前的一次独立测试在备份后更换了测试机的内置 recovery。Android 启动时可能恢复原厂 recovery。构建 SD 镜像无需写入内置分区。恢复内置 recovery 需要本机备份、核实过的分区表和经过测试的 Loader 进入方法。

## 许可证与致谢

项目原创代码采用 [MIT + NO CLAUDE (MITNC-1.0)](LICENSE)。Weston 代码片段遵循 [Weston 原有许可条款](docs/COPYING-Weston)。原厂内核、DTB、固件及模块均需在本地提取。测试方法参考了 Denver TAQ-102 项目，分区布局和引脚连接则在 DIGMA 实机上核实。

此前以 MIT 许可发布的版本仍适用原有条款。[原许可证](https://github.com/kardapolov/digma-optima-kids7-linux/blob/815c2bb5e5cdc2c106fc2c686f66291b85b32622/LICENSE)
