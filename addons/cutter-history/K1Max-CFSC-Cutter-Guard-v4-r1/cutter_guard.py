"""Alliance Electronics cutter home actuation, pullback telemetry and interrupted-cut recovery for the reviewed CFS-C driver.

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
        self.last_feed_poll = None
        self.fast_poll_checks = 0
        self.interrupted_cuts = 0
        self.interrupted_homes = 0
        self.last_cut_failure = ""
        self.positive_homes = 0
        self.native_right_returns = 0
        self.rewind_checks = 0
        self.load_failures = 0
        self.last_load_failure = ""
        self.last_pullback = None
        self.last_return_to_cutter = None
        self.home_done = False
        self.c.gcode.register_command("CFSC_CUTTER_STATUS", self.cmd_status)
        self.c.gcode.register_command("CFSC_CUTTER_VERIFY", self.cmd_verify)
        self.c.gcode.register_command("CFSC_CUTTER_MOVE", self.cmd_move)
        self.c.printer.add_object("cfsc_cutter_guard", self)
        logging.info("MADMAN CUTTER GUARD v4-r1 enabled; native positive RIGHT home, pullback telemetry, early load hold")

    def get_status(self, eventtime):
        return {"active": self.active, "fault": self.fault,
                "last_readback": self.last, "version": 4, "revision": 1,
                "positive_homes": self.positive_homes,
                "native_right_returns": self.native_right_returns,
                "rewind_checks": self.rewind_checks,
                "load_failures": self.load_failures,
                "last_load_failure": self.last_load_failure,
                "last_pullback": self.last_pullback,
                "last_return_to_cutter": self.last_return_to_cutter,
                "fast_poll_checks": self.fast_poll_checks,
                "interrupted_cuts": self.interrupted_cuts,
                "interrupted_homes": self.interrupted_homes,
                "last_cut_failure": self.last_cut_failure,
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
        self._path_clear()

    def _path_clear(self):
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
        if wanted == 1:
            self.c.reactor.pause(self.c.reactor.monotonic() + 0.50)
        pos = self._sample(wanted, context + " automatic recovery")
        self._recovery_clear()
        if wanted == 1 and self.active == "load":
            self.home_done = True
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

    def positive_home(self, context):
        """Command the native absolute mover before loading, even if RIGHT
        was already reported. Only an empty, connected, non-preloading
        path may receive this additional motion. No LEFT cycle is added.
        """
        self.check_latch()
        try:
            self._recovery_clear()
            self.verify(1, context + " initial endpoint", recover=True)
            # A verified RIGHT recovery just sent the actual command.
            # Do not command a second motion solely for the same check.
            if self.home_done:
                self._recovery_clear()
                return
            self._recovery_clear()
            self.c.reactor.pause(self.c.reactor.monotonic() + 0.10)
            self._recovery_clear()
            if self.read() != 1:
                raise ValueError("endpoint changed before positive home")
            logging.info("MADMAN CUTTER GUARD V4 HOME: native absolute RIGHT command; cutter/head clear; %s", context)
            result = self.native_move("RIGHT")
            if result != self.ok:
                raise ValueError("native absolute RIGHT status=%r" % result)
            # Outside the feed loop: a modest fixed settle before fresh reads.
            self.c.reactor.pause(self.c.reactor.monotonic() + 0.50)
            self._sample(1, context + " positive home settled")
            self._recovery_clear()
            self.home_done = True
            self.positive_homes += 1
            logging.info("MADMAN CUTTER GUARD V4 HOME VERIFIED: RIGHT; cutter/head clear; %s", context)
        except Exception as exc:
            if self.fault:
                raise
            self.fail("%s: %s" % (context, exc))

    def interrupted_load(self, addr, num, result):
        """Only observed terminal stage-5 status (0x0c) or an exception.
        Capture what happened without creating another motor operation.
        """
        self.check_latch()
        self.load_failures += 1
        status = "0x%02x" % result if type(result) is int else repr(result)
        context = "native load %s%s stage=5 status=%s" % (addr, num, status)
        values = []
        for label, reader in (
            ("endpoint", self.read),
            ("cutter", self.c.cut_action.get_filament_sensor_state),
            ("head", self.c.printer_action.get_filament_sensor_state),
        ):
            try:
                values.append("%s=%r" % (label, reader()))
            except Exception as exc:
                values.append("%s=unavailable(%s)" % (label, exc))
        self.last_load_failure = context + "; " + " ".join(values)
        logging.warning("MADMAN CUTTER GUARD V4 FIRST LOAD FAILURE: %s", self.last_load_failure)
        self.fail(self.last_load_failure + "; no automatic cut/re-feed")

    def snapshot_pullback(self, addr, num, before, after, result, phase="final_retraction"):
        # These are fresh wheel reads from the native method; no particular
        # displacement is asserted because the native return length varies.
        # Never add an independent motor command or infer a clear path from
        # wheel travel. The next load is independently gated by both sensors.
        record = {"slot": "%s%s" % (addr, num), "phase": phase,
                  "native_result": result if type(result) in (int, bool, str) else repr(result),
                  "wheel_before": before, "wheel_after": after,
                  "delta": None if before is None or after is None else after - before}
        if phase == "return_to_cutter":
            self.last_return_to_cutter = record
        else:
            self.last_pullback = record
        logging.info("MADMAN CUTTER GUARD V4 PULLBACK: %s", record)

    def wheel_read(self, addr):
        # Do not perturb the calibrator's measurement stream. No wheel
        # read is mandatory for normal native cutting/retraction.
        try:
            cal = self.c.printer.lookup_object("cfs_calibration")
            if cal.get_status(self.c.reactor.monotonic()).get("running"):
                return None
            import math
            val = float(self.c.box_action.get_measuring_wheel(addr))
            return val if math.isfinite(val) else None
        except Exception as exc:
            logging.warning("MADMAN CUTTER GUARD V4 wheel unavailable: %s", exc)
            return None

    def verify_repeat_poll(self, context):
        # Native stage 5 is polled while waiting for the head sensor. Keep two
        # fresh endpoint reads, but do not impose an additional settling delay
        # on consecutive polls with no intervening cutter command. Any mismatch
        # goes through the full V2 stable-readback/recovery path.
        self.check_latch()
        try:
            first = self.read()
            if first == 3:
                raise ValueError("both endpoint switches asserted")
            if first == 1:
                second = self.read()
                if second == 3:
                    raise ValueError("both endpoint switches asserted")
                if second == 1:
                    self.fast_poll_checks += 1
                    return
        except Exception as exc:
            self.fail("%s: %s" % (context, exc))
        self.verify(1, context + " repeat poll mismatch", recover=True)

    def interrupted_cut(self, addr, num, result):
        # Reviewed native code at lines 1730-1738 throws before commanding
        # RIGHT if stage 3 returns non-OK. Only the observed 0x1a failure
        # is eligible for an automatic empty-path cleanup. Do not turn the
        # error into success, repeat stage 3, or move with filament present.
        self.check_latch()
        self.interrupted_cuts += 1
        status_text = ("0x%02x" % result) if type(result) is int else repr(result)
        context = "native cut feed %s%s stage=3 status=%s" % (addr, num, status_text)
        self.last_cut_failure = context
        logging.warning("MADMAN CUTTER GUARD INTERRUPTED: %s", context)
        if type(result) is not int or result != 0x1a or self.active != "unload":
            self.fail(context + "; unqualified failure; no recovery movement")
        try:
            self._recovery_clear()
            self.verify(1, context + " interrupted cut return RIGHT", recover=True)
            self._recovery_clear()
        except Exception as exc:
            if self.fault:
                raise
            self.fail(context + "; no further feed: " + str(exc))
        self.interrupted_homes += 1
        logging.warning("MADMAN CUTTER GUARD INTERRUPTED HOME VERIFIED: %s; preserving native failure for normal retry", context)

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
        gcmd.respond_info("Cutter position=%d (RIGHT=1 LEFT=2 neither=0 both=3); cutter filament=%s; head filament=%s; latch=%s; recoveries=%d/%d; positive homes=%d; native RIGHT returns=%d; rewind checks=%d; initial load failures=%d" %
                          (pos, cut, head, self.fault or "clear", self.recovery_successes, self.recovery_attempts, self.positive_homes, self.native_right_returns, self.rewind_checks, self.load_failures))
        if self.last_return_to_cutter is not None:
            gcmd.respond_info("V4 last return to cutter: %s" % self.last_return_to_cutter)
        if self.last_pullback is not None:
            gcmd.respond_info("V4 last final pullback: %s" % self.last_pullback)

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
        g.last_feed_poll = None
        g.home_done = False
        try:
            # Before *either* native operation, the home endpoint must be
            # confirmed. This also closes the V2 gap where native load could
            # itself command home with a partly occupied path.
            if op == "load":
                g.positive_home("before native load")
            else:
                g.verify(1, "before native " + op, recover=True)
            result = fn(self, *args, **kwargs)
            g.verify(1, "after native " + op, recover=True)
            if op == "unload":
                try:
                    g._path_clear()
                except Exception as exc:
                    g.fail("after native unload; pullback not confirmed: %s" % exc)
                logging.info("MADMAN CUTTER GUARD V4 PULLBACK VERIFIED: cutter/head sensors clear; RIGHT verified")
            return result
        finally:
            g.last_feed_poll = None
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
            context = "before filament feed %s%s stage=%s" % (addr, num, stage)
            repeat = (stage == 5 and g.last_feed_poll == (addr, num))
            g.last_feed_poll = None
            if repeat:
                g.verify_repeat_poll(context)
            else:
                g.verify(1, context, recover=True)
        try:
            result = orig_feed(self, addr, num, stage)
        except Exception as exc:
            if g and g.active == "load" and stage == 5:
                g.interrupted_load(addr, num, exc)
            raise
        # 0x0c is the terminal stage-5 failure documented in Tony's log;
        # do not reinterpret other native stage results or poll statuses.
        if g and g.active == "load" and stage == 5 and type(result) is int and result == 0x0c and result != ok:
            g.interrupted_load(addr, num, result)
        if g and stage == 5 and result == ok:
            g.last_feed_poll = (addr, num)
        return result

    def return_to_cut(self, addr, num, stage):
        g = active(self, "box_action")
        if g:
            g.last_feed_poll = None
            if stage not in (1, 3):
                g.fail("unreviewed native cutter feed stage %s" % stage)
            g.verify(2 if stage == 3 else 1, "before native cutter feed stage=%s" % stage, recover=True)
        before = g.wheel_read(addr) if g and stage == 1 else None
        try:
            result = orig_return(self, addr, num, stage)
        except Exception as exc:
            if g and stage == 3:
                g.fail("native cut feed stage=3 exception: %s; no further feed" % exc)
            raise
        if g and stage == 1:
            g.snapshot_pullback(addr, num, before, g.wheel_read(addr), result, "return_to_cutter")
        if g and stage == 3 and result != ok:
            g.interrupted_cut(addr, num, result)
        # Preserve the original native status, including 0x1a, so the native
        # controller owns retry/pause and does not pretend the cut succeeded.
        return result

    def retrude(self, addr, num, trigger):
        g = active(self, "box_action")
        if g:
            g.last_feed_poll = None
            g.verify(1, "before native retract %s" % trigger, recover=True)
            g.rewind_checks += 1
            logging.info("MADMAN CUTTER GUARD V4 REWIND: RIGHT verified before native retract %s%s %s", addr, num, trigger)
        # BUFFER calls are repeated firmware status/rewind polls. Sampling
        # the measuring wheel twice on each poll is unnecessary and risks
        # disturbing the timing. Only instrument the final MATERIAL rewind.
        if not g or trigger != "MATERIAL":
            return orig_retrude(self, addr, num, trigger)
        before = g.wheel_read(addr)
        result = orig_retrude(self, addr, num, trigger)
        after = g.wheel_read(addr)
        g.snapshot_pullback(addr, num, before, after, result)
        return result

    def cut(self, stage):
        g = active(self, "cut_action")
        if g:
            g.last_feed_poll = None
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
            if stage == 2:
                # This is the native RIGHT return after the cutting stroke.
                # Permit mechanical settling before the CFSC rewind. Never
                # issue an extra stroke into an occupied path.
                g.c.reactor.pause(g.c.reactor.monotonic() + 0.50)
            g.verify(2 if stage == 1 else 1, "after native cut stage=%s" % stage, recover=True)
            if stage == 2:
                g.native_right_returns += 1
                logging.info("MADMAN CUTTER GUARD V4 CUT RETURN VERIFIED: native RIGHT settled before rewind")
        return result

    def move(self, trigger):
        g = active(self, "cut_action")
        if g:
            g.last_feed_poll = None
            if trigger != "RIGHT" or g.active != "load":
                g.fail("unreviewed native target %s in %s" % (trigger, g.active))
            # A new explicit native request must not be silently replaced
            # with an endpoint read. It must be qualified as empty first.
            # Mark the earlier home stale; positive_home issues a fresh
            # native RIGHT or a single qualified mismatch correction.
            g.home_done = False
            g.positive_home("native requested absolute RIGHT")
            return ok
        return orig_move(self, trigger)

    controller.__init__ = init
    controller.extrude_material = load
    controller.retrude_material = unload
    controller.Tn_action = tool_change
    box.extrude_process = feed
    box.cfs_c_box_retrude_process = return_to_cut
    box.retrude_process = retrude
    cutter.cfs_c_cut_retrude_process = cut
    cutter.motor_move_process = move
