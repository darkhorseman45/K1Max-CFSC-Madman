#!/usr/bin/env python3
"""K1 Max Macro Pack v1. Local read-only preflight and reversible config installation.
Compatible with Python 3.8; uses only the standard library. No service restarts.
"""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time
import urllib.request

BASE = Path(__file__).resolve().parent
CONFIG = Path('/usr/data/printer_data/config')
PRINTER = CONFIG / 'printer.cfg'
TARGET = CONFIG / 'k1_macro_pack'
BACKUP = Path('/usr/data/.k1-macro-pack-backups')
EXTRAS = Path('/usr/share/klipper/klippy/extras')
API = 'http://127.0.0.1:7125'
NATIVE_DRIVER = Path('/usr/data/GuppyScreen-CFS-C-Calibrator/native-box_control.pyc')
MARK = b'# BEGIN KMAX MACRO PACK V1\n[include k1_macro_pack/*.cfg]\n# END KMAX MACRO PACK V1\n'
SECTIONS = ('save_variables', 'screws_tilt_adjust')
FILES = ('00_safety.cfg', '10_movement.cfg', '20_calibration.cfg',
         '30_paper_offset.cfg', '40_cfs.cfg', '50_heat_fans.cfg',
         '60_tuning_diagnostics.cfg', '70_wipe_purge.cfg')
REQUIRED = {
    'RESTART', 'FIRMWARE_RESTART', 'SET_GCODE_OFFSET', 'SAVE_GCODE_STATE',
    'RESTORE_GCODE_STATE', 'SET_GCODE_VARIABLE', 'BED_MESH_CLEAR',
    'BED_MESH_CALIBRATE', 'BED_MESH_PROFILE', 'BED_MESH_OUTPUT',
    'PROBE_ACCURACY', 'QUERY_PROBE', 'QUERY_ENDSTOPS', 'PID_CALIBRATE',
    'SET_FAN_SPEED', 'SET_PIN', 'NOZZLE_CLEAR', 'SHAPER_CALIBRATE',
    'TEST_RESONANCES', 'MEASURE_AXES_NOISE', 'ACCELEROMETER_QUERY',
    'DUMP_TMC', 'GET_POSITION', 'SET_PRESSURE_ADVANCE', 'SET_VELOCITY_LIMIT',
    'TURN_OFF_HEATERS', 'QUERY_FILAMENT_SENSOR', 'SAVE_CONFIG',
    'CFS_CAL_RUN', 'CFS_TIP_SAVE', 'CFS_TIP_UNDO', 'CFS_TIP_RELOAD', 'CFS_TIP_TEST'
}
NATIVE = {
    'BOX_EXTRUDE_MATERIAL', 'BOX_RETRUDE_MATERIAL', 'BOX_GET_BUFFER_STATE',
    'BOX_GET_FILAMENT_SENSOR_STATE', 'BOX_MODIFY_TN_DATA',
    'BOX_UPDATE_SAME_MATERIAL_LIST', 'CUT_GET_FILAMENT_SENSOR_STATE',
    'CUT_GET_MOTOR_POS_STATE', 'CUT_MOTOR_MOVE_PROCESS',
    'BOX_GET_BOX_STATE', 'BOX_GET_HARDWARE_STATUS', 'BOX_GET_VERSION_SN',
    'BOX_GET_MEASURING_WHEEL', 'BOX_GET_REMAIN_LEN', 'BOX_GET_RFID',
    'BOX_ENABLE_AUTO_REFILL', 'BOX_SET_TN_AUTOMATIC_SWITCH'
}

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def api(path):
    # Only GET; never send a command or trigger movement.
    with urllib.request.urlopen(API+path, timeout=10) as resp:
        data = json.load(resp)
    need('result' in data, 'Local NEXUSP API did not return a result: '+path)
    return data['result']

def object_status(*names):
    return api('/printer/objects/query?'+'&'.join(n.replace(' ','%20') for n in names))['status']

def live_cfg():
    status=object_status('configfile')['configfile']
    need(isinstance(status.get('config'),dict) and isinstance(status.get('settings'),dict),
         'Active Klipper configuration unavailable')
    return status

def idle():
    s=object_status('print_stats','virtual_sdcard','pause_resume','idle_timeout','webhooks',
                    'box','cfs_calibration','cfs_tip_lab')
    need(s['webhooks']['state']=='ready','Klipper is not ready')
    need(s['print_stats']['state'] in ('standby','complete','cancelled')
         and s['virtual_sdcard']['is_active'] is False
         and s['pause_resume']['is_paused'] is False
         and s['idle_timeout']['state'].lower() in ('idle','ready'),
         'Finish print / movement and wait for idle before install or rollback')
    need(not s['cfs_calibration']['running'] and not s['cfs_tip_lab']['running'],
         'Wait for CFS calibration or Tip Lab to finish')
    b=s['box']
    if int(b['enable'])==1:
        need(str(b.get('state','')).lower() in ('connect','idle','ready') and
             str(b.get('cutter_state','')).lower() in ('connect','idle','ready') and
             b.get('is_preloading') in (False,0,'0') and
             isinstance(b.get('preloading_nums'),dict) and
             all(v in (False,0,'0') for v in b['preloading_nums'].values()),
             'CFS-C or cutter not idle')
    try:
        q=object_status('gcode_macro _KMAX_Z_STATE').get('gcode_macro _KMAX_Z_STATE',{})
    except Exception:
        q={}
    need(not q.get('active'), 'Finish or abort paper test first')
    return True

def local_cfg():
    need(PRINTER.is_file() and not PRINTER.is_symlink(),'printer.cfg must be regular file')
    content=PRINTER.read_bytes()
    need(b'\x00' not in content,'Unexpected binary printer.cfg')
    return content

def validated_files():
    need(set(p.name for p in (BASE/'config').glob('*.cfg'))==set(FILES),
         'Package cfg files missing or unexpected')
    parser=configparser.RawConfigParser(strict=True,inline_comment_prefixes=('#',';'))
    for name in FILES:
        data=(BASE/'config'/name).read_bytes()
        parser.read_string(data.decode(), source=name)
    names=set(parser.sections())
    need(set(SECTIONS).issubset(names),'Required calibration sections missing')
    for n in names-set(SECTIONS):
        need(re.fullmatch(r'gcode_macro [A-Z_]+[0-9]*',n) is not None,
             'Unexpected config section '+n)
        need(n.startswith(('gcode_macro KMAX_','gcode_macro _KMAX_')) or
             n in ('gcode_macro KJ','gcode_macro NOZZLE_CLEAR'),
             'Native macro override is not permitted')
        need(parser[n].get('gcode'), 'Empty macro '+n)
        if n in ('gcode_macro KJ','gcode_macro NOZZLE_CLEAR'):
            need(sha((BASE/'config/70_wipe_purge.cfg').read_bytes())=='6af368b0c9f039a1dbd2c11b9567df805e8034227c0f7e7a356d5992413973f7',
                 'Unreviewed wipe/purge config')
        if n=='gcode_macro NOZZLE_CLEAR':
            need(parser[n].get('rename_existing')=='_KMAX_STOCK_NOZZLE_CLEAR',
                 'Unexpected native wipe redirect')
        else:
            need(not parser[n].get('rename_existing'),'Native command override is not permitted')
    return names

def check_machine(c):
    s=c['settings']
    for k,values in {
        'stepper_x': {'position_min':-9.0,'position_max':306.5},
        'stepper_y': {'position_min':-2.0,'position_max':306.0},
        'stepper_z': {'position_max':305.0,'endstop_pin':'probe:z_virtual_endstop'},
        'filament_switch_sensor filament_sensor': {'switch_pin':'!PC15'},
        'prtouch_v3': {'x_offset':0.0,'y_offset':0.0},
        'printer': {'kinematics':'corexy'},
    }.items():
        need(k in s and all(s[k].get(field)==value for field,value in values.items()),
             'Machine differs from audited K1 Max: '+k)
    need(all(x in s for x in ('box','bed_mesh','fan_generic model_fan','fan_generic side_fan',
           'fan_generic chassis_fan','output_pin led','extruder','heater_bed','resonance_tester')),
         'Expected native hardware objects missing')
    need(max(s['bed_mesh']['mesh_min']) <= 19 and min(s['bed_mesh']['mesh_max']) >= 278,
         'Screw-preview coordinates outside audited bed mesh range')
    for f in ('screws_tilt_adjust','save_variables'):
        need(any((EXTRAS/(f+ext)).is_file() for ext in ('.py','.pyc')),
             'Missing native Klipper module '+f)
    # The active box_control.pyc is a tiny shim; the exact native module is
    # loaded from the existing calibrator directory, not from box_wrapper.pyc.
    native=NATIVE_DRIVER
    need(native.is_file() and sha(native.read_bytes()) in (
         '4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5',
         '0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e',
         'e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200'),
         'Native CFS-C driver differs from the audited fingerprint; no changes')
    data=native.read_bytes()
    missing=sorted(x for x in NATIVE if x.encode() not in data)
    need(not missing, 'Native CFS command registration could not be verified: '+', '.join(missing))
    # Saved-wipe replacement is authorized only on the reviewed pressure-probe build.
    for filename,expected in {'gcode_macro_cmd.pyc': '39c48380b3ea4eee4c25d185a22bff8d616112009452b57f3eb628b9b1e3d64a', 'prtouch_v3_wrapper.pyc': '5044ec028a155443071d5cfc77ea97ef7918a75edffef9977b10c43b96968118', 'gcode_macro.pyc': '7d6eaf36ef6f368ed5a021c18ad09eb491a1f9fa492a691e380ded743ead0a37'}.items():
        need((EXTRAS/filename).is_file() and sha((EXTRAS/filename).read_bytes())==expected,
             'Unreviewed native wipe module: '+filename)
    cmd=api('/printer/gcode/help')
    need('KJ' not in cmd and '_KMAX_STOCK_NOZZLE_CLEAR' not in cmd, 'Existing jog or native wipe override')
    missing=REQUIRED-set(cmd)
    need(not missing,'Missing registered commands: '+', '.join(sorted(missing)))
    return s

def check():
    names=validated_files()
    content=local_cfg()
    need(MARK not in content and b'k1_macro_pack' not in content,
         'Macro Pack already referenced; use status or rollback')
    need(not TARGET.exists() and not TARGET.is_symlink(),
         'Target directory already exists; do not overwrite saved files')
    c=live_cfg()
    check_machine(c)
    active={n.lower() for n in c['config']}
    same=sorted(active & {n.lower() for n in names})
    need(not same,'Conflicting active config sections: '+', '.join(same))
    # Also reject an existing on-disk but not yet activated conflicting section.
    disk_names={x.decode('utf-8','replace').strip().lower()
                for x in re.findall(rb'^\s*\[([^\]\r\n]+)\]\s*(?:[#;].*)?$',content,re.M)}
    need(not disk_names & {n.lower() for n in names},'Disk config already contains a conflicting section')
    need(not c.get('save_config_pending'), 'Save or discard existing pending config before installing')
    print('PASS: audited K1 Max / DXC / prtouch, native commands, CFS and Tip Lab')
    print('PASS: native save_variables and screws_tilt_adjust modules exist')
    print('PASS: %d visible macros, no active section collisions; only reviewed saved-wipe override' %
          sum(n.startswith('gcode_macro KMAX_') for n in names))
    print('PASS: one include only; no native firmware, Guppy, Fluidd, CFS or tip JSON edits')
    try:
        idle()
        print('PASS: machine idle; install allowed')
    except Exception as e:
        print('WAIT: install not permitted now:',e)
    return content

def fsync_dir(p):
    fd=os.open(str(p),os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def atomic_bytes(path,data,uid,gid,mode):
    fd,temp=tempfile.mkstemp(prefix='.'+path.name+'-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as fp:
            fp.write(data)
            fp.flush()
            os.fchown(fp.fileno(),uid,gid)
            os.fchmod(fp.fileno(),mode)
            os.fsync(fp.fileno())
        os.replace(temp,str(path))
        fsync_dir(path.parent)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def backup(content,kind):
    BACKUP.mkdir(mode=0o700,exist_ok=True)
    need(not BACKUP.is_symlink(),'Unsafe backup directory')
    directory=BACKUP/('%s-%d'%(kind,time.time_ns()))
    directory.mkdir(mode=0o700)
    p=directory/'printer.cfg.before'
    p.write_bytes(content)
    (directory/'sha256.txt').write_text(sha(content)+'  printer.cfg.before\n')
    need(p.read_bytes()==content,'Backup verification failed')
    return directory

def install():
    need(os.geteuid()==0,'Install must be run from root SSH')
    content=check()
    idle()
    st=PRINTER.stat()
    b=backup(content,'install')
    print('Backup:',b)
    created=False
    changed=False
    try:
        TARGET.mkdir(mode=0o755)
        created=True
        os.chown(TARGET,st.st_uid,st.st_gid)
        for name in FILES:
            data=(BASE/'config'/name).read_bytes()
            atomic_bytes(TARGET/name,data,st.st_uid,st.st_gid,0o644)
            need((TARGET/name).read_bytes()==data,'Install file verification failed: '+name)
        atomic_bytes(TARGET/'offset.vars',b'[Variables]\n',st.st_uid,st.st_gid,0o644)
        # Prefix outside SAVE_CONFIG block; preserve every original byte.
        need(local_cfg()==content,'printer.cfg changed during install; stopping')
        idle()
        atomic_bytes(PRINTER,MARK+content,st.st_uid,st.st_gid,stat.S_IMODE(st.st_mode))
        changed=True
        need(local_cfg()==MARK+content,'Include verification failed')
        print('PASS: Macro Pack installed on disk. Restart Klipper once while idle.')
        print('No API writes or automatic service restart performed.')
    except Exception:
        # If atomic replace completed but a later fsync failed, detect actual content.
        if local_cfg()==MARK+content:
            atomic_bytes(PRINTER,content,st.st_uid,st.st_gid,stat.S_IMODE(st.st_mode))
            changed=False
        if created and not changed and MARK not in local_cfg():
            shutil.rmtree(TARGET)
        raise

def status():
    content=local_cfg()
    print('Pack referenced:',MARK in content)
    print('Pack directory:',TARGET)
    count=0
    for name in FILES:
        p=TARGET/name
        if p.is_file() and sha(p.read_bytes())==sha((BASE/'config'/name).read_bytes()):
            count+=1
        else:
            print('Missing or modified:',name)
    print('Matching cfg files: %d/%d'%(count,len(FILES)))
    try:
        names=validated_files()
        c=live_cfg()
        active={n.lower() for n in c['config']}
        cmd=api('/printer/gcode/help')
        expected={n.split()[1] for n in names if n.startswith('gcode_macro KMAX_')}
        live=sum(x.lower() in active for x in names)
        print('Live config sections: %d/%d'%(live,len(names)))
        print('Visible commands registered: %d/%d'%(len(expected & set(cmd)),len(expected)))
        print('Native screws tool registered:', 'SCREWS_TILT_CALCULATE' in cmd)
        print('Save variable registered:', 'SAVE_VARIABLE' in cmd)
        print('Existing Tip Lab and calibrator present:',all(x in cmd for x in ('CFS_TIP_SAVE','CFS_CAL_RUN')))
        if live==len(names) and expected.issubset(cmd):
            print('PASS: Macro Pack active')
        elif MARK in content:
            print('Not fully active; restart while idle or roll back if startup fails')
    except Exception as e:
        print('Live status unavailable:',e)
    p=TARGET/'offset.vars'
    if p.is_file():
        cfg=configparser.RawConfigParser()
        cfg.read(str(p))
        print('Saved Z offset:',cfg.get('Variables','k1_paper_offset',fallback='not set'))

def rollback(recover=False):
    need(os.geteuid()==0,'Rollback must be run from root SSH')
    content=local_cfg()
    need(content.count(MARK)==1,'Exact pack include block not found; no files changed')
    if recover:
        print('Recovery mode: you must personally verify printer is not printing or moving.')
        # If the live API is functional and indicates a running print, reject even recovery.
        try:
            s=object_status('print_stats','virtual_sdcard','pause_resume')
        except Exception:
            s=None
        if s is not None:
            need(s['print_stats']['state'] not in ('printing','paused') and
                 not s['virtual_sdcard']['is_active'] and not s['pause_resume']['is_paused'],
                 'Print still active/paused; recovery stopped')
    else:
        idle()
    st=PRINTER.stat()
    b=backup(content,'rollback')
    clean=content.replace(MARK,b'',1)
    need(local_cfg()==content,'printer.cfg changed during rollback')
    atomic_bytes(PRINTER,clean,st.st_uid,st.st_gid,stat.S_IMODE(st.st_mode))
    need(local_cfg()==clean,'Rollback verification failed')
    print('PASS: only pack include removed; all other printer.cfg bytes retained')
    print('Backup:',b)
    print('Macro files and saved offset retained safely but inactive after restart.')
    print('Remove KMAX_Z_OFFSET_APPLY from slicer start G-code before printing.')
    print('Restart Klipper while idle. No auto restart performed.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('check','install','status','rollback'))
    p.add_argument('--recover',action='store_true',help='rollback only, if config failed; verify physical idle')
    args=p.parse_args()
    try:
        need(not args.recover or args.action=='rollback','--recover is for rollback only')
        if args.action=='check': check()
        elif args.action=='install': install()
        elif args.action=='status': status()
        else: rollback(args.recover)
    except Exception as e:
        print('STOP:',e)
        return 1
    return 0

if __name__=='__main__':
    raise SystemExit(main())
