"""
M01 - Sensor 1
- Thread latar belakang: kirim T1 = rand * 5 + 40 ke M03 lewat REST API
- Thread utama: command prompt, kirim string perintah terenkripsi ke M02 lewat socket
"""
import os
import json
import time
import random
import socket
import threading

import requests

from common.crypto_utils import get_key, encrypt, decrypt

KEY_BITS = int(os.environ.get("KEY_BITS", 256))
KEY = get_key(KEY_BITS)
M03_URL = os.environ.get("M03_URL", "http://m03:5000/api/sensor")
M02_HOST = os.environ.get("M02_HOST", "m02")
M02_PORT = 6000
INTERVAL = 2  # detik antar pengiriman

verbose = False  # tampilkan log pengiriman suhu di terminal? (toggle dengan /log)


def read_temperature():
    """T = rand * 5 + 40, dengan rand acak antara -1 sampai 1."""
    rand = random.uniform(-1, 1)
    return rand * 5 + 40


def send_loop():
    while True:
        temp = read_temperature()
        # "sensor" ikut dienkripsi: M03 memeriksa bahwa identitasnya cocok dengan field di luar
        payload = encrypt(json.dumps({"sensor": "M01", "temp": temp, "sent_ts": time.time()}), KEY)
        try:
            r = requests.post(
                M03_URL,
                json={"sensor": "M01", "key_bits": KEY_BITS, "payload": payload},
                timeout=5,
            )
            if verbose:
                print(f"\n[M01] T1={temp:.2f} -> M03 {r.status_code}", flush=True)
        except requests.RequestException as e:
            if verbose:
                print(f"\n[M01] gagal kirim ke M03: {e}", flush=True)
        time.sleep(INTERVAL)


def send_command(cmd):
    """Kirim satu perintah terenkripsi ke M02, kembalikan balasan (sudah didekripsi)."""
    token = encrypt(cmd, KEY)
    print(f"  plaintext : {cmd}")
    print(f"  ciphertext: {token[:48]}...")
    last_error = None
    for _ in range(3):
        try:
            with socket.create_connection((M02_HOST, M02_PORT), timeout=5) as s:
                f = s.makefile("rw", encoding="utf-8", newline="\n")
                f.write(token + "\n")
                f.flush()
                return decrypt(f.readline().strip(), KEY)
        except (OSError, ValueError) as e:
            last_error = e
            time.sleep(1)
    return f"GAGAL menghubungi M02: {last_error}"


def main():
    global verbose
    threading.Thread(target=send_loop, daemon=True).start()

    print("=== M01 siap ===")
    print("Ketik perintah untuk M02: DEC01, DEC02, INC01, INC02")
    print("Perintah lokal: /log (tampil/sembunyikan log suhu), /help")
    while True:
        try:
            line = input("M01> ").strip()
        except EOFError:
            # Tidak ada terminal interaktif: tetap hidup agar sensor terus mengirim
            while True:
                time.sleep(3600)
        if not line:
            continue
        if line == "/log":
            verbose = not verbose
            print(f"log suhu: {'ON' if verbose else 'OFF'}")
        elif line == "/help":
            print("DEC01 / DEC02 / INC01 / INC02 -> ubah k di M02, /log -> toggle log")
        else:
            print("  balasan M02:", send_command(line))


if __name__ == "__main__":
    main()
