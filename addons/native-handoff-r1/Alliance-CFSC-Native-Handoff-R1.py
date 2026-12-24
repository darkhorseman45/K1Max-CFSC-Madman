#!/usr/bin/env python3
"""Complete RC5.4-derived CFS backend replacement. No legacy Silk Handoff Guard."""
import base64, hashlib, json, os, shutil, stat, sys, tempfile, time, zlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path('/usr/data/GuppyScreen-CFS-C-Calibrator')
BACKEND = ROOT / 'cfsc_calibration.py'
PROFILE = ROOT / 'profile.json'
NATIVE = ROOT / 'native-box_control.pyc'
ACTIVE = Path('/usr/share/klipper/klippy/extras/box_control.pyc')
KNOWN = {
    '4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5',
    'e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200',
    '0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e'
}
PAYLOAD = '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'
EXPECTED = '987fa2e3c499c759f522dc5abca001196437f47714cbeb6fe4b84b5a0f6021c2'
def sha(b): return hashlib.sha256(b).hexdigest()
def need(ok, why):
    if not ok: raise RuntimeError(why)
def query(q):
    with urlopen('http://127.0.0.1:7125/printer/objects/query?'+q, timeout=10) as r:
        return json.load(r)['result']['status']
def idle():
    s=query('webhooks&print_stats&pause_resume&virtual_sdcard&cfs_calibration')
    need(s['webhooks']['state']=='ready', 'Klipper is not ready')
    need(s['print_stats']['state'] in ('standby','complete','cancelled') and not s['pause_resume']['is_paused'] and not s['virtual_sdcard']['is_active'], 'Finish or cancel the current print; no files changed')
    need(not s['cfs_calibration']['running'], 'Calibration is running')
def payload():
    b=zlib.decompress(base64.b64decode(PAYLOAD))
    need(sha(b)==EXPECTED,'Embedded backend checksum mismatch')
    need(b'_cfsc_silk_handoff_guard' not in b and b'CFSC_HANDOFF_GUARD' not in b,'Legacy guard present')
    compile(b,str(BACKEND),'exec')
    return b
def atomic(p, b, attrs):
    fd,tmp=tempfile.mkstemp(prefix='.native-handoff-',dir=str(p.parent))
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(b); f.flush()
            os.fchown(f.fileno(),attrs.st_uid,attrs.st_gid)
            os.fchmod(f.fileno(),stat.S_IMODE(attrs.st_mode)); os.fsync(f.fileno())
        os.replace(tmp,str(p))
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def migrate(raw, fingerprint):
    p=json.loads(raw)
    if p.get('fingerprint') != fingerprint: return raw,[]
    slots=p.get('slots',{})
    if not isinstance(slots,dict): raise RuntimeError('Unrecognized profile structure')
    changed=[]
    for name,rec in slots.items():
        val=rec.get('feed_mm')
        if type(val) is int and val==6:
            rec['feed_mm']=4
            rec['feed_evidence']=False
            rec['pulse_mm']=None
            changed.append(name)
    return (json.dumps(p,indent=2,sort_keys=True).encode()+b'\n' if changed else raw),changed
def install():
    need(os.geteuid()==0,'Run as root')
    idle()
    b=payload()
    fingerprint=sha(NATIVE.read_bytes())
    need(fingerprint in KNOWN,'Unreviewed native controller; no files changed')
    # Verify the loaded firmware wrapper points at this complete backend.
    active=ACTIVE.read_bytes()
    need(str(BACKEND).encode() in active,'Active firmware loader does not point at the expected backend')
    need(fingerprint.encode() in active,'Active loader fingerprint does not match archived native controller')
    need(BACKEND.is_file() and not BACKEND.is_symlink(),'Unexpected backend path')
    old=BACKEND.read_bytes()
    if old==b:
        print('Already installed on disk; run verify after reboot')
        return
    need(b'CFSC_SILK_HANDOFF_GUARD_V1' in old and b'def attach(' in old,'Unexpected installed backend; no files changed')
    changes={BACKEND:(old,b,BACKEND.stat())}
    migrated=[]
    if PROFILE.exists():
        need(PROFILE.is_file() and not PROFILE.is_symlink(),'Unexpected profile path')
        r=PROFILE.read_bytes()
        nr,migrated=migrate(r,fingerprint)
        if nr!=r: changes[PROFILE]=(r,nr,PROFILE.stat())
    backup=ROOT/('backup-native-handoff-r1-'+str(time.time_ns()))
    backup.mkdir(mode=0o700)
    for p,(a,n,attrs) in changes.items():
        shutil.copy2(str(p),str(backup/p.name))
        need((backup/p.name).read_bytes()==a,'Backup verification failed')
    idle()
    need(all(p.read_bytes()==a for p,(a,n,attrs) in changes.items()),'Files changed during preparation')
    touched=[]
    try:
        for p,(a,n,attrs) in changes.items():
            atomic(p,n,attrs); touched.append(p)
            need(p.read_bytes()==n,'File verification failed')
    except BaseException:
        for p in reversed(touched):
            a,n,attrs=changes[p]; atomic(p,a,attrs)
        raise
    print('PASS: complete native handoff R1 installed; legacy silk guard absent')
    print('Restored intended 4 mm default; legacy 6 mm slot values corrected:', ', '.join(migrated) or 'none')
    print('Backup:',backup)
    print('Reboot while idle, then run verify BEFORE starting another print.')
def verify():
    b=payload()
    need(BACKEND.read_bytes()==b,'Installed backend differs from R1')
    s=query('webhooks&cfs_calibration')
    need(s['webhooks']['state']=='ready','Klipper not ready')
    cal=s['cfs_calibration']
    need(cal.get('handoff_backend')=='native-stage7-r1','R1 is NOT active in running Klipper')
    need(cal.get('factory_feed')==4,'Unexpected default stage-7 feed')
    print('PASS: RUNNING Klipper uses Native Handoff R1; no silk handoff guard')
    print('Default stage-7 feed: 4 mm; active per-slot settings:', {k:v.get('feed_mm') for k,v in cal.get('results',{}).items()})
def main():
    if len(sys.argv)!=2 or sys.argv[1] not in ('install','verify'):
        raise RuntimeError('Usage: python3 -B Alliance-CFSC-Native-Handoff-R1.py install|verify')
    {'install':install,'verify':verify}[sys.argv[1]]()
if __name__=='__main__':
    try:main()
    except Exception as e:sys.exit('STOP: '+str(e))
