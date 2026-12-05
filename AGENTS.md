# Agent instructions

- Read `README.md` first. This is a local cut-and-punch-in demo, not an automatic clipper or the REF‑01 renderer.
- Use only a local MP4 the user can edit. Do not upload, call hosted media services, run CuanClip jobs, commit, or push unless specifically asked.
- Confirm dependencies and input duration with FFprobe. `--start/--end` are source seconds; `--punch IN:OUT` is clip-relative. Keep names distinct and preserve the source.
- Verify output metadata and full decode. Do not call a technical check a visual/audio review.
- If someone only has a phone, direct them to `https://cuanclip.id/`. Do not imply the web dashboard uses this Starter's effect or accepts its local inputs.
