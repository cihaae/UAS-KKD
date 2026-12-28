import os
import csv
import time
import statistics

import requests

from common.crypto_utils import get_key, encrypt, decrypt

SIZES = [50, 100, 150, 200, 250]
KEY_BITS = [128, 256]
WARMUP = 20
REPEAT = 200
URL = os.environ.get("M03_EVAL_URL", "http://m03:5000/api/eval")
OUT = "results/evaluation.csv"

os.makedirs("results", exist_ok=True)
session = requests.Session()  # koneksi dipakai ulang agar handshake TCP tidak ikut terukur
rows = []

for bits in KEY_BITS:
    key = get_key(bits)
    for size in SIZES:
        msg = "A" * size
        enc_t, dec_t, tx_t = [], [], []
        cipher_len = 0
        for i in range(WARMUP + REPEAT):
            t0 = time.perf_counter()
            token = encrypt(msg, key)
            t1 = time.perf_counter()
            decrypt(token, key)
            t2 = time.perf_counter()

            sent_ts = time.time()  # diambil setelah enkripsi selesai
            r = session.post(URL, json={"key_bits": bits, "size": size, "payload": token}, timeout=5)
            r.raise_for_status()
            tx_ms = (r.json()["recv_ts"] - sent_ts) * 1000

            if i >= WARMUP:
                enc_t.append((t1 - t0) * 1000)
                dec_t.append((t2 - t1) * 1000)
                tx_t.append(tx_ms)
                cipher_len = len(token)

        row = {
            "key_bits": bits,
            "plaintext_bytes": size,
            "ciphertext_b64_bytes": cipher_len,
            "enc_ms": round(statistics.mean(enc_t), 4),
            "dec_ms": round(statistics.mean(dec_t), 4),
            "comp_total_ms": round(statistics.mean(enc_t) + statistics.mean(dec_t), 4),
            "tx_ms_mean": round(statistics.mean(tx_t), 4),
            "tx_ms_median": round(statistics.median(tx_t), 4),
            "tx_ms_stdev": round(statistics.stdev(tx_t), 4),
        }
        rows.append(row)
        print(row, flush=True)

with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
print(f"\nSelesai. Hasil disimpan di {OUT}")