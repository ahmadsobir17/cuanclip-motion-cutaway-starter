# REF-01: teks di belakang pembicara (`mode: "under"`)

Berlaku saat plan memakai `mode: "under"` bersama `occlude: true`, yaitu teks yang tampil di belakang badan pembicara.

- Jangan menebak `y`. Ukur visibilitas kata terhadap `subject-alpha.webm` (lihat README) dan pilih `y` dengan worst-case ≥55%.
- Matte yang melebar ke tepi frame berarti model salah membaca latar, bukan threshold yang kurang. Menaikkan ambang praktis tidak mengubah cakupan: 41,2% vs 40,5% pada ambang 0,45 vs 0,65.
- Periksa alpha sebelum render penuh. Render 1.014 frame butuh sekitar 13 menit, jadi kesalahan `y` atau matte yang baru ketahuan setelah render penuh itu mahal.

Aturan plan lainnya ada di [PLAN-rules.md](PLAN-rules.md). Indeksnya di [PANEL-STYLES.md](PANEL-STYLES.md).
