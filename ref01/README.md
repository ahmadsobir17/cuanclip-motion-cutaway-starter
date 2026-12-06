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

## Tipe `under` dan occlusion

Blok `type` dengan `mode: "under"` menaruh kata besar **di belakang pembicara**: teks dirender di bawah lapisan subjek, jadi topi, bahu, atau tangan memotong huruf dan terbaca sebagai kedalaman. Fitur ini wajib berpasangan dengan `occlude: true`; validator menolaknya bila `occlude` tidak ada atau `words` kosong.

Pipeline menambahkan satu tahap sebelum build: `subject_matte.py` membuat matte alpha berlatar transparan dari footage yang sudah di-cut, lalu `build_studio.py` memasukkannya sebagai `<video class="subject">` di `z-index:3`, sementara komposisi teks ada di `z-index:2`. Hasil akhirnya tetap editable — matte-nya adalah aset biasa di dalam ZIP.

Bentuk plan-nya ada di `examples/clip-ref01-under.json`:

```json
{"from": 0, "to": 120, "hit": 6, "y": 433,
 "mode": "under", "occlude": true, "size": 168, "key": "BAYARANNYA", "setup": "",
 "words": [{"at": 6, "end": 40, "text": "BAYARANNYA", "rot": -7}]}
```

`y` untuk `under` boleh 200..1500 (blok tipografi biasa dikunci 360..990), `hit` wajib `> from`, dan tiap `words[]` butuh `at`, `end`, `text` (≤24 karakter), serta `rot`.

Setiap kata masuk dengan **slam**: mulai oversize + blur, lalu mendarat dengan `expo.out` dan menyisakan tilt `rot` selama ditampilkan. `pop` mengatur panjang slam (frame), `kick_at` menambah pulsa skala satu kali, dan `x0`/`x1` menggeser kata secara horizontal.

Untuk menumpuk kata menjadi satu blok, beri `dy` (satuan `em` dari `font-size` blok, rentang -6..6) alih-alih mengubah `y`: semua kata berbagi anchor yang sama lalu digeser vertikal. Nilai negatif menumpuk **ke atas**, dan itu arah yang benar — area dada pembicara paling tertutup matte, jadi tumpukan ke bawah akan menenggelamkan kata. Ukur dulu dengan alpha: pada klip uji, stage y≈530 ke bawah hanya menyisakan 45–55% visibilitas, sementara di atasnya 100%.

Dua hal yang perlu diketahui sebelum memakai `under`:

**Interpretasi model tidak selalu bagus.** Selfie segmenter bisa membaca bidang terang, kaca, atau pantulan sebagai bagian subjek. Pada footage dengan dinding/whiteboard glossy, matte melebar sampai tepi frame dan menelan teks. Menaikkan threshold **tidak** menyelesaikannya: pada klip uji, cakupan area teks nyaris sama di ambang 0,45 dan 0,65 (41,2% vs 40,5%). Periksa dulu matte-nya, jangan asumsikan threshold salah.

**Posisi `y` harus diukur, bukan dikira.** `y` dipetakan ke `top: y*1.2 px` pada stage 1920px. Ukur visibilitas kata terhadap alpha sebelum render penuh:

```sh
# per frame: ekstrak alpha, hitung piksel opaque di band kata
ffmpeg -v error -i subject-alpha.webm -vf "select='eq(n\,45)',alphaextract" -frames:v 1 -f rawvideo -pix_fmt gray f45.gray
```

Pilih `y` yang memberi visibilitas worst-case ≥55% agar kata tetap terbaca di layar HP sambil mempertahankan potongan badan. Di klip uji, `y=700` menyisakan ~29% (kata tidak terbaca), sedangkan `y=433` memberi ~68% dengan occlusion masih terlihat.

## Ikon pada kata kunci

Tambahkan `"icon": {"name": "coins", "x": 480, "y": 480, "size": 112}` pada blok `type` biasa, atau pada item `words[]` untuk `mode: "under"`. `name` menerima `coins` atau `banknote`; SVG sudah dibundel. `x`/`y` adalah piksel kiri/atas pada kanvas 1080×1920, bukan koordinat `type.y`. `size` 64–144 px. Sisakan ruang untuk gerak dan jauhkan ikon dari muka, tangan, dan tulisan papan.

Ikon mengikuti `hit` blok atau `at` kata, lalu keluar dalam 12–21 frame tanpa SFX baru. Word berikon butuh minimal 12 frame dan harus berada di dalam rentang blok. Pada beat dengan matte, ikon tetap di belakang subjek. Gunakan `kit.py check` lalu cek visual di fase masuk, hold, dan keluar; teks dan ikon tidak perlu bersaing di setiap kata.

## Cutaway yang mengikuti dialog

Pilih visual berdasarkan frasa yang sedang diucapkan: tetap di `speaker` untuk penghubung, pakai `chat` ketika membahas percakapan, dan `paper` untuk nota atau dokumen. Tentukan batas `picture` dari waktu **output setelah concat**, lalu set `hit` tepat di onset kata yang mau ditekankan. Jangan menampilkan informasi sebelum disebut. Untuk nominal hipotetis, beri label **simulasi**, bukan bukti pembayaran.

[Contoh sintetis](examples/clip-ref01-dialogue-cues.json) memakai penanda dialog simulasi, bukan ucapan dari audio fixture: `PESAN` pada frame 34 masuk di `chat`, lalu gambar kembali ke `speaker`; `BAYAR` pada frame 89 masuk di `paper` dengan ikon `banknote`. Contoh ini memakai visual bawaan REF-01, bukan panel custom dari proyek editorial. Untuk klip nyata, ukur onset dari dialog sendiri dan cek hasil sambil mendengarkan audio asli.

Dari root repo, dengan runtime REF-01 yang dipin sudah siap:

```sh
python3 ref01/kit.py intake demo/ref01-source.mp4 output/dialogue-cues-demo-job
python3 ref01/kit.py check output/dialogue-cues-demo-job ref01/examples/clip-ref01-dialogue-cues.json
python3 pipeline.py run demo/ref01-source.mp4 output/dialogue-cues-demo.mp4 \
  --style ref01 --plan ref01/examples/clip-ref01-dialogue-cues.json
```

Harapannya 120 frame, 5 beat, 2 blok tipografi, dan 0 cue SFX. Gunakan path output yang baru bila sudah ada.

## Batas memori saat render

Matte berjalan sebagai stream (decode → segmentasi → encode) sehingga RSS tetap datar, bukan menumpuk seluruh klip di RAM. Pada mesin 7,5 GiB yang juga dipakai browser, render penuh tetap aman kalau dibatasi:

```sh
export PRODUCER_MAX_CONCURRENT_RENDERS=1 PRODUCER_LOW_MEMORY_MODE=1
systemd-run --user --scope -p MemoryHigh=2G -p MemoryMax=2600M -p MemorySwapMax=2G \
  .venv/bin/python kit.py render jobs/demo plan.json output/clip.mp4
```

Terukur pada 1.014 frame: matte penuh ~4 menit dengan RSS puncak ~381 MB, dan render lengkap ~13 menit dengan puncak scope ~2,0 GB. Tanpa `PRODUCER_MAX_CONCURRENT_RENDERS=1`, encoder paralel bisa menghabiskan RAM dan memicu OOM.

## Tes

```sh
python3 -B -m unittest discover -v
python3 -B -m unittest discover -s engine -v
```

Unit test tidak memerlukan backend produk. Uji ekspor native membutuhkan OpenMotion/Chrome; cek `kit.py render`, full decode FFmpeg, ZIP, dan laporan Studio secara terpisah.
