"""Frame-budgeted REF-01 motion; no model-provided code or keyframes."""
FPS = 30
MIN_PANEL = 24
MIN_KEY = 12
KEY_HOLD = 7


def seconds(frames):
    return f'{frames / FPS:.8f}'


def tween(sel, start, length, before, after):
    return (f'tl.fromTo("{sel}",{{{before}}},'
            f'{{{after},duration:{seconds(length)}}},{seconds(start)});')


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
    for j,c in enumerate(c for c in scene['type'] if start <= c['from'] < stop):
        rel,hit,end = (c[key]-start for key in ('from','hit','to'))
        ident=f'#{sid}-type-{j}'
        if not (index==0 and j==0 and rel==0):
            anim.append(f'tl.set("{ident}",{{opacity:1}},{seconds(rel)});')
            anim.append(tween(ident+'-line',rel,min(7,end-rel-KEY_HOLD),
                'y:18,clipPath:"inset(0 100% 0 0)"',
                'y:0,clipPath:"inset(0 0% 0 0)",ease:"power2.out"'))
        anim.append(tween(ident+'-key',hit,min(8,end-hit-KEY_HOLD),
            'y:28,scale:.95,clipPath:"inset(0 0 100% 0)",opacity:0',
            'y:0,scale:1,clipPath:"inset(0 0 0% 0)",opacity:1,ease:"power3.out"'))
        anim.append(f'tl.set("{ident}",{{opacity:0}},{seconds(end)});')
    return anim
