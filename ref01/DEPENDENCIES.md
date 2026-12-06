# Setup untuk coding agent

Gunakan Python 3.11+ (3.12 diuji), FFmpeg dan FFprobe di `PATH` dengan libx264/AAC. Untuk profil `clean` dengan caption/hook, FFmpeg juga butuh `libass` dan font DejaVu Sans (lihat `ffmpeg -filters`). Setup buat `.venv/` dan `.runtime/` **di folder kit**, tanpa global pip, sudo, atau pengubahan config agent. Kalau host tidak mengizinkan instalasi, laporkan dependency mana yang kurang; jangan bypass sandbox.

| Job | Jalankan sebelum bekerja | Tambahan |
|---|---|---|
| MP4 + timestamp, tanpa caption | `python3 setup.py` | Tanpa paket pip tambahan |
| Transkripsi lokal | `python3 setup.py --asr` | `small` default; `--model tiny` jika CPU lambat, lalu pakai nama yang sama saat `transcribe`. Model diunduh sekali ke cache Hugging Face; audio tidak dikirim. Jika diperlukan, pemilihan momen dilakukan terpisah oleh pengguna atau agent; kit ini tidak menghasilkan shortlist. |
| YouTube | `python3 setup.py --youtube` | `yt-dlp[default]` + Deno atau Node yang kompatibel. Setup menyediakan Node melalui wheel jika belum sesuai. |
| Google Drive publik | `python3 setup.py --drive` | `gdown` untuk satu file. Folder, login, dan konten privat bukan scope. |
| REF-01 editable | `python3 setup.py --openmotion` | Git, Node (22.22.2+/24.15+/26+), npm, Chrome/Chromium. Setup clone/build OpenMotion bersih dan mencoba Chrome Headless Shell bila browser tidak terpasang. |
| Tipe `under` (occlusion) | — | Opsional. Butuh `mediapipe` + `opencv-python` + `numpy` di interpreter **terpisah** dari kit venv, plus `engine/selfie_segmenter.tflite`. Kit venv sengaja tidak membawa dependensi ML. Arahkan dengan `REF01_MATTE_PYTHON=/path/to/python`. |
| Peralatan browser opsional dari installer kit | `python3 setup.py --preview` | Chrome/Chromium + `websocket-client`. Fixture demo HTML dari kit awal tidak disertakan dan profil ini tidak dibutuhkan untuk MP4. |

Flags bisa digabung, misalnya `python3 setup.py --asr --youtube --openmotion`. `--all` memasang semua profil dan tidak diperlukan untuk input MP4 biasa. Pakai interpreter yang dicetak: `.venv/bin/python` (Windows native: `.venv\Scripts\python.exe`). `python3 setup.py --doctor` menampilkan prerequisite; kalau FFmpeg belum ada, agent bisa memasangnya dari package manager tepercaya dengan izin host (Ubuntu `ffmpeg`, macOS `brew install ffmpeg`, Windows native paket FFmpeg dari package manager), atau menambahkan binary yang sudah diizinkan ke PATH. Untuk OpenMotion di Windows, pakai WSL; portable end-to-end kit ini diuji di Ubuntu, bukan native Windows/macOS. Browser tanpa lib sistem tetap perlu lib Chrome di host. Jika Chrome terpasang di lokasi lain, set `MOTION_BROWSER_PATH` ke executable.

## Sumber upstream

- OpenMotion: `https://github.com/nexu-io/openmotion.git`, tag `v0.2.1`, commit `34df9b1aeae201c127ce2f7a1db3f42deed486aa`; `npm ci` memakai lock upstream. Opsional `--reuse-studio /path/to/trusted/checkout` untuk checkout yang sudah dibangun dan commit-nya persis sama.
- ASR: paket `faster-whisper`; model multilingual default `Systran/faster-whisper-small`. Dijalankan offline setelah caching.
- Occlusion `under`: MediaPipe `selfie_segmenter` float16, `https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite` (Apache-2.0, 249.537 byte). Disertakan di `engine/selfie_segmenter.tflite`; SHA-256 `191ac9529ae506ee0beefa6b2c945a172dab9d07d1e802a290a4e4038226658b`, identik dengan unduhan resmi.
- SFX: **696 Kenney CC0** dari `https://github.com/kapishdima/soundcn` commit `7cbfbb3f56e8548b81fb26410bdcea657447d087`. OGG, digest, durasi, atribusi dan sumber lisensi di `engine/soundcn-bank/`. Tidak perlu clone Soundcn, npm Soundcn, atau install REA. Voice/jingle tidak boleh disisipkan otomatis lewat validator SFX.
- Anton: Google Fonts `ofl/anton`; font dan SIL OFL disertakan di `engine/fonts/`. GSAP berasal dari dependency OpenMotion, bukan instalasi frontend terpisah.

```sh
python3 setup.py --doctor
.venv/bin/python -m unittest discover -v
.venv/bin/python -m unittest discover -s engine -v
```
