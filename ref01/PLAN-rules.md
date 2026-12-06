# REF-01: aturan plan

Berlaku untuk `style: "ref01"`. Untuk `ref02` dan `ref03` lihat [STYLE-ref02.md](STYLE-ref02.md) dan [STYLE-ref03.md](STYLE-ref03.md); untuk hook dan popup semua style lihat [LAYERS.md](LAYERS.md). Indeks di [PANEL-STYLES.md](PANEL-STYLES.md).

## Menulis plan

- Tulis `style` secara eksplisit. Untuk lini motion, pakai `style: "ref01"`, dan tulis blok `ref01.picture` serta `ref01.type` meski transcript tersedia.
- Gunakan footage bersih. Jangan mewarisi ASS/karaoke, title, progress bar, CTA, speed-up, framing jadi, atau SFX preset Dynamic Podcast.
- Jangan fallback ke `clean` atau preset lain bila REF-01 gagal; laporkan tahap yang gagal.
- Gunakan [`examples/clip-ref01.json`](examples/clip-ref01.json) sebagai kontrak, lalu ganti teks simulasinya.

## Waktu dan framing

- Semua nilai waktu memakai frame @30 fps dengan akhir eksklusif.
- `cuts` memakai waktu **sumber**. `ref01.picture`, `ref01.type`, dan `sfx.frame` memakai waktu **output** setelah concat.
- `crop_x` adalah framing manual per cut: 0 kiri, 1 kanan.
- Untuk mengarahkan framing ke papan atau objek saat aksi, ikuti [BOARD-FOCUS.md](BOARD-FOCUS.md). Pecah `cuts[]` tanpa mengubah urutan frame sumber; jangan geser waktu hook, dialog, beat, atau SFX cuma untuk reframing.

## Picture dan type

- `speaker` adalah default editorial. Pilih `chat` saat membahas percakapan, atau `paper` untuk bukti tertulis.
- `picture` menutup timeline tanpa gap. Cutaway minimal 24 frame.
- `type` tidak boleh melintasi batas picture. Kata yang diaksen harus diambil dari ucapan dan punya hold minimal 12 frame setelah `hit`.
- `captions: false` tidak mematikan `type` eksplisit. `captions: true` memerlukan transcript.
- Hindari efek di tiap kata; pakai satu fokus visual per beat.
- **Jangan isi tiap detik dengan kata.** Kalau hanya satu kata tampil sesaat sambil berganti-ganti, hasilnya terasa lemah walau tipografinya besar. Penuhi layar lebih dulu (tumpuk dengan `dy` ke atas) supaya tiap kata baru menambah massa, bukan menggantikan yang lama.

## Menyamakan kata dengan suara

Selaraskan `at` kata dengan onset suara, bukan tebakan rata: ukur RMS per frame audio hasil (`ffmpeg -vn` + baca sampel 1.600/frame @48k) dan cari lompatan tajam. Pada klip uji, onset jatuh di frame 14, 34, 41, 48, 74 — menggeser kata 3–4 frame saja sudah terasa lepas dari ucapan.

Untuk teks yang berada di belakang pembicara, lihat [MATTE.md](MATTE.md). Untuk cue suara, lihat [SFX.md](SFX.md).
