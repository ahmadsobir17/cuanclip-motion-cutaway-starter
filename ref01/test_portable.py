import json, subprocess as sp, sys, tempfile, unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

needs_numpy = unittest.skipUnless(find_spec('numpy'), 'requires numpy (ref01/requirements/openmotion.txt)')

KIT=Path(__file__).resolve().parent

def cli(*args):
    return sp.run([sys.executable, str(KIT/'kit.py'), *map(str,args)], text=True, capture_output=True)

class Portable(unittest.TestCase):
    def test_remote_requests_are_single_source_and_validate_download(self):
        from kit import classify, intake
        self.assertEqual(classify('https://youtu.be/abcdefghijk?list=PLfoo'),('youtube','https://www.youtube.com/watch?v=abcdefghijk'))
        self.assertEqual(classify('https://drive.google.com/file/d/abcdefghi/view?resourcekey=0-ABC'),('drive','https://drive.google.com/file/d/abcdefghi/view?resourcekey=0-ABC'))
        with tempfile.TemporaryDirectory() as t:
            job=Path(t)/'job'; source=Path(t)/'movie.mp4'
            sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=120x80:r=30','-f','lavfi','-i','sine','-t','1','-c:v','libx264','-c:a','aac',str(source)],check=True)
            def fake(kind,url,dest): dest.write_bytes(source.read_bytes())
            for kind,url in [('youtube','https://youtu.be/abcdefghijk'),('drive','https://drive.google.com/file/d/abcdefghi/view')]:
                with patch('kit.download',side_effect=fake) as mock:
                    intake(url,job/kind,True)
                    self.assertEqual(mock.call_args.args[0],kind)
                    self.assertEqual(json.loads((job/kind/'source.json').read_text())['path'],'source.mp4')
                    self.assertEqual((job/kind/'source.mp4').read_bytes(),source.read_bytes())

    def test_scene_and_all_bundled_sfx_integrity(self):
        from kit import read_json
        from ref01 import BANK, validate_scene
        from sfx import COUNTS, sha
        from collections import Counter
        cat=read_json(BANK/'catalog.json'); self.assertEqual(dict(Counter(c['pack'] for c in cat)),COUNTS)
        self.assertEqual({c['path'] for c in cat},{p.relative_to(BANK).as_posix() for p in BANK.rglob('*.ogg')})
        for asset in cat:
            self.assertEqual(asset['license'],'CC0-1.0')
            self.assertEqual(sha(BANK/asset['path']),asset['sha256'])
        scene=read_json(KIT/'examples/clip-ref01.json')['ref01']
        self.assertEqual(validate_scene(scene,120)['frames'],120)
        scene['type'][0]['to']=42
        with self.assertRaises(ValueError): validate_scene(scene,120)

    def test_short_chat_keeps_both_motion_events_inside_the_beat(self):
        import re
        import kit  # Configures the portable engine path, with no render dependencies.
        from ref01 import validate_scene
        from ref01_motion import beat_motion
        scene=validate_scene(json.loads((KIT/'examples/clip-ref01.json').read_text())['ref01'],120)
        anim='\n'.join(beat_motion(scene,1))
        for selector in ('#beat-2', '#prop-a', '#prop-b'):
            self.assertIn(f'tl.fromTo("{selector}"',anim)
        mask=[row for row in anim.splitlines() if 'tl.fromTo("#beat-2"' in row]
        self.assertEqual(len(mask),2)
        self.assertTrue(all('inset(50% 0% 50% 0%' in row and 'opacity' not in row for row in mask),mask)
        def tween(name):
            row=next(x for x in anim.splitlines() if f'tl.fromTo("{name}"' in x)
            return float(re.search(r'duration:([\d.]+)',row)[1]),float(re.search(r',([\d.]+)\);$',row)[1])
        a, start_a=tween('#prop-a'); b,start_b=tween('#prop-b')
        self.assertLess(start_a,start_b)
        self.assertLess(a+start_a,44/30)
        self.assertLess(b+start_b,42/30)
        self.assertGreater(b,0.1)

    def test_scene_validator_rejects_unreadable_windows(self):
        import kit
        from ref01 import validate_scene
        for scene,n,message in [
            ({'picture':[{'from':0,'to':15,'mode':'chat'}],'type':[]},15,'cutaway'),
            ({'picture':[{'from':0,'to':30,'mode':'speaker'}],
              'type':[{'from':0,'hit':28,'to':30,'y':500,'key':'BACA','setup':''}]},30,'keyword')]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError,message):
                validate_scene(scene,n)

    def test_under_type_requires_occlude_and_sized_render(self):
        import kit
        from ref01 import validate_scene
        words=[{'at':2,'end':10,'text':'BAYARANNYA','rot':-7}]
        base={'from':0,'hit':2,'to':20,'y':433,'key':'BAYARANNYA','setup':'',
              'mode':'under','occlude':True,'words':words}
        scene=validate_scene({'picture':[{'from':0,'to':40,'mode':'speaker'}],'type':[base]},40)
        self.assertEqual(scene['type'][0]['y'],433)
        # under blocks must carry occlude; without it the text has no speaker layer to pass behind
        with self.assertRaisesRegex(ValueError,'occlude'):
            validate_scene({'picture':[{'from':0,'to':40,'mode':'speaker'}],
                            'type':[dict(base,occlude=False)]},40)
        # an under block may sit below the 360..990 window that plain typography is held to
        self.assertGreater(validate_scene({'picture':[{'from':0,'to':40,'mode':'speaker'}],
                                           'type':[dict(base,y=1200)]},40)['type'][0]['y'],990)
        for bad in ({'at':2,'end':10,'text':'','rot':0},
                    {'at':10,'end':2,'text':'X','rot':0}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_scene({'picture':[{'from':0,'to':40,'mode':'speaker'}],
                                'type':[dict(base,words=[bad])]},40)

    def test_under_word_rejects_non_numeric_or_non_finite_x_offsets(self):
        import kit
        from ref01 import validate_scene
        picture = [{'from':0,'to':30,'mode':'speaker'}]
        block = {'from':0,'hit':2,'to':20,'y':433,'key':'BAYAR','setup':'',
                 'mode':'under','occlude':True}
        word = {'at':2,'end':16,'text':'BAYAR','rot':0}
        for field in ('x0','x1'):
            for value in (False, True, '12', {}, None, float('nan'), float('inf'), -float('inf')):
                with self.subTest(field=field,value=value), self.assertRaisesRegex(ValueError,field):
                    words = [dict(word, **{field:value})]
                    validate_scene({'picture':picture,'type':[dict(block,words=words)]},30)

    def test_under_motion_keeps_numeric_x_offsets(self):
        import kit
        from ref01 import validate_scene
        from ref01_motion import beat_motion
        picture = [{'from':0,'to':30,'mode':'speaker'}]
        for x0,x1 in ((24,-12.5),(-16.25,8)):
            with self.subTest(x0=x0,x1=x1):
                words = [{'at':2,'end':16,'text':'BAYAR','rot':0,'x0':x0,'x1':x1}]
                block = {'from':0,'hit':2,'to':20,'y':433,'key':'BAYAR','setup':'',
                         'mode':'under','occlude':True,'words':words}
                scene = validate_scene({'picture':picture,'type':[block]},30)
                offset = next(row for row in beat_motion(scene,0) if 'x:"' in row)
                self.assertIn(f'{{x:"{x0}px"}},{{x:"{x1}px",',offset)

    def test_under_motion_offsets_words_to_the_beat(self):
        import re
        import kit
        from ref01 import validate_scene
        from ref01_motion import beat_motion
        beats=[{'from':0,'to':30,'mode':'speaker'},{'from':30,'to':90,'mode':'speaker'}]
        text=[{'from':30,'hit':36,'to':80,'y':433,'key':'BAYARANNYA','setup':'','mode':'under',
               'occlude':True,'size':168,
               'words':[{'at':36,'end':50,'text':'BAYARANNYA','rot':-7},
                        {'at':52,'end':70,'text':'SIMPLE','rot':4}]}]
        anim='\n'.join(beat_motion(validate_scene({'picture':beats,'type':text},90),1))
        # beat-local: the first word lands 6 frames into the beat, not at frame 36 of the timeline
        first=next(x for x in anim.splitlines() if 'tl.fromTo("#beat-2-under-w0"' in x)
        self.assertIn('0.20000000',first)
        self.assertIn('tl.set("#beat-2-under",{opacity:1},0)',anim)
        self.assertIn('filter:"blur(0px)"',anim)

    @needs_numpy
    def test_overlapping_under_words_paint_below_plain_type(self):
        import re
        import kit
        from build_studio import beat_template
        from ref01 import validate_scene
        picture = [{'from':0,'to':80,'mode':'speaker'}]
        plain = {'from':0,'hit':2,'to':20,'y':420,'key':'DEPAN','setup':''}
        under = {'from':20,'hit':22,'to':40,'y':475,'key':'BELAKANG','setup':'',
                 'mode':'under','occlude':True,
                 'words':[{'at':10,'end':34,'text':'BELAKANG','rot':0}]}
        # Legacy under-word ranges may overlap the preceding plain block.
        text = [plain,under,dict(plain, **{'from':40,'hit':42,'to':60}),
                dict(under, **{'from':60,'hit':62,'to':80,
                               'words':[dict(under['words'][0],at=50,end=74)]})]
        markup = beat_template('beat-1',validate_scene({'picture':picture,'type':text},80),0)
        ids = re.findall(r'<div id="([\w-]+)" class="(?:under|type)"',markup)
        self.assertEqual(ids,['beat-1-under','beat-1-under-1','beat-1-type-0','beat-1-type-1'])
        for ident in ids:
            self.assertIn(f'tl.set("#{ident}"',markup)

    @needs_numpy
    def test_icon_shares_its_keyword_or_word_start_on_nonzero_beat(self):
        import re
        import kit
        from build_studio import beat_template
        from ref01 import validate_scene
        beat = [{'from':0,'to':30,'mode':'speaker'},{'from':30,'to':96,'mode':'speaker'}]
        note = {'name':'banknote','x':135,'y':380,'size':112}
        coin = dict(note, name='coins', x=487, y=455, size=92)
        under = {'from':30,'hit':36,'to':56,'y':420,'key':'BAYAR','setup':'',
                 'mode':'under','occlude':True,
                 'words':[{'at':37,'end':50,'text':'BAYAR','rot':0,'icon':note}]}
        plain = {'from':56,'hit':62,'to':88,'y':445,'key':'KOIN','setup':'','icon':coin}
        markup = beat_template('beat-2',validate_scene({'picture':beat,'type':[under,plain]},96),1)
        # Short word ends at local frame 20; the longer plain icon is capped at 32+21.
        for suffix, frame, end, config in [('under-w0-icon',7,20,note),('type-0-icon',32,53,coin)]:
            ident = f'beat-2-{suffix}'
            self.assertRegex(markup,rf'<[^>]+id="{ident}"[^>]*left:{config["x"]}px;top:{config["y"]}px;')
            self.assertRegex(markup,rf'tl\.fromTo\("#{ident}"[^;]+,{frame/30:.8f}\);')
            fades = re.findall(rf'tl\.to\("#{ident}",\{{opacity:0,[^;]+duration:([\d.]+),[^;]+\}},([\d.]+)\);',markup)
            self.assertEqual(fades,[(f'{4/30:.8f}',f'{(end-4)/30:.8f}')],ident)
            self.assertEqual(len(re.findall(rf'id="{ident}"',markup)),1)

    @needs_numpy
    def test_two_under_blocks_in_one_beat_keep_distinct_icon_ids(self):
        import re
        import kit
        from build_studio import beat_template
        from ref01 import validate_scene
        beat = [{'from':0,'to':72,'mode':'speaker'}]
        note = {'name':'banknote','x':135,'y':380,'size':112}
        first = {'from':0,'hit':2,'to':30,'y':420,'key':'BAYAR','setup':'',
                 'mode':'under','occlude':True,
                 'words':[{'at':2,'end':25,'text':'BAYAR','rot':0,'icon':note}]}
        second = dict(first, **{'from':34,'hit':35,'to':61,
                                'words':[dict(first['words'][0], at=35, end=56)]})
        markup = beat_template('beat-1',validate_scene({'picture':beat,'type':[first,second]},72),0)
        ids = re.findall(r'id="([\w-]+-icon)"',markup)
        self.assertEqual(len(ids),2)
        self.assertEqual(len(set(ids)),2)
        for ident in ids:
            self.assertIn(f'tl.fromTo("#{ident}"',markup)

    def test_icon_rejects_unknown_art_unsafe_placement_or_short_word(self):
        import kit
        from ref01 import validate_scene
        beat = [{'from':0,'to':72,'mode':'speaker'}]
        note = {'name':'banknote','x':135,'y':380,'size':112}
        word = {'at':12,'end':29,'text':'ONSET','rot':0,'icon':note}
        block = {'from':10,'hit':12,'to':30,'y':420,'key':'ONSET','setup':'',
                 'mode':'under','occlude':True}
        for candidate in (dict(word,icon=dict(note,name='external.svg')),
                          dict(word,icon=dict(note,x=1010)),
                          dict(word,icon=None), dict(word,end=22), dict(word,end=33), dict(word,at=9)):
            with self.subTest(candidate=candidate), self.assertRaisesRegex(ValueError,'icon'):
                validate_scene({'picture':beat,'type':[dict(block,words=[candidate])]},72)

    @needs_numpy
    def test_under_type_emits_font_size_from_plan(self):
        import re
        import kit
        import build_studio
        scene={'fps':30,'frames':30,'picture':[{'from':0,'to':30,'mode':'speaker'}],
               'type':[{'from':0,'hit':2,'to':20,'y':433,'key':'BAYARANNYA','setup':'',
                        'mode':'under','occlude':True,'size':168,
                        'words':[{'at':2,'end':12,'text':'BAYARANNYA','rot':-7}]}]}
        markup=build_studio.beat_template('beat-1',scene,0)
        # without this the word inherited Chrome's 16px default and vanished at 1080x1920
        self.assertIn('font-size:168px',markup)
        sizes=[int(s) for s in re.findall(r'font-size:(\d+)px',markup)]
        self.assertIn(168,sizes)
        self.assertTrue(all(s<=168 for s in sizes),sizes)

    @needs_numpy
    def test_matte_frame_packing_keeps_red_and_blue_apart(self):
        import numpy as np
        import kit
        import subject_matte
        # ffmpeg delivers bgr24; feeding those bytes to a -pix_fmt rgba encoder
        # swapped R and B and turned the speaker's face blue.
        bgr=np.zeros((2,2,3),np.uint8); bgr[...,0]=10; bgr[...,1]=20; bgr[...,2]=30
        alpha=np.full((2,2),255,np.uint8)
        frame=np.frombuffer(subject_matte.pack_rgba(bgr,alpha),np.uint8).reshape(2,2,4)
        self.assertEqual(tuple(frame[0,0]), (30,20,10,255))

    @needs_numpy
    def test_under_words_can_stack_and_slam(self):
        import kit
        import build_studio
        from ref01 import validate_scene
        from ref01_motion import beat_motion
        # two lines share the anchor and are separated only by dy, so the block reads
        # as stacked type instead of words replacing each other one at a time
        text=[{'from':0,'hit':2,'to':40,'y':420,'key':'BAYARANNYA','setup':'','mode':'under',
               'occlude':True,'size':176,
               'words':[{'at':2,'end':20,'text':'BAYARANNYA','rot':-4,'dy':0},
                        {'at':12,'end':40,'text':'SEPERTI','rot':3,'dy':-0.8,'pop':4}]}]
        scene=validate_scene({'picture':[{'from':0,'to':40,'mode':'speaker'}],'type':text},40)
        markup=build_studio.beat_template('beat-1',scene,0)
        self.assertIn('top:0.00em',markup)
        self.assertIn('top:-0.80em',markup)
        anim='\n'.join(beat_motion(scene,0))
        # the slam starts oversized and blurred, then lands on plan's rotation
        self.assertIn('scale:1.5',anim)
        self.assertIn('blur(14px)',anim)
        self.assertIn('rotate:-12',anim)   # rot*3 overshoot for rot=-4

    def test_bundled_under_example_stays_valid(self):
        import kit
        from ref01 import validate_scene
        plan=json.loads((KIT/'examples/clip-ref01-under.json').read_text())
        scene=validate_scene(plan['ref01'],120)
        block=scene['type'][0]
        # the example is the only in-repo reference for the under contract
        self.assertEqual((block['mode'],block['occlude'],block['size']),('under',True,168))
        self.assertTrue(200<=block['y']<=1500,block['y'])

    def test_board_focus_example_reframes_without_retiming(self):
        base_path = KIT/'examples/clip-ref01.json'
        focus_path = KIT/'examples/clip-ref01-board-focus.json'
        base, focus = (json.loads(p.read_text()) for p in (base_path, focus_path))

        def source_frames(plan):
            return [f for cut in plan['cuts'] for f in range(cut['in_frame'], cut['out_frame'])]

        self.assertEqual(source_frames(focus), source_frames(base))
        self.assertEqual([(c['in_frame'], c['out_frame'], c['crop_x']) for c in focus['cuts']],
                         [(0, 12, .5), (12, 34, .68), (34, 120, .5)])
        self.assertEqual(focus['ref01']['picture'], base['ref01']['picture'])
        self.assertEqual(focus['ref01']['type'], [dict(base['ref01']['type'][0], y=445),
                                                *base['ref01']['type'][1:]])
        self.assertEqual(focus['sfx'], base['sfx'])

        with tempfile.TemporaryDirectory() as t:
            job = Path(t)/'job'
            intake = cli('intake', KIT.parent/'demo/ref01-source.mp4', job)
            self.assertEqual(intake.returncode, 0, intake.stderr)
            for plan in (base_path, focus_path):
                with self.subTest(plan=plan.name):
                    check = cli('check', job, plan)
                    self.assertEqual(check.returncode, 0, check.stderr)
                    self.assertEqual(json.loads(check.stdout),
                                     dict(status='plan-valid', style='ref01', fps=30,
                                          frames=120, beats=3, keywords=3, sfx=1))

    def test_local_intake_and_multiple_frame_accurate_cuts(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); source=root/'input test.mp4'; job=root/'job test'
            sp.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=320x240:r=30','-f','lavfi','-i','sine=440:sample_rate=48000','-t','3','-c:v','libx264','-c:a','aac',str(source)],check=True)
            r=cli('intake',source,job); self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(Path(json.loads((job/'source.json').read_text())['path']), source)
            job_plan=job/'clip.json'
            job_plan.write_text(json.dumps({'schema':1,'style':'clean','cuts':[{'in_frame':0,'out_frame':24},{'in_frame':36,'out_frame':72}]}))
            before=set(job.iterdir())
            check=cli('check',job,job_plan); self.assertEqual(check.returncode,0,check.stderr)
            self.assertEqual(json.loads(check.stdout)['frames'],60)
            self.assertEqual(set(job.iterdir()),before)
            result=job/'preview.mp4'; r=cli('render',job,job_plan,result); self.assertEqual(r.returncode,0,r.stderr)
            out=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(result)]))['streams']
            self.assertEqual((out[0]['width'],out[0]['height'],out[0]['nb_read_frames'],out[1]['codec_type']),(1080,1920,'60','audio'))
            self.assertNotEqual(cli('render',job,job_plan,result).returncode,0)
            self.assertEqual(cli('intake',source,job).returncode,1)

    def test_missing_style_does_not_default_to_clean(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); source=root/'input.mp4'; job=root/'job'; plan=root/'plan.json'; out=root/'output.mp4'
            sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=120x80:r=30','-f','lavfi','-i','sine','-t','1','-c:v','libx264','-c:a','aac',str(source)],check=True)
            r=cli('intake',source,job); self.assertEqual(r.returncode,0,r.stderr)
            plan.write_text(json.dumps({'schema':1,'cuts':[{'in_frame':0,'out_frame':24}]}))
            for args in [('check',job,plan),('render',job,plan,out)]:
                with self.subTest(command=args[0]):
                    r=cli(*args)
                    self.assertEqual(r.returncode,1,r.stdout)
                    self.assertIn('Explicit style required',r.stderr)
            self.assertFalse(out.exists())

    def test_ref01_requires_explicit_scene_even_with_transcript(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); source=root/'input.mp4'; job=root/'job'; plan=root/'plan.json'; out=root/'output.mp4'
            sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=120x80:r=30','-f','lavfi','-i','sine','-t','1','-c:v','libx264','-c:a','aac',str(source)],check=True)
            r=cli('intake',source,job); self.assertEqual(r.returncode,0,r.stderr)
            info=json.loads((job/'source.json').read_text())
            (job/'transcript.json').write_text(json.dumps({
                'schema':1,'source':info['path'],'fingerprint':info['fingerprint'],
                'segments':[{'start_ms':0,'end_ms':700,'text':'Contoh kata'}],
            }))
            plan.write_text(json.dumps({'schema':1,'style':'ref01','captions':True,'cuts':[{'in_frame':0,'out_frame':24}]}))
            r=cli('check',job,plan)
            self.assertEqual(r.returncode,1,r.stdout)
            self.assertIn('Explicit REF-01 scene required',r.stderr)
            r=cli('render',job,plan,out)
            self.assertEqual(r.returncode,1,r.stdout)
            self.assertIn('Explicit REF-01 scene required',r.stderr)
            self.assertFalse(out.exists())
            self.assertFalse(out.with_suffix('.zip').exists())
            self.assertFalse(out.with_suffix('.studio.json').exists())

    def test_ref01_preflight_rejects_bad_cue_without_openmotion(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); source=root/'input.mp4'; job=root/'job'; plan=root/'plan.json'
            sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=120x80:r=30','-f','lavfi','-i','sine','-t','4','-c:v','libx264','-c:a','aac',str(source)],check=True)
            self.assertEqual(cli('intake',source,job).returncode,0)
            data=json.loads((KIT/'examples/clip-ref01.json').read_text()); data['sfx'][0]['id']='not-in-catalog'
            plan.write_text(json.dumps(data)); r=cli('check',job,plan)
            self.assertEqual(r.returncode,1,r.stderr)
            self.assertIn('not-in-catalog',r.stderr)

    def test_non_video_and_unsupported_urls_fail_without_job(self):
        with tempfile.TemporaryDirectory() as t:
            job=Path(t)/'job'; fake=Path(t)/'fake.mp4'; fake.write_text('<html>Access denied</html>')
            for source in (fake,'https://youtube.com@other.test/watch?v=abcdefghijk','https://www.youtube.com/playlist?list=abc','https://drive.google.com/drive/folders/abcdef','https://www.youtube.com/watch?v=abcdefghijk'):
                r=cli('intake',source,job); self.assertEqual(r.returncode,1,r.stderr); self.assertFalse(job.exists())

if __name__=='__main__': unittest.main()
