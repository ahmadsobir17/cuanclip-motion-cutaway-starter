# REF-02: editorial serif + bukti

Kesan: tenang, seperti halaman majalah. Caption memakai serif, insert memakai panel putih untuk membuktikan apa yang diucapkan.

Contoh plan: [`examples/clip-ref02.json`](examples/clip-ref02.json). Aturan hook dan popup ada di [LAYERS.md](LAYERS.md). Indeks style ada di [PANEL-STYLES.md](PANEL-STYLES.md).

## yang wajib ada

`captions` dan `inserts` wajib. `cta`, `hook`, dan `pops` opsional.

## captions

`[{from, to, text ≤48, emph?}]`, minimal 8 frame per frasa. Teks putih memakai serif (Instrument Serif), di bawah wajah. Kata `emph` tampil dalam sans tebal berwarna lime dengan pendar dan garis bawah yang tumbuh.

## inserts

Berurutan, tidak boleh tumpang tindih.

- `proof` (≥30 frame): 1–3 state `{title ≤40, subtitle?, image?}` di aperture putih penuh. Gambarnya berganti di bingkai yang sama, dan isinya bergeser masuk sekitar 110 px. `image` adalah PNG/JPG/WebP milik sendiri, dengan path relatif terhadap plan.
- `chart` (24–90 frame): `values` 4–24 angka, opsional `label`. Candlestick gelap berlabel "contoh data". Ini ilustrasi, bukan data pasar.
- `stat` (≥24): `value` (≤10) dan `label` di panel putih.

## cta

Opsional (≤28): teks italic tetap di bawah.

## yang mudah salah

- `proof` menutup layar penuh. Kalau butuh screenshot asli, isi `image`; jangan biarkan panel kosong berisi judul saja.
- Caption ada di `top: 1470px`. Insert yang turun ke area itu akan bertabrakan, jadi cek frame saat keduanya menyala bersamaan.
- Jangan menaruh dua insert berdempet tanpa jeda; beri minimal 6 frame kosong supaya perpindahan panel terlihat disengaja.
