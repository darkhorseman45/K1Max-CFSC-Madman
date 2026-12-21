#!/usr/bin/env python3
"""Passive SocketCAN flight recorder; standard-library only, Python 3.7+."""
import datetime
import fcntl
import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path("/usr/data/cfsc-can-watch")
LOG = Path("/usr/data/printer_data/logs/klippy.log")
IFACE = "can0"
POST_SECONDS = 20
MIB = 1024 * 1024
STATUS = ROOT / "status.json"
SCRIPT = os.path.realpath(__file__)
STOP = threading.Event()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")


def write_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n")
    os.replace(str(tmp), str(path))


class Ring:
    def __init__(self, path, limit, count):
        self.path, self.limit, self.count = Path(path), limit, count
        self.f = open(str(self.path), "ab", buffering=65536)
        self.size = self.path.stat().st_size

    def write(self, s):
        b = s.encode("utf-8", errors="replace")
        if self.size + len(b) > self.limit and self.size:
            self.f.close()
            for i in range(self.count - 1, 0, -1):
                source = self.path if i == 1 else Path(str(self.path) + "." + str(i - 1))
                dest = Path(str(self.path) + "." + str(i))
                if source.exists():
                    os.replace(str(source), str(dest))
            self.f = open(str(self.path), "wb", buffering=65536)
            self.size = 0
        self.f.write(b)
        self.size += len(b)

    def flush(self):
        self.f.flush()

    def close(self):
        self.f.close()


class Trigger:
    def __init__(self, folder):
        self.folder = folder
        self.lock = threading.Lock()
        self.deadline = None
        self.detail = None

    def observe(self, line):
        if "FS2831" not in line and not (
            "serial_can:" in line and "lost_cnt: 3" in line
        ):
            return
        with self.lock:
            if self.deadline is None:
                self.detail = line.strip()
                self.deadline = time.monotonic() + POST_SECONDS
                (self.folder / "TRIGGER.txt").write_text(
                    now() + "\n" + self.detail + "\n"
                    + "Recording stops after %d more seconds.\n" % POST_SECONDS
                )

    def expired(self):
        with self.lock:
            return self.deadline is not None and time.monotonic() >= self.deadline


def relevant(line):
    return any(x in line for x in (
        "[serial_can:", "[box_control:", "cfsc_calibration", "FS2831",
        "FR0122", "FR2851", "FR2865", "form tip config",
        "G0 E", "M109 S", "M104 S", "device not online",
        "filament_sensor:_button_handler"
    )) and "[webhooks:process_received:" not in line


def tail_worker(folder, trigger):
    out = Ring(folder / "klippy-events.log", 2 * MIB, 4)
    inp = None
    first = True
    try:
        while not STOP.is_set():
            try:
                st = LOG.stat()
                if inp is None or os.fstat(inp.fileno()).st_ino != st.st_ino:
                    if inp is not None:
                        inp.close()
                    inp = LOG.open("rb")
                    if first:
                        inp.seek(0, os.SEEK_END)
                    first = False
                    out.write(now() + " log opened " + str(LOG) + "\n")
                elif st.st_size < inp.tell():
                    inp.seek(0)
                for _ in range(1000):
                    pos = inp.tell()
                    raw = inp.readline()
                    if not raw:
                        break
                    if not raw.endswith(b"\n"):
                        inp.seek(pos)
                        break
                    line = raw.decode("utf-8", "replace")
                    if relevant(line):
                        out.write(line)
                        trigger.observe(line)
                out.flush()
            except (OSError, ValueError) as exc:
                out.write(now() + " log read error: " + str(exc) + "\n")
                out.flush()
                if inp is not None:
                    inp.close()
                    inp = None
                if STOP.wait(2):
                    break
            STOP.wait(0.25)
    finally:
        if inp is not None:
            inp.close()
        out.close()


def stats_worker(folder):
    out = Ring(folder / "can-interface.log", 256 * 1024, 4)
    try:
        while not STOP.is_set():
            out.write("\n===== " + now() + " =====\n")
            try:
                buf = subprocess.check_output(
                    ["ip", "-s", "-d", "link", "show", IFACE],
                    stderr=subprocess.STDOUT, timeout=4
                )
                out.write(buf.decode("utf-8", "replace"))
            except Exception as exc:
                out.write("Interface query error: " + str(exc) + "\n")
            out.flush()
            STOP.wait(10)
    finally:
        out.close()


def describe_frame(raw, flags, wall, mono):
    if len(raw) != 16:
        return "%.6f %.6f UNKNOWN len=%d %s\n" % (
            wall, mono, len(raw), raw.hex()
        )
    canid, dlc, payload = struct.unpack("=IB3x8s", raw)
    direction = "LOCAL_TX" if flags & getattr(socket, "MSG_DONTROUTE", 4) else "RX"
    kind = "ERR" if canid & 0x20000000 else "CAN"
    return "%.6f %.6f %s %s %08X %d %s\n" % (
        wall, mono, direction, kind, canid, dlc, payload[:min(dlc, 8)].hex().upper()
    )


def setup_socket():
    sock = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 512 * 1024)
    err_supported = False
    try:
        sock.setsockopt(getattr(socket, "SOL_CAN_RAW", 101),
                        getattr(socket, "CAN_RAW_ERR_FILTER", 2),
                        struct.pack("=I", 0x1fffffff))
        err_supported = True
    except OSError:
        pass
    drops_supported = False
    if hasattr(socket, "SO_RXQ_OVFL"):
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RXQ_OVFL, 1)
            drops_supported = True
        except OSError:
            pass
    sock.bind((IFACE,))
    sock.settimeout(0.25)
    return sock, err_supported, drops_supported


def proc_is_monitor(pid):
    try:
        return Path("/proc/%d/cmdline" % int(pid)).read_bytes().split(b"\x00")[:3] == [
            os.fsencode(sys.executable), os.fsencode(SCRIPT), b"_record"
        ]
    except (OSError, ValueError, TypeError):
        return False


def get_status():
    try:
        return json.loads(STATUS.read_text())
    except (OSError, ValueError):
        return {}


def stop_signal(signum, frame):
    STOP.set()


def record():
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "monitor.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("Another recorder is already running.", flush=True)
            return 1
        if shutil.disk_usage(str(ROOT)).free < 300 * MIB:
            print("Insufficient free space; need at least 300 MiB.", flush=True)
            return 1
        used = sum(p.stat().st_size for p in ROOT.rglob("*") if p.is_file())
        if used > 512 * MIB:
            print("Recorder data exceeds 512 MiB. Archive/remove old sessions first.", flush=True)
            return 1
        sock, errors, drops = setup_socket()
        folder = ROOT / ("capture-" + time.strftime("%Y%m%d-%H%M%S") + "-" + str(os.getpid()))
        folder.mkdir()
        trigger = Trigger(folder)
        trace = Ring(folder / "can-frames.log", 8 * MIB, 5)
        info = {
            "pid": os.getpid(), "session": str(folder), "started": now(),
            "running": True, "frames": 0, "error_frames": 0,
            "socket_error_filter": errors, "socket_drop_reporting": drops,
            "socket_reported_drops": None, "trigger": None,
            "stop_reason": None
        }
        write_json(STATUS, info)
        signal.signal(signal.SIGTERM, stop_signal)
        signal.signal(signal.SIGINT, stop_signal)
        thread1 = threading.Thread(target=tail_worker, args=(folder, trigger), daemon=True)
        thread2 = threading.Thread(target=stats_worker, args=(folder,), daemon=True)
        thread1.start()
        thread2.start()
        print("Recording:", folder, flush=True)
        reason = "manual stop"
        last_flush = last_status = time.monotonic()
        try:
            while not STOP.is_set():
                if trigger.expired():
                    reason = "FS2831 / three missed heartbeats; post-trigger recording complete"
                    break
                try:
                    raw, ancillary, flags, _ = sock.recvmsg(72, 128)
                    m = time.monotonic()
                    trace.write(describe_frame(raw, flags, time.time(), m))
                    info["frames"] += 1
                    if len(raw) >= 4 and struct.unpack("=I", raw[:4])[0] & 0x20000000:
                        info["error_frames"] += 1
                    if drops:
                        for level, typ, data in ancillary:
                            if level == socket.SOL_SOCKET and typ == socket.SO_RXQ_OVFL and len(data) >= 4:
                                info["socket_reported_drops"] = struct.unpack("=I", data[:4])[0]
                except socket.timeout:
                    m = time.monotonic()
                if m - last_flush >= 1:
                    trace.flush()
                    last_flush = m
                if m - last_status >= 5:
                    info["trigger"] = trigger.detail
                    write_json(STATUS, info)
                    last_status = m
                    if shutil.disk_usage(str(ROOT)).free < 150 * MIB:
                        reason = "low disk space"
                        break
                    if not thread1.is_alive() or not thread2.is_alive():
                        reason = "background diagnostic worker failed"
                        break
        except Exception as exc:
            reason = "recorder error: " + repr(exc)
            print(reason, flush=True)
        finally:
            STOP.set()
            sock.close()
            trace.close()
            thread1.join(timeout=5)
            thread2.join(timeout=5)
            info.update(running=False, ended=now(), trigger=trigger.detail, stop_reason=reason)
            write_json(STATUS, info)
            write_json(folder / "summary.json", info)
            print(reason, flush=True)
        return 0


def status():
    data = get_status()
    if not data:
        print("No recorder session found.")
        return 1
    data["process_alive"] = proc_is_monitor(data.get("pid"))
    print(json.dumps(data, indent=2))
    return 0


def start():
    ROOT.mkdir(parents=True, exist_ok=True)
    data = get_status()
    if proc_is_monitor(data.get("pid")):
        print("Already running.")
        return status()
    with (ROOT / "launcher.log").open("ab") as out:
        proc = subprocess.Popen(
            [sys.executable, SCRIPT, "_record"],
            stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
            start_new_session=True, close_fds=True
        )
    time.sleep(1.2)
    if proc.poll() is not None:
        print("Recorder failed to start; see", ROOT / "launcher.log")
        return 1
    return status()


def stop():
    data = get_status()
    pid = data.get("pid")
    if proc_is_monitor(pid):
        os.kill(int(pid), signal.SIGTERM)
        for _ in range(30):
            if not proc_is_monitor(pid):
                break
            time.sleep(0.2)
    return status()


def pack():
    data = get_status()
    if proc_is_monitor(data.get("pid")):
        print("Stop the recorder first, or let it finish automatically.")
        return 1
    if not data.get("session"):
        print("No capture to archive.")
        return 1
    folder = Path(data["session"])
    if folder.parent != ROOT or not folder.is_dir():
        print("Invalid session directory.")
        return 1
    archive = ROOT / (folder.name + ".tar.gz")
    with tarfile.open(str(archive), "w:gz", compresslevel=3) as tar:
        tar.add(str(folder), arcname=folder.name)
    print("Archive:", archive)
    return 0


def self_test():
    raw = struct.pack("=IB3x8s", 0x123, 3, bytes.fromhex("0102030000000000"))
    assert "RX CAN 00000123 3 010203" in describe_frame(raw, 0, 1, 2)
    assert "LOCAL_TX" in describe_frame(raw, getattr(socket, "MSG_DONTROUTE", 4), 1, 2)
    assert relevant("[serial_can:online_check:646] lost_cnt: 3")
    assert not relevant("[webhooks:process_received:241] box_control")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "ring.log"
        ring = Ring(path, 8, 3)
        for token in ("aaaa\n", "bbbb\n", "cccc\n", "dddd\n"):
            ring.write(token)
        ring.close()
        assert path.read_text() == "dddd\n"
        assert Path(str(path)+".1").read_text() == "cccc\n"
        assert Path(str(path)+".2").read_text() == "bbbb\n"
        trigger = Trigger(Path(d))
        trigger.observe("one unrelated error")
        assert trigger.deadline is None
        trigger.observe("FS2831 device offline")
        assert trigger.deadline is not None
        assert (Path(d)/"TRIGGER.txt").exists()
    print("PASS: frame formatting, bounded rotation, event filtering and trigger logic")
    return 0


if __name__ == "__main__":
    commands = {"start": start, "status": status, "stop": stop, "pack": pack,
                "_record": record, "self-test": self_test}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        print("Usage: %s start|status|stop|pack|self-test" % sys.argv[0])
        sys.exit(2)
    sys.exit(commands[sys.argv[1]]())
