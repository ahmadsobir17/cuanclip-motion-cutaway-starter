# CuanClip Motion Cutaway Starter

Tempel repo + video ke Hermes, Codex, atau Claude Code. Agent menjalankan satu CLI untuk mengambil sumber berizin, memotong, merender preset yang diminta, dan memverifikasi MP4. Semua pemrosesan media berlangsung di mesin yang menjalankan CLI.

> **Pakai HP aja? [Buka CuanClip dari HP →](https://cuanclip.id/)**
>
> Ini jalur produk web terpisah. Preset Starter di repo ini bukan pilihan preset di dashboard.

## Before & After — Basic

![Before: video landscape 16:9. After: hasil crop tengah dan punch-in dalam format vertikal 9:16.](demo/before-after.jpg)

[Tonton Before · sumber 16:9](demo/source.mp4) · [Tonton After · hasil Basic 9:16](demo/after.mp4)

Ini demo sintetis: `basic` mengambil bagian tengah gambar dan memperbesar framing di momen yang ditentukan. Untuk mengikuti satu wajah dan membakar subtitle, pilih `lite`.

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

## Pilih style

| Style | Yang dihasilkan |
| --- | --- |
| `basic` | MP4 9:16 dengan crop tengah, opsional punch-in bertimer. Cocok untuk demo; bukan tracking atau subtitle. |
| `lite` | MP4 9:16 dengan reframing horizontal untuk **satu wajah** dan subtitle ucapan yang dibakar ke gambar. Cocok untuk close-up satu pembicara; tidak memilih pembicara aktif, menangani panel/diagram, atau membuat cutaway REF‑01. Jika wajah/ucapan tidak terdeteksi cukup baik, berhenti. |
| `ref01` / `dynamic-podcast` | Bukan preset publik. CLI menolak keduanya tanpa mengganti style. Untuk alur privat, pakai renderer/pipeline privat melalui akses yang sudah disetujui. |

## Jalankan dari terminal

Butuh Git, Python 3.11+ (termasuk `venv` dan `pip` untuk `--install`), FFmpeg/FFprobe dengan libx264/AAC, dan libass untuk subtitle Lite. Ubuntu adalah target verifikasi; pada Windows gunakan `py -3` bila `python3` tidak tersedia. Simpan output di filesystem yang mendukung hard link (misalnya ext4, APFS, NTFS). Tidak perlu API key, layanan CuanClip, atau repo privat.

```sh
git clone https://github.com/ahmadsobir17/cuanclip-motion-cutaway-starter.git
cd cuanclip-motion-cutaway-starter
python3 pipeline.py styles
python3 pipeline.py run demo/source.mp4 output/demo.mp4 --style basic --start 0.5 --end 5.5 --punch 1.5:3.5
```

Untuk video sendiri:

```sh
python3 pipeline.py run /path/video.mp4 output/klip.mp4 --style lite --start 15 --end 40 --language id --install
```

Untuk satu video YouTube berizin, ganti input dengan URL HTTPS yang dikutip dan tambahkan `--allow-download`. YouTube juga butuh Deno ≥2.3 atau Node ≥22 pada `PATH`. CLI memasang paket Python yang dipin di `.starter-venv`, termasuk downloader/solver hanya bila diperlukan; model ASR diunduh sekali ke cache. CLI tidak memasang paket sistem, mengambil cookies browser, mengklon repo privat, atau mengunggah media. Download YouTube paling panjang 30 menit dan dapat ditolak oleh YouTube atau batas ukuran/format; bila gagal, gunakan MP4 berizin. Tidak perlu download apa pun untuk demo Basic lokal.

`--start`/`--end` pakai detik sumber; maksimal 60 detik per render. Tanpa keduanya, CLI mengambil **30 detik pertama** (atau seluruh video jika lebih pendek), bukan mencari otomatis momen terbaik. Punch Basic dihitung relatif ke awal klip. Output baru: 720×1280, 30 fps, H.264, audio bila ada; Lite memerlukan ucapan. CLI mencetak JSON setelah verifikasi metadata dan full decode. Tracking valid tidak berarti crop pasti bergerak (subjek bisa diam); preview hasil untuk menilai crop, keterbacaan, dan sinkronisasi. Subtitle ASR bisa salah dengar.

## Tes

Untuk menguji Basic dan kontrak CLI tanpa dependency Lite, jalankan `python3 -B -m unittest -v test_starter test_pipeline`. Setelah `--install` untuk Lite, pakai Python `.starter-venv` agar tes tracking dan subtitle memakai versi yang dipin:

```sh
.starter-venv/bin/python -B -m unittest -v  # Windows: .starter-venv\Scripts\python.exe
```

Tes ASR offline memeriksa frasa Inggris yang spesifik; arahkan `CUANCLIP_TEST_WHISPER_MODEL` ke snapshot lokal `Systran/faster-whisper-tiny.en` atau `Systran/faster-whisper-small` yang sudah diuji, bukan `tiny` multibahasa. Tes Lite end-to-end terpisah: set `CUANCLIP_TEST_MOVING_SPEAKER` ke fixture 5 detik satu pembicara bergerak dengan ucapan Inggris dan siapkan `tiny` multibahasa di cache.

Kode publik ini tersedia untuk ditinjau dan dicoba sesuai petunjuk repo; belum memakai lisensi open-source.
