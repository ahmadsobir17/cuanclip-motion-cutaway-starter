# Aturan plan per style

Tiga style motion memakai kontrak plan yang sama bentuknya, tetapi aturan isinya berbeda. Mulai dari halaman ini.

| style | kesan | dokumen | contoh |
|---|---|---|---|
| REF-01 | tipografi per beat di atas footage, cutaway `chat`/`paper` | [AGENTS.md](AGENTS.md) (pintu masuk), [PLAN-rules.md](PLAN-rules.md), [MATTE.md](MATTE.md), [SFX.md](SFX.md), framing di [BOARD-FOCUS.md](BOARD-FOCUS.md) | `examples/clip-ref01.json`, `examples/clip-ref01-hook.json` |
| REF-02 | editorial serif + panel bukti | [STYLE-ref02.md](STYLE-ref02.md) | `examples/clip-ref02.json` |
| REF-03 | caption tebal + kartu di atas pembicara | [STYLE-ref03.md](STYLE-ref03.md) | `examples/clip-ref03.json` |
| semua | hook pembuka dan ikon popup | [LAYERS.md](LAYERS.md) | tersebar di ketiga contoh |
| semua | **standar premium**: kepadatan, waktu per kata, crop multi-speaker, SFX | [PREMIUM.md](PREMIUM.md) | `examples/clip-ref03-premium.json` |

Untuk klip produksi, penuhi [PREMIUM.md](PREMIUM.md). Contoh lain hanya kontrak minimal.

Hook dan `pops` sengaja tidak diulang di tiap file style: aturannya satu, di [LAYERS.md](LAYERS.md).

Plan berisi keputusan per klip: **apa** yang muncul dan **kapan**. Engine (`engine/motion_layers.py`) menentukan **bagaimana** tampilannya dan geraknya. Tidak ada HTML, CSS, atau script di plan.
