#!/usr/bin/env python3
"""Install only the requested components into the extracted kit. No sudo/global installs."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import venv

ROOT = Path(__file__).resolve().parent
VENV = ROOT/'.venv'
RUNTIME = ROOT/'.runtime'
PIN = '34df9b1aeae201c127ce2f7a1db3f42deed486aa'
REPO = 'https://github.com/nexu-io/openmotion.git'


def run(cmd, **kw):
    return sp.run([str(x) for x in cmd], check=True, **kw)


def node_config(bins):
    return dict(os.environ, PATH=str(bins)+os.pathsep+os.environ.get('PATH',''),
                OPENMOTION_TELEMETRY='0', DO_NOT_TRACK='1', GIT_LFS_SKIP_SMUDGE='1',
                PUPPETEER_SKIP_DOWNLOAD='true')


def node_supported(node, studio):
    if not node: return False
    ver=tuple(map(int,sp.check_output([node,'--version'],text=True).strip().lstrip('v').split('.')))
    return (ver>=(26,0,0) or ver[0]==24 and ver>=(24,15,0) or ver[0]==22 and ver>=(22,22,2)) if studio else ver>=(22,0,0)


def browser_path():
    names = [os.getenv('MOTION_BROWSER_PATH'), 'google-chrome', 'chromium', 'chromium-browser',
             '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
             '/Applications/Chromium.app/Contents/MacOS/Chromium']
    for name in filter(None,names):
        if x:=shutil.which(name): return Path(x).absolute()
    for name in ('chrome-headless-shell','chrome-headless-shell.exe'):
        for path in sorted((RUNTIME/'browser').glob(f'**/{name}')):
            if path.is_file() and os.access(path,os.X_OK): return path
    return None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ('asr','youtube','drive','openmotion','preview','all','doctor'):
        parser.add_argument('--'+flag,action='store_true')
    parser.add_argument('--model',default='small',choices=['tiny','base','small','medium','large-v3','turbo'])
    parser.add_argument('--reuse-studio',type=Path, help='Optional existing trusted checkout of the exact pinned OpenMotion revision')
    a=parser.parse_args()
    try:
        if sys.version_info<(3,11): raise RuntimeError('Use Python 3.11+ (3.12 tested)')
        tools = {name:shutil.which(name) for name in ('ffmpeg','ffprobe','git','node','deno')}
        bins=VENV/('Scripts' if os.name=='nt' else 'bin')
        py=bins/('python.exe' if os.name=='nt' else 'python')
        if a.doctor:
            print(json.dumps(dict(python=sys.version.split()[0],tools=tools,venv=py.is_file(),
                                 studio_config=(RUNTIME/'studio.json').is_file(),browser=str(browser_path() or 'missing')),indent=2))
        if not tools['ffmpeg'] or not tools['ffprobe']:
            raise RuntimeError('FFmpeg + FFprobe are required; see DEPENDENCIES.md for system setup')
        listing = sp.check_output([tools['ffmpeg'],'-hide_banner','-encoders'],text=True)
        if not re.search(r'\blibx264\b',listing) or not re.search(r'\baac\b',listing):
            raise RuntimeError('Your FFmpeg build must include libx264 and AAC')
        if a.doctor: return
        if (a.openmotion or a.all) and os.name!='posix': raise RuntimeError('Use WSL for the OpenMotion export profile')
        if (a.openmotion or a.all) and not tools['git']: raise RuntimeError('Git is required for OpenMotion')
        if not py.is_file(): venv.EnvBuilder(with_pip=True).create(VENV)
        profiles=[name for name in ('asr','youtube','drive','openmotion','preview') if a.all or getattr(a,name)]
        req=[arg for name in profiles for arg in ('-r',ROOT/f'requirements/{name}.txt')]
        env=node_config(bins)
        if req: run([py,'-m','pip','install',*req],env=env)
        if a.all or a.asr:
            run([py,'-c','import sys; from faster_whisper import download_model; print(download_model(sys.argv[1]))',a.model],env=env)
        wants_studio=a.openmotion or a.all
        if wants_studio or (a.youtube and not tools['deno']):
            node = shutil.which('node',path=env['PATH'])
            if not node_supported(node,wants_studio):
                run([py,'-m','pip','install','nodejs-wheel==24.19.0'],env=env)
                node=shutil.which('node',path=env['PATH'])
            if not node_supported(node,wants_studio): raise RuntimeError('No compatible node executable after setup')
        if wants_studio:
            RUNTIME.mkdir(exist_ok=True)
            studio=a.reuse_studio.resolve(strict=True) if a.reuse_studio else RUNTIME/'openmotion'
            if not studio.exists():
                run(['git','clone','--depth','1','--branch','v0.2.1',REPO,studio],env=env)
            actual=sp.check_output(['git','-C',str(studio),'rev-parse','HEAD'],text=True).strip()
            if actual != PIN: raise RuntimeError(f'Unexpected OpenMotion commit: {actual}; expected {PIN}')
            npm=shutil.which('npm',path=env['PATH'])
            if not npm: raise RuntimeError('npm is required with Node; see DEPENDENCIES.md')
            built=all((studio/p).is_file() for p in ('studio/build/index.html','node_modules/gsap/dist/gsap.min.js'))
            if not built:
                run([npm,'ci','--no-audit','--no-fund'],env=env,cwd=studio)
                build_env=dict(env)
                opts=env.get('NODE_OPTIONS','')
                if '--max-old-space-size' not in opts: build_env['NODE_OPTIONS']=(opts+' --max-old-space-size=4096').strip()
                run([npm,'run','build:studio'],env=build_env,cwd=studio)
            browser=browser_path()
            if not browser:
                npx=shutil.which('npx',path=env['PATH'])
                if not npx: raise RuntimeError('Install Chrome/Chromium or provide MOTION_BROWSER_PATH')
                run([npx,'--no-install','@puppeteer/browsers','install','chrome-headless-shell@stable','--path',RUNTIME/'browser'],env=env,cwd=studio)
                browser=browser_path()
            if not browser: raise RuntimeError('Set MOTION_BROWSER_PATH to a working Chrome/Chromium executable')
            (RUNTIME/'studio.json').write_text(json.dumps(dict(home=str(studio),node=node,browser=str(browser)),indent=2)+'\n',encoding='utf-8')
        print(f'Pakai interpreter ini: {py}')
    except (RuntimeError, OSError, ValueError, sp.CalledProcessError) as e:
        parser.exit(1,f'Setup belum selesai: {e}\n')

if __name__=='__main__': main()
