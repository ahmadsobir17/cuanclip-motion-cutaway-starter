# Panduan lanjutan

Baru mulai? Jalankan [demo Basic](README.md#coba-demo-basic) dulu. Semua preset render di mesin yang menjalankan CLI; tidak butuh akun CuanClip. Pakai video yang kamu punya izin untuk olah. Render tidak memposting hasil.

## Pilih preset

```sh
python3 pipeline.py styles
```

| Preset | Hasil | Batas |
| --- | --- | --- |
| `basic` | MP4 vertikal, crop tengah, opsional punch-in bertimer | Tidak melacak wajah atau menambah subtitle. |
| `lite` | MP4 vertikal dengan reframing horizontal dan subtitle ucapan | Cocok untuk satu wajah dengan ucapan jelas; bukan pemilih pembicara aktif, tidak mengikuti panel/diagram. CLI berhenti jika deteksi tidak memadai. |
| `ref01` | Tipografi per beat, cutaway `chat`/`paper`, SFX opsional, MP4 1080×1920, ZIP editable dan laporan Studio | Perlu plan eksplisit dan OpenMotion. Tidak memilih dialog atau beat otomatis. |
| `ref02` | Caption serif per frasa mengikuti ucapan, panel bukti/chart/stat, hook dan ikon popup opsional; 1080×1920 | Perlu plan dan runtime OpenMotion. Insert adalah ilustrasi, bukan capture dashboard atau subtitle transkrip. |
| `ref03` | Caption tebal kata-per-kata, kartu checklist/score/slide/stat di atas pembicara, hook dan ikon popup opsional; 1080×1920 | Perlu plan dan runtime OpenMotion. Kartu tinggi bisa menyentuh dagu; penanda tetap teks, bukan tombol aktif. |

`dynamic-podcast` bukan preset publik; CLI menolaknya. Starter ini memakai rentang manual atau plan, bukan shortlist otomatis. `--start`/`--end` memakai detik sumber dan dibatasi 60 detik per render. Punch Basic dihitung dari awal klip. Basic dan Lite menghasilkan 720×1280 @30 fps (H.264, dengan audio bila tersedia). Verifikasi CLI memeriksa metadata dan full decode, bukan kualitas editorial: tonton hasil untuk mengecek crop, sinkronisasi, dan akurasi subtitle.

Simpan output di filesystem yang mendukung hard link (misalnya ext4, APFS, atau NTFS). Quick start diverifikasi di Ubuntu. File hasil tidak ditimpa; pilih path baru. CLI tidak memasang paket sistem atau membaca cookie browser.

## Lite: satu pembicara + subtitle

```sh
python3 pipeline.py run "/path/video.mp4" output/klip-lite.mp4 --style lite --start 15 --end 40 --language id --install
```

Siapkan Python dengan `venv` dan `pip`, FFmpeg dengan `libass`, serta font DejaVu Sans. `--install` memasang paket Python di `.starter-venv` dan menyiapkan model Whisper; instalasi awal perlu jaringan. Audio diproses di mesin yang menjalankan CLI. Jika memakai agent, izinkan instalasi secara eksplisit dan jangan berikan materi privat ke provider agent tanpa persetujuan.

### Input YouTube

Untuk satu video HTTPS YouTube yang kamu punya izin untuk unduh dan olah, gunakan URL yang dikutip sebagai input dan tambahkan `--allow-download`. Jalur ini membutuhkan downloader dan Deno atau Node yang kompatibel; lihat [`requirements/youtube.txt`](requirements/youtube.txt) dan [dependensi](ref01/DEPENDENCIES.md). Batas unduh 30 menit dan ada batas ukuran/format. Jika YouTube menolak, gunakan MP4 lokal berizin, bukan cookies atau bypass.

Sumber YouTube sering lebih dari 60 menit dan melewati batas 30 menit di atas. Unduh sendiri di mesin yang diizinkan, lalu beri MP4 lokal ke `pipeline.py`. Pilih satu segmen 15-60 detik lebih dulu (`--start`/`--end` untuk `basic`; `cuts` di plan untuk REF), jangan merender video penuh.

## Tiga style motion

![Contoh sintetis: crop sumber, tipografi speaker, cutaway chat, lalu kembali ke speaker.](demo/ref01-before-after.jpg)

[MP4 sumber sintetis](demo/ref01-source.mp4?raw=true) · [MP4 hasil REF-01](demo/ref01-after.mp4?raw=true)

Jalankan tiap baris dari root repo; semuanya memakai fixture sintetis yang sama. `--install` di baris pertama memberi izin instalasi runtime lokal bila belum siap. Ketiga preset motion ini butuh input dengan track audio.

```sh
python3 pipeline.py run demo/ref01-source.mp4 output/ref01.mp4 --style ref01 --plan ref01/examples/clip-ref01.json --install
python3 pipeline.py run demo/ref01-source.mp4 output/ref02.mp4 --style ref02 --plan ref01/examples/clip-ref02.json
python3 pipeline.py run demo/ref01-source.mp4 output/ref03.mp4 --style ref03 --plan ref01/examples/clip-ref03.json
```

Range berasal dari `cuts` di plan, bukan `--start`/`--end`. Untuk video sendiri, salin plan style yang sama lalu edit rentang, teks, dan beat. Ikuti [pintu masuk aturan plan REF-01](ref01/AGENTS.md) (rinciannya [plan](ref01/PLAN-rules.md), [matte](ref01/MATTE.md), [SFX](ref01/SFX.md)) dan [setup runtime](ref01/DEPENDENCIES.md). Untuk framing REF-01 ada [panduan framing board](ref01/BOARD-FOCUS.md). Untuk plan REF-02/03, mulai dari [indeks aturan plan](ref01/PANEL-STYLES.md); detailnya di [REF-02](ref01/STYLE-ref02.md), [REF-03](ref01/STYLE-ref03.md), dan [hook + ikon popup](ref01/LAYERS.md).

`--install` menyiapkan kit dan membangun OpenMotion pada commit yang dipin; butuh Git, Node, npm dan Chrome/Chromium. `--reuse-studio /path/checkout` menerima checkout OpenMotion yang dibangun pada revisi yang sama. Render menghasilkan MP4, ZIP editable, dan `*.studio.json`; ZIP contoh tidak dibundel. Tinjau ketentuan dependency sebelum membagikan ZIP editable; lihat [catatan pihak ketiga](THIRD_PARTY_NOTICES.md).

## Tes dari environment bersih

Satu perintah untuk semua suite offline: `./run-tests.sh` (membuat `.starter-venv` bila belum ada; beri path Python 3.12 sebagai argumen bila default sistem terlalu baru). Rinciannya di bawah.

```sh
# Smoke Basic dan kontrak CLI tanpa mengunduh model:
python3 -B -m unittest -q test_starter test_pipeline test_ref_styles

# Suite root dengan dependensi Lite yang dipin, dari root repo:
python3 -m venv .starter-venv
.starter-venv/bin/python -m pip install -r requirements/lite.txt
.starter-venv/bin/python -B -m unittest -q

# Suite kontrak dan engine REF-01, dari venv Lite di atas (menyediakan NumPy):
.starter-venv/bin/python -B -m unittest discover -s ref01 -q
.starter-venv/bin/python -B -m unittest discover -s ref01/engine -q
```

Jangan gunakan OpenCV global yang tidak membawa `haarcascade_frontalface_default.xml`; wheel pada [`requirements/lite.txt`](requirements/lite.txt) menyediakannya. Tes ASR opsional memakai `CUANCLIP_TEST_WHISPER_MODEL` dan snapshot `Systran/faster-whisper-tiny.en` atau `Systran/faster-whisper-small`. Tes Lite end-to-end opsional membutuhkan `CUANCLIP_TEST_MOVING_SPEAKER` (fixture berizin dengan ucapan Inggris dan satu pembicara bergerak) serta cache model `tiny` multibahasa.
