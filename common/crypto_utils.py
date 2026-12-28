"""
crypto_utils.py
Fungsi enkripsi/dekripsi AES-GCM yang dipakai bersama oleh M01, M02, dan M03.
Format ciphertext (base64): nonce (12 byte) | tag (16 byte) | ciphertext
"""
import os
import time
import base64

from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes

NONCE_LEN = 12
TAG_LEN = 16
KEY_ENV = {128: "AES_KEY_128", 256: "AES_KEY_256"}


def get_key(bits: int = 256) -> bytes:
    """Ambil key AES dari environment variable (diisi dari file .env)."""
    if bits not in KEY_ENV:
        raise ValueError("key_bits harus 128 atau 256")
    key = bytes.fromhex(os.environ[KEY_ENV[bits]].strip())
    if len(key) != bits // 8:
        raise ValueError(f"Panjang key salah: harusnya {bits // 8} byte")
    return key


def encrypt(plaintext, key: bytes) -> str:
    """Enkripsi str/bytes -> string base64 (aman dikirim lewat JSON/HTTP/socket)."""
    data = plaintext.encode("utf-8") if isinstance(plaintext, str) else plaintext
    nonce = get_random_bytes(NONCE_LEN)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    ciphertext, tag = cipher.encrypt_and_digest(data)
    return base64.b64encode(nonce + tag + ciphertext).decode("ascii")


def decrypt(token: str, key: bytes) -> str:
    """Dekripsi string base64 -> str. Error jika format salah, key salah, atau data diubah."""
    if not isinstance(token, str):
        raise ValueError("token harus berupa string")
    # validate=True: karakter di luar alfabet base64 ditolak (tidak diam-diam dibuang)
    raw = base64.b64decode(token, validate=True)
    if len(raw) < NONCE_LEN + TAG_LEN:
        raise ValueError("token terlalu pendek")
    nonce = raw[:NONCE_LEN]
    tag = raw[NONCE_LEN:NONCE_LEN + TAG_LEN]
    ciphertext = raw[NONCE_LEN + TAG_LEN:]
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    return cipher.decrypt_and_verify(ciphertext, tag).decode("utf-8")


def measure_computation(size_bytes: int, key_bits: int, repeat: int = 100):
    """
    Ukur computational delay (ms) untuk pesan sepanjang size_bytes.
    Return: (rata-rata waktu enkripsi, rata-rata waktu dekripsi) dalam ms.
    """
    key = get_key(key_bits)
    message = "A" * size_bytes
    enc_total = dec_total = 0.0
    for _ in range(repeat):
        t0 = time.perf_counter()
        token = encrypt(message, key)
        t1 = time.perf_counter()
        decrypt(token, key)
        t2 = time.perf_counter()
        enc_total += t1 - t0
        dec_total += t2 - t1
    return enc_total / repeat * 1000, dec_total / repeat * 1000


if __name__ == "__main__":
    # Self-test: jalankan dengan  python -m common.crypto_utils
    for bits in (128, 256):
        key = get_key(bits)
        token = encrypt("T1=41.37", key)
        print(f"AES-{bits} ciphertext:", token)
        assert decrypt(token, key) == "T1=41.37"
    print("Tes enkripsi/dekripsi OK\n")
    for bits in (128, 256):
        for size in (50, 100, 150, 200, 250):
            enc_ms, dec_ms = measure_computation(size, bits)
            print(f"AES-{bits} | {size:3d} byte | enc {enc_ms:.4f} ms | dec {dec_ms:.4f} ms")
