"""
M02 - Sensor 2
- Thread 1: socket server (port 6000), menerima perintah terenkripsi dari M01
- Thread utama: kirim suhu T2 = k * ADCval + 5 ke M03 lewat REST API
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
SOCKET_PORT = 6000
INTERVAL = 2  # detik antar pengiriman
K_MIN = 0.0   # batas bawah k (soal tidak menyebut batas; dipilih agar suhu tidak negatif)

COMMANDS = {"DEC01": -0.1, "DEC02": -0.2, "INC01": 0.1, "INC02": 0.2}

k = 0.5
k_lock = threading.Lock()


def apply_command(cmd):
    """Terapkan perintah ke k. Return teks balasan."""
    global k
    with k_lock:
        new_k = round(k + COMMANDS[cmd], 2)
        clamped = new_k < K_MIN
        k = max(K_MIN, new_k)
        return f"OK {cmd}, k={k}" + (f" (dibatasi minimal {K_MIN})" if clamped else "")


def handle_client(conn, addr):
    """Satu baris = satu pesan terenkripsi (base64). Balas dengan baris terenkripsi juga."""
    print(f"[M02] M01 terhubung dari {addr}", flush=True)
    with conn, conn.makefile("rw", encoding="utf-8", newline="\n") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                cmd = decrypt(line, KEY).strip().upper()
            except Exception:
                reply = "ERROR: dekripsi gagal"
                print("[M02] Pesan dari M01 gagal didekripsi", flush=True)
            else:
                if cmd in COMMANDS:
                    reply = apply_command(cmd)
                else:
                    reply = f"ERROR: perintah tidak dikenal ({cmd[:20]})"
                print(f"[M02] cipher={line[:24]}... -> '{cmd[:20]}' -> {reply}", flush=True)
            f.write(encrypt(reply, KEY) + "\n")
            f.flush()
    print("[M02] koneksi M01 ditutup", flush=True)


def socket_server():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", SOCKET_PORT))
    srv.listen()
    print(f"[M02] socket server siap di port {SOCKET_PORT}", flush=True)
    while True:
        conn, addr = srv.accept()
        threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()


def send_loop():
    while True:
        with k_lock:
            cur_k = k
        adc = random.randint(0, 128)
        temp = cur_k * adc + 5

        # "sensor" ikut dienkripsi: M03 memeriksa bahwa identitasnya cocok dengan field di luar
        payload = encrypt(json.dumps({"sensor": "M02", "temp": temp, "sent_ts": time.time()}), KEY)
        try:
            r = requests.post(
                M03_URL,
                json={"sensor": "M02", "key_bits": KEY_BITS, "payload": payload},
                timeout=5,
            )
            print(f"[M02] k={cur_k} ADC={adc} T2={temp:.2f} -> M03 {r.status_code}", flush=True)
        except requests.RequestException as e:
            print(f"[M02] gagal kirim ke M03: {e}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    threading.Thread(target=socket_server, daemon=True).start()
    send_loop()
