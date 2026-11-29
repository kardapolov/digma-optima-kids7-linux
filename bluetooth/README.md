# Bluetooth на TS7203RW

[Русский](README.md) · [English](README.en.md) · [简体中文](README.zh-CN.md) · [К сборке планшета](../README.md)

Штатный контроллер назвал себя RTL8703BS. Через ttyS1 он принимает H5 с аппаратным управлением потоком на скорости 1 500 000 бод после загрузки штатной микропрограммы. В ядре 4.4.103 включён H4, поэтому небольшой процесс связывает физический H5 с H4 через псевдотерминал. BlueZ 5.79 получает обычный hci0. Мост согласует окно в один пакет и работает без CRC на уровне H5.

| На этом планшете | Результат |
|---|---|
| Galaxy Buds Core, воспроизведение | Подтверждён слышимый звук. A2DP, SBC, 44,1 кГц, два канала. Ключ сопряжения сохранён на microSD. После перезапуска службы и самого контроллера наушники повторно подключились без нового сопряжения. |
| Galaxy Buds Core, микрофон | Контроллер отклонил eSCO (0x09). В эксперименте удалось установить SCO с кодеком CVSD, 8 кГц. За двусторонний тест через HCI ушло 440 голосовых пакетов, получено 0. Для записи работает встроенный микрофон планшета (`digma_mic`). |
| A4Tech FB10C | Через OTG с родным приёмником 2,4 ГГц (`09da:0025`) ядро получило движение мыши. В режиме Bluetooth эта мышь использует LE. |
| Oklick 845M | Через OTG с родным приёмником (`3151:3020`) в режиме Fn+1 ядро получило нажатие Shift. При выборе Bluetooth Windows обнаружила клавиатуру по LE. Бортовой контроллер планшета поддерживает BR/EDR. |

Штатная прошивка RTL8703BS на этом экземпляре сообщает только BR/EDR. Для клавиатуры и мыши по BLE ядро уже предоставляет `CONFIG_BT_LE` и `CONFIG_UHID`, а BlueZ собран с HID over GATT. Для внешнего USB-адаптера нужно проверить привязку драйвера и наличие `le` в выводе `btmgmt info` именно для этого адаптера. В штатном ядре зарегистрирован `rtk_btusb`, универсальный `btusb` отключён. Внешний BLE-адаптер на этом экземпляре пока не проверен.

## Сборка и установка на microSD

Сначала подготовьте заводские файлы по основному руководству. Собирайте дополнительную среду в отдельном каталоге Buildroot. Сценарий проверяет оба файла Realtek по SHA-256. Патч к сторонней утилите сохраняет лицензию исходного проекта. Полученный локальный архив содержит заводскую микропрограмму. [Realtek UART](https://github.com/seuscq/rtk_hciattach/tree/8dba68d3456106a995a9ee1c0b6fdfaa61965a42) · [BlueALSA](https://github.com/arkq/bluez-alsa) · [A4Tech FB10C](https://a4tech.com/product.aspx?id=285) · [Oklick 845M PDF](https://static.oklick.ru/data/download/manuals/845m_manual.pdf)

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

Скопируйте `build/buildroot/digma-bluetooth.tgz` и `bluetooth/digma-bt` на планшет в `/tmp/`, сохранив имена файлов. Проверьте SHA-256 архива на ПК и планшете. Из USB-консоли root установите среду на загруженную microSD.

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

Консольные команды Bluetooth выполняются внутри отдельной среды на карте. Ключи сопряжения находятся в её каталоге `/var/lib/bluetooth`. Для автоматического запуска после проверки выполните `ln -s /usr/bin/digma-bt /etc/init.d/S99zdigma-bt`. В интерактивном `bluetoothctl` включите `agent on`, `default-agent`, `pairable on` и `scan on`, затем для своего устройства выполните `pair ADDRESS`, `trust ADDRESS`, `connect ADDRESS`. По окончании выполните `scan off` и `pairable off`.

```sh
digma-bt bluetoothctl
digma-bt bluealsa-cli list-pcms
digma-bt stop
digma-bt start
```
