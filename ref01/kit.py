#!/usr/bin/env python3
"""Portable, local-first clip workflow. The coding agent supplies editorial decisions."""
import argparse
from importlib.util import find_spec
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / 'engine'
sys.path.insert(0, str(ENGINE))
from after_clip import fields, ffmpeg, plan_for, probe, read_json, render, require, stamp, transcribe


def save(path, data):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write('\n')


def classify(value):
    if '://' not in value:
        return 'local', Path(value).expanduser().resolve(strict=True)
    url = urlsplit(value)
    require(url.scheme == 'https' and not url.username and not url.password and url.port is None,
            'Only ordinary HTTPS YouTube or Google Drive file links are accepted')
    host, path, query = url.hostname, url.path, parse_qs(url.query)
    if host in {'youtube.com','www.youtube.com','m.youtube.com','youtu.be'}:
        if host == 'youtu.be':
            vid = path.removeprefix('/')
        elif path == '/watch':
            vid = (query.get('v') or [''])[0]
        else:
            match = re.fullmatch(r'/(?:shorts|live)/([^/]+)/?', path)
            vid = match[1] if match else ''
        require(re.fullmatch(r'[A-Za-z0-9_-]{11}', vid), 'Expected a single YouTube video, not a playlist')
        return 'youtube', f'https://www.youtube.com/watch?v={vid}'
    if host == 'drive.google.com':
        match = re.fullmatch(r'/file/d/([A-Za-z0-9_-]+)/?(?:view|preview)?/?', path)
        did = match[1] if match else ((query.get('id') or [''])[0] if path in {'/open','/uc'} else '')
        require(re.fullmatch(r'[A-Za-z0-9_-]{8,}', did), 'Expected a public Google Drive file, not a folder')
        # Preserve legitimate shared-link resource keys; never store the original URL in the job.
        key = (query.get('resourcekey') or [''])[0]
        require(not key or re.fullmatch(r'[A-Za-z0-9_-]+', key), 'Invalid Drive resource key')
        return 'drive', f'https://drive.google.com/file/d/{did}/view' + (f'?resourcekey={key}' if key else '')
    raise ValueError('Unsupported URL: provide a local MP4, YouTube video, or public Google Drive file')


def media_info(path):
    require(path.is_file(), 'Expected a local video file')
    data = probe(path)
    require({'mp4','matroska','webm'} & set(data['format']['format_name'].split(',')),
            'Expected an MP4/MOV, MKV or WebM media file, not a playlist or an HTML page')
    video = next((s for s in data['streams'] if s['codec_type']=='video'), None)
    audio = next((s for s in data['streams'] if s['codec_type']=='audio'), None)
    require(video and not video.get('disposition', {}).get('attached_pic') and audio,
            'Expected video with an audio stream; a thumbnail, HTML download or silent file is not accepted')
    require(float(data['format'].get('duration', 0))>0, 'Input must be a finished seekable recording')
    return {'duration_s':float(data['format']['duration']), 'width':video['width'], 'height':video['height']}


def download(kind, url, dest):
    if kind == 'youtube':
        require(find_spec('yt_dlp'), 'Install YouTube deps with setup.py --youtube')
        path = str(Path(sys.executable).parent)+os.pathsep+os.environ.get('PATH','')
        runtimes = [f'{name}:{p}' for name in ('deno','node') if (p:=shutil.which(name,path=path))]
        require(runtimes, 'YouTube requires Deno or a compatible Node runtime; see DEPENDENCIES.md')
        js = [arg for runtime in runtimes for arg in ('--js-runtimes',runtime)]
        cmd = [sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--match-filter','!is_live',
               '--socket-timeout','30','--retries','3','--no-progress','--no-js-runtimes',*js,
               '-f','bv[height<=1080]+ba/b[height<=1080]/b','--merge-output-format','mp4','--remux-video','mp4',
               '-o',str(dest.with_suffix('.%(ext)s')),'--',url]
        sp.run(cmd, check=True)
    else:
        require(find_spec('gdown'), 'Install Google Drive deps with setup.py --drive')
        import gdown
        from gdown.exceptions import DownloadError
        from requests.exceptions import RequestException
        try:
            downloaded=gdown.download(url=url, output=str(dest), use_cookies=False, timeout=30, retries=2)
        except (DownloadError,RequestException) as err:
            raise ValueError('Drive download failed (access/limit/network); supply accessible file link or local MP4') from err
        require(downloaded and dest.is_file(),
                'Drive download failed; supply an accessible file link or local MP4')


def intake(value, job, allowed):
    kind, source = classify(value)
    require(not os.path.lexists(job), f'Job already exists: {job}')
    require(kind=='local' or allowed, 'Confirm you are allowed to download this source (--allow-download)')
    job.parent.mkdir(parents=True, exist_ok=True)
    # Validate before moving a downloaded file into the job; original local MP4 stays put.
    with tempfile.TemporaryDirectory(prefix='.intake-', dir=job.parent) as temp:
        staged = Path(temp)
        if kind=='local':
            info = media_info(source)
            record = dict(kind=kind, path=str(source), fingerprint=stamp(source), media=info)
        else:
            target = staged/'source.mp4'
            download(kind, source, target)
            info = media_info(target)
            record = dict(kind=kind, path=target.name, fingerprint=stamp(target), media=info)
        save(staged/'source.json',record)
        staged.rename(job)
    print(job/'source.json')


def job_source(job):
    record = read_json(job/'source.json')
    source = (job / record['path']).resolve(strict=True)
    require(stamp(source)==record['fingerprint'], 'Input changed since intake; start a new job')
    return source, record


def normalized(job):
    """Rebase sources with non-standard track start times before transcribe and cuts."""
    source, record = job_source(job)
    data = probe(source)
    v,a = [next(s for s in data['streams'] if s['codec_type']==k) for k in ('video','audio')]
    starts = [float(s.get('start_time', '0')) for s in (v,a)]
    if max(map(abs,starts)) <= 1/30 and abs(starts[0]-starts[1]) <= 1/30:
        return source
    target = job/'aligned.mp4'
    if target.exists():
        marker = read_json(job/'aligned.json')
        require(marker=={'parent':record['fingerprint'],'aligned':stamp(target)}, 'Aligned source changed; start a new job')
        return target
    with tempfile.TemporaryDirectory(prefix='.align-',dir=job) as tmp:
        stage = Path(tmp)/'aligned.mp4'
        ffmpeg(['-i',source,'-map','0:v:0','-map','0:a:0', '-vf','fps=30:start_time=0',
                '-af','aresample=48000:async=1:first_pts=0','-c:v','libx264','-preset','veryfast',
                '-pix_fmt','yuv420p','-c:a','aac','-map_metadata','-1',stage])
        media_info(stage)
        require(stamp(source)==record['fingerprint'], 'Input changed during alignment')
        os.link(stage,target)
    save(job/'aligned.json',{'parent':record['fingerprint'],'aligned':stamp(target)})
    return target


def render_job(job, recipe, out=None):
    source = normalized(job)
    plan = read_json(recipe)
    scenes = {'ref01','ref02','ref03'}
    fields(plan, {'schema','style','cuts','captions','images','hook','sfx'} | scenes, 'clip')
    require(type(plan.get('schema')) is int and plan['schema']==1,'clip schema must be 1')
    require('style' in plan, 'Explicit style required: clean, ref01, ref02 or ref03')
    style = plan['style']; captions = plan.get('captions',False)
    require(isinstance(style, str) and style in scenes | {'clean'}, 'Supported render styles: clean, ref01, ref02, ref03')
    require(type(captions) is bool, 'captions: expected true or false')

    require(style!='ref01' or 'ref01' in plan, 'Explicit REF-01 scene required: provide ref01.picture and ref01.type')
    require(style=='clean' or scenes & plan.keys()=={style}, f'Provide only the scene matching {style}')
    if style in ('ref02','ref03'):
        require(not captions and 'images' not in plan, f'{style}: write phrase captions in {style}.captions; transcript captions and clean images are not supported')
    require(not captions or (job/'transcript.json').is_file(), 'Run kit.py transcribe first when captions=true')
    require(style!='ref01' or not plan.get('images'), 'For REF-01 use its native picture/type blocks, not clean images')
    require(style=='clean' or 'hook' not in plan or type(plan['hook']) is dict, 'Motion styles take hook as an object: {"template": ..., "from": ..., "to": ...}')
    require(style!='clean' or type(plan.get('hook','')) is str, 'clean takes hook as plain text')
    require(style!='clean' or not ((scenes | {'sfx'}) & plan.keys()), 'Motion scene/SFX options require a motion style')
    if style in ('ref02','ref03'):
        # Insert images are the user's own files, resolved next to the plan like clean images.
        from motion_layers import image_paths  # pyright: ignore[reportMissingImports]
        for holder,key in image_paths(plan):
            if isinstance(holder[key],str):
                holder[key]=str((recipe.parent/holder[key]).resolve(strict=True))
    if out is not None:
        require(not os.path.lexists(out), f'Output already exists: {out}')
        require(out.suffix.lower()=='.mp4', 'Output must have extension .mp4')
        out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent if out else None,prefix='.clip-') as temp:
        tmp = Path(temp); transcript = job/'transcript.json'
        if not (captions and style=='clean'):
            transcript = tmp/'empty.json'
            save(transcript,dict(schema=1,source=str(source),fingerprint=stamp(source),segments=[]))
        images = []
        for im in plan.get('images',[]):
            fields(im,{'path','start_frame','end_frame','rights','motion'},'image')
            images.append(dict(im,path=str((recipe.parent/im['path']).resolve(strict=True))))
        base_plan = tmp/'render.json'
        clean_hook = plan.get('hook','') if style=='clean' else ''
        save(base_plan,dict(schema=1,source=str(source),transcript=str(transcript),cuts=plan['cuts'],images=images,hook=clean_hook))
        if out is None:
            summary={'status':'plan-valid','style':style,'fps':30,'frames':0}
            if style in scenes:
                from ref01 import prepare_ref01
                scene,cues=prepare_ref01(plan,base_plan,job)
                summary.update(frames=scene['frames'],beats=len(scene['picture']),keywords=len(scene['type']),sfx=len(cues))
                # New keys only when used, so existing REF-01 tooling sees the same summary.
                summary.update({k:v for k,v in (('captions',len(scene.get('captions') or [])),
                                                 ('inserts',len(scene.get('inserts') or [])),
                                                 ('pops',len(scene.get('pops') or [])),
                                                 ('hook',(scene.get('hook') or {}).get('template'))) if v})
            else:
                summary['frames']=plan_for(base_plan,allow_empty_transcript=not captions)[-1]
            print(json.dumps(summary))
        elif style=='clean':
            render(base_plan,out,allow_empty_transcript=not captions)
        else:
            from ref01 import render_ref01
            render_ref01(plan,base_plan,job,tmp,out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest='cmd',required=True)
    a = s.add_parser('intake'); a.add_argument('input'); a.add_argument('job',type=Path); a.add_argument('--allow-download',action='store_true')
    a = s.add_parser('transcribe'); a.add_argument('job',type=Path); a.add_argument('--language'); a.add_argument('--model',default='small')
    a = s.add_parser('check', help='Validate plan without OpenMotion or rendering'); a.add_argument('job',type=Path); a.add_argument('plan',type=Path)
    a = s.add_parser('render'); a.add_argument('job',type=Path); a.add_argument('plan',type=Path); a.add_argument('output',type=Path)
    args = p.parse_args(); job = args.job.absolute()
    try:
        if args.cmd=='intake': intake(args.input,job,args.allow_download)
        elif args.cmd=='transcribe':
            require(find_spec('faster_whisper'), 'Run setup.py --asr before transcribing')
            transcribe(normalized(job),job/'transcript.json',args.language,args.model)
        elif args.cmd=='check': render_job(job,args.plan.absolute())
        else: render_job(job,args.plan.absolute(),args.output.absolute())
    except (ValueError,OSError,KeyError,TypeError,AttributeError,RuntimeError,ImportError,sp.CalledProcessError) as e:
        p.exit(1, f'Error: {e}\n')

if __name__=='__main__': main()
