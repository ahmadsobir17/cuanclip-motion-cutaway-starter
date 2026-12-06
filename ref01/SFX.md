# REF-01: SFX

Agen atau model memilih momen, beat, kata kunci, dan cue dari [`engine/soundcn-bank/catalog.json`](engine/soundcn-bank/catalog.json); engine menetapkan animasi dan easing. Repo tidak memanggil API model.

- Taruh SFX aksen di frame kemunculan kata, bukan di frame acak.
- Cue yang berjarak <5 frame satu sama lain ditolak validator sebagai tumpang tindih, jadi pilih satu cue per kata.
- Pakai hanya cue yang ada di katalog, dengan `id` persis seperti tertulis di sana.

Sebelum render, `kit.py check` memvalidasi cue terhadap batas timeline dan katalog. Setelah render, tinjau sinkron dialog dan SFX; nilai `gain_db` dan pemilihan sampel yang terbukti terdengar dijelaskan di skill `ref01-sfx-mixing`.

Aturan plan lainnya ada di [PLAN-rules.md](PLAN-rules.md). Indeksnya di [PANEL-STYLES.md](PANEL-STYLES.md).
