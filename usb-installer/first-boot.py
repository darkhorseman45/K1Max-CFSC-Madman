#!/usr/bin/env python3
"""One-time stock provisioning, including compatible add-ons; no motion or calibration."""
import os, sys, pathlib, zipfile, hashlib, shutil, stat, time, json, subprocess
from urllib.request import urlopen
P=pathlib.Path
B=P('/usr/deplibs/alliance-usb')
D=P('/usr/data')
DEST=D/'Alliance-K1Max-CFSC-Release-RC5.3-USB-R4'
STATE=D/'alliance-usb-install-state'
ROOT='Alliance-K1Max-CFSC-Release-RC5'
CORE=D/'K1Max-CFSC-Release'
PY='/usr/bin/python3'
KPY='/usr/share/klippy-env/bin/python'
SERVICE='/etc/appetc/init.d/CS55klipper_service'
RELEASE_SHA='9f0f6a132783b55fdcac79ec2483992911addf3390ce7f47b4fa4ad905cce498'
FLUIDD_SHA='fe57a4a7cd22f6bd9d39922f0f8a5e26475d823bd1e5f0763186391587f49d2d'
def need(x,s):
    if not x: raise RuntimeError(s)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''): h.update(b)
    return h.hexdigest()
def existing():
    return any(os.path.lexists(str(D/n)) for n in ('K1Max-CFSC-Release','GuppyScreen-CFS-C-FB1-Boot','GuppyScreen-CFS-C-Calibrator','fluidd','patch.sh','box_control.pyc','Alliance-K1Max-CFSC-Release-RC5.3-USB','Alliance-K1Max-CFSC-Release-RC5.3-USB-R3',DEST.name))
def ready():
    with urlopen('http://127.0.0.1:7125/printer/objects/query?webhooks&print_stats&idle_timeout&virtual_sdcard&pause_resume&box',timeout=3) as r:
        s=json.load(r)['result']['status']
    with urlopen('http://127.0.0.1:7125/printer/objects/query?filament_switch_sensor%20filament_sensor',timeout=3) as r:
        head=json.load(r)['result']['status']['filament_switch_sensor filament_sensor']
    b=s['box']
    return (s['webhooks']['state']=='ready' and s['print_stats']['state'] in ('standby','complete','cancelled') and s['idle_timeout']['state'].lower() in ('idle','ready') and s['virtual_sdcard']['is_active'] is False and s['pause_resume']['is_paused'] is False and b.get('enable')==1 and b.get('state') in ('connect','idle','ready') and b.get('is_preloading') in (False,0,'0','false') and all(v==0 for v in b.get('preloading_nums',{}).values()) and any(b.get('T'+str(i),{}).get('state')=='connect' for i in range(1,5)) and all(b.get('T'+str(i),{}).get('five_way_sensor')==0 for i in range(1,5) if b.get('T'+str(i),{}).get('state')=='connect') and b.get('cutter_filament_sensor') in (0,'0') and b.get('cutter_state') in ('connect','idle','ready') and head.get('filament_detected') is False)
def unpack(archive,dest):
    with zipfile.ZipFile(archive) as z:
        seen=set(); total=0
        for info in z.infolist():
            name=info.filename.rstrip('/')
            parts=name.split('/')
            need(parts[0]==ROOT and all(x not in ('','.','..') for x in parts) and '\\' not in name,'Unsafe release member')
            need(name not in seen,'Duplicate release member'); seen.add(name)
            need(not stat.S_ISLNK(info.external_attr>>16),'Symlink archive entry')
            out=dest.joinpath(*parts[1:])
            if info.is_dir(): out.mkdir(parents=True,exist_ok=True); continue
            total+=info.file_size; need(total<100*1024**2,'Unexpected expanded package size')
            out.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as src, out.open('xb') as dst: shutil.copyfileobj(src,dst,65536)
            out.chmod(0o755 if out.suffix=='.sh' else 0o644)
def write_state(s):
    t=STATE/'state.tmp'
    with t.open('w') as f:
        f.write(s+'\n'); f.flush(); os.fsync(f.fileno())
    os.replace(t,STATE/'state')
    fd=os.open(str(STATE), os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def run(*argv):
    print('Running:', ' '.join(str(x) for x in argv),flush=True)
    subprocess.check_call([str(x) for x in argv])

def verify_startup():
    need((CORE/'enabled').is_file() and (D/'GuppyScreen-CFS-C-FB1-Boot'/'autostart.enabled').is_file(),'Permanent startup markers missing')

def activate_extras():
    """Preflight all optional installers before writes; never invent settings."""
    macro=DEST/'optional/K1Max-Macro-Pack-v1/install.py'
    plr=DEST/'addons/power-loss/Alliance-PLR-Automatic-V2.py'
    import runpy
    # Apply the owner-tested memory tuning before any additional process/restart.
    try:
        run('sh',CORE/'memory-tune.sh','apply')
    except subprocess.CalledProcessError:
        print('Memory tune unavailable; native defaults retained',flush=True)
    run(PY,'-B',CORE/'control.py','passive')
    write_state('core-active; checking compatible extras')
    skipped=[]
    macro_ok=False
    plr_ok=False
    # Stock configurations can differ. The existing installer gives specific
    # reasons instead of applying Tony's machine geometry or saved offsets.
    try:
        run(KPY,'-B',macro,'check')
        run(PY,'-B',CORE/'control.py','idle')
        run(KPY,'-B',macro,'install')
        macro_ok=True
    except subprocess.CalledProcessError as e:
        skipped.append('macro pack: compatibility or staging check failed (%s)'%e.returncode)
    # No unsupported power recovery code on any other fingerprint.
    plr_api=runpy.run_path(str(plr))
    hashes=plr_api['HASHES']
    try:
        compatible=all(digest(plr_api['EXTRAS']/n)==h for n,h in hashes.items())
    except OSError:
        compatible=False
    if compatible:
        try:
            run(PY,'-B',CORE/'control.py','idle')
            run(PY,'-B',plr,'install')
            plr_ok=True
        except subprocess.CalledProcessError as e:
            skipped.append('power recovery: staging check failed (%s)'%e.returncode)
    else:
        skipped.append('power recovery: stock bytecode not yet reviewed')
    if macro_ok or plr_ok:
        # Both add-ons only change files; one native restart loads them together.
        run(PY,'-B',CORE/'control.py','idle')
        run(SERVICE,'restart')
        run(PY,'-B',CORE/'control.py','wait')
    if macro_ok:
        try:
            run(KPY,'-B',macro,'status')
            run(PY,'-B',DEST/'tests/check-profile.py','active')
            run(PY,'-B',DEST/'optional/K1Max_Fluidd_Macro_Organizer.py','seed-fresh')
        except subprocess.CalledProcessError:
            skipped.append('Macro or Fluidd category runtime verification failed; review log')
    if plr_ok:
        try:
            run(PY,'-B',plr,'status')
            with urlopen('http://127.0.0.1:7125/printer/objects/query?alliance_plr',timeout=5) as f:
                need(json.load(f)['result']['status']['alliance_plr']['active'] is True,'PLR not active')
        except Exception as e:
            skipped.append('Power recovery runtime verification failed: '+str(e))
    run('sh',CORE/'start-passive.sh')
    verify_startup()
    write_state('complete' if not skipped else 'core-active; review: '+'; '.join(skipped))
    print('PASS: Sick Fish Barracuda started. No motion, saved profile, network setting or Z offset changed.',flush=True)
    for item in skipped: print('REVIEW:',item,flush=True)

def main():
    need(os.geteuid()==0,'Needs native root boot')
    need(P('/etc/version').read_text().strip()=='K1MAX_V1.1.0.27.20260703','Host firmware mismatch')
    need(subprocess.check_output(['get_sn_mac.sh','board'],text=True).strip()=='CR4CU220812S12','Board mismatch')
    if existing(): print('Existing installation detected; no provisioning attempted.'); return
    if STATE.exists() or STATE.is_symlink(): print('Previous provisioning state exists; no automatic retry.'); return
    if (D/'alliance-usb-disable').exists(): return
    print('Waiting for idle native CFS-C and clear paths',flush=True)
    for i in range(120):
        if existing() or (D/'alliance-usb-disable').exists(): return
        try:
            if ready(): break
        except Exception: pass
        time.sleep(5)
    else: print('No idle native state; no installation attempted.'); return
    need(shutil.disk_usage(D).free>500*1024**2,'Need 500 MiB available for extraction and installation')
    need(digest(B/'release.zip')==RELEASE_SHA and digest(B/'fluidd.zip')==FLUIDD_SHA,'Embedded asset mismatch')
    STATE.mkdir(mode=0o700)
    write_state('staging')
    with (STATE/'install.log').open('a') as log:
        os.dup2(log.fileno(),1); os.dup2(log.fileno(),2)
    try:
        need(not existing() and ready(),'Printer state changed')
        DEST.mkdir(mode=0o755)
        unpack(B/'release.zip',DEST)
        # Full fresh installation uses exact reviewed release; existing systems are never overwritten.
        argv=['/usr/bin/python3','-B',str(DEST/'install-release.py'),'install','--firmware','1.0.0.27','--mode','permanent','--remote','--fluidd',str(B/'fluidd.zip')]
        subprocess.check_call(argv)
        write_state('core-staged')
        activate_extras()
    except Exception as e:
        write_state('stopped: '+str(e))
        raise
if __name__=='__main__':
    try: main()
    except Exception as e: print('STOP:',e,flush=True); sys.exit(1)
