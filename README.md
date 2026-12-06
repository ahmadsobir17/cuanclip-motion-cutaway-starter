# CuanClip Motion Cutaway Starter

**Potong satu MP4 jadi klip vertikal 9:16 di komputermu.** Demo `basic` tidak butuh akun CuanClip, API key, model AI, atau upload video.

> **Pakai HP? [Buka CuanClip dari HP →](https://cuanclip.id/)** Ini produk web terpisah. Preset Starter di repo ini bukan pilihan preset di dashboard.

## Coba demo Basic

Siapkan Git, Python 3.11+, serta `ffmpeg` dan `ffprobe` di `PATH`. Quick start ini diuji di Ubuntu; FFmpeg perlu encoder `libx264`. Jika sudah membuka folder repo, langsung jalankan baris `python3`.

```sh
git clone https://github.com/ahmadsobir17/cuanclip-motion-cutaway-starter.git
cd cuanclip-motion-cutaway-starter
python3 pipeline.py run demo/source.mp4 output/demo.mp4 --style basic --start 0.5 --end 5.5 --punch 1.5:3.5
```

Buka **`output/demo.mp4`**: klip vertikal 5 detik (720×1280, 30 fps), dengan crop tengah dan zoom singkat. CLI melaporkan `full_decode: true` setelah berhasil membaca seluruh hasil. Demo ini tidak punya audio. Kalau mau mengulang, ganti nama output supaya hasil lama tidak tertimpa.

![Preview Before 16:9 dan After 9:16 dari interval sumber yang sama; panel After memperlihatkan crop tengah dan zoom sementara.](demo/basic-preview.gif)

MP4 contoh: [sumber 16:9](demo/source.mp4?raw=true) · [hasil Basic 9:16](demo/after.mp4?raw=true). Keduanya sintetis; preview di atas bukan output tambahan dari CLI. [Detail demo](demo/README.md).

## Pakai video sendiri

```sh
python3 pipeline.py run "/path/video.mp4" output/klip.mp4 --style basic --start 15 --end 40
```

Ganti path serta detik awal–akhir dengan rentang videomu (maksimal 60 detik). Pilih momen yang subjeknya dekat tengah. `basic` tidak melacak wajah, membuat subtitle, atau memilih momen otomatis. Jika tidak memberi rentang, CLI mengambil maksimal 30 detik pertama. Audio sumber disertakan bila tersedia pada hasil potong.

### Prompt untuk Hermes, Codex, atau Claude Code

Buka agent dari folder repo. Agent perlu terminal dan akses ke file video. Kalau belum punya video, cukup kirim: **“Baca AGENTS.md dan jalankan demo Basic dari README.”** Untuk video sendiri, salin prompt ini:

```text
Baca AGENTS.md. Potong [PATH_MP4_LOKAL] dari detik [AWAL] sampai [AKHIR].
Saya punya izin mengolah video ini. Jalankan pipeline.py run dengan --style basic
ke file baru di output/. Jangan unggah video atau ganti preset. Kalau gagal,
sebutkan tahapnya. Kalau berhasil, berikan path MP4 dan hasil full_decode.
```

## Setelah demo pertama

- **Lite**: mengikuti satu wajah dan menambahkan subtitle ucapan. Perlu setup lokal tambahan.
- **REF-01**: tipografi per beat dan cutaway `chat`/`paper`, dengan plan eksplisit dan runtime OpenMotion terpisah.
- Lihat [panduan lanjutan](GUIDE.md) untuk setup, input YouTube berizin, tes, dan batas tiap preset. Paket Starter ini bukan workflow shortlist otomatis atau REF-01 Showcase.

Kode tersedia untuk ditinjau dan dicoba sesuai petunjuk repo; **bukan rilis open-source**. Lihat [catatan aset pihak ketiga](THIRD_PARTY_NOTICES.md).
