#!/usr/bin/env python3
"""Visual wizard icon + authenticated Fluidd mirror gesture protocol fix."""
import base64
import hashlib
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time
import zlib

ROOT = Path('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
SCREEN_OLD = '13a0d0f444622e96995e4e8efcf9b15222dcf9254a1b255a29631b49813fdcf2'
SCREEN_NEW = '891bd14ac72e282e5fc643dc20db0dddae4b1b0938ac6e2fed2aa70c1f0e7249'
MIRROR_OLD = '2108ce7348132d70fc15ecbbfcf9f94ccd1bdc25b85c0a53dba92ae38b8ffcc3'
MIRROR_NEW = '908e97aafc403b8b7333f90036c36a1b0a474cfbf5fa4462d8c84f6a36c73fbe'
JS_SHA = '4867a637a7a2f69e615df042655e9c34c552cf8341f644f6fe0b2ef47b9179c2'
ICON_OFFSET = 0x706cec
ICON_SIZE = 64*64*4
ICON_OLD = '420001cbaf85abbbb34c3636baa66313e0d7f23637436ca2f3ba178457cee4a4'
# Exact 64x64 BGRA wizard previously approved for the R8 setup wizard.
ICON = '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'

VALID_OLD = b"action not in ('down','move','up','cancel')"
VALID_NEW = b"action not in ('down','move','up','cancel','tap','drag')"
LOCK = b'        with self.inputs:\n'
VALID_ENDPOINT = b'''        # Older browser clients send a completed gesture in one POST.
        if action == 'drag':
            ex, ey = params.get('end_x'), params.get('end_y')
            if type(ex) is not int or type(ey) is not int or not (0 <= ex < WIDTH and 0 <= ey < HEIGHT):
                raise ValueError('Invalid drag endpoint')
        else:
            ex, ey = x, y
'''
DOWN = b"            if action == 'down':\n"
GESTURE = b'''            if action in ('tap','drag'):
                # Keep a complete browser gesture ordered under the same
                # existing single-controller lock. Native GPR1 packets
                # are unchanged; only the rejected web format is adapted.
                if self.pressed:
                    raise ValueError('Pointer already pressed')
                try:
                    self.send(x, y, 1)
                    self.x, self.y, self.last_input = x, y, time.monotonic()
                    self.client, self.pressed = client, True
                    time.sleep(.05)
                    if action == 'drag':
                        steps = min(6, max(2, max(abs(ex-x),abs(ey-y))//30+1))
                        for i in range(1,steps+1):
                            px = round(x+(ex-x)*i/steps)
                            py = round(y+(ey-y)*i/steps)
                            self.send(px, py, 2)
                            self.x, self.y, self.last_input = px, py, time.monotonic()
                            time.sleep(.05)
                    self.send(ex, ey, 3)
                    self.client, self.pressed = None, False
                    self.x, self.y, self.last_input = ex, ey, time.monotonic()
                    return
                finally:
                    if self.pressed:
                        # An interrupted gesture is canceled, not released
                        # as a click. The native watchdog remains in place.
                        try:
                            self.send(self.x, self.y, 4)
                        except (OSError, RuntimeError):
                            pass
                        self.client, self.pressed = None, False
'''

def need(ok, message):
    if not ok: raise RuntimeError(message)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def patch_screen(raw):
    if sha(raw) == SCREEN_NEW: return raw
    need(sha(raw) == SCREEN_OLD, 'Installed screen differs from the verified current build')
    end = ICON_OFFSET + ICON_SIZE
    need(sha(raw[ICON_OFFSET:end]) == ICON_OLD, 'Unexpected original wizard artwork location')
    art = zlib.decompress(base64.b64decode(ICON))
    need(len(art) == ICON_SIZE, 'Invalid wizard artwork')
    raw = raw[:ICON_OFFSET] + art + raw[end:]
    need(sha(raw) == SCREEN_NEW, 'Wizard screen checksum mismatch')
    return raw

def patch_mirror(raw, verify=True):
    if sha(raw) == MIRROR_NEW: return raw
    need(sha(raw) == MIRROR_OLD, 'Installed mirror server differs from verified version')
    for marker in (VALID_OLD, LOCK, DOWN):
        need(raw.count(marker) == 1, 'Unexpected mirror gesture layout')
    raw=raw.replace(VALID_OLD,VALID_NEW,1).replace(LOCK,VALID_ENDPOINT+LOCK,1).replace(DOWN,GESTURE+DOWN,1)
    compile(raw,str(ROOT/'guppy_mirror.py'),'exec')
    if verify: need(sha(raw) == MIRROR_NEW, 'Unexpected mirror patch checksum')
    return raw

def swap(path,raw,attrs):
    fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
            os.fchown(f.fileno(),attrs.st_uid,attrs.st_gid)
            os.fchmod(f.fileno(),stat.S_IMODE(attrs.st_mode))
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def install():
    need(os.geteuid()==0,'Run as root')
    exe,checks,mirror,js=(ROOT/x for x in ('guppyscreen','binary.sha256','guppy_mirror.py','mirror.js'))
    for p in (exe,checks,mirror,js):need(p.is_file() and not p.is_symlink(),'Missing regular file: '+str(p))
    old={p:p.read_bytes() for p in (exe,checks,mirror)}
    need(old[checks].split()==[sha(old[exe]).encode(),b'guppyscreen'],'Installed screen checksum file differs')
    need(sha(js.read_bytes())==JS_SHA,'Browser relay differs from verified version')
    new_screen=patch_screen(old[exe]);new_mirror=patch_mirror(old[mirror])
    new={exe:new_screen,checks:(sha(new_screen)+'  guppyscreen\n').encode(),mirror:new_mirror}
    changes={p:raw for p,raw in new.items() if raw!=old[p]}
    if not changes:
        print('PASS: Wizard icon and Fluidd clicks already patched.');return
    attrs={p:p.stat() for p in changes}
    backup=ROOT/('.before-wizard-mirror-r1-'+str(time.time_ns()));backup.mkdir(mode=0o700)
    for p in changes:shutil.copy2(p,backup/p.name)
    written=[]
    try:
        for p,raw in changes.items():
            need(p.read_bytes()==old[p],'File changed during installation: '+str(p))
            swap(p,raw,attrs[p]);written.append(p)
        for p in changes:need(p.read_bytes()==changes[p],'Write verification failed: '+str(p))
        os.sync()
    except Exception:
        for p in reversed(written):
            if p.read_bytes()==changes[p]:swap(p,old[p],attrs[p])
        raise
    print('PASS: Crazy wizard artwork and Fluidd tap/swipe relay installed.')
    print('PASS: Access code, touch calibration, busy face, all printer settings and Klipper unchanged.')
    print('Backup:',backup)
    print('Reboot once while idle to activate.')

if __name__=='__main__':
    try:
        need(sys.argv[1:] in ([],['install']),'Usage: python3 -B '+Path(__file__).name+' install')
        install()
    except Exception as exc:
        sys.exit('STOP: '+str(exc))
