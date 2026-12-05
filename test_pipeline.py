import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import pipeline

ROOT = Path(__file__).resolve().parent


class PipelineTest(unittest.TestCase):
    def run_cli(self, *args, cwd: Path | str = ROOT):
        return subprocess.run([sys.executable, '-B', str(ROOT / 'pipeline.py'), *map(str, args)],
                              cwd=cwd, text=True, capture_output=True, timeout=90)

    def test_styles_expose_capabilities_without_installing(self):
        result = self.run_cli('styles')
        self.assertEqual(result.returncode, 0, result.stderr)
        styles = json.loads(result.stdout)
        self.assertTrue(styles['lite']['face_tracking'])
        self.assertTrue(styles['lite']['subtitles'])
        self.assertFalse(styles['basic']['subtitles'])
        self.assertTrue(styles['ref01']['public'])
        self.assertTrue(styles['ref01']['scene_plan'])
        self.assertFalse(styles['dynamic-podcast']['public'])

    def test_youtube_requires_explicit_permission_before_setup(self):
        result = self.run_cli('run', 'https://youtu.be/dQw4w9WgXcQ', 'clip.mp4', '--style', 'lite', '--install')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--allow-download', result.stderr)

    def test_distinct_styles_never_silently_fall_back(self):
        result = self.run_cli('run', ROOT / 'demo/source.mp4', 'clip.mp4', '--style', 'dynamic-podcast')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('dynamic-podcast', result.stderr)

    def test_ref01_requires_a_plan_and_rejects_a_cli_range(self):
        result = self.run_cli('run', ROOT / 'demo/source.mp4', 'clip.mp4', '--style', 'ref01')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--plan is required', result.stderr)
        result = self.run_cli('run', ROOT / 'demo/source.mp4', 'clip.mp4', '--style', 'ref01',
                              '--plan', ROOT / 'ref01/examples/clip-ref01.json', '--start', '0', '--end', '4')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--start/--end do not apply', result.stderr)

    def test_ref01_rejects_a_plan_for_other_styles_and_missing_kit_parts(self):
        result = self.run_cli('run', ROOT / 'demo/source.mp4', 'clip.mp4', '--style', 'basic',
                              '--plan', ROOT / 'ref01/examples/clip-ref01.json')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--plan applies only to REF-01', result.stderr)
        with patch.object(pipeline, 'KIT', Path(tempfile.mkdtemp())):
            with self.assertRaisesRegex(pipeline.PipelineError, 'bundled kit is incomplete'):
                pipeline.preflight(type('A', (), {
                    'style': 'ref01', 'plan': ROOT / 'ref01/examples/clip-ref01.json', 'input': str(ROOT / 'demo/source.mp4'),
                    'output': tempfile.mkdtemp() + '/x.mp4', 'start': None, 'end': None, 'punch': None,
                    'allow_download': False})())

    def test_ref01_setup_is_refused_without_install(self):
        with patch.object(pipeline, 'ref01_python', return_value=Path(tempfile.mkdtemp()) / 'absent-python'):
            with self.assertRaisesRegex(pipeline.PipelineError, 'rerun with --install'):
                pipeline.ref01_prepare(False, None)

    def test_non_youtube_url_is_rejected_before_any_install(self):
        result = self.run_cli('run', 'https://example.invalid/watch?v=dQw4w9WgXcQ', 'clip.mp4',
                              '--style', 'lite', '--install', '--allow-download')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('single YouTube video', result.stderr)

    def test_dependency_setup_isolates_python_and_pip_configuration(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'requirements').mkdir()
            (root / 'requirements/lite.txt').write_text('faster-whisper==1.2.1\n')
            venv = root / '.starter-venv'
            venv.mkdir()
            with (patch.object(pipeline, 'ROOT', root), patch.object(pipeline, 'execute') as execute,
                  patch.object(pipeline.os, 'execv') as relaunch,
                  patch.dict(os.environ, {'PIP_TARGET': str(root / 'outside'), 'PIP_CONFIG_FILE': 'custom.ini'})):
                pipeline.prepare(['lite'], True)
            self.assertEqual(execute.call_count, 3)
            create, bootstrap, install = execute.call_args_list
            self.assertEqual(create.args[1][1:4], ['-I', '-m', 'venv'])
            self.assertIn('--without-pip', create.args[1])
            self.assertEqual(bootstrap.args[1][1:4], ['-I', '-m', 'ensurepip'])
            self.assertEqual(install.args[1][1:4], ['-I', '-m', 'pip'])
            env = install.kwargs['env']
            self.assertNotIn('PIP_TARGET', env)
            self.assertEqual(env['PIP_CONFIG_FILE'], os.devnull)
            self.assertEqual(env['PIP_REQUIRE_VIRTUALENV'], '1')
            self.assertIn('-E', relaunch.call_args.args[1])

    def test_downloader_preflight_uses_same_import_isolation_as_download(self):
        with patch.object(pipeline, 'execute', return_value='["yt_dlp", "yt_dlp_ejs"]') as execute:
            with self.assertRaisesRegex(pipeline.PipelineError, 'Dependencies missing: yt_dlp, yt_dlp_ejs'):
                pipeline.prepare(['youtube'], False)
        execute.assert_called_once()
        self.assertEqual(execute.call_args.args[1][1:3], ['-I', '-c'])

    def test_downloader_loads_its_module_with_isolated_python(self):
        with tempfile.TemporaryDirectory() as d, patch.object(pipeline, 'execute') as execute:
            directory = Path(d)
            (directory / 'source.mp4').touch()
            pipeline.download('https://www.youtube.com/watch?v=dQw4w9WgXcQ', 'node:/path/node', directory)
            self.assertEqual(execute.call_args.args[1][1:4], ['-I', '-m', 'yt_dlp'])

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg')
    def test_basic_accepts_a_cut_after_the_source_audio_ends(self):
        with tempfile.TemporaryDirectory() as d:
            source, out = (Path(d) / p for p in ('partial audio.mp4', 'silent.mp4'))
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i',
                            'color=c=gray:s=320x240:r=30:d=4', '-f', 'lavfi', '-i', 'sine=d=1',
                            '-c:v', 'libx264', '-c:a', 'aac', str(source)], check=True, capture_output=True)
            result = self.run_cli('run', source, out, '--style', 'basic', '--start', '2', '--end', '3')
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertFalse(report['audio'])
            self.assertTrue(report['full_decode'])
            self.assertTrue(out.is_file())

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg')
    def test_disguised_non_mp4_is_rejected_by_shared_probe(self):
        with tempfile.TemporaryDirectory() as d:
            source, out = (Path(d) / p for p in ('disguised.mp4', 'out.mp4'))
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(ROOT / 'demo/source.mp4'),
                            '-c', 'copy', '-f', 'matroska', str(source)], check=True, capture_output=True)
            result = self.run_cli('run', source, out, '--style', 'basic')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Probe media: input is not a readable MP4', result.stderr)
            self.assertFalse(out.exists())

    @unittest.skipUnless(os.environ.get('CUANCLIP_TEST_MOVING_SPEAKER'), 'moving speech fixture not configured')
    def test_lite_real_face_and_asr_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'Lite with spaces.mp4'
            result = self.run_cli('run', os.environ['CUANCLIP_TEST_MOVING_SPEAKER'], out,
                                  '--style', 'lite', '--language', 'en', '--model', 'tiny', cwd=d)
            self.assertEqual(result.returncode, 0, result.stderr)
            status = json.loads(result.stdout)
            self.assertEqual(status['style'], 'lite')
            self.assertGreater(status['subtitle_cues'], 0)
            self.assertLess(*status['crop_x_range'])
            self.assertTrue(status['audio'] and status['full_decode'])
            self.assertTrue(out.is_file())

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg')
    def test_basic_renders_from_another_cwd_without_installing_or_overwriting(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'output with spaces.mp4'
            args = ('run', ROOT / 'demo/source.mp4', out, '--style', 'basic', '--start', '.5', '--end', '2.5')
            result = self.run_cli(*args, cwd=d)
            self.assertEqual(result.returncode, 0, result.stderr)
            status = json.loads(result.stdout)
            self.assertEqual(status['style'], 'basic')
            self.assertEqual(status['frames'], 60)
            self.assertEqual(status['subtitle_cues'], 0)
            self.assertTrue(status['full_decode'])
            data = out.read_bytes()
            self.assertTrue(data)
            result = self.run_cli(*args, cwd=d)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('already exists', result.stderr)
            self.assertEqual(out.read_bytes(), data)
