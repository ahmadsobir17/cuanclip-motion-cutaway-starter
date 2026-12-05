import json, subprocess as sp, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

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
