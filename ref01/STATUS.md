# Motion Cutaway — baseline standalone

- Scope: baseline standalone REF-01 After-only, sekarang dibundel di `ref01/` pada repo Starter dan dipanggil `pipeline.py` root. Source runtime dan contoh dipilih dari allowlist Motion Style Kit V1.1; tidak membawa footage atau aset Pinterest, media pengguna, riset internal, runtime terpasang, atau output.
- Kontrak plan: `style` wajib eksplisit; `ref01` harus punya blok scene eksplisit. Plan tidak lengkap ditolak oleh `check` dan `render`; tidak otomatis dialihkan ke `clean` atau scene speaker-only.
- Verifikasi Linux: 9 tes portable + 2 tes engine lulus. Fixture sintetis menghasilkan 3 beat, 3 keyword, 1 cue SFX; OpenMotion `verification.status=passed`, FFmpeg full decode lulus, ffprobe membaca 120 frame @30 fps (1080×1920, H.264/AAC), dan 12 entri ZIP editable lolos CRC. Smoke test memakai OpenMotion yang sudah terpasang pada commit yang dipin; bukan clean install atau QC editorial.
- Artefak runtime: `kit.py`, `engine/`, `examples/clip-ref01.json`, `README.md`. Contoh dan tes tidak memakai layanan produk atau data pelanggan.
- Belum dikerjakan: review HP dan uji dengar pada sumber berizin; rancang kontrak job dan staging. Tidak ada ID produksi, integrasi worker utama, push Docker, atau deployment yang diizinkan dari scope ini.
- Demo di root README memakai source sintetis 4 detik; teks plan masih contoh. Belum ada QC visual/audio pada footage berizin dan belum ada klaim clearance media.
