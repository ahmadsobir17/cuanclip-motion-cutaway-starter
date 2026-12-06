# Layer bersama: hook dan ikon popup

Halaman ini berlaku untuk ketiga style. Aturan khusus tiap style ada di file terpisah: [REF-02](STYLE-ref02.md), [REF-03](STYLE-ref03.md), dan [REF-01](AGENTS.md). Indeksnya di [PANEL-STYLES.md](PANEL-STYLES.md).

Plan berisi keputusan per klip: **apa** yang muncul dan **kapan**. Engine (`engine/motion_layers.py`) menentukan **bagaimana** tampilannya dan geraknya. Jadi isi tiap klip berbeda, tetapi gayanya tetap konsisten. Tidak ada HTML, CSS, atau script di plan.

## Cara mengisi plan

1. Transkrip klip dan baca isinya. Waktu memakai frame **output** 30 fps sesudah `cuts`, akhir eksklusif.
2. Pilih satu **hook** untuk 0,5 detik pertama. Hook harus menarik dari isi ucapan, bukan kalimat generik.
3. Pecah ucapan jadi **frasa pendek** (`captions`, 2–5 kata). Muat saat frasa itu diucapkan, dan beri `emph` pada satu kata kunci kalau memang ada.
4. Tambahkan **insert** saat pembicara menyebut sesuatu yang bisa ditunjukkan, misalnya contoh, angka, grafik, atau langkah. Jangan pasang insert kalau ucapan tidak menyebut apa pun yang bisa diperlihatkan.
5. Tambahkan **pops** pada kata benda atau istilah yang diucapkan dan punya ikonnya. Satu popup per ide, bukan per kata.

## Hook (`hook`)

`{"template": ..., "from": 0, "to": 24–90}`. Hook wajib mulai paling lambat frame 15. Caption, insert, `type` REF-01, dan `pops` tidak boleh berada di jendela hook.

| template | field | kapan dipakai |
|---|---|---|
| `glow-word` | `key` (≤14), opsional `setup` (≤24), `tail` (≤28) | satu kata inti yang berpendar, misalnya "bikin **trading** lebih mudah" |
| `stack` | `lines` 2–3 baris (≤18), `highlight` | klaim tegas yang dibangun per baris, dengan satu baris diberi marker |
| `question` | `text` (≤44), opsional `emph` | pertanyaan yang mengusik penonton |
| `number` | `value` (`90%`, `3x`, `12jt`), `label` (≤40) | ada angka nyata di ucapan; angkanya dihitung naik |

Hook harus bisa dipertanggungjawabkan. Jangan menulis angka atau klaim yang tidak diucapkan atau tidak terbukti.

## Ikon popup (`pops`)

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

## Tipografi dan verifikasi

Ukuran teks dihitung dari metrik glyph font yang dibundel, jadi copy panjang mengecil atau di-wrap tanpa keluar frame. `test_ref_styles.py` menguji semua layer dengan copy maksimum (Latin lebar dan CJK) di Chromium.

Sebelum render, jalankan `kit.py check` atau biarkan `pipeline.py run` memanggilnya. Setelah render, tonton hasilnya. Pastikan frasa jatuh tepat pada kata yang diucapkan, insert tidak menutupi momen penting di wajah, dan audio tidak loncat. Verifikasi Studio dan full decode tidak menggantikan uji tonton dan uji dengar. Jangan publikasikan ZIP editable atau footage dan gambar yang tidak diizinkan.
