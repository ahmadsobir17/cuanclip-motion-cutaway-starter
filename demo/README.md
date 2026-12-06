# Demo Basic: Before / After

- **Before:** `source.mp4`, fixture sintetis bawaan 16:9, tanpa dialog atau audio pihak ketiga. Panel Before menunjukkan detik 0,5–5,5 dari sumber itu.
- **After:** `after.mp4`, hasil asli preset Basic pada rentang yang sama: crop tengah 9:16, dengan punch-in pada detik 1,5–3,5 relatif ke awal klip. File contoh tidak diedit ulang.
- **Preview:** `basic-preview.gif` hanya membandingkan kedua gambar bergerak dengan label; ia bukan hasil ekspor CLI. Panel disampel pada 10 fps agar ringan. Tidak ada footage pengguna atau potongan YouTube dalam demo.

Perintah untuk mereproduksi After dari root repo:

```sh
python3 pipeline.py run demo/source.mp4 output/demo.mp4 --style basic --start 0.5 --end 5.5 --punch 1.5:3.5
```

Hasil yang diharapkan: H.264, 720×1280, 30 fps, 150 frame, tanpa audio untuk fixture ini. Byte hasil dapat berbeda antarversi encoder. Jika animasi dimatikan, lihat [perbandingan gambar diam](before-after.jpg).
