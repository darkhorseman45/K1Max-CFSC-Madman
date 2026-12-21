#!/usr/bin/env python3
"""Install or restore the display-only English translation for exact U17."""
import argparse,base64,fcntl,hashlib,os,shutil,struct,subprocess,tempfile,time,zlib
from pathlib import Path

P=Path(__file__).resolve().parent
B=Path('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
F=Path('/usr/data/fluidd')
FILES=[B/'guppyscreen',B/'binary.sha256',F/'guppy-screen-link.js',B/'update-center-tool/patches/guppy-screen-link.js']
D=B/'english-console-u17-backup'
OLD='1150a468bc831859da951f09b7a52eda97ecb682ab3dde93d2ad896ba74b217f'
NEW='b369ed45d3348473edb8bb45f0483dbc49b20a2ee3f4b08e588c070191c9487e'
SIZE=7219336
SUFFIX=b'\n'+(P/'source/english-console.js').read_bytes()
MARK=b'/* BEGIN ALLIANCE_CFS_ENGLISH_V1 */'

def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):h.update(b)
    return h.hexdigest()
def regular(p):
    need(p.is_file() and not p.is_symlink(),'Missing or unexpected symlink: '+str(p))
def verify_package():
    for line in (P/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split('  ',1)
        p=P/name;regular(p);need(digest(p)==expected,'Package checksum failed: '+name)
def exact_read(f,n):
    data=f.read(n);need(len(data)==n,'Truncated binary patch');return data
def reconstruct(base,destination):
    need(digest(base)==OLD,'U17 baseline mismatch')
    parts=sorted((P/'delta').glob('delta-*.b64'))
    need(bool(parts),'No binary patch parts')
    with tempfile.TemporaryFile(dir=str(destination.parent)) as temp:
        decoder=zlib.decompressobj()
        for part in parts:
            with part.open('rb') as src:
                for line in src:
                    chunk=decoder.decompress(base64.b64decode(line.strip(),validate=True))
                    temp.write(chunk)
                    need(temp.tell()<=SIZE*2,'Patch stream too large')
        temp.write(decoder.flush())
        need(decoder.eof and not decoder.unused_data,'Invalid compressed patch')
        temp.seek(0)
        with base.open('rb') as old,destination.open('wb') as out:
            total=0; oldsize=base.stat().st_size
            while True:
                op=exact_read(temp,1)
                if op==b'E':break
                if op==b'C':
                    off,n=struct.unpack('<II',exact_read(temp,8))
                    need(off+n<=oldsize,'Invalid copy address')
                    old.seek(off);source=old
                elif op==b'L':
                    n=struct.unpack('<I',exact_read(temp,4))[0];source=temp
                else:raise RuntimeError('Invalid patch opcode')
                need(n>0 and total+n<=SIZE,'Invalid patch length')
                total+=n
                while n:
                    length=min(n,65536);out.write(exact_read(source,length));n-=length
            need(total==SIZE and not temp.read(1),'Incorrect patch output length')
    need(digest(destination)==NEW,'English binary checksum mismatch')

def backup_path(i):return D/('%d-%s'%(i,FILES[i].name))
def idle():
    import runpy
    runpy.run_path(str(P/'check-idle.py'))['query'](False)
    from urllib.request import urlopen
    import json
    with urlopen('http://127.0.0.1:7125/printer/objects/list',timeout=8) as f:
        names=json.load(f)['result']['objects']
    if 'cfs_tip_lab' in names:
        with urlopen('http://127.0.0.1:7125/printer/objects/query?cfs_tip_lab',timeout=8) as f:
            lab=json.load(f)['result']['status']['cfs_tip_lab']
        need(not lab.get('dirty',False) and not lab.get('external_change',False),'Finish unsaved Tip Lab edits first')
def running():
    return subprocess.call(['pidof','guppyscreen'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)==0
def display(start):
    subprocess.check_call(['/bin/sh',str(B/('start-fb1-trial.sh' if start else 'stop-fb1-trial.sh'))],cwd=str(B))
    for i in range(10):
        if running()==start:
            if start:time.sleep(3);need(running(),'Guppy stopped after launch')
            return
        time.sleep(1)
    raise RuntimeError('Display did not reach expected state')
def copy_meta(src,dst):
    st=src.stat();os.chmod(str(dst),st.st_mode&0o777);os.chown(str(dst),st.st_uid,st.st_gid)
def pair(expected):
    return digest(FILES[0])==expected and FILES[1].read_text().split()[0]==expected

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['check','status','install','restore'])
    args=parser.parse_args()
    for p in FILES:regular(p)
    if args.action=='status':
        print('Guppy SHA256:',digest(FILES[0]))
        print('English console installed:',pair(NEW) and all(p.read_bytes().endswith(SUFFIX) for p in FILES[2:]))
        print('Backup:',D,'present=',D.is_dir());return
    need(os.geteuid()==0,'Run as root')
    verify_package()
    worker=Path('/tmp/guppy-update-center/worker.lock')
    worker.parent.mkdir(parents=True,exist_ok=True)
    with (B/'.english-console.lock').open('a') as lock,worker.open('a') as w:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        fcntl.flock(w,fcntl.LOCK_EX|fcntl.LOCK_NB)
        install=args.action!='restore'
        if args.action=='install' and pair(NEW) and all(p.read_bytes().endswith(SUFFIX) for p in FILES[2:]):
            print('English console already installed.');return
        need(pair(OLD if install else NEW),'Expected exact '+('U17' if install else 'English U17')+' binary and checksum')
        for p in FILES[2:]:
            data=p.read_bytes()
            need((MARK not in data) if install else data.endswith(SUFFIX),'Unexpected translation state: '+str(p))
        idle()
        if args.action=='check':print('PASS: exact U17 and printer idle');return
        if install:
            if not D.exists():
                D.mkdir(mode=0o700)
                for i,p in enumerate(FILES):shutil.copy2(str(p),str(backup_path(i)))
            else:
                need(all(backup_path(i).is_file() for i in range(4)),'Incomplete backup; inspect '+str(D))
            need(digest(backup_path(0))==OLD and backup_path(1).read_text().split()[0]==OLD,'Original U17 backup mismatch')
        else:
            need(digest(backup_path(0))==OLD and backup_path(1).read_text().split()[0]==OLD,'Original U17 backup mismatch')
        staged=[];original=[];changed=[];wasrunning=running();stopped=False
        try:
            for i,p in enumerate(FILES):
                fd,t=tempfile.mkstemp(prefix='.english-stage-',dir=str(p.parent));os.close(fd);t=Path(t);staged.append(t)
                fd,bk=tempfile.mkstemp(prefix='.english-prev-',dir=str(p.parent));os.close(fd);bk=Path(bk);original.append(bk)
                shutil.copyfile(str(p),str(bk));copy_meta(p,bk)
                if i==0:
                    if install:reconstruct(p,t)
                    else:shutil.copyfile(str(backup_path(0)),str(t))
                elif i==1:
                    if install:t.write_text(NEW+'  guppyscreen\n')
                    else:shutil.copyfile(str(backup_path(1)),str(t))
                else:
                    data=p.read_bytes();t.write_bytes(data+SUFFIX if install else data[:-len(SUFFIX)])
                copy_meta(p,t)
            idle()
            if wasrunning:display(False);stopped=True
            idle()
            need(not running(),'Guppy must be stopped before UI replacement')
            for i,p in enumerate(FILES):
                need(digest(p)==digest(original[i]),'Active file changed while staging: '+str(p))
            for i,p in enumerate(FILES):
                os.replace(str(staged[i]),str(p));changed.append(i)
            need(pair(NEW if install else OLD),'Activation checksum mismatch')
            if wasrunning:display(True)
            print('PASS: English console '+('installed' if install else 'removed')+'. Native printer services unchanged.')
        except BaseException:
            if changed:
                # Restore the previous exact UI files, never restart Klipper.
                if running():display(False)
                for i in reversed(changed):os.replace(str(original[i]),str(FILES[i]))
            if wasrunning and not running():
                try:idle();display(True)
                except Exception as e:print('Previous UI files preserved; start Guppy when idle:',e)
            raise
        finally:
            for p in staged+original:
                if p.exists():p.unlink()

if __name__=='__main__':
    try:main()
    except Exception as e:raise SystemExit('STOP: '+str(e))
