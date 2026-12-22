#!/usr/bin/env python3
"""Align the existing native startup and CFS purge parking with a saved Guppy profile."""
import argparse
import json
import math
import os
import pathlib
import re
import stat
import sys
import tempfile
from urllib.request import urlopen

CFG = pathlib.Path("/usr/data/printer_data/config")
NUM = rb"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
SECTION = re.compile(rb"^[ \t]*\[([^\]\r\n]+)\][ \t]*(?:[#;][^\r\n]*)?\r?$", re.M)
PARK = re.compile(
    rb"^([ \t]*G1[ \t]+X)(" + NUM + rb")([ \t]+Y)(" + NUM +
    rb")([ \t]+Z30(?:\.0+)?[ \t]+F6000(?:\.0+)?[ \t]*(?:[#;][^\r\n]*)?\r?)$", re.M | re.I
)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def status():
    objects = "webhooks&print_stats&virtual_sdcard&pause_resume&idle_timeout&box&save_variables&toolhead"
    with urlopen("http://127.0.0.1:7125/printer/objects/query?" + objects, timeout=5) as r:
        return json.load(r)["result"]["status"]


def idle(s):
    require(s["webhooks"]["state"] == "ready"
            and s["print_stats"]["state"] in ("standby", "complete", "cancelled")
            and not s["virtual_sdcard"]["is_active"] and not s["pause_resume"]["is_paused"]
            and s["idle_timeout"]["state"].lower() in ("idle", "ready"),
            "Finish/cancel the print and wait for Klipper to be ready and idle")
    b = s["box"]
    require(b.get("enable") == 1 and b.get("state") in ("connect", "ready", "idle")
            and b.get("is_preloading") in (False, 0, "0", "false")
            and all(v == 0 for v in b.get("preloading_nums", {}).values()),
            "Wait for native CFS to be connected and idle")


def coords(s):
    v = s["save_variables"]["variables"].get("kmax_start_purge")
    require(isinstance(v, list) and len(v) == 10, "Save a verified Prime / Purge profile in Guppy first")
    x, y = v[0], v[2]
    require(all(type(n) in (int, float) and math.isfinite(n) for n in (x, y)),
            "Invalid saved X/Y")
    lo, hi = s["toolhead"]["axis_minimum"], s["toolhead"]["axis_maximum"]
    require(lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1], "Saved X/Y outside live machine travel")
    # Use a non-exponential decimal; the verified firmware parses ordinary numeric G-code.
    def fmt(n):
        return str(int(n)) if n == int(n) else format(n, ".12f").rstrip("0").rstrip(".")
    return fmt(x).encode("ascii"), fmt(y).encode("ascii")


def in_section(data, name, fn):
    headers = list(SECTION.finditer(data))
    matches = [i for i, h in enumerate(headers) if h.group(1).strip().lower() == name]
    require(len(matches) == 1, "Expected exactly one [" + name.decode() + "] in relevant config")
    i = matches[0]
    start = headers[i].end()
    end = headers[i + 1].start() if i + 1 < len(headers) else len(data)
    return data[:start] + fn(data[start:end]) + data[end:]


def plan(printer, box, x, y):
    def park(body):
        require(len(list(PARK.finditer(body))) == 1, "Expected one native START_PRINT G1 X... Y... Z30 F6000 park line; review custom macro manually")
        return PARK.sub(lambda m: m[1]+x+m[3]+y+m[5], body)
    def boxpos(body):
        for key, value in ((b"extrude_pos_x", x), (b"extrude_pos_y", y)):
            p = re.compile(rb"^([ \t]*" + key + rb"[ \t]*:[ \t]*)(" + NUM + rb")([ \t]*(?:[#;][^\r\n]*)?\r?)$", re.M)
            require(len(list(p.finditer(body))) == 1, "Expected exactly one numeric " + key.decode())
            body = p.sub(lambda m: m[1]+value+m[3], body)
        return body
    return in_section(printer, b"gcode_macro start_print", park), in_section(box, b"box", boxpos)


def atomic(path, body, meta):
    fd, tmp = tempfile.mkstemp(prefix=".alliance-park-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as out:
            os.fchown(out.fileno(), meta.st_uid, meta.st_gid)
            os.fchmod(out.fileno(), stat.S_IMODE(meta.st_mode))
            out.write(body)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def run(action):
    s = status()
    x, y = coords(s)
    files = [CFG/"printer.cfg", CFG/"box.cfg"]
    require(all(p.is_file() and not p.is_symlink() for p in files), "Expected regular native config files")
    old = [p.read_bytes() for p in files]
    new = plan(*old, x, y)
    print("Saved purge start: X%s Y%s; existing startup Z30/F6000 retained" % (x.decode(), y.decode()))
    changed = [i for i in range(2) if old[i] != new[i]]
    for i, p in enumerate(files):
        print("%s: %s" % (p.name, "will update X/Y only" if i in changed else "already aligned"))
    if action == "check" or not changed:
        return
    require(os.geteuid() == 0, "Run through root SSH")
    current = status()
    idle(current)
    require(coords(current) == (x, y), "Saved profile changed; run again")
    require(all(p.read_bytes() == raw for p, raw in zip(files, old)), "Config changed during check; run again")
    metas = [p.stat() for p in files]
    backup = pathlib.Path(tempfile.mkdtemp(prefix="alliance-purge-position-", dir=str(CFG.parent)))
    for p, raw, meta in zip(files, old, metas):
        dst = backup/p.name
        dst.write_bytes(raw)
        os.chown(dst, meta.st_uid, meta.st_gid)
        os.chmod(dst, stat.S_IMODE(meta.st_mode))
    print("Original configs backed up to: " + str(backup), flush=True)
    done = []
    try:
        for i in changed:
            atomic(files[i], new[i], metas[i])
            done.append(i)
        require(all(p.read_bytes() == raw for p, raw in zip(files, new)), "Readback mismatch")
    except BaseException:
        for i in reversed(done):
            atomic(files[i], old[i], metas[i])
        raise
    print("PASS: Only the startup and native purge X/Y settings changed. Run RESTART in Fluidd when idle.")
    print("No commands, motion, heater changes or firmware restart were issued.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("check", "install"))
    try:
        run(p.parse_args().action)
    except Exception as e:
        sys.exit("STOP: " + str(e))


if __name__ == "__main__":
    main()
