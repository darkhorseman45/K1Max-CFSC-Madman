#!/usr/bin/env python3
"""Idle-only, reversible installation for Tony's exact six-mm native driver."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from urllib.request import urlopen

ROOT = Path("/usr/data/GuppyScreen-CFS-C-Calibrator")
ADDON = ROOT / "cfsc_calibration.py"
CFG = Path("/usr/data/printer_data/config/box.cfg")
SHIM = Path("/usr/data/box_control.pyc")
MOUNT = Path("/usr/share/klipper/klippy/extras/box_control.pyc")
NATIVE = ROOT / "native-box_control.pyc"
NATIVE_SHA = "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5"
SHIM_SHA = "6b485d3342f3d285eef2d7260a3202f63f95d6e9708bf322c8ad8ea810a37d7d"
# Both reviewed baselines: prior silk guard and unmodified calibration addon.
ADDON_SHAS = {
    "be34b7246f8c6857adcc5f62822a9014604ffb638d5930a68b5120ebc2d75026",
    "9898f1807ff9407d5529a06acea3900479884772a24b42b0f7a94bb0bce9f5e5",
    "4c60aef99b8a450a303f7add497c5a54e7c5ea0f1059ab7816814d88cfdd328d",
}
ADDON_BACKUP = ROOT / "cfsc_calibration.py.before-madman-cutter-v1"
CFG_BACKUP = CFG.parent / "box.cfg.before-madman-35mm-v1"
HERE = Path(__file__).resolve().parent
MARKER = b"# BEGIN MADMAN CUTTER GUARD V1"
ANCHOR = b"    printer_cls.get_filament_sensor_state = head\n    action_cls.get_measuring_wheel = wheel\n"

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def check_driver():
    need(os.geteuid() == 0, "Run as root on the printer")
    for p, expected in ((SHIM, SHIM_SHA), (MOUNT, SHIM_SHA), (NATIVE, NATIVE_SHA)):
        need(p.is_file() and sha(p.read_bytes()) == expected, "Unexpected native driver: " + str(p))
    for p in (ADDON, CFG, ADDON_BACKUP, CFG_BACKUP):
        need(not p.is_symlink(), "Refusing symlink: " + str(p))

def get_status(objects):
    with urlopen("http://127.0.0.1:7125/printer/objects/query?" + objects, timeout=8) as res:
        return json.load(res)["result"]["status"]

def check_idle():
    s = get_status("webhooks&print_stats&virtual_sdcard&idle_timeout&pause_resume&box&cfs_calibration")
    need(s["webhooks"]["state"] == "ready", "Klipper not ready")
    need(s["print_stats"]["state"] in ("standby", "complete", "cancelled")
         and s["virtual_sdcard"]["is_active"] is False
         and s["pause_resume"]["is_paused"] is False
         and s["idle_timeout"]["state"].lower() in ("idle", "ready"),
         "Printer must be idle, not printing or paused")
    b = s["box"]
    need(b["state"] == "connect" and b["cutter_state"] == "connect"
         and b["enable"] == 1 and b["is_preloading"] is False
         and isinstance(b["preloading_nums"], dict)
         and all(v in (0, "0") for v in b["preloading_nums"].values()),
         "CFS-C must be connected, enabled, finished preloading")
    c = s["cfs_calibration"]
    need(c["running"] is False and c["factory_feed"] == 6, "Unexpected calibration state")

def transform(raw):
    need(sha(raw) in ADDON_SHAS, "Calibration addon does not match a reviewed baseline")
    need(raw.count(ANCHOR) == 1 and raw.rstrip().endswith(ANCHOR.rstrip()), "Unexpected attach source layout")
    need(MARKER not in raw, "Guard already in source")
    source = (HERE / "cutter_guard.py").read_bytes()
    patched = raw.replace(ANCHOR, ANCHOR + b"    _madman_attach_cutter_guard(ns, fingerprint)\n", 1)
    patched += b"\n" + MARKER + b"\n" + source + b"\n# END MADMAN CUTTER GUARD V1\n"
    compile(patched, str(ADDON), "exec")
    return patched

def set_length(raw, old=37, new=35):
    pattern = rb"(?m)^([ \t]*retrude_cut_material_length[ \t]*:[ \t]*)(\d+)([ \t]*(?:\#[^\r\n]*)?)(\r?)$"
    matches = list(re.finditer(pattern, raw))
    need(len(matches) == 1, "Expected exactly one cutter retraction setting")
    m = matches[0]
    need(int(m.group(2)) == old, "Expected cutter length %s; found %s" % (old, m.group(2).decode()))
    return raw[:m.start(2)] + str(new).encode() + raw[m.end(2):]

def atomic(path, data, attrs):
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fchown(f.fileno(), attrs.st_uid, attrs.st_gid)
            os.fchmod(f.fileno(), stat.S_IMODE(attrs.st_mode))
            os.fsync(f.fileno())
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    need(path.read_bytes() == data, "Write verification failed")

def preserve(path, backup, old):
    if backup.exists():
        need(backup.read_bytes() == old, "Backup exists but differs: " + str(backup))
    else:
        attrs = path.stat()
        fd = os.open(str(backup), os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IMODE(attrs.st_mode))
        with os.fdopen(fd, "wb") as f:
            f.write(old)
            f.flush()
            os.fchown(f.fileno(), attrs.st_uid, attrs.st_gid)
            os.fchmod(f.fileno(), stat.S_IMODE(attrs.st_mode))
            os.fsync(f.fileno())
    need(backup.read_bytes() == old, "Backup verification failed")

def change(path, backup, fn):
    old = path.read_bytes()
    if backup.exists() and fn(backup.read_bytes()) == old:
        print("Already applied:", path)
        return
    new = fn(old)
    preserve(path, backup, old)
    check_idle()
    need(path.read_bytes() == old, "File changed during preflight")
    atomic(path, new, path.stat())
    print("PASS:", path, "backup:", backup)
    print("Restart Klipper while idle to activate; no motion or service restart performed.")

def restore(path, backup, fn):
    need(backup.is_file(), "Backup missing: " + str(backup))
    old, current = backup.read_bytes(), path.read_bytes()
    if current == old:
        print("Already restored:", path)
        return
    need(current == fn(old), "File has changed since this patch; no overwrite")
    check_idle()
    need(path.read_bytes() == current, "File changed during preflight")
    atomic(path, old, path.stat())
    print("PASS: restored", path, "Restart Klipper while idle.")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("check", "status", "install", "set-35", "restore", "restore-length"))
    args = p.parse_args()
    if args.action == "status":
        for path in (ADDON, NATIVE, CFG):
            need(path.is_file(), "Missing " + str(path))
            print(path, "SHA256", sha(path.read_bytes()))
        print("Guard on disk:", MARKER in ADDON.read_bytes())
        print("Cutter length:", re.findall(rb"(?m)^\s*retrude_cut_material_length\s*:\s*([^\r\n]+)", CFG.read_bytes()))
        try:
            print("Running guard:", get_status("cfsc_cutter_guard").get("cfsc_cutter_guard"))
        except Exception as exc:
            print("Runtime query unavailable:", exc)
        return
    check_driver()
    check_idle()
    if args.action == "check":
        raw = ADDON.read_bytes()
        if MARKER in raw:
            need(ADDON_BACKUP.is_file() and transform(ADDON_BACKUP.read_bytes()) == raw, "Unrecognized guarded addon")
        else:
            transform(raw)
        print("PASS: reviewed native driver and calibration addon, printer idle.")
    elif args.action == "install":
        change(ADDON, ADDON_BACKUP, transform)
    elif args.action == "set-35":
        change(CFG, CFG_BACKUP, set_length)
    elif args.action == "restore":
        restore(ADDON, ADDON_BACKUP, transform)
    elif args.action == "restore-length":
        # Restore ONLY the length to 37, preserve subsequent edits to other settings.
        need(CFG_BACKUP.is_file(), "Original 37 mm backup missing")
        set_length(CFG_BACKUP.read_bytes())
        current = CFG.read_bytes()
        updated = set_length(current, 35, 37)
        check_idle()
        need(CFG.read_bytes() == current, "File changed during preflight")
        atomic(CFG, updated, CFG.stat())
        print("PASS: restored 37 mm only. Restart Klipper while idle.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit("STOP: " + str(exc))
