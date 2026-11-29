"""Make a file for the stock DIGMA U-Boot SD-media path. No physical disk access."""
import hashlib
import re
import struct
from pathlib import Path


def build(trial_path=Path("build/recovery-linux-rev2.img"), dest=Path("build/linux-sd-trial.img"), *, sd_resource=None):
    stock = Path("stock/rev2")
    parameter = (stock / "parameter.bin").read_bytes()
    layout = {
        name.decode(): (int(start, 16), int(length, 16))
        for length, start, name in re.findall(rb"(0x[0-9a-f]+)@(0x[0-9a-f]+)\(([^)]+)\)", parameter)
    }
    # Verified against SdmmcInit in the unit's U-Boot, file offsets 0x113e8..0x11458.
    sector = 512
    sd_header = bytearray(4 * sector)
    struct.pack_into("<I", sd_header, 0, 0xfcdc8c3b)
    struct.pack_into("<I", sd_header, 0x268, 1)  # SDCard Boot
    sd_base = 8192
    chunks = [(64, sd_header), (sd_base, parameter)]
    trial = trial_path.read_bytes()
    for name in ["resource", "kernel", "boot", "recovery"]:
        start, length = layout[name]
        if name in ["boot", "recovery"]:
            payload = trial
        elif name == "resource" and sd_resource is not None:
            payload = sd_resource
        else:
            payload = (stock / (name + ".bin")).read_bytes()
        assert len(payload) <= length * sector
        chunks.append((sd_base + start, payload))
    with dest.open("wb") as out:
        for lba, payload in chunks:
            out.seek(lba * sector)
            out.write(payload)
    with dest.open("rb") as src:
        for lba, payload in chunks:
            src.seek(lba * sector)
            assert src.read(len(payload)) == payload
    print(dest, dest.stat().st_size, hashlib.sha256(dest.read_bytes()).hexdigest())


if __name__ == "__main__":
    build()
