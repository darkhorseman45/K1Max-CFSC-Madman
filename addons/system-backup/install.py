#!/usr/bin/env python3
"""Independent SSH installer for U23 backup panel; replaces three UI files only."""
import fcntl,hashlib,json,os,shutil,stat,sys,tempfile,zipfile
from pathlib import Path
from importlib.machinery import SourceFileLoader
HERE=Path(__file__).resolve().parent
BASE=Path('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
WORKER=BASE/'update-center-tool/update-center.py'
DEST=BASE/'backup-tool'
NAMES={'backup.py','backup-ui.py','secure_stream.py','archive_verify.py','recover.py','check_idle.py'}
U22={'guppyscreen':'edaccc265403d4630057ccad1321172ff46f90786fbc6852dae62268563bc077',
     'binary.sha256':'dad18314bd6ae7318717b99ac0d3f93460a9e0e5545e204415623d3907d02b1a',
     'update-center.py':'de133dfa22bd7b404dae76a96d63927b2a7cfb62a926cf6c4f9ca7cc6583aa4b'}
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(65536),b''):h.update(data)
    return h.hexdigest()
def regular(path):
    need(path.is_file() and not path.is_symlink(),'Missing or unsafe file: '+str(path))
    return path
def check_package():
    records=json.loads(regular(HERE/'package-hashes.json').read_text())
    need(set(records)=={'ui-update.zip'}|{'backup-tool/'+n for n in NAMES},'Invalid package layout')
    for n,h in records.items():need(sha(regular(HERE/n))==h,'Checksum failed: '+n)
    with zipfile.ZipFile(HERE/'ui-update.zip') as z:rows=json.loads(z.read('update-plan.json'))['files']
    need({n:x['old'] for n,x in rows.items()}==U22,'Unexpected package baseline')
    return rows
def main():
    need(os.geteuid()==0,'Run as root from PuTTY when idle')
    need(len(sys.argv)==2 and sys.argv[1] in ('install','status','restore'),'Usage: install.py install|status|restore')
    action=sys.argv[1];rows=check_package()
    paths={'guppyscreen':BASE/'guppyscreen','binary.sha256':BASE/'binary.sha256','update-center.py':WORKER}
    hashes={n:sha(regular(p)) for n,p in paths.items()}
    old={n:x['old'] for n,x in rows.items()};new={n:x['new'] for n,x in rows.items()}
    if action=='status':
        print('U22 baseline:',hashes==old,'U23 files:',hashes==new,'Backup helper:',DEST.is_dir())
        return
    need(hashes==old or hashes==new,'Unexpected installed UI files; no changes')
    w=SourceFileLoader('installed_worker',str(WORKER)).load_module()
    w.secure_dir(w.RUN);w.secure_dir(w.STORE)
    with (w.RUN/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);w.idle()
        if action=='restore':
            need(hashes==new and w.VERSION=='U23','Expected installed U23')
            rec=w.json_file(w.ui_status_file(w));need(rec['base']=='U22' and rec['release']=='U23','Not the U23 transaction')
            w.ui_restore(w)
            print('PASS: U22 display and updater restored. Backup files preserved.');return
        if hashes==new:
            need(DEST.is_dir() and not DEST.is_symlink() and all(sha(regular(DEST/n))==sha(HERE/'backup-tool'/n) for n in NAMES),'U23 helper files incomplete')
            print('U23 already installed.');return
        need(w.VERSION=='U22','Expected U22 worker')
        w.ui_validate(zipfile.ZipFile(HERE/'ui-update.zip'),w.VERSION,'U23')
        # An interrupted install or rollback may have left the exact inert helper.
        if DEST.exists() or DEST.is_symlink():
            need(DEST.is_dir() and not DEST.is_symlink() and DEST.stat().st_uid==0 and stat.S_IMODE(DEST.stat().st_mode)==0o700,'Unexpected backup helper directory')
            need(set(p.name for p in DEST.iterdir())==NAMES and all(sha(regular(DEST/n))==sha(HERE/'backup-tool'/n) for n in NAMES),'Existing backup helper differs; no overwrite')
        else:
            stage=Path(tempfile.mkdtemp(prefix='.backup-tool-',dir=str(BASE)))
            try:
                for n in NAMES:
                    shutil.copyfile(HERE/'backup-tool'/n,stage/n);(stage/n).chmod(0o600)
                    with (stage/n).open('rb') as f:os.fsync(f.fileno())
                w.fsync_dir(stage);os.rename(str(stage),str(DEST));w.fsync_dir(BASE)
            finally:
                if stage.exists():shutil.rmtree(stage)
        w.ui_apply(w,HERE/'ui-update.zip','U23')
        print('PASS: U23 Backup panel installed. No Klipper, CFS-C, firmware or print configuration changes.')
if __name__=='__main__':
    try:main()
    except Exception as e:sys.exit('STOP: '+str(e))
