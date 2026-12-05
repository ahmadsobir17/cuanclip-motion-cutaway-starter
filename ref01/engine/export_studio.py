#!/usr/bin/env python3
"""Import authored native source, verify revision, export through OpenMotion MCP."""
import json, os, re, select, shutil, socket, subprocess as sp, tempfile, time, uuid, zipfile
from pathlib import Path
from urllib.request import urlopen
from sfx import sha

def token(): return str(uuid.uuid4())
def version(p): return p.get('currentVersionId') or p['version']['versionId']

def export(folder, out, config, frames):
    folder=folder.resolve(); out=out.resolve()
    if out.exists(): raise FileExistsError(out)
    studio=Path(config['home']).resolve()
    node=Path(config['node']).resolve()
    run=Path(tempfile.mkdtemp(prefix='ref01-studio-',dir=out.parent)); workspace=run/'studio-data'; archive=run/'REF01-Review.zip'
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob('*')):
            if p.is_file(): z.write(p,'REF01-Review/'+str(p.relative_to(folder)))
    with socket.socket() as s: s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    browser=config['browser']
    config=dict(MOTION_HEADLESS='1',MOTION_DATA_DIR=str(workspace),MOTION_BIND_HOST='127.0.0.1',PORT=str(port),
         OPENMOTION_TELEMETRY='0',DO_NOT_TRACK='1',MOTION_BROWSER_PATH=browser,HYPERFRAMES_BROWSER_PATH=browser,
         HYPERFRAMES_FFMPEG_PATH=shutil.which('ffmpeg'),HYPERFRAMES_FFPROBE_PATH=shutil.which('ffprobe'),
         PRODUCER_LOW_MEMORY_MODE='1',HYPERFRAMES_EXTRACT_CACHE_DIR='off')
    print('Isolated workspace:',workspace,flush=True)
    env=dict(os.environ,PATH=str(node.parent)+os.pathsep+os.environ.get('PATH',''),**config)
    def start(script, **kwargs):
        return sp.Popen([node,'--experimental-strip-types',studio/script],cwd=studio,env=env,**kwargs)
    with (run/'stderr.log').open('w') as log:
        server=start('server.ts',stdin=sp.DEVNULL,stdout=log,stderr=log)
        for _ in range(180):
            if server.poll() is not None: break
            try:
                with urlopen(f'http://127.0.0.1:{port}/api/health',timeout=1) as f: h=json.load(f)
                if Path(h['dataDirectory']).resolve()==workspace and h['ready']: break
            except (OSError,ValueError,KeyError): pass
            time.sleep(.4)
        else:
            server.terminate(); server.wait(10)
            raise RuntimeError('Local Studio server did not become ready')
        if server.poll() is not None:
            raise RuntimeError((run/'stderr.log').read_text(errors='replace')[-4000:])
        try:
            p=start('mcp.ts',stdin=sp.PIPE,stdout=sp.PIPE,stderr=log,text=True,bufsize=1)
        except OSError:
            server.terminate(); server.wait(10); raise
        nr=0
        def rpc(method,params):
            nonlocal nr
            nr+=1; p.stdin.write(json.dumps(dict(jsonrpc='2.0',id=nr,method=method,params=params))+'\n'); p.stdin.flush()
            assert select.select([p.stdout],[],[],120)[0],method
            reply=json.loads(p.stdout.readline()); assert reply.get('id')==nr and 'error' not in reply,reply
            return reply['result']
        def call(name,**kw):
            reply=rpc('tools/call',dict(name='openmotion_'+name,arguments=kw)); assert not reply.get('isError'),reply
            return reply['structuredContent']
        try:
            rpc('initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='ref01-local',version='1')))
            schemas={t['name']:t for t in rpc('tools/list',{})['tools']}
            names=('project_archive','get_project','export_request')
            assert all('openmotion_'+n in schemas for n in names)
            (run/'schemas.json').write_text(json.dumps({k:schemas['openmotion_'+k] for k in names},indent=2))
            imported=call('project_archive',action='import',requestId=token(),sourcePath=str(archive)); print('Archive import:',json.dumps(imported)[:1000],flush=True)
            projects=imported.get('projects') or imported.get('importedProjects') or imported.get('items')
            assert projects and len(projects)==1,imported
            pid=projects[0].get('projectId') or projects[0]['id']
            for retry in range(20):
                try: current=call('get_project',projectId=pid); break
                except AssertionError as err:
                    if 'VERSION_CONFLICT' not in str(err) or retry==19: raise
                    time.sleep(1)
            assert current['revision'] and version(current)
            with urlopen(f'http://127.0.0.1:{port}/api/health',timeout=5) as f: h=json.load(f)
            assert Path(h['dataDirectory']).resolve()==workspace and h['ready'],h
            current=call('get_project',projectId=pid)
            exp=call('export_request',projectId=pid,requestId=token(),versionId=version(current),expectedRevision=current['revision'],audio='required')
            jid=exp['job']['id']; start=time.monotonic(); states=[]
            state='queued'
            while time.monotonic()-start<max(240,frames/30*15):
                job=call('get_project',projectId=pid,exportJobId=jid)['exportJob']; state=job['state']
                if not states or state!=states[-1]: states.append(state); (run/'export-job.json').write_text(json.dumps(job,indent=2)); print(state,flush=True)
                if state in ('completed','failed','blocked','cancelled'): break
                time.sleep(1)
            assert state=='completed' and job['verification']['status']=='passed',job
            mp4=Path(job['path']).resolve(); assert mp4.is_relative_to(workspace) and mp4.stat().st_size
            with mp4.open('rb') as src,out.open('xb') as dest: shutil.copyfileobj(src,dest)
            assert sha(mp4)==sha(out)
            exported=call('project_archive',action='export',requestId=token(),projectIds=[pid],expectedRevisions={pid:current['revision']})
            zpath=Path(exported.get('path') or exported.get('archivePath') or exported.get('targetPath') or '')
            if not zpath.is_file(): raise RuntimeError('Missing native editable archive')
            if zpath.is_file():
                assert zpath.resolve().is_relative_to(workspace)
                with zipfile.ZipFile(zpath) as z:
                    assert z.testzip() is None
                    candidates=[n for n in z.namelist() if n.endswith('/index.html')]
                    # Studio normalizes the imported root by adding data-hf-id attributes.
                    norm=lambda b: re.sub(r' data-hf-id=\"[^\"]+\"','',b.decode('utf-8'))
                    assert len(candidates)==1 and norm(z.read(candidates[0]))==norm((folder/'index.html').read_bytes()),candidates
                    prefix=candidates[0][:-len('index.html')]
                    shipped={n[len(prefix):] for n in z.namelist() if n.startswith(prefix)}
                    missing=[str(q.relative_to(folder)) for q in folder.rglob('*') if q.is_file() and str(q.relative_to(folder)) not in shipped]
                    assert not missing,missing
                with zpath.open('rb') as src,out.with_suffix('.zip').open('xb') as dest: shutil.copyfileobj(src,dest)
            record=dict(jobId=jid,projectId=pid,version=version(current),revision=current['revision'],states=states,verification=job['verification'],sha256=sha(out),editableZip=out.with_suffix('.zip').is_file())
            out.with_suffix('.studio.json').write_text(json.dumps(record,indent=2)+'\n'); print(json.dumps(record),flush=True)
        except (AssertionError, KeyError, ValueError, OSError) as err:
            raise RuntimeError(f'Studio export: {err}\n'+(run/'stderr.log').read_text(errors='replace')[-4000:]) from err
        finally:
            p.stdin.close()
            try: p.wait(5)
            except sp.TimeoutExpired: p.kill(); p.wait()
            server.terminate()
            try: server.wait(10)
            except sp.TimeoutExpired: server.kill(); server.wait()
