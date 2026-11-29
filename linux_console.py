"""Run a command on the DIGMA trial USB console and collect its response."""
from pathlib import Path
import secrets
import sys
import time

sys.path.insert(0, str(Path(__file__).parent / "build/serial-host"))
import serial
from serial.tools import list_ports


def console_port():
    expected_port = None
    if sys.platform == "win32":
        import winreg
        key = r"SYSTEM\CurrentControlSet\Enum\USB\VID_1D6B&PID_0104\DIGMA-LINUX-01\Device Parameters"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as device:
            expected_port = winreg.QueryValueEx(device, "PortName")[0]
    matches = [p for p in list_ports.comports() if (p.vid, p.pid) == (0x1d6b, 0x0104)
               and (p.serial_number == "DIGMA-LINUX-01" or p.device == expected_port)]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one DIGMA-LINUX-01 console, found {len(matches)}")
    return matches[0].device


def open_console(write_timeout=5):
    device = console_port()
    open_deadline = time.monotonic() + 8
    while True:
        try:
            return serial.Serial(device, 115200, timeout=0.3, write_timeout=write_timeout)
        except serial.SerialException:
            if time.monotonic() >= open_deadline:
                raise
            time.sleep(0.4)


def run(command, timeout=25):
    token = secrets.token_hex(6)
    start_marker = f"DIGMA_START_{token}".encode()
    end_marker = f"DIGMA_END_{token}".encode()
    with open_console() as port:
        time.sleep(0.4)
        port.write(b"\x03\n")
        time.sleep(0.2)
        port.reset_input_buffer()
        port.write(b"stty -echo\n")
        time.sleep(0.2)
        port.write(f"printf '%s%s\\n' 'DIGMA_START_' '{token}'\n".encode())
        port.write(command.encode() + b"\n")
        port.write(f"printf '\\n%s%s\\n' 'DIGMA_END_' '{token}'; stty echo\n".encode())
        deadline = time.monotonic() + timeout
        received = bytearray()
        while time.monotonic() < deadline:
            received.extend(port.read(max(1, port.in_waiting)))
            if start_marker in received and end_marker in received:
                body = received.partition(start_marker)[2].partition(end_marker)[0]
                return body.decode(errors="replace").replace("\r", "").strip()
    raise TimeoutError(received.decode(errors="replace")[-1000:])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        from serial.tools import miniterm
        miniterm.main(default_port=console_port(), default_baudrate=115200, default_dtr=True)
    else:
        print(run(" ".join(sys.argv[1:])))
