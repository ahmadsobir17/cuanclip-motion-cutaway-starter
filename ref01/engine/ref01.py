"""Turn an arbitrary portable clip plan into a native REF-01 Studio project."""
import json
import math
import os
from pathlib import Path

from after_clip import ffmpeg, plan_for, probe, read_json, render, require
from sfx import resolve_cues
from ref01_motion import ICON_NAMES, MIN_ICON, MIN_KEY, MIN_PANEL

ROOT = Path(__file__).resolve().parent
BANK = ROOT/'soundcn-bank'


def validate_icon(icon, start, stop, left, right):
    require(type(icon) is dict and set(icon)=={'name','x','y','size'}, 'Invalid REF-01 icon fields')
    require(icon['name'] in ICON_NAMES, 'REF-01 icon name must be banknote or coins')
    x,y,size=(icon[k] for k in ('x','y','size'))
    if type(x) is not int or type(y) is not int or type(size) is not int:
        raise ValueError('REF-01 icon x, y and size must be integer pixels')
    require(64<=size<=144 and 80<=x<=1000-size and 235<=y<=1460-size,
            'REF-01 icon size or position outside bounds')
    require(left<=start and start+MIN_ICON<=stop<=right,
            f'REF-01 icon needs at least {MIN_ICON} in-range keyword frames')


def validate_scene(scene, frames):
    require(type(scene) is dict and {'picture','type'}<=set(scene)<= {'picture','type','pops'},
            'REF-01 requires picture and type arrays (optional pops)')
    picture, text = scene['picture'],scene['type']
    require(type(picture) is list and 1<=len(picture)<=80 and type(text) is list and len(text)<=240, 'Invalid REF-01 array lengths')
    cursor=0
    for b in picture:
        require(type(b) is dict and set(b)=={'from','to','mode'}, 'Invalid REF-01 picture fields')
        a,z=b['from'],b['to']
        require(type(a) is int and type(z) is int and a==cursor<z<=frames, 'Picture must cover timeline once, in order')
        require(b['mode'] in ('speaker','chat','paper'), 'Unsupported picture mode')
        require(b['mode']=='speaker' or z-a>=MIN_PANEL,
                f'REF-01 cutaway {a}..{z} needs {MIN_PANEL} frames or use speaker')
        cursor=z
    require(cursor==frames, 'Picture must end on the last cut frame')
    cursor=0
    for c in text:
        allowed={'from','to','hit','y','key','setup','mode','words','style','occlude','size','icon'}
        require(type(c) is dict and set(c)<=allowed and {'from','to','hit','y','key','setup'}<=set(c),
                'Invalid REF-01 type fields')
        a,h,z,y=(c[k] for k in ('from','hit','to','y'))
        if c.get('mode')=='under':
            require(all(type(v) is int for v in (a,h,z,y)) and cursor<=a<h<z<=frames and 200<=y<=1500,
                    'Invalid under-type range; y must be in 200..1500')
        else:
            require(all(type(v) is int for v in (a,h,z,y)) and cursor<=a<=h<z<=frames and 360<=y<=990,
                    'Invalid or overlapping typography; y must be in 360..990')
        require(any(b['from']<=a<z<=b['to'] for b in picture), 'Do not cross a picture boundary with a type block')
        require(z-h>=MIN_KEY,
                f'REF-01 keyword at {h} needs {MIN_KEY} frames before {z}; extend hold or replan')
        if c.get('mode')=='under':
            require('icon' not in c, 'For under type attach the icon to the individual word')
            words=c.get('words')
            if not (c.get('occlude') and isinstance(words,list) and 1<=len(words)<=16):
                raise ValueError('under-type needs occlude plus 1-16 word entries')
            for w in words:
                require(type(w) is dict and {'at','end','text','rot'}<=set(w)<= {'at','end','text','rot','x0','x1','pop','kick_at','dy','icon'},
                        'Invalid under word fields')
                wat,wend,wtext=w['at'],w['end'],w['text']
                if type(wat) is not int or type(wend) is not int or type(w['rot']) is not int:
                    raise ValueError('word at/end/rot must be int frames')
                for axis in ('x0','x1'):
                    if axis in w:
                        offset=w[axis]
                        require(type(offset) is int or (type(offset) is float and math.isfinite(offset)),
                                f'word {axis} must be a finite number in pixels')
                require(type(w.get('dy',0)) in (int,float) and -6<=w.get('dy',0)<=6,
                        'word dy must be a number in -6..6 em')
                require(0<=wat<wend and isinstance(wtext,str) and wtext.strip()
                        and len(wtext)<=24, 'Invalid under word text or range')
                if 'icon' in w:
                    validate_icon(w['icon'],wat,wend,a,z)
        elif 'icon' in c:
            validate_icon(c['icon'],h,z,a,z)
        require(all(isinstance(c[k],str) and '\n' not in c[k] and '\r' not in c[k] and len(c[k])<=lim
                    for k,lim in [('key',48),('setup',56)]) and c['key'].strip(), 'Invalid type text')
        cursor=z
    pops=scene.get('pops')
    if pops is not None:
        from motion_layers import validate_pops
        scene={**scene,'pops':validate_pops(pops,frames,[])}
    return {'fps':30,'frames':frames,**scene}


def prepare_ref01(plan, base, job):
    source,before,_,_,_,_,_,frames=plan_for(base,allow_empty_transcript=True)
    if plan.get('captions'):
        tr=read_json(job/'transcript.json')
        require(Path(tr['source']).resolve()==source and tr['fingerprint']==before,'Transcript does not match video')
    style=plan['style']
    from motion_layers import validate_hook, validate_motion_scene
    hook=validate_hook(plan['hook'],frames) if 'hook' in plan else None
    if style=='ref01':
        scene=validate_scene(plan[style],frames)
        if hook:
            require(not any(c['from']<hook['end'] and hook['frm']<c['to'] for c in scene['type']),
                    'REF-01 type blocks must start after the hook window')
        scene['hook']=hook
    else:
        scene=validate_motion_scene(style,plan[style],frames,hook)
    cues=plan.get('sfx',[])
    resolve_cues(cues,read_json(BANK/'catalog.json'),frames,30)
    return scene,cues


def render_ref01(plan, base, job, tmp, out):
    from build_studio import build
    from export_studio import export
    scene,cues=prepare_ref01(plan,base,job)
    frames=scene['frames']
    config=ROOT.parent/'.runtime/studio.json'
    require(config.is_file(),'Run setup.py --openmotion first')
    config=read_json(config)
    artifacts=(out.with_suffix('.zip'),out.with_suffix('.studio.json'))
    require(not any(os.path.lexists(p) for p in artifacts),'REF-01 output ZIP or QC file already exists')
    stage=tmp/'cut.mp4'; project=tmp/'project'; staged=tmp/'rendered.mp4'
    render(base,stage,allow_empty_transcript=True)
    occl=None
    if any(c.get('occlude') for c in scene['type']):
        occl=tmp/'subject-alpha.webm'
        # The kit venv ships no ML deps on purpose; segmentation runs in the
        # interpreter that has mediapipe (system python3 here).
        import os as _os, subprocess as _sp
        py=_os.environ.get('REF01_MATTE_PYTHON') or '/usr/bin/python3'
        model=_os.environ.get('REF01_MATTE_MODEL') or str(ROOT/'selfie_segmenter.tflite')
        _sp.run([py,'-B',str(ROOT/'subject_matte.py'),str(stage),str(occl),model],
                check=True, cwd=str(ROOT))
    build(stage,scene,cues,BANK,project,Path(config['home']),occl)
    export(project,staged,config,frames)
    # Publish only after Studio verification and local probe/decode checks pass.
    v,a=probe(staged,count=True)['streams']
    require((v['codec_name'],v['width'],v['height'],v['r_frame_rate'],int(v['nb_read_frames']))==('h264',1080,1920,'30/1',frames),'Unexpected REF-01 video dimensions/frames')
    require(a['codec_name']=='aac' and abs(float(a['duration'])-frames/30)<=1/30, 'Unexpected REF-01 audio duration')
    ffmpeg(['-i',staged,'-map','0:v:0','-map','0:a:0','-f','null','-'])
    for dest in artifacts:
        os.link(staged.with_suffix(dest.suffix if dest.name.endswith('.zip') else '.studio.json'),dest)
    os.link(staged,out)
    print(f'REF-01: {frames} frames, {len(cues)} SFX cues; verified MP4 and editable ZIP: {out}')
