#!/usr/bin/env python3
"""Per-frame subject matte for REF-01 occlusion text (text passes behind the speaker).

Confidence mask from MediaPipe selfie segmentation, cleaned into the single largest
foreground component that reaches the bottom of the frame. Bright or reflective
backgrounds — glass, glossy boards, mirrors — are often read as foreground, so the raw
mask can cover most of the picture; the cleanup is what keeps the silhouette usable.
The cleaned mask becomes the alpha channel of the portrait video, encoded as
VP9+alpha which Chrome composites natively as a video layer.

Frames stream decode -> segment -> encode, so peak RAM stays flat (~0.4 GB) whatever
the clip length; buffering a whole clip cost roughly 5 GB per 34 s of portrait video.
"""
import subprocess as sp
import tempfile

import numpy as np

W, H = 608, 1080          # working resolution; alpha is upscaled on encode
FPS = 30
THRESH = 0.45
MIN_AREA = 0.01           # ignore slivers smaller than 1% of frame
FRAME_BYTES = H * W * 3


def _clean(mask):
    """Keep only the subject: biggest component that reaches the bottom edge."""
    import cv2  # deferred: only needed when a matte is actually built
    b = (mask > THRESH).astype(np.uint8)
    b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, 8)
    best = None
    for k in range(1, n):
        _, y, _, h, area = st[k]
        if y + h < H - 6 or area < H * W * MIN_AREA:
            continue
        if best is None or area > st[best, 4]:
            best = k
    if best is None:
        # Segmentation found no usable subject: fail open (fully transparent) so the
        # words stay readable. An opaque fallback would hide the whole line instead.
        return np.zeros((H, W), np.uint8)
    return ((lab == best) * 255).astype(np.uint8)


def pack_rgba(frame_bgr, alpha):
    """Interleave the RGBA bytes the VP9 encoder expects from a BGR frame + alpha.

    ffmpeg hands us bgr24. Writing those bytes under `-pix_fmt rgba` swaps the red
    and blue planes, which renders warm skin tones blue; convert here, once.
    """
    return np.dstack([frame_bgr[:, :, ::-1], alpha]).tobytes()


def _read_frame(stream, size=FRAME_BYTES):
    """Read exactly one raw frame; None at clean EOF, RuntimeError on a short read."""
    buf = bytearray(size)
    view = memoryview(buf)
    got = 0
    while got < size:
        n = stream.readinto(view[got:])
        if not n:
            break
        got += n
    if got == 0:
        return None
    if got != size:
        raise RuntimeError(f'decoder stopped mid-frame ({got}/{size} bytes)')
    return np.frombuffer(buf, dtype=np.uint8).reshape(H, W, 3)


def _tail(handle, limit=800):
    handle.seek(0)
    return handle.read()[-limit:].decode('utf-8', 'replace')


def build_subject_alpha(src, dest, model_path=None, log=print):
    """Write a VP9+alpha copy of `src` where only the speaker is opaque."""
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision

    seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
        base_options=mpp.BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.IMAGE,
        output_confidence_masks=True))

    # stderr goes to temp files: a full pipe would block ffmpeg and deadlock the stream.
    dec_log, enc_log = tempfile.TemporaryFile(), tempfile.TemporaryFile()
    dec = sp.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(src),
                    '-vf', f'scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                   stdout=sp.PIPE, stderr=dec_log, bufsize=0)
    enc = sp.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-xerror',
                    '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                    '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-auto-alt-ref', '0',
                    '-b:v', '6M', '-row-mt', '1', '-metadata:s:v:0', 'alpha_mode=1', str(dest)],
                   stdin=sp.PIPE, stderr=enc_log)

    sink, feed = enc.stdin, dec.stdout
    if sink is None or feed is None:
        raise RuntimeError('failed to open decoder/encoder pipes')

    frames = covered = 0
    try:
        while True:
            frame = _read_frame(feed)
            if frame is None:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            m = seg.segment(img).confidence_masks[0].numpy_view()
            if m.ndim == 3:
                m = m[:, :, 0]
            alpha = _clean(m)
            covered += int((alpha > 0).sum())
            sink.write(pack_rgba(frame, alpha))
            frames += 1
            if frames % 120 == 0:
                log(f'matte: {frames} frames…')
    except BrokenPipeError:
        raise RuntimeError('alpha encoder exited early: ' + _tail(enc_log))
    finally:
        feed.close()
        dec_rc = dec.wait()
        try:
            sink.close()
        except BrokenPipeError:
            pass
        enc_rc = enc.wait()

    if dec_rc != 0:
        raise RuntimeError(f'decode failed (ffmpeg {dec_rc}): ' + _tail(dec_log))
    if not frames:
        raise RuntimeError('no frames decoded from ' + str(src))
    if enc_rc != 0:
        raise RuntimeError('alpha encode failed: ' + _tail(enc_log))
    log(f'matte: {frames} frames, mean coverage {100 * covered / (frames * H * W):.1f}%')

    probe = sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                    '-show_entries', 'stream=codec_name,pix_fmt', '-of', 'default=nw=1', str(dest)],
                   capture_output=True, text=True)
    log('alpha encode: ' + probe.stdout.replace('\n', ' ').strip())
    return dest


if __name__ == '__main__':
    import sys
    build_subject_alpha(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
