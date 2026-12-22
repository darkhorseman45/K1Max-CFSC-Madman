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
        return {"running": self.running, "phase": self.phase,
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


# BEGIN CFSC_SILK_HANDOFF_GUARD_V1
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

def attach(ns, fingerprint):
    """Attach only to a validated native driver. Original module remains intact."""
    cls, action_cls, printer_cls = ns["MulticolorBoxController"], ns["BoxAction"], ns["PrinterAction"]
    fn = function_for_feed(action_cls.extrude_process, 4)
    factory_feed = feed_constant(fn)
    if fingerprint == "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5" and factory_feed == 6:
        logging.info("CFSC_HANDOFF_GUARD v1 available for active DXC silk profile")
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
        if load is not None and not load[1] and getattr(load[0], "box_action", None) is self:
            try:
                pos = load[0].cut_action.get_motor_pos_state()
            except Exception:
                logging.exception("CFS-C pre-feed: cutter position unavailable")
                raise ns["ActionError"]("cut home failed")
            if type(pos) is not int or pos != 1:
                logging.error("CFS-C pre-feed blocked: RIGHT=1 required, read %r", pos)
                raise ns["ActionError"]("cut home failed")
            load[1] = True
            logging.info("CFS-C pre-feed: cutter RIGHT=1 verified")
        cal = holder.get("cal")
        if cal is not None and getattr(cal.c, "box_action", None) is self:
            record = cal.profile.get("T%d%s" % (addr, num), {})
            if stage == 7 and not cal.running:
                if _cfsc_silk_handoff_guard(cal, self, addr, num, stage, ns["ActionError"]):
                    return cal.state_ok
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
