import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


def word(start, end, text):
    return SimpleNamespace(start=start, end=end, word=text)


class CaptionsTest(unittest.TestCase):
    def create_subtitles(self, workdir, words, frames=60):
        # Keep the default test suite offline and independent of the optional ASR
        # packages. Only the recognizer boundary is replaced; ASS is written normally.
        try:
            import captions
        except ModuleNotFoundError as exc:
            if exc.name != "captions":
                raise
            self.fail("captions.transcribe is not implemented")
        with patch.object(captions, "_recognize_words", return_value=iter(words)):
            return captions.transcribe(workdir / "clip.mp4", workdir, None, "tiny", frames)

    def test_writes_utf8_ass_with_word_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            self.assertEqual(self.create_subtitles(workdir, [word(0.4, 1.0, " Halo, dunia!")]), 1)
            ass = (workdir / "captions.ass").read_text(encoding="utf-8")
            self.assertIn("PlayResX: 720\nPlayResY: 1280\n", ass)
            self.assertIn("Dialogue: 0,0:00:00.40,0:00:01.00,", ass)
            self.assertIn(",Halo, dunia!\n", ass)


    def test_timeline_clamps_to_clip_and_never_overlaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            words = [
                word(-0.4, -0.1, "before"), word(None, 0.2, "untimed"),
                word(-0.04, 0.2, " One"), word(0.8, 0.96, " Two"),
                word(0.94, 1.2, " three"), word(0.96, 0.95, "reversed"),
                word(0.99, float("inf"), "invalid"), word(1.1, 1.5, "after"),
            ]
            self.assertEqual(self.create_subtitles(workdir, words, frames=31), 2)
            events = dialogues(workdir)
            self.assertEqual([event[-1] for event in events], ["One", "Two three"])
            self.assertEqual([event[1:3] for event in events], [
                ["0:00:00.00", "0:00:00.20"], ["0:00:00.80", "0:00:01.03"],
            ])

    def test_groups_rapid_words_into_short_phrases(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            words = [word(i / 10, (i + 1) / 10, " " + text) for i, text in enumerate(
                "one two three four five six seven eight".split()
            )]
            self.assertEqual(self.create_subtitles(workdir, words), 2)
            events = dialogues(workdir)
            self.assertEqual([event[-1] for event in events], ["one two three four five", "six seven eight"])
            self.assertLessEqual(events[0][2], events[1][1])

    def test_out_of_order_word_cannot_move_subtitles_back_in_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            words = [word(0.6, 0.85, " first caption is long enough to split"),
                     word(1.3, 1.7, " second caption is long enough to split"),
                     word(0.72, 1.6, " backward timestamp must not reorder words")]
            self.assertEqual(self.create_subtitles(workdir, words), 2)
            first, second = dialogues(workdir)
            self.assertLessEqual(first[2], second[1])
            self.assertIn("second caption is long enough to split backward", second[-1])

    def test_no_usable_speech_raises_actionable_error_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            words = [word(0.4, 0.6, " \t\n\x00"), word(0.6, 0.8, "..."), word(3, 4, "test")]
            with self.assertRaisesRegex(ValueError, "No usable speech.*choose a clip with clear speech"):
                self.create_subtitles(workdir, words)
            self.assertFalse((workdir / "captions.ass").exists())

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is unavailable")
    def test_burn_in_changes_only_in_cue_and_renders_injection_like_text_as_literals(self):
        filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, check=True)
        if not any(line.split()[1:2] == ["ass"] for line in filters.stdout.splitlines()):
            self.skipTest("FFmpeg lacks the libass filter")
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            text = " X\\N{\\an8}\x00\u202e\r\nY"
            self.assertEqual(self.create_subtitles(workdir, [word(0.5, 1.5, text)]), 1)
            self.assertEqual([event[-1] for event in dialogues(workdir)], ["X\\\u2060N\\{\\\u2060an8\\} Y"])
            plain, burned, before, after = [self.frame(workdir, t, burn) for t, burn in
                                              [(1, False), (1, True), (0.25, True), (1.75, True)]]
            self.assertEqual(plain, before)
            self.assertEqual(plain, after)
            self.assertNotEqual(plain, burned)
            changed = [(i % 720, i // 720) for i, (a, b) in enumerate(zip(plain, burned)) if a != b]
            self.assertGreater(len(changed), 100)
            self.assertTrue(all(70 <= x < 650 and 850 <= y < 1050 for x, y in changed))

    def test_actual_decode_and_recognizer_configuration(self):
        import sys
        import captions

        class Array:
            def astype(self, dtype):
                self.dtype = dtype
                return self

            def __truediv__(self, divisor):
                self.divisor = divisor
                return self

        numpy = SimpleNamespace(float32="float32", frombuffer=lambda *a, **kw: Array())

        def recognizer(model, **options):
            self.assertEqual(model, "tiny")
            self.assertEqual(options, {"device": "cpu", "compute_type": "int8"})

            def transcribe(audio, **options):
                self.assertEqual((audio.dtype, audio.divisor), ("float32", 32768.0))
                self.assertEqual(options, {"language": "en", "word_timestamps": True, "vad_filter": True,
                                           "condition_on_previous_text": False})
                return iter([SimpleNamespace(words=[word(0.2, 0.8, " Hello")])]), None

            return SimpleNamespace(transcribe=transcribe)

        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {
            "numpy": numpy, "faster_whisper": SimpleNamespace(WhisperModel=recognizer),
        }):
            workdir = Path(tmp)
            source = workdir / "test audio.mp4"
            make_media(source, "sine=frequency=440:sample_rate=48000:duration=1")
            self.assertEqual(captions.transcribe(source, workdir, "en", "tiny", 30), 1)
            self.assertEqual([event[-1] for event in dialogues(workdir)], ["Hello"])

    @unittest.skipUnless(os.environ.get("CUANCLIP_TEST_WHISPER_MODEL"), "local model not configured")
    def test_offline_asr_captions_synthetic_speech(self):
        import captions

        model = Path(os.environ["CUANCLIP_TEST_WHISPER_MODEL"])
        self.assertTrue((model / "model.bin").is_file(), "set CUANCLIP_TEST_WHISPER_MODEL to a cached snapshot")
        self.assertTrue((model / "tokenizer.json").is_file(), "the local snapshot must include tokenizer.json")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"HF_HUB_OFFLINE": "1"}):
            workdir = Path(tmp)
            source = workdir / "synthetic speech.mp4"
            make_media(source, "flite=voice=slt:text=The quick brown fox jumps over the lazy dog,apad", duration=4)
            self.assertGreater(captions.transcribe(source, workdir, "en", str(model.resolve()), 120), 0)
            text = " ".join(event[-1].lower() for event in dialogues(workdir))
            self.assertIn("quick brown fox", text)
            self.assertIn("lazy dog", text)

    def frame(self, workdir, t, burn):
        return subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=720x1280:r=30",
            "-ss", str(t), "-vf", "ass=captions.ass,format=gray" if burn else "format=gray",
            "-frames:v", "1", "-threads:v", "1", "-f", "rawvideo", "-",
        ], cwd=workdir, check=True, capture_output=True).stdout


def make_media(path, audio, duration=1):
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=160x288:r=30",
        "-f", "lavfi", "-i", audio, "-t", str(duration), "-c:v", "libx264", "-c:a", "aac", str(path),
    ], check=True, capture_output=True)


def dialogues(workdir):
    return [line.split(",", 9) for line in (workdir / "captions.ass").read_text(encoding="utf-8").splitlines()
            if line.startswith("Dialogue: ")]


if __name__ == "__main__":
    unittest.main()
