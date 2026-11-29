"""Build a host-side candidate from DIGMA stock recovery. No device I/O."""
import gzip
import hashlib
import io
import stat
import struct
from pathlib import Path


def make_ramdisk(sd_root=False):
    stream = io.BytesIO()

    def entry(name, mode, data=b"", major=0, minor=0):
        encoded = name.encode() + b"\0"
        fields = [stream.tell() + 1, mode, 0, 0, 1, 0, len(data), 0, 0, major, minor, len(encoded), 0]
        stream.write(b"070701" + "".join(f"{v:08x}" for v in fields).encode() + encoded)
        stream.write(bytes(-stream.tell() % 4))
        stream.write(data)
        stream.write(bytes(-stream.tell() % 4))

    for directory in ["bin", "dev", "proc", "sys", "config", "tmp"]:
        entry(directory, stat.S_IFDIR | (0o1777 if directory == "tmp" else 0o755))
    entry("dev/console", stat.S_IFCHR | 0o600, major=5, minor=1)
    entry("dev/null", stat.S_IFCHR | 0o666, major=1, minor=3)
    entry("bin/busybox", stat.S_IFREG | 0o755, Path("build/pkg/bin/busybox").read_bytes())
    for applet in ["sh", "mount", "mkdir", "ln", "setsid", "sleep", "uname", "cat", "ls",
                   "dmesg", "id", "ps", "stty", "df", "free", "grep", "head", "readlink"]:
        entry(f"bin/{applet}", stat.S_IFLNK | 0o777, b"busybox")
    for name, source in [("init", "init"), ("bin/session", "session")]:
        data = Path("linux", source).read_bytes().replace(b"\r\n", b"\n")
        if name == "init" and sd_root:
            hook = b"if usb_console; then\n    cd /\n"
            assert data.count(hook) == 1
            data = data.replace(hook, hook + b"    . /bin/start-sd\n")
        entry(name, stat.S_IFREG | 0o755, data)
    if sd_root:
        entry("bin/start-sd", stat.S_IFREG | 0o755, Path("linux/start-sd").read_bytes().replace(b"\r\n", b"\n"))
    entry("TRAILER!!!", 0)
    stream.write(bytes(-stream.tell() % 512))
    return gzip.compress(stream.getvalue(), mtime=0)


def rockchip_id(header, components):
    sha = hashlib.sha1()
    for blob in components:
        sha.update(blob)
        sha.update(struct.pack("<I", len(blob)))
    sha.update(header[32:576])
    return sha.digest()


def split_image(image):
    assert image.startswith(b"ANDROID!")
    fields = struct.unpack_from("<10I", image, 8)
    page = fields[7]
    assert page == 2048 and fields[8] == 0
    offset = page
    parts = []
    for length in fields[:6:2]:
        blob = image[offset:offset + length]
        assert len(blob) == length
        parts.append(blob)
        offset += length + (-length % page)
    assert offset == len(image)
    header = image[:page]
    assert rockchip_id(header, parts) == header[576:596]
    return header, parts


def assemble(header, parts):
    page = len(header)
    output = bytearray(header)
    struct.pack_into("<I", output, 16, len(parts[1]))
    output[576:596] = rockchip_id(output, parts)
    for part in parts:
        output.extend(part)
        output.extend(bytes(-len(part) % page))
    return bytes(output)


def factory_recovery():
    image = Path("stock/rev2/recovery.bin").read_bytes()
    if hashlib.sha256(image).hexdigest() != "34f2c48ae27e5788ee670f138e032b9c2eb4c2fd52db2e191b2a6cd8298c44ce":
        raise ValueError("Expected TS7203RW rev2 factory recovery")
    return image


if __name__ == "__main__":
    image = factory_recovery()
    header, parts = split_image(image)
    assert assemble(header, parts) == image
    assert parts[0] == Path("stock/rev2/kernel.bin").read_bytes()[8:-4]
    assert parts[2] == Path("stock/rev2/resource.bin").read_bytes()
    parts[1] = make_ramdisk()
    Path("build/linux.cpio.gz").write_bytes(parts[1])
    candidate = Path("build/recovery-linux-rev2.img")
    candidate.write_bytes(assemble(header, parts))
    checked_header, checked_parts = split_image(candidate.read_bytes())
    assert checked_parts == parts
    assert all(checked_header[a:b] == header[a:b] for a, b in [(0, 16), (20, 576), (596, 2048)])
    print(candidate, candidate.stat().st_size, hashlib.sha256(candidate.read_bytes()).hexdigest())
