# CuanClip Motion Cutaway Starter

**Coba bikin satu klip vertikal 9:16 dari timestamp**, dengan crop tengah dan punch-in di momen pilihanmu. Bisa dijalankan dari terminal atau dibantu Claude Code, Codex, dan coding agent lain.

> **Pakai HP aja? Nggak perlu clone repo atau instal FFmpeg.**
>
> **[Buka CuanClip dari HP →](https://cuanclip.id/)**
>
> Buka di browser HP dan mulai dari link YouTube yang kamu punya izin untuk olah. Ini jalur produk web CuanClip, bukan cara menjalankan Starter atau memilih efek demo ini di dashboard.

## Lihat hasilnya dulu

[![Before dan after: ilustrasi lebar dan hasil crop vertikal dengan punch-in](demo/before-after.jpg)](demo/after.mp4)

[Lihat MP4 hasil demo](demo/after.mp4) · [Lihat sumber demo](demo/source.mp4). Keduanya memakai animasi sintetis orisinal, bukan footage pelanggan atau referensi pihak lain.

## Jalankan di PC/laptop

Butuh Git, Python 3, serta FFmpeg dan FFprobe di `PATH` (dengan encoder `libx264` dan `aac`). Linux/macOS: pakai `python3` seperti di bawah. Di Windows, pakai `py -3` jika itu cara instalasi Python-mu. Simpan output di drive lokal yang mendukung hard link, misalnya NTFS, APFS, atau ext4. Tidak perlu API key, akun CuanClip, atau OpenMotion untuk render lokal.

```sh
git clone https://github.com/ahmadsobir17/cuanclip-motion-cutaway-starter.git
cd cuanclip-motion-cutaway-starter
mkdir output
python3 starter.py demo/source.mp4 output/demo.mp4 --start 0.5 --end 5.5 --punch 1.5:3.5
```

Ganti `demo/source.mp4` dengan MP4 berizin milikmu, dan pilih nama output yang belum ada. `--start` dan `--end` dihitung dalam detik dari **video sumber**. `--punch` dihitung dari **awal klip hasil**: pada contoh ini zoom mulai 1,5 detik setelah klip dimulai (detik ke-2 video sumber). Hapus `--punch` untuk crop biasa.

Output: satu MP4 **720×1280, 30 fps, H.264**, dengan AAC jika sumber memiliki audio. Maksimal 60 detik per klip. Crop mengikuti tengah frame, bukan wajah. Starter tidak memilih momen otomatis, tidak membuat subtitle, dan tidak mengekspor proyek editable. Ini demo motion dasar, bukan engine REF‑01 atau preset produksi CuanClip.

## Prompt siap pakai

Buka agent dari root repo. Ganti bagian dalam kurung siku sebelum menempel prompt. Baca juga [panduan agent](AGENTS.md).

### 1. Coba demo tanpa footage sendiri

```text
Baca AGENTS.md dan README.md. Buat folder output jika belum ada. Dari demo/source.mp4, render rentang 0.5–5.5 detik memakai starter.py dan beri punch-in pada detik 1.5–3.5 relatif ke klip. Pilih nama output baru. Cek ukuran, fps, dan full decode. Beri path MP4 dan hasil cek. Jangan unggah apa pun.
```

### 2. Render klip dari video sendiri

```text
Baca AGENTS.md dan README.md. Pakai MP4 lokal [PATH_VIDEO] dan ambil [MULAI_DETIK] sampai [AKHIR_DETIK] dari sumber. Render versi vertikal ke output/klip.mp4 tanpa menimpa file; kalau sudah ada, pilih nama baru. Pakai punch-in pada [MULAI_PUNCH:AKHIR_PUNCH] relatif ke awal klip, atau hapus opsi itu kalau tidak ada momen yang perlu ditegaskan. Jalankan ffprobe dan full decode, lalu beri path beserta durasi. Jangan unggah video.
```

### 3. Bandingkan hasil dengan dan tanpa punch-in

```text
Baca AGENTS.md. Dari [PATH_VIDEO], buat dua klip dengan rentang sumber yang sama, [MULAI_DETIK]–[AKHIR_DETIK]: satu tanpa --punch dan satu dengan --punch [MULAI_PUNCH:AKHIR_PUNCH]. Simpan di dua path berbeda. Cek durasi dan decode keduanya. Kalau bisa melihat frame hasilnya, cek apakah subjek terpotong saat zoom; kalau tidak bisa, bilang belum dicek secara visual. Jangan unggah hasilnya.
```

### 4. Audit klip sebelum dipakai

```text
Baca AGENTS.md. Audit [PATH_OUTPUT_MP4] dengan ffprobe dan full decode FFmpeg. Laporkan durasi, resolusi, fps, codec, dan ada/tidaknya audio. Kalau bisa cek visual dan audio, beri timestamp untuk masalah crop atau suara yang putus; pisahkan dari verifikasi teknis. Jangan edit, render ulang, atau upload.
```

## Tes

```sh
python3 -m unittest -v
```

Kode dan media demo tersedia untuk ditinjau dan dicoba sesuai petunjuk repo. Repo publik ini belum memakai lisensi open-source.
