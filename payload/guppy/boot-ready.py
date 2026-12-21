#!/usr/bin/env python3
"""Read-only boot checks. 0=ready, 1=wait, 2=do not take over this boot."""
import json
import os
import sys
from urllib.request import urlopen

def owner():
    owners = []
    for name in os.listdir('/proc'):
        if not name.isdigit():
            continue
        base = '/proc/' + name
        try:
            with open(base + '/comm') as f:
                if f.read().strip() != 'vectorp':
                    continue
            paths = []
            for fd in os.listdir(base + '/fd'):
                try:
                    paths.append(os.readlink(base + '/fd/' + fd))
                except OSError:
                    continue
            if '/dev/fb1' in paths and '/dev/input/event0' in paths:
                with open(base + '/status') as f:
                    if any(line.startswith('State:') and line.split()[1] in ('T', 't', 'Z', 'D') for line in f):
                        continue
                owners.append(name)
        except (OSError, IndexError):
            continue
    return owners

def connected(value):
    return str(value).lower() in ('connect', 'idle')

def zero(value):
    return value is False or value == 0 or value == '0' or value == 'false'

def check(early=False):
    with urlopen('http://127.0.0.1:7125/printer/objects/query?webhooks&print_stats&idle_timeout&virtual_sdcard&box', timeout=2) as r:
        s = json.load(r)['result']['status']
    if s['print_stats']['state'] in ('printing', 'paused') or s['virtual_sdcard']['is_active'] is True:
        return 2, 'Print activity detected; leaving Creality in control this boot.'
    if s['webhooks']['state'] != 'ready' or s['print_stats']['state'] not in ('standby', 'complete', 'cancelled'):
        return 1, 'Waiting for Klipper readiness.'
    if s['virtual_sdcard']['is_active'] is not False:
        return 1, 'Waiting for known inactive print state.'
    b = s['box']
    if early:
        # Early boot is DISPLAY ONLY until Guppy's in-app input guard releases.
        # Native CFS initialization may legitimately report motion or preload.
        if not isinstance(b, dict):
            return 1, 'Waiting for native CFS object.'
        if len(owner()) != 1:
            return 1, 'Waiting for the stock fb1/touch owner.'
        return 0, 'Display ready; CFS-C initialization may continue under Guppy input guard.'
    if s['idle_timeout']['state'].lower() not in ('idle', 'ready'):
        return 1, 'Waiting for printer idle.' 
    if not connected(b.get('state')) or not any(connected(b.get('T'+str(n), {}).get('state')) for n in range(1, 5)):
        return 1, 'Waiting for a connected native CFS-C.'
    if not zero(b.get('is_preloading')) or not all(zero(b.get('preloading_nums', {}).get(str(n))) for n in range(1, 5)):
        return 1, 'Waiting for CFS-C preload to finish.'
    if len(owner()) != 1:
        return 1, 'Waiting for the stock fb1/touch owner.'
    return 0, 'Native display, Moonraker and CFS-C are ready.'

if __name__ == '__main__':
    try:
        code, message = check(early="--early" in sys.argv[1:])
    except Exception as exc:
        code, message = 1, 'Waiting for native services: ' + str(exc)
    print(message)
    sys.exit(code)
