#!/usr/bin/env python3
"""Exact U19/U20 -> U21 worker-only fix and U22 touchscreen restart test."""
import hashlib, importlib.util, json, os, pathlib, subprocess, sys, tempfile, zipfile
from types import SimpleNamespace
from unittest.mock import patch

P=pathlib.Path
ROOT=P(__file__).resolve().parents[2]
OLD = {
    'U19':'d3696f5709df7d2e3a38be992017cc57340acb07aefb0982afeeb024381a14f7',
    'U20':'f66478c655bd1cfb7e989de7740d4438f8c6c2268590a020f547aa29c7e5ebf2',
}
BIN='edaccc265403d4630057ccad1321172ff46f90786fbc6852dae62268563bc077'
SUM='dad18314bd6ae7318717b99ac0d3f93460a9e0e5545e204415623d3907d02b1a'

def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def load(name,p):
    spec=importlib.util.spec_from_file_location(name,p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

# Parent Guppy posix_spawn does not use file actions. Its native input file is
# opened without O_CLOEXEC and holds EVIOCGRAB. Close inherited descriptors
# before obtaining the updater lock; never close the lock or our own fds.
DROP='''def ui_drop_inherited_fds():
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

'''

def fixed_worker(raw):
    need(sha(raw)==OLD['U20'],'Unexpected U20 worker')
    s=raw.decode().replace("VERSION='U20'\n","VERSION='U21'\n",1)
    anchor="def run(action,expected=''):\n"
    need(s.count(anchor)==1,'Unknown run layout')
    s=s.replace(anchor,DROP+anchor,1)
    anchor="    secure_dir(RUN);secure_dir(STORE)\n    with open(str(RUN/'worker.lock'),'a') as lock:\n        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)\n"
    need(s.count(anchor)==1,'Unknown lock layout')
    s=s.replace(anchor,'''    secure_dir(RUN);secure_dir(STORE)
    if action=='madman':ui_drop_inherited_fds()
    with open(str(RUN/'worker.lock'),'a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action=='madman':ui_redirect_log()
''',1)
    return s.encode()

def bootstrap(newhash):
    # Download a pinned data asset, require exact reviewed hash, replace only
    # the helper. Guppy stays running: its button spawns the helper by path.
    return ('''#!/usr/bin/env python3
import fcntl, os, pathlib, stat, sys
from importlib.machinery import SourceFileLoader
P=pathlib.Path
BASE=P('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
WORKER=BASE/'update-center-tool/update-center.py'
OLD='''+repr(OLD)+'''
BIN='''+repr(BIN)+'''
SUM='''+repr(SUM)+'''
NEW='''+repr(newhash)+'''
def main():
    if os.geteuid()!=0:raise RuntimeError('Run as root')
    w=SourceFileLoader('update_worker',str(WORKER)).load_module()
    w.need(w.sha(WORKER)==OLD.get(w.VERSION),'Unexpected worker baseline')
    w.need(w.sha(BASE/'guppyscreen')==BIN and w.sha(BASE/'binary.sha256')==SUM,'Unexpected GUI baseline')
    w.secure_dir(w.RUN);w.secure_dir(w.STORE)
    with (w.RUN/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        w.idle()
        journal=w.ui_status_file(w)
        w.need(w.json_file(journal)['state'] in ('installed','restored'),'Finish interrupted transaction first')
        rel=w.release(w.REPO,'U21-bootstrap')
        a=w.asset(rel,'update-center-u21.py')
        w.need(a[1]==NEW,'Unexpected release checksum')
        target=w.fetch_asset(a,w.STORE/'update-center-u21.py',print)
        w.need(w.sha(target)==NEW,'New worker check failed')
        old=WORKER.read_bytes();st=WORKER.stat()
        backup=w.STORE/('update-center-before-U21-'+w.VERSION+'.py')
        if backup.exists():w.need(w.sha(backup)==OLD[w.VERSION],'Existing backup mismatch')
        else:w.atomic(backup,old)
        w.atomic(WORKER,target.read_bytes(),stat.S_IMODE(st.st_mode),(st.st_uid,st.st_gid))
        w.need(w.sha(WORKER)==NEW,'Installed checksum mismatch')
        print('PASS: U21 updater installed; Guppy, Klipper and configuration untouched.')
if __name__=='__main__':
    try:main()
    except Exception as exc:sys.exit('STOP: '+str(exc))
''').encode()

def build(out):
    previous=load('previous',ROOT/'updates/direct-ui/build.py')
    make=load('make',ROOT/'tools/make-ui-update.py')
    raw=(ROOT/'payload/guppy/update-center-tool/update-center.py').read_bytes()
    engine=(ROOT/'runtime/auto-update.py').read_text()
    b=previous.label_patch((ROOT/'addons/print-preview/guppyscreen-english').read_bytes())
    w19=previous.new_worker(raw,engine)
    w20=w19.replace(b"VERSION='U19'\n",b"VERSION='U20'\n",1)
    need(sha(w19)==OLD['U19'] and sha(w20)==OLD['U20'] and sha(b)==BIN,'Baseline mismatch')
    w21=fixed_worker(w20)
    w22=w21.replace(b"VERSION='U21'\n",b"VERSION='U22'\n",1)
    for w in (w21,w22):compile(w,'worker','exec')
    out.mkdir(parents=True,exist_ok=True)
    (out/'update-center-u21.py').write_bytes(w21)
    (out/'install-u21.py').write_bytes(bootstrap(sha(w21)))
    compile((out/'install-u21.py').read_bytes(),'bootstrap','exec')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=P(tmp)
        for v,w in (('U21',w21),('U22',w22)):
            d=tmp/v;d.mkdir();(d/'guppyscreen').write_bytes(b);(d/'guppyscreen').chmod(0o755)
            (d/'binary.sha256').write_text(BIN+'  guppyscreen\n');(d/'update-center.py').write_bytes(w)
        asset=make.make(tmp/'U21',tmp/'U22','U21','U22',out)
        worker=tmp/'U21/update-center.py'
        # Real subprocess with inherited FD, independent stdout, and session.
        store=tmp/'store';store.mkdir()
        with (tmp/'simulated-touchscreen').open('wb') as f:
            code="""import os,sys,errno,pathlib
from importlib.machinery import SourceFileLoader
w=SourceFileLoader('w',sys.argv[1]).load_module()
w.STORE=pathlib.Path(sys.argv[2])
assert os.fstat(int(sys.argv[3]))
w.ui_drop_inherited_fds()
try:os.fstat(int(sys.argv[3]))
except OSError as e:assert e.errno==errno.EBADF
else:raise AssertionError('Inherited touchscreen FD retained')
assert os.getsid(0)==os.getpid()
# Make the test portable on nonroot GitHub runners; the on-device worker
# requires uid 0 and root-owned files. Stub fstat owner only for this test.
real_fstat=os.fstat
from types import SimpleNamespace
def test_fstat(fd):
    s=real_fstat(fd)
    return SimpleNamespace(st_mode=s.st_mode,st_uid=0,st_nlink=s.st_nlink)
os.fstat=test_fstat
w.ui_redirect_log()
print('PASS: inherited descriptor closed, independent log',flush=True)
"""
            r=subprocess.run([sys.executable,'-B','-c',code,str(worker),str(store),str(f.fileno())],
                pass_fds=(f.fileno(),),capture_output=True,timeout=10)
            need(r.returncode==0 and not r.stdout and b'PASS: inherited descriptor closed' in (store/'direct-ui-worker.log').read_bytes(),
                 'Inherited FD / independent log test failed '+repr(r.stderr))
        helper=load('u21',worker)
        paths={n:tmp/'U21'/n for n in make.NAMES}
        msgs=[]
        with patch.multiple(helper,STORE=store,UI_FILES=paths,idle=lambda:None,
            release=lambda repo:{'tag_name':'U22'},manifest_for=lambda rel:({'base_version':'U21','asset':asset.name},None),
            fetch_asset=lambda *a:asset,report=lambda msg=None,**kw:msgs.append((msg,kw)),
            ui_stop=lambda w:None,ui_start=lambda w:None),patch.object(helper.os,'setsid',lambda:None):
            helper.madman_stage('U22')
            need(helper.sha(paths['update-center.py'])==sha(w22),'U22 install failed')
            need(msgs[-1][1].get('madman_installed')=='U22','Missing U22 success state')
            w=SimpleNamespace(STORE=store,VERSION='U21',idle=lambda:None,fsync_dir=helper.fsync_dir,atomic_json=helper.atomic_json,json_file=helper.json_file)
            helper.ui_restore(w)
            need(helper.sha(paths['update-center.py'])==sha(w21),'Rollback failed')
    print('PASS: real inherited-FD close, independent log, U22 transaction and rollback (mock display)')
    for p in sorted(out.iterdir()):print(sha(p.read_bytes()),p.name)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=P)
    build(p.parse_args().out)
