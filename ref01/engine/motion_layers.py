# pyright: reportArgumentType=false, reportOperatorIssue=false, reportIndexIssue=false, reportOptionalSubscript=false, reportOptionalMemberAccess=false
"""Speech-driven motion layers for REF-02/REF-03 and the shared stop-scroll hook.

The plan (written by an agent from transcript + visual analysis) chooses *what*
appears and *when*: phrase captions, emphasis words, insert kinds and their
data, the hook template. This module owns *how* it looks and moves, so every
plan stays inside one consistent, human-edited visual grammar.
"""
import html
import json
import math
import re
import shutil
import unicodedata
from pathlib import Path
from typing import Any

FPS = 30
IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp'}
HOOK_TEMPLATES = ('glow-word', 'stack', 'question', 'number')
INSERT_KINDS = {
    'ref02': {'proof': 30, 'chart': 24, 'stat': 24},
    'ref03': {'score': 36, 'checklist': 36, 'slide': 24, 'stat': 30},
}
INSERT_FIELDS = {
    'proof': ({'items'}, set()),
    'chart': ({'values'}, {'label'}),
    'stat': ({'value', 'label'}, set()),
    'score': ({'label', 'from_value', 'to_value'}, {'max'}),
    'checklist': ({'title', 'items'}, set()),
    'slide': ({'title'}, {'subtitle', 'image'}),
}
# Icon sticker popups: drawn from Lucide (ISC), synced to the spoken word.
ICONS = json.loads(Path(__file__).with_name('icons.json').read_text(encoding='utf-8'))
POP_FIELDS = {'icon', 'label', 'from', 'to', 'anchor'}
POP_ANCHORS = ('left', 'right')
MIN_POP = 18
# Per-style look. Everything visual lives here, never in the plan.
THEME = {
    'ref01': {'hook_key': "'Anton',sans-serif", 'hook_small': "600 58px/1.1 Arial,sans-serif",
              'accent': '#ffe26e', 'glow': '#ffe26e66', 'marker': '#ffe26e', 'marker_ink': '#22140f'},
    'ref02': {'hook_key': "'Archivo Black',sans-serif", 'hook_small': "400 66px/1.05 'Instrument Serif',serif",
              'accent': '#c9f66b', 'glow': '#c9f66b8c', 'marker': '#c9f66b', 'marker_ink': '#0d1408'},
    'ref03': {'hook_key': "'Archivo Black',sans-serif", 'hook_small': "400 60px/1.05 'Archivo Black',sans-serif",
              'accent': '#ffd23f', 'glow': '#ffd23f66', 'marker': '#ffd23f', 'marker_ink': '#1c1405'},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value, limit, field, optional=False):
    if optional and value is None:
        return
    require(isinstance(value, str) and 0 < len(value) <= limit and value == value.strip()
            and not any(unicodedata.category(c).startswith('C') or c in '<>{}' for c in value),
            f'{field}: expected nonempty plain text up to {limit} characters')


def number(value, field):
    require(type(value) in (int, float) and math.isfinite(value), f'{field}: expected a number')


def frames_range(item, frames, field, lo=0):
    a, z = item.get('from'), item.get('to')
    require(type(a) is int and type(z) is int and lo <= a < z <= frames,
            f'{field}: from/to must be integer output frames, in order, inside the clip')
    return a, z


def emph_in(textv, emph, field):
    if emph is None:
        return
    text(emph, 24, f'{field}.emph')
    require(emph.lower() in textv.lower(), f'{field}.emph must be a word or phrase taken from its text')


# ---------------------------------------------------------------- validation

def validate_hook(hook: Any, frames: int):
    require(type(hook) is dict and hook.get('template') in HOOK_TEMPLATES,
            f'hook.template must be one of {", ".join(HOOK_TEMPLATES)}')
    t = hook['template']
    allowed = {'template', 'from', 'to'} | {
        'glow-word': {'setup', 'key', 'tail'}, 'stack': {'lines', 'highlight'},
        'question': {'text', 'emph'}, 'number': {'value', 'label'}}[t]
    require(set(hook) <= allowed, f'hook ({t}) accepts only {", ".join(sorted(allowed))}')
    a, z = frames_range(hook, frames, 'hook')
    require(a <= 15, 'hook must start within the first 15 frames (0.5 s): it is the stop-scroll moment')
    require(24 <= z - a <= 90, 'hook lasts 24-90 frames')
    if t == 'glow-word':
        text(hook.get('key'), 14, 'hook.key')
        text(hook.get('setup'), 24, 'hook.setup', optional=True)
        text(hook.get('tail'), 28, 'hook.tail', optional=True)
    elif t == 'stack':
        lines = hook.get('lines')
        require(type(lines) is list and 2 <= len(lines) <= 3, 'hook.lines: 2-3 short lines')
        for i, line in enumerate(lines):
            text(line, 18, f'hook.lines[{i}]')
        hi = hook.get('highlight', len(lines) - 1)
        require(type(hi) is int and 0 <= hi < len(lines), 'hook.highlight must index a line')
    elif t == 'question':
        text(hook.get('text'), 44, 'hook.text')
        emph_in(hook['text'], hook.get('emph'), 'hook')
    else:
        v = hook.get('value')
        require(isinstance(v, str) and re.fullmatch(r'[+-]?\d{1,6}([.,]\d{1,2})?(%|x|K|k|jt|rb|M)?', v or ''),
                'hook.value: a number like "90%", "3x", "12jt", "7"')
        text(hook.get('label'), 40, 'hook.label')
    return dict(hook, frm=a, end=z)


def validate_captions(caps: Any, frames: int, busy):
    require(type(caps) is list and len(caps) <= 120, 'captions: up to 120 phrases')
    cursor = 0
    out = []
    for i, c in enumerate(caps):
        field = f'captions[{i}]'
        require(type(c) is dict and {'from', 'to', 'text'} <= set(c) <= {'from', 'to', 'text', 'emph'},
                f'{field}: from, to, text and optional emph')
        a, z = frames_range(c, frames, field, cursor)
        require(z - a >= 8, f'{field}: hold a phrase at least 8 frames')
        text(c['text'], 48, f'{field}.text')
        emph_in(c['text'], c.get('emph'), field)
        require(not any(a < e and s < z for s, e in busy), f'{field}: keep captions out of the hook window')
        cursor = z
        out.append(c)
    return out


def validate_inserts(style: str, inserts: Any, frames: int, busy):
    kinds = INSERT_KINDS[style]
    require(type(inserts) is list and len(inserts) <= 24, 'inserts: up to 24 entries')
    cursor = 0
    out = []
    for i, ins in enumerate(inserts):
        field = f'inserts[{i}]'
        require(type(ins) is dict and ins.get('kind') in kinds,
                f'{field}.kind for {style} must be one of {", ".join(kinds)}')
        kind = ins['kind']
        need, opt = INSERT_FIELDS[kind]
        require(need | {'from', 'to', 'kind'} <= set(ins) <= need | opt | {'from', 'to', 'kind'},
                f'{field} ({kind}) needs {", ".join(sorted(need))}' + (f'; optional {", ".join(sorted(opt))}' if opt else ''))
        a, z = frames_range(ins, frames, field, cursor)
        require(z - a >= kinds[kind], f'{field}: {kind} needs at least {kinds[kind]} frames')
        require(not any(a < e and s < z for s, e in busy), f'{field}: keep inserts out of the hook window')
        if kind == 'proof':
            items = ins['items']
            require(type(items) is list and 1 <= len(items) <= 3, f'{field}.items: 1-3 proof states')
            require((z - a) // len(items) >= 18, f'{field}: give each proof state at least 18 frames')
            for j, it in enumerate(items):
                require(type(it) is dict and 'title' in it and set(it) <= {'title', 'subtitle', 'image'},
                        f'{field}.items[{j}]: title, optional subtitle and image')
                text(it['title'], 40, f'{field}.items[{j}].title')
                text(it.get('subtitle'), 48, f'{field}.items[{j}].subtitle', optional=True)
                image_field(it.get('image'), f'{field}.items[{j}].image')
        elif kind == 'chart':
            vals = ins['values']
            require(type(vals) is list and 4 <= len(vals) <= 24, f'{field}.values: 4-24 numbers')
            for v in vals:
                number(v, f'{field}.values')
            require(max(vals) > min(vals), f'{field}.values must not be flat')
            require(z - a <= 90, f'{field}: keep the dark chart insert under 3 s')
            text(ins.get('label'), 40, f'{field}.label', optional=True)
        elif kind == 'stat':
            text(ins['value'], 10, f'{field}.value')
            text(ins['label'], 40, f'{field}.label')
        elif kind == 'score':
            text(ins['label'], 32, f'{field}.label')
            mx = ins.get('max', 10)
            for k in ('from_value', 'to_value'):
                number(ins[k], f'{field}.{k}')
            number(mx, f'{field}.max')
            require(mx > 0 and 0 <= ins['from_value'] <= mx and 0 <= ins['to_value'] <= mx,
                    f'{field}: values must lie in 0..max')
        elif kind == 'checklist':
            text(ins['title'], 36, f'{field}.title')
            items = ins['items']
            require(type(items) is list and 1 <= len(items) <= 4, f'{field}.items: 1-4 lines')
            for j, it in enumerate(items):
                text(it, 28, f'{field}.items[{j}]')
        elif kind == 'slide':
            text(ins['title'], 36, f'{field}.title')
            text(ins.get('subtitle'), 48, f'{field}.subtitle', optional=True)
            image_field(ins.get('image'), f'{field}.image')
        cursor = z
        out.append(ins)
    return out


def validate_pops(pops: Any, frames: int, busy):
    """Icon stickers that pop on the spoken word. Small, so they may overlap inserts."""
    require(type(pops) is list and 1 <= len(pops) <= 10, 'pops: 1-10 icon popups')
    prev = 0
    out = []
    for i, pop in enumerate(pops):
        field = f'pops[{i}]'
        require(type(pop) is dict and {'icon', 'from', 'to'} <= set(pop) <= POP_FIELDS,
                f'{field}: icon, from, to; optional label and anchor')
        require(pop['icon'] in ICONS, f'{field}.icon must be one of engine/icons.json')
        a, z = frames_range(pop, frames, field, prev)
        require(z - a >= MIN_POP, f'{field}: each pop needs at least {MIN_POP} frames')
        require(not any(a < e and s < z for s, e in busy), f'{field}: keep pops out of the hook window')
        text(pop.get('label'), 22, f'{field}.label', optional=True)
        anchor = pop.get('anchor', 'right')
        require(anchor in POP_ANCHORS, f'{field}.anchor is left or right')
        out.append({**pop, 'anchor': anchor})
        prev = z
    return out


def image_field(value, field):
    if value is None:
        return
    require(isinstance(value, str) and Path(value).suffix.lower() in IMAGE_SUFFIXES,
            f'{field}: path to your own PNG/JPG/WebP')


def validate_motion_scene(style: str, scene: Any, frames: int, hook: Any = None):
    allowed = {'captions', 'inserts', 'cta', 'pops'}
    require(type(scene) is dict and {'captions', 'inserts'} <= set(scene) <= allowed,
            f'{style} requires captions and inserts (optional cta, pops)')
    busy = [(hook['frm'], hook['end'])] if hook else []
    caps = validate_captions(scene['captions'], frames, busy)
    inserts = validate_inserts(style, scene['inserts'], frames, busy)
    pops = validate_pops(scene['pops'], frames, busy) if 'pops' in scene else []
    require(caps or inserts or pops or hook, f'{style}: give at least one caption, insert, pop or hook')
    text(scene.get('cta'), 28, 'cta', optional=True)
    return {'fps': FPS, 'frames': frames, 'preset': style, 'picture': [], 'type': [],
            'captions': caps, 'inserts': inserts, 'cta': scene.get('cta'), 'hook': hook, 'pops': pops}


def image_paths(plan):
    """Yield (container, key) for every image path in a motion plan (for resolving)."""
    style = plan.get('style')
    scene = plan.get(style) if isinstance(plan, dict) else None
    if style not in INSERT_KINDS or type(scene) is not dict:
        return
    for ins in scene.get('inserts') or []:
        if type(ins) is not dict:
            continue
        if 'image' in ins:
            yield ins, 'image'
        for it in ins.get('items') or []:
            if type(it) is dict and 'image' in it:
                yield it, 'image'


# ---------------------------------------------------------------- rendering

def esc(v):
    return html.escape(str(v), quote=True)


def css(sid, body):
    return body.replace('#S', f'#{sid}')


def comp(sid, dur, inner, style, script):
    return (f'<template><div id="{sid}" data-composition-id="{sid}" data-duration="{dur:.6f}" '
            f'style="background:transparent">{inner}</div>\n<style>{css(sid, style)}</style>'
            '<script>(function(){window.__timelines=window.__timelines||{};'
            'const tl=gsap.timeline({paused:true});'
            f'{script}tl.set({{}},{{}},{dur:.6f});window.__timelines["{sid}"]=tl;}})();</script></template>')


def emph_html(textv, emph, cls='em'):
    t = esc(textv)
    if not emph:
        return t
    i = textv.lower().find(emph.lower())
    return (esc(textv[:i]) + f'<span class="{cls}">{esc(textv[i:i + len(emph)])}</span>'
            + esc(textv[i + len(emph):]))


METRICS = json.loads(Path(__file__).with_name('font_metrics.json').read_text(encoding='utf-8'))


def advances(textv, face, tracking=0.0, upper=False, emph=None, emph_face=None, emph_scale=1.0):
    """Per-character advance widths in em, from the bundled fonts' hmtx tables."""
    lo = textv.lower().find(emph.lower()) if emph else -1
    out = []
    for i, c in enumerate(textv.upper() if upper else textv):
        f, k = (emph_face, emph_scale) if lo >= 0 and lo <= i < lo + len(emph) else (face, 1.0)
        m = METRICS[f]
        # Glyphs outside the Latin table (CJK, emoji) fall back to a full-width em.
        out.append((m['widths'].get(c, max(1.0, m['fallback'])) + tracking) * k)
    return out


def line_count(textv, adv, px, width):
    """Greedy browser-like wrap: break at spaces; a word wider than the line breaks per glyph."""
    lines, cur = 1, 0.0
    words, i = [], 0
    for w in textv.split(' '):
        words.append((sum(adv[i:i + len(w)]) * px, adv[i:i + len(w)]))
        i += len(w) + 1
    space = METRICS['serif']['widths'][' '] * px
    for w, glyphs in words:
        if w > width:
            for g in glyphs:
                if cur + g * px > width and cur:
                    lines, cur = lines + 1, 0.0
                cur += g * px
            cur += space
            continue
        if cur and cur + w > width:
            lines, cur = lines + 1, 0.0
        cur += w + space
    return lines


def size_line(textv, face, width, big, small, **kw):
    """Largest px (<= big) that keeps a no-wrap line inside width; never below small."""
    return max(small, min(big, int(width / max(sum(advances(textv, face, **kw)), .01))))


def size_wrap(textv, face, width, big, small, max_lines, **kw):
    adv = advances(textv, face, **kw)
    for px in range(big, small - 1, -2):
        if line_count(textv, adv, px, width) <= max_lines:
            return px
    return small


BASE = '#S{position:absolute;inset:0;overflow:hidden;pointer-events:none}'


def hook_template(sid, hook, preset):
    th = THEME[preset]
    dur = (hook['end'] - hook['frm']) / FPS
    t = hook['template']
    out = min(.22, dur * .2)
    o0 = dur - out
    style = BASE + (
        '#S .shade{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 55%,#0000 30%,#000a 100%)}'
        '#S .box{position:absolute;left:70px;right:70px;text-align:center;color:#fff;'
        'text-shadow:0 6px 28px #000c,0 2px 2px #0008}'
        f'#S .small{{font:{th["hook_small"]};letter-spacing:-.01em}}'
        f'#S .key{{font-family:{th["hook_key"]};color:{th["accent"]};line-height:.92;letter-spacing:-.035em;'
        f'text-shadow:0 0 14px {th["glow"]},0 4px 18px #000c}}'
        f'#S .mk{{display:inline-block;background:{th["marker"]};color:{th["marker_ink"]};padding:.02em .18em .08em;'
        'text-shadow:none;transform-origin:0 50%}'
        "#S .q{font:italic 400 92px/1.02 'Instrument Serif',serif;letter-spacing:-.02em}"
        f'#S .q .em{{color:{th["accent"]};font-style:normal;font-family:{th["hook_key"]};font-size:.78em;letter-spacing:-.03em}}'
        f'#S .rule{{height:8px;width:420px;margin:34px auto 0;background:{th["accent"]};transform-origin:0 50%;border-radius:8px}}'
        f'#S .num{{font-family:{th["hook_key"]};color:{th["accent"]};font-size:300px;line-height:.86;'
        f'letter-spacing:-.05em;text-shadow:0 0 50px {th["glow"]},0 10px 30px #000b}}'
        "#S .lab{font:400 64px/1.08 'Instrument Serif',serif;margin-top:18px}"
        "#S .line{display:block;white-space:nowrap;font-family:'Archivo Black',sans-serif;text-transform:uppercase;"
        'line-height:1.02;letter-spacing:-.03em}'
    )
    # Premium finish shared by every template: corner brackets frame the hook and a
    # light sweep crosses the accent word once it has landed.
    style += (
        f'#S .brk{{position:absolute;width:86px;height:86px;border:0 solid {th["accent"]};filter:drop-shadow(0 0 10px {th["glow"]})}}'
        '#S .brk.tl{left:-14px;top:-48px;border-width:9px 0 0 9px;border-top-left-radius:18px}'
        '#S .brk.tr{right:-14px;top:-48px;border-width:9px 9px 0 0;border-top-right-radius:18px}'
        '#S .brk.bl{left:-14px;bottom:-48px;border-width:0 0 9px 9px;border-bottom-left-radius:18px}'
        '#S .brk.br{right:-14px;bottom:-48px;border-width:0 9px 9px 0;border-bottom-right-radius:18px}'
        '#S .sweep{position:absolute;inset:0;overflow:hidden;mix-blend-mode:screen}'
        '#S .sweep i{position:absolute;top:-20%;bottom:-20%;width:180px;left:-260px;transform:translateX(0) skewX(-18deg);'
        'background:linear-gradient(90deg,#fff0,#ffffff90,#fff0)}'
    )
    js = ''
    if t == 'glow-word':
        k = hook['key']
        size = size_line(k, 'black', 860, 170, 56, tracking=-.035)
        inner = (f'<div class="shade" id="{sid}-sh"></div><div class="box" style="top:1080px">'
                 + (f'<div class="small" id="{sid}-a" style="text-align:left;padding-left:60px">{esc(hook["setup"])}</div>' if hook.get('setup') else '')
                 + f'<div class="key" id="{sid}-k" style="font-size:{size}px">{esc(k)}</div>'
                 + (f'<div class="small" id="{sid}-b" style="text-align:right;padding-right:60px">{esc(hook["tail"])}</div>' if hook.get('tail') else '')
                 + '</div>')
        js += f'tl.from("#{sid}-sh",{{autoAlpha:0,duration:.2}},0);'
        if hook.get('setup'):
            js += f'tl.from("#{sid}-a",{{autoAlpha:0,y:24,duration:.22,ease:"power2.out"}},0);'
        js += (f'tl.from("#{sid}-k",{{autoAlpha:0,scale:.72,filter:"blur(14px)",duration:.34,ease:"back.out(1.7)"}},.12);'
               f'tl.to("#{sid}-k",{{scale:1.04,duration:{max(.3, o0 - .5):.3f},ease:"none"}},.46);')
        if hook.get('tail'):
            js += f'tl.from("#{sid}-b",{{autoAlpha:0,y:-18,duration:.22,ease:"power2.out"}},.4);'
    elif t == 'stack':
        lines = hook['lines']
        hi = hook.get('highlight', len(lines) - 1)
        size = min(size_line(x, 'black', 900, 132, 44, tracking=-.03, upper=True) for x in lines)
        rows = ''.join(
            f'<span class="line" id="{sid}-l{i}" style="font-size:{size}px">'
            + (f'<span class="mk" id="{sid}-m">{esc(line)}</span>' if i == hi else esc(line)) + '</span>'
            for i, line in enumerate(lines))
        inner = f'<div class="shade" id="{sid}-sh"></div><div class="box" style="top:1020px">{rows}</div>'
        js += f'tl.from("#{sid}-sh",{{autoAlpha:0,duration:.18}},0);'
        for i in range(len(lines)):
            js += (f'tl.from("#{sid}-l{i}",{{autoAlpha:0,y:60,scale:1.25,duration:.26,ease:"power3.out"}},{.08 + i * .16:.2f});')
        js += f'tl.from("#{sid}-m",{{scaleX:0,duration:.26,ease:"power2.out"}},{.12 + hi * .16:.2f});'
    elif t == 'question':
        q = hook['text']
        inner = (f'<div class="shade" id="{sid}-sh"></div><div class="box" style="top:640px">'
                 f'<div class="q" id="{sid}-q" style="font-size:{size_wrap(q, "serif-italic", 900, 104, 56, 4, tracking=-.02, emph=hook.get("emph"), emph_face="black", emph_scale=.78)}px">{emph_html(q, hook.get("emph"))}</div>'
                 f'<div class="rule" id="{sid}-r"></div></div>')
        js += (f'tl.from("#{sid}-sh",{{autoAlpha:0,duration:.2}},0);'
               f'tl.from("#{sid}-q",{{autoAlpha:0,y:40,duration:.32,ease:"power3.out"}},.04);'
               f'tl.from("#{sid}-r",{{scaleX:0,duration:.4,ease:"power2.inOut"}},.3);')
        if hook.get('emph'):
            js += f'tl.from("#{sid} .em",{{color:"#ffffff",duration:.2}},.42);'
    else:
        m = re.fullmatch(r'([+-]?)(\d{1,6})(?:[.,](\d{1,2}))?(.*)', hook['value'])
        sign, whole, dec, unit = m.group(1), m.group(2), m.group(3), m.group(4)
        target = float(whole + ('.' + dec if dec else ''))
        places = len(dec) if dec else 0
        inner = (f'<div class="shade" id="{sid}-sh"></div><div class="box" style="top:640px">'
                 f'<div class="num" id="{sid}-n" style="font-size:{size_line(hook["value"], "black", 880, 300, 80, tracking=-.05)}px">'
                 f'{esc(hook["value"])}</div><div class="lab" id="{sid}-lab">{esc(hook["label"])}</div></div>')
        sep = ',' if ',' in hook['value'] else '.'
        js += (f'tl.from("#{sid}-sh",{{autoAlpha:0,duration:.2}},0);'
               f'tl.from("#{sid}-n",{{autoAlpha:0,scale:.8,duration:.24,ease:"back.out(1.6)"}},0);'
               f'(function(){{const el=document.querySelector("#{sid}-n");const o={{v:0}};'
               f'tl.to(o,{{v:{target},duration:{min(.8, dur * .45):.3f},ease:"power2.out",onUpdate:function(){{'
               f'el.textContent="{esc(sign)}"+o.v.toFixed({places}).replace(".","{sep}")+"{esc(unit)}";}}}},0);}})();'
               f'tl.from("#{sid}-lab",{{autoAlpha:0,y:26,duration:.24,ease:"power2.out"}},.32);')
    # Premium finish: brackets snap onto the hook box, then a light sweep crosses it.
    frame = ''.join(f'<i class="brk {c}" id="{sid}-b{c}"></i>' for c in ('tl', 'tr', 'bl', 'br'))
    frame += f'<div class="sweep"><i id="{sid}-sw"></i></div>'
    inner = inner[::-1].replace('>vid/<', '>vid/<' + frame[::-1], 1)[::-1]
    js += (f'tl.from("#{sid} .brk",{{autoAlpha:0,scale:1.7,duration:.26,ease:"back.out(2)",stagger:.04}},.18);'
           f'tl.to("#{sid}-sw",{{x:1560,duration:.55,ease:"power2.inOut"}},{min(.6, o0 * .5):.3f});'
           f'tl.to("#{sid} .box",{{y:-10,duration:{max(.3, o0 - .5):.3f},ease:"sine.inOut"}},.5);')
    js += f'tl.to("#{sid}",{{autoAlpha:0,duration:{out:.3f},ease:"power1.in"}},{o0:.3f});'
    return comp(sid, dur, inner, style, js)


def captions_template(sid, scene, seconds):
    preset = scene['preset']
    th = THEME[preset]
    rows = []
    js = ''
    if preset == 'ref02':
        style = BASE + (
            "#S .cap{position:absolute;left:110px;right:110px;top:1470px;text-align:center;color:#fff;"
            "font:400 68px/1.04 'Instrument Serif',serif;letter-spacing:-.01em;visibility:hidden;"
            'text-shadow:0 2px 3px #000c,0 0 26px #000c,0 0 60px #0009}'
            f"#S .em{{font-family:'Archivo Black',sans-serif;color:{th['accent']};font-size:1.04em;"
            f'letter-spacing:-.035em;text-shadow:0 0 30px {th["glow"]},0 4px 18px #000c;display:inline-block;'
            'position:relative}'
            f"#S .ul{{position:absolute;left:.02em;right:.02em;bottom:-.1em;height:.07em;border-radius:99px;"
            f"background:{th['accent']};transform-origin:0 50%;box-shadow:0 0 18px {th['glow']}}}"
        )
    else:
        style = BASE + (
            "#S .cap{position:absolute;left:110px;right:110px;top:1400px;text-align:center;color:#fff;"
            "font-family:'Archivo Black',sans-serif;text-transform:uppercase;line-height:1.02;"
            'letter-spacing:-.025em;visibility:hidden;paint-order:stroke fill;-webkit-text-stroke:8px #000;'
            'text-shadow:0 5px 0 #000,0 8px 22px #0008}'
            '#S .cap .w{display:inline-block;margin:0 .1em}'
            f"#S .em{{color:{th['accent']};position:relative}}"
            f"#S .em:before{{content:'';position:absolute;left:-.12em;right:-.12em;top:.06em;bottom:.02em;z-index:-1;"
            f"border-radius:.14em;background:#000c;box-shadow:0 0 0 .05em {th['accent']}66,0 0 34px {th['glow']}}}"
        )
    for i, c in enumerate(scene['captions']):
        a, z = c['from'] / FPS, c['to'] / FPS
        cid = f'{sid}-c{i}'
        if preset == 'ref02':
            size = size_wrap(c['text'], 'serif', 860, 70, 46, 2, emph=c.get('emph'), emph_face='black', emph_scale=1.04)
            drawn = emph_html(c["text"], c.get("emph"))
            if c.get('emph'):
                drawn = drawn.replace('</span>', '<i class="ul"></i></span>')
            rows.append(f'<div class="cap" id="{cid}" style="font-size:{size}px">{drawn}</div>')
            js += (f'tl.set("#{cid}",{{visibility:"visible"}},{a:.4f});'
                   f'tl.from("#{cid}",{{autoAlpha:0,y:16,duration:.16,ease:"power2.out"}},{a:.4f});')
            if c.get('emph'):
                js += f'tl.from("#{cid} .em",{{scale:.82,duration:.22,ease:"back.out(2)"}},{a + .04:.4f});'
                js += f'tl.from("#{cid} .ul",{{scaleX:0,duration:.28,ease:"power3.out"}},{a + .14:.4f});'
            js += f'tl.set("#{cid}",{{visibility:"hidden"}},{z:.4f});'
        else:
            size = size_wrap(c['text'], 'black', 860, 74, 44, 2, tracking=-.025, upper=True)
            emph = [w.strip('.,!?') for w in (c.get('emph') or '').lower().split()]
            words = c['text'].split()
            spans = ''.join(
                f'<span class="w{" em" if w.lower().strip(".,!?") in emph else ""}">{esc(w)}</span>' for w in words)
            rows.append(f'<div class="cap" id="{cid}" style="font-size:{size}px">{spans}</div>')
            js += (f'tl.set("#{cid}",{{visibility:"visible"}},{a:.4f});'
                   f'tl.from("#{cid} .w",{{autoAlpha:0,scale:.55,y:18,duration:.2,ease:"back.out(2.2)",'
                   f'stagger:{min(.07, (z - a) * .4 / max(len(words), 1)):.3f}}},{a:.4f});')
            if emph:
                js += (f'tl.fromTo("#{cid} .em",{{scale:1}},{{scale:1.12,duration:.14,ease:"power2.out",'
                       f'yoyo:true,repeat:1}},{a + .22:.4f});')
            js += f'tl.set("#{cid}",{{visibility:"hidden"}},{z:.4f});'
    if scene.get('cta'):
        if preset == 'ref02':
            style += ("#S .cta{position:absolute;left:60px;right:60px;top:1760px;text-align:center;color:#ffffffd0;"
                      "font:italic 400 44px/1 'Instrument Serif',serif;text-shadow:0 2px 12px #000d}")
        else:
            style += ("#S .cta{position:absolute;left:60px;right:60px;top:1760px;text-align:center;color:#ffffffd8;"
                      "font:italic 800 42px/1 Inter,Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;"
                      'text-shadow:0 3px 0 #0008,0 4px 16px #000b}')
        rows.append(f'<div class="cta" id="{sid}-cta">{esc(scene["cta"])}</div>')
    return comp(sid, seconds, ''.join(rows), style, js)


def pops_template(sid, scene, seconds):
    """Icon sticker popups. Each one lands on the spoken word, floats, then leaves."""
    preset = scene.get('preset', 'ref01')
    th = THEME[preset]
    if preset == 'ref02':
        look = ("#S .pop{position:absolute;width:236px;text-align:center}"
                '#S .tile{position:relative;width:236px;height:236px;border-radius:58px;background:#fbfaf7;'
                'display:grid;place-items:center;box-shadow:0 22px 44px #0004,0 2px 0 #0002}'
                '#S .tile svg{width:126px;height:126px;fill:none;stroke:#16150f;stroke-width:2.1;'
                'stroke-linecap:round;stroke-linejoin:round}'
                f'#S .dot{{position:absolute;right:24px;bottom:24px;width:26px;height:26px;border-radius:50%;background:{th["accent"]}}}'
                f'#S .ring{{position:absolute;inset:0;border-radius:58px;border:5px solid {th["accent"]}}}'
                "#S .lbl{display:inline-block;margin-top:20px;padding:12px 24px 14px;border-radius:999px;"
                "background:#fbfaf7;color:#16150f;font:800 32px/1 Inter,Arial,sans-serif;"
                'text-transform:uppercase;letter-spacing:.04em;box-shadow:0 12px 26px #0003}')
    elif preset == 'ref03':
        look = ("#S .pop{position:absolute;width:212px;text-align:center}"
                '#S .tile{position:relative;width:212px;height:212px;border-radius:48px;background:#111;'
                f'box-shadow:10px 10px 0 {th["accent"]},0 26px 48px #0006;display:grid;place-items:center}}'
                '#S .tile svg{width:112px;height:112px;fill:none;stroke:#fff;stroke-width:2.1;'
                'stroke-linecap:round;stroke-linejoin:round}'
                f'#S .dot{{position:absolute;right:22px;top:22px;width:24px;height:24px;border-radius:50%;background:{th["accent"]}}}'
                f'#S .ring{{position:absolute;inset:0;border-radius:48px;border:5px solid {th["accent"]}}}'
                "#S .lbl{display:inline-block;margin-top:24px;padding:12px 26px 14px;border-radius:12px;"
                f'background:{th["accent"]};color:#1c1405;font:800 33px/1 Inter,Arial,sans-serif;'
                'text-transform:uppercase;letter-spacing:.03em;box-shadow:0 14px 28px #0005}')
    else:
        look = ("#S .pop{position:absolute;width:200px;text-align:center}"
                '#S .tile{position:relative;width:200px;height:200px;border-radius:44px;background:#14100e;'
                'border:3px solid #ffffff26;display:grid;place-items:center;box-shadow:0 22px 44px #0007}'
                '#S .tile svg{width:106px;height:106px;fill:none;stroke:#ffe26e;stroke-width:2.1;'
                'stroke-linecap:round;stroke-linejoin:round}'
                '#S .dot{display:none}'
                '#S .ring{position:absolute;inset:0;border-radius:44px;border:4px solid #ffe26e}'
                "#S .lbl{display:inline-block;margin-top:18px;padding:11px 22px 13px;border-radius:999px;"
                "background:#ffe26e;color:#22140f;font:800 30px/1 Inter,Arial,sans-serif;"
                'text-transform:uppercase;letter-spacing:.04em;box-shadow:0 12px 26px #0006}')
    # Premium finish: glossy top highlight, accent glow, spark burst and a stroke-draw icon.
    look += ('#S .tile{overflow:visible}'
             '#S .tile:before{content:"";position:absolute;inset:0;border-radius:inherit;pointer-events:none;'
             'background:linear-gradient(180deg,#ffffff40,#fff0 46%)}'
             f'#S .tile:after{{content:"";position:absolute;inset:-10px;border-radius:inherit;z-index:-1;'
             f'background:{th["accent"]};filter:blur(26px);opacity:.42}}'
             f'#S .spk{{position:absolute;left:50%;top:50%;width:14px;height:42px;margin:-21px -7px;border-radius:8px;'
             f'background:{th["accent"]};opacity:0}}'
             '#S .tile svg path,#S .tile svg line,#S .tile svg polyline,#S .tile svg circle,#S .tile svg rect,'
             '#S .tile svg polygon,#S .tile svg ellipse{stroke-dasharray:80;stroke-dashoffset:0}')
    if preset == 'ref01':
        look += ('#S .tile{background:linear-gradient(150deg,#2a1d17,#0f0b09)}'
                 '#S .lbl{background:linear-gradient(90deg,#ffe26e,#ffb938)}')
    elif preset == 'ref03':
        look += '#S .tile{background:linear-gradient(150deg,#232323,#050505)}'
    style = BASE + "#S .pop{visibility:hidden}" + look
    # A face left of centre leaves the lower-left and the right column free; stickers
    # alternate height so two in a row never stack into a column of boxes.
    rows, js = [], ''
    seen = {'left': 0, 'right': 0}
    for i, pop in enumerate(scene['pops']):
        pid = f'{sid}-p{i}'
        a, z = pop['from'] / FPS, pop['to'] / FPS
        dur = z - a
        n = seen[pop['anchor']]
        seen[pop['anchor']] += 1
        top = (700, 960)[n % 2] if pop['anchor'] == 'left' else (520, 860)[n % 2]
        pos = 'left:44px' if pop['anchor'] == 'left' else 'right:44px'
        rot = (-6, 5, -4, 6, -3)[i % 5]
        label = pop.get('label')
        lbl = ''
        if label:
            px = size_line(label, 'inter-bold', 420, 42, 32, upper=True, tracking=.04)
            lbl = f'<div class="lbl" id="{pid}-l" style="font-size:{px}px">{esc(label)}</div>'
        ring = f'<i class="ring" id="{pid}-r"></i>'
        dot = '' if preset == 'ref01' else '<i class="dot"></i>'
        sparks = ''.join(f'<i class="spk" id="{pid}-s{k}" style="transform:rotate({k * 60 + 30}deg)"></i>'
                         for k in range(6))
        rows.append(
            f'<div class="pop" id="{pid}" style="{pos};top:{top}px;transform:rotate({rot}deg)">'
            f'<div class="tile">{sparks}{ring}<svg viewBox="0 0 24 24">{ICONS[pop["icon"]]}</svg>{dot}</div>{lbl}</div>')
        js += (f'tl.set("#{pid}",{{visibility:"visible"}},{a:.4f});'
               f'tl.from("#{pid}",{{scale:.35,autoAlpha:0,rotation:{rot - 16},duration:.3,ease:"back.out(2.4)"}},{a:.4f});'
               f'tl.from("#{pid} svg *",{{strokeDashoffset:80,duration:.42,ease:"power2.out",stagger:.03}},{a + .06:.4f});')
        for k in range(6):
            ang = math.radians(k * 60 + 30 - 90)
            js += (f'tl.fromTo("#{pid}-s{k}",{{x:0,y:0,opacity:1,scaleY:1}},'
                   f'{{x:{math.cos(ang) * 150:.1f},y:{math.sin(ang) * 150:.1f},opacity:0,scaleY:.3,'
                   f'duration:.42,ease:"power2.out"}},{a + .05:.4f});')
        if label:
            js += (f'tl.from("#{pid}-l",{{autoAlpha:0,y:16,duration:.22,ease:"power2.out"}},{a + .08:.4f});')
        if ring:
            js += (f'tl.fromTo("#{pid}-r",{{scale:1,opacity:.6}},'
                   f'{{scale:1.42,opacity:0,duration:.5,ease:"power2.out"}},{a + .04:.4f});')
        # A slow float keeps the sticker alive without stealing attention.
        js += (f'tl.to("#{pid}",{{y:-14,duration:{min(.9, max(.35, dur * .3)):.3f},ease:"sine.inOut",'
               f'yoyo:true,repeat:1}},{a + .34:.4f});'
               f'tl.to("#{pid}",{{scale:.88,autoAlpha:0,duration:.18,ease:"power2.in"}},{z - .18:.4f});'
               f'tl.set("#{pid}",{{visibility:"hidden"}},{z:.4f});')
    return comp(sid, seconds, ''.join(rows), style, js)


def image_tag(src, cls):
    return f'<img class="{cls}" src="{esc(src)}" alt="">' if src else ''


def insert_template(sid, ins, preset, images):
    dur = (ins['to'] - ins['from']) / FPS
    kind = ins['kind']
    js = ''
    if kind == 'proof':
        items = ins['items']
        share = dur / len(items)
        states = []
        for j, it in enumerate(items):
            img = images.get(id(it))
            body = (f'<div class="media">{image_tag(img, "pic")}</div>' if img else '<div class="rule"></div>')
            states.append(f'<div class="state{"" if img else " textonly"}" id="{sid}-s{j}">{body}<div class="t">{esc(it["title"])}</div>'
                          + (f'<div class="sub">{esc(it["subtitle"])}</div>' if it.get('subtitle') else '') + '</div>')
            if j:
                js += (f'tl.set("#{sid}-s{j - 1}",{{autoAlpha:0}},{j * share:.4f});'
                       f'tl.set("#{sid}-s{j}",{{autoAlpha:1}},{j * share:.4f});')
        inner = (f'<div class="panel">'
                 f'<div class="mask"><div class="slide" id="{sid}-in">{"".join(states)}</div></div></div>')
        style = BASE + (
            # Full-bleed white aperture: the footage is fully replaced, as in the reference.
            '#S .panel{position:absolute;inset:0;background:#fbfaf7}'
            '#S .mask{position:absolute;inset:0;overflow:hidden}'
            '#S .slide{position:absolute;inset:0}'
            '#S .state{position:absolute;inset:0;padding:260px 96px 520px;display:flex;flex-direction:column;'
            'align-items:center;justify-content:center;text-align:center;color:#141414;visibility:inherit}'
            '#S .state+.state{opacity:0;visibility:hidden}'
            '#S .media{width:100%;flex:1;min-height:0;max-height:820px;overflow:hidden;background:#efece4}'
            '#S .pic{width:100%;height:100%;object-fit:contain;display:block}'
            '#S .rule{width:120px;height:6px;background:#141414;margin-bottom:10px}'
            "#S .t{margin-top:44px;font:400 84px/1.0 'Instrument Serif',serif;letter-spacing:-.015em}"
            "#S .textonly .t{font-size:120px}"
            "#S .sub{margin-top:16px;font:500 30px/1.2 Inter,Arial,sans-serif;color:#77756f;letter-spacing:.14em;text-transform:uppercase}"
        )
        # Panel cuts in on one frame (as in the reference); only the content travels.
        js = (f'tl.fromTo("#{sid}-in",{{x:110}},{{x:0,duration:{min(1.2, share * .7):.3f},ease:"power3.out"}},0);'
              + js.replace('autoAlpha:1', 'autoAlpha:1,visibility:"visible"'))
    elif kind == 'chart':
        vals = ins['values']
        lo, hi = min(vals), max(vals)
        span_v = hi - lo
        lo, hi = lo - span_v * .08, hi + span_v * .08
        w, h, pad = 820, 700, 30
        n = len(vals)
        plot_w = w - 130
        step = (plot_w - pad) / n
        bars = []
        prev = vals[0] - (vals[1] - vals[0])

        def y(q):
            return pad + (h - 2 * pad) * (1 - (q - lo) / (hi - lo))
        for k, v in enumerate(vals):
            top, bot = min(y(prev), y(v)), max(y(prev), y(v))
            up = v >= prev
            x = pad + k * step + step * .18
            # Deterministic, varied wicks so the chart reads as data, not an icon.
            wick_t = 10 + (k * 37 % 23)
            wick_b = 8 + (k * 53 % 19)
            bars.append(f'<g class="cd"><line x1="{x + step * .32:.1f}" x2="{x + step * .32:.1f}" y1="{top - wick_t:.1f}" '
                        f'y2="{bot + wick_b:.1f}" stroke="{"#26c281" if up else "#f0435a"}" stroke-width="3"/>'
                        f'<rect x="{x:.1f}" y="{top:.1f}" width="{step * .64:.1f}" height="{max(6, bot - top):.1f}" rx="2" '
                        f'fill="{"#26c281" if up else "#f0435a"}"/></g>')
            prev = v
        ticks = []
        for g in range(5):
            q = lo + (hi - lo) * (g + .5) / 5
            ticks.append(f'<line x1="0" x2="{plot_w}" y1="{y(q):.1f}" y2="{y(q):.1f}" stroke="#ffffff12" stroke-width="2"/>'
                         f'<text x="{plot_w + 18}" y="{y(q) + 9:.1f}" class="ax">{q:,.0f}</text>')
        last = vals[-1]
        up_last = last >= vals[-2]
        col = '#26c281' if up_last else '#f0435a'
        price = (f'<line x1="0" x2="{plot_w}" y1="{y(last):.1f}" y2="{y(last):.1f}" stroke="{col}" stroke-width="2" stroke-dasharray="6 8"/>'
                 f'<rect x="{plot_w + 8}" y="{y(last) - 24:.1f}" width="118" height="48" rx="6" fill="{col}"/>'
                 f'<text x="{plot_w + 67}" y="{y(last) + 10:.1f}" class="px">{last:,.0f}</text>')
        inner = (f'<div class="dark"><div class="hdr"><b>1D</b><span>•</span>contoh data</div>'
                 f'<svg viewBox="0 0 {w} {h}" class="ch">{"".join(ticks)}{"".join(bars)}<g class="pr">{price}</g></svg>'
                 + (f'<div class="lbl" id="{sid}-l">{esc(ins["label"])}</div>' if ins.get('label') else '') + '</div>')
        style = BASE + (
            '#S .dark{position:absolute;inset:0;background:#07090b}'
            "#S .hdr{position:absolute;left:110px;top:330px;font:600 30px/1 Inter,Arial,sans-serif;color:#8b9096;letter-spacing:.06em;text-transform:uppercase}"
            '#S .hdr b{color:#e8eaec;margin-right:14px}#S .hdr span{margin-right:14px}'
            '#S .ch{position:absolute;left:110px;top:400px;width:860px;height:734px;overflow:visible}'
            "#S .ax{font:500 30px Inter,Arial,sans-serif;fill:#8a9097}"
            "#S .px{font:700 28px Inter,Arial,sans-serif;fill:#04110a;text-anchor:middle}"
            "#S .lbl{position:absolute;left:80px;right:80px;top:1140px;text-align:center;color:#fff;"
            "font:400 72px/1.05 'Instrument Serif',serif}"
        )
        js = (f'tl.from("#{sid} .cd",{{autoAlpha:0,y:30,duration:.22,ease:"power2.out",stagger:{min(.06, dur * .5 / n):.3f}}},.05);'
              f'tl.from("#{sid} .pr",{{autoAlpha:0,duration:.2}},{min(.05 + n * .06, dur * .6):.3f});'
              + (f'tl.from("#{sid}-l",{{autoAlpha:0,y:16,duration:.2}},.15);' if ins.get('label') else ''))
    elif kind == 'stat' and preset == 'ref02':
        inner = (f'<div class="panel">'
                 f'<div class="v" id="{sid}-v">{esc(ins["value"])}</div><div class="l" id="{sid}-l">{esc(ins["label"])}</div></div>')
        style = BASE + (
            '#S .panel{position:absolute;inset:0;background:#fbfaf7;padding-bottom:300px;'
            'display:flex;flex-direction:column;align-items:center;justify-content:center;color:#141414}'
            f"#S .v{{font:400 {size_line(ins['value'], 'serif', 880, 300, 80, tracking=-.03)}px/0.9 'Instrument Serif',serif;letter-spacing:-.03em}}"
            "#S .l{margin-top:30px;padding:0 60px;text-align:center;font:600 40px/1.2 Arial,sans-serif;color:#555}"
        )
        js = (f'tl.from("#{sid}-v",{{x:110,duration:.9,ease:"power3.out"}},0);'
              f'tl.from("#{sid}-l",{{autoAlpha:0,y:16,duration:.25}},.25);')
    elif kind == 'slide':
        img = images.get(id(ins))
        inner = (f'<div class="warm"><div class="mask"><div class="card" id="{sid}-c">'
                 + (f'<div class="media">{image_tag(img, "pic")}</div>' if img else '<div class="glyph"><i></i><i></i><i></i></div>')
                 + f'<div class="t" style="font-size:{size_wrap(ins["title"], "black", 520, 52, 34, 2, tracking=-.035)}px">{esc(ins["title"])}</div>'
                 + (f'<div class="sub">{esc(ins["subtitle"])}</div>' if ins.get('subtitle') else '') + '</div></div></div>')
        style = BASE + (
            '#S .warm{position:absolute;left:200px;right:200px;top:980px;height:560px;border-radius:30px;'
            'background:radial-gradient(ellipse at 40% 35%,#ffe6b8,#f4b46a 70%,#e8964d);box-shadow:0 26px 70px #0008}'
            '#S .mask{position:absolute;inset:0;overflow:hidden;border-radius:34px}'
            '#S .card{position:absolute;left:44px;right:44px;top:44px;padding:36px 40px;border-radius:24px;background:#fffdf7;'
            'box-shadow:0 24px 60px #8a4a1a55;text-align:left;color:#20140b}'
            '#S .media{height:220px;border-radius:16px;overflow:hidden;background:#f1e7d6}'
            '#S .pic{width:100%;height:100%;object-fit:cover;display:block}'
            '#S .glyph{display:flex;gap:14px;align-items:flex-end;height:150px}'
            '#S .glyph i{flex:1;border-radius:14px 14px 4px 4px;background:#f08a3c}'
            '#S .glyph i:nth-child(1){height:42%;opacity:.45}#S .glyph i:nth-child(2){height:68%;opacity:.7}#S .glyph i:nth-child(3){height:100%}'
            "#S .t{margin-top:26px;font:400 52px/1.02 'Archivo Black',sans-serif;letter-spacing:-.035em}"
            "#S .sub{margin-top:12px;font:600 28px/1.2 Inter,Arial,sans-serif;color:#7a5a3c}"
        )
        js = f'tl.fromTo("#{sid}-c",{{x:620}},{{x:0,duration:{min(1.0, dur * .6):.3f},ease:"power3.out"}},0);'
    else:  # ref03 floating cards: score, checklist, stat. Appear in one frame, then grow from top-centre.
        if kind == 'score':
            mx = ins.get('max', 10)
            f0, f1 = ins['from_value'], ins['to_value']
            places = 0 if all(float(v).is_integer() for v in (f0, f1, mx)) else 1
            fmt_max = f'{mx:g}'
            body = (f'<div class="row"><div><div class="t">{esc(ins["label"])}</div><div class="hint">skala 0–{fmt_max}</div></div>'
                    f'<div class="val"><span id="{sid}-n">{f0:.{places}f}</span><small>/{fmt_max}</small></div></div>'
                    f'<div class="track"><b id="{sid}-d" style="left:{100 * f0 / mx:.2f}%"></b></div>'
                    '<div class="ticks"><span>0</span><span>' + f'{mx / 2:g}' + f'</span><span>{fmt_max}</span></div>')
            js = (f'(function(){{const el=document.querySelector("#{sid}-n");const o={{v:{f0}}};'
                  f'tl.to(o,{{v:{f1},duration:{min(1.1, dur * .5):.3f},ease:"power2.inOut",onUpdate:function(){{el.textContent=o.v.toFixed({places});}}}},.35);}})();'
                  f'tl.to("#{sid}-d",{{left:"{100 * f1 / mx:.2f}%",duration:{min(1.1, dur * .5):.3f},ease:"power2.inOut"}},.35);')
        elif kind == 'checklist':
            n = len(ins['items'])
            # One item size for the whole card, from real glyph widths: 1 line if it fits, else 2.
            item_px = min(size_wrap(x, 'inter-bold', 460, 40, 28, 2) for x in ins['items'])
            title_px = size_wrap(ins['title'], 'inter-bold', 540, 42, 30, 2, tracking=-.02)
            rows = sum(line_count(x, advances(x, 'inter-bold'), item_px, 460) for x in ins['items'])
            title_rows = line_count(ins['title'], advances(ins['title'], 'inter-bold', tracking=-.02), title_px, 540)
            height = 76 + title_rows * title_px * 1.1 + n * 22 + rows * max(52, item_px * 1.15)
            # The card grows 16% from its top edge; keep the grown card clear of the CTA band.
            card_top = int(min(1010, 1640 - height * 1.16))
            body = (f'<div class="t" style="font-size:{title_px}px">{esc(ins["title"])}</div>' + ''.join(
                f'<div class="it" id="{sid}-i{j}" style="font-size:{item_px}px"><span class="box"><svg viewBox="0 0 24 24"><path d="M5 12.5l4.2 4.2L19 7"/></svg></span>{esc(x)}</div>'
                for j, x in enumerate(ins['items'])))
            span = dur * .7
            for j in range(n):
                at = .35 + j * (span - .35) / max(n, 1)
                js += (f'tl.from("#{sid}-i{j}",{{autoAlpha:0,x:-24,duration:.22,ease:"power2.out"}},{at:.3f});'
                       f'tl.from("#{sid}-i{j} .box",{{scale:0,duration:.24,ease:"back.out(2.4)"}},{at + .04:.3f});')
        else:
            body = (f'<div class="sv" style="font-size:{size_line(ins["value"], "black", 540, 180, 50, tracking=-.05)}px">'
                    f'{esc(ins["value"])}</div><div class="hint big">{esc(ins["label"])}</div>')
        top = card_top if kind == 'checklist' else 1010
        inner = f'<div class="card" id="{sid}-c" style="top:{top}px">{body}</div>'
        style = BASE + (
            '#S .card{position:absolute;left:220px;right:220px;top:1010px;padding:38px 42px;border-radius:28px;'
            'background:#fff;color:#111;transform-origin:50% 0%;box-shadow:0 28px 70px #0007,0 2px 0 #0001}'
            "#S .t{font:700 50px/1.1 Inter,Arial,sans-serif;letter-spacing:-.02em}"
            "#S .hint{font:500 30px/1.2 Inter,Arial,sans-serif;color:#9a8f86;margin-top:8px}"
            '#S .hint.big{font-size:38px;color:#555;text-align:center}'
            '#S .row{display:flex;justify-content:space-between;align-items:flex-start;gap:24px}'
            "#S .val{font:900 80px/1 Inter,Arial,sans-serif;color:#e1574d;letter-spacing:-.04em;white-space:nowrap}"
            '#S .val small{font-size:.5em;color:#e1574d99}'
            '#S .track{position:relative;margin-top:44px;height:22px;border-radius:22px;'
            'background:linear-gradient(90deg,#9fe6dd,#fff0a6 55%,#e3e3e3)}'
            '#S .track b{position:absolute;top:50%;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;'
            'background:#e1574d;box-shadow:0 0 0 7px #fff,0 6px 16px #0004}'
            "#S .ticks{display:flex;justify-content:space-between;margin-top:18px;font:600 28px/1 Arial,sans-serif;color:#777}"
            '#S .it{display:flex;align-items:center;gap:20px;margin-top:22px;font:700 40px/1.15 Inter,Arial,sans-serif;color:#222}'
            '#S .box{flex:none;width:52px;height:52px;border-radius:14px;background:#2ecc71;display:grid;place-items:center}'
            '#S .box svg{width:36px;height:36px;fill:none;stroke:#fff;stroke-width:3.4;stroke-linecap:round;stroke-linejoin:round}'
            "#S .sv{font:400 220px/0.95 'Archivo Black',sans-serif;letter-spacing:-.05em;text-align:center;color:#111}"
        )
        js = (f'tl.fromTo("#{sid}-c",{{scale:1}},{{scale:1.16,duration:{min(1.1, dur * .45):.3f},ease:"power2.inOut"}},.12);'
              + js)
    out = min(.12, dur * .1)
    return comp(sid, dur, inner, style, js)


def host(sid, start, dur, track):
    return (f'<div id="host-{sid}" class="clip" data-composition-id="{sid}" data-composition-src="compositions/{sid}.html" '
            f'data-start="{start:.9f}" data-duration="{dur:.9f}" data-width="1080" data-height="1920" '
            f'data-track-index="{track}"></div>')


def write_layers(dest: Path, scene, seconds):
    """Write motion compositions; return host markup. Images are copied into assets."""
    hosts = []
    preset = scene.get('preset', 'ref01')
    images = {}
    if preset in INSERT_KINDS:
        n = 0
        for ins in scene['inserts']:
            for holder in [ins, *(ins.get('items') or [])]:
                src = holder.get('image') if isinstance(holder, dict) else None
                if src:
                    n += 1
                    name = f'insert-{n:02}{Path(src).suffix.lower()}'
                    shutil.copyfile(src, dest / 'assets' / name)
                    images[id(holder)] = f'assets/{name}'
        for k, ins in enumerate(scene['inserts']):
            sid = f'insert-{k + 1}'
            (dest / 'compositions' / f'{sid}.html').write_text(insert_template(sid, ins, preset, images), encoding='utf-8')
            hosts.append(host(sid, ins['from'] / FPS, (ins['to'] - ins['from']) / FPS, 3))
        if scene['captions'] or scene.get('cta'):
            # Not named "captions": Studio reserves that for its own caption track.
            (dest / 'compositions/phrases.html').write_text(captions_template('phrases', scene, seconds), encoding='utf-8')
            hosts.append(host('phrases', 0, seconds, 5))
    if scene.get('pops'):
        (dest / 'compositions/pops.html').write_text(pops_template('pops', scene, seconds), encoding='utf-8')
        hosts.append(host('pops', 0, seconds, 7))
    hook = scene.get('hook')
    if hook:
        (dest / 'compositions/hook.html').write_text(hook_template('hook', hook, preset), encoding='utf-8')
        hosts.append(host('hook', hook['frm'] / FPS, (hook['end'] - hook['frm']) / FPS, 6))
    return hosts


FONT_FACES = (
    "@font-face{font-family:'Instrument Serif';src:url('assets/fonts/InstrumentSerif-Regular.ttf') format('truetype');font-style:normal;font-display:block}"
    "@font-face{font-family:'Instrument Serif';src:url('assets/fonts/InstrumentSerif-Italic.ttf') format('truetype');font-style:italic;font-display:block}"
    "@font-face{font-family:'Archivo Black';src:url('assets/fonts/ArchivoBlack-Regular.ttf') format('truetype');font-display:block}"
    "@font-face{font-family:'Inter';src:url('assets/fonts/Inter-VF.ttf') format('truetype');font-weight:100 900;font-display:block}"
)
