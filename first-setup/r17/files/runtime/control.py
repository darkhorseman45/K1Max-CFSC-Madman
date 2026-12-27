#!/usr/bin/env python3
"""Read-only readiness; bind/restore only the release-owned module."""
import hashlib,json,os,pathlib,runpy,subprocess,sys,time
from urllib.request import urlopen
B=pathlib.Path('/usr/data/K1Max-CFSC-Release')
C=pathlib.Path('/usr/data/GuppyScreen-CFS-C-Calibrator')
G=pathlib.Path('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
ACTIVE=pathlib.Path('/usr/share/klipper/klippy/extras/box_control.pyc')
SERVICE='/etc/appetc/init.d/CS55klipper_service'
def need(b,s):
    if not b: raise RuntimeError(s)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(65536),b''): h.update(block)
    return h.hexdigest()
def metadata():
    m=json.loads((B/'install.json').read_text())
    need(str(ACTIVE.resolve())==m['target'],'Native target has changed')
    need(digest(C/'native-box_control.pyc')==m['native_sha256'],'Native backup hash mismatch')
    need(digest(B/'box_control.pyc')==m['wrapper_sha256'],'Wrapper hash mismatch')
    return m
def owner():
    return os.path.samefile(ACTIVE,B/'box_control.pyc')
def query(objects):
    with urlopen('http://127.0.0.1:7125/printer/objects/query?'+objects,timeout=4) as r: return json.load(r)['result']['status']
def idle(unloaded=False):
    s=query('webhooks&print_stats&idle_timeout&virtual_sdcard&pause_resume&box')
    b=s['box']
    need(s['webhooks']['state']=='ready' and s['print_stats']['state'] in ('standby','complete','cancelled') and s['idle_timeout']['state'].lower() in ('ready','idle') and s['virtual_sdcard']['is_active'] is False and s['pause_resume']['is_paused'] is False,'Printer not idle')
    need(b.get('enable')==1 and str(b.get('state')).lower() in ('connect','idle','ready') and b.get('is_preloading') in (False,0,'0','false') and all(v==0 for v in b.get('preloading_nums',{}).values()),'Native CFS busy or disconnected')
    if unloaded:
        need(b.get('cutter_filament_sensor') in (0,'0'),'Cutter sensor occupied')
        h=query('filament_switch_sensor%20filament_sensor')['filament_switch_sensor filament_sensor']
        need(h.get('filament_detected') is False,'Head sensor occupied')
        need(all(b.get('T%d'%i,{}).get('five_way_sensor')==0 for i in range(1,5) if b.get('T%d'%i,{}).get('state')=='connect'),'Five-way sensor occupied')
def _bind_controller():
    m=metadata()
    if owner(): return False
    need(digest(ACTIVE)==m['native_sha256'],'Active native digest differs; refusing to bind')
    target=m['target']
    need(not any(l.split()[1]==target for l in pathlib.Path('/proc/mounts').read_text().splitlines() if len(l.split())>1),'Another mount owns target')
    subprocess.check_call(['mount','-o','bind',str(B/'box_control.pyc'),target])
    need(owner(),'Bind verification failed')
    return True
def _unbind_controller():
    m=metadata()
    if not owner():
        need(digest(ACTIVE)==m['native_sha256'],'Unexpected native controller')
        return False
    subprocess.check_call(['umount',m['target']])
    need(digest(ACTIVE)==m['native_sha256'],'Native restore hash mismatch')
    return True
def end_idle():
    return runpy.run_path(str(B/'end_print_idle.py'))
def bind():
    # Verify controller first; bind the independent EOF patch before native startup.
    metadata()
    end=end_idle()
    changed=end['bind']()
    try:
        return _bind_controller() or changed
    except BaseException:
        if changed:end['unbind']()
        raise
def unbind():
    changed=_unbind_controller()
    return end_idle()['unbind']() or changed
def wait_ready(require_addon=True):
    for i in range(120):
        try:
            idle()
            if require_addon:
                s=query('cfs_calibration&cfs_tip_lab')
                need(s['cfs_calibration']['running'] is False,'Calibration unavailable')
                need(s['cfs_tip_lab'].get('lab_version')==3 and s['cfs_tip_lab'].get('running') is False,'Tip Lab v3 unavailable')
            return
        except Exception as e:
            if i%10==0: print('Waiting:',e,flush=True)
            time.sleep(5)
    raise RuntimeError('Native readiness timed out')
def passive():
    need((B/'enabled').is_file(),'Release disabled')
    idle(True)
    new=bind()
    if not new:
        wait_ready()
        return
    try:
        subprocess.check_call([SERVICE,'restart'])
        wait_ready()
    except Exception:
        # Restore only the release-owned mount. No automatic restart if
        # activity is reported; manual root recovery remains available.
        try:
            idle(True)
            if unbind(): subprocess.check_call([SERVICE,'restart'])
        except Exception as exc: print('Rollback deferred: '+str(exc),file=sys.stderr)
        raise
def stop():
    idle(True)
    subprocess.check_call(['sh',str(G/'stop-fb1-trial.sh')])
    (B/'enabled').unlink(missing_ok=True)
    (G/'autostart.enabled').unlink(missing_ok=True)
    if unbind(): subprocess.check_call([SERVICE,'restart'])
    print('Native controller restored, release disabled; user data retained.')
def main():
    actions={'bind':bind,'passive':passive,'wait':wait_ready,'idle':lambda:idle(True),'stop':stop}
    try: actions[sys.argv[1]]()
    except Exception as e: sys.exit('STOP: '+str(e))
if __name__=='__main__': main()
