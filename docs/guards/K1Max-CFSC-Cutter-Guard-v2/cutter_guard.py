"""Madman cutter endpoint verification for reviewed CFS-C driver only.

This file is appended to the existing calibration addon. No CAN frames are
generated directly; all actions use the native CutAction/BoxAction methods.
"""
_MADMAN_CUTTER_FINGERPRINT = "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5"

class _MadmanEndpointMismatch(ValueError):
    """A stable, valid but incorrect endpoint. Other faults never retry."""
    def __init__(self, wanted, observed):
        self.observed = observed
        super().__init__("expected %d; stable readback=%d" % (wanted, observed))


class _MadmanCutterGuard:
    def __init__(self, controller, error_type, state_ok, native_move):
        self.c = controller
        self.error = error_type
        self.ok = state_ok
        self.native_move = native_move
        self.in_tool_change = False
        self.recovery_used = False
        self.recovery_attempts = 0
        self.recovery_successes = 0
        self.last_recovery = ""
        self.active = None
        self.fault = ""
        self.last = None
        self.c.gcode.register_command("CFSC_CUTTER_STATUS", self.cmd_status)
        self.c.gcode.register_command("CFSC_CUTTER_VERIFY", self.cmd_verify)
        self.c.gcode.register_command("CFSC_CUTTER_MOVE", self.cmd_move)
        self.c.printer.add_object("cfsc_cutter_guard", self)
        logging.info("MADMAN CUTTER GUARD v2 enabled; one qualified automatic endpoint recovery per tool change")

    def get_status(self, eventtime):
        return {"active": self.active, "fault": self.fault,
                "last_readback": self.last, "version": 2,
                "in_tool_change": self.in_tool_change, "recovery_used": self.recovery_used,
                "recovery_attempts": self.recovery_attempts,
                "recovery_successes": self.recovery_successes,
                "last_recovery": self.last_recovery}

    def fail(self, reason):
        if not self.fault:
            self.fault = reason
        logging.error("MADMAN CUTTER GUARD HOLD: %s", self.fault)
        raise self.error("cut home failed: MADMAN CUTTER GUARD: " + self.fault)

    def check_latch(self):
        if self.fault:
            self.fail(self.fault)

    def read(self):
        pos = self.c.cut_action.get_motor_pos_state()
        self.last = pos
        if type(pos) is not int or pos not in (0, 1, 2, 3):
            raise ValueError("invalid position readback %r" % (pos,))
        return pos

    def _sample(self, wanted, context):
        # Only two consecutive fresh matching reports prove an endpoint.
        stable = 0
        readings = []
        for i in range(5):
            pos = self.read()
            if pos == 3:
                raise ValueError("both endpoint switches asserted")
            readings.append(pos)
            stable = stable + 1 if pos == wanted else 0
            if stable == 2:
                logging.info("MADMAN CUTTER GUARD: %s verified endpoint=%d", context, wanted)
                return pos
            if i != 4:
                self.c.reactor.pause(self.c.reactor.monotonic() + 0.10)
        # Only a stable wrong position qualifies; transient/oscillating
        # sensor results cannot authorize an extra motion.
        if len(readings) == 5 and readings[-3:] == [readings[-1]] * 3 and readings[-1] != wanted:
            raise _MadmanEndpointMismatch(wanted, readings[-1])
        raise ValueError("endpoint not stable: expected %d; readings=%r" % (wanted, readings))

    def _recovery_clear(self):
        self.check_latch()
        if self.active not in ("load", "unload"):
            raise ValueError("no active native filament operation")
        box = self.c.get_status(self.c.reactor.monotonic())
        if (box.get("enable") != 1 or box.get("state") != "connect"
                or box.get("cutter_state") != "connect"
                or box.get("is_preloading") is not False
                or not isinstance(box.get("preloading_nums"), dict)
                or any(v not in (0, "0") for v in box["preloading_nums"].values())):
            raise ValueError("CFS-C not connected or preloading")
        # Fresh native sensor queries, not cached object readings. A five-way
        # sensor upstream may legitimately contain the selected filament
        # during return-to-cut; the cutter and DXC must both be clear here.
        cut = self.c.cut_action.get_filament_sensor_state()
        head = self.c.printer_action.get_filament_sensor_state()
        if type(cut) not in (bool, int) or type(head) not in (bool, int) or cut != 0 or head != 0:
            raise ValueError("cutter/head path not confirmed clear (cutter=%r head=%r)" % (cut, head))

    def _recover(self, wanted, observed, context):
        self.check_latch()
        if self.recovery_used:
            raise ValueError("automatic recovery budget already used")
        # Never move a blade based only on a failed ACK, a CAN error, both
        # switches, or a changing position. The original move/operation is
        # synchronous and this code is reached only at a checked boundary.
        self._recovery_clear()
        self.c.reactor.pause(self.c.reactor.monotonic() + 0.10)
        self._recovery_clear()
        now = self.read()
        if now == wanted:
            return self._sample(wanted, context + " late settling")
        if now != observed or now not in (0, 1, 2):
            raise ValueError("endpoint changed during recovery qualification")
        self.recovery_used = True
        self.recovery_attempts += 1
        name = "RIGHT" if wanted == 1 else "LEFT"
        self.last_recovery = "attempting %s: %s" % (name, context)
        logging.warning("MADMAN CUTTER GUARD RECOVERY: %s; observed=%d; both filament sensors clear", self.last_recovery, observed)
        # Call the reviewed native absolute mover exactly once. Do not
        # toggle, repeat the cutting stage, or recursively enter the guard.
        result = self.native_move(name)
        if result != self.ok:
            raise ValueError("recovery native %s status=%r" % (name, result))
        pos = self._sample(wanted, context + " automatic recovery")
        self._recovery_clear()
        self.recovery_successes += 1
        self.last_recovery = "verified %s: %s" % (name, context)
        logging.info("MADMAN CUTTER GUARD RECOVERED: %s; continuing native sequence", self.last_recovery)
        return pos

    def verify(self, wanted, context, latch=True, recover=False):
        try:
            try:
                return self._sample(wanted, context)
            except _MadmanEndpointMismatch as exc:
                if not recover:
                    raise
                return self._recover(wanted, exc.observed, context)
        except Exception as exc:
            reason = "%s: %s" % (context, exc)
            if recover:
                self.last_recovery = "held: " + reason
            if latch:
                self.fail(reason)
            raise self.error(reason)

    def command_position(self, gcmd):
        name = gcmd.get("POSITION", "RIGHT").upper()
        if name not in ("RIGHT", "LEFT"):
            raise gcmd.error("POSITION must be RIGHT or LEFT")
        return name, 1 if name == "RIGHT" else 2

    def cmd_status(self, gcmd):
        try:
            pos = self.read()
            cut = self.c.cut_action.get_filament_sensor_state()
            head = self.c.printer_action.get_filament_sensor_state()
        except Exception as exc:
            raise gcmd.error("Cutter status unavailable: %s" % exc)
        gcmd.respond_info("Cutter position=%d (RIGHT=1 LEFT=2 neither=0 both=3); cutter filament=%s; head filament=%s; latch=%s; recoveries=%d/%d" %
                          (pos, cut, head, self.fault or "clear", self.recovery_successes, self.recovery_attempts))

    def cmd_verify(self, gcmd):
        name, target = self.command_position(gcmd)
        try:
            self.verify(target, "explicit " + name, latch=False)
        except Exception as exc:
            raise gcmd.error(str(exc))
        gcmd.respond_info("Cutter %s endpoint verified; no motion commanded. Latch: %s" %
                          (name, self.fault or "clear"))

    def require_idle_empty(self):
        if self.active is not None:
            raise ValueError("native filament operation in progress")
        now = self.c.reactor.monotonic()
        printer = self.c.printer
        def status(name):
            return printer.lookup_object(name).get_status(now)
        if (status("print_stats").get("state") not in ("standby", "complete", "cancelled")
                or status("virtual_sdcard").get("is_active") is not False
                or str(status("idle_timeout").get("state")).lower() not in ("idle", "ready")
                or status("pause_resume").get("is_paused") is not False
                or status("cfs_calibration").get("running") is not False):
            raise ValueError("printer must be idle, not paused or calibrating")
        box = self.c.get_status(now)
        if (box.get("enable") != 1 or box.get("state") != "connect"
                or box.get("cutter_state") != "connect"
                or box.get("is_preloading") is not False
                or not isinstance(box.get("preloading_nums"), dict)
                or any(v not in (0, "0") for v in box["preloading_nums"].values())):
            raise ValueError("CFS-C not connected or preloading")
        for i in range(1, 5):
            unit = box.get("T%d" % i, {})
            if unit.get("state") == "connect" and unit.get("five_way_sensor") != 0:
                raise ValueError("five-way path not empty")
        cut = self.c.cut_action.get_filament_sensor_state()
        head = self.c.printer_action.get_filament_sensor_state()
        if cut not in (0, False) or head not in (0, False):
            raise ValueError("both cutter and DXC filament sensors must be clear")
        if self.read() == 3:
            raise ValueError("both cutter endpoint switches asserted")

    def cmd_move(self, gcmd):
        name, target = self.command_position(gcmd)
        try:
            self.require_idle_empty()
        except Exception as exc:
            raise gcmd.error("Cutter move blocked: %s" % exc)
        try:
            result = self.c.cut_action.motor_move_process(name)
            if result != self.ok:
                self.fail("manual %s native status %r" % (name, result))
            self.verify(target, "manual absolute " + name)
        except Exception as exc:
            if not self.fault:
                self.fault = "manual move: %s" % exc
            raise gcmd.error(self.fault)
        if target == 1:
            self.fault = ""
        gcmd.respond_info("Cutter %s endpoint verified; latch=%s" %
                          (name, self.fault or "clear"))


def _madman_attach_cutter_guard(ns, fingerprint):
    if fingerprint != _MADMAN_CUTTER_FINGERPRINT:
        raise ValueError("Unsupported native cutter driver fingerprint")
    controller = ns["MulticolorBoxController"]
    box = ns["BoxAction"]
    cutter = ns["CutAction"]
    error, ok = ns["ActionError"], ns["STATE_OK"]
    orig_init = controller.__init__
    orig_load = controller.extrude_material
    orig_unload = controller.retrude_material
    orig_tool_change = controller.Tn_action
    orig_feed = box.extrude_process  # existing calibrated/silk dispatch kept
    orig_return = box.cfs_c_box_retrude_process
    orig_retrude = box.retrude_process
    orig_cut = cutter.cfs_c_cut_retrude_process
    orig_move = cutter.motor_move_process
    holder = {}

    def init(self, *args, **kwargs):
        orig_init(self, *args, **kwargs)
        # If registering commands fails, don't silently leave users thinking
        # that the guard is loaded. No motor operations during construction.
        holder["guard"] = _MadmanCutterGuard(self, error, ok, lambda trigger: orig_move(self.cut_action, trigger))

    def run(self, op, fn, args, kwargs):
        g = holder.get("guard")
        if g is None or g.c is not self:
            raise error("cut home failed: MADMAN cutter guard not initialized")
        g.check_latch()
        if g.active is not None:
            g.fail("overlapping native operations")
        if not g.in_tool_change:
            g.recovery_used = False
        g.active = op
        try:
            if op == "unload":
                g.verify(1, "before native unload", recover=True)
            return fn(self, *args, **kwargs)
        finally:
            g.active = None

    def load(self, *args, **kwargs):
        return run(self, "load", orig_load, args, kwargs)
    def unload(self, *args, **kwargs):
        return run(self, "unload", orig_unload, args, kwargs)

    def tool_change(self, *args, **kwargs):
        g = holder.get("guard")
        if g is None or g.c is not self:
            raise error("cut home failed: MADMAN cutter guard not initialized")
        g.check_latch()
        if g.in_tool_change or g.active is not None:
            g.fail("overlapping native tool changes")
        g.in_tool_change = True
        g.recovery_used = False
        try:
            return orig_tool_change(self, *args, **kwargs)
        finally:
            g.in_tool_change = False

    def active(self, attr):
        g = holder.get("guard")
        if g is not None and g.active is not None and getattr(g.c, attr) is self:
            g.check_latch()
            return g

    def feed(self, addr, num, stage):
        g = active(self, "box_action")
        if g:
            g.verify(1, "before filament feed %s%s stage=%s" % (addr, num, stage), recover=True)
        return orig_feed(self, addr, num, stage)

    def return_to_cut(self, addr, num, stage):
        g = active(self, "box_action")
        if g:
            if stage not in (1, 3):
                g.fail("unreviewed native cutter feed stage %s" % stage)
            g.verify(2 if stage == 3 else 1, "before native cutter feed stage=%s" % stage, recover=True)
        return orig_return(self, addr, num, stage)

    def retrude(self, addr, num, trigger):
        g = active(self, "box_action")
        if g:
            g.verify(1, "before native retract %s" % trigger, recover=True)
        return orig_retrude(self, addr, num, trigger)

    def cut(self, stage):
        g = active(self, "cut_action")
        if g and stage not in (1, 2):
            g.fail("unreviewed native cutter stage %s" % stage)
        try:
            result = orig_cut(self, stage)
        except Exception as exc:
            if g:
                g.fail("native cutter stage %s exception: %s" % (stage, exc))
            raise
        if g:
            if result != ok:
                g.fail("native cutter stage %s status=%r" % (stage, result))
            g.verify(2 if stage == 1 else 1, "after native cut stage=%s" % stage, recover=True)
        return result

    def move(self, trigger):
        g = active(self, "cut_action")
        if g and trigger not in ("RIGHT", "LEFT"):
            g.fail("unreviewed native target %s" % trigger)
        try:
            result = orig_move(self, trigger)
        except Exception as exc:
            if g:
                g.fail("native absolute move exception: %s" % exc)
            raise
        if g:
            if result != ok:
                g.fail("native absolute move %s status=%r" % (trigger, result))
            g.verify(1 if trigger == "RIGHT" else 2, "after native absolute " + trigger, recover=True)
        return result

    controller.__init__ = init
    controller.extrude_material = load
    controller.retrude_material = unload
    controller.Tn_action = tool_change
    box.extrude_process = feed
    box.cfs_c_box_retrude_process = return_to_cut
    box.retrude_process = retrude
    cutter.cfs_c_cut_retrude_process = cut
    cutter.motor_move_process = move
