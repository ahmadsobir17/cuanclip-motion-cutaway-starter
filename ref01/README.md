# CuanClip Motion Cutaway — REF-01

Renderer standalone untuk potongan vertikal **After-only**: footage bersih, tipografi yang mengikuti dialog, cutaway `chat`/`paper`, dan SFX opsional. Adaptasi teknik dari REF-01 Pinterest; kode, grafis, dan contoh bukan salinan footage, audio, atau identitas referensinya. Style ini **bukan** Dynamic Podcast. `clean` tersedia untuk potongan dasar dan tidak dipakai sebagai fallback jika `ref01` gagal.

Fungsi ini berdiri sendiri di dalam repo Starter dan dipanggil oleh `pipeline.py` di root; tidak terhubung ke picker, payload job, render worker, deployment Vast, atau penyimpanan produksi. `ref01` adalah slug CLI, bukan ID style produksi. Source video, transcript, hasil render, riset privat, dan kredensial tidak masuk Git.

Jalur yang disarankan tetap lewat root repo: `python3 pipeline.py run INPUT OUTPUT --style ref01 --plan ref01/examples/clip-ref01.json --install`. Perintah `kit.py` di bawah ini berguna kalau kamu mau memanggil intake/check/render satu per satu.

## Jalankan secara lokal

Butuh Python 3.11+, FFmpeg/FFprobe dengan libx264/AAC, dan untuk `ref01` runtime OpenMotion yang dipin. Lihat [setup dan lisensi aset](DEPENDENCIES.md). Contoh berikut memakai MP4 lokal berizin dengan minimal empat detik video dan audio yang bisa dipakai; plan contoh berisi teks simulasi, bukan subtitle sumber.

```sh
python3 setup.py --doctor
python3 setup.py --openmotion
.venv/bin/python kit.py intake /path/to/input.mp4 jobs/demo
.venv/bin/python kit.py check jobs/demo examples/clip-ref01.json
mkdir -p output
.venv/bin/python kit.py render jobs/demo examples/clip-ref01.json output/clip.mp4
```

REF-01 menghasilkan MP4 1080×1920 @30 fps (H.264/AAC), ZIP editable OpenMotion, dan laporan verifikasi `*.studio.json`. Preview HP dan cek dialog/SFX sebelum distribusi. Gunakan `--asr --openmotion` untuk memasang transkrip lokal; jalankan `.venv/bin/python kit.py transcribe jobs/demo --language id`, lalu sesuaikan plan dengan ucapan asli. Lihat [panduan agent dan aturan plan](AGENTS.md).

## Tes

```sh
python3 -B -m unittest discover -v
python3 -B -m unittest discover -s engine -v
```

Unit test tidak memerlukan backend produk. Uji ekspor native membutuhkan OpenMotion/Chrome; cek `kit.py render`, full decode FFmpeg, ZIP, dan laporan Studio secara terpisah.
