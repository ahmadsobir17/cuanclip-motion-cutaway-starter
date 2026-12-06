#!/usr/bin/env python3
import html, json, shutil, subprocess as sp, wave
from pathlib import Path
import numpy as np
from sfx import resolve_cues, sha
from ref01_motion import beat_blocks, beat_icons, beat_motion
from motion_layers import FONT_FACES, write_layers

ROOT=Path(__file__).resolve().parent
FPS=30
RATE=48000

# Palette and paths are bundled, never supplied by the scene plan. ViewBox has
# room for the outlines and the small spark at the upper right of each prop.
ICON_ART = {
    'banknote': '''<path d="m7 13 29-5 4 19-29 5Z" fill="#ef9a3f" stroke="#311b15"/>
      <path d="m4 20 32-4 3 20-32 4Z" fill="#ffe28a" stroke="#311b15"/>
      <path d="m9 24 4-.5m16 10 4-.5" stroke="#8c491d"/>
      <circle cx="21.3" cy="28" r="5" fill="#f7ac4e" stroke="#8c491d"/>
      <path d="m44 7 0 8m-4-4h8" stroke="#fff0b5"/>''',
    'coins': '''<path d="M5 29v7c0 4 7 7 15 7s15-3 15-7v-7Z" fill="#ed9340" stroke="#311b15"/>
      <ellipse cx="20" cy="29" rx="15" ry="7" fill="#ffcd68" stroke="#311b15"/>
      <path d="M7 22v5c0 3 6 6 13 6s13-3 13-6v-5Z" fill="#f7a847" stroke="#311b15"/>
      <ellipse cx="20" cy="22" rx="13" ry="6" fill="#ffe28a" stroke="#311b15"/>
      <path d="M15 22q5-3 10 0" fill="none" stroke="#995322"/>
      <path d="m39 8 0 10m-5-5h10" stroke="#fff0b5"/>''',
}


def ff(*a):
    return sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror',*map(str,a)])

def pcm(path):
    return np.frombuffer(ff('-i',path,'-map','0:a:0','-ar',RATE,'-ac','2','-f','f32le','-'),np.float32).reshape(-1,2)

def wav(path,data):
    with wave.open(str(path),'wb') as h:
        h.setnchannels(2); h.setsampwidth(2); h.setframerate(RATE)
        h.writeframes(np.round(np.clip(data,-1,32767/32768)*32768).astype('<i2').tobytes())

def rms(a): return float(np.sqrt(np.mean(a*a))) if a.size else 0.


def beat_template(sid,plan,index):
    """Editable composition markup for one beat: cutaway props, type and its timeline."""
    s=plan['picture'][index]; mode=s['mode']; panel=mode!='speaker'
    body=[]; anim=beat_motion(plan,index)
    if panel:
        if mode=='chat':
            props='<div id="prop-a" class="bubble primary"><b>● ● ●</b></div><div id="prop-b" class="bubble reply"><i></i><i></i><i></i></div>'
        else:
            props='<div id="prop-a" class="sheet older"><i></i><i></i><i></i></div><div id="prop-b" class="sheet"><i></i><i></i><i></i><i></i></div>'
        body.append(props)
    # Paint under words behind plain type, even if their timing overlaps.
    blocks=sorted(beat_blocks(plan,index),key=lambda item: item[1].get('mode')!='under')
    for ident,c in blocks:
        if c.get('mode')=='under':
            y=c['y']*1.2
            # Clamp the plan's size so the longest word still fits the 1080px stage.
            longest=max((len(w['text']) for w in c['words']),default=1)
            size=min(int(c.get('size') or 168),int(1040/(.58*longest)))
            words=''.join(
                f'<span id="{ident}-w{i}" class="uw" style="top:{float(w.get("dy",0)):.2f}em">{html.escape(w["text"])}</span>'
                for i,w in enumerate(c['words']))
            body.append(f'<div id="{ident}" class="under" style="top:{y:.1f}px;font-size:{size}px">{words}</div>')
            continue
        y=c['y']*1.5
        key=html.escape(c['key']); setup=html.escape(c['setup']); size=min(174,1550/max(1,len(c['key'])))
        opening=(index==0 and c['from']==0)
        body.append(f'<div id="{ident}" class="type" style="top:{y:.1f}px;opacity:{1 if opening else 0}"><div id="{ident}-line" class="small">{setup}</div><div id="{ident}-key" class="key" style="font-size:{size:.0f}px">{key}</div></div>')
    for ident, icon, _, _ in beat_icons(plan, index):
        size=icon['size']
        body.append(f'<div id="{ident}" class="keyword-icon" aria-hidden="true" '
                    f'style="left:{icon["x"]}px;top:{icon["y"]}px;width:{size}px;height:{size}px">'
                    '<svg viewBox="0 0 50 50" stroke-width="2.2" stroke-linecap="round" '
                    f'stroke-linejoin="round">{ICON_ART[icon["name"]]}</svg></div>')
    bg='radial-gradient(ellipse at 43% 39%,#fce3a3 0%,#f8c675 48%,#ec9f50 100%)' if panel else 'transparent'
    shadow="text-shadow:0 4px 6px #251811c9;" if not panel else ''
    keycolor='#2b1811' if panel else '#ffe26e'
    ink='#2f1b16' if panel else '#fff3db'
    dur=(s['to']-s['from'])/FPS
    return f'''<template><div id="{sid}" data-composition-id="{sid}" data-duration="{dur:.8f}" style="background:{bg}">{''.join(body)}</div>
<style>
#{sid}{{position:absolute;inset:0;overflow:hidden;pointer-events:none;color:#fff3db}}
#{sid}{{color:{ink}}}
#{sid} .type{{position:absolute; width:900px; left:82px; transform:translateY(-62px); text-align:center; line-height:.92;{shadow}}}
#{sid} .small{{font:600 60px/1.12 Arial,sans-serif;margin-bottom:4px;letter-spacing:-.045em;}}
#{sid} .key{{font-family:'Anton',sans-serif;font-weight:400;letter-spacing:-.04em;opacity:0; white-space:nowrap;color:{keycolor};}}
#{sid} .under{{position:absolute;left:0;right:0;height:0;text-align:center;font-family:'Anton',sans-serif;font-weight:400;letter-spacing:-.03em;line-height:.86;opacity:0;color:#fff;text-shadow:0 8px 34px #000000b8,0 2px 0 #0000005c;}}
#{sid} .uw{{position:absolute;left:0;right:0;top:0;display:block;white-space:nowrap;will-change:transform,filter,opacity;}}
#{sid} .keyword-icon{{position:absolute;opacity:0;}}
#{sid} .keyword-icon svg{{display:block;width:100%;height:100%;filter:drop-shadow(0 4px 5px #20110bbb);}}
#{sid} .bubble,#{sid} .sheet{{position:absolute;opacity:0;border-radius:37px;box-shadow:0 24px 55px #9f511337;}}
#{sid} .primary{{left:218px;top:974px;width:600px;height:350px;display:grid;place-items:center;background:#38201c;color:#ffd68d;font:bold 54px Arial;letter-spacing:13px;}}
#{sid} .reply{{left:344px;top:1143px;width:534px;height:247px;background:#fff2cd;padding:46px;}}
#{sid} .sheet{{left:245px;top:1040px;width:540px;height:355px;padding:50px;background:#fff3d4;border:3px solid #b2692e}}
#{sid} .older{{left:335px;top:1000px;background:#ffd996}}
#{sid} i{{display:block;margin-bottom:23px;height:18px;width:89%;border-radius:10px;background:#9a583a;}}
#{sid} i:nth-child(2){{width:71%}} #{sid} i:nth-child(3){{width:82%}} #{sid} .sheet i:first-child{{width:58%;background:#352019}}
</style><script>
(function(){{window.__timelines = window.__timelines || {{}}; const tl=gsap.timeline({{paused:true}});\n{''.join(anim)}\ntl.set({{}},{{}},{dur:.8f});window.__timelines["{sid}"] = tl;}})();
</script></template>'''


def build(src,plan,cues,bank,dest,studio,subject_alpha=None):
    fps,n=plan['fps'],plan['frames']; assert fps==FPS
    seconds=n/fps; total=round(seconds*RATE)
    catalog=json.loads((bank/'catalog.json').read_text()); hits=resolve_cues(cues,catalog,n,fps)
    dest.mkdir(exist_ok=False); a=dest/'assets'; a.mkdir(); (dest/'compositions').mkdir()
    shutil.copyfile(studio/'node_modules/gsap/dist/gsap.min.js',a/'gsap.min.js')
    (a/'fonts').mkdir()
    for name in ('Anton-Regular.ttf','OFL.txt','InstrumentSerif-Regular.ttf','InstrumentSerif-Italic.ttf',
                 'OFL-InstrumentSerif.txt','ArchivoBlack-Regular.ttf','OFL-ArchivoBlack.txt','Inter-VF.ttf','OFL-Inter.txt'):
        shutil.copyfile(ROOT/'fonts'/name,a/'fonts'/name)
    # Uncaptioned portrait layer; all typography and cutaways are native editable HTML below.
    ff('-i',src,'-map','0:v:0','-an','-c:v','copy','-movflags','+faststart',a/'portrait.mp4')
    vo=pcm(src); assert abs(len(vo)-total)<=1024,(len(vo),total)
    vo=np.pad(vo[:total],((0,max(0,total-len(vo))),(0,0)))
    vo_gain=min(1.,.76/max(float(np.max(np.abs(vo))),1e-6)); vo*=vo_gain
    wav(a/'dialogue.wav',vo)
    manifest=[]; mix=vo.copy(); audio=[]
    for i,c in enumerate(hits):
        f=(bank/c['asset']['path']).resolve()
        if not f.is_relative_to(bank.resolve()) or sha(f)!=c['asset']['sha256']:
            raise ValueError(f'Invalid SFX digest: {c["id"]}')
        data=pcm(f); p=np.max(np.abs(data),axis=1); assert p.max()>1e-4
        sig=np.flatnonzero(p>=p.max()*.06); start=max(0,int(sig[0])-240)
        data=data[start:start+round(RATE*c['max_ms']/1000)].copy(); assert len(data)>=120
        q=min(144,len(data)//4); tail=min(480,len(data)//4)
        data[:q]*=np.linspace(0,1,q)[:,None]; data[-tail:]*=np.linspace(1,0,tail)[:,None]
        when=round(c['at']*RATE); voice_window=vo[max(0,when-9600):min(total,when+max(len(data),9600))]; ref=max(.026,rms(voice_window))
        target=ref*10**(c['gain_db']/20)
        data*=min(target/max(rms(data),1e-7),.26/max(float(np.abs(data).max()),1e-6))
        mix[when:when+len(data)]+=data
        name=f'sfx-{i+1:02}.wav'; wav(a/name,data); dur=len(data)/RATE
        manifest.append({'file':name,'offset_samples':when,'duration_s':dur,'gain_relative_db':20*np.log10(rms(data)/ref),
                         'frame':c['frame'],'id':c['id'],'sha256':c['asset']['sha256'],'license':'CC0-1.0'})
        audio.append(f'<audio id="sfx-{i+1}" class="clip" src="assets/{name}" data-start="{c["at"]:.9f}" data-duration="{dur:.9f}" data-track-index="2" data-volume="1" preload="auto"></audio>')
    assert np.abs(mix).max()<.91
    (dest.parent/'mix-plan.json').write_text(json.dumps({'voice_gain':vo_gain,'sample_rate':RATE,'cues':manifest},indent=2)+'\n')
    hosts=[]
    preset=plan.get('preset','ref01')
    for k,s in enumerate(plan['picture']):
        sid=f'beat-{k+1}'
        (dest/'compositions'/f'{sid}.html').write_text(beat_template(sid,plan,k),encoding='utf-8')
        dur=(s['to']-s['from'])/fps
        hosts.append(f'<div id="host-{sid}" class="clip" data-composition-id="{sid}" data-composition-src="compositions/{sid}.html" data-start="{s["from"]/fps:.9f}" data-duration="{dur:.9f}" data-width="1080" data-height="1920" data-track-index="3"></div>')
    hosts+=write_layers(dest,plan,seconds)
    layers=[]
    if subject_alpha is not None:
        shutil.copyfile(subject_alpha, a/'subject-alpha.webm')
        spans=sorted((c['from'],c['to']) for c in plan['type'] if c.get('occlude'))
        merged=[]
        for st0,en0 in spans:
            if merged and st0<=merged[-1][1]:
                merged[-1]=(merged[-1][0],max(merged[-1][1],en0))
            else:
                merged.append((st0,en0))
        for n0,(st0,en0) in enumerate(merged):
            layers.append(f'<video id="subject-{n0}" class="clip subject" src="assets/subject-alpha.webm" '
                          f'data-start="{st0/fps:.9f}" data-duration="{(en0-st0)/fps:.9f}" '
                          f'data-media-start="{st0/fps:.9f}" data-track-index="4" muted playsinline preload="auto"></video>')
        print(f'occlusion: {len(merged)} span(s) {merged}')
    index=f'''<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>
@font-face{{font-family:'Anton';src:url('assets/fonts/Anton-Regular.ttf') format('truetype');font-weight:400;font-display:block}}
{FONT_FACES}
html,body{{margin:0}}*{{box-sizing:border-box}}#{preset}{{position:relative;width:1080px;height:1920px;background:#261812;overflow:hidden;isolation:isolate}}
#portrait{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;}}
#{preset}>[data-composition-src]{{position:absolute;inset:0;z-index:2;}}
#{preset}>.subject{{position:absolute;inset:0;z-index:3;width:100%;height:100%;object-fit:cover;}}
#{preset}>#host-phrases{{z-index:5;pointer-events:none}}
#{preset}>#host-pops{{z-index:4;pointer-events:none}}
#{preset}>#host-hook{{z-index:6;pointer-events:none}}
</style></head><body><main id="{preset}" data-composition-id="{preset}" data-start="0" data-duration="{seconds}" data-width="1080" data-height="1920" data-fps="{fps}">
<video id="portrait" class="clip" src="assets/portrait.mp4" data-start="0" data-duration="{seconds}" data-track-index="0" muted playsinline preload="auto"></video>
<audio id="dialogue" class="clip" src="assets/dialogue.wav" data-start="0" data-duration="{seconds}" data-track-index="1" data-volume="1" preload="auto"></audio>
{''.join(audio)}\n{''.join(layers)}\n{''.join(hosts)}</main>
<script src="assets/gsap.min.js"></script><script>window.__timelines = window.__timelines || {{}};const tl=gsap.timeline({{paused:true}});tl.set({{}},{{}},{seconds});window.__timelines["{preset}"] = tl;</script></body></html>'''
    (dest/'index.html').write_text(index)
    print(f'{dest}: {len(hosts)} beats, {len(hits)} separate SFX tracks/clips, {n} frames')
