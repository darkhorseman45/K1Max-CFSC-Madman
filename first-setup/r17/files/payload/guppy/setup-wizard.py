#!/usr/bin/env python3
"""Fresh setup helper. No G-code, motion, heat, or calibration dispatch."""
import fcntl
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

P = pathlib.Path
ROOT = P('/usr/data/GuppyScreen-CFS-C-FB1-Boot')
CFG = P('/usr/data/printer_data/config/box.cfg')
STATE = ROOT / 'setup-wizard-state.json'
STATUS = ROOT / 'setup-wizard-status.json'
ZONE = ROOT / 'setup-wizard-timezone'
ZONE_ROOT = P('/usr/deplibs/share/zoneinfo')
ZONES = ('America/New_York', 'America/Chicago', 'America/Denver',
         'America/Los_Angeles', 'America/Anchorage', 'Pacific/Honolulu',
         'UTC', 'Europe/London', 'Europe/Berlin', 'Asia/Kolkata', 'Asia/Tokyo',
         'Australia/Sydney')
KEY = re.compile(rb'(?im)^([ \t]*retrude_cut_material_length[ \t]*:[ \t]*)([0-9]+(?:\.[0-9]+)?)([ \t]*(?:[#;][^\r\n]*)?)(\r?)(?=\n|$)')


def atomic(path, data, mode=0o600, owner=None):
    path = P(path)
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as out:
            os.fchmod(out.fileno(), mode)
            if owner is not None:
                os.fchown(out.fileno(), *owner)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, str(path))
        dirfd = os.open(str(path.parent), os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read_json(path):
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def report(**fields):
    prior = read_json(STATUS)
    prior.update(fields)
    atomic(STATUS, (json.dumps(prior, indent=2) + '\n').encode())


def init():
    if not STATE.exists():
        atomic(STATE, b'{"schema":1,"step":0,"complete":false,"steps":{},"touch_calibration":"pending"}\n')


def parse_cut(raw):
    matches = list(KEY.finditer(raw))
    # Do not silently ignore a second malformed/duplicate setting.
    keys = re.findall(rb'(?im)^[ \t]*retrude_cut_material_length[ \t]*[:=]', raw)
    if len(matches) != 1 or len(keys) != 1:
        raise ValueError('Expected exactly one native retrude_cut_material_length')
    return matches[0]


def stage_cut():
    """Called only from fresh, fingerprinted, idle USB provisioning."""
    if CFG.is_symlink() or not CFG.is_file():
        raise ValueError('Native box.cfg not a regular file')
    raw = CFG.read_bytes()
    m = parse_cut(raw)
    old = float(m.group(2))
    if old == 40:
        report(cut='Cut length: 40 mm in box.cfg')
        return False
    if old not in (35, 50):
        raise ValueError('Unexpected existing cut length: %s; no change' % old)
    backup = ROOT / 'box.cfg.before-first-setup-cut'
    if backup.exists():
        raise ValueError('Cut length backup already exists; no change')
    atomic(backup, raw)
    if CFG.read_bytes() != raw:
        raise ValueError('box.cfg changed during staging; no change')
    st = CFG.stat()
    new = raw[:m.start(2)] + b'40' + raw[m.end(2):]
    atomic(CFG, new, stat.S_IMODE(st.st_mode), (st.st_uid, st.st_gid))
    if CFG.read_bytes() != new:
        raise ValueError('Cut length readback failed')
    report(cut='Cut length: 40 mm staged; waiting for native restart')
    return True


def query(query_string):
    with urlopen('http://127.0.0.1:7125/printer/objects/query?' + query_string, timeout=3) as f:
        return json.load(f)['result']['status']


def apply_zone(zone):
    if zone not in ZONES:
        raise ValueError('Unsupported time zone')
    target = ZONE_ROOT / zone
    if not target.is_file():
        raise ValueError('Time zone data unavailable')
    # Preserve previous localtime until replacement is ready; no arbitrary paths.
    localtime = P('/etc/localtime')
    link = localtime.with_name('.alliance-localtime-%d' % os.getpid())
    try:
        os.symlink(str(target), str(link))
        os.replace(str(link), str(localtime))
    finally:
        if link.is_symlink():
            link.unlink()
    atomic(ZONE, (zone + '\n').encode())
    os.environ['TZ'] = zone
    time.tzset()


def sync(zone=''):
    try:
        if zone:
            apply_zone(zone)
        elif ZONE.is_file():
            apply_zone(ZONE.read_text().strip())
    except Exception as e:
        report(time_sync='Time zone not applied: ' + str(e), clock=time.strftime('%Y-%m-%d %H:%M:%S %Z'))
        return
    report(time_sync='Synchronizing clock. Network access required.')
    ntpd = shutil.which('ntpd')
    ntpdate = shutil.which('ntpdate')
    try:
        if ntpd:
            subprocess.run([ntpd, '-n', '-q', '-p', 'pool.ntp.org'], timeout=35, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif ntpdate:
            subprocess.run([ntpdate, '-u', 'pool.ntp.org'], timeout=35, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            raise RuntimeError('No NTP client found')
        if time.gmtime().tm_year < 2025:
            raise RuntimeError('Clock still invalid')
        report(time_sync='NTP synchronization succeeded', clock=time.strftime('%Y-%m-%d %H:%M:%S %Z'))
    except (OSError, subprocess.SubprocessError, RuntimeError) as e:
        report(time_sync='NTP not verified. Connect Wi-Fi and retry.', clock=time.strftime('%Y-%m-%d %H:%M:%S %Z'))


def check():
    checks = []
    sensor = 'Head/rear sensor unavailable'
    try:
        s = query('webhooks&filament_switch_sensor%20filament_sensor&box')
        checks.append('Klipper: ' + str(s.get('webhooks', {}).get('state', 'unknown')))
        h = s.get('filament_switch_sensor filament_sensor', {}).get('filament_detected')
        if isinstance(h, bool):
            sensor = 'Head/rear sensor: ' + ('filament present' if h else 'clear')
    except Exception:
        checks.append('Klipper: unavailable')
    for port, label, endpoint in ((7125, 'API', '/server/info'), (4408, 'Fluidd', '/')):
        try:
            with urlopen('http://127.0.0.1:%d%s' % (port, endpoint), timeout=3) as f:
                checks.append(label + ': HTTP ' + str(f.status))
        except Exception:
            checks.append(label + ': unavailable')
    try:
        cut = 'Cut length: ' + parse_cut(CFG.read_bytes()).group(2).decode() + ' mm in box.cfg'
    except Exception:
        cut = 'Cut length: not verified'
    report(services=' / '.join(checks), sensor=sensor, cut=cut)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else ''
    if not ROOT.is_dir() or ROOT.is_symlink():
        raise RuntimeError('Setup directory unavailable')
    # Workers are serialized; automatic NTP and screen retry cannot race.
    with (ROOT / 'setup-wizard.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action == 'init':
            init()
        elif action == 'sync':
            sync(sys.argv[2] if len(sys.argv) > 2 else '')
        elif action == 'check':
            check()
        elif action == 'apply-zone':
            if ZONE.is_file():
                apply_zone(ZONE.read_text().strip())
        else:
            raise ValueError('Unknown setup action')


if __name__ == '__main__':
    main()
