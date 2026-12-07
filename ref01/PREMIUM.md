# Standar plan premium (semua style)

Engine sudah mengurus **tampilan** premium: bracket dan sapuan cahaya di hook, tile popup bergradasi dengan glow, percikan, ring, dan ikon yang tergambar, plus pill pada kata kunci caption. Semua itu otomatis untuk `ref01`, `ref02`, dan `ref03`.

Yang membuat klip terasa **ramai**, dan bukan cuma rapi, adalah kepadatan plan. Model yang menulis plan wajib memenuhi enam aturan di bawah. Contoh lengkapnya ada di [`examples/clip-ref03-premium.json`](examples/clip-ref03-premium.json).

## 1. Waktu per kata, bukan per segmen

Transkrip klip yang sudah dipotong dengan timestamp per kata (mis. faster-whisper `word_timestamps=True`, `beam_size=5`), lalu konversi ke frame output: `frame = round(detik * 30)`. Timestamp segmen kasar membuat popup dan caption terlambat 0,5–1 detik dan terasa lepas dari ucapan.

## 2. Mulai di kalimat utuh, akhiri di kalimat utuh

`cuts[0].in_frame` jatuh tepat sebelum kata pertama kalimat pembuka, bukan di sisa kalimat sebelumnya. Akhir klip jatuh setelah kalimat penutup selesai; jangan berhenti di kalimat menggantung seperti "Simpelnya gini."

## 3. Hook sejak frame 3

- `hook.from` 0–5, durasi 45–75 frame.
- Hook mengambil klaim terkuat dari ucapan. Untuk REF-01 pakai `stack` atau `number` bila ingin hook paling besar; `question` lebih kecil.

## 4. Elemen baru tiap ≤3 detik (90 frame)

Hitung semua titik mulai: `hook.from`, tiap caption/`type`, insert, popup, dan pergantian `cuts`. Selisih antar titik berurutan, termasuk dari titik terakhir ke akhir klip, tidak boleh lebih dari **90 frame**. Targetkan 45–75 frame agar ritmenya hidup.

## 5. Popup di tiap kata benda yang bisa digambar

- Satu popup per ide yang diucapkan (data, laporan, uang, naik, waktu, dst.), sampai batas 10 per klip.
- `from` di frame kata itu diucapkan; durasi 18–30 frame.
- Label 1–2 kata seperti diucapkan, bukan salinan caption.
- `anchor` di sisi yang **tidak** ada wajahnya.

## 6. Crop mengikuti pembicara

Satu `crop_x` untuk seluruh klip akan memotong pembicara kedua. Pecah `cuts[]` di tiap pergantian shot (ganti kamera atau ganti pembicara) dan setel `crop_x` per potongan ke posisi wajah (0 kiri, 1 kanan). Deteksi pergantian shot dari perubahan piksel antar frame, lalu konfirmasi posisi wajah dengan detektor wajah atau pengecekan visual. Urutan frame sumber tidak boleh berubah.

## 7. SFX pada momen visual

- Hook: satu cue `ui` yang mengembang (mis. `interface-sounds/maximize_006`, `max_ms` 380, `gain_db` −18).
- Tiap popup: cue pendek di frame `from` (mis. `interface-sounds/drop_002`, 190 ms, −20 dB).
- Tiap pergantian cut: cue tipis (mis. `interface-sounds/minimize_007`, 186 ms, −22 dB).
- Cue tidak boleh tumpang tindih (lihat [SFX.md](SFX.md)). Dengarkan hasil render sebelum menyatakan sinkron.

## QC sebelum lapor

Ambil frame di waktu yang **spesifik**, bukan acak: frame 0,3 dan 1,5 detik untuk hook, tiap `from + 6` popup, dan satu frame di tiap cut. Periksa:

- hook besar terbaca di 2 detik pertama;
- popup dan labelnya tampil di waktu yang direncanakan;
- tidak ada wajah yang tertutup atau terpotong tepi;
- tidak ada teks yang terpotong.

Decode yang lolos bukan bukti visual.
