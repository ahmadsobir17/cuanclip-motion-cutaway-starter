# CuanClip Motion Cutaway Starter

Tempel repo + video ke Hermes, Codex, atau Claude Code. Agent menjalankan satu CLI untuk mengambil sumber berizin, memotong, merender preset yang diminta, dan memverifikasi MP4. Semua pemrosesan media berlangsung di mesin yang menjalankan CLI.

> **Pakai HP aja? [Buka CuanClip dari HP →](https://cuanclip.id/)**
>
> Ini jalur produk web terpisah. Preset Starter di repo ini bukan pilihan preset di dashboard.

## Before & After — Basic

![Before: video landscape 16:9. After: hasil crop tengah dan punch-in dalam format vertikal 9:16.](demo/before-after.jpg)

[Tonton Before · sumber 16:9](demo/source.mp4) · [Tonton After · hasil Basic 9:16](demo/after.mp4)

Ini demo sintetis: `basic` mengambil bagian tengah gambar dan memperbesar framing di momen yang ditentukan. Untuk mengikuti satu wajah dan membakar subtitle, pilih `lite`.

## Before & After — REF-01

![Kiri: crop 9:16 sumber sintetis. Tiga panel berikutnya: tiga beat REF-01 — tipografi speaker, cutaway chat, lalu speaker lagi.](demo/ref01-before-after.jpg)

[Tonton Before · sumber 16:9](demo/ref01-source.mp4) · [Tonton After · hasil REF-01 9:16](demo/ref01-after.mp4)

REF-01 mengganti lapisan subtitle biasa dengan **komposisi tipografi per beat**: kata kunci muncul mengikuti dialog di atas footage speaker, lalu satu cutaway `chat` atau `paper` menutup sebagian timeline, lalu kembali ke speaker. Hasilnya MP4 1080×1920 @30 fps (H.264/AAC), ZIP editable OpenMotion, dan laporan verifikasi `*.studio.json`.

ZIP editable tidak ikut di repo demo karena di dalamnya ada `gsap.min.js` yang diambil dari OpenMotion; ZIP itu muncul di folder `output/` saat kamu render sendiri.

Demo di atas memakai source sintetis 4 detik dan plan contoh (`ref01/examples/clip-ref01.json`) yang teksnya masih contoh — bukan cuplikan ucapan siapa pun. Ganti teks, beat, dan cue SFX sesuai dialog asli; lihat [`ref01/AGENTS.md`](ref01/AGENTS.md).

## Prompt siap pakai (Hermes / Codex / Claude Code)

Salin prompt ini. Ganti dua bagian dalam kurung siku. Kalau sudah punya salinan repo, buka agent dari folder yang berisi `pipeline.py` dan `AGENTS.md`.

```text
Pakai https://github.com/ahmadsobir17/cuanclip-motion-cutaway-starter.git
Video: [PATH_MP4_ATAU_LINK_YOUTUBE] — saya punya izin mengolahnya dan,
kalau input YouTube, mengunduhnya. Style: lite. Rentang: [DETIK_AWAL–DETIK_AKHIR].
Pakai salinan di folder kerja kalau sudah ada pipeline.py dan AGENTS.md;
kalau belum, clone repo di atas. Mulai dari root dan baca AGENTS.md.
Eksekusi pipeline.py run sampai keluar MP4; jangan cuma kasih perintah.
Saya izinkan --install untuk dependency dan model lokal. Pakai --allow-download
hanya untuk link YouTube berizin di atas. Jangan ganti style, pakai FFmpeg manual,
atau upload media. Jika gagal, sebut tahapnya; jangan klaim berhasil.
Kalau sukses, berikan file/path MP4, rentang sumber, jumlah cue subtitle,
dan hasil tracking serta cek decode dari JSON CLI.
```

Kalau belum punya video, kirim: **“Baca AGENTS.md lalu jalankan demo Basic dari README.”** Link repositori saja tidak menjalankan kode. Agent perlu terminal, akses file/video di mesin itu, dan izin jaringan bila clone, instalasi, atau download diperlukan.

Untuk REF-01, pakai prompt ini. Sebutkan potongan dan kata kunci yang mau ditonjolkan, karena REF-01 tidak menebak beat sendiri:

```text
Pakai https://github.com/ahmadsobir17/cuanclip-motion-cutaway-starter.git
Video: [PATH_MP4_ATAU_LINK_YOUTUBE] — saya punya izin mengolahnya.
Style: ref01. Salin contoh plan ref01/examples/clip-ref01.json, lalu ganti
teks dan beat-nya dengan dialog asli di rentang [DETIK_AWAL–DETIK_AKHIR].
Pakai salinan di folder kerja kalau sudah ada pipeline.py; kalau belum, clone repo.
Mulai dari root, baca AGENTS.md dan ref01/AGENTS.md.
Eksekusi pipeline.py run --style ref01 --plan <plan-baru> sampai keluar MP4;
jangan cuma kasih perintah. Saya izinkan --install untuk dependency lokal.
Jangan ganti style, jangan pakai FFmpeg manual, jangan upload media.
Kalau sukses, berikan path MP4, ZIP editable, status studio_verification,
dan jumlah frame. Pisahkan verifikasi teknis dari QC visual dan uji dengar.
```

**Lanjutkan revisi framing REF-01:** baca [handoff board focus](ref01/BOARD-FOCUS.md). Ada plan simulasi, delta revisi per frame, batas render laptop, dan cara mempertahankan AAC lama bila yang berubah hanya gambar.

## Pilih style

| Style | Yang dihasilkan |
| --- | --- |
| `basic` | MP4 9:16 dengan crop tengah, opsional punch-in bertimer. Cocok untuk demo; bukan tracking atau subtitle. |
| `lite` | MP4 9:16 dengan reframing horizontal untuk **satu wajah** dan subtitle ucapan yang dibakar ke gambar. Cocok untuk close-up satu pembicara; tidak memilih pembicara aktif, menangani panel/diagram, atau membuat cutaway REF‑01. Jika wajah/ucapan tidak terdeteksi cukup baik, berhenti. |
| `ref01` | Potongan After-only: tipografi per beat di atas footage speaker, cutaway `chat`/`paper`, SFX opsional, 1080×1920. Butuh `--plan` eksplisit dan runtime OpenMotion yang dipin. |
| `dynamic-podcast` | Bukan preset publik. CLI menolaknya tanpa mengganti style. |

## Jalankan dari terminal

Butuh Git, Python 3.11+ (termasuk `venv` dan `pip` untuk `--install`), FFmpeg/FFprobe dengan libx264/AAC, dan libass untuk subtitle Lite. Ubuntu adalah target verifikasi; pada Windows gunakan `py -3` bila `python3` tidak tersedia. Simpan output di filesystem yang mendukung hard link (misalnya ext4, APFS, NTFS). Tidak perlu API key, layanan CuanClip, atau repo privat.

```sh
git clone https://github.com/ahmadsobir17/cuanclip-motion-cutaway-starter.git
cd cuanclip-motion-cutaway-starter
python3 pipeline.py styles
python3 pipeline.py run demo/source.mp4 output/demo.mp4 --style basic --start 0.5 --end 5.5 --punch 1.5:3.5
```

REF-01 butuh plan eksplisit. Range diambil dari `cuts` di plan, bukan dari `--start`/`--end`:

```sh
python3 pipeline.py run demo/ref01-source.mp4 output/ref01.mp4 --style ref01 --plan ref01/examples/clip-ref01.json --install
```

`--install` untuk REF-01 menyiapkan `.venv` kit dan mengklon + build OpenMotion pada commit yang dipin (`34df9b1`), jadi butuh Git, Node 22.22.2+/24.15+/26+, npm, dan Chrome/Chromium — sekitar 1 GB dan beberapa menit pada install pertama. Kalau sudah punya checkout OpenMotion di commit yang sama, tambahkan `--reuse-studio /path/checkout` untuk melewati clone dan build.

Untuk video sendiri:

```sh
python3 pipeline.py run /path/video.mp4 output/klip.mp4 --style lite --start 15 --end 40 --language id --install
```

Untuk satu video YouTube berizin, ganti input dengan URL HTTPS yang dikutip dan tambahkan `--allow-download`. YouTube juga butuh Deno ≥2.3 atau Node ≥22 pada `PATH`. CLI memasang paket Python yang dipin di `.starter-venv`, termasuk downloader/solver hanya bila diperlukan; model ASR diunduh sekali ke cache. CLI tidak memasang paket sistem, mengambil cookies browser, mengklon repo privat, atau mengunggah media. Download YouTube paling panjang 30 menit dan dapat ditolak oleh YouTube atau batas ukuran/format; bila gagal, gunakan MP4 berizin. Tidak perlu download apa pun untuk demo Basic lokal.

`--start`/`--end` pakai detik sumber; maksimal 60 detik per render. Tanpa keduanya, CLI mengambil **30 detik pertama** (atau seluruh video jika lebih pendek), bukan mencari otomatis momen terbaik. Punch Basic dihitung relatif ke awal klip. Output Basic/Lite: 720×1280, 30 fps, H.264, audio bila ada; Lite memerlukan ucapan. REF-01 mengabaikan `--start`/`--end` (rentangnya di plan) dan menghasilkan 1080×1920 @30 fps plus ZIP editable dan laporan Studio. CLI mencetak JSON setelah verifikasi metadata dan full decode. Tracking valid tidak berarti crop pasti bergerak (subjek bisa diam); preview hasil untuk menilai crop, keterbacaan, dan sinkronisasi. Subtitle ASR bisa salah dengar. Verifikasi teknis bukan QC visual atau uji dengar.

## REF-01 dan lisensinya

Engine REF-01 ada di `ref01/` dan dipanggil apa adanya oleh `pipeline.py`. Bagian yang perlu diketahui sebelum kamu memakai atau mengemas ulang:

- **Aset audio**: 696 file Kenney CC0 di `ref01/engine/soundcn-bank/`, atribusi di `ATTRIBUTION.md` dan metadata per entri di `catalog.json`.
- **Font**: Anton dari Google Fonts (SIL OFL), disertakan dengan `OFL.txt`.
- **GSAP**: tidak disertakan di repo ini. GSAP diambil dari dependency OpenMotion saat `--install`, dan lisensi GSAP 3.15.0 membatasi pemakaiannya pada website/web app/digital interface serta melarang pemakaian dalam no-code visual animation builder yang bersaing tanpa izin. Kalau kamu membangun produk editor visual di atas ini, tinjau lisensinya sendiri.
- **OpenMotion**: diklon pada commit yang dipin, bukan disalin ke repo. Repo ini tidak memuat footage, transkrip, atau hasil render siapa pun.

Tidak ada lisensi open-source di root repo ini; kode tersedia untuk ditinjau dan dicoba sesuai petunjuk. README ini tidak memberi hak untuk mendistribusikan ulang aset atau dependency pihak ketiga di luar ketentuan masing-masing.

## Tes

Untuk menguji Basic, kontrak CLI, dan aturan REF-01 tanpa dependency berat, jalankan `python3 -B -m unittest -v test_starter test_pipeline`. Tes REF-01 tidak merender; render satu klip nyata secara terpisah untuk memeriksa hasil. Setelah `--install` untuk Lite, pakai Python `.starter-venv` agar tes tracking dan subtitle memakai versi yang dipin:

```sh
.starter-venv/bin/python -B -m unittest -v  # Windows: .starter-venv\Scripts\python.exe
```

Tes ASR offline memeriksa frasa Inggris yang spesifik; arahkan `CUANCLIP_TEST_WHISPER_MODEL` ke snapshot lokal `Systran/faster-whisper-tiny.en` atau `Systran/faster-whisper-small` yang sudah diuji, bukan `tiny` multibahasa. Tes Lite end-to-end terpisah: set `CUANCLIP_TEST_MOVING_SPEAKER` ke fixture 5 detik satu pembicara bergerak dengan ucapan Inggris dan siapkan `tiny` multibahasa di cache.

Kode publik ini tersedia untuk ditinjau dan dicoba sesuai petunjuk repo; belum memakai lisensi open-source.
