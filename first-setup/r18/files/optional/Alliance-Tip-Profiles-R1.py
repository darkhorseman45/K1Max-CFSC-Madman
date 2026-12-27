#!/usr/bin/env python3
"""Alliance Tip Profiles R1 — R18 catalog, owner-tested PLA/Silk defaults and Tip Lab ownership.
No motion or heater commands, no Klipper restart. Python 3.8 compatible.
Fresh USB mode stages before first controlled restart; manual mode reloads live.
"""
import hashlib, json, os, pathlib, runpy, stat, sys, tempfile, time
from urllib.request import urlopen, Request
from urllib.error import HTTPError
P=pathlib.Path
D=P('/usr/data')
CORE=D/'K1Max-CFSC-Release'
LAB=D/'GuppyScreen-CFS-C-Calibrator'/'cfsc_tip_lab.py'
CFG=D/'printer_data/config/form_tip.json'
# Generated from archived reference, not from factory tip data.
PROFILE = b'{\n  "version": "1.0.0.2",\n  "Hyper PLA": [\n    -15, 12000, 0, -20,\n    16, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    16, 12000, 0, 0,\n    -15, 12000, 0, 0,\n    16, 12000, 0, 0,\n    -15, 12000, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0\n  ],\n  "Hyper ABS": [\n    0.5, 600, 0, 0,\n    -5, 600, 2, 0,\n    2.5, 600, 2, 0,\n    -1.25, 600, 2, 0,\n    1.75, 600, 0, 0,\n    1, 60, 0, 0,\n    -15, 90, 0, 0,\n    -15, 90, 0, 0,\n    -15, 500, 0, 0,\n    -15, 500, 0, 0,\n    -15, 500, 0, 0,\n    -15, 500, 0, 0\n  ],\n  "Hyper PETG": [\n    -15, 12000, 0, -40,\n    20, 12000, 0, -40,\n    -7.5, 12000, 0, -50,\n    15, 12000, 0, -50,\n    -15, 12000, 0, 0,\n    -15, 12000, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0\n  ],\n  "Hyper PLA-CF": [\n    -12, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    -15, 800, 0, 0,\n    -15, 800, 0, 0,\n    -15, 800, 0, 0\n  ],\n  "ENDER FAST PLA": [\n    -12, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    12, 12000, 0, 0,\n    -15, 12000, 0, 0,\n    -15, 800, 0, 0,\n    -15, 800, 0, 0\n  ],\n  "CR-PLA": [\n    -3, 1200, 25, -50,\n    5, 200, 6, 0,\n    -20, 15000, 10, 0,\n    -15, 15000, 0, 0,\n    -15, 1200, 0, 0,\n    -15, 1200, 0, 0,\n    -15, 1200, 0, 0\n  ],\n  "CR-Silk": [\n    -3, 15000, 25, -45,\n    5, 200, 6, 0,\n    -20, 15000, 10, 0,\n    -15, 15000, 0, 0,\n    -15, 1200, 0, 0,\n    -15, 1200, 0, 0,\n    -15, 1200, 0, 0\n  ],\n  "CR-PETG": [\n    -15, 12000, 0, -40,\n    20, 12000, 0, -40,\n    -7.5, 12000, 0, -50,\n    10, 12000, 0, -50,\n    -15, 12000, 0, 0,\n    -15, 12000, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0\n  ],\n  "CR-ABS": [\n    -15, 12000, 0, -20,\n    11.5, 12000, 0, -30,\n    -7.5, 12000, 0, -40,\n    3, 12000, 0, -45,\n    -15, 12000, 0, 0,\n    -15, 12000, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0\n  ],\n  "Generic PLA": [\n    -10, 6000, 8, -12,\n    2, 300, 2, 0,\n    -10, 3600, 3, 0,\n    -40, 480, 0, 0,\n    -40, 480, 0, 0,\n    -19, 480, 0, 0\n  ],\n  "Generic PLA-Silk": [\n    -40.0, 3600.0, 0.0, -14.0,\n    1.0, 225.0, 2.0, 0.0,\n    -26.0, 500.0, 0.0, -22.0\n  ],\n  "Generic PETG": [\n    -15, 12000, 0, -40,\n    18, 12000, 0, -40,\n    -7.5, 12000, 0, -50,\n    10, 12000, 0, -50,\n    -15, 12000, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0\n  ],\n  "Generic ABS": [\n    -15, 12000, 0, -20,\n    11.5, 12000, 0, -30,\n    -7.5, 12000, 0, -40,\n    3, 12000, 0, -45,\n    -15, 12000, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0\n  ],\n  "Generic TPU": [\n    -3, 600, 0, -10,\n    8, 600, 0, -20,\n    -16, 1500, 0, 0,\n    -15, 400, 0, 0,\n    -15, 400, 0, 0\n  ],\n  "Generic PLA-CF": [\n    -12, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    -15, 800, 0, 0,\n    -15, 800, 0, 0\n  ],\n  "Generic ASA": [\n    -15, 12000, 0, -20,\n    11.5, 12000, 0, -30,\n    -7.5, 12000, 0, -40,\n    3, 12000, 0, -45,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0\n  ],\n  "Ender-PLA": [\n    -12, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    -15, 800, 0, 0,\n    -15, 800, 0, 0\n  ],\n  "EN-PLA+": [\n    -12, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    -15, 800, 0, 0,\n    -15, 800, 0, 0\n  ],\n  "HP-TPU": [\n    -3, 600, 0, -10,\n    8, 600, 0, -20,\n    -16, 1500, 0, 0,\n    -15, 400, 0, 0\n  ],\n  "CR-Nylon": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0,\n    -15, 800, 0, 0\n  ],\n  "CR-PLA Carbon": [\n    -12, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    -15, 800, 0, 0\n  ],\n  "CR-PLA Matte": [\n    -10, 12000, 0, -20,\n    8, 12000, 0, -30,\n    -10, 12000, 0, -35,\n    9, 12000, 0, -40,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0,\n    -15, 600, 0, 0\n  ],\n  "CR-PLA Fluo": [\n    -3, 15000, 25, -50,\n    5, 200, 8, 0,\n    -20, 15000, 0, 0,\n    -15, 15000, 0, 0,\n    -15, 1200, 0, 0,\n    -15, 1200, 0, 0,\n    -15, 1200, 0, 0\n  ],\n  "CR-TPU": [\n    -3, 600, 0, -10,\n    8, 600, 0, -20,\n    -16, 1500, 0, 0,\n    -15, 400, 0, 0\n  ],\n  "CR-Wood": [\n    -12, 9000, 0, -15,\n    15, 9000, 0, -25,\n    -15, 9000, 0, -35,\n    -15, 600, 0, 0\n  ],\n  "HP Ultra PLA": [\n    -12, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    -15, 800, 0, 0,\n    -15, 800, 0, 0\n  ],\n  "HP-ASA": [\n    -15, 12000, 0, -20,\n    11.5, 12000, 0, -30,\n    -7.5, 12000, 0, -40,\n    -15, 600, 0, 0\n  ],\n  "Generic PA": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0\n  ],\n  "Generic PA-CF": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0\n  ],\n  "Generic BVOH": [\n    -12, 9000, 0, -20,\n    15, 9000, 0, -30,\n    -15, 600, 0, 0\n  ],\n  "Generic PVA": [\n    -10, 8000, 0, -15,\n    15, 8000, 0, -25,\n    -15, 600, 0, 0\n  ],\n  "Generic HIPS": [\n    -15, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 600, 0, 0\n  ],\n  "Generic PET-CF": [\n    -15, 12000, 0, -35,\n    15, 12000, 0, -40,\n    -15, 600, 0, 0\n  ],\n  "Generic PETG-CF": [\n    -15, 12000, 0, -35,\n    15, 12000, 0, -40,\n    -15, 600, 0, 0\n  ],\n  "Generic PA6-CF": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0\n  ],\n  "Generic PAHT-CF": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0\n  ],\n  "Generic PPS": [\n    -15, 10000, 0, -25,\n    15, 10000, 0, -35,\n    -15, 700, 0, 0\n  ],\n  "Generic PPS-CF": [\n    -15, 10000, 0, -25,\n    15, 10000, 0, -35,\n    -15, 700, 0, 0\n  ],\n  "Generic PP": [\n    -10, 4000, 0, -15,\n    15, 4000, 0, -25,\n    -15, 500, 0, 0\n  ],\n  "Generic PET": [\n    -15, 11000, 0, -35,\n    15, 11000, 0, -40,\n    -15, 600, 0, 0\n  ],\n  "Generic PC": [\n    -15, 11000, 0, -25,\n    15, 11000, 0, -35,\n    -15, 700, 0, 0\n  ],\n  "Generic PA612-CF": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0\n  ],\n  "Hyper PAHT-CF": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0\n  ],\n  "Generic Support for PA": [\n    -10, 5000, 0, -20,\n    15, 5000, 0, -30,\n    -15, 600, 0, 0\n  ],\n  "Hyper PPA-CF": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0\n  ],\n  "Generic Support for PLA": [\n    -12, 9000, 0, -20,\n    15, 9000, 0, -30,\n    -15, 700, 0, 0\n  ],\n  "Generic PA12-CF": [\n    -8, 2500, 0, -25,\n    12, 2500, 0, -35,\n    -16, 5000, 0, -45,\n    -15, 800, 0, 0\n  ],\n  "Generic ASA-CF": [\n    -15, 12000, 0, -25,\n    11.5, 12000, 0, -30,\n    -7.5, 12000, 0, -40,\n    -15, 600, 0, 0\n  ],\n  "Generic TPU 64D": [\n    -3, 600, 0, -10,\n    8, 600, 0, -20,\n    -16, 1000, 0, 0,\n    -15, 400, 0, 0\n  ],\n  "Hyper PC": [\n    -15, 11000, 0, -25,\n    15, 11000, 0, -35,\n    -15, 700, 0, 0\n  ],\n  "Soleyin Ultra PLA": [\n    -12, 12000, 0, -20,\n    15, 12000, 0, -30,\n    -15, 12000, 0, -40,\n    -15, 800, 0, 0\n  ]\n}\n'
PROFILE_SHA = '49e5c22aa3b89ae83c7f29e124b93712e49056308b8ddebdd17ba9fe3f7e435b'
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def read_regular(path):
    need(path.is_file() and not path.is_symlink(), 'Not a regular file: '+str(path))
    with path.open('rb') as f: raw=f.read(65537)
    need(len(raw)<=65536, 'Oversized file: '+str(path))
    return raw
def get_status(url):
    with urlopen('http://127.0.0.1:7125/printer/objects/query?'+url,timeout=8) as f: return json.load(f)['result']['status']
def reload_live(rev):
    need(isinstance(rev,str) and len(rev)==64 and all(c in '0123456789abcdef' for c in rev),'Invalid live Tip Lab revision')
    payload=json.dumps({'script':'CFS_TIP_RELOAD REV='+rev}).encode()
    req=Request('http://127.0.0.1:7125/printer/gcode/script',data=payload,headers={'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=30) as f: result=json.load(f)
    except HTTPError as e:
        raise RuntimeError('Tip Lab HTTP %s: %s'%(e.code,e.read(2048).decode('utf-8','replace'))) from e
    need(result.get('result')=='ok', 'Tip Lab reload not confirmed: '+str(result))
def idle(require_heaters_off=True):
    # Existing release safety checks; additionally check the status objects for custom operations.
    runpy.run_path(str(CORE/'control.py'))['idle'](True)
    s=get_status('box&extruder&heater_bed')
    b=s['box']
    need(b.get('cutter_state') in ('connect','idle','ready'),'Cutter busy')
    need(any(b.get('T%d'%i,{}).get('state')=='connect' for i in range(1,5)), 'No connected CFS-C')
    need(all(str(b.get('T%d'%i,{}).get('state','')).lower() in ('none','-1','offline','disconnected','connect','idle','ready','') for i in range(1,5)), 'CFS-C unit busy')
    # This is a configuration operation; require both heater targets off.
    if require_heaters_off:
        need(float(s['extruder']['target'])==0 and float(s['heater_bed']['target'])==0,'Turn off nozzle and bed heaters first')
def status():
    s=get_status('cfs_tip_lab&cfs_calibration')
    lab=s['cfs_tip_lab']
    need(lab.get('lab_version')==3 and lab.get('running') is False and s['cfs_calibration'].get('running') is False,'Tip Lab or calibration unavailable/busy')
    need(lab.get('can_edit') is True, 'Tip Lab not ready')
    return lab
def candidate():
    need(sha(PROFILE)==PROFILE_SHA,'Embedded profile checksum mismatch')
    api=runpy.run_path(str(LAB))
    data=api['validate'](json.loads(PROFILE.decode(),object_pairs_hook=api['unique_pairs']))
    need(len(data)==52, 'Incomplete profile catalog')
    need(data['Generic PLA']==[-10, 6000, 8, -12, 2, 300, 2, 0, -10, 3600, 3, 0, -40, 480, 0, 0, -40, 480, 0, 0, -19, 480, 0, 0] and data['Generic PLA-Silk']==[-40.0, 3600.0, 0.0, -14.0, 1.0, 225.0, 2.0, 0.0, -26.0, 500.0, 0.0, -22.0], 'Working PLA/Silk defaults differ')
    return api,data
def backup(old):
    root=CORE/'tip-profile-backups'
    root.mkdir(mode=0o700,exist_ok=True)
    need(root.is_dir() and not root.is_symlink(),'Invalid backup directory')
    fd,name=tempfile.mkstemp(prefix='form_tip-before-R1-',suffix='.json',dir=str(root))
    with os.fdopen(fd,'wb') as f: f.write(old); f.flush(); os.fsync(f.fileno())
    need(read_regular(P(name))==old,'Backup verification failed')
    return name
def tip_owner():
    # Klipper runs as creality; preserve mode, change only the one profile file.
    import pwd
    user=pwd.getpwnam('creality')
    fd=os.open(str(CFG),os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd)
        need(stat.S_ISREG(st.st_mode),'Unsafe tip profile')
        if (st.st_uid,st.st_gid)!=(user.pw_uid,user.pw_gid):
            os.fchown(fd,user.pw_uid,user.pw_gid)
            os.fsync(fd)
    finally:os.close(fd)
def replace(api,old,raw):
    need(read_regular(CFG)==old,'Tip file changed; no overwrite')
    api['atomic_replace'](str(CFG),raw,CFG.stat())
    need(read_regular(CFG)==raw,'Tip file write verification failed')
    tip_owner()
def check_identity():
    need(os.geteuid()==0,'Run as root')
    need(P('/etc/version').read_text().strip()=='K1MAX_V1.1.0.27.20260703','Unsupported base firmware')
    m=runpy.run_path(str(CORE/'control.py'))['metadata']()
    need(m['native_sha256'] in ('4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5','0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e','e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200'),'Unsupported native driver')
def stage_fresh():
    """Called by fresh USB provisioning only, after native config backup and before passive()."""
    check_identity()
    api,data=candidate()
    idle(False)
    old=read_regular(CFG)
    if old==PROFILE:
        tip_owner();return False
    need(old==read_regular(CORE/'original-config/form_tip.json'),'Config differs from staging backup; not overwriting')
    need(not runpy.run_path(str(CORE/'control.py'))['owner'](),'Core is already active; use manual install')
    name=backup(old)
    idle(False)
    replace(api,old,PROFILE)
    print('PASS: Tip Profiles R1 staged before first native restart; backup:',name,flush=True)
    return True
def verify_active(api,data):
    lab=status()
    need(api['revision'](lab['profiles'])==api['revision'](data) and not lab.get('dirty') and not lab.get('external_change'),'Native live profile does not match the saved catalog')
def install():
    check_identity()
    api,data=candidate()
    idle()
    lab=status()
    old=read_regular(CFG)
    old_data=api['validate'](json.loads(old.decode(),object_pairs_hook=api['unique_pairs']))
    need(not lab.get('dirty') and not lab.get('external_change') and api['revision'](lab['profiles'])==api['revision'](old_data),'Unsaved or externally changed tip profiles; save or reload first')
    if old==PROFILE:
        verify_active(api,data)
        tip_owner()
        print('PASS: Tip Profiles R18 already active');return
    name=backup(old)
    idle()
    need(status()['revision']==lab['revision'],'Tip Lab changed while backing up')
    replace(api,old,PROFILE)
    try:
        reload_live(lab['revision'])
        verify_active(api,data)
    except Exception as e:
        # Restore owned file only if unchanged; no motion or heater writes.
        if read_regular(CFG)==PROFILE:
            replace(api,PROFILE,old)
            try:
                idle();reload_live(status()['revision']);verify_active(api,old_data)
            except Exception as rollback:
                print('REVIEW: disk restored; live state not verified:',rollback,file=sys.stderr)
        raise RuntimeError('Tip Lab update failed: '+str(e)+'; backup: '+name)
    print('PASS: 51 custom profiles active; owner-tested Generic PLA and Generic PLA-Silk; Tip Lab ownership corrected.')
    print('Original profile backup:',name)
def main():
    if len(sys.argv)!=2 or sys.argv[1]!='install':
        sys.exit('Usage: python3 -B Alliance-Tip-Profiles-R1.py install')
    install()
if __name__=='__main__':
    try:main()
    except Exception as e:sys.exit('STOP: '+str(e))
