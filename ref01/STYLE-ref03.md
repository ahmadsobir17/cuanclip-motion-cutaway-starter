# REF-03: caption tebal + kartu di atas pembicara

Kesan: lantang dan cepat. Kata muncul satu per satu, dan kartu putih membesar di atas pembicara tanpa menutupinya.

Contoh plan: [`examples/clip-ref03.json`](examples/clip-ref03.json). Aturan hook dan popup ada di [LAYERS.md](LAYERS.md). Indeks style ada di [PANEL-STYLES.md](PANEL-STYLES.md).

## yang wajib ada

`captions` dan `inserts` wajib. `cta`, `hook`, dan `pops` opsional.

## captions

Sama seperti REF-02, tetapi ditampilkan uppercase dalam sans tebal (Archivo Black) dengan outline hitam. Kata muncul satu per satu, dan kata `emph` berwarna kuning.

## inserts

Kartu putih muncul dalam satu frame, lalu membesar 1,00→1,16× dari tengah-atas. Pembicara tetap terlihat.

- `checklist` (≥36 frame): `title`, `items` 1–4 (≤28). Centang hijau terbangun satu per satu.
- `score` (≥36): `label`, `from_value`, `to_value`, `max` (default 10). Nilai dan slider bergerak.
- `slide` (≥24): `title`, `subtitle?`, `image?`. Kartu hangat bergeser masuk di balik mask.
- `stat` (≥30): `value`, `label`.

## cta

Opsional (≤28), misalnya `DM NOW`.

## yang mudah salah

- Kartu tumbuh dari tengah-atas. Kalau kartunya tinggi, ujung bawahnya bisa menyentuh dagu pembicara; pendekkan `items` atau pakai `stat` ketimbang `checklist` untuk kalimat pendek.
- Caption sudah uppercase dan tebal, jadi label popup jangan mengulang kata yang sama. Kalau caption menekankan "clipping", popup-nya beri label lain seperti "campaign".
- `slide` adalah satu-satunya insert yang membawa gambar. Jangan pakai `slide` hanya untuk judul; pakai `stat` atau `checklist` supaya tidak terasa seperti kartu judul yang menggantung.
