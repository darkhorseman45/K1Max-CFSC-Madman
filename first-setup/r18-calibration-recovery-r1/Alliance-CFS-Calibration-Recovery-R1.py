#!/usr/bin/env python3
"""Only repair the DXC calibration's failed post-switch recovery (R18)."""
import os, hashlib, pathlib, shutil, tempfile, time, json
from urllib.request import urlopen

OLD_SHA = '491c8cedcc7b1c2f3d8a16706b4cd10c996b8b9b78f8ed8a0b1c5d19c06a8635'
NEW_SHA = '6695b603d1b983649ccb127da601eb2acb436d9aae575d3bd22c04c986e4e0a2'

def patched(old):
    assert hashlib.sha256(old).hexdigest() == OLD_SHA, 'Unexpected calibrator version'
    start = old.index(b'    try:\n        result=_alliance_dxc_gentle_forward', old.index(b'def _exact_after_head('))
    end = old.index(b'    cal._phase("Filling buffer"', start)
    replacement = b'''    try:
        result=_alliance_dxc_gentle_forward(cal, controller, addr, a, cal.candidate, handoff_extrusion)
        if result!=cal.state_ok:
            raise error_type("CFS forward %d mm rejected: 0x%02x"%(cal.candidate,result))
    except error_type:
        try:
            a.emergency_stop_box(addr)
            logging.warning("ALLIANCE CAL RECOVERY R1: %s feeder stop sent; failed handoff not retried",slot)
        except Exception as stop_error:
            logging.exception("ALLIANCE CAL RECOVERY R1: %s feeder stop failed",slot)
            raise error_type("Calibration feeder stop failed; stop printer and inspect CFS-C") from stop_error
        raise
'''
    new = old[:start] + replacement + old[end:]
    assert hashlib.sha256(new).hexdigest() == NEW_SHA
    compile(new, 'cfsc_calibration.py', 'exec')
    return new

def install():
    p = pathlib.Path('/usr/data/GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py')
    assert p.is_file() and not p.is_symlink()
    old = p.read_bytes()
    if hashlib.sha256(old).hexdigest() == NEW_SHA:
        raise SystemExit('Already installed; no restart necessary.')
    new = patched(old)
    with urlopen('http://127.0.0.1:7125/printer/objects/query?webhooks&print_stats&virtual_sdcard&pause_resume&idle_timeout&cfs_calibration&extruder&heater_bed',timeout=8) as r:
        s = json.load(r)['result']['status']
    assert s['webhooks']['state'] == 'ready'
    assert s['print_stats']['state'] in ('standby','complete','cancelled','error')
    assert not s['virtual_sdcard']['is_active']
    assert not s['pause_resume']['is_paused']
    assert not s['cfs_calibration']['running']
    assert s['idle_timeout']['state'].lower() in ('ready','idle')
    assert s['extruder']['target'] == s['heater_bed']['target'] == 0

    st = p.stat()
    assert p.read_bytes() == old
    shutil.copy2(p, str(p) + '.before-cal-recovery-r1-' + str(time.time_ns()))
    fd, tmp = tempfile.mkstemp(dir=str(p.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            os.fchown(f.fileno(), st.st_uid, st.st_gid)
            os.fchmod(f.fileno(), st.st_mode & 0o777)
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    print('PASS: Calibration recovery R1 installed. All other settings unchanged.')

if __name__ == '__main__':
    install()
