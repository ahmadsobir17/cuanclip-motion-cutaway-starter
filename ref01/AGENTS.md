# REF-01: panduan agent

REF-01 menyusun tipografi per beat di atas footage pembicara, dengan cutaway `chat`/`paper` dan SFX opsional. Hasilnya 1080×1920 dan wajib memakai plan eksplisit.

Halaman ini pintu masuknya. Aturan rinci dipecah per topik supaya tidak menumpuk di satu file:

| Topik | Baca |
|---|---|
| Menulis plan, waktu, framing, `picture`/`type`, sinkron kata dengan suara | [PLAN-rules.md](PLAN-rules.md) |
| Standar premium klip produksi (hook, elemen baru ≤3 detik, popup per kata, crop multi-speaker, SFX, QC) | [PREMIUM.md](PREMIUM.md) |
| Teks di belakang pembicara (`mode: "under"`, `occlude`) | [MATTE.md](MATTE.md) |
| Cue SFX dan katalognya | [SFX.md](SFX.md) |
| Mengarahkan framing ke papan atau objek tanpa retiming | [BOARD-FOCUS.md](BOARD-FOCUS.md) |
| Aturan `ref02` / `ref03` dan layer bersama | [PANEL-STYLES.md](PANEL-STYLES.md) |

## Aturan yang berlaku di semua halaman

- Jalankan `kit.py check JOB PLAN` sebelum `kit.py render`. Pipeline memanggil check yang sama, tetapi `kit.py` mencetak error validasi yang sebenarnya.
- Pakai bahan sendiri atau berizin. Jangan kirim media atau transcript ke luar tanpa izin. Unduhan opsional hanya untuk satu sumber berizin, dengan `--allow-download` dan profil setup yang tepat.
- ZIP editable tetap privat kecuali diminta.
- Tinjau crop, timing kata, sinkron dialog dan SFX, serta frame transisi pada hasil render. Verifikasi teknis bukan QC visual.
- Jangan push media, mengubah worker utama, atau deploy hanya karena fixture lokal lulus.
