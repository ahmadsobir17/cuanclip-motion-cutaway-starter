# REF-01: Arahkan framing ke papan tanpa retiming

Ubah plan, bukan renderer. `cuts[]` memakai **frame sumber @30 fps**, akhir eksklusif. `ref01.picture`, `ref01.type`, `words[].at` dan `sfx[].frame` tetap memakai **frame output**. Crop berubah langsung di batas cut, bukan pan beranimasi. Untuk footage 16:9 1920×1080 yang di-cover ke 9:16, hanya sekitar 608 px lebar sumber yang masuk; tepi kiri mendekati `(1920 - 608) × crop_x`.

## Mulai tanpa footage privat

Jalankan dari root repo. [Plan simulasi](examples/clip-ref01-board-focus.json) memakai demo sintetis 4 detik yang sudah ada. Frame output `[12,34)` digeser ke kanan lalu kembali ke tengah; hanya `y` pada tipografi pertama yang berubah. Tidak ada transkrip sungguhan atau board fisik dalam fixture.

```sh
python3 ref01/kit.py intake demo/ref01-source.mp4 output/board-focus-demo-job
python3 ref01/kit.py check output/board-focus-demo-job ref01/examples/clip-ref01-board-focus.json
python3 -B -m unittest discover -s ref01 -p test_portable.py -k board_focus -v
```

Harapannya 120 frame, 3 beat, 3 blok tipografi, 1 cue SFX. Gunakan nama job baru jika sudah ada. Untuk menguji ekspor penuh, jalankan perintah berikut dengan runtime terpasang, atau tambahkan `--install` jika diizinkan. Lihat [dependency OpenMotion](DEPENDENCIES.md).

```sh
python3 pipeline.py run demo/ref01-source.mp4 output/board-focus-demo.mp4 \
  --style ref01 --plan ref01/examples/clip-ref01-board-focus.json
```

## Lanjutkan revisi lokal 1.014 frame

Mulai dari salinan plan hook sebelumnya (`plan-hook.json`) atau langsung plan hasil revisi (`board-focus.plan.json`). Kedua plan editorial dan MP4 sumber landscape lengkap harus diperoleh secara privat dari pemilik; contoh sintetis tidak dapat merender klip asli. Jika mulai dari plan hook sebelumnya, terapkan **hanya** delta berikut:

| Frame sumber `[in,out)` | `crop_x` | Fungsi |
| --- | --- | --- |
| `[10815,11015)` | `0.34` | Framing speaker semula |
| `[11015,11198)` | `0.56` | Papan dan tangan, output `[200,383)` / 00:06,67–00:12,77 |
| `[11198,11285)` | `0.34` | Kembali ke speaker |
| `[11285,11515)` | `0.28` | Tidak berubah |
| `[11515,11829)` | `0.27` | Tidak berubah |

- Set `y: 445` pada tiga blok tipografi output `[200,255)`, `[255,340)`, dan `[340,415)`. Pertahankan isi, `from`/`to`/`hit`, hook `under`, `picture`, serta `sfx`.
- Bandingkan urutan frame sumber sebelum dan sesudah pemecahan, bukan jumlah frame saja. `kit.py check` harus melaporkan 1.014 frame, 6 beat, 10 blok tipografi, dan 17 cue SFX. `check` tidak membuktikan hasil gambar atau tata letak.
- Render ke nama baru. Contoh batas untuk laptop Linux dengan `systemd` dan runtime yang sudah disiapkan: jalankan satu render; jangan sengaja melepas batas bila proses gagal. `SOURCE_MP4` dan `BOARD_PLAN` menunjuk file lokal berizin.

```sh
systemd-run --user --scope -p MemoryHigh=2G -p MemoryMax=2600M -p MemorySwapMax=2G \
  env PRODUCER_MAX_CONCURRENT_RENDERS=1 PRODUCER_LOW_MEMORY_MODE=1 nice -n 8 \
  python3 pipeline.py run "$SOURCE_MP4" output/board-focus.mp4 --style ref01 --plan "$BOARD_PLAN"
```

## QC dan audio

1. Baca laporan `*.studio.json`, uji integritas ZIP, dan cek output native dengan FFprobe + full decode. Untuk revisi lokal, harapkan 1080×1920 H.264/AAC @30 fps, 1.014 frame / 33,8 detik. Periksa frame di kedua sisi tiap batas crop serta keterbacaan tulisan dan hook pada layar HP. Tinjau sinkron dialog dan SFX dengan mendengarkan.
2. Memecah cut bisa mengubah AAC meski timing dan cue tidak berubah. Bila audio lama harus tetap identik, dan frame sumber, panjang, start, serta timing kedua output sudah diverifikasi cocok, mux **video baru + AAC lama** ke file handoff terpisah. Ganti `APPROVED_MP4` dengan MP4 hook lama yang audionya mau dipertahankan. Ini bukan pengganti ekspor REF-01 native.

```sh
ffmpeg -nostdin -v error -n -i output/board-focus.mp4 -i "$APPROVED_MP4" \
  -map 0:v:0 -map 1:a:0 -c copy -movflags +faststart output/board-focus-final.mp4
for f in output/board-focus.mp4 "$APPROVED_MP4" output/board-focus-final.mp4; do
  printf '\n%s\n' "$f"
  ffprobe -v error -show_entries stream=codec_type,codec_name,start_time,duration,nb_frames -of compact "$f"
  ffmpeg -nostdin -v error -i "$f" -map 0:v:0 -map 0:a:0 -c copy -f streamhash -hash sha256 -
done
ffmpeg -nostdin -v error -xerror -i output/board-focus-final.mp4 \
  -map 0:v:0 -map 0:a:0 -f null -
```

Hash video handoff harus cocok dengan video native; hash AAC handoff harus cocok dengan versi lama. Hash payload tidak membuktikan timestamp, jadi cocokkan metadata stream juga. ZIP dan laporan Studio merujuk ekspor native, bukan mux handoff. Simpan sumber, plan editorial lengkap, ZIP, dan hasil render di luar Git.
