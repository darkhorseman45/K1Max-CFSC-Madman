"""Release-owned, reversible bind of the reviewed EOF-only native patch."""
import hashlib, os, pathlib, stat, subprocess, tempfile
P = pathlib.Path
TARGET = P('/usr/share/klipper/klippy/extras/virtual_sdcard.pyc')
COPY = P('/usr/data/K1Max-CFSC-Release/virtual_sdcard.end-idle.pyc')
STOCK = '48dd85f8901a6653696461f26591265cab6b97f86df97a723e181d5a61154786'
PATCHED = '77d1aa01a28557eea3d84eb72d2600ad99ce90ab537306c9dd927861285edc67'
OFFSET = 12697
OLD = bytes.fromhex('7c006a11a032641da1010100')
NEW = bytes.fromhex('090009000900090009000900')
def need(ok, message):
    if not ok: raise RuntimeError(message)
def digest(raw): return hashlib.sha256(raw).hexdigest()
def make_patch(raw):
    need(digest(raw)==STOCK and raw[OFFSET:OFFSET+len(OLD)]==OLD,'Unreviewed native virtual SD module')
    data=raw[:OFFSET]+NEW+raw[OFFSET+len(OLD):]
    need(digest(data)==PATCHED,'End-print patch mismatch')
    return data
def owner():
    return COPY.is_file() and not COPY.is_symlink() and os.path.samefile(COPY,TARGET)
def mounted(path):
    return any(len(l.split())>1 and l.split()[1]==str(path) for l in P('/proc/mounts').read_text().splitlines())
def bind():
    target=TARGET.resolve()
    if owner():
        need(digest(COPY.read_bytes())==PATCHED,'End-print mount changed')
        return False
    need(not mounted(target),'Another mount owns virtual SD')
    data=make_patch(target.read_bytes())
    need(not COPY.is_symlink(),'Unexpected end-print patch symlink')
    if COPY.exists():
        need(COPY.is_file() and COPY.read_bytes()==data,'Unexpected end-print patch file')
    else:
        fd,temp=tempfile.mkstemp(prefix='.end-idle-',dir=str(COPY.parent))
        try:
            with os.fdopen(fd,'wb') as f:
                os.fchmod(f.fileno(),0o644);f.write(data);f.flush();os.fsync(f.fileno())
            os.replace(temp,COPY)
        finally:
            if os.path.exists(temp):os.unlink(temp)
    need(COPY.read_bytes()==data,'End-print patch readback differs')
    subprocess.check_call(['mount','--bind',str(COPY),str(target)])
    try:need(owner(),'End-print bind verification failed')
    except BaseException:
        subprocess.check_call(['umount',str(target)]);raise
    return True
def unbind():
    if not owner():
        need(digest(TARGET.read_bytes())==STOCK,'Unexpected active virtual SD module')
        return False
    need(digest(COPY.read_bytes())==PATCHED,'Unexpected end-print patch')
    subprocess.check_call(['umount',str(TARGET.resolve())])
    need(digest(TARGET.read_bytes())==STOCK,'Native virtual SD restore failed')
    return True
