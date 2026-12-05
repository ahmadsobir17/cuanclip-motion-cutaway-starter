import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CLI = Path(__file__).with_name("starter.py")


class StarterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.media = cls.root / "source with spaces.mp4"
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30:duration=4",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-c:v", "libx264", "-c:a", "aac", str(cls.media),
        ], check=True)

    def run_cli(self, output, *options):
        return subprocess.run([sys.executable, str(CLI), str(self.media), str(output), *options], capture_output=True, text=True)

    def test_render_has_exact_frame_count_audio_and_visible_punch_in(self):
        out = self.root / "output with spaces.mp4"
        run = self.run_cli(out, "--start", "0.5", "--end", "2.5", "--punch", "0.5:1.5")
        self.assertEqual(run.returncode, 0, run.stderr)
        cmd = ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(out)]
        video, audio = json.loads(subprocess.check_output(cmd))["streams"]
        self.assertEqual((video["width"], video["height"], video["r_frame_rate"], video["nb_read_frames"]), (720, 1280, "30/1", "60"))
        self.assertEqual((video["codec_name"], audio["codec_name"]), ("h264", "aac"))
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(out), "-f", "null", "-"], check=True)
        plain = self.root / "plain.mp4"
        run = self.run_cli(plain, "--start", "0.5", "--end", "2.5")
        self.assertEqual(run.returncode, 0, run.stderr)
        def accent(path):
            return subprocess.check_output([
                "ffmpeg", "-v", "error", "-ss", "0.9", "-i", str(path), "-frames:v", "1",
                "-vf", "crop=2:2:360:90,format=rgb24", "-f", "rawvideo", "-threads", "1", "-",
            ])
        self.assertNotEqual(accent(out), accent(plain))

    def test_rejects_clip_with_audio_but_no_video_frame(self):
        source = self.root / "source at 24fps.mp4"
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=4",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-c:v", "libx264", "-c:a", "aac", str(source),
        ], check=True)
        out = self.root / "audio only.mp4"
        run = subprocess.run([sys.executable, str(CLI), str(source), str(out), "--start", "3.965", "--end", "4"], capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0, run.stderr)
        self.assertIn("no video frame", run.stderr)
        self.assertFalse(out.exists())

    def test_rejects_punch_beyond_the_last_rendered_frame(self):
        out = self.root / "late punch.mp4"
        run = self.run_cli(out, "--start", "0", "--end", "1.04", "--punch", "1.03:1.039")
        self.assertNotEqual(run.returncode, 0, run.stderr)
        self.assertIn("punch", run.stderr)
        self.assertFalse(out.exists())

    def test_rejects_invalid_ranges_and_never_overwrites(self):
        out = self.root / "guard.mp4"
        for start, end, punch, error in [
            ("3", "4.5", "", "duration"), ("nan", "2", "", "start"),
            ("0", "1", "0.6:1.2", "punch"), ("2", "1", "", "end"),
        ]:
            with self.subTest(start=start, end=end, punch=punch):
                tail = ["--punch", punch] if punch else []
                run = self.run_cli(out, "--start", start, "--end", end, *tail)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(error, run.stderr)
                self.assertFalse(out.exists())
        out.write_bytes(b"keep me")
        run = self.run_cli(out, "--start", "0", "--end", "1")
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(out.read_bytes(), b"keep me")


if __name__ == "__main__":
    unittest.main()
