# REF-02, REF-03, dan hook: layer yang mengikuti ucapan

Lihat [contoh REF-02](examples/clip-ref02.json), [contoh REF-03](examples/clip-ref03.json), dan [contoh hook REF-01](examples/clip-ref01-hook.json). Plan berisi keputusan per klip: **apa** yang muncul dan **kapan**. Engine (`engine/motion_layers.py`) menentukan **bagaimana** tampilannya dan geraknya. Jadi isi tiap klip berbeda, tetapi gayanya tetap konsisten. Tidak ada HTML, CSS, atau script di plan.

Cara agent/model mengisi plan:

1. Transkrip klip dan baca isinya. Waktu memakai frame **output** 30 fps sesudah `cuts`, akhir eksklusif.
2. Pilih satu **hook** untuk 0,5 detik pertama. Hook harus menarik dari isi ucapan, bukan kalimat generik.
3. Pecah ucapan jadi **frasa pendek** (`captions`, 2–5 kata). Muat saat frasa itu diucapkan, dan beri `emph` pada satu kata kunci kalau memang ada.
4. Tambahkan **insert** saat pembicara menyebut sesuatu yang bisa ditunjukkan, misalnya contoh, angka, grafik, atau langkah. Jangan pasang insert kalau ucapan tidak menyebut apa pun yang bisa diperlihatkan.

## Hook (`hook`, semua style)

`{"template": ..., "from": 0, "to": 24–90}`. Hook wajib mulai paling lambat frame 15. Caption, insert, dan `type` REF-01 tidak boleh berada di jendela hook.

| template | field | kapan dipakai |
|---|---|---|
| `glow-word` | `key` (≤14), opsional `setup` (≤24), `tail` (≤28) | satu kata inti yang berpendar, misalnya "bikin **trading** lebih mudah" |
| `stack` | `lines` 2–3 baris (≤18), `highlight` | klaim tegas yang dibangun per baris, dengan satu baris diberi marker |
| `question` | `text` (≤44), opsional `emph` | pertanyaan yang mengusik penonton |
| `number` | `value` (`90%`, `3x`, `12jt`), `label` (≤40) | ada angka nyata di ucapan; angkanya dihitung naik |

Hook harus bisa dipertanggungjawabkan. Jangan menulis angka atau klaim yang tidak diucapkan atau tidak terbukti.

## Ikon popup (`pops`, semua style)

`pops` menempelkan stiker ikon kecil pada kata yang sedang diucapkan, jadi penonton melihat benda yang disebut, bukan cuma teksnya.

```json
"pops": [{"icon": "scissors", "label": "clipping", "from": 563, "to": 623, "anchor": "right"}]
```

- `icon` harus salah satu nama di `engine/icons.json` (Lucide, lisensi ISC). Pilih ikon yang benar-benar disebut: `scissors` untuk clipping, `mic` untuk podcast, `target` untuk target, `chart-line` untuk grafik, `flame` untuk "lagi hot", `earth` untuk global, dan seterusnya.
- `from`/`to` frame output, minimal 18 frame. Pasang `from` di kata yang diucapkan, bukan rata per detik.
- `label` opsional, ≤22 karakter, ditulis singkat seperti diucapkan (`lagi hot`, `paham konteks`). Jangan mengulang caption persis dengan label yang sama; label menjelaskan ikonnya.
- `anchor` `right` (default) atau `left`. Default kanan karena pembicara umumnya di kiri-tengah frame. `left` hanya kalau subjek memang di kanan.
- Maksimal 10 popup, tidak boleh menumpuk satu sama lain, dan tidak boleh masuk jendela hook. Popup boleh menimpa insert karena ukurannya kecil.
- Ikon ini bukan emoji dan bukan ilustrasi bebas. Kalau tidak ada ikon yang cocok, jangan pasang popup.

Stiker memakai satu gaya per style: kartu krem di REF-02, kartu hitam dengan bayangan kuning di REF-03, kaca gelap di REF-01. Animasi masuk, mengapung halus, lalu pergi ditentukan engine.

## REF-02 (`ref02`): editorial serif + bukti

- `captions`: `[{from, to, text ≤48, emph?}]`, minimal 8 frame per frasa. Teks putih memakai serif (Instrument Serif), di bawah wajah. Kata `emph` tampil dalam sans tebal berwarna lime dengan pendar dan garis bawah yang tumbuh.
- `inserts` (berurutan, tidak boleh tumpang tindih):
  - `proof` (≥30 frame): 1–3 state `{title ≤40, subtitle?, image?}` di aperture putih penuh. Gambarnya berganti di bingkai yang sama, dan isinya bergeser masuk sekitar 110 px. `image` adalah PNG/JPG/WebP milik sendiri, dengan path relatif terhadap plan.
  - `chart` (24–90 frame): `values` 4–24 angka, opsional `label`. Candlestick gelap berlabel "contoh data". Ini ilustrasi, bukan data pasar.
  - `stat` (≥24): `value` (≤10) dan `label` di panel putih.
- `cta` opsional (≤28): teks italic tetap di bawah.

## REF-03 (`ref03`): caption tebal + kartu di atas pembicara

- `captions`: sama seperti REF-02, tetapi ditampilkan uppercase dalam sans tebal (Archivo Black) dengan outline hitam. Kata muncul satu per satu, dan kata `emph` berwarna kuning.
- `inserts`: kartu putih muncul dalam satu frame, lalu membesar 1,00→1,16× dari tengah-atas. Pembicara tetap terlihat.
  - `checklist` (≥36): `title`, `items` 1–4 (≤28). Centang hijau terbangun satu per satu.
  - `score` (≥36): `label`, `from_value`, `to_value`, `max` (default 10). Nilai dan slider bergerak.
  - `slide` (≥24): `title`, `subtitle?`, `image?`. Kartu hangat bergeser masuk di balik mask.
  - `stat` (≥30): `value`, `label`.
- `cta` opsional (≤28), misalnya `DM NOW`.

Ukuran teks dihitung dari metrik glyph font yang dibundel, jadi copy panjang mengecil atau di-wrap tanpa keluar frame. `test_ref_styles.py` menguji semua layer dengan copy maksimum (Latin lebar dan CJK) di Chromium.

Sebelum render, jalankan `kit.py check` atau biarkan `pipeline.py run` memanggilnya. Setelah render, tonton hasilnya. Pastikan frasa jatuh tepat pada kata yang diucapkan, insert tidak menutupi momen penting di wajah, dan audio tidak loncat. Verifikasi Studio dan full decode tidak menggantikan uji tonton dan uji dengar. Jangan publikasikan ZIP editable atau footage dan gambar yang tidak diizinkan.
