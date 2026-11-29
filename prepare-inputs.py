"""Prepare pinned factory inputs in the working tree. Writes regular files only."""
import argparse
import hashlib
import struct
import subprocess
import tempfile
from pathlib import Path

from unpack_stock import unpack


def check(path, expected):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"Unexpected SHA-256 for {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="DIGMA rev2 archive named rev2.zip")
    parser.add_argument("busybox", type=Path, help="Debian busybox-static armhf .deb")
    args = parser.parse_args()
    if args.archive.stem != "rev2":
        parser.error("Save the firmware archive as rev2.zip")
    check(args.archive, "88afdac7aec1077affbc8ddc98d9a150ee36e7b6a3504294eca6e030aa3f6cdf")
    check(args.busybox, "2f68dbeaebeda49f3cde34ac421d5add85fb1c837ff7c4a4971945340d9d66ff")
    unpack(args.archive)
    stock = Path("stock/rev2")
    resource = (stock / "resource.bin").read_bytes()
    start = resource.index(bytes.fromhex("d00dfeed"))
    length, = struct.unpack_from(">I", resource, start + 4)
    dtb = stock / "board.dtb"
    dtb.write_bytes(resource[start:start + length])
    check(dtb, "37697c05986ed4e4510a7ad39dfc5d811751f590dd38e8a3113d7475e0e7c1ba")
    out = Path("build/buildroot")
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "vendor.img"
        subprocess.run(["simg2img", stock / "vendor.bin", raw], check=True)
        module = out / "8723cs.ko"
        subprocess.run(["debugfs", "-R", f"dump /lib/modules/wifi/8723cs.ko {module}", raw], check=True)
        check(module, "01a7233245ea5069db96d9fb1dc9a20cb19bcc46b552a8b6cbafdefa792a3715")
    subprocess.run(["dpkg-deb", "-x", args.busybox, "build/pkg"], check=True)


if __name__ == "__main__":
    main()
