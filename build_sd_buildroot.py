"""Build the Rockchip SD boot area and the SD16G MBR in host files."""
import hashlib
import struct
from pathlib import Path

import build_sd_trial
from build_linux import assemble, factory_recovery, make_ramdisk, split_image


def sd_card_resource(resource):
    # The stock driver selects emmccd-gpios at SD boot. On this board the
    # live NAND boot established that GPIO2_7 (nandcd-gpios) senses this slot.
    dtb = Path("stock/rev2/board.dtb").read_bytes()
    assert resource.count(dtb) == 1
    magic, size, _, names = struct.unpack_from(">4I", dtb)
    assert magic == 0xd00dfeed and size == len(dtb)
    def property_record(name, pin):
        nameoff = dtb.index(name + b"\0", names) - names
        return struct.pack(">6I", 3, 12, nameoff, 0x2e, pin, 1)
    source = property_record(b"nandcd-gpios", 7)
    target = property_record(b"emmccd-gpios", 3)
    assert dtb.count(source) == dtb.count(target) == 1
    corrected = dtb.replace(target, target[:12] + source[12:])
    assert sum(a != b for a, b in zip(dtb, corrected)) == 1
    return resource.replace(dtb, corrected)


def build(capacity):
    if not 524288 + 262144 <= capacity <= 0xffffffff:
        raise ValueError("Expected SD capacity in 512-byte sectors, with at least 128 MiB for ext4")
    out = Path("build/buildroot")
    out.mkdir(exist_ok=True)
    stock = factory_recovery()
    header, parts = split_image(stock)
    parts[1] = make_ramdisk(sd_root=True)
    parts[2] = sd_card_resource(parts[2])
    boot = out / "sd-kernel.img"
    boot.write_bytes(assemble(header, parts))
    checked_header, checked_parts = split_image(boot.read_bytes())
    assert checked_parts == parts and checked_header[20:576] == header[20:576]
    prefix = out / "sd-boot-area.img"
    build_sd_trial.build(boot, prefix, sd_resource=parts[2])
    start = 524288  # 256 MiB, beyond both Rockchip boot images
    mbr = bytearray(512)
    struct.pack_into("<8BII", mbr, 446, 0, 254, 255, 255, 0x83, 254, 255, 255,
                     start, capacity - start)
    mbr[510:512] = b"\x55\xaa"
    assert prefix.stat().st_size < start * 512
    with prefix.open("r+b") as image:
        image.write(mbr)
    data = prefix.read_bytes()
    assert data[:512] == mbr
    assert struct.unpack_from("<I", data, 64 * 512 + 0x268)[0] == 1
    for offset in (0x20000, 0x30000):
        begin = (8192 + offset) * 512
        assert data[begin:begin + boot.stat().st_size] == boot.read_bytes()
    print("Final SD boot area:", len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sectors", required=True, type=int, help="exact capacity of the target microSD in 512-byte sectors")
    build(parser.parse_args().sectors)
