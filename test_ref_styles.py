import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).parent.resolve()
KIT = ROOT / 'ref01'
CHROME = next((path for name in ('google-chrome', 'chromium', 'chromium-browser')
               if (path := shutil.which(name))), '')
sys.path.insert(0, str(KIT / 'engine'))


class RefStylesTest(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', *map(str, args)], cwd=ROOT,
                              capture_output=True, text=True, timeout=30)

    def test_styles_offer_three_separate_motion_presets(self):
        result = self.cli('pipeline.py', 'styles')
        self.assertEqual(result.returncode, 0, result.stderr)
        styles = json.loads(result.stdout)
        for name in ('ref01', 'ref02', 'ref03'):
            self.assertTrue(styles[name]['scene_plan'])

    def test_pipeline_rejects_mismatched_plan_before_dependency_setup(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'out.mp4'
            r = self.cli('pipeline.py', 'run', 'demo/ref01-source.mp4', out,
                         '--style', 'ref03', '--plan', 'ref01/examples/clip-ref01.json')
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('plan style must be ref03', r.stderr)
            self.assertFalse(out.exists())

    @unittest.skipUnless(shutil.which('ffprobe') and shutil.which('ffmpeg'), 'requires FFmpeg')
    def test_fixtures_pass_check_and_invalid_plans_do_not(self):
        with tempfile.TemporaryDirectory() as d:
            job = Path(d) / 'job'
            ingest = self.cli(KIT / 'kit.py', 'intake', 'demo/ref01-source.mp4', job)
            self.assertEqual(ingest.returncode, 0, ingest.stderr)
            for style in ('ref01', 'ref02', 'ref03'):
                with self.subTest(style=style):
                    fixture = KIT / f'examples/clip-{style}{"-hook" if style == "ref01" else ""}.json'
                    valid = self.cli(KIT / 'kit.py', 'check', job, fixture)
                    self.assertEqual(valid.returncode, 0, valid.stderr)
                    result = json.loads(valid.stdout)
                    self.assertEqual((result['style'], result['frames'], result['status']), (style, 120, 'plan-valid'))
                    self.assertTrue(result['hook'])

            def broken(style, change, expected):
                plan = json.loads((KIT / f'examples/clip-{style}{"-hook" if style == "ref01" else ""}.json').read_text())
                change(plan)
                path = Path(d) / 'invalid.json'
                path.write_text(json.dumps(plan))
                r = self.cli(KIT / 'kit.py', 'check', job, path)
                with self.subTest(expected=expected):
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn(expected, r.stderr)

            broken('ref02', lambda p: p['hook'].update(template='meme'), 'hook.template must be one of')
            broken('ref02', lambda p: p['hook'].update({'from': 30, 'to': 60}), 'first 15 frames')
            broken('ref02', lambda p: p['ref02']['captions'][0].update({'from': 20}), 'out of the hook window')
            broken('ref02', lambda p: p['ref02']['captions'][1].update(emph='saham'), 'taken from its text')
            broken('ref02', lambda p: p['ref02']['captions'][0].update(text='<img src=x>'), 'plain text')
            broken('ref02', lambda p: p['ref02']['inserts'][0].update(kind='checklist'), 'must be one of proof, chart, stat')
            broken('ref03', lambda p: p['ref03']['inserts'][0].update(kind='chart'), 'must be one of score, checklist')
            broken('ref03', lambda p: p['ref03']['inserts'][0]['items'].extend(['a', 'b', 'c']), '1-4 lines')
            broken('ref03', lambda p: p['hook'].update(lines=['satu']), '2-3 short lines')
            broken('ref01', lambda p: p['hook'].update(to=45), 'after the hook window')
            broken('ref02', lambda p: p['ref02']['pops'][0].update(icon='rocket-ship'), 'engine/icons.json')
            broken('ref02', lambda p: p['ref02']['pops'][0].update({'from': 36, 'to': 44}), 'at least 18 frames')
            broken('ref03', lambda p: p['ref03']['pops'][0].update(anchor='center'), 'anchor is left or right')
            broken('ref03', lambda p: p['ref03']['pops'][0].update({'from': 4, 'to': 30}), 'out of the hook window')


def stress_scenes():
    """Every layer at its documented maximum, plus wide (W) and CJK copy."""
    import motion_layers as ml
    def W(n):
        # Widest Latin glyphs in 7-letter words; exactly n characters, no edge spaces.
        return ''.join(' ' if i % 8 == 7 and 0 < i < n - 1 else 'W' for i in range(n))
    hooks = [
        dict(template='glow-word', setup=W(24), key='W' * 14, tail=W(28)),
        dict(template='stack', lines=[W(18)] * 3, highlight=1),
        dict(template='question', text=W(44)),
        dict(template='question', text='幅' * 44),
        dict(template='number', value='999999,99%', label=W(40)),
    ]
    caps = [W(48), '幅' * 48]
    inserts = {
        'ref02': [dict(kind='proof', items=[dict(title=W(40), subtitle=W(48))]),
                  dict(kind='stat', value='W' * 10, label=W(40)),
                  dict(kind='chart', values=[1, 9, 2, 8, 3, 7], label=W(40))],
        'ref03': [dict(kind='checklist', title=W(36), items=[W(28)] * 4),
                  dict(kind='score', label=W(32), from_value=0, to_value=10),
                  dict(kind='slide', title=W(36), subtitle=W(48)),
                  dict(kind='stat', value='W' * 10, label=W(40))],
    }
    out = []
    for preset in ('ref02', 'ref03'):
        for h in hooks:
            hook = ml.validate_hook(dict(h, **{'from': 0, 'to': 30}), 120)
            out.append((f'{preset}-hook-{h["template"]}', ml.hook_template('s', hook, preset)))
        for c in caps:
            scene = ml.validate_motion_scene(preset, {'captions': [{'from': 0, 'to': 30, 'text': c, 'emph': c[:6]}],
                                                      'inserts': [], 'cta': W(28)}, 120)
            out.append((f'{preset}-caption', ml.captions_template('s', scene, 4)))
        for ins in inserts[preset]:
            ins = dict(ins, **{'from': 0, 'to': 60})
            scene = ml.validate_motion_scene(preset, {'captions': [], 'inserts': [ins]}, 120)
            out.append((f'{preset}-{ins["kind"]}', ml.insert_template('s', scene['inserts'][0], preset, {})))
    return out


class MotionLayoutTest(unittest.TestCase):
    @unittest.skipUnless(CHROME, 'requires Chromium or Chrome for layout checks')
    def test_maximum_copy_stays_inside_the_frame(self):
        import motion_layers as ml
        boards = []
        for n, (name, comp) in enumerate(stress_scenes()):
            markup = comp.split('<script>', 1)[0].removeprefix('<template>').replace('id="s"', f'id="b{n}"')
            markup = markup.replace('#s ', f'#b{n} ').replace('#s{', f'#b{n}{{').replace('"s-', f'"b{n}-')
            boards.append(f'<section data-case="{name}">{markup}</section>')
        fonts = ml.FONT_FACES.replace('assets/fonts/', (KIT / 'engine/fonts').as_uri() + '/')
        page = ('<!doctype html><meta charset="utf-8"><style>' + fonts +
                '*{box-sizing:border-box}body{margin:0}section{position:relative;width:1080px;height:1920px;overflow:hidden}'
                '[style*="visibility:hidden"],.cap,.state+.state{visibility:visible!important;opacity:1!important}'
                '</style>' + ''.join(boards) + '''<output id="result"></output><script>
          document.fonts.ready.then(() => {
            const checks = [...document.querySelectorAll('section')].map(s => {
              const box = s.getBoundingClientRect();
              let worst = 0;
              // Measure the glyph boxes of every text run, not element boxes (padding is fine).
              const walk = document.createTreeWalker(s, NodeFilter.SHOW_TEXT);
              const range = document.createRange();
              for (let n = walk.nextNode(); n; n = walk.nextNode()) {
                if (!n.data.trim() || n.parentElement.closest('svg')) continue;
                range.selectNodeContents(n);
                for (const r of range.getClientRects()) {
                  worst = Math.max(worst, box.left + 24 - r.left, r.right - (box.right - 24),
                                   box.top + 24 - r.top, r.bottom - (box.bottom - 24));
                }
              }
              // A card must still contain its own copy.
              s.querySelectorAll('.card,.state,.panel').forEach(c => {
                if (c.scrollWidth > c.clientWidth + 1 || c.scrollHeight > c.clientHeight + 1)
                  worst = Math.max(worst, c.scrollWidth - c.clientWidth, c.scrollHeight - c.clientHeight);
              });
              return {name: s.dataset.case, overflow: worst};
            });
            document.getElementById('result').textContent = JSON.stringify(checks);
          });
          </script>''')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'layout.html'
            p.write_text(page, encoding='utf-8')
            run = subprocess.run([CHROME, '--headless', '--no-sandbox', '--disable-gpu', '--allow-file-access-from-files',
                                  '--disable-background-networking', f'--user-data-dir={d}/chrome',
                                  '--virtual-time-budget=5000', '--dump-dom', p.as_uri()],
                                 capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        checks = json.loads(run.stdout.split('<output id="result">', 1)[1].split('</output>', 1)[0])
        self.assertEqual(len(checks), len(boards))
        for check in checks:
            with self.subTest(check=check):
                self.assertLessEqual(check['overflow'], 0)


class PremiumStandardTest(unittest.TestCase):
    """Locks the premium look (PREMIUM.md) so a later edit cannot drop it silently."""
    PLAN = KIT / 'examples/clip-ref03-premium.json'

    def test_premium_example_passes_check(self):
        with tempfile.TemporaryDirectory() as d:
            job = Path(d) / 'job'
            run = lambda *a: subprocess.run([sys.executable, '-B', *map(str, a)], cwd=ROOT,
                                            capture_output=True, text=True, timeout=30)
            self.assertEqual(run(KIT / 'kit.py', 'intake', 'demo/ref01-source.mp4', job).returncode, 0)
            r = run(KIT / 'kit.py', 'check', job, self.PLAN)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_premium_example_adds_something_new_every_three_seconds(self):
        plan = json.loads(self.PLAN.read_text())
        scene = plan['ref03']
        starts = [plan['hook']['from']]
        starts += [c['from'] for c in scene['captions']] + [i['from'] for i in scene['inserts']]
        starts += [p['from'] for p in scene['pops']]
        out = 0
        for cut in plan['cuts']:
            starts.append(out)
            out += cut['out_frame'] - cut['in_frame']
        points = sorted(set(starts)) + [out]
        self.assertLessEqual(max(b - a for a, b in zip(points, points[1:])), 90)
        self.assertLessEqual(plan['hook']['from'], 5)
        self.assertEqual(len(plan['sfx']), len(scene['pops']) + len(plan['cuts']))

    def test_engine_renders_premium_markup_for_every_style(self):
        import motion_layers as ml
        hook = ml.validate_hook({'template': 'stack', 'from': 3, 'to': 33,
                                 'lines': ['Data itu', 'laporan'], 'highlight': 1}, 120)
        pops = [{'icon': 'chart-line', 'label': 'data', 'from': 40, 'to': 60, 'anchor': 'right'}]
        for preset in ('ref01', 'ref02', 'ref03'):
            with self.subTest(preset=preset):
                h = ml.hook_template('s', hook, preset)
                for part in ('brk tl', 'brk br', 'class="sweep"', 'x:1560'):
                    self.assertIn(part, h)
                scene = {'preset': preset, 'pops': ml.validate_pops(pops, 120, [(3, 33)])}
                p = ml.pops_template('s', scene, 4)
                for part in ('class="ring"', 'class="spk"', 'strokeDashoffset', 'filter:blur(26px)'):
                    self.assertIn(part, p)
        caps = ml.validate_motion_scene('ref03', {'captions': [{'from': 0, 'to': 30, 'text': 'cek data', 'emph': 'data'}],
                                                  'inserts': []}, 120)
        c = ml.captions_template('s', caps, 4)
        self.assertIn('.em:before', c)
        self.assertIn('scale:1.12', c)


if __name__ == '__main__':
    unittest.main()
