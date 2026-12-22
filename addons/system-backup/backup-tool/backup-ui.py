#!/usr/bin/env python3
"""Fixed commands for local Guppy Backup panel. No HTTP server or movement."""
import os,sys
# Do not inherit touchscreen, framebuffer, update lock or log handles.
if __name__=='__main__':
    for n in os.listdir('/proc/self/fd'):
        if n.isdigit() and int(n)>2:
            try:os.close(int(n))
            except OSError:pass
import fcntl,hashlib,html,json,re,shutil,stat,time,uuid
from pathlib import Path
import backup as b
import recover

JOB=re.compile(r'backup-[0-9]{8}-[0-9]{6}-[a-f0-9]{8}\Z')
EXPORT=b.DATA/'fluidd'/'alliance-backups'

def json_status(name,obj):
    p=b.RUN/name;tmp=b.RUN/('.tmp-'+uuid.uuid4().hex)
    with tmp.open('x') as f:json.dump(obj,f)
    os.replace(str(tmp),str(p))

def records(plan):
    history=[]
    for d in plan['destinations']:
        root=Path(d['path'])/b.ROOT
        if root.is_symlink() or not root.is_dir():continue
        for p in sorted(root.iterdir(),reverse=True):
            if not JOB.fullmatch(p.name) or p.is_symlink() or not p.is_dir():continue
            try:
                m=p/'manifest.json'
                if m.is_symlink() or not m.is_file() or m.stat().st_size>recover.MAX_MANIFEST:continue
                j=json.loads(m.read_text())
                if j.get('format')!=b.FORMAT or j.get('encryption',{}).get('method')!='ABK1-AES-256-GCM-PBKDF2-SHA256' or not j.get('authentication'):continue
                # These are only display candidates; password-authentication and all
                # ciphertext hashes are required before any export.
                size=sum(s['size'] for n in j['members'] for s in n['segments'])
                w=j.get('warnings',{})
                history.append(dict(kind=d['kind'],job=p.name,bytes=size,warnings=sum(w.values()),created=j['created_utc']))
            except (OSError,ValueError,KeyError,TypeError):continue
    return sorted(history,key=lambda h:h['job'],reverse=True)[:16]

def inspect():
    plan=b.show_plan()
    try:
        from check_idle import query
        query(False);idle=True
    except Exception:idle=False
    json_status('plan.json',dict(ready=True,idle=idle,available_ram_kib=b.mem_available_kb(),
                destinations=[{k:v for k,v in d.items() if k!='mount'} for d in plan['destinations']],
                history=records(plan),estimated_required=plan['estimated_required'],expected_capture=plan['raw_bytes']+plan['data_used'],stamp=int(time.time())))

def safe_export_dir():
    parent=EXPORT.parent
    b.require(parent.is_dir() and not parent.is_symlink(),'Fluidd directory unavailable')
    try:
        EXPORT.mkdir(mode=0o700)
        EXPORT.chmod(0o755)
    except FileExistsError:pass
    st=EXPORT.lstat()
    b.require(stat.S_ISDIR(st.st_mode) and st.st_uid==0 and stat.S_IMODE(st.st_mode)==0o755,'Unexpected download directory')
    return EXPORT

def export_backup(kind,job,password):
    from check_idle import query
    query(False)
    b.require(JOB.fullmatch(job),'Invalid backup ID')
    plan=b.show_plan()
    candidates=[d for d in plan['destinations'] if d['kind']==kind]
    b.require(len(candidates)==1,'Backup destination not uniquely mounted')
    d=candidates[0]
    fd=os.open(d['path'],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    rootfd=jobfd=None
    pending=None
    try:
        st=os.fstat(fd);b.require((os.major(st.st_dev),os.minor(st.st_dev))==tuple(d['mount']['dev']),'Destination changed')
        rootfd=os.open(b.ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
        jobfd=os.open(job,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=rootfd)
        st=os.fstat(jobfd);b.require((os.major(st.st_dev),os.minor(st.st_dev))==tuple(d['mount']['dev']),'Backup folder changed')
        src=Path('/proc/self/fd/'+str(jobfd))
        manifest,key=recover.load_manifest(src,password)
        target=safe_export_dir()
        out=target/job
        b.require(not out.exists() and not out.is_symlink(),'Backup already exported')
        size=sum(s['size'] for n in manifest['members'] for s in n['segments'])
        b.require(shutil.disk_usage(str(target)).free>size+128*1024**2,'Not enough internal space to export')
        pending=target/('.partial-'+uuid.uuid4().hex)
        pending.mkdir(mode=0o700)
        count=0;last=0
        for n in manifest['members']:
            for s in n['segments']:
                h=hashlib.sha256();length=0
                fdesc=os.open(s['file'],os.O_RDONLY|os.O_NOFOLLOW,dir_fd=jobfd)
                with os.fdopen(fdesc,'rb') as f,(pending/s['file']).open('xb') as o:
                    b.require(stat.S_ISREG(os.fstat(f.fileno()).st_mode),'Invalid segment')
                    while True:
                        data=f.read(b.CHUNK)
                        if not data:break
                        length+=len(data);h.update(data);o.write(data);count+=len(data)
                        b.require(length<=s['size'],'Segment too large')
                        now=time.monotonic()
                        if now-last>=2:
                            query(False);last=now
                            b.require(any(m['id']==d['mount']['id'] and m['path']==d['path'] and m['dev']==tuple(d['mount']['dev']) for m in b.mounts()),'Source removed')
                            b.require(b.mem_available_kb()>=32*1024,'Available RAM below threshold')
                            b.emit(busy=True,message='Exporting encrypted files for Fluidd',captured=count,total=size)
                    b.require(length==s['size'] and h.hexdigest()==s['sha256'],'Segment failed verification')
                    o.flush();os.fsync(o.fileno())
        # Re-serialize authenticated data without changing its canonical content.
        with (pending/'manifest.json').open('x') as f:
            json.dump(manifest,f,sort_keys=True,indent=2);f.flush();os.fsync(f.fileno())
        for p in pending.iterdir():p.chmod(0o644)
        pending.chmod(0o755)
        os.rename(str(pending),str(out));pending=None
        # Explicit file links only. Never serve the raw backup directory.
        jobs=[]
        for item in sorted(target.iterdir(),reverse=True):
            if not JOB.fullmatch(item.name) or item.is_symlink() or not item.is_dir():continue
            links=[]
            for p in sorted(item.iterdir()):
                if p.is_symlink() or not p.is_file():continue
                if p.name=='manifest.json' or re.fullmatch(r'[a-zA-Z0-9.-]+\.gz\.abk\.[0-9]{3,}',p.name):
                    links.append('<li><a href="'+html.escape(item.name+'/'+p.name,quote=True)+'" download>'+html.escape(p.name)+'</a></li>')
            if links:jobs.append('<h2>'+html.escape(item.name)+'</h2><ul>'+''.join(links)+'</ul>')
        page='<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Alliance Backup Downloads</title><style>body{background:#101418;color:#f1f4f7;font:17px system-ui;max-width:900px;margin:2em auto;padding:20px}a{color:#5cc8ff}li{padding:6px}</style></head><body><h1>Alliance Electronics Backup Downloads</h1><p>Download every file in a backup. Files are encrypted; use recover.py and your backup password to verify or extract them.</p>'+''.join(jobs)+'</body></html>'
        tmp=target/('.index-'+uuid.uuid4().hex)
        with tmp.open('x') as f:f.write(page);f.flush();os.fsync(f.fileno())
        tmp.chmod(0o644);os.replace(str(tmp),str(target/'index.html'))
        b.emit(busy=False,verified=True,message='Encrypted downloads ready at /alliance-backups/index.html',captured=count,total=size,job=job)
    finally:
        if pending is not None:shutil.rmtree(pending)
        if jobfd is not None:os.close(jobfd)
        if rootfd is not None:os.close(rootfd)
        os.close(fd)

def main():
    b.require(os.geteuid()==0,'Root required')
    os.umask(0o077);b.private_dir(b.RUN)
    # Serialize inspection, backup, and export.
    fd=os.open(str(b.RUN/'worker.lock'),os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            action=sys.argv[1]
            if action=='inspect' and len(sys.argv)==2:
                inspect();return
            b.require(action in ('backup','export') and len(sys.argv)==(3 if action=='backup' else 4),'Invalid action')
            kind=sys.argv[2];b.require(kind in ('internal','usb'),'Invalid destination')
            raw=sys.stdin.buffer.read(513)
            b.require(0<len(raw)<=512,'Invalid password input')
            password=raw.decode('utf-8')
            b.require(len(password)>=12,'Password must be at least 12 characters')
            os.nice(10)
            b.emit(busy=True,message='Preparing backup' if action=='backup' else 'Preparing encrypted export',captured=0)
            if action=='backup':b.run_locked(kind,password)
            else:
                # Hold updater lock while exporting, without touching its configuration.
                updater=Path('/tmp/guppy-update-center');b.private_dir(updater)
                ufd=os.open(str(updater/'worker.lock'),os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
                with os.fdopen(ufd,'a') as u:
                    fcntl.flock(u,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    export_backup(kind,sys.argv[3],password)
            inspect()
        except Exception as e:
            b.emit(busy=False,verified=False,message=str(e))
            if len(sys.argv)>1 and sys.argv[1]=='inspect':
                json_status('plan.json',dict(ready=False,message=str(e)))
            raise
if __name__=='__main__':
    try:main()
    except Exception:sys.exit(1)
