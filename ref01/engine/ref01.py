"""Turn an arbitrary portable clip plan into a native REF-01 Studio project."""
import json
import os
from pathlib import Path

from after_clip import ffmpeg, plan_for, probe, read_json, render, require
from sfx import resolve_cues
from ref01_motion import MIN_KEY, MIN_PANEL

ROOT = Path(__file__).resolve().parent
BANK = ROOT/'soundcn-bank'


def validate_scene(scene, frames):
    require(type(scene) is dict and set(scene)=={'picture','type'}, 'REF-01 requires picture and type arrays')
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
        require(type(c) is dict and set(c)=={'from','to','hit','y','key','setup'}, 'Invalid REF-01 type fields')
        a,h,z,y=(c[k] for k in ('from','hit','to','y'))
        require(all(type(v) is int for v in (a,h,z,y)) and cursor<=a<=h<z<=frames and 360<=y<=990,
                'Invalid or overlapping typography; y must be in 360..990')
        require(any(b['from']<=a<z<=b['to'] for b in picture), 'Do not cross a picture boundary with a type block')
        require(z-h>=MIN_KEY,
                f'REF-01 keyword at {h} needs {MIN_KEY} frames before {z}; extend hold or replan')
        require(all(isinstance(c[k],str) and '\n' not in c[k] and '\r' not in c[k] and len(c[k])<=lim
                    for k,lim in [('key',48),('setup',56)]) and c['key'].strip(), 'Invalid type text')
        cursor=z
    return {'fps':30,'frames':frames,**scene}


def prepare_ref01(plan, base, job):
    source,before,_,_,_,_,_,frames=plan_for(base,allow_empty_transcript=True)
    if plan.get('captions'):
        tr=read_json(job/'transcript.json')
        require(Path(tr['source']).resolve()==source and tr['fingerprint']==before,'Transcript does not match video')
    scene=validate_scene(plan['ref01'],frames)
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
    build(stage,scene,cues,BANK,project,Path(config['home']))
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
