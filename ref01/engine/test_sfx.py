import unittest, tempfile, tarfile, io
from pathlib import Path
from sfx import build_catalog, resolve_cues, REV

class SfxTests(unittest.TestCase):
    def test_catalog_allowlist_no_wow_or_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/'bank'; src=Path(d)/'test.tgz'; root=f'soundcn-{REV}/assets/'
            with tarfile.open(src,'w:gz') as out:
                for filename in ['kenney_interface-sounds/click.ogg','wow/no.ogg','kenney_fake/no.ogg','kenney_interface-sounds/../outside.ogg','kenney_music-jingles/a jingle.ogg']:
                    entry=tarfile.TarInfo(root+filename); data=b'OggS123'; entry.size=len(data); out.addfile(entry,io.BytesIO(data))
            cat=build_catalog(src,dest,strict=False)
            self.assertEqual([s['id'] for s in cat],['interface-sounds/click','music-jingles/a jingle'])
            self.assertEqual(len(list(dest.rglob('*.ogg'))),2)
            self.assertFalse((Path(d)/'outside.ogg').exists())

    def test_selector_rejects_suspect_id_or_timing(self):
        cat=[{'id':'interface-sounds/click','category':'ui'},{'id':'voiceover-pack/yah','category':'voice'}]
        make=lambda **changes: dict(id='interface-sounds/click',frame=30,max_ms=160,gain_db=-20,**{}) | changes
        self.assertEqual(resolve_cues([make()],cat,435,30)[0]['frame'],30)
        for cue in (make(id='wow/no'),make(id='voiceover-pack/yah'),make(frame=435),make(frame=True),make(gain_db=-2)):
            with self.assertRaises(ValueError): resolve_cues([cue],cat,435,30)
        with self.assertRaises(ValueError): resolve_cues([make(),make(frame=32)],cat,435,30)

if __name__=='__main__': unittest.main()
