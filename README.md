# Нативный Linux на DIGMA Optima Kids 7

[Русский](README.md) · [English](README.en.md) · [简体中文](README.zh-CN.md)

Проверен холодный старт с microSD до сенсорного рабочего стола Weston 14.0.1. На экземпляре TS7203RW с платой YK86VW-3126C-V1.0 и RK3126C штатный U-Boot читает ядро 4.4.103 #23 и initramfs с карты. Buildroot 2025.02.20 работает с корнем ext4 на карте. После выключения можно извлечь карту и обычной кнопкой питания запустить Android.

![Кнопка «Пуск» и открытые окна на планшете](docs/desktop.png)

Коснитесь значка с четырьмя квадратами в левом верхнем углу, чтобы открыть **Пуск**. В меню можно запустить терминал, Midnight Commander, редактор, Python, SSH или SFTP, а также открыть управление яркостью и питанием.

![Меню программ](docs/programs.png)

Справа от «Пуска» отображаются открытые окна. Коснитесь названия, чтобы переключиться на окно. Стрелка ↓ отмечает свёрнутое окно. Если названия не помещаются, коснитесь счётчика страниц справа.

В терминале коснитесь области текста, чтобы показать экранную клавиатуру. Повторное касание этой области скрывает клавиатуру.

## Что проверено

| Узел | Результат на этом экземпляре |
|---|---|
| Экран и ввод | LVDS 1024×600, одно касание GSLX680, экранная клавиатура и яркость. С датчиком SC7A20 работает автоповорот. В книжном положении команда `uname` с экранной клавиатуры вернула `Linux`. |
| Сеть | Wi-Fi 2,4 ГГц, WPA2, DHCP, TLS. Проверены SSH по ключу и передача файла по SFTP. |
| Терминал | `mc` открывает двухпанельный файловый менеджер Midnight Commander (F10 — выход). `python3` запускает интерактивный Python. С планшета можно подключиться к другому компьютеру командой `ssh user@host` или передать файлы через `sftp user@host`. |
| USB и питание | Консоль CDC ACM, показания батареи, штатное выключение и повторный старт от батареи. |
| Встроенный микрофон | Проверен хлопком. Вход `digma_mic` выбирает Main Mic и берёт правый канал кодека RK312x. Запись пяти секунд в WAV: `arecord -D digma_mic -f S16_LE -r 16000 -c 1 -d 5 mic.wav`. |
| Bluetooth | Контроллер RTL8703BS ответил на UART H5 через ttyS1. Штатная микропрограмма загружена в RAM контроллера. Экспериментальный мост зарегистрировал hci0. На Galaxy Buds Core подтверждён слышимый стереозвук A2DP/SBC. Микрофон HFP пока не передаёт звук. Встроенный контроллер поддерживает BR/EDR, без LE. [Инструкция по Bluetooth](bluetooth/README.md). |

## Как определить совместимость

Проверяли содержимое загрузочных разделов и активное дерево устройств относительно заводской rev2. Совпадение маркировки платы или номера сборки Android недостаточно. В этой ревизии внутренняя NAND работает через Rockchip FTL. Для загрузки с карты исправлена копия DTB на microSD: контакт обнаружения карты `emmccd-gpios` для `dwmmc@10214000` перенесён на GPIO2_7. Загрузочная область карты содержит заводское ядро, исправленный ресурс и два экземпляра пересобранного образа. Для rev1 аппаратная проверка ещё нужна.

## Сборка образа microSD

Используйте Linux на x86-64, обычную среду сборки Buildroot, Python 3, dpkg-deb, simg2img, e2fsprogs, cpio, rsync, bc, unzip и GNU tar. Скачайте три входных файла в `downloads/` под именами из команд ниже. Пакет Debian — busybox-static armhf версии `1:1.35.0-4+deb12u1+b1`. Сверьте SHA-256 перед сборкой. [DIGMA rev2](https://www.ddixlab.com/public/digma/tabletpc/optima/optima_kids7_ts7203rw/rev2/) · [Buildroot](https://buildroot.org/downloads/buildroot-2025.02.20.tar.xz) · [Debian BusyBox](https://snapshot.debian.org/file/a90d4d0faf10938cfa9b5287663e4ad910a81287) · [rkdeveloptool](https://github.com/rockchip-linux/rkdeveloptool) · [Denver TAQ-102](https://github.com/spectalive/taq102)

```
rev2.zip                 88afdac7aec1077affbc8ddc98d9a150ee36e7b6a3504294eca6e030aa3f6cdf
buildroot-2025.02.20.tar.xz fa79fa606387b3d485a6cfd30eb2302b2cc30775ffb668f2a1269ff4c9674b6b
busybox-static armhf     2f68dbeaebeda49f3cde34ac421d5add85fb1c837ff7c4a4971945340d9d66ff
stock recovery.bin       34f2c48ae27e5788ee670f138e032b9c2eb4c2fd52db2e191b2a6cd8298c44ce
stock board.dtb          37697c05986ed4e4510a7ad39dfc5d811751f590dd38e8a3113d7475e0e7c1ba
```

Запускайте из корня репозитория. Каталог сборки должен находиться на Linux-файловой системе. Число `30253056` — ёмкость проверенной SD16G в секторах по 512 байт. Для другой карты подставьте её фактическую ёмкость. Значение можно прочитать на Linux командой `lsblk -bd -o NAME,SIZE,MODEL,TRAN`, разделив размер карты в байтах на 512.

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

Результат — файл `build/buildroot/digma-sd.img`. Запишите его на отдельную microSD программой записи образов с проверкой чтением. Выбор карты определяет, какие данные будут перезаписаны. Вставьте карту в выключенный планшет, отсоедините USB и нажмите питание. Чистая сборка проверена на ПК. Подтверждение холодной загрузки относится к ранее установленной системе на исходной SD16G.

## Проверка и возврат

Подключите USB и откройте последовательный порт CDC ACM. На ПК с Python и pyserial запустите `python linux_console.py`. USB даёт локальный доступ root. Для настройки Wi-Fi с ПК служит `python wifi_setup.py` с Tk. Для SSH установите собственный открытый ключ в `/home/digma/.ssh/authorized_keys` с владельцем digma и правами 0700 для каталога и 0600 для файла.

```sh
uname -a
head -n 12 /proc/cpuinfo
cat /proc/cmdline
awk '$2 == "/"' /proc/mounts
printf 'DIGMA-SHELL-OK\n'
```

Ожидаются `storagemedia=sd`, `/dev/mmcblk0p1` и `DIGMA-SHELL-OK`. Для возврата в Android выполните `poweroff`, извлеките microSD после выключения и нажмите питание. На тестовом экземпляре ранее отдельно заменяли recovery и сохранили заводскую копию. Android может восстановить штатный recovery при загрузке. Сборка SD-образа обходится без записи во внутренние разделы. Для восстановления внутреннего recovery нужны своя резервная копия, сверенная разметка и подтверждённый вход в Loader.

## Лицензия и происхождение

Собственный код опубликован под [MIT + NO CLAUDE (MITNC-1.0)](LICENSE). Для фрагментов Weston действуют [условия Weston](docs/COPYING-Weston). Заводское ядро, DTB, микропрограммы и модули извлекаются локально. Исходный метод проверки заимствован из проекта Denver TAQ-102. Геометрия разделов и распиновка проверены на DIGMA.

Условия MIT продолжают действовать для версий, уже опубликованных под этой лицензией. [Прежняя лицензия](https://github.com/kardapolov/digma-optima-kids7-linux/blob/815c2bb5e5cdc2c106fc2c686f66291b85b32622/LICENSE)
