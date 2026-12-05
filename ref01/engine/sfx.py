#!/usr/bin/env python3
"""Offline SFX ingestion and LLM-plan validation. Never runs upstream code."""
import argparse
import hashlib
import json
import math
import shutil
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen

REV='7cbfbb3f56e8548b81fb26410bdcea657447d087'
URL='https://codeload.github.com/kapishdima/soundcn/tar.gz/'+REV
ARCHIVE_SHA='a12a317d7c998d2549da1be9799633cde9648f1f9e423a5c79aa07ea18e06891'
PACKS={'casino-audio':'foley','digital-audio':'ui','impact-sounds':'impact','interface-sounds':'ui',
       'music-jingles':'music','rpg-audio':'foley','sci-fi-sounds':'scifi','voiceover-pack':'voice','voiceover-pack-fighter':'voice'}
COUNTS={'casino-audio':54,'digital-audio':63,'impact-sounds':130,'interface-sounds':100,'music-jingles':85,
        'rpg-audio':52,'sci-fi-sounds':73,'voiceover-pack':92,'voiceover-pack-fighter':47}


def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def build_catalog(tar,dest,strict=True):
    if strict and sha(tar)!=ARCHIVE_SHA: raise ValueError('Unexpected archive SHA256')
    dest=Path(dest).resolve(); dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists(): raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.build-sfx-') as tmp:
        output=Path(tmp)/'bank'; output.mkdir(); cat=[]; ids=set()
        with tarfile.open(tar,'r:gz') as f:
            for m in f:
                parts=PurePosixPath(m.name).parts
                if not m.isfile() or not 0<m.size<8_000_000 or len(parts)<4 or parts[:2]!=(f'soundcn-{REV}','assets') or '..' in parts: continue
                pack=parts[2].removeprefix('kenney_')
                if not parts[2].startswith('kenney_') or pack not in PACKS: continue
                sub=PurePosixPath(*parts[3:])
                if sub.suffix.lower()!='.ogg': continue
                with f.extractfile(m) as src: data=src.read()
                if not data.startswith(b'OggS'): raise ValueError(m.name)
                id=str(PurePosixPath(pack)/sub.with_suffix(''))
                if id in ids: raise ValueError('Duplicate asset '+id)
                ids.add(id)
                rel=PurePosixPath('audio')/pack/sub; p=output/str(rel); p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
                cat.append({'id':id,'name':sub.stem,'category':PACKS[pack],'pack':pack,'path':str(rel),'author':'Kenney',
                            'license':'CC0-1.0','license_source':'https://kenney.nl/assets/'+pack,
                            'source_commit':REV,'source_path':'/'.join(parts[1:]),'sha256':hashlib.sha256(data).hexdigest()})
        cat.sort(key=lambda o:o['id'])
        if strict:
            from collections import Counter
            if dict(Counter(x['pack'] for x in cat))!=COUNTS: raise ValueError('Unexpected pack inventory')
        (output/'catalog.json').write_text(json.dumps(cat,indent=2)+'\n')
        output.rename(dest)
    return cat


def resolve_cues(cues,catalog,frames,fps):
    if type(cues) is not list or len(cues)>min(64,max(1,math.ceil(frames/fps*1.5))): raise ValueError('Too many SFX cues')
    indexed={s['id']:s for s in catalog}; result=[]
    for c in cues:
        if type(c) is not dict or set(c)!={'id','frame','max_ms','gain_db'}: raise ValueError('Bad cue fields')
        if not isinstance(c['id'],str) or (asset:=indexed.get(c['id'])) is None: raise ValueError(f"Unknown SFX ID: {repr(c['id'])[:120]}")
        if asset['category'] in ('voice','music'): raise ValueError('Voice/jingles require a separate audio decision')
        frame=c['frame']; ms=c['max_ms']; gain=c['gain_db']
        if type(frame) is not int or not 0<=frame<frames: raise ValueError('Cue outside timeline')
        if type(ms) is not int or not 20<=ms<=600 or frame/fps+ms/1000>frames/fps+1e-9: raise ValueError('Invalid cue duration')
        if type(gain) not in (int,float) or not -36<=gain<=-12: raise ValueError('Unsafe SFX level')
        result.append({**c,'asset':asset,'at':frame/fps})
    result.sort(key=lambda x:x['frame'])
    for a,b in zip(result,result[1:]):
        if b['at']-a['at']<a['max_ms']/1000-1e-9: raise ValueError('Overlapping SFX cues')
    return result


def main():
    p=argparse.ArgumentParser(); p.add_argument('dest',type=Path); p.add_argument('--archive',type=Path); a=p.parse_args()
    if a.archive: cat=build_catalog(a.archive,a.dest)
    else:
        with tempfile.TemporaryDirectory() as d:
            archive=Path(d)/'soundcn.tgz'
            with urlopen(URL,timeout=45) as res, archive.open('xb') as out: shutil.copyfileobj(res,out)
            cat=build_catalog(archive,a.dest)
    print(f'{len(cat)} SFX files: {a.dest}/catalog.json')

if __name__=='__main__': main()
