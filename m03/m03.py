"""
M03 - Server
Menerima data terenkripsi dari M01 dan M02 lewat REST API, mendekripsi,
menghitung Td dan Tf, lalu menampilkannya di halaman web.
"""
import os
import csv
import json
import time
import threading

from flask import Flask, request, jsonify, render_template

from common.crypto_utils import get_key, decrypt

app = Flask(__name__)
lock = threading.Lock()

THRESHOLD = 5.0
RESULT_FILE = "results/transmission.csv"

# Data terakhir dari tiap sensor
state = {"M01": None, "M02": None}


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
    t1, t2 = s1["temp"], s2["temp"]
    td = t1 - t2
    if abs(td) > THRESHOLD:
        return {"td": round(td, 2), "tf": 0,
                "error": f"ERROR: |Td| = {abs(td):.2f} melebihi {THRESHOLD} derajat"}
    return {"td": round(td, 2), "tf": round((t1 + t2) / 2, 2), "error": None}


@app.route("/api/sensor", methods=["POST"])
def receive_sensor():
    body = request.get_json(silent=True) or {}
    sensor = body.get("sensor")
    token = body.get("payload")
    key_bits = body.get("key_bits", 256)

    if sensor not in state or not token:
        return jsonify(error="request tidak valid"), 400

    try:
        key = get_key(int(key_bits))
        plain = decrypt(token, key)
        data = json.loads(plain)
    except Exception:
        print(f"[M03] Gagal dekripsi data dari {sensor}", flush=True)
        return jsonify(error="dekripsi gagal"), 400

    recv_ts = time.time()
    delay_ms = (recv_ts - data["sent_ts"]) * 1000

    with lock:
        state[sensor] = {
            "temp": data["temp"],
            "ciphertext": token,
            "key_bits": int(key_bits),
            "delay_ms": round(delay_ms, 3),
            "time": time.strftime("%H:%M:%S"),
        }

    log_transmission(sensor, key_bits, len(plain.encode()), delay_ms)
    print(f"[M03] {sensor}: T={data['temp']:.2f} | delay {delay_ms:.2f} ms | "
          f"cipher={token[:24]}...", flush=True)
    return jsonify(status="ok"), 200


@app.route("/api/latest")
def latest():
    with lock:
        return jsonify(m01=state["M01"], m02=state["M02"], final=compute_final())


@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/eval", methods=["POST"])
def eval_endpoint():
    recv_ts = time.time()          # catat waktu terima SEBELUM dekripsi
    body = request.get_json(silent=True) or {}
    try:
        key = get_key(int(body["key_bits"]))
        ok = len(decrypt(body["payload"], key)) == body["size"]
    except Exception:
        return jsonify(error="dekripsi gagal"), 400
    return jsonify(recv_ts=recv_ts, ok=ok)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)