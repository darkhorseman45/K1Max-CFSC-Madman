"""Opt-in calibration for the verified K1 Max native box_control driver.

Normal native commands remain in charge of movement and cutter timing.
Only a separately validated stage-7 feeder payload is selected per slot.
"""
import dis
import hashlib
import json
import logging
import math
import os
import statistics
import time
import re
import shutil
import types

ROOT = "/usr/data/GuppyScreen-CFS-C-Calibrator"
PROFILE = os.path.join(ROOT, "profile.json")
BOX_CFG = "/usr/data/printer_data/config/box.cfg"
BEGIN = "# BEGIN GUPPY CFS-C CALIBRATION"
END = "# END GUPPY CFS-C CALIBRATION"
MAX_FEED = {"DXC": 6, "CREALITY": 4}
MIN_FEED = 1
TRIALS = 2
SLOTS = tuple("T%d%s" % (a, b) for a in range(1, 5) for b in "ABCD")


def finite(n):
    if isinstance(n, bool):
        raise ValueError("Expected measuring-wheel number")
    n = float(n)
    if not math.isfinite(n):
        raise ValueError("Invalid measuring wheel reading")
    return n


def feed_constant(fn):
    """Require the exact native function and separate the slot-B constant."""
    co = fn.__code__
    if co.co_name != "extrude_process" or co.co_argcount != 4:
        raise ValueError("Unsupported native extrude_process")
    ins = {x.offset: x for x in dis.get_instructions(fn)}
    if (ins.get(34) is None or ins[34].opname != "LOAD_CONST"
            or ins[34].argval != 7 or ins[36].opname != "COMPARE_OP"
            or ins[36].argval != "==" or ins[42].opname != "LOAD_CONST"
            or ins[44].opname != "INPLACE_ADD"):
        raise ValueError("Unsupported native stage-7 bytecode layout")
    val = ins[42].argval
    if not isinstance(val, bytes) or len(val) != 1 or not 1 <= val[0] <= 8:
        raise ValueError("Unsafe or unsupported original stage-7 distance")
    return val[0]


def function_for_feed(fn, distance):
    """Clone exact native function; never modify the shared slot-bit constant."""
    feed_constant(fn)
    if not 1 <= distance <= 8:
        raise ValueError("Stage-7 feed outside validated range")
    co = fn.__code__
    consts = co.co_consts + (bytes([distance]),)
    assert len(consts) <= 256
    bc = bytearray(co.co_code)
    assert bc[42] == 100
    bc[43] = len(consts) - 1
    return types.FunctionType(co.replace(co_code=bytes(bc), co_consts=consts),
                              fn.__globals__, fn.__name__, fn.__defaults__,
                              fn.__closure__)


def trial_summary(samples, candidate):
    """Require repeatable, physically verified complete cycles and wheel data."""
    if len(samples) != TRIALS:
        raise ValueError("Incomplete repeated trials")
    effective = []
    cutter_to_head = []
    pulses = []
    unload_paths = []
    for s in samples:
        if not s.get("loaded") or not s.get("unloaded"):
            raise ValueError("Both sensors did not confirm complete load and unload")
        if s.get("errors"):
            raise ValueError("Measurement error: " + str(s["errors"][0]))
        if s.get("start") is None or s.get("head") is None:
            raise ValueError("Head trigger wheel measurement unavailable")
        dist = abs(finite(s["head"]) - finite(s["start"]))
        if not 20 <= dist <= 3000:
            raise ValueError("Effective feed path is outside plausible range")
        effective.append(dist)
        if s.get("unload_start") is not None and s.get("unload_end") is not None:
            unload_dist = abs(finite(s["unload_end"]) - finite(s["unload_start"]))
            if not 20 <= unload_dist <= 3000:
                raise ValueError("Unload wheel travel outside plausible range")
            unload_paths.append(unload_dist)
        if s.get("cutter") is not None:
            tube = abs(finite(s["head"]) - finite(s["cutter"]))
            if 20 <= tube <= dist + 5:
                cutter_to_head.append(tube)
        for pulse in s["pulses"]:
            if not pulse["ok"]:
                raise ValueError("Native feeder pulse returned an error")
            moved = abs(finite(pulse["after"]) - finite(pulse["before"]))
            # This is a conservative repeatability/plausibility gate, not a
            # force or gear-grinding detector. No upward compensation.
            if moved < 0.35 or moved > candidate + max(2.0, candidate * 0.5):
                raise ValueError("Wheel travel did not match a plausible feeder pulse")
            pulses.append(moved)
    med = statistics.median(effective)
    if max(effective) - min(effective) > max(12.0, med * 0.05):
        raise ValueError("Effective path differed too much between trials")
    if unload_paths and len(unload_paths) == TRIALS and max(unload_paths) - min(unload_paths) > max(12, statistics.median(unload_paths)*.05):
        raise ValueError("Unload path wheel travel not repeatable")
    if pulses and max(pulses) - min(pulses) > max(2.0, candidate * .6):
        raise ValueError("Post-switch wheel travel was not repeatable")
    if len(cutter_to_head) == TRIALS and max(cutter_to_head) - min(cutter_to_head) > max(12, statistics.median(cutter_to_head)*.05):
        cutter_to_head = []
    return {"feed_mm": candidate, "path_mm": round(med, 1),
            "tube_estimate_mm": round(statistics.median(cutter_to_head), 1)
            if len(cutter_to_head) == TRIALS else None,
            "pulse_mm": round(statistics.median(pulses), 2) if pulses else None,
            "unload_mm": round(statistics.median(unload_paths),1) if len(unload_paths)==TRIALS else None,
            "feed_evidence": all(s.get("pulses") for s in samples),
            "trials": TRIALS}


def atomic_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = path + ".tmp"
    with open(temp, "w") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)

def config_text(original, record, probe):
    """Preserve unknown settings, write only the tested native probe length."""
    begin_count, end_count = original.count(BEGIN), original.count(END)
    if begin_count != end_count or begin_count > 1:
        raise ValueError("Invalid calibration metadata in box.cfg")
    stripped = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?",
                      "", original, flags=re.S).rstrip() + "\n"
    matches = list(re.finditer(r"(?m)^(\s*extrude_material_len_for_extruder\s*[:=]\s*)([0-9]+(?:\.[0-9]+)?)([^\n]*)$", stripped))
    if len(matches) != 1:
        raise ValueError("Expected one native extrude_material_len_for_extruder in box.cfg")
    if probe is not None:
        m = matches[0]
        stripped = stripped[:m.start(2)] + ("%g" % probe) + stripped[m.end(2):]
    lines = [BEGIN, "# Native sensor-driven paths; wheel distances include CFS internals.",
             "# Per-slot stage-7 values are applied by the Guppy calibration addon.",
             "# Extruder: " + record["extruder"],
             "# Verified native extruder probe length: %g mm" % record["probe_mm"]]
    for slot, r in sorted(record["slots"].items()):
        lines.append("# %s: measured path %.1f mm; cutter-to-head %s; unload %s; post-feed %d mm" %
                     (slot, r["path_mm"], ("%g mm" % r["tube_estimate_mm"])
                     if r["tube_estimate_mm"] is not None else "unavailable", ("%g mm" % r["unload_mm"]) if r.get("unload_mm") is not None else "unavailable", r["feed_mm"]))
    return stripped + "\n" + "\n".join(lines + [END]) + "\n"


def atomic_text(path, content):
    path = os.path.realpath(path)
    stat = os.stat(path)
    temp = path + ".guppy-cal-new"
    with open(temp, "w") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(temp, stat.st_mode & 0o777)
    os.chown(temp, stat.st_uid, stat.st_gid)
    os.replace(temp, path)


def save_config_profile(original, record, probe):
    updated = config_text(original, record, probe)
    with open(BOX_CFG) as f:
        if f.read() != original:
            raise ValueError("box.cfg changed during calibration; nothing applied")
    stamp = str(time.time_ns())
    backup = os.path.join(ROOT, "box.cfg.before-" + stamp)
    shutil.copy2(BOX_CFG, backup)
    try:
        atomic_text(BOX_CFG, updated)
        atomic_json(PROFILE, record)
    except Exception:
        atomic_text(BOX_CFG, original)
        raise



class Calibrator:
    def __init__(self, controller, original, factory_feed, state_ok, fingerprint):
        self.c = controller
        self.printer = controller.printer
        self.gcode = controller.gcode
        self.reactor = controller.reactor
        self.original = original
        self.factory_feed = factory_feed
        self.state_ok = state_ok
        self.fingerprint = fingerprint
        self.profile = {}
        self.extruder = ""
        self.functions = {}
        self.running = False
        self.active_slot = ""
        self.candidate = None
        self.sample = None
        self.phase = "Idle"
        self.message = "Ready to calibrate using native load/unload."
        self.results = {}
        self.done = 0
        self.total = 0
        self.last_wheel = None
        self.last_sensors = (None, None)
        self.original_probe = float(controller.boxcfg.extrude_material_len_for_extruder)
        self._load_profile()
        self.printer.add_object("cfs_calibration", self)
        self.gcode.register_command("CFS_CAL_RUN", self.cmd_run,
            desc="Calibrate measured CFS-C filament travel and per-slot post-switch feed")
        self.gcode.register_command("CFS_CAL_RESET", self.cmd_reset,
            desc="Disable the calibrated feed profile; restore original native byte")

    def _load_profile(self):
        try:
            with open(PROFILE) as f:
                p = json.load(f)
            if p.get("fingerprint") != self.fingerprint or p.get("extruder") not in MAX_FEED:
                return
            if abs(float(p.get("probe_mm", self.original_probe)) - self.original_probe) > .0001:
                logging.warning("CFS profile disabled: box.cfg probe does not match")
                return
            vals = p["slots"]
            if not isinstance(vals, dict) or not all(
                    k in SLOTS and isinstance(v.get("feed_mm"), int)
                    and MIN_FEED <= v["feed_mm"] <= max(self.factory_feed, min(MAX_FEED[p["extruder"]], self.factory_feed + 1))
                    for k, v in vals.items()):
                return
            self.original_probe = float(p.get("original_probe_mm", self.original_probe))
            self.profile = vals
            self.extruder = p["extruder"]
            self.results = dict(vals)
        except (OSError, ValueError, KeyError, TypeError):
            return

    def get_status(self, eventtime):
        return {"handoff_backend": "native-stage7-r1", "running": self.running, "phase": self.phase,
                "message": self.message, "selected_slot": self.active_slot,
                "candidate": self.candidate, "factory_feed": self.factory_feed,
                "extruder": self.extruder, "completed": self.done,
                "total": self.total, "results": dict(self.results),
                "probe_mm": float(self.c.boxcfg.extrude_material_len_for_extruder),
                "profile_active": bool(self.profile), "wheel": self.last_wheel,
                "cutter_sensor": self.last_sensors[0], "head_sensor": self.last_sensors[1]}

    def _phase(self, phase, message):
        self.phase, self.message = phase, message
        logging.info("CFS calibration: %s - %s", phase, message)

    def _wheel(self, action, addr):
        n = finite(action.get_measuring_wheel(addr))
        self.last_wheel = n
        return n

    def _physical(self):
        cutter = self.c.cut_action.get_filament_sensor_state()
        head = self.c.printer_action.get_filament_sensor_state()
        if cutter not in (0, 1) or head not in (False, True, 0, 1):
            raise ValueError("Physical sensor state unavailable")
        self.last_sensors = (int(cutter), int(head))
        return self.last_sensors

    def _check_idle(self, first=False):
        state = self.c.get_status(self.reactor.monotonic())
        print_state = self.printer.lookup_object("print_stats").get_status(self.reactor.monotonic()).get("state")
        sd = self.printer.lookup_object("virtual_sdcard").get_status(self.reactor.monotonic()).get("is_active")
        if print_state not in ("standby", "complete", "cancelled") or sd is not False:
            raise ValueError("Finish the print before calibrating")
        if first:
            idle = self.printer.lookup_object("idle_timeout").get_status(self.reactor.monotonic()).get("state")
            if str(idle).lower() not in ("idle", "ready"):
                raise ValueError("Printer must be idle")
        if (state.get("enable") != 1 or str(state.get("state")).lower() not in ("connect", "idle", "ready")
                or str(state.get("cutter_state")).lower() not in ("connect", "idle", "ready")
                or state.get("is_preloading") not in (False, 0)
                or not isinstance(state.get("preloading_nums"), dict)
                or any(v not in (0, "0", False) for v in state["preloading_nums"].values())):
            raise ValueError("CFS-C must be connected, enabled and not preloading")
        return state

    def _available(self, state):
        out = []
        for addr in range(1, 5):
            unit = state.get("T%d" % addr, {})
            mask = unit.get("material_sensor")
            if str(unit.get("state")).lower() not in ("connect", "idle", "ready") or not isinstance(mask, int):
                continue
            out += ["T%d%s" % (addr, char) for i, char in enumerate("ABCD") if mask & (1 << i)]
        return out

    def dispatch(self, action, addr, num, stage):
        """Pass unrelated native stages through unchanged."""
        slot = "T%d%s" % (addr, num)
        feed = None
        active = self.running and self.sample is not None and slot == self.active_slot
        if stage == 7:
            if active:
                feed = self.candidate
            elif not self.running and slot in self.profile:
                feed = self.profile[slot]["feed_mm"]
        if feed is None or feed == self.factory_feed:
            fn = self.original
        else:
            fn = self.functions.get(feed)
            if fn is None:
                fn = self.functions[feed] = function_for_feed(self.original, feed)
        if active and stage == 0 and self.sample["start"] is None:
            # One wheel sample before native motor start, not a motion command.
            try:
                self.sample["start"] = self._wheel(action, addr)
            except Exception as e:
                self.sample["errors"].append(str(e))
            self._phase("Measuring path", slot + " feeding toward the head")
        before = None
        if active and stage == 7:
            self._phase("Measuring feed", "%s: %d mm native feeder pulse" % (slot, self.candidate))
            try:
                before = self._wheel(action, addr)
            except Exception as e:
                self.sample["errors"].append(str(e))
        result = fn(action, addr, num, stage)
        if active and stage == 6 and result == self.state_ok:
            self.sample["probe_ready"] = True
        if active and stage == 5 and self.sample["start"] is not None and self.sample["head"] is None:
            # Sample a cutter edge only when the native cached sensor reports it;
            # poll only at native stage-5 checks; never issue extra motion.
            try:
                state = self.c.get_status(self.reactor.monotonic())
                if self.sample["cutter"] is None:
                    # Poll the actual cutter sensor just once per native stage-5
                    # check while waiting for the edge, not in a separate loop.
                    if not self.c.printer_action.get_filament_sensor_state():
                        cutter = self.c.cut_action.get_filament_sensor_state()
                        self.last_sensors = (int(cutter), 0)
                        if cutter == 1:
                            self.sample["cutter"] = self._wheel(action, addr)
            except Exception as e:
                self.sample["errors"].append(str(e))
        if active and stage == 5 and result == self.state_ok:
            _alliance_approach_speed_sample(self, action, addr)
        if active and stage == 7:
            try:
                after = self._wheel(action, addr)
                if before is not None:
                    self.sample["pulses"].append({"before": before, "after": after, "ok": result == self.state_ok})
            except Exception as e:
                self.sample["errors"].append(str(e))
        return result

    def record_wheel(self, addr, value):
        if self.running and self.sample is not None and self.sample.get("probe_ready") and self.phase in ("Head detected", "Measuring feed") and int(self.active_slot[1]) == addr:
            try:
                self.sample["probe_readings"].append(finite(value))
            except Exception:
                pass

    def record_head(self, value):
        """Sample the first native head-switch confirmation before G0 feed."""
        if (value and self.running and self.sample is not None and self.sample["start"] is not None
                and self.sample["head"] is None and self.phase == "Measuring path"):
            try:
                addr = int(self.active_slot[1])
                self.sample["head"] = self._wheel(self.c.box_action, addr)
                self.last_sensors = (self.last_sensors[0], 1)
                self._phase("Head detected", self.active_slot + ": measured native feed path")
                _alliance_approach_speed_report(self)
            except Exception as e:
                self.sample["errors"].append(str(e))

    def _cycle(self, slot, feed, temp):
        self._check_idle()
        if self._physical() != (0, 0):
            raise ValueError("Start each trial with both physical sensors clear")
        self.active_slot, self.candidate = slot, feed
        self.sample = {"start": None, "head": None, "cutter": None,
                       "pulses": [], "probe_ready": False, "probe_readings": [], "loaded": False, "unloaded": False, "errors": []}
        s = self.sample
        self._phase("Loading", "%s at %d mm post-switch feed" % (slot, feed))
        self.gcode.run_script_from_command("M109 S%d" % temp)
        self._check_idle()
        self.gcode.run_script_from_command("BOX_EXTRUDE_MATERIAL TNN=" + slot)
        if self._physical() != (1, 1):
            raise ValueError("Load did not confirm cutter and head sensor; inspect filament")
        s["loaded"] = True
        addr = int(slot[1])
        s["unload_start"] = self._wheel(self.c.box_action, addr)
        self._phase("Unloading", slot + " normal native unload")
        self.gcode.run_script_from_command("M109 S%d" % temp)
        self._check_idle()
        self.gcode.run_script_from_command("BOX_RETRUDE_MATERIAL")
        if self._physical() != (0, 0):
            raise ValueError("Unload did not clear both sensors; inspect filament")
        if self.c.box_action.get_filament_sensor_state(addr, "FIVE_WAY") != 0:
            raise ValueError("CFS five-way sensor remains occupied after unload")
        s["unload_end"] = self._wheel(self.c.box_action, addr)
        s["unloaded"] = True
        self.sample = None
        self.done += 1
        return s

    def cmd_run(self, gcmd):
        if self.running:
            raise gcmd.error("Calibration already running")
        mode = str(gcmd.get("EXTRUDER", "")).upper()
        requested = str(gcmd.get("SLOT", "ALL")).upper()
        temp = gcmd.get_int("TEMP", 220, minval=180, maxval=260)
        if mode not in MAX_FEED or (requested != "ALL" and requested not in SLOTS):
            raise gcmd.error("Select DXC or Creality and an occupied slot")
        self.running = True
        self.done = 0
        self.total = 0
        original_probe = float(self.c.boxcfg.extrude_material_len_for_extruder)
        heated = False
        applied = False
        prior = dict(self.profile)
        prior_mode = self.extruder
        try:
            state = self._check_idle(first=True)
            with open(BOX_CFG) as f:
                original_cfg = f.read()
            config_text(original_cfg, {"extruder": mode, "slots": {}, "probe_mm": original_probe}, None)
            if self._physical() != (0, 0):
                raise ValueError("Unload filament before calibration")
            slots = self._available(state)
            if requested != "ALL":
                if requested not in slots:
                    raise ValueError("Selected slot is not available")
                slots = [requested]
            if not slots:
                raise ValueError("No occupied CFS slots detected")
            if prior and prior_mode != mode and requested != "ALL":
                raise ValueError("Calibrate all occupied slots when changing extruder type")
            baseline = self.factory_feed
            self.total = len(slots) * TRIALS * 2
            self.results = {}
            calculated = dict(prior) if prior_mode == mode else {}
            reference = {}
            heated = True
            # Full reference cycles with unchanged installed configuration.
            for slot in slots:
                feed = baseline
                tests = [self._cycle(slot, feed, temp) for _ in range(TRIALS)]
                result = trial_summary(tests, feed)
                reference[slot] = (result, tests)
                calculated[slot] = result
                self.results[slot] = result
            # Candidate adjustment of the global native probe is supported only
            # if every occupied slot has repeatable wheel movement at the current
            # probe distance. All candidate cycles must pass before saving it.
            def probe_verified(tests, expected):
                return all(len(t["probe_readings"]) >= 2 and
                           abs(t["probe_readings"][1] - t["probe_readings"][0]) >= expected * .85
                           for t in tests)
            probe = original_probe
            if (requested == "ALL" and all(state.get("T%d" % i, {}).get("material_sensor") == 15 for i in range(1,5) if str(state.get("T%d" % i, {}).get("state")).lower() == "connect")
                    and 5 <= original_probe <= 20 and original_probe >= self.original_probe and
                    all(probe_verified(t, original_probe) for _, t in reference.values())):
                probe = original_probe - 1
            self.c.boxcfg.extrude_material_len_for_extruder = probe
            for slot in slots:
                ref, ref_tests = reference[slot]
                # Only change the post-switch byte if the native stage was observed.
                candidate = ref["feed_mm"]
                if ref["feed_evidence"]:
                    # Native post-switch probe reports a shortfall before its
                    # stage-7 compensation pulse. Only consider +1 if both
                    # trials show the same shortfall and the wheel tracked the
                    # original pulse; never increase to overcome slip/jamming.
                    shortfalls = [original_probe - abs(t["probe_readings"][1] - t["probe_readings"][0])
                                  for t in ref_tests if len(t["probe_readings"]) >= 2]
                    if (len(shortfalls) == TRIALS and all(x >= 1.0 for x in shortfalls)
                            and abs(ref["pulse_mm"] - candidate) <= 1.0
                            and candidate < MAX_FEED[mode] and probe == original_probe):
                        candidate += 1
                    elif (len(shortfalls) == TRIALS and all(x < 1.0 for x in shortfalls)
                            and candidate > MIN_FEED and (mode == "DXC" or candidate > 2)):
                        candidate -= 1
                if candidate == ref["feed_mm"] and probe == original_probe:
                    self.total -= TRIALS
                    continue
                tests = [self._cycle(slot, candidate, temp) for _ in range(TRIALS)]
                result = trial_summary(tests, candidate)
                if abs(result["path_mm"] - ref["path_mm"]) > max(12, ref["path_mm"] * .05):
                    raise ValueError("Candidate changed the measured path unexpectedly")
                if probe != original_probe and not probe_verified(tests, probe):
                    raise ValueError("New native probe length not confirmed by the wheel")
                if candidate > ref["feed_mm"] and (not result["feed_evidence"] or abs(result["pulse_mm"] - candidate) > 1.0):
                    raise ValueError("Additional post-feed not verified by measuring wheel")
                if candidate != ref["feed_mm"] and not result["feed_evidence"]:
                    # No evidence for the different feeder byte; preserve reference.
                    result["feed_mm"] = ref["feed_mm"]
                calculated[slot] = result
                self.results[slot] = result
            # The fitted profile stays within one mm of installed feed per test.
            record = {"version": 1, "fingerprint": self.fingerprint,
                      "extruder": mode, "slots": calculated, "probe_mm": probe,
                      "original_probe_mm": self.original_probe}
            save_config_profile(original_cfg, record, probe)
            self.profile = calculated
            self.extruder = mode
            applied = True
            self._phase("Complete", "Measured and saved per-slot feed settings.")
            gcmd.respond_info("CFS calibration complete; calibrated profile active")
        except Exception as e:
            self.profile = prior
            self.c.boxcfg.extrude_material_len_for_extruder = original_probe
            self.extruder = prior_mode
            self._phase("Stopped", str(e) + ". Previous profile retained.")
            logging.exception("CFS calibration stopped")
            gcmd.respond_info("CFS calibration stopped: " + str(e))
        finally:
            self.sample = None
            self.candidate = None
            self.active_slot = ""
            self.running = False
            try:
                if heated:
                    self.gcode.run_script_from_command("M104 S0")
            except Exception:
                logging.exception("Could not cool nozzle after calibration")
            if not applied:
                self.results = dict(prior)

    def cmd_reset(self, gcmd):
        if self.running:
            raise gcmd.error("Calibration is running")
        self._check_idle(first=True)
        if self._physical() != (0, 0):
            raise gcmd.error("Unload filament before restoring original feed")
        with open(BOX_CFG) as f:
            original = f.read()
        record = {"version": 1, "fingerprint": self.fingerprint, "extruder": "DXC",
                  "slots": {}, "probe_mm": self.original_probe,
                  "original_probe_mm": self.original_probe}
        save_config_profile(original, record, self.original_probe)
        self.c.boxcfg.extrude_material_len_for_extruder = self.original_probe
        self.profile = {}
        self.results = {}
        self.extruder = ""
        self._phase("Idle", "Original native feeder settings restored.")
        gcmd.respond_info("Original native feeder settings restored")



def attach(ns, fingerprint):
    """Attach only to a validated native driver. Original module remains intact."""
    cls, action_cls, printer_cls = ns["MulticolorBoxController"], ns["BoxAction"], ns["PrinterAction"]
    fn = function_for_feed(action_cls.extrude_process, 6)
    factory_feed = feed_constant(fn)
    original_init = cls.__init__
    original_load = cls.extrude_material
    original_head = printer_cls.get_filament_sensor_state
    original_wheel = action_cls.get_measuring_wheel
    holder = {}
    def init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        try:
            holder["cal"] = Calibrator(self, fn, factory_feed, ns["STATE_OK"], fingerprint)
            # BEGIN CFSC_TIP_LAB_V1
            try:
                import importlib.util
                tip_spec = importlib.util.spec_from_file_location(
                    "guppy_cfsc_tip_lab", os.path.join(ROOT, "cfsc_tip_lab.py"))
                tip_mod = importlib.util.module_from_spec(tip_spec)
                tip_spec.loader.exec_module(tip_mod)
                tip_mod.TipLab(holder["cal"], fingerprint, os.path.join(ROOT, "tip-lab-backups"))
            except Exception:
                logging.exception("CFS Tip Lab disabled; calibration and native driver retained")
            # END CFSC_TIP_LAB_V1
        except Exception:
            logging.exception("CFS calibration unavailable; native controller unchanged")
    def checked_load(self, *args, **kwargs):
        previous = holder.get("load")
        holder["load"] = [self, False]
        try:
            return original_load(self, *args, **kwargs)
        finally:
            holder["load"] = previous
    def dispatch(self, addr, num, stage):
        load = holder.get("load")
        cal = holder.get("cal")
        if (load is not None and getattr(load[0], "box_action", None) is self
                and (not load[1] or (cal is not None and cal.c is load[0]
                     and not cal.running and cal.extruder == "DXC"
                     and not getattr(load[0],"is_refilling",False)))):
            try:
                pos = load[0].cut_action.get_motor_pos_state()
            except Exception:
                logging.exception("CFS-C pre-feed: cutter position unavailable")
                raise ns["ActionError"]("cut home failed")
            if type(pos) is not int or pos != 1:
                logging.error("CFS-C pre-feed blocked: RIGHT=1 required, read %r", pos)
                raise ns["ActionError"]("cut home failed")
            if not load[1]:
                logging.info("CFS-C pre-feed: cutter RIGHT=1 verified")
            load[1] = True
        if cal is not None and getattr(cal.c, "box_action", None) is self:
            record = cal.profile.get("T%d%s" % (addr, num), {})
            if cal.running or (stage == 7 and record.get("feed_mm", cal.factory_feed) != cal.factory_feed):
                return cal.dispatch(self, addr, num, stage)
        return fn(self, addr, num, stage)
    def head(self, *args, **kwargs):
        v = original_head(self, *args, **kwargs)
        cal = holder.get("cal")
        if cal is not None and cal.running and getattr(cal.c, "printer_action", None) is self:
            cal.record_head(v)
        return v
    def wheel(self, addr):
        value = original_wheel(self, addr)
        cal = holder.get("cal")
        if cal is not None and cal.running and getattr(cal.c, "box_action", None) is self:
            cal.record_wheel(addr, value)
        return value
    cls.__init__ = init
    cls.extrude_material = checked_load
    action_cls.extrude_process = dispatch
    printer_cls.get_filament_sensor_state = head
    action_cls.get_measuring_wheel = wheel
    logging.info("ALLIANCE NATIVE HANDOFF R1 ACTIVE: legacy silk guard removed; default stage-7 feed=%d mm", factory_feed)

# BEGIN ALLIANCE_DOUBLE_CUT_V1
def _alliance_double_cut_code(code):
    import hashlib
    import dis
    if hashlib.sha256(code.co_code).hexdigest() != "7c58dc0573350ecb9e4d139a963149a07315344c68e43219ccec9097ed4ad496":
        raise RuntimeError("Unexpected native unload bytecode; double cut not installed")
    ins = {i.offset: i for i in dis.get_instructions(code)}
    if (ins[1782].opname != "EXTENDED_ARG"
            or ins[1784].opname != "POP_JUMP_IF_FALSE"
            or ins[1784].argval != 2062
            or ins[1926].opname != "LOAD_GLOBAL"
            or ins[1930].argval != "cut second set left begin 0x011"
            or ins[2056].argval != "cut second cut_down succ 0x022"):
        raise RuntimeError("Unexpected native second-cut branch")
    bc = bytearray(code.co_code)
    # A clear five-way sensor previously skipped directly to final bookkeeping.
    # Instead go to the existing second cutter cycle, AFTER native rewind.
    # Occupied five-way path still runs the complete native rewind and second cut.
    bc[1783] = 1926 >> 8
    bc[1785] = 1926 & 255
    if hashlib.sha256(bc).hexdigest() != "f60f98ed8fdd9fda3eb8630646183b66ceebbbd7dc67be0eff0ab232bcc3f010":
        raise RuntimeError("Double-cut branch verification failed")
    return code.replace(co_code=bytes(bc))

_alliance_double_cut_previous_attach = attach
def attach(ns, fingerprint):
    # Preserve the existing calibrated feed, pre-feed endpoint check and other
    # add-ons. Patch the existing native method only, with no new wrappers
    # around motion and no added sensor checks or motor commands.
    import logging
    cls = ns["MulticolorBoxController"]
    fn = cls.retrude_material
    if fingerprint not in (
        "0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e",
        "e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200",
        "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5",
    ):
        _alliance_double_cut_previous_attach(ns, fingerprint)
        logging.error("ALLIANCE DOUBLE CUT: unreviewed native driver retained")
        return
    try:
        patched = _alliance_double_cut_code(fn.__code__)
    except Exception:
        _alliance_double_cut_previous_attach(ns, fingerprint)
        logging.exception("ALLIANCE DOUBLE CUT: native method retained")
        return
    _alliance_double_cut_previous_attach(ns, fingerprint)
    if cls.retrude_material is not fn:
        logging.error("ALLIANCE DOUBLE CUT: unload already wrapped; unchanged")
        return
    fn.__code__ = patched
    logging.info("ALLIANCE DOUBLE CUT V1 ACTIVE: native cut, rewind, second cut, native feed position")
# END ALLIANCE_DOUBLE_CUT_V1

# BEGIN ALLIANCE_DXC_EXACT_V3
# DXC calibration only: native head seek, 6 mm, native buffer fill,
# 88 mm at F450, record, native unload. One cycle per selected spool.
import hashlib as _exact_hashlib

_EXACT_NATIVE_HASH = "f0cd32a72050510e4b4838da12cd6d1e210491d50e82a2d526deaad8775ec482"
_EXACT_FINGERPRINTS = (
    "0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e",
    "e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200",
)
_EXACT_HELPER = "_alliance_dxc_exact_after_head"
_EXACT_FEED = 3
_EXACT_MAX_FEED = 10
_EXACT_MIN_PULL = 40.0

def _exact_native_code(co):
    # Clone the audited Python 3.8 load method. Keep its native initial
    # feed, cutter handling, switch seek and final loaded bookkeeping.
    # Calibration has already heated the nozzle: skip its material-temp
    # override. At the head-switch success path call the exact sequence.
    if _exact_hashlib.sha256(co.co_code).hexdigest() != _EXACT_NATIVE_HASH:
        raise ValueError("Unrecognized native load")
    if (co.co_varnames[:4] != ("self","tnn","addr","num")
            or co.co_code[378:394] != bytes((124,0,106,17,160,18,124,2,100,29,124,3,161,3,125,5))
            or co.co_code[736:752] != bytes((124,0,106,24,160,26,100,44,161,1,1,0,124,0,106,24))
            or co.co_code[2008:2018] != bytes((116,0,160,1,100,77,161,1,1,0))
            or len(co.co_names)>=256 or _EXACT_HELPER in co.co_names):
        raise ValueError("Native load layout mismatch")
    bc=bytearray(co.co_code)
    bc[378:382]=bytes((144,1,113,202))  # jump to stage 4 at 458
    bc[736:752]=bytes((116,len(co.co_names),124,0,124,2,124,3,
                       131,3,1,0,144,7,113,216))  # jump to bookkeeping at 2008
    return co.replace(co_code=bytes(bc),co_names=co.co_names+(_EXACT_HELPER,))

# BEGIN ALLIANCE_CFS_APPROACH_SPEED_R2
def _alliance_approach_speed_sample(cal, action, addr):
    # This helper runs only after successful native stage-5 checkpoints.
    # Read the same cached switch state as native PrinterAction, directly,
    # so diagnostic sampling cannot trigger record_head early.
    if (not getattr(cal, "_dxc_exact_mode", False) or not cal.running
            or cal.sample is None or cal.sample.get("head") is not None
            or cal.phase != "Measuring path"):
        return
    try:
        import math
        helper = cal.c.printer_action.filament_switch_sensor.runout_helper
        if helper.filament_present:
            return
        t0 = cal.reactor.monotonic()
        wheel = float(action.get_measuring_wheel(addr))
        t1 = cal.reactor.monotonic()
        # Reject a reading that straddled the trigger. No poll after detection.
        if helper.filament_present or not math.isfinite(wheel):
            return
        samples = cal.sample.setdefault("_alliance_approach_speed", [])
        samples.append(((t0+t1)/2, wheel, t1-t0,
                        cal.sample.get("cutter") is not None))
        if len(samples) > 32:
            del samples[:-32]
    except Exception as exc:
        # Diagnostic failure must not introduce a new movement or retry.
        logging.warning("ALLIANCE CFS APPROACH SPEED: %s sample unavailable: %s",
                        cal.active_slot, exc)

def _alliance_approach_speed_report(cal):
    # Called after the original record_head logic has confirmed the switch.
    # The wheel value taken at/after the switch is deliberately not used.
    if not getattr(cal, "_dxc_exact_mode", False) or cal.sample is None:
        return
    try:
        import statistics
        points = cal.sample.pop("_alliance_approach_speed", [])
        now = cal.reactor.monotonic()
        if not points:
            logging.info("ALLIANCE CFS APPROACH SPEED: %s INCONCLUSIVE: no usable pre-switch readings", cal.active_slot)
            return
        distance = points[-1][1] - points[0][1]
        direction = 1 if distance >= 0 else -1
        intervals = []
        for a, b in zip(points, points[1:]):
            elapsed = b[0]-a[0]
            travel = direction*(b[1]-a[1])
            # Use the actual encoder delta and real elapsed time. Prefer
            # intervals whose cutter presence has already been established.
            if a[3] and b[3] and elapsed > 0 and elapsed <= 3.0 and travel > 0.5:
                intervals.append((travel/elapsed, travel, elapsed))
        raw = ",".join("%.3fs:%+.3fmm/q%.1fms/c%d" %
                       (t-points[0][0], w-points[0][1], q*1000, int(c))
                       for t,w,q,c in points)
        logging.info("ALLIANCE CFS APPROACH SPEED: %s pre-switch samples=[%s] last=%.1fms before confirmation",
                     cal.active_slot, raw, (now-points[-1][0])*1000)
        if len(intervals) < 2:
            logging.info("ALLIANCE CFS APPROACH SPEED: %s INCONCLUSIVE: fewer than two moving post-cutter intervals",
                         cal.active_slot)
            return
        recent = intervals[-3:]
        rates = [a[0] for a in recent]
        median = statistics.median(rates)
        logging.info("ALLIANCE CFS APPROACH SPEED: %s OBSERVED %.2f mm/s (F%.0f) range %.2f-%.2f mm/s, last %.2f mm/s, %d intervals",
                     cal.active_slot, median, median*60, min(rates), max(rates), rates[-1], len(recent))
    except Exception as exc:
        logging.warning("ALLIANCE CFS APPROACH SPEED: %s report unavailable: %s",
                        cal.active_slot, exc)
# END ALLIANCE_CFS_APPROACH_SPEED_R2

# BEGIN ALLIANCE_DXC_GENTLE_HANDOFF_R1
def _alliance_dxc_gentle_forward(cal, controller, addr, action, distance, budget):
    # The native switch has already been detected. Never start another
    # motor movement while the original head seek is still in progress.
    try:
        switch = controller.printer_action.filament_switch_sensor.runout_helper
        head_present = switch.filament_present
        toolhead = cal.printer.lookup_object("toolhead")
        queue = getattr(toolhead, "move_queue", None)
        if queue is None:
            queue = getattr(toolhead, "lookahead", None)
        get_last = queue.get_last
        register = toolhead.register_lookahead_callback
        flush = toolhead.flush_step_generation
        get_time = toolhead.get_last_move_time
        estimated = toolhead.mcu.estimated_print_time
        reactor = cal.reactor
        if not all(callable(f) for f in (get_last, register, flush,
                                          get_time, estimated)):
            raise AttributeError("motion planner interface missing")
    except (AttributeError, KeyError) as exc:
        logging.warning("ALLIANCE DXC GENTLE HANDOFF: unchanged native feed; planner unavailable: %s", exc)
        return action.move_distance(addr,"FORWARD",distance)
    if not head_present:
        return action.move_distance(addr,"FORWARD",distance)

    # Schedule just the existing bounded feed distance as positive E at
    # the existing F450. Count it against the existing 120 mm E budget.
    get_time()
    cal.gcode.run_script_from_command("M83")
    cal.gcode.run_script_from_command("G0 E%d F450" % distance)
    budget[0] += distance
    try:
        move = get_last()
        timing = []
        if move is not None:
            def capture(end):
                duration = move.accel_t + move.cruise_t + move.decel_t
                timing.append((end-duration, end, move.accel_t))
            register(capture)
        # Actually schedule the move on the MCU, rather than leave it in
        # lookahead while sending a serial command to the CFS.
        flush()
        if timing:
            start, end, accel = timing[0]
            target = start + min(max(accel, 0.01), (end-start)*0.25)
            now = reactor.monotonic()
            delay = target - estimated(now)
            if delay > 0:
                reactor.pause(now+delay)
            print_time = estimated(reactor.monotonic())
            logging.info("ALLIANCE DXC GENTLE HANDOFF: %s E%d F450, native forward %d mm; gear overlap at dispatch=%s",
                         cal.active_slot, distance, distance, start <= print_time < end)
        else:
            logging.warning("ALLIANCE DXC GENTLE HANDOFF: %s E%d F450; exact overlap time unavailable",
                            cal.active_slot, distance)
        # Exactly the existing one-shot command, with the existing
        # distance. No PRINT mode, speed override, or extra CFS pulse.
        return action.move_distance(addr,"FORWARD",distance)
    finally:
        # Complete this bounded E movement before returning to native
        # buffer fill or to the existing retry/error handler.
        cal.gcode.run_script_from_command("M400")
# END ALLIANCE_DXC_GENTLE_HANDOFF_R1

def _exact_after_head(cal, controller, addr, num, error_type):
    a=controller.box_action
    slot="T%d%s"%(addr,num)
    if cal.c is not controller or cal.active_slot!=slot or cal.sample is None:
        raise error_type("DXC calibration slot mismatch")
    handoff_extrusion=[0]
    # The original native head-switch seek has completed here.
    cal._phase("Post-feed",slot+": advance %d mm"%cal.candidate)
    try:
        result=_alliance_dxc_gentle_forward(cal, controller, addr, a, cal.candidate, handoff_extrusion)
        if result!=cal.state_ok:
            raise error_type("CFS forward %d mm rejected: 0x%02x"%(cal.candidate,result))
    except error_type:
        try:
            a.emergency_stop_box(addr)
            logging.warning("ALLIANCE CAL RECOVERY R1: %s feeder stop sent; failed handoff not retried",slot)
        except Exception as stop_error:
            logging.exception("ALLIANCE CAL RECOVERY R1: %s feeder stop failed",slot)
            raise error_type("Calibration feeder stop failed; stop printer and inspect CFS-C") from stop_error
        raise
    cal._phase("Filling buffer",slot+": native buffer fill")
    result=a.extrude_process(addr,num,6)
    if result!=cal.state_ok:
        # Native load already treats status 13 as retryable. A fresh load
        # is allowed only if the native unload actually clears the path.
        if result==13:
            cal.sample["retryable_fill"]=True
        raise error_type("Native buffer fill failed: 0x%02x"%result)
    # The 88 mm extrusion starts with automatic feed OFF. Observe an
    # actual buffer drawdown while only the DXC gears are moving.
    # Native states: FULL=1, MIDDLE=0, EMPTY=2.
    before=cal._wheel(a,addr)
    initial=a.get_buffer_state(addr)
    cal.gcode.run_script_from_command("M83")
    rank={1:2,0:1,2:0}
    grabbed=False
    extruded=handoff_extrusion[0]
    for chunk in (10,10):
        cal._phase("Grabbing",slot+": extruder pull at F450; auto-feed off")
        cal.gcode.run_script_from_command("G0 E10 F450")
        cal.gcode.run_script_from_command("M400")
        extruded+=chunk
        state=a.get_buffer_state(addr)
        if (initial in (0,1) and state in rank
                and rank[state]<rank[initial]
                and cal._physical()==(1,1)):
            grabbed=True
            break
    if not grabbed:
        cal.sample["retryable_grab"]=True
        raise error_type("DXC grip not detected by buffer drawdown")
    cal._phase("Extruding",slot+": 120 mm at F450")
    while extruded < 120:
        state=a.get_buffer_state(addr)
        if state in (0,2):
            result=a.extrude_process(addr,num,6)
            if result!=cal.state_ok:
                raise error_type("Native buffer refill failed: 0x%02x"%result)
        chunk=min(10,120-extruded)
        cal.gcode.run_script_from_command("G0 E%d F450"%chunk)
        cal.gcode.run_script_from_command("M400")
        extruded+=chunk
    after=cal._wheel(a,addr)
    cal.sample["pull_mm"]=round(abs(after-before),2)
    cal.sample["pull_start"]=before
    cal.sample["pull_end"]=after
    controller.first_in_extrude=False
    logging.info("ALLIANCE DXC EXACT: %s measured pull %.2f mm",slot,cal.sample["pull_mm"])
    cal.gcode.respond_info("DXC %s: measured pull %.2f mm"%(slot,cal.sample["pull_mm"]))

_exact_original_run=Calibrator.cmd_run
def _exact_run(self,gcmd):
    mode=str(gcmd.get("EXTRUDER","")).upper()
    if mode!="DXC":
        return _exact_original_run(self,gcmd)
    if self.running:
        raise gcmd.error("Calibration already running")
    requested=str(gcmd.get("SLOT","ALL")).upper()
    temp=gcmd.get_int("TEMP",220,minval=180,maxval=260)
    if requested!="ALL" and requested not in SLOTS:
        raise gcmd.error("Select an occupied slot or ALL")
    state=self._check_idle(first=True)
    if self._physical()!=(0,0):
        raise gcmd.error("Unload filament before calibration")
    slots=self._available(state)
    if requested!="ALL":
        if requested not in slots:
            raise gcmd.error("Selected slot is not available")
        slots=[requested]
    if not slots:
        raise gcmd.error("No occupied CFS slots detected")
    probe=float(self.c.boxcfg.extrude_material_len_for_extruder)
    self.running=True
    self._dxc_exact_mode=True
    self.total=len(slots)
    self.done=0
    saved=dict(self.profile) if self.extruder=="DXC" else {}
    self.results=dict(saved)
    try:
        for slot in slots:
            addr=int(slot[1])
            self.active_slot=slot
            for feed in range(_EXACT_FEED,_EXACT_MAX_FEED+1):
                self.candidate=feed
                self.sample={"start":None,"head":None,"cutter":None,"pulses":[],
                             "probe_ready":False,"probe_readings":[],"loaded":False,
                             "unloaded":False,"errors":[]}
                s=self.sample
                self._phase("Heating",slot+": %d C"%temp)
                self.gcode.run_script_from_command("M109 S%d"%temp)
                self._phase("Loading",slot+": %d mm post-switch feed"%feed)
                try:
                    self.gcode.run_script_from_command("BOX_EXTRUDE_MATERIAL TNN="+slot)
                except Exception:
                    if not (s.get("retryable_fill") or s.get("retryable_grab")):
                        raise
                measured=s.get("pull_mm")
                if measured is None and not (s.get("retryable_fill") or s.get("retryable_grab")):
                    raise ValueError("DXC sequence did not complete")
                if measured is not None and (s["start"] is None or s["head"] is None):
                    raise ValueError("Native path measurement unavailable")
                # Record the measured result for every attempt. The original
                # native extrusion-verification rule is 80% of commanded E;
                # 88 mm therefore requires at least 40 mm CFS wheel travel.
                if measured is None:
                    self._phase("Retry",slot+": grip or native buffer fill incomplete")
                else:
                    self._phase("Recorded",slot+": feed %d mm, measured pull %.2f mm"%(feed,measured))
                # Always unload the current path before another attempt or
                # another spool. Do not send more material into a jam.
                u0=self._wheel(self.c.box_action,addr)
                self._phase("Unloading",slot+": native unload")
                self.gcode.run_script_from_command("BOX_RETRUDE_MATERIAL")
                if self._physical()!=(0,0) or self.c.box_action.get_filament_sensor_state(addr,"FIVE_WAY")!=0:
                    raise ValueError("Native unload did not clear filament")
                u1=self._wheel(self.c.box_action,addr)
                if measured is None:
                    if feed==_EXACT_MAX_FEED:
                        raise ValueError("%s did not complete extrusion by %d mm post-feed"%(slot,feed))
                    self._phase("Retry",slot+": advancing to %d mm post-switch feed"%(feed+1))
                    gcmd.respond_info("DXC %s: retry with %d mm post-switch feed"%(slot,feed+1))
                    continue
                path=abs(finite(s["head"])-finite(s["start"]))
                tube=abs(finite(s["head"])-finite(s["cutter"])) if s["cutter"] is not None else None
                # Direct-forward calibration distance is distinct from the
                # native stage-7 byte used during ordinary printing.
                r={"feed_mm":6,"post_switch_forward_mm":feed,"path_mm":round(path,1),
                   "tube_estimate_mm":round(tube,1) if tube is not None else None,
                   "pull_mm":measured,"pulse_mm":None,"feed_evidence":False,
                   "unload_mm":round(abs(u1-u0),1),"trials":feed-_EXACT_FEED+1}
                self.results[slot]=r
                saved[slot]=dict(r)
                atomic_json(PROFILE,{"version":1,"fingerprint":self.fingerprint,
                          "extruder":"DXC","slots":saved,"probe_mm":probe,
                          "original_probe_mm":self.original_probe})
                self.profile=dict(saved)
                self.extruder="DXC"
                self.done+=1
                self.sample=None
                gcmd.respond_info("DXC %s: saved %d mm post-switch feed; measured pull %.2f mm"%(slot,feed,measured))
                break
        self._phase("Complete","DXC calibration saved for all selected spools.")
        gcmd.respond_info("CFS calibration complete; successful feed lengths saved")
    except Exception as exc:
        self._phase("Stopped",str(exc))
        logging.exception("DXC exact calibration stopped")
        gcmd.respond_info("CFS calibration stopped: "+str(exc))
    finally:
        self._dxc_exact_mode=False
        self.running=False
        self.sample=None
        self.active_slot=""
        self.candidate=None
        self.gcode.run_script_from_command("M104 S0")

_exact_original_status=Calibrator.get_status
def _exact_status(self,eventtime):
    status=_exact_original_status(self,eventtime)
    status["native_stage7_mm"]=status["factory_feed"]
    status["factory_feed"]=_EXACT_FEED
    # Display the successful direct-forward calibration setting; the
    # ordinary native stage-7 value remains separate in the saved data.
    for slot,r in status.get("results",{}).items():
        if "post_switch_forward_mm" in r:
            v=dict(r)
            v["native_stage7_mm"]=v["feed_mm"]
            v["feed_mm"]=v["post_switch_forward_mm"]
            status["results"][slot]=v
    return status

# BEGIN ALLIANCE_DXC_PRINT_GENTLE_HANDOFF_R1
_PRINT_HANDOFF_HELPER = "_alliance_dxc_print_after_head_r1"

def _print_handoff_native_code(co):
    # Replace exactly the initial native M83 / G0 E10 F35 block after
    # the head switch. Continue at original stage 6 (offset 760).
    # The entire remaining native load method is byte-for-byte untouched.
    if (_exact_hashlib.sha256(co.co_code).hexdigest() != _EXACT_NATIVE_HASH
            or co.co_varnames[:4] != ("self","tnn","addr","num")
            or co.co_code[736:760] != bytes((124,0,106,24,160,26,100,44,161,1,1,0,
                                            124,0,106,24,160,26,100,45,161,1,1,0))
            or co.co_consts[44:46] != ("M83","G0 E10 F35")
            or len(co.co_names)>=256 or _PRINT_HANDOFF_HELPER in co.co_names):
        raise ValueError("Unrecognized native print handoff")
    bc=bytearray(co.co_code)
    bc[736:760]=bytes((116,len(co.co_names),124,0,124,2,124,3,131,3,1,0)+(9,0)*6)
    return co.replace(co_code=bytes(bc),co_names=co.co_names+(_PRINT_HANDOFF_HELPER,))

def _print_handoff_distance(cal,controller,tnn):
    # Same calibrated normal loading path for Tip Lab, manual loads and prints.
    # Path measurement and automatic refill retain their separate native paths.
    if (cal.c is not controller or cal.running or cal.extruder!="DXC"
            or getattr(controller,"is_refilling",False)
            or tnn not in SLOTS):
        return None
    record=cal.profile.get(tnn,{})
    distance=record.get("post_switch_forward_mm")
    if type(distance) is int and 3<=distance<=10:
        return distance
    return None

def _print_handoff_after_head(cal,controller,addr,num,error_type):
    slot="T%d%s"%(addr,num)
    distance=_print_handoff_distance(cal,controller,slot)
    controller.gcode.run_script_from_command("M83")
    if distance is None:
        controller.gcode.run_script_from_command("G0 E10 F35")
        return
    # Native stage 5 is still active at this point of a normal print load.
    # Do not send a standalone 0x31 move_distance or wait on a separate
    # pulse. Queue the same bounded E assist; stage 6 fills the buffer
    # immediately afterward in the original native load method.
    controller.gcode.run_script_from_command("G0 E%d F450"%distance)
    remaining=10-distance
    if remaining:
        controller.gcode.run_script_from_command("G0 E%d F35"%remaining)
    logging.info("ALLIANCE DXC PRINT HANDOFF R2: %s E%d F450, remaining E%d F35; native buffer feed only",
                 slot,distance,remaining)

# BEGIN ALLIANCE_DXC_CUTTER_RECOVERY_R2
def _print_handoff_no_retry(native):
    code=native.__code__
    if (hashlib.sha256(code.co_code).hexdigest()!=
            '2828bb6a40cd070aa09d1a5e6f13f389b7772b59b78fc133d73d19a854316060'
            or code.co_code[500:514]!=bytes((136,0,106,18,160,33,161,0,144,2,114,2,130,0))):
        raise ValueError("Unrecognized native tool-change retry")
    bc=bytearray(code.co_code)
    bc[500:514]=bytes((130,0)+(9,0)*6)
    if hashlib.sha256(bc).hexdigest()!=(
            'a7c62e713c6d3700b00f4a53cfd483302d4158872b7918c3b7f3239e4d63a702'):
        raise ValueError("Unexpected native retry patch")
    result=types.FunctionType(code.replace(co_code=bytes(bc)),native.__globals__,
                              native.__name__,native.__defaults__,native.__closure__)
    result.__kwdefaults__=native.__kwdefaults__
    return result

def _print_handoff_recover(controller,tnn,previous,error_type,state_ok):
    # Stop the involved boxes (including any box the native unload could
    # have discovered by scanning) before commanding the cutter.
    involved={int(slot[1]) for slot in (tnn,previous) if slot in SLOTS}
    failed=False
    for addr in range(1,5):
        try:
            if addr in involved or controller.check_box_online(addr):
                controller.box_action.emergency_stop_box(addr)
        except Exception:
            failed=True
            logging.exception("ALLIANCE CUTTER R2: CFS stop failed addr=%d",addr)
    if failed or not involved:
        raise error_type("CFS stop unconfirmed; cutter recovery not attempted")
    if controller.gcode.is_mcu_stop():
        return
    action=controller.cut_action
    pos=action.get_motor_pos_state()
    if type(pos) is not int or pos not in (0,1,2):
        raise error_type("cut home failed")
    if pos!=1:
        # Exactly one native RIGHT move. Never drive against both switches,
        # never fake a home result, and never issue another feed command.
        if action.motor_move_process("RIGHT")!=state_ok:
            raise error_type("cut home failed")
        if action.get_motor_pos_state()!=1:
            raise error_type("cut home failed")
    logging.warning("ALLIANCE CUTTER R2: feeder stopped; cutter RIGHT=1; native retry cancelled")
# END ALLIANCE_DXC_CUTTER_RECOVERY_R2
# END ALLIANCE_DXC_PRINT_GENTLE_HANDOFF_R1

_exact_previous_attach=attach
def attach(ns,fingerprint):
    cls=ns["MulticolorBoxController"]
    original=cls.extrude_material
    if fingerprint not in _EXACT_FINGERPRINTS:
        return _exact_previous_attach(ns,fingerprint)
    try:
        code=_exact_native_code(original.__code__)
        if _EXACT_HELPER in original.__globals__:
            raise ValueError("Conflicting exact handoff")
        def helper(controller,addr,num):
            cal=controller.printer.lookup_object("cfs_calibration")
            return _exact_after_head(cal,controller,addr,num,ns["ActionError"])
        original.__globals__[_EXACT_HELPER]=helper
        exact_load=types.FunctionType(code,original.__globals__,original.__name__,
                                     original.__defaults__,original.__closure__)
    except Exception:
        logging.exception("ALLIANCE DXC EXACT: native load unchanged")
        return _exact_previous_attach(ns,fingerprint)
    # A separate native clone for print loads; failed validation does
    # not affect the already working exact calibration.
    print_load=None
    try:
        native_tool_change=cls.Tn_action
        no_retry_tool_change=_print_handoff_no_retry(native_tool_change)
        print_code=_print_handoff_native_code(original.__code__)
        if _PRINT_HANDOFF_HELPER in original.__globals__:
            raise ValueError("Conflicting print handoff")
        def print_helper(controller,addr,num):
            cal=controller.printer.lookup_object("cfs_calibration")
            return _print_handoff_after_head(cal,controller,addr,num,ns["ActionError"])
        original.__globals__[_PRINT_HANDOFF_HELPER]=print_helper
        print_load=types.FunctionType(print_code,original.__globals__,original.__name__,
                                      original.__defaults__,original.__closure__)
        # Retain the safety rule against replaying an entire failed tool
        # change. The shared unload uses native internal recovery/retries.
        def scoped_tool_change(controller,*args,**kwargs):
            if _alliance_dxc_shared(controller):
                return no_retry_tool_change(controller,*args,**kwargs)
            return native_tool_change(controller,*args,**kwargs)
        cls.Tn_action=scoped_tool_change
        logging.info("ALLIANCE DXC HANDOFF PARITY R1: calibrated normal loads share one path")
    except Exception:
        logging.exception("ALLIANCE DXC PRINT HANDOFF: native print load retained")
    def select_load(controller,tnn):
        try:
            cal=controller.printer.lookup_object("cfs_calibration")
        except Exception:
            return original(controller,tnn)
        if (getattr(cal,"_dxc_exact_mode",False) and cal.running
                and cal.active_slot==tnn and cal.c is controller):
            return exact_load(controller,tnn)
        if (print_load is not None
                and _print_handoff_distance(cal,controller,tnn) is not None):
            return print_load(controller,tnn)
        return original(controller,tnn)
    cls.extrude_material=select_load
    Calibrator.cmd_run=_exact_run
    Calibrator.get_status=_exact_status
    _exact_previous_attach(ns,fingerprint)
    logging.info("ALLIANCE DXC EXACT V3 ACTIVE: 3 mm start, 120 mm F450, automatic feed OFF")
# END ALLIANCE_DXC_EXACT_V3

# BEGIN ALLIANCE_DISABLE_STOCK_L_PURGE_R1
_alliance_l_purge_previous_attach = attach
def attach(ns, fingerprint):
    _alliance_l_purge_previous_attach(ns, fingerprint)
    if fingerprint not in _EXACT_FINGERPRINTS:
        return
    cls = ns["PrinterAction"]
    native = cls.get_box_start_macro
    if hashlib.sha256(native.__code__.co_code).hexdigest() != "f081f5d09966423e869be1474cf1478251fe41395dd8763c9837227222020f8f":
        logging.error("ALLIANCE L PURGE R1: native builder differs; retained")
        return
    def no_stock_l(self):
        # Leave the native drawline lifecycle and flag reset intact.
        # The slicer already supplies the actual purge after tool selection.
        return "M400"
    cls.get_box_start_macro = no_stock_l
    logging.info("ALLIANCE L PURGE R1 ACTIVE: slicer purge only")
# END ALLIANCE_DISABLE_STOCK_L_PURGE_R1

# BEGIN ALLIANCE_DXC_SHARED_FILAMENT_R1
def _alliance_dxc_shared(controller, calibration=False):
    try:
        cal=controller.printer.lookup_object("cfs_calibration")
        return (cal.c is controller and not getattr(controller,"is_refilling",False)
                and ((not cal.running and cal.extruder=="DXC")
                     or (calibration and cal.running and
                         getattr(cal,"_dxc_exact_mode",False))))
    except Exception:
        return False

def _alliance_run_filament_motion(controller, fn, *args, **kwargs):
    # Slicer speed/flow overrides must not scale saved filament millimeters
    # or feed rates. Restore the exact prior percentages without XY/Z moves.
    status=controller.printer.lookup_object("gcode_move").get_status(
        controller.reactor.monotonic())
    speed=float(status["speed_factor"])*100.0
    flow=float(status["extrude_factor"])*100.0
    if not (math.isfinite(speed) and speed>0 and math.isfinite(flow) and flow>0):
        raise ValueError("Invalid filament motion overrides")
    g=controller.gcode
    try:
        if speed!=100.0:
            g.run_script_from_command("M220 S100")
        if flow!=100.0:
            g.run_script_from_command("M221 S100")
        return fn(controller,*args,**kwargs)
    finally:
        try:
            if flow!=100.0:
                g.run_script_from_command("M221 S%.15g"%flow)
        finally:
            if speed!=100.0:
                g.run_script_from_command("M220 S%.15g"%speed)

_alliance_shared_previous_attach=attach
def attach(ns,fingerprint):
    _alliance_shared_previous_attach(ns,fingerprint)
    if fingerprint not in _EXACT_FINGERPRINTS:
        return
    cls=ns["MulticolorBoxController"]
    cut_cls=ns["CutAction"]
    box_cls=ns["BoxAction"]
    native_load=cls.extrude_material
    native_unload=cls.retrude_material
    native_tip=cls.cfs_c_form_tip_retrude
    native_cut=cut_cls.cfs_c_cut_retrude_process
    native_return=box_cls.cfs_c_box_retrude_process
    error_type=ns["ActionError"]
    state_ok=ns["STATE_OK"]
    if (hashlib.sha256(native_unload.__code__.co_code).hexdigest() not in (
            "7c58dc0573350ecb9e4d139a963149a07315344c68e43219ccec9097ed4ad496",
            "f60f98ed8fdd9fda3eb8630646183b66ceebbbd7dc67be0eff0ab232bcc3f010")
        or hashlib.sha256(native_tip.__code__.co_code).hexdigest()!=
           "d75d5acf9cc220a4461f0ed6b544e3339e10df35da9c4ba2df33953d55ac7bc9"
        or hashlib.sha256(native_cut.__code__.co_code).hexdigest()!=
           "a4e8e8e24a347fa641390863ce2ae91b7bce8c0847cd04e90700d4f9ef13ece5"
        or hashlib.sha256(native_return.__code__.co_code).hexdigest()!=
           "993becbcad17412d301f1d8be113273149a5049be76c721ac5d55a85463ae2f1"):
        logging.error("ALLIANCE FILAMENT PARITY R1: unreviewed native unload; unchanged")
        return
    if hashlib.sha256(native_unload.__code__.co_code).hexdigest()==(
            "7c58dc0573350ecb9e4d139a963149a07315344c68e43219ccec9097ed4ad496"):
        native_unload.__code__=_alliance_double_cut_code(native_unload.__code__)
    unloading={}
    cutters={}
    boxes={}
    tip_completed={}
    actual_slots={}
    # Exact fallback from the fingerprint-checked native tip routine.
    default_tip_data=(0.5,600,0,0,-5,600,0,0,2.5,600,0,0,-1.25,600,0,0,
                      1.75,600,0,0,1,60,0,0,-15,90,0,0,-15,90,0,0,
                      -15,500,0,0,-15,500,0,0,-15,500,0,0,-15,500,0,0)
    def head_present(c):
        value=c.printer_action.get_filament_sensor_state()
        if type(value) not in (bool,int) or value not in (0,1):
            raise error_type("DXC release: head sensor unavailable")
        return bool(value)
    def buffer_state(action,addr):
        value=action.get_buffer_state(addr)
        if type(value) is not int or value not in (0,1,2):
            raise error_type("DXC release: buffer state unavailable")
        return value
    def motion_ready(c):
        if c.gcode.is_mcu_stop():
            raise error_type("DXC release: printer stopped")
        if c.cut_action.get_motor_pos_state()!=1:
            raise error_type("cut home failed")
    def take_up_slack(c,action,addr):
        # EMPTY=2: no CFS motor command. MIDDLE=0/FULL=1: use only the
        # native buffer-triggered withdrawal, not the return-to-cut command.
        if buffer_state(action,addr)==2:
            return
        motion_ready(c)
        try:
            result=action.retrude_process(addr,"0","BUFFER")
            if result not in (state_ok,18):
                raise error_type("DXC release: native buffer take-up failed")
            deadline=c.reactor.monotonic()+2.0
            while buffer_state(action,addr)!=2:
                if c.gcode.is_mcu_stop() or c.reactor.monotonic()>=deadline:
                    raise error_type("DXC release: buffer did not reach empty")
                c.reactor.pause(c.reactor.monotonic()+0.1)
        finally:
            # Leave automatic buffer motion OFF before the next DXC move.
            action.set_box_mode(addr,"IDLE")
    def run_tip_rows(c,addr,num,material,name):
        # Same material lookup, row semantics, delta temperatures, dwell,
        # acceleration and final temperature as the verified native routine.
        # Only the order and chunking of withdrawal motion are different.
        a=c.box_action
        g=c.gcode
        base=float(material.get("nozzle_temp",c.boxcfg.Tn_extrude_temp))
        if not math.isfinite(base):
            raise error_type("Invalid native material temperature")
        data=c.form_tip_retrude_data.get(name,default_tip_data)
        if data is None:
            data=default_tip_data
        if not isinstance(data,(list,tuple)) or not data or len(data)%4:
            raise error_type("DXC release: no complete tip profile")
        rows=[]
        for i in range(0,len(data),4):
            dist,speed,wait,delta=map(float,data[i:i+4])
            if (not all(math.isfinite(v) for v in (dist,speed,wait,delta))
                    or (dist and speed<=0) or wait<0):
                raise error_type("DXC release: invalid tip row")
            rows.append((dist,speed,wait,delta))
        if not any(row[0]<0 for row in rows):
            raise error_type("DXC release: tip profile has no retraction")
        motion_ready(c)
        c.box_state.tip_count+=1
        g.respond_info("form tip config: "+str(list(data)))
        accel=c.toolhead.get_max_accel()
        decel=c.toolhead.get_max_accel_to_decel()
        def command(cmd):
            g.respond_info(cmd)
            g.run_script_from_command(cmd)
        try:
            g.run_script_from_command("SET_VELOCITY_LIMIT ACCEL=7800 ACCEL_TO_DECEL=25000")
            g.run_script_from_command("M83")
            for dist,speed,wait,delta in rows:
                if c.gcode.is_mcu_stop():
                    raise error_type("DXC release: printer stopped")
                if delta:
                    command("M109 S"+str(max(base+delta,c.extruder_heater.min_extrude_temp+5)))
                if dist<0:
                    # Before any retraction only a genuinely FULL buffer
                    # needs room made. Otherwise let the DXC move first.
                    remaining=-dist
                    while remaining>0:
                        if c.gcode.is_mcu_stop():
                            raise error_type("DXC release: printer stopped")
                        if buffer_state(a,addr)==1:
                            take_up_slack(c,a,addr)
                        chunk=min(5.0,remaining)
                        command("G0 E"+str(-chunk)+" F"+str(speed))
                        command("M400")
                        remaining=max(0.0,remaining-chunk)
                        # Take up real slack only after the extruder motion.
                        # Do not run a feeder motor against an EMPTY buffer.
                        take_up_slack(c,a,addr)
                elif dist:
                    command("G0 E"+str(dist)+" F"+str(speed))
                    command("M400")
                if wait:
                    c.reactor.pause(c.reactor.monotonic()+wait)
            logging.info("ALLIANCE DXC RELEASE R2: T%d%s saved profile completed; DXC-first slack control",addr,num)
            return True
        finally:
            try:
                if not c.gcode.is_mcu_stop():
                    command("M104 S"+str(base))
            finally:
                if not c.gcode.is_mcu_stop():
                    g.run_script_from_command("SET_VELOCITY_LIMIT ACCEL=%.3f ACCEL_TO_DECEL=%.3f"%(accel,decel))
    def release_before_return(c,action,addr,num):
        # The upstream switch may still be occupied after the filament
        # leaves the DXC gears. Native stage 1 must finish the guide path.
        # Require the saved tip sequence to have completed for this slot,
        # unless the head is already clear (e.g. manually released).
        if not head_present(c):
            return
        if tip_completed.get(id(c))!=(addr,num):
            raise error_type("DXC release: tip sequence not completed before return to cut")
        motion_ready(c)
        if c.cut_action.get_filament_sensor_state()!=1:
            raise error_type("DXC release: cutter filament sensor not occupied")
        c.gcode.run_script_from_command("M400")
        take_up_slack(c,action,addr)
        # No artificial distance pulse or measuring-wheel threshold.
        # Original firmware stage 1 now handles return-to-cut directly.
        logging.info("ALLIANCE DXC RELEASE R3: T%d%s tip complete; native CFS return permitted",addr,num)
    def recover(controller,requested,previous):
        # Exactly one common stop/cutter recovery on a failed normal motion.
        _print_handoff_recover(controller,requested,previous,error_type,state_ok)
    def load(controller,tnn):
        if not _alliance_dxc_shared(controller):
            return native_load(controller,tnn)
        previous=getattr(controller,"last_finish_tnn",None)
        try:
            return _alliance_run_filament_motion(controller,native_load,tnn)
        except Exception:
            recover(controller,tnn,previous)
            raise
    def unload(controller,*args,**kwargs):
        if not _alliance_dxc_shared(controller,calibration=True) or id(controller) in unloading:
            return native_unload(controller,*args,**kwargs)
        previous=getattr(controller,"last_finish_tnn",None)
        key=id(controller)
        cut_key=id(controller.cut_action)
        box_key=id(controller.box_action)
        unloading[key]=controller
        cutters[cut_key]=controller
        boxes[box_key]=controller
        try:
            # Exactly the same native unload including native 30s retry timing,
            # native fallback, return-to-cut, rewind and two cutter cycles.
            logging.info("ALLIANCE FILAMENT PARITY R1: shared native unload %s",previous)
            return _alliance_run_filament_motion(controller,native_unload,*args,**kwargs)
        except Exception:
            # Native retrude_material can discover the physical slot after
            # restart even when last_finish_tnn is None. Use that real slot
            # for emergency-stop acknowledgement, not stale selection.
            logging.exception("ALLIANCE DXC RELEASE R2: original unload failure")
            recover(controller,getattr(controller,"last_start_tnn",None),
                    actual_slots.get(key,previous))
            raise
        finally:
            unloading.pop(key,None)
            cutters.pop(cut_key,None)
            boxes.pop(box_key,None)
            tip_completed.pop(key,None)
            actual_slots.pop(key,None)
    def tip(controller,addr,num):
        key=id(controller)
        if key not in unloading:
            return native_tip(controller,addr,num)
        actual_slots[key]="T%d%s"%(addr,num)
        tip_completed.pop(key,None)
        mid=controller.box_state.get_tn_value(addr,"material_id",num)
        material=controller.material_data.get(mid,{})
        name=material.get("material_name","Hyper PLA")
        values=controller.form_tip_retrude_data.get(name)
        # Preserve the shared starting-temperature stabilization from R1.
        if not values or values[3]==0:
            temp=float(material.get("nozzle_temp",controller.boxcfg.Tn_extrude_temp))
            if not math.isfinite(temp):
                raise ValueError("Invalid native material temperature")
            controller.gcode.run_script_from_command("M109 S%g"%temp)
        logging.info("ALLIANCE FILAMENT PARITY R1: T%d%s %s; active Tip Lab profile",addr,num,name)
        result=run_tip_rows(controller,addr,num,material,name)
        if result is True:
            tip_completed[key]=(addr,num)
        return result
    def return_to_cut(action,addr,num,stage):
        c=boxes.get(id(action))
        if c is not None:
            actual_slots[id(c)]="T%d%s"%(addr,num)
            if stage==1:
                motion_ready(c)
                release_before_return(c,action,addr,num)
        # Stage 3 is the material-to-cut feed. The verified LEFT endpoint
        # must still be present immediately before this command, not only
        # when the preceding cutter move returned.
        if c is not None and stage==3 and c.cut_action.get_motor_pos_state()!=2:
            raise error_type("cut home failed")
        # Preserve native return retries when the head remains clear.
        result=native_return(action,addr,num,stage)
        if c is not None and stage==1 and head_present(c):
            # Confirm clearance AFTER native return, not before starting
            # it. Allow native successful-motion sensor settling time.
            if result==state_ok:
                c.reactor.pause(c.reactor.monotonic()+0.5)
            if head_present(c):
                # Do not enter native fallback that reloads and repeats
                # tip formation when withdrawal did not clear the head.
                raise error_type("DXC release: head still occupied after native return")
        return result
    def cut(action,stage):
        c=cutters.get(id(action))
        if c is not None and stage in (1,2):
            if c.printer_action.get_filament_sensor_state():
                raise error_type("DXC unload: filament still detected before cut")
            if action.get_motor_pos_state()!=(1 if stage==1 else 2):
                raise error_type("cut home failed")
        result=native_cut(action,stage)
        if c is not None and result==state_ok and stage in (1,2):
            if action.get_motor_pos_state()!=(2 if stage==1 else 1):
                raise error_type("cut home failed")
        return result
    cls.extrude_material=load
    cls.retrude_material=unload
    cls.cfs_c_form_tip_retrude=tip
    cut_cls.cfs_c_cut_retrude_process=cut
    box_cls.cfs_c_box_retrude_process=return_to_cut
    logging.info("ALLIANCE FILAMENT PARITY R1 ACTIVE: saved rows, shared load/unload, native retries, double cut")
    logging.info("ALLIANCE DXC RELEASE R3 ACTIVE: DXC first; slack-only buffer control; native return after tip; head clear before cut; detected-slot recovery")
# END ALLIANCE_DXC_SHARED_FILAMENT_R1

# BEGIN ALLIANCE_NATIVE_BED_MESH_R1
class _AllianceNativeBedMesh:
    """Select only the native START_PRINT mesh branch; never add probe moves."""
    KEY = "kmax_start_bed_mesh"
    NATIVE_FILES = {
        "gcode_macro_cmd.pyc": "39c48380b3ea4eee4c25d185a22bff8d616112009452b57f3eb628b9b1e3d64a",
        "bed_mesh.pyc": "fb36e516703ff39b063f8ff3fde16d7ee89febf5c15ecddcbec30d91f00e7260",
    }
    CODE_SHA = "d79ed2cbd0ea0084e0d07732e64ea5c7c517ee054ee13cba38bfa02928190978"

    def __init__(self, cal):
        self.printer = cal.printer
        self.gcode = cal.gcode
        self.reactor = cal.reactor
        self.ready = False
        self.busy = False
        self.message = "Waiting for native mesh controller"
        self.printer.add_object("alliance_bed_mesh", self)
        self.printer.register_event_handler("klippy:ready", self.on_ready)

    @classmethod
    def patched_code(cls, code, adaptive):
        import dis
        if hashlib.sha256(code.co_code).hexdigest() != cls.CODE_SHA:
            raise ValueError("Unreviewed START_PRINT bytecode")
        ins = {i.offset: i for i in dis.get_instructions(code)}
        if (code.co_code[382:386] != bytes((144, 1, 114, 212)) or
                ins[384].argval != 468 or
                ins[418].opname != "LOAD_FAST" or
                ins[420].argval != "start_with_bedmesh_cal" or
                code.co_consts[33:35] !=
                ("BED_MESH_CALIBRATE", "BED_MESH_CALIBRATE ADAPTIVE=1")):
            raise ValueError("Native mesh decision differs")
        # If a mesh already exists, go directly to the existing mesh decision
        # rather than skipping it. The separate native tilt branch is unchanged.
        bc = bytearray(code.co_code)
        bc[383:386] = bytes((1, 114, 162))  # jump to native offset 418
        values = list(code.co_consts)
        command = "BED_MESH_CALIBRATE ADAPTIVE=1" if adaptive else "BED_MESH_CALIBRATE"
        values[33] = values[34] = command
        return code.replace(co_code=bytes(bc), co_consts=tuple(values))

    @classmethod
    def startup_home_code(cls, code):
        # Only the verified native START_PRINT command blocks are moved or
        # removed. Native homing, wipe, Z probe, and mesh implementations remain.
        bc = bytearray(code.co_code)
        values = list(code.co_consts)
        if (bytes(bc[148:192]).hex() !=
                "7c006a00a00164127c031600a10101007c006a00a00164137c051600a10101007c006a00a0016414a1010100" or
                bytes(bc[192:204]).hex() != "7c006a00a0016415a1010100" or
                bytes(bc[252:288]).hex() !=
                "7c006a00a0016419a10101007c006a00a001641aa10101007c006a00a001641ba1010100" or
                tuple(values[18:28]) != ("M140 S%s", "M104 S%s",
                    "SET_VELOCITY_LIMIT ACCEL=5000 ACCEL_TO_DECEL=5000",
                    "G28", "NOZZLE_CLEAR", "M109 S140", "G28 Z",
                    "M84 X Y", "G4 P5000", "G28 X Y K")):
            raise ValueError("Unreviewed native startup homing blocks")
        # After native mode/offset reset and fan commands: use the exact
        # manually successful G28 X Y Z before applying heater targets or the
        # print acceleration limit. Preserve the relative order of every
        # other operation. No jumps enter or leave this straight-line block.
        bc[148:204] = bc[192:204] + bc[148:192]
        values[21] = "G28 X Y Z"
        # Keep the native post-wipe, temperature-controlled Z home. Do not
        # disable XY, wait for released motors, or perform another XY home.
        # NOP is opcode 9 in the verified CPython 3.8 firmware; keep offsets.
        bc[252:288] = bytes((9, 0)) * 18
        return code.replace(co_code=bytes(bc), co_consts=tuple(values))

    def on_ready(self):
        import types
        try:
            if self.ready:
                return
            for name, expected in self.NATIVE_FILES.items():
                path = os.path.join("/usr/share/klipper/klippy/extras", name)
                with open(path, "rb") as f:
                    if hashlib.sha256(f.read()).hexdigest() != expected:
                        raise ValueError("Unreviewed native module: " + name)
            self.native = self.printer.lookup_object("gcode_macro_cmd")
            self.saved = self.printer.lookup_object("save_variables")
            native = self.native.cmd_START_PRINT
            fn = native.__func__
            if type(self.native.start_with_bedmesh_cal) is not bool:
                raise ValueError("Unexpected native mesh flag")
            # Exact existing dispatcher, not a replacement supplied by a third party.
            registered = self.gcode.ready_gcode_handlers.get("START_PRINT")
            if (not registered or not getattr(registered, "__closure__", None) or
                    not any(cell.cell_contents == native for cell in registered.__closure__)):
                raise ValueError("START_PRINT already overridden")
            if "KMAX_BED_MESH_MODE" in self.gcode.ready_gcode_handlers:
                raise ValueError("Bed mesh mode already registered")
            # Apply the same startup homing order in OFF, FULL and ADAPTIVE
            # modes without changing the native mesh selection logic.
            def bind_startup(code):
                clone = types.FunctionType(self.startup_home_code(code),
                                           fn.__globals__, fn.__name__,
                                           fn.__defaults__, fn.__closure__)
                return types.MethodType(clone, self.native)
            if hashlib.sha256(fn.__code__.co_code).hexdigest() != self.CODE_SHA:
                raise ValueError("Unreviewed START_PRINT bytecode")
            self.original = bind_startup(fn.__code__)
            self.variants = {}
            for adaptive in (False, True):
                code = self.patched_code(fn.__code__, adaptive)
                self.variants[adaptive] = bind_startup(code)
            # Validate any saved selection before intercepting startup.
            self.selection(self.reactor.monotonic())
            self.gcode.register_command("KMAX_BED_MESH_MODE", self.cmd_mode,
                                        desc="Save automatic native full/adaptive bed mesh mode")
            removed = self.gcode.register_command("START_PRINT", None)
            try:
                self.gcode.register_command("START_PRINT", self.start)
            except BaseException:
                self.gcode.register_command("START_PRINT", native)
                raise
            self.ready = True
            self.message = "Native startup mesh mode available"
            logging.info("ALLIANCE NATIVE BED MESH R1: startup selector active")
            logging.info("ALLIANCE STARTUP HOME R1 ACTIVE: explicit preheat XYZ home; native post-wipe Z home; XY retained")
        except Exception:
            self.ready = False
            self.message = "Native mesh selector unavailable; stock startup retained"
            logging.exception("ALLIANCE NATIVE BED MESH R1: initialization failed")

    def selection(self, eventtime):
        value = self.saved.get_status(eventtime)["variables"].get(self.KEY, [0, 1])
        if (type(value) is not list or len(value) != 2 or
                any(type(v) is not int or v not in (0, 1) for v in value)):
            raise ValueError("Invalid saved bed mesh selection")
        return bool(value[0]), bool(value[1])

    def idle(self, eventtime):
        def status(name):
            return self.printer.lookup_object(name).get_status(eventtime)
        try:
            return (self.ready and not self.busy and
                    status("webhooks").get("state") == "ready" and
                    status("print_stats").get("state") in ("standby", "complete", "cancelled") and
                    status("virtual_sdcard").get("is_active") is False and
                    status("pause_resume").get("is_paused") is False and
                    str(status("idle_timeout").get("state")).lower() in ("idle", "ready"))
        except Exception:
            return False

    def get_status(self, eventtime):
        enabled, adaptive = False, True
        valid = self.ready
        if valid:
            try:
                enabled, adaptive = self.selection(eventtime)
            except Exception:
                valid = False
        return dict(available=valid, can_edit=valid and self.idle(eventtime),
                    enabled=enabled, adaptive=adaptive, message=self.message)

    def cmd_mode(self, gcmd):
        if not self.idle(self.reactor.monotonic()):
            raise gcmd.error("Change automatic bed mesh mode only while idle")
        enabled = gcmd.get_int("ENABLE", minval=0, maxval=1)
        method = gcmd.get("METHOD").upper()
        if method not in ("FULL", "ADAPTIVE"):
            raise gcmd.error("Use METHOD=FULL or METHOD=ADAPTIVE")
        # Existing idle guard and saved-variable mechanism; no movement.
        self.gcode.run_script_from_command("_KMAX_IDLE")
        value = [enabled, int(method == "ADAPTIVE")]
        self.gcode.run_script_from_command("SAVE_VARIABLE VARIABLE=%s VALUE=[%d,%d]" %
                                           (self.KEY, value[0], value[1]))
        if self.selection(self.reactor.monotonic()) != tuple(map(bool, value)):
            raise gcmd.error("Bed mesh mode save did not read back")
        gcmd.respond_info("Automatic bed mesh: " + (method if enabled else "OFF"))

    def start(self, gcmd):
        enabled, adaptive = self.selection(self.reactor.monotonic())
        if self.busy:
            raise gcmd.error("Native START_PRINT already running")
        self.busy = True
        flag = self.native.start_with_bedmesh_cal
        try:
            mesh = self.native.bed_mesh.get_mesh()
            # Native adaptive ZMesh objects get an adaptive-<hex> name, but
            # are deliberately not stored in ProfileManager. Never reuse one.
            profiles = self.native.bed_mesh.get_status(self.reactor.monotonic()).get("profiles", {})
            name = mesh.get_profile_name() if mesh is not None else None
            transient = mesh is not None and (name is None or
                (isinstance(name, str) and name.startswith("adaptive-") and name not in profiles))
            if not enabled and (mesh is None or transient):
                if "default" not in profiles:
                    raise gcmd.error("No saved full mesh; calibrate the full bed or enable automatic mesh")
                self.gcode.run_script_from_command('BED_MESH_PROFILE LOAD="default"')
            elif transient:
                self.gcode.run_script_from_command("BED_MESH_CLEAR")
            # OFF: suppress only the native automatic mesh flag, not homing,
            # native cleaning, independent tilt logic, or manual calibration.
            self.native.start_with_bedmesh_cal = enabled
            logging.info("ALLIANCE NATIVE BED MESH R1: %s",
                         ("ADAPTIVE" if adaptive else "FULL") if enabled else "OFF")
            return (self.variants[adaptive] if enabled else self.original)(gcmd)
        finally:
            self.native.start_with_bedmesh_cal = flag
            self.busy = False

_alliance_bed_mesh_previous_init = Calibrator.__init__
def _alliance_bed_mesh_init(self, *args, **kwargs):
    _alliance_bed_mesh_previous_init(self, *args, **kwargs)
    try:
        _AllianceNativeBedMesh(self)
    except Exception:
        logging.exception("ALLIANCE NATIVE BED MESH R1: selector unavailable")
Calibrator.__init__ = _alliance_bed_mesh_init
# END ALLIANCE_NATIVE_BED_MESH_R1

# BEGIN ALLIANCE_SD_COMPLETION_CLEAR_R1
class _AllianceSDCompletionClear:
    """After successful native EOF, clear only the selected virtual SD job."""
    DELAY = 5.0
    CHECKS = (
        ("work_handler", "93dbeab0d13f0523dfa50543e5c2858715acd7c3ca644bb20fafcde03b553012"),
        ("do_resume", "fa54381a50f3920da714924d95602493953e36749fa6f4cd2a68e9659d808859"),
        ("_reset_file", "5ae10a5af7df6ba9853d4810d0d50aac623b538c83ecf740e0e0b434d7937837"),
    )
    STATS_CHECKS = (
        ("note_complete", "b80483670f39c7b2645edea0e372dffb1d5cf37a263dc818d31258fed8fe07b6"),
        ("reset", "f664c917d01135a210e0b1cdbdbf43264951a448f9a8c2f1fdf16245aa859efc"),
    )

    def __init__(self, cal):
        self.printer = cal.printer
        self.reactor = cal.reactor
        self.gcode = cal.gcode
        self.generation = 0
        self.printer.register_event_handler("klippy:ready", self.on_ready)

    def on_ready(self):
        try:
            sd = self.printer.lookup_object("virtual_sdcard")
            stats = self.printer.lookup_object("print_stats")
            if not self.matches(sd, self.CHECKS) or not self.matches(stats, self.STATS_CHECKS):
                raise ValueError("Unreviewed native SD completion/reset methods")
            if sd.print_stats is not stats or sd.is_active() or sd.current_file is not None:
                raise ValueError("Virtual SD not in expected startup state")
            self.install(sd, stats)
            logging.info("ALLIANCE SD COMPLETION CLEAR R1 ACTIVE: native successful EOF, 5s grace, no file deletion")
        except Exception:
            logging.exception("ALLIANCE SD COMPLETION CLEAR R1: native completion retained")

    @staticmethod
    def matches(obj, checks):
        return all(hashlib.sha256(getattr(obj, name).__code__.co_code).hexdigest() == digest
                   for name, digest in checks)

    def install(self, sd, stats):
        native = sd.work_handler
        self.sd, self.stats = sd, stats

        def work(eventtime):
            # Invalidate an older pending reset whenever another worker begins.
            self.generation += 1
            generation = self.generation
            try:
                selected = (stats.filename, sd.file_size) if sd.current_file is not None else None
            except Exception:
                selected = None
            result = native(eventtime)
            # Never replace or catch the native print operation itself.
            # Arm only after a complete, closed, nonzero native job.
            try:
                if (selected and selected[0] and selected[1] > 0 and
                        generation == self.generation and result == self.reactor.NEVER and
                        stats.state == "complete" and stats.filename == selected[0] and
                        sd.file_size == selected[1] and self.closed()):
                    identity = self.identity()
                    self.reactor.register_callback(
                        lambda when: self.clear(generation, identity, when),
                        self.reactor.monotonic() + self.DELAY)
            except Exception:
                logging.exception("ALLIANCE SD COMPLETION CLEAR R1: not scheduled; native completion retained")
            return result

        # Native do_resume obtains this callback from the instance for each job.
        sd.work_handler = work

    def closed(self):
        return (self.sd.current_file is None and self.sd.work_timer is None and
                self.sd.cmd_from_sd is False and self.sd.is_active() is False)

    def identity(self):
        return (self.stats.filename, self.sd.file_size, self.sd.file_position,
                self.stats.total_duration)

    def clear(self, generation, identity, eventtime):
        try:
            # Use the normal G-code serialization lock, then recheck the
            # completed job identity. A newly selected or resumed job wins.
            with self.gcode.get_mutex():
                now = self.reactor.monotonic()
                if (generation != self.generation or self.stats.state != "complete" or
                        not self.closed() or self.identity() != identity or
                        self.printer.lookup_object("webhooks").get_status(now).get("state") != "ready" or
                        self.printer.lookup_object("pause_resume").get_status(now).get("is_paused") is not False or
                        self.gcode.is_mcu_stop()):
                    return
                # This verified native routine resets file_position/file_size,
                # print_stats and the virtual_sdcard:reset_file event. It
                # never deletes a G-code file and cannot restart Klipper.
                self.sd._reset_file()
                logging.info("ALLIANCE SD COMPLETION CLEAR R1: %s cleared from active SD; stored G-code retained",
                             identity[0])
        except Exception:
            logging.exception("ALLIANCE SD COMPLETION CLEAR R1: reset unavailable; no restart requested")

_alliance_sd_completion_previous_init = Calibrator.__init__
def _alliance_sd_completion_init(self, *args, **kwargs):
    _alliance_sd_completion_previous_init(self, *args, **kwargs)
    try:
        _AllianceSDCompletionClear(self)
    except Exception:
        logging.exception("ALLIANCE SD COMPLETION CLEAR R1: unavailable")
Calibrator.__init__ = _alliance_sd_completion_init
# END ALLIANCE_SD_COMPLETION_CLEAR_R1
