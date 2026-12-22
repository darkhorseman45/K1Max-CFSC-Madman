#!/usr/bin/env python3
"""Enable Creality's existing second cut after native rewind (K1 Max CFS-C).
Only the in-memory branch target in MulticolorBoxController.retrude_material
changes. This installer does not move motors, restart services or edit box.cfg.
"""
import argparse
import ast
import dis
import hashlib
import json
import marshal
import os
import stat
import sys
import tempfile
import time
import types
from pathlib import Path
from urllib.request import urlopen

ROOT = Path('/usr/data/GuppyScreen-CFS-C-Calibrator')
ADDON = ROOT / 'cfsc_calibration.py'
NATIVE = ROOT / 'native-box_control.pyc'
LOADER = Path('/usr/data/box_control.pyc')
ACTIVE = Path('/usr/share/klipper/klippy/extras/box_control.pyc')
META = ROOT / 'native-install.json'
STOCK = '0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e'
SIX_MM = '4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5'
ORIGINAL = '7c58dc0573350ecb9e4d139a963149a07315344c68e43219ccec9097ed4ad496'
PATCHED = 'f60f98ed8fdd9fda3eb8630646183b66ceebbbd7dc67be0eff0ab232bcc3f010'
BEGIN = b'\n# BEGIN ALLIANCE_DOUBLE_CUT_V1\n'
END = b'# END ALLIANCE_DOUBLE_CUT_V1\n'
# Self-contained extension: runs in the existing persistent native loader.
BLOCK = BEGIN + b'''def _alliance_double_cut_code(code):
    import hashlib
    import dis
    if hashlib.sha256(code.co_code).hexdigest() != "7c58dc0573350ecb9e4d139a963149a07315344c68e43219ccec9097ed4ad496":
        raise RuntimeError("Unexpected native unload bytecode; double cut not installed")
    ins = {i.offset: i for i in dis.get_instructions(code)}
    if (ins[1782].opname != "EXTENDED_ARG"
            or ins[1784].opname != "POP_JUMP_IF_FALSE"
            or ins[1784].argval != 2062
            or ins[1926].opname != "LOAD_GLOBAL"
            or ins[1930].argval != "cut second set left begin 0x011"
            or ins[2056].argval != "cut second cut_down succ 0x022"):
        raise RuntimeError("Unexpected native second-cut branch")
    bc = bytearray(code.co_code)
    # A clear five-way sensor previously skipped directly to final bookkeeping.
    # Instead go to the existing second cutter cycle, AFTER native rewind.
    # Occupied five-way path still runs the complete native rewind and second cut.
    bc[1783] = 1926 >> 8
    bc[1785] = 1926 & 255
    if hashlib.sha256(bc).hexdigest() != "f60f98ed8fdd9fda3eb8630646183b66ceebbbd7dc67be0eff0ab232bcc3f010":
        raise RuntimeError("Double-cut branch verification failed")
    return code.replace(co_code=bytes(bc))

_alliance_double_cut_previous_attach = attach
def attach(ns, fingerprint):
    # Preserve the existing calibrated feed, pre-feed endpoint check and other
    # add-ons. Patch the existing native method only, with no new wrappers
    # around motion and no added sensor checks or motor commands.
    import logging
    cls = ns["MulticolorBoxController"]
    fn = cls.retrude_material
    if fingerprint not in (
        "0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e",
        "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5",
    ):
        _alliance_double_cut_previous_attach(ns, fingerprint)
        logging.error("ALLIANCE DOUBLE CUT: unreviewed native driver retained")
        return
    try:
        patched = _alliance_double_cut_code(fn.__code__)
    except Exception:
        _alliance_double_cut_previous_attach(ns, fingerprint)
        logging.exception("ALLIANCE DOUBLE CUT: native method retained")
        return
    _alliance_double_cut_previous_attach(ns, fingerprint)
    if cls.retrude_material is not fn:
        logging.error("ALLIANCE DOUBLE CUT: unload already wrapped; unchanged")
        return
    fn.__code__ = patched
    logging.info("ALLIANCE DOUBLE CUT V1 ACTIVE: native cut, rewind, second cut, native feed position")
''' + END

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def query(q):
    with urlopen('http://127.0.0.1:7125/printer/objects/query?' + q, timeout=5) as r:
        return json.load(r)['result']['status']

def idle():
    s = query('webhooks&print_stats&virtual_sdcard&pause_resume&idle_timeout&box&cfs_calibration&cfsc_cutter_guard')
    b = s['box']
    need(s['webhooks']['state'] == 'ready'
         and s['print_stats']['state'] in ('standby','complete','cancelled')
         and s['virtual_sdcard']['is_active'] is False
         and s['pause_resume']['is_paused'] is False
         and s['idle_timeout']['state'] in ('Idle','Ready')
         and b['state'] == 'connect' and b['cutter_state'] == 'connect'
         and not b['is_preloading'] and not any(b['preloading_nums'].values())
         and not s['cfs_calibration']['running'],
         'Wait until the current job and CFS-C activity have finished.')
    need(not s.get('cfsc_cutter_guard'), 'An older cutter guard is active; this update is for the native cutter.')

def walk(code):
    yield code
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            yield from walk(c)

def validate_native():
    need(sys.version_info[:2] == (3,8), 'Use printer Python 3.8.')
    need(ACTIVE.is_file() and LOADER.is_file() and os.path.samefile(ACTIVE, LOADER),
         'Existing persistent calibration loader required.')
    raw = NATIVE.read_bytes()
    meta = json.loads(META.read_text())
    need(sha(raw) in (STOCK, SIX_MM) and meta['native_sha256'] == sha(raw)
         and meta['wrapper_sha256'] == sha(LOADER.read_bytes()), 'Native loader fingerprint mismatch.')
    matches = [c for c in walk(marshal.loads(raw[16:])) if c.co_name == 'retrude_material']
    need(len(matches) == 1, 'Native unload method count mismatch.')
    # Validate using the exact function that will run in Klipper.
    ns = {'attach': lambda *args: None}
    exec(compile(BLOCK, '<double-cut-validation>', 'exec'), ns)
    patched = ns['_alliance_double_cut_code'](matches[0])
    need(sha(patched.co_code) == PATCHED, 'Native branch validation failed.')
    return sha(raw)

def replace_atomic(path, data):
    st = path.stat()
    fd, tmp = tempfile.mkstemp(prefix='.double-cut-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fchown(f.fileno(), st.st_uid, st.st_gid)
            os.fchmod(f.fileno(), stat.S_IMODE(st.st_mode))
            os.fsync(f.fileno())
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    need(path.read_bytes() == data, 'Write verification failed.')

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', choices=('install','status','restore'), nargs='?', default='install')
    a = ap.parse_args()
    raw = ADDON.read_bytes()
    if a.action == 'status':
        print('Double cut on disk:', raw.endswith(BLOCK))
        print('Native driver SHA-256:', sha(NATIVE.read_bytes()))
        print('Runtime activation: grep "ALLIANCE DOUBLE CUT" /usr/data/printer_data/logs/klippy.log | tail -n 5')
        return
    need(os.geteuid() == 0, 'Run as root.')
    validate_native()
    idle()
    if a.action == 'install':
        if raw.endswith(BLOCK):
            print('Already installed.'); return
        need(BEGIN not in raw and END not in raw, 'Unexpected existing double-cut block.')
        tree = ast.parse(raw)
        need(sum(isinstance(n, ast.FunctionDef) and n.name == 'attach' for n in tree.body) == 1,
             'Expected a single existing calibration attach function.')
        # Do not layer on old cutter wrappers.
        need(not any(isinstance(n, ast.Attribute) and n.attr == 'retrude_material' and isinstance(n.ctx, ast.Store)
                     for n in ast.walk(tree)), 'Existing unload wrapper found; no changes.')
        data = raw + BLOCK
    else:
        need(raw.endswith(BLOCK), 'No matching double-cut extension at end of file.')
        data = raw[:-len(BLOCK)]
    compile(data, str(ADDON), 'exec')
    backup = ROOT / ('cfsc_calibration.py.before-double-cut-%s-%s' % (a.action, time.time_ns()))
    with backup.open('xb') as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    idle()
    need(ADDON.read_bytes() == raw, 'Calibration file changed during installation.')
    replace_atomic(ADDON, data)
    print('SUCCESS: Double cut ' + ('installed' if a.action == 'install' else 'removed') + '.')
    print('No distance, feed profile, cutter timing, config, Guppy or Fluidd changes.')
    print('Backup:', backup)
    print('Restart Klipper once after the printer is idle to activate.')

if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        sys.exit('STOP: ' + str(e))
