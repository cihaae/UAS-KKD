import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv("results/evaluation.csv")
styles = {128: ("AES-128", "o", "tab:blue"), 256: ("AES-256", "s", "tab:red")}

# Grafik 1: computational delay (enkripsi dan dekripsi)
fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
for ax, col, title in zip(axes, ["enc_ms", "dec_ms"], ["Enkripsi", "Dekripsi"]):
    for bits, (label, marker, color) in styles.items():
        d = df[df.key_bits == bits]
        ax.plot(d.plaintext_bytes, d[col], marker=marker, color=color, label=label)
    ax.set_title(f"Computational delay: {title}")
    ax.set_xlabel("Ukuran pesan (byte)")
    ax.set_xticks(sorted(df.plaintext_bytes.unique()))
    ax.set_ylim(0, 0.7)
    ax.grid(alpha=0.3)
    ax.legend()
axes[0].set_ylabel("Waktu rata-rata (ms)")
plt.tight_layout()
plt.savefig("results/grafik_computational_delay.png", dpi=200)

# Grafik 2: transmission delay (median)
plt.figure(figsize=(6, 4))
for bits, (label, marker, color) in styles.items():
    d = df[df.key_bits == bits]
    plt.plot(d.plaintext_bytes, d.tx_ms_median, marker=marker, color=color, label=label)
plt.title("Transmission delay (median, 200 kali per titik)")
plt.xlabel("Ukuran pesan (byte)")
plt.ylabel("Delay (ms)")
plt.xticks(sorted(df.plaintext_bytes.unique()))
plt.ylim(0, 6)
plt.grid(alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig("results/grafik_transmission_delay.png", dpi=200)

print("Grafik tersimpan di folder results/")