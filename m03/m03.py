"""
M03 - Server
Menerima data terenkripsi dari M01 dan M02 lewat REST API, mendekripsi,
menghitung Td dan Tf, lalu menampilkannya di halaman web.
"""
import os
import csv
import json
import math
import time
import threading

from flask import Flask, request, jsonify, render_template

from common.crypto_utils import get_key, decrypt

app = Flask(__name__)
lock = threading.Lock()

THRESHOLD = 5.0          # batas |Td| (derajat)
MAX_AGE = 15.0           # detik: data sensor lebih tua dari ini dianggap basi (tidak dipakai menghitung Tf)
MAX_SKEW = 30.0          # detik: toleransi selisih waktu kirim vs terima (anti-replay)
VALID_KEY_BITS = (128, 256)
MAX_TOKEN_LEN = 4096
RESULT_FILE = "results/transmission.csv"

# Data terakhir dari tiap sensor
state = {"M01": None, "M02": None}
last_sent = {"M01": 0.0, "M02": 0.0}   # sent_ts terbaru yang sudah diterima, untuk menolak replay


def log_transmission(sensor, key_bits, size, delay_ms):
    """Catat transmission delay ke CSV untuk evaluasi performa."""
    os.makedirs(os.path.dirname(RESULT_FILE), exist_ok=True)
    new_file = not os.path.exists(RESULT_FILE)
    with open(RESULT_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["sensor", "key_bits", "plaintext_bytes", "transmission_ms"])
        w.writerow([sensor, key_bits, size, f"{delay_ms:.4f}"])


def compute_final():
    s1, s2 = state["M01"], state["M02"]
    if not s1 or not s2:
        return None
    now = time.time()
    stale = [name for name, s in (("M01", s1), ("M02", s2)) if now - s["recv_ts"] > MAX_AGE]
    if stale:
        return {"td": None, "tf": None, "stale": True,
                "error": f"Data {' dan '.join(stale)} tidak diperbarui lebih dari "
                         f"{MAX_AGE:.0f} detik, Tf tidak dihitung"}
    t1, t2 = s1["temp"], s2["temp"]
    td = t1 - t2
    if abs(td) > THRESHOLD:
        return {"td": round(td, 2), "tf": 0, "stale": False,
                "error": f"ERROR: |Td| = {abs(td):.2f} melebihi {THRESHOLD} derajat"}
    return {"td": round(td, 2), "tf": round((t1 + t2) / 2, 2), "stale": False, "error": None}


def bad(msg, code=400):
    return jsonify(error=msg), code


@app.route("/api/sensor", methods=["POST"])
def receive_sensor():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return bad("request tidak valid")

    sensor = body.get("sensor")
    token = body.get("payload")
    key_bits = body.get("key_bits", 256)

    # Validasi tipe dulu supaya input aneh (list, dict, dll) tidak menyebabkan error 500
    if not isinstance(sensor, str) or sensor not in state:
        return bad("sensor tidak dikenal")
    if not isinstance(token, str) or not token or len(token) > MAX_TOKEN_LEN:
        return bad("payload tidak valid")
    if isinstance(key_bits, bool) or not isinstance(key_bits, int) or key_bits not in VALID_KEY_BITS:
        return bad("key_bits harus 128 atau 256")

    try:
        plain = decrypt(token, get_key(key_bits))
        data = json.loads(plain)
        if not isinstance(data, dict):
            raise ValueError("isi payload bukan objek")
        temp = float(data["temp"])
        sent_ts = float(data["sent_ts"])
        if not (math.isfinite(temp) and math.isfinite(sent_ts)):
            raise ValueError("nilai tidak finite")
        claimed = data.get("sensor")
    except Exception:
        print(f"[M03] Gagal dekripsi/validasi data dari {sensor}", flush=True)
        return bad("dekripsi gagal")

    # Identitas sensor ada DI DALAM payload terenkripsi: payload M01 tidak bisa dikirim atas nama M02
    if claimed != sensor:
        print(f"[M03] DITOLAK: payload milik {claimed} dikirim sebagai {sensor}", flush=True)
        return bad("identitas sensor tidak cocok")

    recv_ts = time.time()
    if abs(recv_ts - sent_ts) > MAX_SKEW:
        print(f"[M03] DITOLAK: pesan {sensor} kedaluwarsa", flush=True)
        return bad("pesan kedaluwarsa")
    delay_ms = (recv_ts - sent_ts) * 1000

    with lock:
        if sent_ts <= last_sent[sensor]:
            print(f"[M03] DITOLAK: replay dari {sensor}", flush=True)
            return bad("pesan lama/replay ditolak")
        last_sent[sensor] = sent_ts
        state[sensor] = {
            "temp": temp,
            "ciphertext": token,
            "key_bits": key_bits,
            "delay_ms": round(delay_ms, 3),
            "time": time.strftime("%H:%M:%S"),
            "recv_ts": recv_ts,
        }

        log_transmission(sensor, key_bits, len(plain.encode()), delay_ms)
    print(f"[M03] {sensor}: T={temp:.2f} | delay {delay_ms:.2f} ms | "
          f"cipher={token[:24]}...", flush=True)
    return jsonify(status="ok"), 200


@app.route("/api/latest")
def latest():
    now = time.time()
    with lock:
        out = {}
        for key, name in (("m01", "M01"), ("m02", "M02")):
            s = state[name]
            out[key] = None if s is None else {**s, "age_s": round(now - s["recv_ts"], 1)}
        return jsonify(m01=out["m01"], m02=out["m02"], final=compute_final())


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/eval", methods=["POST"])
def eval_endpoint():
    recv_ts = time.time()          # catat waktu terima SEBELUM dekripsi
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return bad("request tidak valid")
    try:
        key_bits = body["key_bits"]
        if isinstance(key_bits, bool) or key_bits not in VALID_KEY_BITS:
            raise ValueError("key_bits")
        ok = len(decrypt(body["payload"], get_key(key_bits))) == body["size"]
    except Exception:
        return bad("dekripsi gagal")
    return jsonify(recv_ts=recv_ts, ok=ok)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
