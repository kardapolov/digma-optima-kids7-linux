"""Copy one local file into a new temporary file in the DIGMA recovery RAM."""
import argparse
import hashlib
import io
from pathlib import Path
import secrets
import time

from linux_console import open_console


def wait_for(port, marker, seconds):
    received = bytearray()
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        received.extend(port.read(max(1, port.in_waiting)))
        if marker in received:
            return bytes(received)
    raise TimeoutError(received[-500:].decode(errors="replace"))


def upload(path):
    with path.open("rb") as src:
        return upload_stream(src, path.stat().st_size)


def upload_bytes(data):
    return upload_stream(io.BytesIO(data), len(data))


def upload_stream(src, size):
    token = secrets.token_hex(8)
    target = f"/tmp/digma-upload-{token}"
    digest = hashlib.sha256()
    with open_console(write_timeout=15) as port:
        port.write(b"\x03\nstty -echo\n")
        time.sleep(0.25)
        port.reset_input_buffer()
        # Split the marker so an echo of the command cannot satisfy wait_for.
        command = (
            f"(umask 077; set -C; stty raw -echo; printf 'READY%s' {token}; "
            f"busybox head -c {size} > {target}; stty sane; "
            f"busybox sha256sum {target}; printf 'DONE%s\\n' {token})\n"
        )
        port.write(command.encode())
        wait_for(port, f"READY{token}".encode(), 5)
        while data := src.read(16384):
            port.write(data)
            digest.update(data)
        port.flush()
        result = wait_for(port, f"DONE{token}".encode(), 40)
    if (digest.hexdigest() + "  " + target).encode() not in result:
        raise IOError(f"Checksum mismatch for {target}")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    print(upload(parser.parse_args().file))
