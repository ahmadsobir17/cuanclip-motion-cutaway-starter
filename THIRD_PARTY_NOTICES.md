# Aset dan dependensi pihak ketiga

Catatan ini tidak mengubah izin penggunaan kode CuanClip. Aset dan dependensi di bawah tunduk pada ketentuan sumber masing-masing. Daftar ini menjelaskan aset yang dibundel dan runtime opsional, bukan inventaris seluruh dependensi transitif.

| Komponen | Status | Sumber ketentuan |
| --- | --- | --- |
| Kenney SFX, snapshot dibatasi pada 696 aset | Dibundel di `ref01/engine/soundcn-bank/` | [Atribusi CC0](ref01/engine/soundcn-bank/ATTRIBUTION.md) dan [katalog per aset](ref01/engine/soundcn-bank/catalog.json) |
| Font Anton | Dibundel | [SIL Open Font License](ref01/engine/fonts/OFL.txt) |
| Font Instrument Serif (Regular, Italic) | Dibundel | [SIL Open Font License](ref01/engine/fonts/OFL-InstrumentSerif.txt) |
| Font Archivo Black | Dibundel | [SIL Open Font License](ref01/engine/fonts/OFL-ArchivoBlack.txt) |
| Font Inter (variable) | Dibundel | [SIL Open Font License](ref01/engine/fonts/OFL-Inter.txt) |
| Ikon Lucide (`ref01/engine/icons.json`) | Dibundel | [ISC License](ref01/engine/LICENSE.lucide.txt) |
| MediaPipe Selfie Segmenter | Model float16 dibundel untuk matte opsional | [Apache License 2.0](ref01/engine/LICENSE.selfie-segmenter.txt); [sumber model dan checksum](ref01/DEPENDENCIES.md#sumber-upstream). Tidak digunakan oleh Basic. |
| OpenMotion dan GSAP | Bukan bagian dari demo Basic; OpenMotion dipasang terpisah untuk REF-01 | [Dependensi REF-01](ref01/DEPENDENCIES.md). Periksa ketentuan upstream sebelum membagikan ZIP editable yang dapat membawa runtime GSAP. |
| Demo Basic dan REF-01 | Fixture sintetis di `demo/` | [Detail demo Basic](demo/README.md), [plan contoh REF-01](ref01/examples/clip-ref01.json) |

Pemrosesan video dengan Starter tidak memberikan izin untuk menggunakan, mengolah, atau memublikasikan footage milik pihak lain.
