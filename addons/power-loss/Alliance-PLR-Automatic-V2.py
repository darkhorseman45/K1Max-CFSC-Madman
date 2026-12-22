#!/usr/bin/env python3
"""Alliance Electronics K1 Max automatic power-loss recovery Z fix V2.

Fresh install or direct V1 upgrade while idle:
  python3 Alliance-PLR-Automatic-V2.py install
  /etc/appetc/init.d/CS55klipper_service restart

Start a NEW print after installation to capture checkpoints. When power
returns, select the normal Recover Print option; no Fluidd commands are
required for a matching saved checkpoint. Works under the same mechanical
assumption as ordinary power recovery: the bed must retain its physical Z.
This is not an absolute height sensor, and an abrupt outage can occur
between native checkpoints. Do not select Recover if the bed moved while
unpowered. Missing or stale checkpoints are not used for automatic movement.

Optional diagnostic: ALLIANCE_PLR_STATUS (not required for normal recovery).
Restore original firmware recovery: python3 Alliance-PLR-Automatic-V2.py restore
then restart Klipper. No CFS-C, Guppy, camera or box.cfg changes.
"""
import argparse
import hashlib
import json
import marshal
import os
import pwd
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path("/usr/data/Alliance-PLR-Z")
EXTRAS = Path("/usr/share/klipper/klippy/extras")
ACTIVE = EXTRAS / "creality_power_less.pyc"
NATIVE = ROOT / "native-creality_power_less.pyc"
LOADER = ROOT / "creality_power_less.pyc"
ADDON = ROOT / "alliance_plr.py"
PATCH = Path("/usr/data/patch.sh")
MARKER = "# BEGIN ALLIANCE_PLR_Z_V1"
END = "# END ALLIANCE_PLR_Z_V1"
HASHES = {
    "creality_power_less.pyc": "65a25e6f5a5bff5e40701a45252953181092964ed9c7a1a059ec81f15831a991",
    "gcode_move.pyc": "0616f747539cdaff5ab8ebd6a5888870b16003d7daac567569baf55e2faadbd3",
    "virtual_sdcard.pyc": "48dd85f8901a6653696461f26591265cab6b97f86df97a723e181d5a61154786",
    "gcode_macro_cmd.pyc": "39c48380b3ea4eee4c25d185a22bff8d616112009452b57f3eb628b9b1e3d64a",
    "homing.pyc": "5fd21540ce18c8b98efce80c4abbe3cd787d24b34dfd4e30c26a1cede925ee21",
    "force_move.pyc": "8363f5cd2a1d307f45dd707f06312378bd70ae0dec4b3a36751b183b5b428a7d",
    "creality_features.pyc": "2f8815f6b74a68cdf70684420da9952ad6270acfed419a05a13b324baa397d9f",
}
# Embedded addon below.
SOURCE = '"""Alliance PLR Z correction for reviewed K1 Max firmware. Loaded in Klipper."""\nimport hashlib\nimport json\nimport logging\nimport math\nimport os\nimport types\n\nROOT = "/usr/data/Alliance-PLR-Z"\nSNAP = ROOT + "/state/z-checkpoint.json"\nVERSION = 2\nAUTO_MODES = ("checkpoint", "parked", "resumed")\n\ndef number(v):\n    n = float(v)\n    if not math.isfinite(n):\n        raise ValueError("non-finite Z")\n    return n\n\ndef identity(data):\n    p = data["file_path"]\n    st = os.stat(p)\n    return [p, int(data["position"]), int(data["layer"]), st.st_size,\n            st.st_mtime_ns, number(data["base_position"][2]),\n            number(data["homing_position"][2])]\n\ndef clone(fn, offset, replace_final=False):\n    # Exact instruction locations reviewed against the supplied 3.8 bytecode.\n    c = fn.__code__\n    bc = bytearray(c.co_code)\n    expected = {672: "0749689823d2816dae5db0631b7d93137d3d98210e0010192216587af107b735",\n                3032: "f7b1f63112d014b6b2f54e4b3694d51b5530b16f8e57211e175cf97762ef6ae7"}\n    if (hashlib.sha256(bc).hexdigest() != expected[offset] or\n            bc[offset:offset+2] != bytes((87,0))):\n        raise RuntimeError("PLR native exception handler differs")\n    bc[offset:offset+2] = bytes((130,0))  # reraise original recovery error\n    consts = list(c.co_consts)\n    if replace_final:\n        old = "SET_KINEMATIC_POSITION z=%s"\n        if consts.count(old) != 1 or bc[604:606] != bytes((100, consts.index(old))):\n            raise RuntimeError("PLR native final Z command differs")\n        # Native already executed the final G1 and M400. Do not relabel Z.\n        consts[consts.index(old)] = "M400 ; Alliance retains restored Z %s"\n    code = c.replace(co_code=bytes(bc), co_consts=tuple(consts))\n    return types.FunctionType(code, fn.__globals__, fn.__name__, fn.__defaults__, fn.__closure__)\n\nclass Recovery:\n    def __init__(self, pl):\n        self.pl = pl\n        self.printer = pl.printer\n        self.gcode = pl.gcode\n        self.reactor = pl.reactor\n        self.confirmed = None\n        self.snapshot = None\n        self.active = False\n        self.in_recovery = False\n        self.last = "Starting"\n        self.native_restore = pl.restore_print\n        self.original_save = pl.save_print_infos\n        self.original_clear = pl.rm_power_loss_info\n        self.fixed_restore = types.MethodType(clone(self.native_restore.__func__, 672, True), pl)\n        self.printer.register_event_handler("klippy:ready", self.ready)\n        self.gcode.register_command("ALLIANCE_PLR_STATUS", self.status,\n                                   desc="Read power recovery Z checkpoint")\n        self.gcode.register_command("ALLIANCE_PLR_CONFIRM", self.confirm,\n                                   desc="Confirm physically verified Z for native power recovery")\n\n    def ready(self):\n        self.gm = self.printer.lookup_object("gcode_move")\n        self.th = self.printer.lookup_object("toolhead")\n        self.pause_obj = self.printer.lookup_object("pause_resume")\n        self.fixed_move = types.MethodType(clone(self.gm.cmd_CX_RESTORE_GCODE_STATE.__func__, 3032), self.gm)\n        self.original_move = self.gm.cmd_CX_RESTORE_GCODE_STATE\n        try:\n            with open(SNAP) as f:\n                self.snapshot = json.load(f)\n        except (OSError, ValueError):\n            pass\n        self.pl.save_print_infos = self.save\n        self.pl.rm_power_loss_info = self.clear\n        self.pl.restore_print = self.restore\n        # Preserve the previously registered native / customised command handlers.\n        for name, wrapper in (("PAUSE", self.pause), ("RESUME", self.resume),\n                              ("SDCARD_PRINT_FILE", self.start_file)):\n            old = self.gcode.register_command(name, None)\n            if old is None:\n                raise RuntimeError("PLR: missing native command " + name)\n            setattr(self, "old_" + name, old)\n            self.gcode.register_command(name, wrapper)\n        self.active = True\n        self.last = "Ready"\n        logging.info("ALLIANCE PLR Z V2 ACTIVE: automatic on native Recover Print")\n    \n    def get_status(self, eventtime):\n        return {"version": VERSION, "active": self.active, "automatic": True, "message": self.last,\n                "checkpoint": self.snapshot, "confirmed": self.confirmed is not None}\n\n    def persist(self, snap):\n        if snap == self.snapshot:\n            return\n        tmp = SNAP + ".tmp"\n        with open(tmp, "w") as f:\n            json.dump(snap, f, separators=(",", ":"), allow_nan=False)\n            f.flush()\n            os.fsync(f.fileno())\n        os.replace(tmp, SNAP)\n        self.snapshot = snap\n        # The rename must survive a sudden shutdown, not only the file write.\n        dfd = os.open(os.path.dirname(SNAP), os.O_RDONLY | os.O_DIRECTORY)\n        try:\n            os.fsync(dfd)\n        finally:\n            os.close(dfd)\n    \n    def capture(self, data, mode):\n        try:\n            if self.in_recovery or not data or int(data.get("z_safe_index", 0)) != 0:\n                return\n            if "z" not in self.th.get_kinematics().get_status(self.reactor.monotonic())["homed_axes"]:\n                return\n            ident = identity(data)\n            if (self.snapshot and self.snapshot.get("identity") == ident\n                    and self.snapshot.get("mode") == "recovery_started"):\n                return\n            if self.snapshot and self.snapshot.get("identity") == ident and self.snapshot.get("mode") == "parked" and mode == "checkpoint" and self.pause_obj.is_paused:\n                return\n            if (mode == "checkpoint" and self.pause_obj.is_paused\n                    and self.snapshot and self.snapshot.get("mode") == "parked"):\n                mode = "parked"\n            self.persist({"identity": ident, "machine_z": number(self.th.get_position()[2]), "mode": mode})\n        except Exception:\n            logging.exception("ALLIANCE PLR Z: could not record height; native print unchanged")\n\n    def save(self, handler):\n        def write(data):\n            result = handler(data)\n            self.capture(data, "checkpoint")\n            return result\n        return self.original_save(write)\n\n    def clear(self, *args, **kwargs):\n        result = self.original_clear(*args, **kwargs)\n        self.confirmed = None\n        self.snapshot = None\n        try:\n            os.unlink(SNAP)\n        except FileNotFoundError:\n            pass\n        except OSError:\n            logging.exception("ALLIANCE PLR Z: could not clear old sidecar")\n        return result\n\n    def read_record(self):\n        if not self.pl.rom.checking_available():\n            raise ValueError("No native unfinished print checkpoint")\n        data = self.pl.rom.read_datas()\n        ident = identity(data)\n        if int(data.get("z_safe_index", 0)) != 0 or abs(number(data.get("passive_z_offset", 0))) > .001:\n            raise ValueError("Checkpoint is from an interrupted native recovery; ordinary Z correction is not applicable")\n        if not data.get("absolute_coord", False):\n            raise ValueError("Relative XYZ checkpoint unsupported")\n        # This firmware\'s inspected trace restores the saved base Z and then\n        # adds a separate probe-offset adjustment of zero. Other modes are\n        # not treated as equivalent without firmware validation.\n        if number(data.get("SET_GCODE_OFFSET", 0)) not in (0, -5):\n            raise ValueError("Native extra probe-offset recovery mode is not reviewed")\n        pos = int(data["position"])\n        if not 0 < pos < ident[3]:\n            raise ValueError("Invalid native file position")\n        xyze = self.pl.getXYZE(data["file_path"], pos)\n        z = number(xyze["Z"])\n        if z <= 0:\n            raise ValueError("Native checkpoint has no positive print Z")\n        return data, ident, z\n\n    def bounds(self):\n        st = self.th.get_kinematics().get_status(self.reactor.monotonic())\n        return float(st["axis_minimum"][2]), float(st["axis_maximum"][2])\n\n    def check_z(self, data, target, actual):\n        lo, hi = self.bounds()\n        lift = 5.0 if target < 3.0 else 2.0\n        final = target + number(data["base_position"][2])\n        if not (lo <= actual <= hi and lo <= final <= hi and actual + lift <= hi):\n            raise ValueError("Recovery Z or native clearance is outside configured travel")\n        # A retained bed below the print plane (larger Z) is expected. If less,\n        # the native XY homing route may cross the model before adequate lift.\n        if actual + lift < final:\n            raise ValueError("Actual Z is too close to the model for native recovery")\n        return actual - target\n\n    def matching_snapshot(self, ident):\n        snap = self.snapshot\n        if isinstance(snap, dict) and snap.get("identity") == ident:\n            return snap\n        return None\n\n    def status(self, gcmd):\n        try:\n            data, ident, target = self.read_record()\n            snap = self.matching_snapshot(ident)\n            if self.confirmed and self.confirmed[0] == ident:\n                readiness = "manual verified Z override"\n            elif snap and snap.get("mode") in AUTO_MODES:\n                readiness = "automatic on Recover Print (retained bed reference)"\n            else:\n                readiness = "no usable automatic recovery Z"\n            gcmd.respond_info("Alliance PLR Z v2: saved layer=%s file Z=%.4f saved Z offset=%.4f\\n%s\\nRecovery: %s" %\n                (data["layer"], target, data["base_position"][2],\n                 ("Recorded %s machine Z=%.4f" % (snap["mode"], snap["machine_z"])) if snap else "No matching Z snapshot",\n                 readiness))\n        except Exception as e:\n            gcmd.respond_info("Alliance PLR Z v2: " + str(e))\n\n    def confirm(self, gcmd):\n        try:\n            if self.pl.print_stats.state in ("printing", "paused"):\n                raise ValueError("Use only for an unfinished print after restart, not a live job")\n            data, ident, target = self.read_record()\n            arg = gcmd.get("Z", None)\n            if arg is not None:\n                actual = number(arg)\n            elif gcmd.get_int("SAVED", 0) == 1:\n                snap = self.matching_snapshot(ident)\n                if not snap or snap.get("mode") not in AUTO_MODES:\n                    raise ValueError("No usable recorded Z; supply verified machine Z")\n                actual = number(snap["machine_z"])\n            else:\n                raise ValueError("Specify verified physical machine Z or SAVED=1 if recorded position was retained")\n            delta = self.check_z(data, target, actual)\n            self.confirmed = (ident, actual)\n            gcmd.respond_info("Alliance PLR: Z=%.4f confirmed; native file Z=%.4f correction=%.4f. Use normal Recover Print." % (actual, target, delta))\n        except Exception as e:\n            raise gcmd.error(str(e))\n\n    def pause(self, gcmd):\n        was = self.pause_obj.is_paused\n        was_printing = self.pl.print_stats.state == "printing"\n        result = self.old_PAUSE(gcmd)\n        if was_printing and not was and self.pause_obj.is_paused:\n            try:\n                self.th.wait_moves()  # record AFTER native park has finished\n                self.capture(self.pl.rom.read_datas(), "parked")\n            except Exception:\n                logging.exception("ALLIANCE PLR Z: pause snapshot unavailable")\n        return result\n\n    def resume(self, gcmd):\n        was = self.pause_obj.is_paused\n        if not was:\n            return self.old_RESUME(gcmd)\n        self.confirmed = None\n        # A parked checkpoint is no longer physically current once we resume.\n        try:\n            if self.snapshot and self.snapshot.get("mode") == "parked":\n                s = dict(self.snapshot)\n                s["mode"] = "previous_park"\n                self.persist(s)\n        except Exception:\n            logging.exception("ALLIANCE PLR Z: checkpoint update failed")\n        result = self.old_RESUME(gcmd)\n        if not self.pause_obj.is_paused:\n            try:\n                if self.pl.rom.checking_available():\n                    self.capture(self.pl.rom.read_datas(), "resumed")\n            except Exception:\n                logging.exception("ALLIANCE PLR Z: resumed checkpoint unavailable")\n        return result\n\n    def preflight(self):\n        data, ident, target = self.read_record()\n        if self.confirmed is not None and self.confirmed[0] == ident:\n            actual = self.confirmed[1]\n            source = "manual_verified"\n        else:\n            snap = self.matching_snapshot(ident)\n            if not snap or snap.get("mode") not in AUTO_MODES:\n                raise ValueError("No usable matching recovery Z record; automatic recovery unavailable")\n            # Use the retained mechanical Z reference on the user\'s explicit\n            # native Recover Print request. This is not an absolute measurement\n            # after a power outage; never use a stale park or interrupted motion.\n            actual = number(snap["machine_z"])\n            source = snap["mode"]\n        delta = self.check_z(data, target, actual)\n        return ident, target, actual, delta, source\n\n    def start_file(self, gcmd):\n        if gcmd.get_int("ISCONTINUEPRINT", 0):\n            try:\n                ident, _, _, _, _ = self.preflight()\n                filename = gcmd.get("FILENAME")\n                if not (filename == ident[0] or ident[0].endswith("/" + filename.lstrip("/"))):\n                    raise ValueError("Requested recovery file does not match saved checkpoint")\n            except Exception as e:\n                raise gcmd.error(str(e))\n        return self.old_SDCARD_PRINT_FILE(gcmd)\n\n    def restore(self, gm):\n        vsd = self.pl.virtual_sdcard\n        if not vsd.is_continue_print or vsd.do_resume_status:\n            return self.native_restore(gm)\n        try:\n            ident, target, actual, delta, source = self.preflight()\n            if vsd.current_file.name != ident[0]:\n                raise ValueError("Native continuation filename does not match saved checkpoint")\n        except Exception as e:\n            self.gcode.respond_info("Alliance PLR stopped before restore: " + str(e))\n            raise self.printer.command_error(str(e))\n        # A second outage during recovery must not reuse the pre-motion Z.\n        # The next completed native print checkpoint will replace this marker.\n        self.persist({"identity": ident, "machine_z": actual, "mode": "recovery_started"})\n        self.confirmed = None\n        self.in_recovery = True\n        old_little = self.pl.little_z_offset\n        calls = [0]\n        def apply(info, xyze):\n            if identity(info) != ident or abs(number(xyze["Z"]) - target) > .00001:\n                raise ValueError("Native recovery checkpoint changed")\n            info["variable_z_safe_pause"] = delta\n            logging.info("ALLIANCE PLR Z V2: source=%s retained_machine_z=%.4f target=%.4f correction=%.4f", source, actual, target, delta)\n            result = self.fixed_move(info, xyze)\n            calls[0] += 1\n            return result\n        self.pl.little_z_offset = 0.0\n        gm.cmd_CX_RESTORE_GCODE_STATE = apply\n        try:\n            result = self.fixed_restore(gm)\n            if calls[0] != 1:\n                raise ValueError("Native Z restore did not run")\n            self.last = "Native recovery Z corrected"\n            logging.info("ALLIANCE PLR Z: completed native restore without relabelling final Z")\n            return result\n        finally:\n            self.pl.little_z_offset = old_little\n            gm.cmd_CX_RESTORE_GCODE_STATE = self.original_move\n            self.in_recovery = False\n\ndef attach(pl):\n    r = Recovery(pl)\n    pl.printer.add_object("alliance_plr", r)\n    return pl\n'

V1_ADDON_SHA = "3e26fa7b514162ba2ab14849704476bf2fef3880219f455116dacd2d29d7a8e5"

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def query(objects):
    with urlopen("http://127.0.0.1:7125/printer/objects/query?" + objects, timeout=5) as r:
        return json.load(r)["result"]["status"]

def idle():
    s = query("webhooks&print_stats&virtual_sdcard&pause_resume&idle_timeout")
    need(s["webhooks"]["state"] == "ready" and
         s["print_stats"]["state"] in ("standby", "complete", "cancelled", "error") and
         not s["virtual_sdcard"]["is_active"] and
         not s["pause_resume"]["is_paused"] and
         s["idle_timeout"]["state"] in ("Idle", "Ready"), "Wait until printer is idle.")

def atomic(path, raw, mode=0o644):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        if path.exists():
            st = path.stat()
            os.chown(tmp, st.st_uid, st.st_gid)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def mounted():
    target = os.path.realpath(str(ACTIVE))
    return any(line.split()[1] == target for line in Path("/proc/mounts").read_text().splitlines())

def own_mount():
    return LOADER.is_file() and mounted() and os.path.samefile(ACTIVE, LOADER)

def target():
    t = os.path.realpath(str(ACTIVE))
    need(t in ("/usr/share/klipper/klippy/extras/creality_power_less.pyc",
               "/usr/deplibs/apps/usr/share/klipper/klippy/extras/creality_power_less.pyc"),
         "Unexpected native PLR bind target: " + t)
    return t

def hook():
    t = target()
    return (MARKER + "\n"
            "if [ -r /usr/data/Alliance-PLR-Z/creality_power_less.pyc ] && "
            "[ -r /usr/data/Alliance-PLR-Z/alliance_plr.py ]; then\n"
            "    if ! grep -Fq ' " + t + " ' /proc/mounts; then\n"
            "        mount --bind /usr/data/Alliance-PLR-Z/creality_power_less.pyc '" + t + "'\n"
            "    fi\n"
            "fi\n" + END + "\n")

def code_blob(raw):
    loader = """
import marshal as _alliance_marshal
with open('/usr/data/Alliance-PLR-Z/native-creality_power_less.pyc', 'rb') as _alliance_f:
    _alliance_f.read(16)
    exec(_alliance_marshal.load(_alliance_f), globals(), globals())
_alliance_native_load = load_config
def load_config(config):
    _pl = _alliance_native_load(config)
    _ns = {'__name__': 'alliance_plr'}
    with open('/usr/data/Alliance-PLR-Z/alliance_plr.py', 'r') as _f:
        exec(compile(_f.read(), _f.name, 'exec'), _ns, _ns)
    return _ns['attach'](_pl)
"""
    return raw[:16] + marshal.dumps(compile(loader, str(ACTIVE), "exec"))

def upgrade():
    # V1's loader reads the addon by filename; the existing native mount and
    # persistent boot hook need no changes for an in-place source upgrade.
    need(NATIVE.is_file() and sha(NATIVE) == HASHES[ACTIVE.name],
         "Native PLR backup fingerprint mismatch.")
    need(LOADER.is_file(), "Missing Alliance PLR loader.")
    raw = NATIVE.read_bytes()
    loader = LOADER.read_bytes()
    expected = code_blob(raw)
    need(loader[:16] == expected[:16] and
         marshal.loads(loader[16:]) == marshal.loads(expected[16:]),
         "Existing PLR loader differs.")
    need(hook().encode() in PATCH.read_bytes(), "Existing PLR boot hook differs.")
    need(not mounted() or own_mount(), "Unexpected PLR bind mount.")
    if not mounted():
        need(sha(ACTIVE) == HASHES[ACTIVE.name], "Native PLR file mismatch.")
    desired = SOURCE.encode()
    wanted_hash = hashlib.sha256(desired).hexdigest()
    need(ADDON.is_file() and sha(ADDON) in (V1_ADDON_SHA, wanted_hash),
         "Existing PLR source is not the reviewed V1 or V2.")
    for name, expected_hash in HASHES.items():
        if name != ACTIVE.name:
            need(sha(EXTRAS / name) == expected_hash, "Unreviewed firmware file: " + name)
    old = ADDON.read_bytes()
    compile(SOURCE, str(ADDON), "exec")
    if hashlib.sha256(old).hexdigest() == V1_ADDON_SHA:
        backup = ROOT / "alliance_plr.py.before-auto-v2"
        if not backup.exists():
            atomic(backup, old)
        else:
            need(sha(backup) == V1_ADDON_SHA, "V1 source backup differs.")
    was_mounted = mounted()
    try:
        if old != desired:
            atomic(ADDON, desired)
        if not was_mounted:
            subprocess.check_call(["mount", "--bind", str(LOADER), target()])
            need(own_mount(), "PLR bind mount not active.")
    except Exception:
        if not was_mounted and own_mount():
            subprocess.call(["umount", target()])
        atomic(ADDON, old)
        raise
    print("PASS: Alliance PLR automatic V2 ready; existing native loader retained.")
    print("Restart Klipper while idle. Recover Print needs no console command.")

def install():
    idle()
    need(sys.version_info[:2] == (3, 8), "Run with the printer's Python 3.8.")
    if PATCH.is_file() and MARKER.encode() in PATCH.read_bytes():
        return upgrade()
    need(not mounted(), "Native PLR file is already bind-mounted; check status or restore first.")
    for name, expected in HASHES.items():
        need(sha(EXTRAS / name) == expected, "Unreviewed firmware file: " + name)
    need(PATCH.is_file(), "Existing persistent /usr/data/patch.sh required.")
    old = PATCH.read_bytes()
    need(MARKER.encode() not in old and END.encode() not in old, "PLR hook is already installed.")
    need(old.startswith(b"#!") and b"\n" in old, "Unexpected patch.sh format.")
    original = ACTIVE.read_bytes()
    need(sha(ACTIVE) == HASHES[ACTIVE.name], "Native PLR file mismatch.")
    compile(SOURCE, str(ADDON), "exec")
    ROOT.mkdir(mode=0o755, exist_ok=True)
    os.chmod(ROOT, 0o755)
    state = ROOT / "state"
    state.mkdir(mode=0o700, exist_ok=True)
    user = pwd.getpwnam("creality")
    os.chown(state, user.pw_uid, user.pw_gid)
    os.chmod(state, 0o700)
    if NATIVE.exists():
        need(sha(NATIVE) == HASHES[ACTIVE.name], "Existing native backup differs.")
    else:
        atomic(NATIVE, original)
    backup = ROOT / "patch.sh.before-plr"
    if not backup.exists():
        atomic(backup, old, 0o600)
    atomic(ADDON, SOURCE.encode())
    atomic(LOADER, code_blob(original))
    head, tail = old.split(b"\n", 1)
    new = head + b"\n" + hook().encode() + tail
    mode = PATCH.stat().st_mode & 0o777
    try:
        atomic(PATCH, new, mode)
        subprocess.check_call(["/bin/sh", "-n", str(PATCH)])
        subprocess.check_call(["mount", "--bind", str(LOADER), target()])
        need(own_mount(), "PLR bind mount not active.")
    except Exception:
        if own_mount():
            subprocess.call(["umount", target()])
        atomic(PATCH, old, mode)
        raise
    print("PASS: Alliance PLR automatic V2 installed. Native CFS-C and Guppy untouched.")
    print("Restart Klipper while idle to activate. No motion was performed.")

def restore():
    idle()
    old = PATCH.read_bytes()
    a = old.find(MARKER.encode())
    b = old.find((END + "\n").encode())
    need(a >= 0 and b > a, "PLR hook not found.")
    need(not mounted() or own_mount(), "Unexpected bind mount; no change made.")
    need(NATIVE.is_file() and sha(NATIVE) == HASHES[ACTIVE.name], "Native backup not verified.")
    new = old[:a] + old[b + len(END) + 1:]
    mode = PATCH.stat().st_mode & 0o777
    atomic(PATCH, new, mode)
    try:
        subprocess.check_call(["/bin/sh", "-n", str(PATCH)])
        if own_mount():
            subprocess.check_call(["umount", target()])
        need(sha(ACTIVE) == HASHES[ACTIVE.name], "Native PLR file not restored.")
    except Exception:
        atomic(PATCH, old, mode)
        raise
    print("PASS: native power recovery restored. Restart Klipper while idle.")

def status():
    print("Native firmware backup:", NATIVE.is_file() and sha(NATIVE) == HASHES[ACTIVE.name])
    print("Persistent hook:", PATCH.exists() and MARKER in PATCH.read_text())
    print("Alliance bind mounted:", own_mount())
    try:
        print("Runtime:", json.dumps(query("alliance_plr").get("alliance_plr", {})))
    except Exception as e:
        print("Runtime unavailable:", e)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("install", "status", "restore"))
    args = p.parse_args()
    try:
        if args.action != "status":
            need(os.geteuid() == 0, "Run as root.")
        globals()[args.action]()
    except Exception as e:
        print("STOP:", e, file=sys.stderr)
        sys.exit(1)
