#!/usr/bin/env python3
"""K1 Max Sick Fish: +/-40 mm Tip Lab editor, simplified PLA and PLA-Silk.
No motion, heater commands, calibration changes, or service restarts.
Install while idle; reboot afterward to load the new editor and profiles.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import time
from urllib.request import urlopen

DATA = Path('/usr/data')
SCREEN_DIR = DATA / 'GuppyScreen-CFS-C-FB1-Boot'
BACKEND = DATA / 'GuppyScreen-CFS-C-Calibrator/cfsc_tip_lab.py'
PROFILE = DATA / 'printer_data/config/form_tip.json'
# Known Sick Fish screen releases, including the R7 axis and busy-face patches.
SUPPORTED = {
    '7d5478ff46e4d37d516651dfa85e5e1e665c2b95a76984c20648990070a14b92',
    '35c80cedf21ab3c9101d969ab18eaf3ec6f53a0161476cc7f9fff37be8442ee3',
    '19e02fa3a676ae5e80ab5ce65c763cb70f0070b6822e202db4d5492db17de1b2',
    'bba2bf9344efdc2b03a84f051042e7ff66b60ec72db1792637de27c0329b4f94',
    '3fdbca014334c832bce9319dc9570ce2c64162af4f1cb84dfccfe888ef6a74cd',
    '4e810903b02aa2de3d6d144814ef7700ac16c664e934046d7db00b54d534f5a3',
}
OLD_ARRAYS = struct.pack('<8d', 20, 15000, 25, 0, -20, 60, 0, -50)
NEW_ARRAYS = struct.pack('<8d', 40, 15000, 25, 0, -40, 60, 0, -50)
OLD_LIMIT = b'LIMITS = ((-20, 20),'
NEW_LIMIT = b'LIMITS = ((-40, 40),'
SHAPING = {
    'Generic PLA': [-10, 6000, 8, 0, 2.0, 300, 2, 0, -10, 3600, 1, 0],
    'Generic PLA-Silk': [-4, 6000, 8, 0, 1, 200, 3, 0, -16, 3600, 2, 0],
}
OLD = {
    'Generic PLA': SHAPING['Generic PLA'] + [-19, 6000, 0, 0] + [-20, 6000, 0, 0] * 4,
    'Generic PLA-Silk': SHAPING['Generic PLA-Silk'] + [-20, 6000, 0, 0] * 5,
}
NEW = {
    'Generic PLA': SHAPING['Generic PLA'] + [-40, 6000, 0, 0] * 2 + [-19, 6000, 0, 0],
    'Generic PLA-Silk': SHAPING['Generic PLA-Silk'] + [-40, 6000, 0, 0] * 2 + [-20, 6000, 0, 0],
}

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_file(p):
    need(p.is_file() and not p.is_symlink(), 'Not a regular file: ' + str(p))
    return p.read_bytes()

def rodata_contains(raw, at, length):
    # ELF32 little-endian MIPS section table; patch only the read-only data.
    need(raw[:6] == b'\x7fELF\x01\x01' and struct.unpack_from('<H', raw, 18)[0] == 8,
         'Unsupported screen executable')
    offset = struct.unpack_from('<I', raw, 32)[0]
    size, count, names_index = struct.unpack_from('<3H', raw, 46)
    need(size == 40 and 0 < count < 512 and names_index < count
         and offset + size*count <= len(raw), 'Invalid screen sections')
    def section(i):
        return struct.unpack_from('<10I', raw, offset + i*size)
    ns = section(names_index)
    names = raw[ns[4]:ns[4]+ns[5]]
    for i in range(count):
        s = section(i)
        if names[s[0]:].split(b'\0', 1)[0] == b'.rodata':
            return not (s[2] & 1) and s[4] <= at and at+length <= s[4]+s[5]
    return False

def patch_screen(raw):
    h = sha(raw)
    if raw.count(NEW_ARRAYS) == 1 and raw.count(OLD_ARRAYS) == 0:
        before = raw.replace(NEW_ARRAYS, OLD_ARRAYS, 1)
        need(sha(before) in SUPPORTED, 'Unrecognized patched screen')
        need(rodata_contains(raw, raw.index(NEW_ARRAYS), len(NEW_ARRAYS)), 'Screen limit location not verified')
        return raw
    need(h in SUPPORTED, 'Unrecognized screen SHA256: '+h)
    need(raw.count(OLD_ARRAYS) == 1 and raw.count(NEW_ARRAYS) == 0,
         'Screen editor limit block not uniquely identified')
    need(rodata_contains(raw, raw.index(OLD_ARRAYS), len(OLD_ARRAYS)), 'Screen limit location not verified')
    return raw.replace(OLD_ARRAYS, NEW_ARRAYS, 1)

def patch_backend(raw):
    if raw.count(OLD_LIMIT) == 1 and raw.count(NEW_LIMIT) == 0:
        raw = raw.replace(OLD_LIMIT, NEW_LIMIT, 1)
    else:
        need(raw.count(NEW_LIMIT) == 1 and raw.count(OLD_LIMIT) == 0, 'Unexpected Tip Lab limits')
    module = {'__name__': 'tip_lab_validation', '__file__': str(BACKEND)}
    exec(compile(raw, str(BACKEND), 'exec'), module)
    need(module['LIMITS'][0] == (-40, 40), 'Backend limit was not updated')
    return raw, module

def patch_profiles(raw, api):
    data = api['validate'](json.loads(raw.decode('utf-8'), object_pairs_hook=api['unique_pairs']))
    before = {name: list(data[name]) for name in OLD}
    for name in OLD:
        need(before[name] in (OLD[name], NEW[name]), name+' differs from supplied profile; no overwrite')
        data[name] = list(NEW[name])
        need(sum(before[name][::4]) == sum(data[name][::4]), 'Total distance changed')
        need(sum(abs(x) for x in before[name][::4]) == sum(abs(x) for x in data[name][::4]), 'Total travel changed')
        need(sum(before[name][2::4]) == sum(data[name][2::4]), 'Total dwell changed')
        need(not any(data[name][3::4]), 'Temperature offset changed')
    api['validate'](data)
    if before == NEW:
        return raw, data
    return api['formatted'](data), data

def check_idle(api, saved):
    url = ('http://127.0.0.1:7125/printer/objects/query?'
           'webhooks&print_stats&virtual_sdcard&pause_resume&cfs_calibration&cfs_tip_lab&extruder&heater_bed')
    with urlopen(url, timeout=10) as reply:
        s = json.load(reply)['result']['status']
    need(s['webhooks']['state'] == 'ready' and
         s['print_stats']['state'] in ('standby','complete','cancelled','error') and
         not s['virtual_sdcard']['is_active'] and not s['pause_resume']['is_paused'] and
         not s['cfs_calibration']['running'] and not s['cfs_tip_lab']['running'],
         'Finish active printer operations before installing')
    need(s['extruder']['target'] == s['heater_bed']['target'] == 0, 'Turn off heaters before reboot')
    lab = s['cfs_tip_lab']
    need(not lab.get('dirty') and not lab.get('external_change') and
         api['revision'](lab['profiles']) == api['revision'](saved),
         'Save any pending Tip Lab edits before installing')

def atomic(path, raw, attrs):
    fd, tmp = tempfile.mkstemp(prefix='.'+path.name+'-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            os.fchown(f.fileno(), attrs.st_uid, attrs.st_gid)
            os.fchmod(f.fileno(), stat.S_IMODE(attrs.st_mode))
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def install():
    need(os.geteuid() == 0, 'Run as root')
    screen = SCREEN_DIR/'guppyscreen'
    checksum = SCREEN_DIR/'binary.sha256'
    paths = [screen, checksum, BACKEND, PROFILE]
    originals = {p: read_file(p) for p in paths}
    need(originals[checksum].split() == [sha(originals[screen]).encode(), b'guppyscreen'],
         'Current screen checksum does not match')
    new_screen = patch_screen(originals[screen])
    new_backend, api = patch_backend(originals[BACKEND])
    new_profile, data = patch_profiles(originals[PROFILE], api)
    saved = json.loads(originals[PROFILE].decode('utf-8'), object_pairs_hook=api['unique_pairs'])
    changes = {screen: new_screen, checksum: (sha(new_screen)+'  guppyscreen\n').encode(),
               BACKEND: new_backend, PROFILE: new_profile}
    changes = {p: raw for p, raw in changes.items() if raw != originals[p]}
    if not changes:
        print('PASS: 40 mm Tip Lab and simplified profiles already installed.')
        return
    check_idle(api, saved)
    attrs = {p: p.stat() for p in changes}
    backup = DATA/'K1Max-CFSC-Release'/('tip-lab-40mm-before-'+str(time.time_ns()))
    backup.mkdir(mode=0o700)
    for p in changes:
        q = backup/p.name
        atomic(q, originals[p], attrs[p])
    written = []
    try:
        for p, raw in changes.items():
            need(read_file(p) == originals[p], 'File changed during installation: '+str(p))
            atomic(p, raw, attrs[p])
            written.append(p)
        for p in changes:
            need(read_file(p) == changes[p], 'Write verification failed: '+str(p))
        need(json.loads(PROFILE.read_text()) == data, 'Profile verification failed')
        os.sync()
    except Exception:
        for p in reversed(written):
            if read_file(p) == changes[p]:
                atomic(p, originals[p], attrs[p])
        raise
    print('PASS: Screen and backend now allow -40 to +40 mm per tip step.')
    print('PASS: Generic PLA and PLA-Silk: 8 steps -> 6; total distance, speed, dwell and temperature offsets preserved.')
    print('Backup:', backup)
    print('Reboot the printer while idle to activate.')

if __name__ == '__main__':
    try:
        need(sys.argv[1:] in ([], ['install']), 'Usage: python3 -B '+Path(__file__).name+' install')
        install()
    except Exception as exc:
        sys.exit('STOP: '+str(exc))
