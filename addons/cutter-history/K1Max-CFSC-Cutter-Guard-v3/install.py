#!/usr/bin/env python3
"""Idle-only Alliance Electronics Cutter Guard v3 upgrade from validated running v2."""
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
SHIM = Path("/usr/data/box_control.pyc")
MOUNT = Path("/usr/share/klipper/klippy/extras/box_control.pyc")
NATIVE = ROOT / "native-box_control.pyc"
NATIVE_SHA = "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5"
SHIM_SHA = "6b485d3342f3d285eef2d7260a3202f63f95d6e9708bf322c8ad8ea810a37d7d"
V2_SHA = "66ea2779923e11c3c06b639bc09d7e2729b337cd7d38f7b6e76bc2133eef38f9"
BACKUP = ROOT / "cfsc_calibration.py.before-madman-cutter-v3"
HERE = Path(__file__).resolve().parent
V2_BEGIN = b"# BEGIN MADMAN CUTTER GUARD V2\n"
V2_END = b"# END MADMAN CUTTER GUARD V2\n"
V3_BEGIN = b"# BEGIN MADMAN CUTTER GUARD V3\n"
V3_END = b"# END MADMAN CUTTER GUARD V3\n"

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def check_driver():
    need(os.geteuid() == 0, "Run as root on the printer")
    for p, expected in ((SHIM, SHIM_SHA), (MOUNT, SHIM_SHA), (NATIVE, NATIVE_SHA)):
        need(p.is_file() and sha(p.read_bytes()) == expected, "Unexpected native driver: " + str(p))
    for p in (ADDON, BACKUP):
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
    need(b.get("cutter_filament_sensor") == 0 and all(
        b.get("T%d" % i, {}).get("five_way_sensor") == 0
        for i in range(1, 5) if b.get("T%d" % i, {}).get("state") == "connect"),
        "Filament path must be empty before upgrade")
    c = s["cfs_calibration"]
    need(c["running"] is False and c["factory_feed"] == 6, "Unexpected calibration state")

def transform(raw):
    need(sha(raw) == V2_SHA, "V2 addon does not match the exact reviewed installation")
    need(raw.count(V2_BEGIN) == 1 and raw.count(V2_END) == 1 and raw.endswith(V2_END),
         "Unexpected V2 guard insertion layout")
    prefix = raw[:raw.index(V2_BEGIN)]
    need(prefix.count(b"    _madman_attach_cutter_guard(ns, fingerprint)\n") == 1,
         "Unexpected guard attach hook")
    source = (HERE / "cutter_guard.py").read_bytes()
    result = prefix + V3_BEGIN + source + b"\n" + V3_END
    compile(result, str(ADDON), "exec")
    return result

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
    check_runtime()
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
    check_runtime()
    need(path.read_bytes() == current, "File changed during preflight")
    atomic(path, old, path.stat())
    print("PASS: restored", path, "Restart Klipper while idle.")


def guard_status():
    obj = get_status("cfsc_cutter_guard").get("cfsc_cutter_guard")
    need(isinstance(obj, dict) and obj.get("version") in (2, 3),
         "Running guard not confirmed; restart Klipper or inspect log")
    return obj

def check_runtime():
    check_idle()
    g = guard_status()
    need(g.get("active") is None and not g.get("in_tool_change") and g.get("fault") == "",
         "Guard active or fault latched; resolve before changing the addon")
    need(g.get("last_readback") == 1, "Run CFSC_CUTTER_STATUS and verify RIGHT with both sensors clear")
    return g

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("check", "install", "status", "restore"))
    args = p.parse_args()
    if args.action == "status":
        raw = ADDON.read_bytes()
        print("Addon SHA256:", sha(raw))
        print("Guard v3 on disk:", V3_BEGIN in raw)
        try:
            print("Running guard:", guard_status())
        except Exception as exc:
            print("Runtime guard unavailable:", exc)
        return
    check_driver()
    g = check_runtime()
    raw = ADDON.read_bytes()
    if args.action == "check":
        if V3_BEGIN in raw:
            need(BACKUP.is_file() and transform(BACKUP.read_bytes()) == raw,
                 "Unrecognized v3 source")
        else:
            transform(raw)
        print("PASS: exact reviewed native driver, v2/v3 addon and idle guard.")
    elif args.action == "install":
        need(g["version"] == 2 or V3_BEGIN in raw, "Unexpected running guard version")
        change(ADDON, BACKUP, transform)
    elif args.action == "restore":
        restore(ADDON, BACKUP, transform)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit("STOP: " + str(exc))
