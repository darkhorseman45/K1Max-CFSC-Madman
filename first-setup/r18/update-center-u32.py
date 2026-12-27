#!/usr/bin/env python3
"""Alliance Electronics Update Center: local, on-demand worker. No open network listener.
Only known GitHub release assets; no executing downloaded code."""
import contextlib
import subprocess
from types import SimpleNamespace
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from importlib.machinery import SourceFileLoader

HERE=Path(__file__).resolve().parent
DATA=Path('/usr/data')
FLUIDD=DATA/'fluidd'
STORE=HERE/'update-center'
RUN=Path('/tmp/guppy-update-center')
VERSION='U32'
REPO='darkhorseman45/K1Max-CFSC-Madman'
FLUIDD_REPO='fluidd-core/fluidd'
MOON_REPO='Arksine/moonraker'
MAX_ARCHIVE=64*1024*1024
MAX_UNPACKED=120*1024*1024
MAX_FILE=20*1024*1024
MAX_JSON=2*1024*1024
BLOCK=(b'<!-- BEGIN GUPPY_SCREEN_MIRROR -->\n'
       b'<link rel="stylesheet" href="/guppy-screen-link.css">\n'
       b'<script defer src="/guppy-screen-link.js"></script>\n'
       b'<!-- END GUPPY_SCREEN_MIRROR -->')
PATCHES=('guppy-screen-link.css','guppy-screen-link.js')
MARKER=re.compile(rb'<!-- BEGIN GUPPY_SCREEN_MIRROR -->.*?<!-- END GUPPY_SCREEN_MIRROR -->',re.S)
REQUIRED={'index.html','release_info.json','config.json'}
UA='Madman-K1Max-UpdateCenter/1'
STATE={}
def need(x,msg):
    if not x:raise RuntimeError(msg)
def secure_dir(p):
    if p.exists() or p.is_symlink():
        need(p.is_dir() and not p.is_symlink() and p.stat().st_uid==os.geteuid() and stat.S_IMODE(p.stat().st_mode)&0o077==0,'Unsafe private directory: '+str(p))
    else:p.mkdir(mode=0o700)
def secure_update_store(p):
    # Creality's native S51user chowns /usr/data to creality on every boot.
    # Restore only this updater-private directory, without following symlinks
    # or changing its contents or any other directory.
    if p.exists() or p.is_symlink():
        import pwd
        fd = os.open(str(p), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            st = os.fstat(fd)
            need(st.st_uid == 0 or st.st_uid == pwd.getpwnam('creality').pw_uid,
                 'Unexpected update store owner: '+str(p))
            if stat.S_IMODE(st.st_mode) != 0o700:
                os.fchmod(fd, 0o700)
            if st.st_uid != 0 or st.st_gid != 0:
                os.fchown(fd, 0, 0)
        finally:
            os.close(fd)
    secure_dir(p)
def regular(p):
    need(p.is_file() and not p.is_symlink(),'Missing or unsafe file: '+str(p))
    return p
def fsync_dir(p):
    fd=os.open(str(p),os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def atomic(path,data,mode=0o600,owner=None):
    fd,tmp=tempfile.mkstemp(prefix='.madman-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as f:
            if owner is not None:os.fchown(f.fileno(),*owner)
            os.fchmod(f.fileno(),mode);f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path);fsync_dir(path.parent)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def json_file(p):
    need(regular(p).stat().st_size<=MAX_JSON,'Oversize JSON file')
    return json.loads(p.read_text())
def atomic_json(path,obj):
    atomic(path,json.dumps(obj,sort_keys=True,indent=1).encode())
def report(message=None,**fields):
    if message is not None:fields['message']=str(message)[:260]
    STATE.update(fields)
    STATE['stamp']=int(time.monotonic())
    atomic_json(RUN/'status.json',STATE)
def sha(p):
    h=hashlib.sha256()
    with regular(p).open('rb') as f:
        for piece in iter(lambda:f.read(128*1024),b''):h.update(piece)
    return h.hexdigest()
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def hash_or_none(p):
    return sha(p) if p.exists() or p.is_symlink() else None
def read_limited(p,limit=MAX_FILE):
    need(regular(p).stat().st_size<=limit,'Oversize file '+str(p))
    return p.read_bytes()
def path_at(root,name,create=False):
    need(root.is_dir() and not root.is_symlink(),'Unsafe root '+str(root))
    need(isinstance(name,str) and name and not name.startswith('/') and '\\' not in name and all(x not in ('','.','..') for x in name.split('/')),'Unsafe path '+repr(name))
    parts=name.split('/');target=root
    for i,part in enumerate(parts):
        target=target/part
        need(not target.is_symlink(),'Symlink in path '+str(target))
        if i<len(parts)-1:
            if not target.exists() and create:
                target.mkdir(mode=0o755)
                st=root.stat();os.chown(str(target),st.st_uid,st.st_gid);fsync_dir(target.parent)
            if target.exists():need(target.is_dir(),'Path collision '+str(target))
    return target
def version(tag):
    m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)',str(tag))
    need(m,'Unsupported release version: '+str(tag))
    return tuple(int(x) for x in m.groups())
def uversion(tag):
    m=re.fullmatch(r'U([1-9]\d{0,3})',str(tag))
    need(m,'Alliance releases must use an U-number tag')
    return int(m.group(1))

# TLS certificate validation is Python/OpenSSL default; no disabling or fallback to HTTP.
# Restrict both initial URLs and redirects to GitHub official endpoints/asset hosts.
def trusted_url(url):
    u=urllib.parse.urlparse(url)
    return (u.scheme=='https' and u.hostname in
        ('api.github.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com')
        and u.username is None and u.password is None and u.port in (None,443))
class StrictRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        need(trusted_url(newurl),'Refusing non-GitHub release redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}),StrictRedirect())
def github_open(url,accept='application/vnd.github+json'):
    need(trusted_url(url),'Untrusted release URL')
    req=urllib.request.Request(url,headers={'User-Agent':UA,'Accept':accept})
    return OPENER.open(req,timeout=15)
def release(repo,tag=None):
    need(repo in (REPO,FLUIDD_REPO,MOON_REPO),'Unknown release repository')
    url='https://api.github.com/repos/'+repo+'/releases/'+('tags/'+urllib.parse.quote(tag,safe='') if tag else 'latest')
    with github_open(url) as r:
        raw=r.read(MAX_JSON+1)
    need(len(raw)<=MAX_JSON,'Oversize release response')
    j=json.loads(raw)
    need(isinstance(j,dict) and not j.get('draft') and (tag is not None or not j.get('prerelease')) and isinstance(j.get('assets'),list),'No published stable release')
    if tag is not None:need(j.get('tag_name')==tag,'Release tag mismatch')
    return j
def asset(release_data,name,require_digest=True):
    a=[a for a in release_data['assets'] if a.get('name')==name]
    need(len(a)==1,'Missing unique release asset '+name)
    a=a[0];url=a.get('browser_download_url','');need(trusted_url(url) and urllib.parse.urlparse(url).hostname=='github.com','Unexpected release asset URL')
    digest=a.get('digest') or ''
    need((not require_digest and not digest) or re.fullmatch(r'sha256:[a-f0-9]{64}',digest),'GitHub SHA-256 digest not available')
    size=a.get('size')
    need(type(size) is int and 0<size<=MAX_ARCHIVE,'Unsupported release asset size')
    return url,digest[7:] if digest else None,size
def fetch_asset(a,target,progress=lambda s:None,limit=MAX_ARCHIVE):
    url,expected,size=a;need(size<=limit,'Asset exceeds limit')
    if expected and target.is_file() and not target.is_symlink() and sha(target)==expected and target.stat().st_size==size:return target
    need(not target.is_symlink(),'Unsafe download destination')
    need(shutil.disk_usage(str(target.parent)).free>=size+8*1024*1024,'Insufficient free disk space')
    fd,tmp=tempfile.mkstemp(prefix='.download-',dir=str(target.parent))
    done=0;last=-1;h=hashlib.sha256()
    try:
        with os.fdopen(fd,'wb') as out,github_open(url,'application/octet-stream') as response:
            for chunk in iter(lambda:response.read(128*1024),b''):
                done+=len(chunk);need(done<=size and done<=limit,'Download exceeded declared length')
                out.write(chunk);h.update(chunk)
                pct=done*100//size
                if pct//10!=last:progress('Downloading %d%%'%pct);last=pct//10
            out.flush();os.fsync(out.fileno())
        need(done==size,'Incomplete release download')
        need(not expected or h.hexdigest()==expected,'Release download checksum mismatch')
        os.replace(tmp,target);fsync_dir(target.parent);return target
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def local_json(path,method='GET'):
    # No proxies, credentials, external endpoints or cross-host redirects.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a,**kw):raise RuntimeError('Unexpected local redirect')
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request('http://127.0.0.1:7125/'+path,method=method,data=b'' if method=='POST' else None)
    with op.open(req,timeout=10) as f:r=f.read(MAX_JSON+1)
    need(len(r)<=MAX_JSON,'Oversize local response')
    j=json.loads(r);need('result' in j and 'error' not in j,'Local API rejected request')
    return j['result']
def idle():
    mod=SourceFileLoader('check_idle',str(HERE/'check-idle.py')).load_module()
    mod.query()
def installed(root=FLUIDD):
    meta=json_file(path_at(root,'release_info.json'))
    need(meta.get('project_name')=='fluidd' and meta.get('project_owner')=='fluidd-core','Unknown Fluidd build')
    version(meta.get('version'));return meta['version']
def archive_entries(z,tag):
    e={};seen=set();total=0
    for zi in z.infolist():
        name=zi.filename.rstrip('/') if zi.is_dir() else zi.filename
        need(name and not name.startswith('/') and '\\' not in name and all(x not in ('','.','..') for x in name.split('/')),'Unsafe ZIP member')
        need(name not in seen,'Duplicate ZIP entry');seen.add(name)
        mode=stat.S_IFMT(zi.external_attr>>16)
        need(mode in (0,stat.S_IFDIR if zi.is_dir() else stat.S_IFREG),'Nonregular ZIP entry')
        if zi.is_dir():continue
        need(zi.file_size<=MAX_FILE,'Oversize ZIP member')
        total+=zi.file_size;need(total<=MAX_UNPACKED,'Fluidd archive too large')
        need(name in REQUIRED or name.startswith(('assets/','img/','icons/','locales/','static/','fonts/')) or
             ('/' not in name and Path(name).suffix.lower() in ('.js','.css','.html','.json','.txt','.ico','.svg','.webmanifest','.png','.webp','.map','.woff2','.wasm')),'Unexpected Fluidd release asset '+name)
        need(name not in PATCHES and name not in ('webcams.json','guppy-index-snippet.html'),'Custom asset collision')
        e[name]=zi
    need(REQUIRED<=set(e) and any(n.startswith('assets/') for n in e),'Incomplete Fluidd release')
    for name in e:
        need(not any(str(p) in e for p in PurePosixPath(name).parents),'Conflicting ZIP paths')
    meta=json.loads(z.read(e['release_info.json']))
    need(meta.get('project_name')=='fluidd' and meta.get('project_owner')=='fluidd-core' and meta.get('version')==tag,'Fluidd release metadata mismatch')
    return e
def zhash(z,entry):
    h=hashlib.sha256()
    with z.open(entry) as f:
        for a in iter(lambda:f.read(128*1024),b''):h.update(a)
    return h.hexdigest()
def strip_patch(b):
    need(b.count(b'</head>')==1,'Unknown index layout')
    found=MARKER.findall(b)
    need(len(found)<=1,'Duplicate Barracuda patch')
    if found:need(found[0]==BLOCK,'Unknown Barracuda index patch')
    out=MARKER.sub(b'',b)
    need(b'GUPPY_SCREEN_MIRROR' not in out and b'guppy-screen-link' not in out,'Unrecognized Barracuda markup')
    # Older installers differed only in whitespace immediately before </head>.
    return re.sub(rb'\s*</head>',b'</head>',out)
def patch_index(b):
    need(b.count(b'</head>')==1 and b'GUPPY_SCREEN_MIRROR' not in b and b'guppy-screen-link' not in b,'Unsupported stock Fluidd index')
    return b.replace(b'</head>',BLOCK+b'\n</head>',1)
def baseline_for(tag):
    candidates=[FLUIDD/'fluidd.zip',DATA/('fluidd-'+tag+'.zip'),STORE/('fluidd-'+tag+'.zip')]
    for p in candidates:
        try:
            with zipfile.ZipFile(regular(p)) as z:archive_entries(z,tag)
            return p
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,KeyError):continue
    # Old baseline can lack a GitHub digest. Its bytes are used ONLY to
    # compare existing stock files, not installed or executed.
    report('Retrieving official baseline '+tag)
    j=release(FLUIDD_REPO,tag)
    return fetch_asset(asset(j,'fluidd.zip',False),candidates[-1],lambda s:report(s))
def file_record(path, name, new_hash):
    old=hash_or_none(path)
    info={'path':name,'old':old,'new':new_hash}
    if old is not None:
        st=path.stat();info.update(uid=st.st_uid,gid=st.st_gid,mode=stat.S_IMODE(st.st_mode))
    return info
def durable_file(p):
    with regular(p).open('rb') as f:os.fsync(f.fileno())
    fsync_dir(p.parent)
def copy_checked(src,dst,digest):
    need(sha(src)==digest,'Source changed '+str(src))
    shutil.copyfile(src,dst);need(sha(dst)==digest,'Copy verification failed');durable_file(dst)
def prepare(root,base_zip,base_tag,new_zip,new_tag,tx,repair=False):
    """Stage only known stock changes + exact missing project overlay; no live writes."""
    need(not tx.exists(),'Transaction already exists')
    tx.mkdir(mode=0o700);original=tx/'original';stage=tx/'stage'
    original.mkdir(mode=0o700);stage.mkdir(mode=0o700)
    items=[];local_cfg=False
    def staged(name,data=None,z=None,entry=None):
        target=path_at(root,name);dst=path_at(stage,name,True)
        if data is None:
            with z.open(entry) as source,dst.open('wb') as f:shutil.copyfileobj(source,f,length=128*1024)
        else:dst.write_bytes(data)
        durable_file(dst)
        meta=file_record(target,name,sha(dst))
        if meta['new']==meta['old']:dst.unlink();return
        if meta['old'] is not None:
            copy_checked(target,path_at(original,name,True),meta['old'])
        items.append(meta)
    with zipfile.ZipFile(base_zip) as az,zipfile.ZipFile(new_zip) as bz:
        a=archive_entries(az,base_tag);b=archive_entries(bz,new_tag)
        # Protect user-owned settings and fail closed for unrecognized stock edits.
        for name,entry in a.items():
            path=path_at(root,name)
            if name=='index.html':
                need(strip_patch(read_limited(path))==strip_patch(az.read(entry)),'Unknown Fluidd index modification; manual review required')
            elif name=='config.json':
                local_cfg=sha(path)!=zhash(az,entry)
                if local_cfg:need(isinstance(json_file(path),dict),'Invalid local Fluidd config')
            else:need(sha(path)==zhash(az,entry),'Unknown modification of stock asset '+name)
        for name in sorted(b):
            if repair and name!='index.html':continue
            target=path_at(root,name)
            if name not in a and target.exists():
                need(sha(target)==zhash(bz,b[name]),'Custom/retained asset collision '+name)
            if name=='config.json' and local_cfg:
                # Preserve exact setting bytes, not a blind schema merge.
                continue
            if name=='index.html':
                staged(name,patch_index(bz.read(b[name])))
            else:staged(name,z=bz,entry=b[name])
        for name in PATCHES:
            current=path_at(root,name)
            if current.exists():need(regular(current).stat().st_size>0,'Empty existing Barracuda asset')
            else:staged(name,read_limited(HERE/'patches'/name))
    manifest={'source':base_tag,'target':new_tag,'files':items,'preserved_local_config':local_cfg}
    atomic_json(tx/'manifest.json',manifest)
    atomic_json(tx/'state.json',{'state':'prepared'})
    fsync_dir(tx)
    return manifest
def txn_state(tx,s):
    atomic_json(tx/'state.json',{'state':s})
def live_replace(target,staged,meta,root):
    mode=meta.get('mode',0o644);st=root.stat();uid=meta.get('uid',st.st_uid);gid=meta.get('gid',st.st_gid)
    fd,tmp=tempfile.mkstemp(prefix='.madman-',dir=str(target.parent))
    try:
        with os.fdopen(fd,'wb') as f,regular(staged).open('rb') as src:
            os.fchown(f.fileno(),uid,gid);os.fchmod(f.fileno(),mode)
            shutil.copyfileobj(src,f,length=128*1024);f.flush();os.fsync(f.fileno())
        os.replace(tmp,target);fsync_dir(target.parent)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def audit(root):
    try:
        b=read_limited(path_at(root,'index.html'))
        ui=BLOCK in b and all(regular(path_at(root,n)).stat().st_size>0 for n in PATCHES)
    except Exception:ui=False
    bridge=(root/'webcam_bridge.py').is_file()
    nginx=(root/'nginx/nginx.conf').is_file()
    return ui,bridge,nginx
def rollback(root,tx):
    manifest=json_file(tx/'manifest.json');items=manifest['files'];original=tx/'original'
    for m in items:
        need(hash_or_none(path_at(root,m['path'])) in (m['old'],m['new']),'Later edit prevents rollback: '+m['path'])
        if m['old'] is not None:need(sha(path_at(original,m['path']))==m['old'],'Backup checksum mismatch')
    txn_state(tx,'restoring')
    # Existing files first and index last, then remove new-only files.
    for m in sorted((i for i in items if i['old'] is not None),key=lambda i:(i['path']=='index.html',i['path'])):
        t=path_at(root,m['path'],True)
        current=hash_or_none(t);need(current in (m['old'],m['new']),'Concurrent edit during rollback: '+m['path'])
        if current!=m['old']:live_replace(t,path_at(original,m['path']),m,root)
    for m in items:
        if m['old'] is None:
            t=path_at(root,m['path'])
            if t.exists():need(sha(t)==m['new'],'New asset changed');t.unlink();fsync_dir(t.parent)
    txn_state(tx,'restored')
def activate(root,tx,idle_check=idle,probe=None):
    m=json_file(tx/'manifest.json');items=m['files'];stage=tx/'stage'
    if not items:txn_state(tx,'restored');return
    idle_check()
    for item in items:
        need(hash_or_none(path_at(root,item['path']))==item['old'],'Live Fluidd changed during staging')
        need(sha(path_at(stage,item['path']))==item['new'],'Staged file checksum changed')
    txn_state(tx,'applying')
    try:
        for i in sorted(items,key=lambda i:(i['path']=='index.html',i['path'])):
            t=path_at(root,i['path'],True)
            need(hash_or_none(t)==i['old'],'Concurrent live edit '+i['path'])
            live_replace(t,path_at(stage,i['path']),i,root)
        for i in items:need(sha(path_at(root,i['path']))==i['new'],'Installed checksum mismatch')
        need(installed(root)==m['target'] and audit(root)[0],'Updated Fluidd patch verification failed')
        if probe:probe(m['target'])
        txn_state(tx,'installed')
    except Exception:
        # Only web files are reverted; no machine or firmware restart.
        rollback(root,tx)
        raise
def active_tx():
    p=STORE/'last.json'
    if not p.exists():return None,None
    x=json_file(p);name=x.get('name')
    need(isinstance(name,str) and re.fullmatch(r'tx-\d+-\d+',name),'Invalid transaction pointer')
    t=STORE/name;need(t.is_dir() and not t.is_symlink(),'Missing backup transaction')
    s=json_file(t/'state.json')['state'];return t,s
def routes():
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    result={}
    for name,url,check in (
        ('mirror','http://127.0.0.1:4408/guppy-screen/',lambda b:b'mirror.js' in b and (b'Sick Fish Barracuda' in b or b'Guppy Screen' in b)),
        ('camera','http://127.0.0.1:8080/snapshot',lambda b:b.startswith(b'\xff\xd8'))):
        try:
            with op.open(url,timeout=4) as f: result[name]=bool(check(f.read(65536 if name=='mirror' else 2)))
        except Exception:result[name]=False
    return result
def web_probe(tag,before=None):
    # A fresh HTTP request verifies the running nginx is serving new release.
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open('http://127.0.0.1:4408/release_info.json',timeout=6) as f:
        meta=json.loads(f.read(65536))
    need(meta.get('version')==tag,'Local Fluidd HTTP version check failed')
    with op.open('http://127.0.0.1:4408/',timeout=6) as f:
        b=f.read(MAX_FILE+1)
    need(len(b)<=MAX_FILE and BLOCK in b,'Live Fluidd HTTP Barracuda patch check failed')
    if before:
        after=routes()
        for key,was_working in before.items():need(not was_working or after.get(key),key+' route was healthy before update but now unavailable')
def fluidd_apply(expected=None,repair=False):
    idle();tag=installed()
    tx,s=active_tx()
    need(s not in ('applying','restoring','prepared'),'Incomplete Fluidd transaction; use Rollback first')
    base=baseline_for(tag)
    if repair:new=base;target=tag
    else:
        rel=release(FLUIDD_REPO);target=rel['tag_name']
        need(target==expected and version(target)>version(tag),'Release changed or downgrade; check again')
        new=fetch_asset(asset(rel,'fluidd.zip'),STORE/('fluidd-'+target+'.zip'),lambda s:report(s))
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(new) as b:
        ae=archive_entries(a,tag);be=archive_entries(b,target)
        estimate=sum(x.file_size for x in ae.values())+sum(x.file_size for x in be.values())+32*1024*1024
    need(shutil.disk_usage(str(STORE)).free>=max(160*1024*1024,estimate),'Insufficient disk space for staging and backup (at least 160 MiB)')
    # Make transaction durable. The pointer is updated only after complete staging.
    tx=STORE/('tx-%d-%d'%(int(time.time()),os.getpid()))
    report('Auditing installed Fluidd and staging verified files...')
    try:m=prepare(FLUIDD,base,tag,new,target,tx,repair)
    except Exception:
        # No live edits during preparation.
        if tx.is_dir():shutil.rmtree(tx)
        raise
    if not m['files']:
        shutil.rmtree(tx)
        report('All Fluidd integration patches already present.')
        return
    atomic_json(STORE/'last.json',{'name':tx.name})
    report('Publishing web assets; preserving native printer services...')
    before=routes()
    activate(FLUIDD,tx,probe=lambda tag:web_probe(tag,before))
    report(('Fluidd '+target+' installed and patched. Refresh browser.' if not repair else 'Barracuda web patches restored. Refresh browser.')+
           (' Local config retained.' if m['preserved_local_config'] else ''))
def inspect_moon():
    native=False;real=False
    try:
        for p in Path('/proc').iterdir():
            if not p.name.isdigit():continue
            try:
                comm=(p/'comm').read_text().strip()
                cmd=(p/'cmdline').read_bytes().split(b'\0')
                if comm.startswith('nexusp') or any(x.endswith(b'/nexusp') for x in cmd):native=True
                if comm.startswith('python') and (any(x.endswith(b'/moonraker.py') or x.endswith(b'/moonraker/__main__.py') for x in cmd) or b'moonraker' in cmd and b'-m' in cmd):real=True
            except OSError:continue
    except OSError:pass
    try:info=local_json('server/info')
    except Exception:info={}
    core=str(info.get('moonraker_version','unknown'))[:60]
    if native:return 'native','Creality NEXUSP (firmware managed)',False
    if not real:return 'unknown','API service not identified',False
    if 'update_manager' not in info.get('components',[]):return 'standalone',core+' (manager unavailable)',False
    try:
        status=local_json('machine/update/status')
        m=status.get('version_info',{}).get('moonraker',{})
        good=(status.get('busy') is False and m.get('is_valid') is True and m.get('is_dirty') is False
              and m.get('corrupt') is not True and m.get('pristine') is not False and
              m.get('version') and m.get('remote_version') and m['version']!=m['remote_version'] and
              str(m.get('owner','')).lower()=='arksine' and str(m.get('repo_name','')).lower()=='moonraker')
        return 'standalone',str(m.get('version',core))[:64],bool(good)
    except Exception:return 'standalone',core+' (manager unavailable)',False
def moon_apply():
    idle()
    mode,_,can=inspect_moon()
    need(mode=='standalone' and can,'Native/unknown API or unsupported Moonraker update manager; no change')
    report('Requesting only Moonraker update via its own official manager...')
    # No OS, Klipper, Creality, or full update endpoint.
    try:local_json('machine/update/moonraker','POST')
    except Exception:
        report('Moonraker reply lost or rejected. Inspect its logs and check again; do not retry blindly.');return
    report('Moonraker manager accepted request. Recheck after service returns.')
def alliance_candidates():
    # Full RC packages are not executable UI updates. Discover stable U releases
    # independently of GitHub's latest label. Do not download large firmware files.
    result={}
    for page in range(1,5):
        url='https://api.github.com/repos/'+REPO+'/releases?per_page=30&page='+str(page)
        with github_open(url) as r:raw=r.read(MAX_JSON+1)
        need(len(raw)<=MAX_JSON,'Oversize Alliance release list')
        rows=json.loads(raw)
        need(isinstance(rows,list) and len(rows)<=30,'Invalid Alliance release list')
        for rel in rows:
            need(isinstance(rel,dict),'Invalid Alliance release entry')
            tag=rel.get('tag_name','')
            if (not rel.get('draft') and not rel.get('prerelease')
                    and isinstance(rel.get('assets'),list)
                    and re.fullmatch(r'U[1-9]\d{0,3}',str(tag))
                    and uversion(tag)>uversion(VERSION)):
                result[tag]=rel
        if len(rows)<30:break
    return sorted(result.values(),key=lambda rel:uversion(rel['tag_name']),reverse=True)

def alliance_check():
    latest=release(REPO)
    tag=latest.get('tag_name','')
    full=bool(re.fullmatch(r'RC[1-9]\d*(?:\.\d+)+',str(tag)))
    if not full:uversion(tag)
    candidates=alliance_candidates()
    # Also handle a latest U release during GitHub's listing propagation.
    if (not full and uversion(tag)>uversion(VERSION)
            and not any(rel['tag_name']==tag for rel in candidates)):
        candidates.append(latest)
        candidates.sort(key=lambda rel:uversion(rel['tag_name']),reverse=True)
    for rel in candidates:
        try:
            m,_=manifest_for(rel)
            if m['base_version']==VERSION:
                return tag,rel['tag_name'],True
        except (RuntimeError,ValueError,KeyError,TypeError,urllib.error.HTTPError):
            # A non-compatible or incomplete published release is not installable.
            continue
    return tag,tag if full else VERSION,False

def manifest_for(rel):
    tag=rel.get('tag_name');uversion(tag)
    mpath=fetch_asset(asset(rel,'madman-update.json'),STORE/'madman-update.json',limit=65536)
    m=json_file(mpath)
    compatible=(m.get('schema')==1 and m.get('kind')=='incremental') or (m.get('schema')==2 and m.get('kind')=='backend' and tag=='U33' and m.get('base_version')=='U32')
    need(compatible and m.get('product')=='K1Max-CFS-C-Madman' and m.get('release')==tag,'Unsupported Alliance update manifest')
    base=m.get('base_version');uversion(base)
    name=m.get('asset','');need(re.fullmatch(r'K1Max-Guppy-Barracuda-U[1-9]\d{0,3}\.zip',name),'Invalid Alliance package name')
    need(name=='K1Max-Guppy-Barracuda-'+tag+'.zip','Package/tag mismatch')
    a=asset(rel,name);need(m.get('sha256')==a[1],'Alliance manifest / asset SHA-256 mismatch')
    return m,a
def madman_stage(expected):
    # Confirmation is on the screen; the GUI worker stays alive independently
    # when the old framebuffer process is deliberately stopped.
    need(uversion(expected)>uversion(VERSION),'Release is not a newer U-number update')
    rel=release(REPO,expected);tag=rel['tag_name']
    need(tag==expected and not rel.get('prerelease') and not rel.get('draft'),'Selected update is not published stable')
    m,a=manifest_for(rel);need(m['base_version']==VERSION,'Not a direct compatible update')
    idle()
    target=fetch_asset(a,STORE/m['asset'],lambda msg:report(msg))
    if m.get('kind')=='backend':
        if os.getsid(0)!=os.getpid():os.setsid()
        backend_apply(target)
        report('R18 backend installed successfully.',madman_installed=tag,
               madman_latest=tag,can_madman=False,staged='',busy=False)
        return
    # Check exact baseline and ZIP before telling the display to restart.
    with zipfile.ZipFile(target) as z:
        rows=ui_validate(z,VERSION,tag)
        for n,dst in UI_FILES.items():
            need(sha(regular(dst))==rows[n]['old'],'Unexpected installed baseline '+n)
    report('Verified. Installing Sick Fish Barracuda; display will restart.',can_madman=False)
    if os.getsid(0)!=os.getpid():
        os.setsid()
    w=SimpleNamespace(STORE=STORE,VERSION=VERSION,idle=idle,fsync_dir=fsync_dir,
                      atomic_json=atomic_json,json_file=json_file)
    ui_apply(w,target,tag)
    report('Sick Fish Barracuda '+tag+' installed successfully.',madman_installed=tag,
           madman_latest=tag,can_madman=False,staged='',busy=False)
def inspect():
    try:tag=installed()
    except Exception:tag='Unknown'
    ui,bridge,nginx=audit(FLUIDD)
    try:tx,s=active_tx();undo=s in ('installed','applying','restoring','prepared')
    except Exception:undo=False;s='unknown'
    mode,moon,can_moon=inspect_moon()
    report(fluidd_installed=tag,patch_state='Barracuda integration present' if ui else 'Barracuda web patch missing / unknown',
        bridge_state='Camera bridge + nginx files present' if bridge and nginx else 'Camera bridge / nginx file missing',
        moon_mode=mode,moon_installed=moon,can_moon=can_moon,madman_installed=VERSION,
        madman_repo=REPO,can_rollback=undo,transaction=s or 'none')
    return tag
def check_all():
    tag=inspect()
    report('Checking official Fluidd release...',fluidd_latest='Checking',moon_latest='Checking',madman_latest='Checking',can_fluidd=False,can_madman=False)
    results=[]
    try:
        f=release(FLUIDD_REPO);new=f['tag_name'];valid=version(new)>version(tag)
        if valid:asset(f,'fluidd.zip')
        report(fluidd_latest=new,can_fluidd=valid)
        results.append('Fluidd checked')
    except Exception as exc:report(fluidd_latest='Check failed',can_fluidd=False);results.append('Fluidd: '+str(exc)[:65])
    try:
        report('Checking upstream Moonraker release...')
        m=release(MOON_REPO);report(moon_latest=str(m['tag_name'])[:64])
        results.append('Moonraker checked')
    except Exception as exc:report(moon_latest='Check failed');results.append('Moonraker: '+str(exc)[:65])
    try:
        report('Checking Alliance GitHub releases...')
        full,new,can=alliance_check()
        report(madman_latest=new,can_madman=can)
        results.append('Alliance '+full+(' | UI '+new+' ready' if can else ' | UI '+VERSION+' current/no compatible update'))
    except urllib.error.HTTPError as exc:
        if exc.code==404:report(madman_latest='No public release',can_madman=False);results.append('Alliance: no release yet')
        else:report(madman_latest='Check failed',can_madman=False);results.append('Alliance: HTTP '+str(exc.code))
    except Exception as exc:report(madman_latest='Check failed',can_madman=False);results.append('Alliance: '+str(exc)[:65])
    report(' | '.join(results))
def ui_drop_inherited_fds():
    # Enumerate Linux process descriptors. listdir has closed its own fd
    # before returning, so EBADF is harmless if it appears in the listing.
    import errno
    for name in os.listdir('/proc/self/fd'):
        if not name.isdigit() or int(name)<=2:continue
        try:os.close(int(name))
        except OSError as exc:
            if exc.errno!=errno.EBADF:raise
    # Detach from the old GUI session. This worker survives its parent.
    if os.getsid(0)!=os.getpid():os.setsid()

def ui_redirect_log():
    # The old GUI's stdout is trial-console.log. The start script truncates
    # that file, and cats it on failure. Inheriting it creates a self-copy
    # loop. Use a separate root-private, one-transaction log instead.
    path=STORE/'direct-ui-worker.log'
    fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        st=os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_uid==0 and st.st_nlink==1,
             'Unsafe direct UI worker log')
        os.fchmod(fd,0o600)
        os.ftruncate(fd,0)
        os.dup2(fd,1)
        os.dup2(fd,2)
    finally:
        if fd>2:os.close(fd)
    fd=os.open('/dev/null',os.O_RDONLY)
    try:os.dup2(fd,0)
    finally:
        if fd>2:os.close(fd)

def run(action,expected=''):
    need(os.geteuid()==0,'Run as root')
    secure_dir(RUN);secure_update_store(STORE)
    if action=='madman':ui_drop_inherited_fds()
    with open(str(RUN/'worker.lock'),'a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action=='madman':ui_redirect_log()
        global STATE
        try:
            prev=json_file(RUN/'status.json')
            if isinstance(prev,dict):STATE=prev
        except Exception:STATE={}
        report('Working...',busy=True,error=False,action=action)
        try:
            if action=='inspect':
                inspect();report('Ready. Check for updates.')
            elif action=='check':check_all()
            elif action=='fluidd':fluidd_apply(expected);inspect();report(can_fluidd=False)
            elif action=='repair':fluidd_apply(repair=True);inspect()
            elif action=='rollback':
                idle();t,s=active_tx();need(t and s in ('installed','applying','restoring','prepared'),'No restore point')
                rollback(FLUIDD,t);inspect();report('Previous Fluidd files restored. Refresh browser.',can_fluidd=False)
            elif action=='moonraker':moon_apply();inspect();report(can_moon=False)
            elif action=='madman':madman_stage(expected)
            else:raise RuntimeError('Unknown update operation')
            report(busy=False)
        except Exception as e:
            try:inspect()
            except Exception:pass
            report('STOP: '+str(e),busy=False,error=True,can_fluidd=False,can_madman=False)
            raise

# Exact GUI-only transaction engine (from RC5.1 runtime/auto-update.py)
P=Path
UI_BASE=P('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
UI_FILES={'guppyscreen': UI_BASE/'guppyscreen',
       'binary.sha256': UI_BASE/'binary.sha256',
       'update-center.py': UI_BASE/'update-center-tool/update-center.py'}
UI_LIMIT=20*1024*1024
def ui_need(ok,msg):
    if not ok: raise RuntimeError(msg)
def ui_sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return h.hexdigest()
def ui_regular(p):
    ui_need(p.is_file() and not p.is_symlink() and not p.parent.is_symlink(),'Unsafe file '+str(p))
    return p
def ui_validate(z,base,tag):
    """Require a small, exact plan. Only the three fixed GUI files are writable."""
    names=z.namelist()
    ui_need(len(names)==len(set(names)) and set(names)=={'update-plan.json',*UI_FILES},'Unexpected update ZIP layout')
    for i in z.infolist():
        ui_need(0<i.file_size<=UI_LIMIT and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG),'Bad ZIP member')
    ui_need(z.getinfo('update-plan.json').file_size<=16384,'Oversize update plan')
    p=json.loads(z.read('update-plan.json'))
    ui_need(p.get('schema')==1 and p.get('base_version')==base and p.get('release')==tag,'Update plan version mismatch')
    rows=p.get('files')
    ui_need(isinstance(rows,dict) and set(rows)==set(UI_FILES),'Incomplete UI plan')
    for n,h in rows.items():
        ui_need(isinstance(h,dict) and set(h)=={'old','new'} and all(isinstance(v,str) and re.fullmatch('[a-f0-9]{64}',v) for v in h.values()),'Bad hash record')
        s=hashlib.sha256()
        with z.open(n) as f:
            for b in iter(lambda:f.read(65536),b''):s.update(b)
        ui_need(s.hexdigest()==h['new'],'Member checksum mismatch '+n)
    ui_need(z.read('binary.sha256').decode().strip()==rows['guppyscreen']['new']+'  guppyscreen','Binary checksum mismatch')
    return rows
def ui_replace(src,dst):
    meta=ui_regular(dst).stat()
    fd,tmp=tempfile.mkstemp(prefix='.alliance-ui-',dir=str(dst.parent))
    try:
        with os.fdopen(fd,'wb') as out, ui_regular(src).open('rb') as f:
            shutil.copyfileobj(f,out,65536);os.fchmod(out.fileno(),stat.S_IMODE(meta.st_mode));os.fchown(out.fileno(),meta.st_uid,meta.st_gid);out.flush();os.fsync(out.fileno())
        os.replace(tmp,dst)
        d=os.open(str(dst.parent),os.O_RDONLY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def ui_status_file(worker):
    return worker.STORE/'automatic-ui-transaction.json'
def ui_running():
    return subprocess.call(['pidof','guppyscreen'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)==0
def ui_stop(worker):
    worker.idle()
    if ui_running():subprocess.check_call(['sh',str(UI_BASE/'stop-fb1-trial.sh')])
    ui_need(not ui_running(),'Screen still running')
def ui_start(worker):
    worker.idle()
    if not ui_running():subprocess.check_call(['sh',str(UI_BASE/'start-fb1-trial.sh')])
    ui_need(ui_running(),'Screen failed to restart')
def ui_restore(worker):
    journal=ui_status_file(worker)
    ui_need(journal.is_file(),'No previous UI transaction')
    rec=worker.json_file(journal)
    ui_need(rec['state'] in ('prepared','applying','installed','restoring'),'No recoverable UI transaction')
    backup=worker.STORE/rec['backup']
    ui_need(backup.is_dir() and not backup.is_symlink() and backup.parent==worker.STORE and backup.name.startswith('ui-backup-'),'Invalid backup')
    ui_need(set(rec['files'])==set(UI_FILES),'Invalid rollback journal')
    for n,row in rec['files'].items():
        ui_need(n in UI_FILES and ui_sha(ui_regular(backup/n))==row['old'],'Invalid rollback backup')
        ui_need(ui_sha(ui_regular(UI_FILES[n])) in (row['old'],row['new']),'Later manual edit; refusing to overwrite '+n)
    ui_stop(worker)
    rec['state']='restoring';worker.atomic_json(journal,rec)
    for n,dst in UI_FILES.items():ui_replace(backup/n,dst)
    ui_start(worker)
    rec['state']='restored';worker.atomic_json(journal,rec)
def ui_apply(worker,archive,tag):
    journal=ui_status_file(worker)
    if journal.exists():
        state=worker.json_file(journal)['state']
        ui_need(state in ('installed','restored'),'Previous interrupted transaction; run restore before updating')
    with zipfile.ZipFile(archive) as z:
        rows=ui_validate(z,worker.VERSION,tag)
        for n,dst in UI_FILES.items():ui_need(ui_sha(ui_regular(dst))==rows[n]['old'],'Unexpected installed baseline '+n)
        worker.idle()
        backup=P(tempfile.mkdtemp(prefix='ui-backup-',dir=str(worker.STORE)))
        stage=P(tempfile.mkdtemp(prefix='ui-stage-',dir=str(worker.STORE)))
        prepared=False
        try:
            for n,dst in UI_FILES.items():
                shutil.copyfile(dst,backup/n)
                with z.open(n) as src,(stage/n).open('wb') as out:shutil.copyfileobj(src,out,65536)
                ui_need(ui_sha(backup/n)==rows[n]['old'] and ui_sha(stage/n)==rows[n]['new'],'Staging checksum mismatch')
            # Backups remain recoverable even if the process or printer loses power.
            for p in backup.iterdir():
                with p.open('rb') as f:os.fsync(f.fileno())
            worker.fsync_dir(backup);worker.fsync_dir(worker.STORE)
            rec={'state':'prepared','backup':backup.name,'files':rows,'base':worker.VERSION,'release':tag}
            worker.atomic_json(journal,rec);prepared=True
            ui_stop(worker)
            worker.idle()
            for n,dst in UI_FILES.items():ui_need(ui_sha(dst)==rows[n]['old'],'Baseline changed after staging')
            rec['state']='applying';worker.atomic_json(journal,rec)
            for n,dst in UI_FILES.items():ui_replace(stage/n,dst)
            for n,dst in UI_FILES.items():ui_need(ui_sha(dst)==rows[n]['new'],'Installed hash mismatch')
            ui_start(worker);rec['state']='installed';worker.atomic_json(journal,rec)
            print('PASS: UI update',tag,'installed. No Klipper, CFS, network or configuration changes.')
        except Exception:
            if prepared:
                try:ui_restore(worker)
                except Exception as e:print('Rollback deferred:',e,'Backup:',backup,file=sys.stderr)
            raise
        finally:shutil.rmtree(stage)

# R18 backend update: fixed paths, reviewed hashes, no downloaded code execution.
BACKEND_TARGET='491c8cedcc7b1c2f3d8a16706b4cd10c996b8b9b78f8ed8a0b1c5d19c06a8635'
BACKEND_BASES={
    'a3e880f141ed6ae75d34aa713bd762ed55a59a00abcc8e5d57d058b2d435e52e',
    '5eef49bdc5950f6f7524f580fe8e1ecd5af3a14f9555011f52445dd039465200',
    'beba46a068c7a979268580573f6bb1fcd721ab1e3c3600507b1fc72bfcfd46f6',
    '91e4d1fabc8410f9d1829f180e3ca44c6430cc1bdecd0ae4c9103496663720f5',
    'a88cc502325e963104bec2f1d23735fe2cd5ac322d3e9bfc4097bc5bb999344e',
    BACKEND_TARGET}
LAB_HASH='b0d84f36c84942363c58ffb45764c17dee35197f7fe8b58e05efcd8f04f9fd64'
SILK_DEFAULT = [-40.0, 3600.0, 0.0, -14.0, 1.0, 225.0, 2.0, 0.0, -26.0, 500.0, 0.0, -22.0]
def backend_migrate(data):
    # One-time migration only. Translate the known legacy PLA profiles into
    # editable defaults. Keep genuinely customized profiles byte-for-value;
    # no profile will be reset on a later installation or Klipper startup.
    result = dict(data)
    notices = []
    for name in ('Generic PLA', 'Generic PLA-Silk'):
        old = data.get(name)
        if name == 'Generic PLA-Silk' and old == [-4, 6000, 8, -12, 1, 200, 3, 0, -12, 3600, 0, -22, -4, 1080, 2, 0, -40, 480, 0, 0, -40, 480, 0, 0, -20, 480, 0, 0]:
            result[name] = list(SILK_DEFAULT)
            notices.append(name + ': tested three-step profile installed')
            continue
        if not isinstance(old, list) or len(old) < 16:
            notices.append(name + ': custom or unavailable; preserved')
            continue
        if name == 'Generic PLA':
            prefix = [-10,6000,8,0, 2,300,2,0, -10,3600,old[10],0]
            length = 99
            approved_dwell = old[10] in (1,3)
        else:
            prefix = [-4,6000,8,0, 1,200,3,0, -16,3600,old[10],0]
            length = 100
            approved_dwell = old[10] in (2,3)
        tail = [old[i:i+4] for i in range(12,len(old),4)]
        legacy = (approved_dwell and old[:12] == prefix
                  and all(len(row)==4 and -40<=row[0]<0
                          and row[1] in (480,6000) and row[2:]==[0,0]
                          for row in tail)
                  and sum(row[0] for row in tail) == -length)
        if not legacy:
            notices.append(name + ': custom or already migrated; preserved')
            continue
        if name == 'Generic PLA-Silk':
            result[name] = list(SILK_DEFAULT)
        else:
            # Preserve the exact existing working shaping dwell and distance;
            # move the former print-only 208 C target and F480 tail into JSON.
            result[name] = list(prefix)
            result[name][3] = -12
            result[name].extend([-40,480,0,0,-40,480,0,0,-19,480,0,0])
        notices.append(name + ': editable working default installed')
    return result, notices


def backend_payload(z):
    need(VERSION=='U32','Backend update requires U32')
    names=z.namelist()
    need(len(names)==3 and set(names)=={'update-plan.json','cfsc_calibration.py','update-center.py'},'Unexpected backend ZIP layout')
    for i in z.infolist():
        need(0<i.file_size<=200000 and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG),'Invalid backend ZIP member')
    p=json.loads(z.read('update-plan.json'))
    need(p.get('schema')==2 and p.get('base_version')=='U32' and p.get('release')=='U33','Backend update version mismatch')
    backend=z.read('cfsc_calibration.py')
    worker=z.read('update-center.py')
    current=read_limited(HERE/'update-center.py',200000)
    # The successor is exactly this updater with its version changed.
    need(current.count(b"\nVERSION='U32'\n")==1 and worker==current.replace(b"\nVERSION='U32'\n",b"\nVERSION='U33'\n",1),'Unexpected next updater')
    need(sha_bytes(backend)==BACKEND_TARGET and p.get('files')=={'cfsc_calibration.py':BACKEND_TARGET,'update-center.py':sha_bytes(worker)},'Backend payload checksum mismatch')
    compile(backend,'cfsc_calibration.py','exec');compile(worker,'update-center.py','exec')
    return backend,worker

def backend_idle():
    idle()
    s=local_json('printer/objects/query?webhooks&print_stats&virtual_sdcard&pause_resume&idle_timeout&cfs_calibration&cfs_tip_lab&extruder&heater_bed&box')['status']
    need(s['webhooks']['state']=='ready' and s['print_stats']['state'] in ('standby','complete','cancelled') and
         s['virtual_sdcard']['is_active'] is False and s['pause_resume']['is_paused'] is False and
         s['idle_timeout']['state'].lower() in ('ready','idle') and
         s['cfs_calibration']['running'] is False and s['cfs_tip_lab']['running'] is False and
         s['extruder']['target']==s['heater_bed']['target']==0,'Printer must be ready and idle with heaters off')
    b=s['box']
    need(b.get('cutter_filament_sensor') in (0,'0') and
         all(b.get('T%d'%i,{}).get('five_way_sensor')==0 for i in range(1,5) if b.get('T%d'%i,{}).get('state')=='connect'),
         'Unload filament before updating')
    h=local_json('printer/objects/query?filament_switch_sensor%20filament_sensor')['status']
    need(h['filament_switch_sensor filament_sensor']['filament_detected'] is False,'Unload filament at the head before updating')
    return s['cfs_tip_lab']

def backend_check_live(api,data,lab):
    need(lab.get('lab_version')==3 and lab.get('available') is True and lab.get('can_edit') is True and
         lab.get('dirty') is False and not lab.get('external_change') and
         api['revision'](lab['profiles'])==api['revision'](data),'Save or discard unsaved Tip Lab changes first')

def backend_apply(archive):
    import pwd,runpy
    with zipfile.ZipFile(archive) as z:backend,worker=backend_payload(z)
    journal=STORE/'r18-backend.json'
    if journal.exists() or journal.is_symlink():
        need(json_file(journal).get('state') in ('installed','restored'),'Previous backend update interrupted; use saved backup before retrying')
    native=Path('/usr/share/klipper/klippy/extras')
    need(Path('/etc/version').read_text().strip()=='K1MAX_V1.1.0.27.20260703','Unsupported base firmware')
    for name,h in [('virtual_sdcard.pyc','77d1aa01a28557eea3d84eb72d2600ad99ce90ab537306c9dd927861285edc67'),
                   ('print_stats.pyc','4daae69d84a7accfe3bf0a879b4adf85e90720a5cbb7b6390af0ad3234b57ca2')]:
        need(sha(native/name)==h,'Unexpected native module '+name)
    cal=DATA/'GuppyScreen-CFS-C-Calibrator'
    labpath=path_at(DATA,'GuppyScreen-CFS-C-Calibrator/cfsc_tip_lab.py')
    need(sha(labpath)==LAB_HASH,'Unexpected Tip Lab version')
    api=runpy.run_path(str(labpath))
    paths={'calibrator':path_at(DATA,'GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py'),
           'profiles':path_at(DATA,'printer_data/config/form_tip.json'),
           'worker':HERE/'update-center.py'}
    old={k:read_limited(p,200000) for k,p in paths.items()}
    attrs={k:regular(p).stat() for k,p in paths.items()}
    need(sha_bytes(old['calibrator']) in BACKEND_BASES,'Unexpected calibrator revision; no changes made')
    raw,data=api['read_disk'](str(paths['profiles']))
    need(raw==old['profiles'],'Tip Lab changed during inspection')
    backend_check_live(api,data,backend_idle())
    # Migrate only recognized shipped defaults; preserve all custom profiles.
    updated,notices=backend_migrate(data)
    api['validate'](updated)
    new={'calibrator':backend,'profiles':api['formatted'](updated) if updated!=data else raw,'worker':worker}
    owner=pwd.getpwnam('creality')
    owners={k:(v.st_uid,v.st_gid) for k,v in attrs.items()}
    newowners=dict(owners,profiles=(owner.pw_uid,owner.pw_gid))
    modes={k:stat.S_IMODE(v.st_mode) for k,v in attrs.items()}
    backup=Path(tempfile.mkdtemp(prefix='r18-backend-',dir=str(STORE)))
    for k,v in old.items():atomic(backup/k,v)
    rec={'state':'prepared','backup':backup.name,'old_sha256':{k:sha_bytes(v) for k,v in old.items()},
         'new_sha256':{k:sha_bytes(v) for k,v in new.items()},'owner':owners,'mode':modes}
    atomic_json(journal,rec)
    def save_state(state):
        rec['state']=state;atomic_json(journal,rec)
    def write(k,content,own):
        atomic(paths[k],content,modes[k],own)
        st=paths[k].stat()
        need(sha(paths[k])==sha_bytes(content) and (st.st_uid,st.st_gid)==tuple(own),'Verification failed: '+k)
    service='/etc/appetc/init.d/CS55klipper_service'
    changed=[];restart_attempted=False
    try:
        backend_check_live(api,data,backend_idle())
        for k,p in paths.items():
            st=regular(p).stat()
            need(read_limited(p,200000)==old[k] and (st.st_uid,st.st_gid,stat.S_IMODE(st.st_mode))==(*owners[k],modes[k]),'Installed file changed during staging')
        save_state('applying')
        for k in ('calibrator','profiles'):
            if old[k]!=new[k] or owners[k]!=newowners[k]:
                changed.append(k);write(k,new[k],newowners[k])
        # No restart for an already installed backend and unchanged profile values.
        if old['calibrator']!=new['calibrator'] or old['profiles']!=new['profiles']:
            report('Installing verified backend. Klipper will restart once.',can_madman=False)
            restart_attempted=True
            subprocess.check_call([service,'restart'],stdin=subprocess.DEVNULL,timeout=90)
        deadline=time.monotonic()+180
        while True:
            try:
                backend_check_live(api,updated,backend_idle());break
            except Exception:
                if time.monotonic()>=deadline:raise
                time.sleep(3)
        changed.append('worker');write('worker',worker,newowners['worker'])
        save_state('installed')
        for line in notices:print(line)
        print('PASS: R18 backend and Tip Lab ownership verified; backup:',backup)
    except BaseException:
        # Never overwrite a concurrent change. Never auto-restart a busy printer.
        try:
            if restart_attempted:
                # Require ready/idle before an automatic rollback. Otherwise
                # keep the journal and backup, explicitly defer manual recovery.
                backend_idle()
            for k in reversed(changed):
                need(read_limited(paths[k],200000) in (new[k],old[k]),'Concurrent change: '+k)
                write(k,old[k],owners[k])
            if restart_attempted:subprocess.check_call([service,'restart'],stdin=subprocess.DEVNULL,timeout=90)
            save_state('restored')
        except Exception as exc:
            print('Rollback deferred:',exc,'Backup:',backup,file=sys.stderr)
            raise RuntimeError('Backend update interrupted; recovery backup: '+str(backup)) from exc
        raise

if __name__=='__main__':
    try:
        need(len(sys.argv) in (2,3),'Usage: update-center.py inspect|check|fluidd TAG|repair|rollback|moonraker|madman TAG')
        run(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else '')
    except Exception as exc:print('Update Center:',exc,file=sys.stderr);sys.exit(1)
