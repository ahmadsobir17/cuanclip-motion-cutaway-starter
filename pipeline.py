"""One local entry point for the public CuanClip Starter pipelines."""
import argparse
import hashlib
from importlib.util import find_spec
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent
KIT = ROOT / 'ref01'
STYLES = {
    'basic': {'public': True, 'face_tracking': False, 'subtitles': False, 'punch': True},
    'lite': {'public': True, 'face_tracking': True, 'subtitles': True, 'punch': False},
    'ref01': {'public': True, 'face_tracking': False, 'subtitles': True, 'punch': False, 'scene_plan': True},
    'ref02': {'public': True, 'face_tracking': False, 'subtitles': False, 'punch': False, 'scene_plan': True},
    'ref03': {'public': True, 'face_tracking': False, 'subtitles': False, 'punch': False, 'scene_plan': True},
    'dynamic-podcast': {'public': False, 'face_tracking': True, 'subtitles': True, 'punch': False},
}


class PipelineError(ValueError):
    pass


def execute(stage, cmd, *, cwd=None, env=None, timeout=180):
    print(f'[{stage}]', file=sys.stderr, flush=True)
    try:
        proc = subprocess.run(cmd, cwd=cwd, env=env, text=True, errors='replace', capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise PipelineError(f'{stage}: timed out') from None
    if proc.returncode:
        if stage == 'Probe media':
            raise PipelineError('Probe media: input is not a readable MP4')
        if stage == 'YouTube download':
            if re.search(r'not a bot|sign in|HTTP Error 403', proc.stderr, re.I):
                raise PipelineError(f'{stage}: YouTube denied this environment; provide an authorized local MP4 instead')
            if re.search(r'javascript|challenge|no video formats', proc.stderr, re.I):
                raise PipelineError(f'{stage}: no usable format or JS solver; check the supported runtime or provide a local MP4')
        # Do not echo arbitrary subprocess output (e.g. URLs, media metadata or transcript text).
        if stage == 'Basic render':
            for line in proc.stderr.splitlines():
                if re.fullmatch(r'Error: (?:punch must .+|punch starts .+|the selected range .+)', line):
                    raise PipelineError(f'{stage}: {line[7:]}')
        raise PipelineError(f'{stage}: exited with code {proc.returncode}')
    return proc.stdout


def input_source(text, allow_download):
    if '://' not in text:
        p = Path(text).expanduser().resolve()
        if p.suffix.lower() != '.mp4' or not p.is_file():
            raise PipelineError('Input: provide an existing local MP4 or a single YouTube video URL')
        return p, None
    u = urlsplit(text)
    video_id = ''
    if u.scheme == 'https' and u.netloc == 'youtu.be':
        video_id = u.path.removeprefix('/')
    elif u.scheme == 'https' and u.netloc in ('youtube.com', 'www.youtube.com', 'm.youtube.com'):
        if u.path == '/watch':
            ids = parse_qs(u.query).get('v', [])
            video_id = ids[0] if len(ids) == 1 else ''
        elif u.path.startswith('/shorts/'):
            video_id = u.path.removeprefix('/shorts/')
    if not re.fullmatch(r'[a-zA-Z0-9_-]{11}', video_id):
        raise PipelineError('Input: only ordinary HTTPS links to a single YouTube video are accepted')
    if not allow_download:
        raise PipelineError('Input: --allow-download is required for a video you have permission to download')
    return None, f'https://www.youtube.com/watch?v={video_id}'


def runtime():
    for name, minimum in (('deno', (2, 3)), ('node', (22, 0))):
        path = shutil.which(name)
        if path:
            try:
                version = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=5, check=True).stdout
            except (subprocess.SubprocessError, OSError):
                continue
            m = re.match(r'(?:deno |v)(\d+)\.(\d+)\.', version)
            if m and tuple(map(int, m.groups())) >= minimum:
                return f'{name}:{path}'
    raise PipelineError('YouTube preflight: install a supported Deno or Node runtime (Deno 2.3+, Node 22+), or use a local MP4')


def prepare(profile_names, install):
    venv = ROOT / '.starter-venv'
    if not install or not profile_names or Path(sys.prefix).resolve() == venv.resolve():
        missing = []
        if 'lite' in profile_names:
            missing.extend(name for name in ('cv2', 'faster_whisper') if find_spec(name) is None)
        if 'youtube' in profile_names:
            # Discover using exactly the import isolation used for the downloader.
            check = ('from importlib.util import find_spec; import json,sys; '
                     'print(json.dumps([name for name in sys.argv[1:] if find_spec(name) is None]))')
            missing.extend(json.loads(execute('Check downloader dependencies',
                [sys.executable, '-I', '-c', check, 'yt_dlp', 'yt_dlp_ejs'], timeout=10)))
        if missing:
            raise PipelineError('Dependencies missing: ' + ', '.join(missing)
                                + '; use the Starter virtualenv or rerun with --install if authorized')
        return
    files = [ROOT / 'requirements' / f'{p}.txt' for p in profile_names]
    stamp = venv / ('.installed-' + hashlib.sha256(b'\n'.join(p.read_bytes() for p in files)).hexdigest())
    python = venv / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not python.is_file():
        execute('Create local virtualenv', [sys.executable, '-I', '-m', 'venv', '--without-pip', str(venv)], timeout=120)
    if not stamp.is_file():
        opts = [part for path in files for part in ('-r', str(path))]
        env = {key: value for key, value in os.environ.items() if not key.upper().startswith('PIP_')}
        env.update(PIP_CONFIG_FILE=os.devnull, PIP_REQUIRE_VIRTUALENV='1')
        # Bootstrap pip explicitly; venv's implicit bootstrap need not inherit -I.
        execute('Bootstrap local pip', [str(python), '-I', '-m', 'ensurepip'], env=env, timeout=120)
        execute('Install pinned profiles in .starter-venv', [str(python), '-I', '-m', 'pip', 'install',
                '--disable-pip-version-check', *opts], env=env, timeout=900)
        stamp.touch()
    # exec preserves CLI stdout/stderr and the error code; absolute script works from any cwd.
    os.execv(str(python), [str(python), '-E', '-s', '-B', str(Path(__file__).resolve()), *sys.argv[1:]])


def ref01_python():
    """Return the kit's own interpreter, creating its .venv on first use."""
    python = KIT / ('.venv/Scripts/python.exe' if os.name == 'nt' else '.venv/bin/python')
    return python


def ref01_prepare(install, reuse_studio):
    python = ref01_python()
    ready = python.is_file() and (KIT / '.runtime/studio.json').is_file()
    if ready:
        return python
    if not install:
        raise PipelineError('REF-01 dependencies missing: rerun with --install to build the bundled REF-01 kit '
                            'and its pinned OpenMotion export runtime (needs Node 22.22.2+/24.15+/26+ and Chrome)')
    cmd = [sys.executable, str(KIT / 'setup.py'), '--openmotion']
    if reuse_studio:
        cmd += ['--reuse-studio', str(Path(reuse_studio).expanduser().resolve())]
    execute('Set up REF-01 kit', cmd, timeout=1800)
    if not python.is_file() or not (KIT / '.runtime/studio.json').is_file():
        raise PipelineError('REF-01 setup did not produce its interpreter and Studio config; see the kit output')
    return python


def motion_render(source, mp4, tmp, plan, install, reuse_studio, style):
    """Run the bundled Studio kit: intake → check → render."""
    python = ref01_prepare(install, reuse_studio)
    job = tmp / 'job'
    execute(f'{style} intake', [str(python), '-E', '-s', '-B', str(KIT / 'kit.py'), 'intake', str(source), str(job)], timeout=180)
    execute(f'{style} check plan', [str(python), '-E', '-s', '-B', str(KIT / 'kit.py'), 'check', str(job), str(plan)], timeout=120)
    staged = mp4.with_name('motion-staged.mp4')
    execute(f'{style} render', [str(python), '-E', '-s', '-B', str(KIT / 'kit.py'), 'render', str(job), str(plan), str(staged)], timeout=1800)
    for suffix in ('.mp4', '.zip', '.studio.json'):
        artifact = staged.with_suffix(suffix)
        if not artifact.is_file():
            raise PipelineError(f'{style} render: expected artifact missing ({artifact.name})')
    qc = json.loads(staged.with_suffix('.studio.json').read_text(encoding='utf-8'))
    return staged, qc


def probe(source, *, count=False):
    options = ['-count_frames'] if count else []
    p = json.loads(execute('Probe media', ['ffprobe', '-v', 'error', '-protocol_whitelist', 'file',
        '-f', 'mov', *options, '-show_entries',
        'format=duration:stream=codec_type,codec_name,width,height,duration,avg_frame_rate,nb_read_frames:stream_disposition=attached_pic',
        '-of', 'json', str(source)]))
    video = next((s for s in p.get('streams', []) if s.get('codec_type') == 'video'
                  and not s.get('disposition', {}).get('attached_pic')), None)
    if not video:
        raise PipelineError('Probe media: no video stream')
    try:
        duration = float(video.get('duration', p.get('format', {}).get('duration', 'nan')))
    except (ValueError, TypeError):
        duration = math.nan
    if not math.isfinite(duration) or duration <= 0:
        raise PipelineError('Probe media: duration is unavailable')
    return video, duration, any(s.get('codec_type') == 'audio' for s in p['streams'])


def download(url, runtime_arg, directory):
    source = directory / 'source.mp4'
    execute('YouTube download', [sys.executable, '-I', '-m', 'yt_dlp', '--ignore-config', '--no-plugin-dirs',
        '--no-playlist', '--no-cache-dir', '--no-js-runtimes', '--js-runtimes', runtime_arg,
        '--socket-timeout', '20', '--retries', '2', '--fragment-retries', '2', '--max-filesize', '500M',
        '--match-filter', '!is_live & duration <= 1800', '-f', 'bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]',
        '--merge-output-format', 'mp4', '-o', str(source), '--', url], timeout=480)
    if not source.is_file():
        raise PipelineError('YouTube download: no MP4 produced (live video, duration/size cap, or a format unavailable); provide an authorized local MP4')
    return source


def preflight(args):
    if not STYLES[args.style]['public']:
        route = 'an authorized CuanClip pipeline; this is not a standalone public preset'
        raise PipelineError(f'Style {args.style} needs {route}. No substitute was rendered.')
    if args.punch and not STYLES[args.style]['punch']:
        raise PipelineError('--punch works only with basic; Lite uses face framing and subtitles')
    if (args.start is None) != (args.end is None):
        raise PipelineError('Cut: supply both --start and --end, or omit both')
    if args.start is not None and not (math.isfinite(args.start) and math.isfinite(args.end)
            and 0 <= args.start < args.end and 1/30 <= args.end-args.start <= 60):
        raise PipelineError('Cut: require a nonnegative range between one frame and 60 seconds')
    if STYLES[args.style].get('scene_plan'):
        # Motion takes its range from the plan's source-frame cuts, so a CLI range
        # that silently rebased the plan would change what the plan describes.
        if args.start is not None:
            raise PipelineError(f'{args.style}: set the range with frames in --plan cuts; --start/--end do not apply')
        if args.plan is None:
            raise PipelineError(f'{args.style}: --plan is required; it carries the explicit scene')
        plan = Path(os.path.abspath(Path(args.plan).expanduser()))
        if plan.suffix.lower() != '.json' or not plan.is_file():
            raise PipelineError(f'{args.style}: --plan must be an existing JSON plan file')
        with plan.open(encoding='utf-8') as f:
            text = f.read(262145)
        if len(text) > 262144:
            raise PipelineError('Scene plan is too large (maximum 262144 characters)')
        data = json.loads(text)
        if not isinstance(data, dict) or data.get('style') != args.style:
            raise PipelineError(f'plan style must be {args.style}')
        args.motion_plan = data
    elif args.plan is not None:
        raise PipelineError('--plan applies only to REF-01, REF-02 or REF-03')
    source, url = input_source(args.input, args.allow_download)
    destination = Path(os.path.abspath(Path(args.output).expanduser()))
    if destination.suffix.lower() != '.mp4':
        raise PipelineError('Output: a new .mp4 path is required')
    if destination.exists() or destination.is_symlink():
        raise PipelineError('Output already exists; choose a new name')
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        raise PipelineError('Preflight: FFmpeg and FFprobe must be available on PATH')
    if args.style == 'lite':
        filters = execute('Check FFmpeg filters', ['ffmpeg', '-hide_banner', '-filters'], timeout=10)
        if not re.search(r'\bass\s+V->V', filters):
            raise PipelineError('Preflight: FFmpeg with libass is required for Lite subtitles')
    if STYLES[args.style].get('scene_plan'):
        for name in ('kit.py', 'setup.py', 'engine/after_clip.py', 'engine/build_studio.py', 'engine/motion_layers.py'):
            if not (KIT / name).is_file():
                raise PipelineError(f'REF-01: the bundled kit is incomplete (missing {name}); re-clone the repo')
        for suffix in ('.zip', '.studio.json'):
            if os.path.lexists(destination.with_suffix(suffix)):
                raise PipelineError(f'Output already exists: {destination.with_suffix(suffix)} belongs to an earlier render')
    return source, url, destination


def lite_render(source, mp4, tmp, start, end, args, audio):
    if not audio:
        raise PipelineError('Lite subtitles: source has no audio; this style requires speech')
    # Scale the entire landscape frame before face detection. Portrait footage
    # has no horizontal room for the promised reframing, so do not fake it.
    scaled = tmp / 'scaled.mp4'
    ffmpeg = ['ffmpeg', '-nostdin', '-hide_banner', '-v', 'error', '-xerror', '-n']
    execute('Normalize clip', [*ffmpeg, '-ss', str(start), '-protocol_whitelist', 'file', '-f', 'mov',
        '-i', str(source), '-t', str(end - start), '-map', '0:V:0', '-map', '0:a:0',
        '-map_metadata', '-1', '-map_chapters', '-1',
        '-vf', 'scale=trunc(iw*sar/2)*2:ih,setsar=1,scale=-2:1280,fps=30',
        '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(scaled)])
    v, _, _ = probe(scaled, count=True)
    w, h, n = int(v['width']), int(v['height']), int(v.get('nb_read_frames', 0))
    if not (720 < w <= 4096 and h == 1280 and n > 0):
        raise PipelineError('Lite framing: source needs a landscape or square shot with room to reframe')
    try:
        import tracking
        print('[Track one face]', file=sys.stderr, flush=True)
        xs = tracking.track(scaled, w, h, n, 720, 1280)
        crop = tracking.crop_filter(xs, 720, 1280)
    except (ValueError, ImportError, RuntimeError) as e:
        raise PipelineError(f'Lite framing: {e}') from None
    try:
        import captions
        print('[Transcribe speech locally]', file=sys.stderr, flush=True)
        if not args.install:
            os.environ['HF_HUB_OFFLINE'] = '1'
        cues = captions.transcribe(scaled, tmp, args.language, args.model, n)
    except (ValueError, ImportError, RuntimeError, OSError) as e:
        raise PipelineError(f'Lite subtitles: {e}') from None
    if not cues or not (tmp / 'captions.ass').is_file():
        raise PipelineError('Lite subtitles: no usable captions were produced')
    execute('Render Lite', [*ffmpeg, '-i', str(scaled), '-map', '0:v:0', '-map', '0:a:0',
        '-vf', crop + ',ass=captions.ass,setsar=1', '-c:v', 'libx264', '-preset', 'veryfast',
        '-crf', '19', '-c:a', 'copy', '-movflags', '+faststart', str(mp4)], cwd=tmp)
    return cues, min(xs), max(xs), n


def run(args):
    source, url, destination = preflight(args)
    motion = STYLES[args.style].get('scene_plan', False)
    js = runtime() if url else None
    profiles = [x for x, enabled in (('lite', args.style == 'lite'), ('youtube', bool(url))) if enabled]
    if not motion or url:
        prepare(profiles, args.install)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.starter-', dir=destination.parent) as folder:
        tmp = Path(folder)
        if url and js:
            source = download(url, js, tmp)
        _, duration, audio = probe(source)
        if motion:
            # The plan owns the range; the kit validates it against this source.
            start, end = 0.0, duration
        else:
            start, end = (args.start, args.end) if args.start is not None else (0.0, min(30.0, duration))
            if end > duration + 0.001:
                raise PipelineError('Cut: end exceeds the probed source duration')
        mp4 = tmp / 'result.mp4'
        cues, low, high, expected, qc, frames_expected = 0, None, None, None, None, None
        if args.style == 'basic':
            opts = ['--punch', args.punch] if args.punch else []
            execute('Basic render', [sys.executable, '-E', '-s', '-B', str(ROOT / 'starter.py'), str(source), str(mp4),
                                     '--start', str(start), '--end', str(end), *opts])
        elif args.style == 'lite':
            cues, low, high, expected = lite_render(source, mp4, tmp, start, end, args, audio)
        else:
            plan = tmp / 'scene.json'
            plan.write_text(json.dumps(args.motion_plan), encoding='utf-8')
            mp4, qc = motion_render(source, mp4, tmp, plan, args.install, args.reuse_studio, args.style)
            frames_expected = round(qc['verification']['expected']['duration'] * 30)
            cuts = args.motion_plan['cuts']  # validated by the kit
            start, end = cuts[0]['in_frame'] / 30, cuts[-1]['out_frame'] / 30
        info, _, output_audio = probe(mp4, count=True)
        frames = int(info.get('nb_read_frames', 0))
        expected_canvas = (1080, 1920) if motion else (720, 1280)
        if (info.get('width'), info.get('height'), info.get('avg_frame_rate'), info.get('codec_name')) != (*expected_canvas, '30/1', 'h264') or not frames:
            raise PipelineError(f'Verify: expected nonempty {expected_canvas[0]}x{expected_canvas[1]} H.264 video at 30 fps')
        if expected is not None and (frames != expected or not output_audio):
            raise PipelineError('Verify: Lite output must preserve normalized frame count and audio')
        if qc is not None:
            if frames_expected is None or frames != frames_expected or qc['verification']['status'] != 'passed':
                raise PipelineError(f'Verify: {args.style} frame count or Studio verification did not pass')
        # Basic maps audio when available. A cut outside all audio packets
        # may legitimately produce video only even if the source has audio.
        execute('Full decode', ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', str(mp4),
            '-map', '0:v:0', '-map', '0:a:0?', '-f', 'null', '-'])
        os.link(mp4, destination)  # atomic no-clobber on the output filesystem
        if qc is not None:
            for suffix in ('.zip', '.studio.json'):
                source_artifact = mp4.with_suffix(suffix)
                if not source_artifact.is_file():
                    raise PipelineError(f'{args.style} render: expected artifact missing ({source_artifact.name})')
                os.link(source_artifact, destination.with_suffix(suffix))
    return {'style': args.style, 'path': str(destination), 'source_start': start, 'source_end': end,
            'clip_selection': 'scene-plan' if motion else ('explicit' if args.start is not None else 'first-window'),
            'frames': frames, 'audio': output_audio, 'full_decode': True,
            'subtitle_cues': cues if not motion else None,
            'face_tracking': args.style == 'lite', 'crop_x_range': [low, high] if low is not None else None,
            **({'editable_zip': str(destination.with_suffix('.zip')),
                'studio_report': str(destination.with_suffix('.studio.json')),
                'studio_verification': qc['verification']['status'],
                'source_cuts': args.motion_plan['cuts'],
                } if qc else {})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('styles', help='show style capabilities without installing anything')
    p = commands.add_parser('run', help='input → cut → requested style → verified MP4')
    p.add_argument('input', help='local MP4 or authorized YouTube URL')
    p.add_argument('output', help='new output MP4')
    p.add_argument('--style', required=True, choices=STYLES)
    p.add_argument('--start', type=float, help='source seconds; pair with --end')
    p.add_argument('--end', type=float, help='source seconds; pair with --start')
    p.add_argument('--punch', help='Basic only; start:end in clip-relative seconds')
    p.add_argument('--language', choices=('id', 'en'), help='Lite: optional speech language hint; default auto')
    p.add_argument('--model', choices=('tiny', 'base', 'small'), default='tiny', help='Lite ASR model')
    p.add_argument('--plan', help='Motion presets: explicit scene plan JSON')
    p.add_argument('--reuse-studio', help='Motion presets: reuse the pinned OpenMotion checkout during --install')
    p.add_argument('--allow-download', action='store_true', help='allow downloading the supplied YouTube video')
    p.add_argument('--install', action='store_true', help='allow local dependency and model downloads')
    args = parser.parse_args()
    try:
        result = STYLES if args.command == 'styles' else run(args)
    except (ValueError, OSError) as e:
        print(f'Error: {e}', file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
