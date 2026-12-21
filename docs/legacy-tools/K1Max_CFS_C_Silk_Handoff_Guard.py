#!/usr/bin/env python3
"""Reversible, version-locked user-level DXC silk handoff guard.

No firmware, native bytecode, configuration numbers, boot files or profile
files are modified. Install/restore deliberately do not restart Klipper.
"""
import argparse
import ast
import hashlib
import json
import logging
import os
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
from urllib.request import urlopen

ROOT = Path("/usr/data/GuppyScreen-CFS-C-Calibrator")
ADDON = ROOT / "cfsc_calibration.py"
BACKUP = ROOT / "cfsc_calibration.py.before-silk-handoff-guard-v1"
SHIM = Path("/usr/data/box_control.pyc")
MOUNTED = Path("/usr/share/klipper/klippy/extras/box_control.pyc")
NATIVE = ROOT / "native-box_control.pyc"
ADDON_SHA = "4c60aef99b8a450a303f7add497c5a54e7c5ea0f1059ab7816814d88cfdd328d"
SHIM_SHA = "6b485d3342f3d285eef2d7260a3202f63f95d6e9708bf322c8ad8ea810a37d7d"
NATIVE_SHA = "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5"

# This helper is installed into the existing user-level calibration addon.
GUARD = '''# BEGIN CFSC_SILK_HANDOFF_GUARD_V1
def _cfsc_silk_handoff_guard(cal, action, addr, num, stage, error_type):
    """Handle only native stage 7 on the exact validated DXC silk profile.

    The native caller has just queued G0 E5 F10 while the buffer was FULL.
    Wait for that existing move; do not queue another extrusion or feed.
    A cleared buffer plus a detected head makes the extra pulse redundant.
    A persistent FULL state takes the existing native ActionError path.
    Returning True means the local guard completed, not a CAN acknowledgement.
    """
    if (stage != 7 or cal.running or cal.extruder != "DXC"
            or cal.factory_feed != 6
            or cal.fingerprint != "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5"):
        return False
    slot = "T%d%s" % (addr, num)
    if cal.profile.get(slot, {}).get("feed_mm") != 6:
        return False
    c = cal.c
    try:
        material_id = c.box_state.get_tn_value(addr, "material_id", num)
        material_name = c.material_data.get(material_id, {}).get("material_name", "")
    except (AttributeError, KeyError, TypeError, ValueError):
        # Cannot identify the material confidently; retain the native path.
        return False
    if material_name not in ("Generic PLA-Silk", "CR-Silk"):
        return False

    logging.info("CFSC_HANDOFF_GUARD v1: %s %s waiting for queued DXC move",
                 slot, material_name)
    c.gcode.run_script_from_command("M400")
    if not c.printer_action.get_filament_sensor_state():
        logging.warning("CFSC_HANDOFF_GUARD v1: %s head clear; stage 7 not sent", slot)
        raise error_type("feeding into pointer sensor failed")
    buffer_state = action.get_buffer_state(addr)
    if not c.printer_action.get_filament_sensor_state():
        logging.warning("CFSC_HANDOFF_GUARD v1: %s head cleared; stage 7 not sent", slot)
        raise error_type("feeding into pointer sensor failed")
    if buffer_state not in (0, 2):
        logging.warning("CFSC_HANDOFF_GUARD v1: %s buffer=%r; no forced feed; native recovery",
                        slot, buffer_state)
        raise error_type("pointer sensor detected but buffer empty failed")
    logging.info("CFSC_HANDOFF_GUARD v1: %s buffer=%s head detected; stage 7 omitted after local checks",
                 slot, "middle" if buffer_state == 0 else "empty")
    # Native caller will repeat its ordinary verification and final checks.
    return True
# END CFSC_SILK_HANDOFF_GUARD_V1

'''
ATTACH_ANCHOR = 'def attach(ns, fingerprint):\n'
DISPATCH_ANCHOR = '            record = cal.profile.get("T%d%s" % (addr, num), {})\n'
DISPATCH_INSERT = '''            if stage == 7 and not cal.running:
                if _cfsc_silk_handoff_guard(cal, self, addr, num, stage, ns["ActionError"]):
                    return cal.state_ok
'''
BANNER_ANCHOR = '    factory_feed = feed_constant(fn)\n'
BANNER_INSERT = '''    if fingerprint == "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5" and factory_feed == 6:
        logging.info("CFSC_HANDOFF_GUARD v1 available for active DXC silk profile")
'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    return sha(path.read_bytes())


def checked_transform(data):
    if sha(data) != ADDON_SHA:
        raise ValueError("Addon checksum differs from the reviewed original")
    src = data.decode("utf-8")
    for anchor in (ATTACH_ANCHOR, DISPATCH_ANCHOR, BANNER_ANCHOR):
        if src.count(anchor) != 1:
            raise ValueError("Expected exact insertion point not found")
    result = src.replace(ATTACH_ANCHOR, GUARD + ATTACH_ANCHOR, 1)
    result = result.replace(DISPATCH_ANCHOR, DISPATCH_ANCHOR + DISPATCH_INSERT, 1)
    result = result.replace(BANNER_ANCHOR, BANNER_ANCHOR + BANNER_INSERT, 1)
    # Validate source but do not import/execute the printer addon on install.
    ast.parse(result)
    compile(result, str(ADDON), "exec")
    if result.replace(GUARD, "", 1).replace(DISPATCH_INSERT, "", 1).replace(BANNER_INSERT, "", 1) != src:
        raise ValueError("Unexpected change outside guard insertions")
    return result.encode("utf-8")


def check_driver():
    for path, expected in ((SHIM, SHIM_SHA), (MOUNTED, SHIM_SHA), (NATIVE, NATIVE_SHA)):
        if file_sha(path) != expected:
            raise RuntimeError("Unrecognized driver: %s; no files changed" % path)
    if ADDON.is_symlink() or BACKUP.is_symlink():
        raise RuntimeError("Refusing to modify a symlinked addon/backup")


def query(objects):
    url = "http://127.0.0.1:7125/printer/objects/query?" + objects
    with urlopen(url, timeout=8) as resp:
        obj = json.load(resp)
    return obj["result"]["status"]


def check_idle(installing):
    s = query("print_stats&virtual_sdcard&idle_timeout")
    state = s["print_stats"]["state"]
    sd = s["virtual_sdcard"]["is_active"]
    idle = str(s["idle_timeout"]["state"]).lower()
    if state not in ("standby", "complete", "cancelled") or sd is not False or idle not in ("idle", "ready"):
        raise RuntimeError("Printer is not idle (print=%s, sd=%s, idle=%s); cancel/finish first" %
                           (state, sd, idle))
    try:
        cal = query("cfs_calibration")["cfs_calibration"]
    except Exception:
        if installing:
            raise RuntimeError("Cannot verify active calibration; no files changed")
        cal = None
    if cal is not None and cal.get("running") is not False:
        raise RuntimeError("Calibration is not confirmed stopped")
    if installing and (cal.get("factory_feed") != 6 or cal.get("extruder") != "DXC"
                       or cal.get("profile_active") is not True):
        raise RuntimeError("Active DXC 6 mm calibration profile not confirmed")


def write_atomic(path, content, attrs):
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            f.flush()
            os.fchmod(f.fileno(), stat.S_IMODE(attrs.st_mode))
            os.fchown(f.fileno(), attrs.st_uid, attrs.st_gid)
            os.fsync(f.fileno())
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def install():
    check_driver()
    check_idle(True)
    original = ADDON.read_bytes()
    if sha(original) != ADDON_SHA:
        if BACKUP.exists() and checked_transform(BACKUP.read_bytes()) == original:
            print("Guard already installed on disk. No changes made.")
            return
        raise RuntimeError("Addon not the reviewed original; no files changed")
    guarded = checked_transform(original)
    attrs = ADDON.stat()
    if BACKUP.exists():
        if BACKUP.read_bytes() != original:
            raise RuntimeError("Existing backup differs; no files changed")
    else:
        # Create exclusively; never replace a previous backup.
        fd = os.open(str(BACKUP), os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IMODE(attrs.st_mode))
        with os.fdopen(fd, "wb") as f:
            f.write(original)
            f.flush()
            os.fchmod(f.fileno(), stat.S_IMODE(attrs.st_mode))
            os.fchown(f.fileno(), attrs.st_uid, attrs.st_gid)
            os.fsync(f.fileno())
    if BACKUP.read_bytes() != original:
        raise RuntimeError("Backup verification failed")
    if ADDON.read_bytes() != original:
        raise RuntimeError("Addon changed during preparation; no replacement made")
    check_idle(True)
    write_atomic(ADDON, guarded, attrs)
    if ADDON.read_bytes() != guarded:
        raise RuntimeError("Replacement verification failed; use verified backup")
    print("PASS: DXC silk handoff guard installed on disk")
    print("Backup: %s" % BACKUP)
    print("Original native driver/profile/form_tip untouched.")
    print("Restart Klipper from Fluidd while idle to activate.")


def restore():
    check_driver()
    check_idle(False)
    original = BACKUP.read_bytes()
    guarded = checked_transform(original)
    current = ADDON.read_bytes()
    if current == original:
        print("Original already restored on disk. No changes made.")
        return
    if current != guarded:
        raise RuntimeError("Current addon differs from this guard; refusing overwrite")
    write_atomic(ADDON, original, ADDON.stat())
    if ADDON.read_bytes() != original:
        raise RuntimeError("Restore verification failed")
    print("PASS: original addon restored on disk; restart Klipper while idle")


def status():
    print("Installed addon SHA-256:", file_sha(ADDON))
    if file_sha(ADDON) == ADDON_SHA:
        print("Original addon on disk")
    elif BACKUP.exists() and checked_transform(BACKUP.read_bytes()) == ADDON.read_bytes():
        print("Guarded addon on disk (restart required after changes)")
    else:
        print("Unrecognized addon on disk")
    print("Native driver SHA-256:", file_sha(NATIVE))
    print("Backup:", str(BACKUP) if BACKUP.exists() else "not present")


def self_test():
    # Only execute the helper authored for this installer, with fake objects.
    ns = {"logging": logging}
    exec(compile(GUARD, "<mock guard>", "exec"), ns)
    guard = ns["_cfsc_silk_handoff_guard"]
    class NativeError(Exception):
        pass
    def need(condition, msg):
        if not condition:
            raise AssertionError(msg)
    def mock(material="Generic PLA-Silk", buffer=0, heads=(True, True),
             stage=7, running=False, mode="DXC", factory=6,
             fingerprint=NATIVE_SHA, profile=True):
        calls = []
        states = iter(heads)
        def head():
            calls.append("head")
            return next(states)
        def get_buffer(addr):
            calls.append(("buffer", addr))
            return buffer
        c = SimpleNamespace(
            gcode=SimpleNamespace(run_script_from_command=lambda s: calls.append(s)),
            printer_action=SimpleNamespace(get_filament_sensor_state=head),
            box_state=SimpleNamespace(get_tn_value=lambda a,k,n: 1),
            material_data={1: {"material_name": material}})
        cal = SimpleNamespace(c=c, running=running, extruder=mode,
                              factory_feed=factory, fingerprint=fingerprint,
                              profile={"T1A": {"feed_mm": 6}} if profile else {})
        action = SimpleNamespace(get_buffer_state=get_buffer)
        try:
            result = guard(cal, action, 1, "A", stage, NativeError)
        except NativeError as e:
            result = str(e)
        return result, calls
    for material in ("Generic PLA-Silk", "CR-Silk"):
        for buffer in (0, 2):
            result, calls = mock(material=material, buffer=buffer)
            need(result is True and calls == ["M400","head",("buffer",1),"head"], "clear path")
    for buffer in (1, -1, None):
        result, calls = mock(buffer=buffer)
        need(result == "pointer sensor detected but buffer empty failed", "full/invalid buffer")
        need(calls == ["M400","head",("buffer",1),"head"], "no forced feed")
    for heads in ((False, True), (True, False)):
        result, calls = mock(heads=heads)
        need(result == "feeding into pointer sensor failed", "head sensor protection")
    for opts in ({"material":"Generic PLA"}, {"material":"Hyper PLA"}, {"stage":5},
                 {"running":True}, {"mode":"CREALITY"}, {"factory":2},
                 {"fingerprint":"different"}, {"profile":False}, {"material":""}):
        result, calls = mock(**opts)
        need(result is False and calls == [], "native pass-through: %r" % opts)
    print("PASS: mock clear/full/invalid buffer, head sensor, PLA, calibration, stage and fingerprint cases")
    print("No hardware operations performed.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("install", "restore", "status", "self-test"))
    args = p.parse_args()
    try:
        {"install": install, "restore": restore, "status": status, "self-test": self_test}[args.command]()
    except Exception as e:
        print("STOP: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
