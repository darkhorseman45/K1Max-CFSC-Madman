#!/usr/bin/env python3
"""Explicit, checksum-verified UI update; no downloaded installer is executed."""
import argparse, hashlib, json, os, pathlib, re, shutil, stat, subprocess, sys, tempfile, zipfile, fcntl
from importlib.machinery import SourceFileLoader
P=pathlib.Path
BASE=P('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
FILES={'guppyscreen': BASE/'guppyscreen',
       'binary.sha256': BASE/'binary.sha256',
       'update-center.py': BASE/'update-center-tool/update-center.py'}
LIMIT=20*1024*1024
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return h.hexdigest()
def regular(p):
    need(p.is_file() and not p.is_symlink() and not p.parent.is_symlink(),'Unsafe file '+str(p))
    return p
def validate(z,base,tag):
    """Require a small, exact plan. Only the three fixed GUI files are writable."""
    names=z.namelist()
    need(len(names)==len(set(names)) and set(names)=={'update-plan.json',*FILES},'Unexpected update ZIP layout')
    for i in z.infolist():
        need(0<i.file_size<=LIMIT and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG),'Bad ZIP member')
    need(z.getinfo('update-plan.json').file_size<=16384,'Oversize update plan')
    p=json.loads(z.read('update-plan.json'))
    need(p.get('schema')==1 and p.get('base_version')==base and p.get('release')==tag,'Update plan version mismatch')
    rows=p.get('files')
    need(isinstance(rows,dict) and set(rows)==set(FILES),'Incomplete UI plan')
    for n,h in rows.items():
        need(isinstance(h,dict) and set(h)=={'old','new'} and all(isinstance(v,str) and re.fullmatch('[a-f0-9]{64}',v) for v in h.values()),'Bad hash record')
        s=hashlib.sha256()
        with z.open(n) as f:
            for b in iter(lambda:f.read(65536),b''):s.update(b)
        need(s.hexdigest()==h['new'],'Member checksum mismatch '+n)
    need(z.read('binary.sha256').decode().strip()==rows['guppyscreen']['new']+'  guppyscreen','Binary checksum mismatch')
    return rows
def replace(src,dst):
    meta=regular(dst).stat()
    fd,tmp=tempfile.mkstemp(prefix='.alliance-ui-',dir=str(dst.parent))
    try:
        with os.fdopen(fd,'wb') as out, regular(src).open('rb') as f:
            shutil.copyfileobj(f,out,65536);os.fchmod(out.fileno(),stat.S_IMODE(meta.st_mode));os.fchown(out.fileno(),meta.st_uid,meta.st_gid);out.flush();os.fsync(out.fileno())
        os.replace(tmp,dst)
        d=os.open(str(dst.parent),os.O_RDONLY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def status_file(worker):
    return worker.STORE/'automatic-ui-transaction.json'
def running():
    return subprocess.call(['pidof','guppyscreen'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)==0
def stop(worker):
    worker.idle()
    if running():subprocess.check_call(['sh',str(BASE/'stop-fb1-trial.sh')])
    need(not running(),'Guppy still running')
def start(worker):
    worker.idle()
    if not running():subprocess.check_call(['sh',str(BASE/'start-fb1-trial.sh')])
    need(running(),'Guppy failed to restart')
def restore(worker):
    journal=status_file(worker)
    need(journal.is_file(),'No previous UI transaction')
    rec=worker.json_file(journal)
    need(rec['state'] in ('prepared','applying','installed','restoring'),'No recoverable UI transaction')
    backup=worker.STORE/rec['backup']
    need(backup.is_dir() and not backup.is_symlink() and backup.parent==worker.STORE and backup.name.startswith('ui-backup-'),'Invalid backup')
    need(set(rec['files'])==set(FILES),'Invalid rollback journal')
    for n,row in rec['files'].items():
        need(n in FILES and sha(regular(backup/n))==row['old'],'Invalid rollback backup')
        need(sha(regular(FILES[n])) in (row['old'],row['new']),'Later manual edit; refusing to overwrite '+n)
    stop(worker)
    rec['state']='restoring';worker.atomic_json(journal,rec)
    for n,dst in FILES.items():replace(backup/n,dst)
    start(worker)
    rec['state']='restored';worker.atomic_json(journal,rec)
def apply(worker,archive,tag):
    journal=status_file(worker)
    if journal.exists():
        state=worker.json_file(journal)['state']
        need(state in ('installed','restored'),'Previous interrupted transaction; run restore before updating')
    with zipfile.ZipFile(archive) as z:
        rows=validate(z,worker.VERSION,tag)
        for n,dst in FILES.items():need(sha(regular(dst))==rows[n]['old'],'Unexpected installed baseline '+n)
        worker.idle()
        backup=P(tempfile.mkdtemp(prefix='ui-backup-',dir=str(worker.STORE)))
        stage=P(tempfile.mkdtemp(prefix='ui-stage-',dir=str(worker.STORE)))
        prepared=False
        try:
            for n,dst in FILES.items():
                shutil.copyfile(dst,backup/n)
                with z.open(n) as src,(stage/n).open('wb') as out:shutil.copyfileobj(src,out,65536)
                need(sha(backup/n)==rows[n]['old'] and sha(stage/n)==rows[n]['new'],'Staging checksum mismatch')
            # Backups remain recoverable even if the process or printer loses power.
            for p in backup.iterdir():
                with p.open('rb') as f:os.fsync(f.fileno())
            worker.fsync_dir(backup);worker.fsync_dir(worker.STORE)
            rec={'state':'prepared','backup':backup.name,'files':rows,'base':worker.VERSION,'release':tag}
            worker.atomic_json(journal,rec);prepared=True
            stop(worker)
            worker.idle()
            for n,dst in FILES.items():need(sha(dst)==rows[n]['old'],'Baseline changed after staging')
            rec['state']='applying';worker.atomic_json(journal,rec)
            for n,dst in FILES.items():replace(stage/n,dst)
            for n,dst in FILES.items():need(sha(dst)==rows[n]['new'],'Installed hash mismatch')
            start(worker);rec['state']='installed';worker.atomic_json(journal,rec)
            print('PASS: UI update',tag,'installed. No Klipper, CFS, network or configuration changes.')
        except Exception:
            if prepared:
                try:restore(worker)
                except Exception as e:print('Rollback deferred:',e,'Backup:',backup,file=sys.stderr)
            raise
        finally:shutil.rmtree(stage)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['check','install','restore'])
    a=parser.parse_args()
    need(os.geteuid()==0,'Run on printer as root')
    w=SourceFileLoader('alliance_update',str(regular(FILES['update-center.py']))).load_module()
    w.secure_dir(w.RUN);w.secure_dir(w.STORE)
    with (w.RUN/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if a.action=='restore':restore(w);return
        rel=w.release(w.REPO);tag=rel['tag_name'];w.uversion(tag)
        if w.uversion(tag)<=w.uversion(w.VERSION):print('Already current:',w.VERSION);return
        m,asset=w.manifest_for(rel)
        need(m['base_version']==w.VERSION,'Not a direct compatible update')
        if a.action=='check':print('Available:',tag,'from',w.VERSION);return
        w.idle()
        target=w.fetch_asset(asset,w.STORE/m['asset'],print)
        apply(w,target,tag)
if __name__=='__main__':
    try:main()
    except Exception as exc:sys.exit('STOP: '+str(exc))
