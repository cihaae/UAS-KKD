# Project-2 Keamanan Komunikasi Data

Sistem sensor suhu terenkripsi dengan 3 container Docker (M01, M02, M03).

| Jalur | Teknologi | Isi |
|---|---|---|
| M01 -> M03 | REST API (HTTP POST) | T1 terenkripsi AES-GCM |
| M02 -> M03 | REST API (HTTP POST) | T2 terenkripsi AES-GCM |
| M01 <-> M02 | Socket TCP (port 6000) | perintah DEC01/DEC02/INC01/INC02 terenkripsi |

Jalur M01 -> M03 memakai REST API mengikuti diagram pada ketentuan tugas.

## Kebutuhan

- Docker Desktop (Compose v2)
- Python 3 di laptop, hanya untuk membuat key dan grafik (tidak untuk menjalankan sistem)

## 1. Buat file `.env` (berisi key AES)

File `.env` tidak ada di repositori karena berisi rahasia. Buat sendiri di folder proyek:

```
python -c "import secrets; open('.env','w',encoding='utf-8',newline='\n').write('AES_KEY_256='+secrets.token_hex(32)+'\nAES_KEY_128='+secrets.token_hex(16)+'\n')"
```

Perintah ini menulis file dalam UTF-8 (penting di Windows: operator `>` PowerShell menghasilkan UTF-16 yang tidak terbaca Docker).

## 2. Jalankan sistem

```
docker compose down
docker compose up -d --build
docker compose ps
```

Ketiga container harus berstatus `Up`. Halaman server: http://localhost:5000

## 3. Demo

1. **Halaman server** (http://localhost:5000): menampilkan T1, T2, Td, Tf, ciphertext terakhir tiap sensor.
2. **Kirim perintah M01 -> M02** (terminal baru):
   ```
   docker attach --sig-proxy=false m01
   ```
   Tekan Enter, lalu ketik `INC01`, `INC02`, `DEC01`, `DEC02`. Keluar tanpa mematikan M01: **Ctrl+P lalu Ctrl+Q**.
3. **Log**:
   ```
   docker compose logs -f m02
   docker compose logs -f m03
   ```
4. **Matikan**: `docker compose down`

## 4. Evaluasi performa

```
docker compose stop m01 m02
docker compose run --rm --no-deps m01 python evaluate.py
docker compose start m01 m02
pip install -r requirements-plot.txt
python plot_results.py
```

Hasil: `results/evaluation.csv`, `results/grafik_computational_delay.png`, `results/grafik_transmission_delay.png`.

Pengukuran: pesan 50, 100, 150, 200, 250 byte x AES-128 dan AES-256, 20 kali warm-up lalu 200 kali pengukuran per titik.
- Computational delay: waktu enkripsi dan dekripsi (`time.perf_counter()`), rata-rata.
- Transmission delay: diukur pada jalur REST API menuju M03 (endpoint `/api/eval`) dengan pesan sintetis, dari selesai enkripsi sampai request diterima M03 sebelum dekripsi, dilaporkan sebagai median.

## Keputusan desain

- Enkripsi: AES-GCM, nonce 12 byte acak per pesan. Format pesan: `base64(nonce | tag | ciphertext)`.
- |Td| tepat 5 dianggap normal (Tf dihitung); hanya |Td| > 5 yang error dan Tf = 0.
- Nilai `k` pada M02 dibatasi minimal 0 agar suhu tidak negatif.
- Identitas sensor (`M01`/`M02`) ikut dienkripsi di dalam payload dan dicocokkan oleh M03.
- M03 menolak pesan kedaluwarsa atau berulang (replay), serta tidak menghitung Tf jika data salah satu sensor lebih tua dari 15 detik.
- Semua container berjalan di satu host sehingga jam sistem sama; pada VM terpisah jam harus disinkronkan.

## Struktur

```
common/crypto_utils.py   fungsi AES-GCM (dipakai semua mesin)
m01/  m02/  m03/         satu Dockerfile dan satu skrip per mesin
m03/templates/index.html halaman web server
results/                 hasil evaluasi dan grafik
```
