"""Extract the RKAF entries from DIGMA's RKFW update.img on the host."""
import hashlib
import json
import mmap
import shutil
import struct
import sys
import zipfile
from pathlib import Path


def unpack(archive):
    dest = Path("stock", archive.stem)
    dest.mkdir(parents=True, exist_ok=True)
    image = dest / "update.img"
    with zipfile.ZipFile(archive) as z, z.open("update.img") as src, image.open("wb") as out:
        shutil.copyfileobj(src, out, 1024 * 1024)
    with image.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if data[:4] != b"RKFW":
            raise ValueError("no RKFW")
        base, size = struct.unpack_from("<II", data, 0x21)
        if base + size > len(data) or data[base:base + 4] != b"RKAF":
            raise ValueError("bad RKAF bounds")
        count, = struct.unpack_from("<I", data, base + 0x88)
        if not 0 < count <= 64:
            raise ValueError("bad entry count")
        rows = []
        for i in range(count):
            pos = base + 0x8c + i * 0x70
            raw_name, raw_path, start, flash, packed, length = struct.unpack_from("<32s64s4I", data, pos)
            name = raw_name.partition(b"\0")[0].decode()
            path = raw_path.partition(b"\0")[0].decode()
            if path == "SELF":
                continue
            if not name.replace("-", "").replace("_", "").isalnum() or start + length > size:
                raise ValueError((name, start, length))
            target = dest / (name + ".bin")
            with target.open("wb") as out:
                digest = hashlib.sha256()
                for offset in range(0, length, 1024 * 1024):
                    chunk = data[base + start + offset:base + start + min(offset + 1024 * 1024, length)]
                    out.write(chunk)
                    digest.update(chunk)
            rows.append(dict(name=name, path=path, offset=start, flash=flash, length=length, sha256=digest.hexdigest()))
        (dest / "manifest.json").write_text(json.dumps(rows, indent=2))
        print([(r["name"], r["length"]) for r in rows])


if __name__ == "__main__":
    unpack(Path(sys.argv[1]))
