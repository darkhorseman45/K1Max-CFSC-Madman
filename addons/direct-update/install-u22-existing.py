#!/usr/bin/env python3
"""Offline, exact-baseline migration of existing English-preview U17–U21 builds."""
import fcntl, importlib.util, os, pathlib, shutil, stat, sys, tempfile
from importlib.machinery import SourceFileLoader
P=pathlib.Path
ROOT=P(__file__).resolve().parents[2]
BASE=P('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
HELPER=BASE/'update-center-tool/update-center.py'
WORKERS={
 'U17':'3904b6cf4526d8a50442aff6b4196dabb866b7199760cc4741a8e397f5c3d9a0',
 'U18':'0c712daf9b7a821cfe16651d006597ed26ed945ff29f4d4c92b532c924cd6598',
 'U19':'d3696f5709df7d2e3a38be992017cc57340acb07aefb0982afeeb024381a14f7',
 'U20':'f66478c655bd1cfb7e989de7740d4438f8c6c2268590a020f547aa29c7e5ebf2',
 'U21':'bdc6bbbe1f15fce9d1dc0ed552c66b162853afda9d8217eb6ae9932f4fb9c5d1',
 'U22':'de133dfa22bd7b404dae76a96d63927b2a7cfb62a926cf6c4f9ca7cc6583aa4b',
}
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def main():
    stage=load('stage',ROOT/'addons/direct-update/stage-u22.py')
    stage.need(os.geteuid()==0,'Run as root from SSH while idle')
    engine=load('engine',ROOT/'runtime/auto-update.py')
    make=load('make',ROOT/'tools/make-ui-update.py')
    stage.need(HELPER.is_file() and not HELPER.is_symlink(),'Helper missing or unsafe')
    oldsha=stage.sha(HELPER)
    version=next((v for v,h in WORKERS.items() if h==oldsha),None)
    stage.need(version is not None,'Unknown helper, no changes')
    expected=stage.PREVIEW if version in ('U17','U18') else stage.BINARY
    stage.need(stage.sha(engine.regular(BASE/'guppyscreen'))==expected and (BASE/'binary.sha256').read_text().strip()==expected+'  guppyscreen',
               'Expected matching English-preview variant; see Update Center wiki')
    w=SourceFileLoader('installed_worker',str(HELPER)).load_module()
    stage.need(w.VERSION==version,'Version mismatch')
    w.secure_dir(w.RUN)
    with (w.RUN/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        w.idle()
        # Do not trust files left in a non-root store. Preserve them separately.
        if w.STORE.is_symlink():raise RuntimeError('Unsafe symlink in private store')
        if w.STORE.exists() and w.STORE.stat().st_uid!=0:
            stage.need(w.STORE.is_dir() and 'creality'==__import__('pwd').getpwuid(w.STORE.stat().st_uid).pw_name,
                       'Unknown private directory owner; no changes')
            saved=w.STORE.with_name('update-center.legacy-'+str(int(__import__('time').time())))
            stage.need(not saved.exists() and not saved.is_symlink(),'Backup path exists')
            os.rename(w.STORE,saved)
            print('Previous non-root store preserved:',saved)
        w.secure_dir(w.STORE)
        if version=='U22':
            print('Already running exact U22; no restart or file replacement.');return
        with tempfile.TemporaryDirectory(prefix='rc52-ui-',dir=str(w.STORE)) as temp:
            temp=P(temp);old=temp/'old';old.mkdir();new=temp/'new';new.mkdir()
            for n,path in engine.FILES.items():shutil.copyfile(engine.regular(path),old/n)
            stage.build(new)
            asset=make.make(old,new,version,'U22',temp/'asset')
            engine.apply(w,asset,'U22')
        print('PASS: RC5.2 U22 Update Center ready. No other printer changes.')
if __name__=='__main__':
    try:main()
    except Exception as exc:sys.exit('STOP: '+str(exc))
