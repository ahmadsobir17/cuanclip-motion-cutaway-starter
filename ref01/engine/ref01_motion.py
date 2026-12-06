"""Frame-budgeted REF-01 motion; no model-provided code or keyframes."""
FPS = 30
MIN_PANEL = 24
MIN_KEY = 12
KEY_HOLD = 7
ICON_NAMES = ('banknote', 'coins')
MIN_ICON = 12


def seconds(frames):
    return f'{frames / FPS:.8f}'


def tween(sel, start, length, before, after):
    return (f'tl.fromTo("{sel}",{{{before}}},'
            f'{{{after},duration:{seconds(length)}}},{seconds(start)});')


def beat_blocks(scene, index):
    """The same identifiers and type blocks drive both GSAP and markup."""
    beat = scene['picture'][index]
    start, stop = beat['from'], beat['to']
    sid = f'beat-{index+1}'
    plain = under = 0
    for block in scene['type']:
        if not start <= block['from'] < stop:
            continue
        if block.get('mode') == 'under':
            yield (f'{sid}-under-{under}' if under else f'{sid}-under'), block
            under += 1
        else:
            yield f'{sid}-type-{plain}', block
            plain += 1


def beat_icons(scene, index):
    """Stable HTML ids, icon specs, and beat-local frame ranges."""
    start = scene['picture'][index]['from']
    for ident, block in beat_blocks(scene, index):
        if block.get('mode') == 'under':
            for i, word in enumerate(block['words']):
                if 'icon' in word:
                    yield f'{ident}-w{i}-icon', word['icon'], word['at']-start, word['end']-start
        elif 'icon' in block:
            yield f'{ident}-icon', block['icon'], block['hit']-start, block['to']-start


def icon_motion(ident, at, until):
    """Fast rise and settle, brief hold, fade inside the word's own window."""
    sel = f'#{ident}'
    end = min(at+21, until)
    return [tween(sel, at, 7, 'y:20,scale:.56,rotation:-19',
                  'y:0,scale:1,rotation:0,ease:"back.out(1.65)"'),
            tween(sel, at, 3, 'opacity:0', 'opacity:1,ease:"power2.out"'),
            f'tl.to("{sel}",{{opacity:0,y:-12,duration:{seconds(4)},ease:"power1.in"}},{seconds(end-4)});']


def beat_motion(scene, index):
    beat = scene['picture'][index]
    start, stop = beat['from'], beat['to']
    mode = beat['mode']
    size = stop-start
    sid = f'beat-{index+1}'
    anim = []
    if mode != 'speaker':
        # The base speaker track keeps playing underneath; reveal only the cutaway.
        # Symmetric clip mask echoes the reference's fixed aperture without a Before panel.
        enter = min(12, size//4)
        closed = 'clipPath:"inset(50% 0% 50% 0% round 24px)"'
        opened = 'clipPath:"inset(0% 0% 0% 0% round 0px)"'
        if index > 0 and scene['picture'][index-1]['mode'] == 'speaker':
            anim.append(tween(f'#{sid}',0,enter,
                closed, opened+',ease:"power1.inOut"'))
        if index+1 < len(scene['picture']) and scene['picture'][index+1]['mode'] == 'speaker':
            anim.append(tween(f'#{sid}',size-enter,enter,
                opened, closed+',ease:"power1.inOut",immediateRender:false'))
        settle = min(14, max(6, size//4))
        first = min(12, max(2, round(size*(.115 if mode=='chat' else .08))))
        # Preserve cadence on a longer beat, but shorten spacing to leave a visible hold.
        second = min(size - enter - settle - 4,
                     max(first+3, round(size*(.61 if mode=='chat' else .38))))
        rotations = (5,-7) if mode=='chat' else (-10,8)
        for selector,f,rotation in zip(('#prop-a','#prop-b'),(first,second),rotations):
            anim.append(tween(selector,f,settle,'y:54,scale:.89,rotation:0,opacity:0',
                f'y:0,scale:1,rotation:{rotation},opacity:1,ease:"power3.out"'))
    for block_id,c in beat_blocks(scene,index):
        if c.get('mode')=='under':
            lines=[dict(l, at=max(0,l['at']-start), end=max(0,l['end']-start),
                        kick_at=(None if l.get('kick_at') is None else max(0,l['kick_at']-start))) for l in c['words']]
            anim.extend(under_motion(block_id, lines))
            continue
        rel,hit,end = (c[key]-start for key in ('from','hit','to'))
        ident=f'#{block_id}'
        if not (index==0 and rel==0):
            anim.append(f'tl.set("{ident}",{{opacity:1}},{seconds(rel)});')
            anim.append(tween(ident+'-line',rel,min(7,end-rel-KEY_HOLD),
                'y:18,clipPath:"inset(0 100% 0 0)"',
                'y:0,clipPath:"inset(0 0% 0 0)",ease:"power2.out"'))
        anim.append(tween(ident+'-key',hit,min(8,end-hit-KEY_HOLD),
            'y:28,scale:.95,clipPath:"inset(0 0 100% 0)",opacity:0',
            'y:0,scale:1,clipPath:"inset(0 0 0% 0)",opacity:1,ease:"power3.out"'))
        anim.append(f'tl.set("{ident}",{{opacity:0}},{seconds(end)});')
    for ident, _, at, until in beat_icons(scene, index):
        anim.extend(icon_motion(ident, at, until))
    return anim

def under_motion(key_id, lines):
    """Per-word timeline for a behind-speaker type block.

    Each word slams in (drop + scale collapse + deblur) and then settles into a
    shallow tilt it keeps until it exits, so stacked lines read as a hard-edged
    block instead of floating single words. Words share one screen position; the
    plan stacks them with `dy` and staggers their timing.
    """
    out = [f'tl.set("#{key_id}",{{opacity:1}},0);']
    for i, ln in enumerate(lines):
        sel = f'#{key_id}-w{i}'
        rot = ln["rot"]
        dur = ln.get('pop', 6)
        # Slam past the target then settle: reads as impact, not a fade.
        out.append(f'tl.set("{sel}",{{opacity:0, y:"0.55em", rotate:{rot * 3}, scale:1.5, filter:"blur(14px)"}},{seconds(ln["at"])});')
        out.append(tween(sel, ln['at'], dur,
                         f'y:"0.55em",rotate:{rot * 3},scale:1.5,opacity:1,filter:"blur(14px)"',
                         f'y:"0em",rotate:{rot},scale:.94,opacity:1,filter:"blur(0px)",ease:"expo.out"'))
        # Overshoot back to rest keeps the landing visible after the slam.
        out.append(f'tl.to("{sel}",{{scale:1,duration:{seconds(3)},ease:"power2.out"}},{seconds(ln["at"] + dur)});')
        if ln.get('x0'):
            out.append(tween(sel, ln['at'], max(2, ln['end'] - ln['at']),
                             f'x:"{ln["x0"]}px"', f'x:"{ln.get("x1", 0)}px",ease:"power2.out"'))
        if ln.get('kick_at') is not None:
            out.append(f'tl.to("{sel}",{{scale:1.16,duration:{seconds(3)},ease:"power2.out"}},{seconds(ln["kick_at"])});')
            out.append(f'tl.to("{sel}",{{scale:1,duration:{seconds(4)},ease:"power1.inOut"}},{seconds(ln["kick_at"]+3)});')
        out.append(f'tl.to("{sel}",{{opacity:0,duration:{seconds(3)},ease:"power1.in"}},{seconds(ln["end"])});')
    return out
