"""Live tip profiles for the verified native K1 Max CFS-C driver.
No native motion code, calibration, or handoff guard changed.
Python 3.8 compatible. All commands run through Klipper's G-code dispatcher.
"""
import copy
import hashlib
import json
import logging
import math
import os
import re
import stat
import tempfile
import time

FINGERPRINT = "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5"
VERSION = "1.0.0.2"
# Conservative editor limits cover the supplied profiles without expanding
# any individual distance, speed, dwell, or temperature range.
LIMITS = ((-20, 20), (60, 15000), (0, 25), (-50, 0))
MAX_STEPS = 16
MAX_FILE = 65536
LAB_VERSION = 3
DEFAULT_PURGE = 60
PURGE_SPEED = 120  # mm/min, test only


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_pairs(pairs):
    d = {}
    for k, v in pairs:
        require(k not in d, "Duplicate profile: " + k)
        d[k] = v
    return d


def validate_steps(v, allow_empty=False):
    require(isinstance(v, list) and len(v) % 4 == 0 and len(v) <= MAX_STEPS*4,
            "Profile must have complete four-value rows (maximum 16)")
    if not v:
        require(allow_empty, "An edited profile cannot be empty")
        return
    for i, n in enumerate(v):
        lo, hi = LIMITS[i % 4]
        require(type(n) in (int, float) and math.isfinite(n) and lo <= n <= hi,
                "Step %d: value %d must be %g to %g" % (i//4+1, i%4+1, lo, hi))
    require(sum(abs(n) for n in v[::4]) <= 200, "Total travel exceeds 200 mm")
    require(sum(v[2::4]) <= 60, "Total dwell exceeds 60 seconds")
    require(sum(v[::4]) < 0, "A tip profile must have net retraction")


def validate(data):
    require(isinstance(data, dict) and data.get("version") == VERSION,
            "Unsupported tip JSON version")
    require(1 < len(data) <= 128, "Invalid material count")
    for k, v in data.items():
        if k == "version":
            continue
        require(isinstance(k, str) and 0 < len(k) <= 96 and
                all(ord(c) >= 32 and ord(c) != 127 for c in k), "Invalid material name")
        validate_steps(v, allow_empty=True)
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def revision(data):
    # Normalise numeric representation so 1 and 1.0 are the same settings.
    normalized = {k: [float(n) for n in v] if isinstance(v, list) else v
                  for k, v in data.items()}
    return sha(json.dumps(normalized, sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode("utf-8"))


def read_disk(path):
    require(os.path.isfile(path) and not os.path.islink(path),
            "Tip file missing or not a regular file")
    with open(path, "rb") as f:
        raw = f.read(MAX_FILE+1)
    require(len(raw) <= MAX_FILE, "Tip JSON too large")
    return raw, validate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs))


def formatted(data):
    entries = []
    for k, v in data.items():
        key = "  " + json.dumps(k, ensure_ascii=False) + ": "
        if isinstance(v, list) and v:
            rows = ["    " + ", ".join(json.dumps(x, allow_nan=False) for x in v[i:i+4])
                    for i in range(0, len(v), 4)]
            entries.append(key + "[\n" + ",\n".join(rows) + "\n  ]")
        else:
            entries.append(key + json.dumps(v, ensure_ascii=False))
    return ("{\n" + ",\n".join(entries) + "\n}\n").encode("utf-8")


def atomic_replace(path, content, original_stat):
    parent = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(prefix=".tip-lab-", dir=parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            f.flush()
            # Preserve owner/group if permitted. Fail before replacement if not.
            st = os.fstat(f.fileno())
            if (st.st_uid, st.st_gid) != (original_stat.st_uid, original_stat.st_gid):
                os.fchown(f.fileno(), original_stat.st_uid, original_stat.st_gid)
            os.fchmod(f.fileno(), stat.S_IMODE(original_stat.st_mode))
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class TipLab:
    def __init__(self, cal, fingerprint, backup_dir):
        require(fingerprint in (FINGERPRINT, "0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e", "e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200"), "Unsupported native fingerprint")
        self.cal = cal
        self.c = cal.c
        self.gcode = cal.gcode
        self.path = os.path.join(self.c.base_dir, "config", "form_tip.json")
        raw, disk = read_disk(self.path)
        actual = validate(self.c.form_tip_retrude_data)
        require(revision(disk) == revision(actual),
                "Native tip cache and file differ; restart once before installation")
        self.disk_sha = sha(raw)
        self.previous = None
        self.backup_dir = backup_dir
        self.last_backup = ""
        self.running = False
        self.message = "Ready. Edit only between filament operations."
        self.test = {}
        self.phase = "Idle"
        self.change = {}
        self.cal.printer.add_object("cfs_tip_lab", self)
        for name, fn in (("CFS_TIP_APPLY", self.apply), ("CFS_TIP_SAVE", self.save),
                         ("CFS_TIP_RELOAD", self.reload), ("CFS_TIP_UNDO", self.undo),
                         ("CFS_TIP_TEST", self.run_test),
                         ("CFS_TIP_SAVE_TESTED", self.save_tested),
                         ("CFS_TIP_COOL", self.cool),
                         ("CFS_TIP_SET_MATERIAL", self.set_material),
                         ("CFS_PAUSED_CHANGE", self.paused_change)):
            self.gcode.register_command(name, fn, desc="CFS-C Tip Forming Lab")
        logging.info("CFS_TIP_LAB v3 active: %s (%d profiles)", self.path, len(actual)-1)

    def _state(self):
        require(not self.running and not self.cal.running, "CFS operation already running")
        return self.cal._check_idle(first=True)

    def _unloaded(self):
        state = self._state()
        require(self.cal._physical() == (0, 0), "Unload filament before editing or testing")
        for addr in range(1, 5):
            unit = state.get("T%d" % addr, {})
            if str(unit.get("state")).lower() in ("connect", "idle", "ready"):
                require(self.c.box_action.get_filament_sensor_state(addr, "FIVE_WAY") == 0,
                        "Five-way filament detected in box %d; unload first" % addr)
        return self._state()

    def _rev(self, g):
        require(g.get("REV", "").lower() == revision(self.c.form_tip_retrude_data),
                "Profile changed; refresh before applying")

    def _name(self, g):
        raw = g.get("PROFILE_HEX", "")
        require(len(raw) <= 384 and re.fullmatch(r"[0-9a-fA-F]+", raw), "Invalid profile key")
        name = bytes.fromhex(raw).decode("utf-8")
        require(name != "version" and name in self.c.form_tip_retrude_data, "Unknown material")
        return name

    def _replace(self, data):
        validate(data)
        old = copy.deepcopy(self.c.form_tip_retrude_data)
        self.c.form_tip_retrude_data = copy.deepcopy(data)
        self.previous = old

    def _action(self, g, fn, cool_after=False):
        try:
            self._unloaded()
            try:
                self._rev(g)
                fn()
            finally:
                if cool_after:
                    self._cool_nozzle()
            if cool_after:
                self.message += " Nozzle target OFF."
            g.respond_info("CFS_TIP_LAB: " + self.message)
            logging.info("CFS_TIP_LAB: %s", self.message)
        except Exception as e:
            self.message = str(e)
            logging.warning("CFS_TIP_LAB rejected: %s", e)
            raise g.error(str(e))

    def apply(self, g):
        def action():
            name = self._name(g)
            raw = g.get("STEPS", "")
            require(len(raw) <= 1024 and re.fullmatch(r"[0-9.,+\-eE]+", raw), "Invalid numeric steps")
            steps = [float(s) for s in raw.split(",")]
            validate_steps(steps)
            data = copy.deepcopy(self.c.form_tip_retrude_data)
            data[name] = steps
            self._replace(data)
            self.message = "Applied live: %s. Save to persist." % name
        self._action(g, action)

    def _heater_status(self):
        return self.cal.printer.lookup_object("extruder").get_status(
            self.cal.reactor.monotonic())

    def _cool_nozzle(self):
        # Only called by an idle, serialized Lab command or its own test.
        # No bed change, no axis motion, and no thermal protection override.
        self.gcode.run_script_from_command("M104 S0")
        require(float(self._heater_status()["target"]) == 0,
                "Nozzle cooldown not confirmed; check heater target now")

    def cool(self, g):
        try:
            self._state()  # Cooling must not interrupt a print or calibration.
            self._cool_nozzle()
            self.message = "Nozzle target OFF."
            g.respond_info(self.message)
        except Exception as e:
            self.message = str(e)
            raise g.error(str(e))

    def _persist(self, selected=None):
        raw, disk = read_disk(self.path)
        require(sha(raw) == self.disk_sha, "Disk file changed externally; reload first")
        active = validate(self.c.form_tip_retrude_data)
        if selected is None:
            data = active
        else:
            data = copy.deepcopy(disk)
            data[selected] = copy.deepcopy(active[selected])
        if revision(data) == revision(disk):
            self.message = "Already saved; no changes."
            return
        st = os.stat(self.path)
        os.makedirs(self.backup_dir, mode=0o700, exist_ok=True)
        require(not os.path.islink(self.backup_dir), "Unsafe backup directory")
        backup = os.path.join(self.backup_dir, "form_tip.before-%d.json" % time.time_ns())
        fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        new = formatted(data)
        validate(json.loads(new.decode("utf-8"), object_pairs_hook=unique_pairs))
        require(sha(read_disk(self.path)[0]) == self.disk_sha, "Disk file changed; not saved")
        atomic_replace(self.path, new, st)
        self.disk_sha = sha(new)
        self.last_backup = backup
        self.message = ("Saved tested profile: " + selected + "." if selected else
                        "Saved all active profiles; previous JSON backed up.")

    def save(self, g):
        self._action(g, lambda: self._persist(), cool_after=True)

    def save_tested(self, g):
        def action():
            name = self._name(g)
            require(self.phase == "Complete" and self.test.get("profile") == name
                    and self.test.get("revision") == revision(self.c.form_tip_retrude_data),
                    "Test result is stale; test the active profile first")
            self._persist(name)
        self._action(g, action, cool_after=True)

    def _purge(self, mm, temp):
        # This is an extrusion-only test, not a change to post-switch feed.
        # Operator confirms a clear discharge area before entering the test.
        self.gcode.run_script_from_command("SAVE_GCODE_STATE NAME=CFSC_TIP_LAB_PURGE")
        try:
            self.gcode.run_script_from_command("M83")
            self.gcode.run_script_from_command("M220 S100")
            self.gcode.run_script_from_command("M221 S100")
            remaining = mm
            while remaining:
                self.cal._check_idle()
                require(self.cal._physical() == (1, 1), "Purge stopped: a filament sensor cleared")
                heat = self._heater_status()
                require(float(heat["target"]) >= temp - 1 and float(heat["temperature"]) >= temp - 5
                        and heat.get("can_extrude") is True,
                        "Purge stopped: nozzle not hot enough")
                chunk = min(remaining, 10)
                self.gcode.run_script_from_command("G1 E%g F%d" % (chunk, PURGE_SPEED))
                self.gcode.run_script_from_command("M400")
                remaining -= chunk
                self.test["purged_mm"] = mm - remaining
        finally:
            self.gcode.run_script_from_command("RESTORE_GCODE_STATE NAME=CFSC_TIP_LAB_PURGE")

    def reload(self, g):
        def action():
            raw, disk = read_disk(self.path)
            # Use the confirmed native loader, but validate and compare before
            # assigning anything to the cache.
            native = validate(self.c._load_tip_data(self.c.base_dir))
            require(revision(native) == revision(disk)
                    and sha(read_disk(self.path)[0]) == sha(raw), "Disk file changed during reload")
            self._replace(native)
            self.disk_sha = sha(raw)
            self.message = "Reloaded saved JSON live; no restart."
        self._action(g, action)

    def undo(self, g):
        def action():
            require(self.previous is not None, "No previous live profile available")
            self._replace(self.previous)
            self.message = "Previous live profiles restored; save to persist."
        self._action(g, action)

    def _catalog(self):
        # Only native material IDs with an existing named tip profile.
        # Do not invent an ID or bypass native RFID handling.
        matches = {}
        for mid, item in self.c.material_data.items():
            if not isinstance(mid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", mid):
                continue
            if not isinstance(item, dict):
                continue
            name = item.get("material_name")
            if not isinstance(name, str) or name not in self.c.form_tip_retrude_data:
                continue
            matches.setdefault(name, []).append(mid)
        return {name: ids[0] for name, ids in matches.items() if len(ids) == 1}

    def _slot_materials(self, state):
        out = {}
        for slot in self.cal._available(state):
            addr, num = int(slot[1]), slot[2]
            try:
                mid = self.c.box_state.get_tn_value(addr, "material_id", num)
                vendor = self.c.box_state.get_tn_value(addr, "vender", num)
                name = self.c.material_data.get(mid, {}).get("material_name", "")
                out[slot] = {"profile": name, "material_id": str(mid),
                             "rfid": not isinstance(vendor, str) or len(vendor) > 10}
            except Exception:
                continue
        return out

    def set_material(self, g):
        def action():
            name = self._name(g)
            slot = g.get("SLOT", "").upper()
            state = self._unloaded()
            require(slot in self.cal._available(state), "Select a connected occupied slot")
            addr, num = int(slot[1]), slot[2]
            mid = self._catalog().get(name)
            require(mid is not None, "No unique native material ID for this profile")
            actual = self.c.box_state.get_tn_value(addr, "material_id", num)
            if actual == mid:
                self.message = "%s already assigned %s." % (slot, name)
                return
            vendor = self.c.box_state.get_tn_value(addr, "vender", num)
            require(isinstance(vendor, str) and len(vendor) <= 10,
                    "Native RFID-protected or unknown vendor; change material using the stock workflow")
            # Verified in native box_control.pyc: PART=material_id, DATA is raw
            # material ID; the native command also resets remain_len to 100.
            self.gcode.run_script_from_command(
                "BOX_MODIFY_TN_DATA ADDR=%d NUM=%s PART=material_id DATA=%s" % (addr, num, mid))
            require(self.c.box_state.get_tn_value(addr, "material_id", num) == mid,
                    "Native material change not confirmed; inspect slot")
            self.gcode.run_script_from_command("BOX_UPDATE_SAME_MATERIAL_LIST")
            self.test = {}
            self.phase = "Idle"
            self.message = "%s assigned %s; native remaining estimate reset." % (slot, name)
        self._action(g, action)

    def _pause_context(self):
        now = self.cal.reactor.monotonic()
        printer = self.cal.printer
        printdata = printer.lookup_object("print_stats").get_status(now)
        sd = printer.lookup_object("virtual_sdcard").get_status(now)
        require(printdata.get("state") == "paused" and
                printer.lookup_object("pause_resume").get_status(now).get("is_paused") is True and
                sd.get("is_active") is False,
                "Pause the print and wait for motion to stop")
        require(not self.cal.running, "Calibration running")
        state = self.c.get_status(now)
        good = ("connect", "idle", "ready")
        require(state.get("enable") == 1 and str(state.get("state")).lower() in good and
                str(state.get("cutter_state")).lower() in good and
                state.get("is_preloading") in (False, 0) and
                isinstance(state.get("preloading_nums"), dict) and
                all(v in (0, "0", False) for v in state["preloading_nums"].values()),
                "Native CFS-C busy or disconnected")
        slot = getattr(self.c, "last_start_tnn", None)
        require(isinstance(slot, str) and re.fullmatch(r"T[1-4][A-D]", slot),
                "Native active print slot unknown")
        require(str(state.get(slot[:2], {}).get("state")).lower() in good,
                "Active print box unavailable")
        job = printdata.get("filename")
        require(isinstance(job, str) and bool(job), "Paused job unknown")
        position = sd.get("file_position")
        require(isinstance(position, int) and position >= 0, "Paused file position unavailable")
        return state, slot, (job, position)

    def _paused_status(self):
        try:
            state, slot, job = self._pause_context()
            same_job = self.change.get("slot") == slot and self.change.get("job") == job
            finish = getattr(self.c, "last_finish_tnn", None)
            return {"slot": slot, "unload": not self.running and finish == slot,
                    "load": not self.running and same_job and self.change.get("phase") == "Unloaded"
                    and finish is None,
                    "phase": self.change.get("phase", "") if same_job else ""}
        except Exception:
            return {}

    def paused_change(self, g):
        # Native methods support paused print bookkeeping. Only replace the
        # current print slot, without rewriting slicer tool mappings or resuming.
        try:
            require(not self.running and not self.cal.running, "CFS operation already running")
            state, slot, job = self._pause_context()
            require(g.get("CONFIRM", "") == "1", "Confirm the nozzle is parked and clear")
            action = g.get("ACTION", "").upper()
            require(action in ("UNLOAD", "LOAD"), "Invalid paused filament action")
            addr, num = int(slot[1]), slot[2]
            expected = g.get("SLOT", "").upper()
            require(expected == slot, "Paused print slot changed; select current slot")
            mid = self.c.box_state.get_tn_value(addr, "material_id", num)
            material = self.c.material_data.get(mid, {})
            temp = float(material.get("nozzle_temp", 0))
            require(math.isfinite(temp) and 180 <= temp <= 260, "Native material temperature unavailable")
            if action == "UNLOAD":
                require(getattr(self.c, "last_finish_tnn", None) == slot and self.cal._physical() == (1, 1),
                        "Native tool change or filament path not confirmed")
            else:
                require(self.change.get("slot") == slot and self.change.get("job") == job and
                        self.change.get("phase") == "Unloaded" and self.change.get("material_id") == mid
                        and getattr(self.c, "last_finish_tnn", None) is None,
                        "Unload the active print slot first; keep its original material type")
                require(slot in self.cal._available(state) and self.cal._physical() == (0, 0),
                        "Insert replacement spool and confirm both sensors clear")
                require(self.c.box_action.get_filament_sensor_state(addr, "FIVE_WAY") == 0,
                        "Five-way occupied; inspect before loading")
            target = float(self._heater_status()["target"])
            require(math.isfinite(target) and 0 <= target <= 300, "Invalid previous heater target")
            self.running = True
            self.change = {"slot": slot, "job": job, "material_id": mid, "phase": action.title()+"ing"}
            try:
                self.gcode.run_script_from_command("M400")
                self.gcode.run_script_from_command("SAVE_GCODE_STATE NAME=CFSC_PAUSED_CHANGE")
                try:
                    self.gcode.run_script_from_command("M109 S%g" % temp)
                    _, current, current_job = self._pause_context()
                    require((current, current_job) == (slot, job), "Paused job changed")
                    require(self.cal._physical() == ((1, 1) if action == "UNLOAD" else (0, 0)),
                            "Filament path changed during heating")
                    self.gcode.run_script_from_command("BOX_RETRUDE_MATERIAL" if action == "UNLOAD"
                                                       else "BOX_EXTRUDE_MATERIAL TNN=" + slot)
                    self.gcode.run_script_from_command("M400")
                    _, current, current_job = self._pause_context()
                    require((current, current_job) == (slot, job), "Paused job changed")
                    require(self.cal._physical() == ((0, 0) if action == "UNLOAD" else (1, 1)),
                            "Native filament change not confirmed by both sensors")
                    if action == "UNLOAD":
                        require(getattr(self.c, "last_finish_tnn", None) is None and
                                self.c.box_action.get_filament_sensor_state(addr, "FIVE_WAY") == 0,
                                "Native unload not confirmed")
                    else:
                        require(getattr(self.c, "last_finish_tnn", None) == slot, "Native loaded slot not confirmed")
                finally:
                    try:
                        self.gcode.run_script_from_command("RESTORE_GCODE_STATE NAME=CFSC_PAUSED_CHANGE")
                    finally:
                        self.gcode.run_script_from_command("M104 S%g" % target)
                self.change["phase"] = "Unloaded" if action == "UNLOAD" else "Loaded"
                self.message = "%s %s; print still paused." % (slot, self.change["phase"].lower())
                g.respond_info(self.message)
            except Exception:
                self.change["phase"] = "Stopped"
                raise
            finally:
                self.running = False
        except Exception as e:
            self.message = str(e)
            raise g.error(str(e))

    def get_status(self, eventtime):
        data = self.c.form_tip_retrude_data
        try:
            state = self._state()
            ready = True
        except Exception:
            ready = False
            try:
                state = self.c.get_status(eventtime)
            except Exception:
                state = {}
        try:
            raw, disk = read_disk(self.path)
            dirty = revision(disk) != revision(data)
            external = sha(raw) != self.disk_sha
        except Exception:
            dirty, external = True, True
        return {"available": True, "lab_version": LAB_VERSION, "can_edit": ready, "running": self.running,
                "revision": revision(data), "profiles": copy.deepcopy(data),
                "materials": self._catalog(), "slots": self._slot_materials(state),
                "paused_change": self._paused_status(),
                "dirty": dirty, "external_change": external,
                "can_undo": self.previous is not None,
                "message": self.message, "phase": self.phase,
                "test": copy.deepcopy(self.test), "last_backup": self.last_backup}

    def run_test(self, g):
        # Native manual load/unload, with a bounded hotend-only test purge.
        # No native feed-distance or automatic tool-change behavior is modified.
        def action():
            name = self._name(g)
            validate_steps(self.c.form_tip_retrude_data[name])
            slot = g.get("SLOT", "").upper()
            state = self._unloaded()
            require(slot in self.cal._available(state), "Select a connected occupied slot")
            addr, num = int(slot[1]), slot[2]
            material_id = self.c.box_state.get_tn_value(addr, "material_id", num)
            material = self.c.material_data.get(material_id, {})
            require(material.get("material_name") == name, "Slot material does not match selected profile")
            temp = float(material["nozzle_temp"])
            require(math.isfinite(temp) and 180 <= temp <= 260,
                    "Native material temperature outside supported test range")
            mm = float(g.get("PURGE_MM", str(DEFAULT_PURGE)))
            require(math.isfinite(mm) and 20 <= mm <= 100 and mm == int(mm),
                    "Test purge must be a whole number from 20 to 100 mm")
            mm = int(mm)
            self.running = True
            self.phase = "Heating"
            self.test = {"slot": slot, "profile": name, "temperature": temp,
                         "load_mm": None, "unload_mm": None, "cutter": None, "head": None,
                         "revision": revision(self.c.form_tip_retrude_data),
                         "purge_mm": mm, "purged_mm": 0}
            try:
                self.gcode.run_script_from_command("M109 S%g" % temp)
                self.cal._check_idle()
                require(self.cal._physical() == (0, 0), "Sensors changed before load")
                self.phase = "Loading"
                start = float(self.c.box_action.get_measuring_wheel(addr))
                self.gcode.run_script_from_command("BOX_EXTRUDE_MATERIAL TNN=" + slot)
                end = float(self.c.box_action.get_measuring_wheel(addr))
                require(math.isfinite(start) and math.isfinite(end), "Invalid wheel reading")
                self.test["load_mm"] = round(abs(end-start), 2)
                cutter, head = self.cal._physical()
                self.test.update(cutter=cutter, head=head)
                require((cutter, head) == (1, 1), "Load did not confirm both sensors")
                self.cal._check_idle()
                self.phase = "Purging"
                self.gcode.run_script_from_command("M109 S%g" % temp)
                self._purge(mm, temp)
                self.cal._check_idle()
                require(self.cal._physical() == (1, 1), "Sensor state changed after purge")
                before_unload = float(self.c.box_action.get_measuring_wheel(addr))
                require(math.isfinite(before_unload), "Invalid post-purge wheel reading")
                self.phase = "Unloading"
                self.gcode.run_script_from_command("BOX_RETRUDE_MATERIAL")
                final = float(self.c.box_action.get_measuring_wheel(addr))
                require(math.isfinite(final), "Invalid return wheel reading")
                self.test["unload_mm"] = round(abs(final-before_unload), 2)
                cutter, head = self.cal._physical()
                self.test.update(cutter=cutter, head=head)
                require((cutter, head) == (0, 0), "Unload did not clear both sensors")
                require(self.c.box_action.get_filament_sensor_state(addr, "FIVE_WAY") == 0,
                        "Five-way remains occupied; inspect filament")
                self.phase = "Complete"
                self.message = "Test passed. Inspect tip, then Save Profile."
            except Exception:
                self.phase = "Stopped"
                raise
            finally:
                # Always cool after a test, even if the native motion failed.
                # If target readback fails, present failure rather than success.
                try:
                    self._cool_nozzle()
                except Exception:
                    self.phase = "Stopped"
                    logging.exception("Tip Lab cooldown NOT confirmed")
                    raise
                finally:
                    self.running = False
            self.message += " Nozzle target OFF."
        self._action(g, action)
