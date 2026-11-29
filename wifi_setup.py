"""Configure the tablet's personal Wi-Fi through its local USB console."""
import hashlib
import argparse
from pathlib import Path
import re
import secrets
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk

from linux_console import run
from linux_upload import upload_bytes


def network_config(name, password):
    ssid = name.encode("utf-8")
    phrase = password.encode("utf-8")
    if not 1 <= len(ssid) <= 32:
        raise ValueError("Введите имя сети длиной от 1 до 32 байт.")
    if re.fullmatch(b"[a-fA-F0-9]{64}", phrase):
        key = password.lower()
    elif 8 <= len(phrase) <= 63:
        key = hashlib.pbkdf2_hmac("sha1", phrase, ssid, 4096, 32).hex()
    else:
        raise ValueError("Пароль WPA2 должен содержать от 8 до 63 байт.")
    return ("ctrl_interface=/run/wpa_supplicant\nupdate_config=0\nnetwork={\n"
            f"    ssid={ssid.hex()}\n    psk={key}\n"
            "    scan_ssid=1\n    key_mgmt=WPA-PSK\n}\n").encode()


def connect(data):
    if "READY_FOR_WIFI" not in run("grep -qx TS7203RW-BUILDROOT-01 /etc/digma-sd-id && "
            "grep -q '^/dev/mmcblk0p1 / ext4 rw,' /proc/mounts && "
            "test -x /usr/sbin/wpa_supplicant && echo READY_FOR_WIFI"):
        raise RuntimeError("Проверьте подключение USB и загрузку подготовленной microSD.")
    temporary = upload_bytes(data)
    config = "/etc/wpa_supplicant/digma.conf"
    prior = f"/run/digma-wifi-before-{secrets.token_hex(6)}"
    service = "/etc/init.d/S45digma-wifi"
    started = False
    try:
        result = run(f"(set -e; umask 077; mkdir -p /etc/wpa_supplicant; "
                     f"chmod 700 /etc/wpa_supplicant; if test -f {config}; then cp {config} {prior}; fi; "
                     f"cp {temporary} {config}.new; chmod 600 {config}.new; mv {config}.new {config}; echo INSTALLED)")
        if "INSTALLED" not in result:
            raise RuntimeError("Не удалось сохранить настройки на microSD.")
        started = True
        run(f"{service} restart >/run/digma-wifi-start.log 2>&1")
        for _ in range(10):
            result = run("wpa_cli -p /run/wpa_supplicant -i wlan0 status 2>/dev/null | "
                         "sed -n '/^wpa_state=/p'; ip -4 addr show dev wlan0 | sed -n '/inet /p'")
            if "wpa_state=COMPLETED" in result and "inet " in result:
                run(f"rm -f {prior}; sync")
                return
            time.sleep(2)
        raise RuntimeError("Планшет не получил адрес. Проверьте имя и пароль сети 2,4 ГГц.")
    except Exception:
        if started:
            run(f"{service} stop >/dev/null 2>&1; if test -f {prior}; then "
                f"cp {prior} {config}.new && mv {config}.new {config} && rm -f {prior} && "
                f"{service} start >/dev/null 2>&1; else rm -f {config}; fi")
        raise
    finally:
        run(f"rm -f {temporary} {config}.new")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-for", type=Path,
                        help="Wait for the SD upgrade to finish before opening the USB console")
    gate = parser.parse_args().wait_for
    root = tk.Tk()
    root.title("DIGMA Linux · Wi-Fi")
    root.resizable(False, False)
    box = ttk.Frame(root, padding=22)
    box.grid()
    ssid, secret, status = (tk.StringVar() for _ in range(3))
    for row, (label, var, mask) in enumerate((
            ("Имя сети Wi-Fi 2,4 ГГц (SSID)", ssid, ""),
            ("Пароль WPA2 Personal", secret, "•"))):
        ttk.Label(box, text=label).grid(row=row*2, column=0, sticky="w")
        entry = ttk.Entry(box, textvariable=var, show=mask, width=48)
        entry.grid(row=row*2+1, column=0, sticky="ew", pady=(4, 12))
        if row == 0:
            entry.focus_set()
    info = ttk.Label(box, textvariable=status, wraplength=395)
    info.grid(row=4, column=0, sticky="w")
    def submit(*_):
        if button.instate(["disabled"]):
            return
        try:
            config = network_config(ssid.get(), secret.get())
        except ValueError as exc:
            status.set(str(exc))
            return
        secret.set("")
        button.state(["disabled"])
        if gate and not gate.exists():
            status.set("Настройки приняты. Оставьте окно открытым, пока ПК копирует карту.")
        def when_ready():
            if gate and not gate.exists():
                root.after(1000, when_ready)
            else:
                apply_config(config)
        when_ready()
    def apply_config(config):
        status.set("Планшет подключается. Это займёт около минуты.")
        result = queue.SimpleQueue()
        def worker():
            try:
                connect(config)
                if gate:
                    gate.with_suffix(".connected").touch()
                result.put(True)
            except (RuntimeError, OSError, TimeoutError):
                result.put(False)
        def finish():
            if result.empty():
                root.after(200, finish)
                return
            if result.get():
                status.set("Планшет получил сетевой адрес. Можно закрыть это окно.")
                button.configure(text="Закрыть", command=root.destroy)
                root.unbind("<Return>")
            else:
                status.set("Подключиться не удалось. Проверьте USB, имя и пароль сети. Можно повторить.")
            button.state(["!disabled"])
        threading.Thread(target=worker).start()
        finish()
    button = ttk.Button(box, text="Подключить планшет", command=submit)
    button.grid(row=5, column=0, sticky="e", pady=(16, 0))
    root.bind("<Return>", submit)
    root.mainloop()


if __name__ == "__main__":
    main()
