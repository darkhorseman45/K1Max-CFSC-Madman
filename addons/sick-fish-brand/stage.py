"""Stage the branded U26 screen and update worker in a fresh staging tree."""
import hashlib, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(65536),b''):h.update(chunk)
    return h.hexdigest()
def stage(guppy):
    guppy=Path(guppy)
    exe=guppy/'guppyscreen'
    worker=guppy/'update-center-tool/update-center.py'
    checks=guppy/'binary.sha256'
    new=sha(ROOT/'guppyscreen')
    pairs=((exe,'guppyscreen','575feee20d20004b04bb3ad5fff80c3c795a56ffeddd2534a5a2df63864dff98'),
           (worker,'update-center.py','129db52e705113b480afa077dc297ec530db2e249f73e78bf5efc98668709c02'))
    for dest,name,old in pairs:
        if dest.is_symlink() or sha(dest)!=old: raise RuntimeError('Unexpected U23 file: '+name)
    for dest,name,_ in pairs:
        src=ROOT/name
        with src.open('rb') as i,dest.open('wb') as o:shutil.copyfileobj(i,o,65536)
        if sha(dest)!=sha(src):raise RuntimeError('U26 verification failed: '+name)
    checks.write_text(new+'  guppyscreen\n')
    exe.chmod(0o755)
    print('PASS: Sick Fish Barracuda U26 branding staged.')
