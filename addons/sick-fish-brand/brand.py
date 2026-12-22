#!/usr/bin/env python3
"""Existing U23/U24 -> U25 rebrand. Only exact UI baseline; native code untouched."""
import os, sys, stat, json, hashlib, shutil, tempfile, zipfile, fcntl, subprocess
from pathlib import Path
from importlib.machinery import SourceFileLoader
G=Path('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
F=Path('/usr/data/fluidd')
BASE=Path('/usr/data/Alliance-Sick-Fish-Branding')
HERE=Path(__file__).resolve().parent
UI={'guppyscreen':G/'guppyscreen','worker':G/'update-center-tool/update-center.py','checksum':G/'binary.sha256'}
OLD={'guppyscreen':'575feee20d20004b04bb3ad5fff80c3c795a56ffeddd2534a5a2df63864dff98',
     'worker':'129db52e705113b480afa077dc297ec530db2e249f73e78bf5efc98668709c02',
     } # checksum file verified against the actual binary below
U24={'guppyscreen':'7088c50a329deaaa46219f5d95d1d9fb9a3c84c4e32aac943f8fcc07fce07b28','worker':'15f6c4c888eb3f17ccd8b68b3e0310a69d866324e4ad511123979b81b50dd9bd'}
NEW={'guppyscreen':'0fa3d03690163df1acce38f26f78809c9ba1b45cc543b02a1a8e3715b0d9c8fc','worker':'5435d6ae8aa762d5f987398d99600941e85d9f3c7806cfeec773126a563d89e1'}
ASSETS={'guppyscreen':HERE/'guppyscreen','worker':HERE/'update-center.py'}
WEB={'header':F/'guppy-screen-link.js','header_template':G/'update-center-tool/patches/guppy-screen-link.js',
     'mirror_html':G/'mirror.html','mirror_js':G/'mirror.js','mirror_server':G/'guppy_mirror.py'}
PATHS=dict(UI,**WEB)
def need(x,msg):
    if not x:raise RuntimeError(msg)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return h.hexdigest()
def regular(p):
    need(p.is_file() and not p.is_symlink() and not p.parent.is_symlink(),'Unsafe file '+str(p))
    return p
def fsyncdir(path):
    fd=os.open(str(path),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def atomic(src,dst):
    meta=regular(dst).stat()
    fd,tmp=tempfile.mkstemp(prefix='.sick-fish-',dir=str(dst.parent))
    try:
        with os.fdopen(fd,'wb') as out,src.open('rb') as inp:
            shutil.copyfileobj(inp,out,65536);os.fchmod(out.fileno(),stat.S_IMODE(meta.st_mode));os.fchown(out.fileno(),meta.st_uid,meta.st_gid);out.flush();os.fsync(out.fileno())
        os.replace(tmp,dst);fsyncdir(dst.parent)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def journal(rec):
    p=BASE/'state.tmp'
    with p.open('w') as f:json.dump(rec,f,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(p,BASE/'state.json');fsyncdir(BASE)
def transform(name,raw):
    if name in ('header','header_template'):
        need(b'guppy-screen-addon' in raw and b'guppy-screen-dialog' in raw and b'ALLIANCE_HEADER_BUTTON_V2' in raw,'Header layout not recognized')
        pairs=((b'Guppy Screen',b'Sick Fish Barracuda'),(b'Printer touchscreen',b'Sick Fish Barracuda'))
    elif name=='mirror_html':
        need(b'mirror.js' in raw and b'touch-surface' in raw,'Mirror HTML layout not recognized')
        pairs=((b'Guppy Screen',b'Sick Fish Barracuda'),(b'Live Guppy touchscreen',b'Live Sick Fish Barracuda touchscreen'))
    elif name=='mirror_js':
        need(b'X-Guppy-Key' in raw and b'guppyMirrorAccessCode' in raw,'Mirror JS layout not recognized')
        pairs=((b'Waiting for Guppy',b'Waiting for Sick Fish Barracuda'),)
    else:
        need(b'X-Guppy-Key' in raw and b'GPR1' in raw,'Mirror server layout not recognized')
        pairs=((b'Guppy is not running',b'Sick Fish Barracuda is not running'),(b'Another browser is touching Guppy',b'Another browser is controlling the screen'),(b'Enter the Guppy access code',b'Enter the Sick Fish Barracuda access code'),(b'Guppy display not available',b'Sick Fish Barracuda display not available'),(b'Guppy input not available',b'Sick Fish Barracuda input not available'))
    need(any(a in raw or b in raw for a,b in pairs),'No reviewed branding labels in '+name)
    for a,b in pairs:raw=raw.replace(a,b)
    return raw
def inspect_ui():
    hashes={n:sha(regular(p)) for n,p in UI.items()}
    isold=all(hashes[n]==OLD[n] for n in ('guppyscreen','worker'))
    isnew=all(hashes[n]==NEW[n] for n in ('guppyscreen','worker'))
    need(isold or isnew or all(hashes[n]==U24[n] for n in ('guppyscreen','worker')),'Unknown or mixed screen version (no changes)')
    need(UI['checksum'].read_text().strip()==hashes['guppyscreen']+'  guppyscreen','Binary checksum file mismatch')
    for n,p in WEB.items():transform(n,regular(p).read_bytes())
    return isnew
def stop(w):
    w.idle();w.ui_stop(w)
def start(w):
    w.ui_start(w)
def restore(w,rec):
    for n,p in PATHS.items():
        need(sha(regular(BASE/'old'/n))==rec['files'][n]['old'],'Backup mismatch '+n)
        need(sha(regular(p)) in (rec['files'][n]['old'],rec['files'][n]['new']),'Later edit '+n)
    stop(w);rec['state']='restoring';journal(rec)
    for n,p in PATHS.items():atomic(BASE/'old'/n,p)
    start(w);rec['state']='restored';journal(rec)
def main():
    need(os.geteuid()==0,'Run as root')
    need(len(sys.argv)==2 and sys.argv[1] in ('check','install','restore'),'Usage: brand.py check|install|restore')
    action=sys.argv[1]
    if action!='restore':
        new=inspect_ui()
        need(all(sha(regular(ASSETS[n]))==NEW[n] for n in ASSETS),'U25 asset checksum mismatch')
    if action=='check':
        print('PASS: exact U25' if new else 'PASS: reviewed U23/U24; branding migration ready');return
    w=SourceFileLoader('active_brand_worker',str(UI['worker'])).load_module()
    w.secure_dir(w.RUN);w.secure_dir(w.STORE)
    with (w.RUN/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);w.idle()
        if action=='restore':
            rec=json.loads(regular(BASE/'state.json').read_text());need(set(rec['files'])==set(PATHS),'Unexpected journal layout')
            restore(w,rec);print('PASS: previous branding restored.');return
        if new and all(transform(n,p.read_bytes())==p.read_bytes() for n,p in WEB.items()):
            print('PASS: U25 already branded');return
        need(not BASE.exists() and not BASE.is_symlink(),'Previous branding transaction exists; review before retry')
        BASE.mkdir(mode=0o700);(BASE/'old').mkdir(mode=0o700);(BASE/'new').mkdir(mode=0o700)
        rows={}
        for n,p in PATHS.items():
            old=BASE/'old'/n;dest=BASE/'new'/n
            shutil.copyfile(p,old)
            if n in ASSETS:
                shutil.copyfile(ASSETS[n],dest)
                need(sha(dest)==NEW[n],'U25 hash mismatch')
            elif n=='checksum':dest.write_text(NEW['guppyscreen']+'  guppyscreen\n')
            else:dest.write_bytes(transform(n,old.read_bytes()))
            for q in (old,dest):
                q.chmod(0o600)
                with q.open('rb') as f:os.fsync(f.fileno())
            rows[n]={'old':sha(old),'new':sha(dest)}
        for p in (BASE/'old',BASE/'new',BASE):fsyncdir(p)
        rec={'state':'prepared','files':rows};journal(rec)
        try:
            stop(w)
            for n,p in PATHS.items():need(sha(p)==rows[n]['old'],'Baseline changed '+n)
            rec['state']='applying';journal(rec)
            for n,p in PATHS.items():atomic(BASE/'new'/n,p)
            for n,p in PATHS.items():need(sha(p)==rows[n]['new'],'Install checksum mismatch '+n)
            start(w);rec['state']='installed';journal(rec)
        except Exception:
            try:restore(w,rec)
            except Exception as e:print('Rollback deferred:',e,file=sys.stderr)
            raise
    print('PASS: Sick Fish Barracuda U25. Refresh Fluidd/Orca; no Klipper, CFS, heater or hardware configuration changes.')
if __name__=='__main__':
    try:main()
    except Exception as e:sys.exit('STOP: '+str(e))
