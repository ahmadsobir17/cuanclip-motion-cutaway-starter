#!/usr/bin/env python3
"""Local CuanClip workflow: timestamped transcript and approved-plan After-only MP4."""
import argparse
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import sys
import wave

FPS, WIDTH, HEIGHT = 30, 1080, 1920
MOTIONS = {'anchored-card-growth', 'bookended-insert'}
STILLS = {'.png', '.jpg', '.jpeg', '.webp', '.ppm'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, allowed, label):
    require(isinstance(obj, dict), f'{label}: expected object')
    require(not (obj.keys() - allowed), f'{label}: unknown field(s) {sorted(obj.keys()-allowed)}')


def local_path(base, value):
    require(isinstance(value, str) and value, 'a local file path is required')
    path = (base / value).resolve(strict=True)
    require(path.is_file(), f'not a file: {path}')
    return path


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def probe(path, *, count=False):
    flags = ['-count_frames'] if count else []
    raw = sp.check_output(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file', *flags, '-show_streams', '-show_format',
                           '-of', 'json', str(path)])
    return json.loads(raw)


def ffmpeg(args, cwd=None):
    sp.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-n', *map(str, args)],
           cwd=cwd, check=True)


def stamp(path):
    st = path.stat()
    return {'bytes': st.st_size, 'mtime_ns': st.st_mtime_ns}


def transcribe(source, dest, language, model):
    import numpy as np
    from faster_whisper import WhisperModel
    require(not dest.exists() and not dest.is_symlink(), f'output already exists: {dest}')
    before = stamp(source)
    # Force offline even when a caller supplies the name of a missing model.
    os.environ['HF_HUB_OFFLINE'] = '1'
    recognizer = WhisperModel(model, device='cpu', compute_type='int8', cpu_threads=4,
                              local_files_only=True)
    with tempfile.TemporaryDirectory(dir=os.getenv('TMPDIR')) as temp:
        wav = Path(temp)/'audio.wav'
        ffmpeg(['-i', source, '-map', '0:a:0', '-ac', 1, '-ar', 16000, '-c:a', 'pcm_s16le', wav])
        with wave.open(str(wav)) as stream:
            pcm = np.frombuffer(stream.readframes(stream.getnframes()), dtype='<i2').astype(np.float32)/32768
        segments, info = recognizer.transcribe(pcm, language=language, word_timestamps=True, vad_filter=True)
        rows = []
        for seg in segments:
            rows.append(dict(start_ms=round(1000*seg.start), end_ms=round(1000*seg.end),
                             text=seg.text.strip(), words=[dict(start_ms=round(1000*w.start),
                             end_ms=round(1000*w.end), text=w.word.strip()) for w in seg.words
                             if w.end > w.start and w.word.strip()]))
    require(rows, 'no speech transcript produced; review the audio')
    require(stamp(source) == before, 'source changed during transcription')
    with dest.open('x', encoding='utf-8') as stream:
        json.dump(dict(schema=1, source=str(source), fingerprint=before, language=info.language,
                       engine='faster-whisper-local', segments=rows), stream, ensure_ascii=False, indent=2)
    print(f'{len(rows)} segments ({info.language}); {dest}')


def plan_for(path, *, allow_empty_transcript=False):
    p = read_json(path)
    fields(p, {'schema','source','transcript','cuts','images','hook','cta'}, 'plan')
    require(p.get('schema') == 1, 'plan: schema must be 1')
    source = local_path(path.parent, p.get('source'))
    transcript = local_path(path.parent, p.get('transcript'))
    tr = read_json(transcript)
    require(tr.get('schema') == 1 and local_path(transcript.parent, tr.get('source')) == source,
            'transcript must identify the exact source video')
    before = stamp(source)
    require(tr.get('fingerprint', before) == before, 'source no longer matches transcript fingerprint')
    require(isinstance(tr.get('segments'), list) and (allow_empty_transcript or bool(tr['segments'])), 'transcript has no segments')
    info = probe(source)
    av = [next((s for s in info['streams'] if s['codec_type']==kind), None) for kind in ('video','audio')]
    require(all(av) and not av[0].get('disposition',{}).get('attached_pic'), 'source needs real video and audio')
    starts = [float(s.get('start_time',0)) for s in av]
    require(abs(starts[0]-starts[1]) <= 1/FPS, 'unusual audio/video start offset; normalize and re-transcribe first')
    limit = int(FPS*min(float(s.get('duration') or info['format']['duration']) for s in av))
    cuts = p.get('cuts')
    require(isinstance(cuts,list) and 1 <= len(cuts) <= 12, 'specify 1–12 ordered source cuts')
    total = 0
    prev = 0
    for cut in cuts:
        fields(cut, {'in_frame','out_frame','crop_x'}, 'cut')
        a,b,x = cut.get('in_frame'),cut.get('out_frame'),cut.get('crop_x',0.5)
        require(type(a) is int and type(b) is int and prev <= a < b <= limit,
                f'cuts must be ordered and non-overlapping inside source [0,{limit}]')
        require(type(x) in (int, float) and 0 <= x <= 1, 'crop_x must be 0..1')
        total += b-a
        prev = b
    require(total <= 180*FPS, 'clip length limit is 180 seconds')
    images = p.get('images', [])
    require(isinstance(images,list) and len(images) <= 12, 'specify at most 12 images')
    prev = 0
    for image in images:
        fields(image, {'start_frame','end_frame','path','rights','motion'}, 'image')
        a,b = image.get('start_frame'),image.get('end_frame')
        require(type(a) is int and type(b) is int and prev <= a < b <= total,
                'image ranges must be ordered and inside output with no overlap')
        require(image.get('rights') in {'owned','licensed','synthetic'}, 'image rights not cleared')
        image['file'] = local_path(path.parent,image.get('path'))
        require(image['file'].suffix.lower() in STILLS, 'send static PNG, JPEG, WebP, or PPM')
        require(image.get('motion') in MOTIONS, 'unknown image motion preset')
        prev = b
    hook, cta = p.get('hook',''), p.get('cta',False)
    require(isinstance(hook,str) and len(hook) <= 64 and '\n' not in hook,'hook must be one short line')
    require(type(cta) is bool and (not cta or total >= 2*FPS), 'CTA requires at least 2 seconds')
    return source,before,cuts,images,tr['segments'],hook,cta,total


def caption_rows(cuts, segments):
    offset = 0
    for cut in cuts:
        a,b = cut['in_frame']/FPS,cut['out_frame']/FPS
        for seg in segments:
            # Keep only intact phrases/words. Never spread a sentence uniformly across words.
            words = [w for w in seg.get('words',[]) if a <= w['start_ms']/1000 < w['end_ms']/1000 <= b+0.000001]
            groups = []
            for word in words:
                if (not groups or len(groups[-1])>=5 or word['end_ms']-groups[-1][0]['start_ms']>2200
                    or word['start_ms']-groups[-1][-1]['end_ms']>450):
                    groups.append([])
                groups[-1].append(word)
            phrases = [(g[0]['start_ms'], g[-1]['end_ms'], ' '.join(w['text'] for w in g)) for g in groups]
            if not seg.get('words'):
                phrases = [(seg['start_ms'],seg['end_ms'],seg['text'])]
            for start,end,text in phrases:
                if a <= start/1000 < end/1000 <= b+0.000001:
                    yield offset+start/1000-a,offset+end/1000-a,text
        offset += b-a


def ass_time(seconds):
    minutes, fraction = divmod(max(0,round(seconds*100)),6000)
    hours, minutes = divmod(minutes,60)
    sec, centi = divmod(fraction,100)
    return f'{hours}:{minutes:02}:{sec:02}.{centi:02}'


def write_ass(path, cuts, segments, hook, cta, duration):
    header = '''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,DejaVu Sans,60,&H00FFFFFF,&H00FFFFFF,&H00150F0A,&H00000000,-1,0,0,0,100,100,0,0,1,4,1,2,112,150,368,1
Style: Hook,DejaVu Sans,68,&H00FFFFFF,&H00FFFFFF,&H00322A17,&H00000000,-1,0,0,0,100,100,0,0,1,5,1,8,112,150,192,1
Style: CTA,DejaVu Sans,48,&H00DDFBA1,&H00DDFBA1,&H00302A20,&H00000000,-1,0,0,0,100,100,0,0,3,12,0,2,112,150,218,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
'''
    rows = []
    def cue(a,b,style,text):
        text = ' '.join(text.split()).replace('\\','／').replace('{','(').replace('}',')')
        if text and ass_time(a) != ass_time(b):
            rows.append(f'Dialogue: 0,{ass_time(a)},{ass_time(b)},{style},,0,0,0,,{text}\n')
    prev = 0
    for a,b,text in sorted(caption_rows(cuts,segments)):
        a = max(a,prev)
        if b > a:
            cue(a,b,'Caption',text)
            prev = b
    if hook:
        cue(0,min(2,duration),'Hook',hook)
    if cta:
        cue(duration-2,duration,'CTA','cuanclip.id')
    path.write_text(header+''.join(rows),encoding='utf-8')


def render(plan, dest, *, allow_empty_transcript=False):
    require(dest.suffix.lower()=='.mp4','output must be .mp4')
    require(not dest.exists() and not dest.is_symlink(),f'output already exists: {dest}')
    source,before,cuts,images,segments,hook,cta,total = plan_for(plan, allow_empty_transcript=allow_empty_transcript)
    args = ['-filter_complex_threads',2]
    graph, concat = [], []
    for i, cut in enumerate(cuts):
        start = cut['in_frame']/FPS
        n = cut['out_frame']-cut['in_frame']
        x = cut.get('crop_x',0.5)
        args += ['-threads',2,'-ss',f'{start:.9f}','-t',f'{n/FPS+0.12:.9f}','-i',source]
        graph += [f'[{i}:v:0]fps=30:start_time=0,scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:force_divisible_by=2,'
                  f'crop={WIDTH}:{HEIGHT}:(in_w-out_w)*{x}:(in_h-out_h)/2,setsar=1,format=yuv420p,'
                  f'tpad=stop_mode=clone:stop_duration=0.1,trim=end_frame={n},setpts=N/(30*TB)[v{i}]',
                  f'[{i}:a:0]aresample=48000:async=1:first_pts=0,apad,atrim=end_sample={n*1600},asetpts=N/SR/TB[a{i}]']
        concat += [f'[v{i}][a{i}]']
    # Concat emits rounded microsecond PTS. Regrid picture ranges to exact 30 fps.
    graph += [''.join(concat)+f'concat=n={len(cuts)}:v=1:a=1[joined][audio]',
              '[joined]settb=1/30,setpts=N[base]']
    # Partition the picture track into exclusive ranges. Concatenate stills
    # rather than framesync overlays, which can drop interior or terminal frames.
    gaps = []
    cursor = 0
    for image in images:
        if cursor < image['start_frame']:
            gaps.append((cursor,image['start_frame']))
        cursor = image['end_frame']
    if cursor < total:
        gaps.append((cursor,total))
    pieces = [(image['start_frame'],f'[still{i}]') for i,image in enumerate(images)]
    if len(gaps)>1:
        graph += [f'[base]split={len(gaps)}'+''.join(f'[source{i}]' for i in range(len(gaps)))]
    elif not gaps:
        graph += ['[base]nullsink']
    for i,(start,end) in enumerate(gaps):
        source_tag = 'base' if len(gaps)==1 else f'source{i}'
        graph += [f'[{source_tag}]trim=start_frame={start}:end_frame={end},setpts=N[gap{i}]']
        pieces.append((start,f'[gap{i}]'))
    for i, image in enumerate(images):
        args += ['-i',image['file']]
        n = image['end_frame']-image['start_frame']
        # Ease-out to 1.14x over ~30 frames; audio follows the original cuts.
        z = '1' if image['motion']=='bookended-insert' else f'1+0.14*(1-pow(1-min(on/{max(1,min(n-1,29))}\\,1)\\,3))'
        y = '0' if image['motion']=='anchored-card-growth' else 'ih/2-ih/zoom/2'
        graph += [f'[{len(cuts)+i}:v:0]trim=end_frame=1,scale=2160:3840:force_original_aspect_ratio=decrease:force_divisible_by=2,'
                  f'pad=2160:3840:(ow-iw)/2:(oh-ih)/2:color=0x101827,setsar=1,'
                  f'zoompan=z={z}:x=iw/2-iw/zoom/2:y={y}:d={n}:s={WIDTH}x{HEIGHT}:fps=30,'
                  f'format=yuv420p,settb=1/30,setpts=N[still{i}]']
    graph += [''.join(tag for _,tag in sorted(pieces))+f'concat=n={len(pieces)}:v=1:a=0,settb=1/30,setpts=N[picture]']
    with tempfile.TemporaryDirectory(prefix='.after-',dir=dest.parent) as temp:
        tmp = Path(temp)
        if segments or hook or cta:
            write_ass(tmp/'caption.ass',cuts,segments,hook,cta,total/FPS)
            graph += ['[picture]ass=caption.ass[vout]']
        else:
            graph += ['[picture]null[vout]']
        staged = tmp/'verified.mp4'
        ffmpeg([*args,'-filter_complex',';'.join(graph),'-map','[vout]','-map','[audio]',
                '-c:v','libx264','-preset','veryfast','-crf',19,'-threads',4,'-pix_fmt','yuv420p',
                '-c:a','aac','-b:a','160k','-map_metadata',-1,'-movflags','+faststart',staged],cwd=tmp)
        streams = probe(staged,count=True)['streams']
        require(len(streams)==2, 'unexpected output streams')
        v,a = streams
        require((v['width'],v['height'],v['r_frame_rate'],int(v['nb_read_frames'])) ==
                (WIDTH,HEIGHT,'30/1',total), 'output canvas or exact frame count failed')
        require(a['codec_type']=='audio' and abs(float(a['duration'])-total/FPS) <= 1/FPS,
                'output audio duration mismatch')
        ffmpeg(['-i',staged,'-map','0:v:0','-map','0:a:0','-f','null','-'])
        require(stamp(source)==before,'source changed during render')
        os.link(staged,dest)  # Atomic publication to the local filename; never overwrite.
    print(f'After-only: {total} frames at {FPS} fps, {len(cuts)} cut(s), {len(images)} image insert(s); full decode OK: {dest}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='mode',required=True)
    tr = sub.add_parser('transcribe',help='offline ASR with an already-cached faster-whisper model')
    tr.add_argument('source',type=Path)
    tr.add_argument('output',type=Path)
    tr.add_argument('--language',default=None,help='e.g. id; default: auto-detect')
    tr.add_argument('--model',default='small',help='cached size or local model directory')
    re = sub.add_parser('render',help='render approved plan as one local After-only MP4')
    re.add_argument('plan',type=Path)
    re.add_argument('output',type=Path)
    args = cli.parse_args()
    try:
        if args.mode=='render':
            render(args.plan.resolve(strict=True),args.output.absolute())
        else:
            transcribe(args.source.resolve(strict=True),args.output.absolute(),args.language,args.model)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, ImportError, RuntimeError, sp.CalledProcessError) as exc:
        cli.exit(1,f'Error: {exc}\n')


if __name__=='__main__':
    main()
