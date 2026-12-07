from pathlib import Path
import subprocess
import tempfile
import unittest
from importlib.util import find_spec
from unittest.mock import patch

needs_cv2 = unittest.skipUnless(find_spec('cv2'), 'requires opencv-python-headless (requirements/lite.txt)')


def _black_clip(source: Path, frames: int) -> None:
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-f", "lavfi",
        "-i", "color=black:size=1280x1280:rate=30", "-frames:v", str(frames),
        "-an", "-c:v", "libx264", "-threads", "1", str(source),
    ], check=True)


class CropFilterTest(unittest.TestCase):
    def test_rejects_invalid_dimensions_or_origins(self):
        from tracking import crop_filter

        for xs, width, height in [([], 720, 1280), ([-2], 720, 1280), ([3], 720, 1280), ([2], 0, 1280)]:
            with self.subTest(xs=xs, width=width, height=height):
                with self.assertRaisesRegex(ValueError, "positive|origins"):
                    crop_filter(xs, width, height)

    def test_render_follows_an_even_moving_target_on_every_frame(self):
        from tracking import crop_filter

        # A full 60-second Starter clip with no coalescible x runs. Use two
        # rows to keep the test tiny, and an off-center competing bright pixel.
        xs = [2 * ((frame * 13) % 47) for frame in range(1800)]
        source = bytearray()
        for x in xs:
            row = bytearray(128)
            row[124] = 128
            row[x + 16] = 255
            source.extend(row * 2)
        crop = crop_filter(xs, 32, 2)
        self.assertLess(len(crop), 64_000)
        rendered = subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-f", "rawvideo",
            "-pixel_format", "gray", "-video_size", "128x2", "-framerate", "30",
            "-i", "pipe:0", "-vf", crop, "-f", "rawvideo", "-threads", "1", "pipe:1",
        ], input=source, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
        expected_row = bytes(16) + b"\xff" + bytes(15)
        self.assertEqual(rendered, expected_row * (2 * len(xs)))


class FaceTrackingTest(unittest.TestCase):
    @needs_cv2
    def test_real_detector_rejects_a_faceless_clip(self):
        from tracking import track

        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "no face.mp4"
            _black_clip(source, 7)
            with self.assertRaisesRegex(ValueError, "no frontal face.*one clearly visible"):
                track(source, 1280, 1280, 7, 720, 1280)

    @needs_cv2
    def test_rejects_a_truncated_normalized_clip(self):
        from tracking import track

        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "truncated.mp4"
            _black_clip(source, 3)
            with self.assertRaisesRegex(ValueError, "ended early.*re-normalize"):
                track(source, 1280, 1280, 6, 720, 1280)

    def test_rejects_two_faces_in_the_same_sample(self):
        from tracking import track

        a, b = (400, 100, 80, 80), (800, 100, 80, 80)
        samples = [(0, [a]), (6, [a, b]), (12, [a])]
        with patch("tracking._sample_faces", return_value=iter(samples)):
            with self.assertRaisesRegex(ValueError, "multiple faces.*only one speaker"):
                track(Path("normalized.mp4"), 1280, 1280, 13, 720, 1280)

    def test_rejects_materially_incomplete_coverage(self):
        from tracking import track

        box = (600, 100, 80, 80)
        samples_by_case = {
            "late start": set(range(18, 61, 6)),
            "early end": set(range(0, 43, 6)),
            "internal gap": set(range(0, 61, 6)) - {24, 30},
            "sparse across clip": {0, 6, 18, 30, 42, 54, 60},
        }
        for case, hits in samples_by_case.items():
            with self.subTest(case=case):
                samples = [(n, [box] if n in hits else []) for n in range(0, 61, 6)]
                with patch("tracking._sample_faces", return_value=iter(samples)):
                    with self.assertRaisesRegex(ValueError, "incomplete.*trim"):
                        track(Path("normalized.mp4"), 1280, 1280, 61, 720, 1280)

    def test_bridges_one_missed_detection_in_an_otherwise_continuous_track(self):
        from tracking import track

        samples = [(n, [] if n == 6 else [(480 + 2 * n, 100, 80, 80)])
                   for n in (0, 6, 12, 18)]
        with patch("tracking._sample_faces", return_value=iter(samples)):
            xs = track(Path("normalized.mp4"), 1280, 1280, 19, 720, 1280)
        self.assertEqual(xs, list(range(160, 198, 2)))

    def test_smooths_a_detection_wobble_without_shifting_the_shot(self):
        from tracking import track

        baseline = (600, 100, 80, 80)
        wobble = (660, 100, 80, 80)
        samples = [(n, [wobble if n == 12 else baseline]) for n in range(0, 31, 6)]
        with patch("tracking._sample_faces", return_value=iter(samples)):
            xs = track(Path("normalized.mp4"), 1280, 1280, 31, 720, 1280)
        self.assertEqual((xs[0], xs[-1]), (280, 280))
        self.assertLess(max(xs), 328)
        self.assertLessEqual(max(abs(b - a) for a, b in zip(xs, xs[1:])), 8)

    def test_rejects_discontinuous_jumps_instead_of_switching_subjects(self):
        from tracking import track

        a, b = (140, 100, 80, 80), (1060, 100, 80, 80)
        samples = [(0, [a]), (6, [a]), (12, [b]), (18, [b])]
        with patch("tracking._sample_faces", return_value=iter(samples)):
            with self.assertRaisesRegex(ValueError, "face track jumps.*one continuous shot"):
                track(Path("normalized.mp4"), 1280, 1280, 19, 720, 1280)

    def test_follows_moving_boxes_with_even_bounded_origins(self):
        from tracking import track

        # Detector responses in normalized source pixels, not cropped pixels.
        samples = [(n, [(center - 40, 240, 80, 80)]) for n, center in [
            (0, 320), (6, 440), (12, 560), (18, 680), (24, 800), (30, 920),
            (36, 1040),
        ]]
        with patch("tracking._sample_faces", return_value=iter(samples)):
            xs = track(Path("normalized.mp4"), 1280, 1280, 37, 720, 1280)
        self.assertEqual(len(xs), 37)
        self.assertTrue(all(type(x) is int and x % 2 == 0 and 0 <= x <= 560 for x in xs))
        self.assertEqual([xs[i] for i in (0, 9, 15, 21, 36)], [0, 140, 260, 380, 560])
        self.assertEqual(xs, sorted(xs))


if __name__ == "__main__":
    unittest.main()
