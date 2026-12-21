"""Alliance Electronics V5: native movements, minimal endpoint interlock.
No automatic recovery, forced homing, polling loops, sleeps, or wheel queries.
All native motor operations and return codes are preserved on the success path.
"""
_MADMAN_CUTTER_FINGERPRINT = "4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5"


class _MadmanCutterGuard:
    def __init__(self, controller, error_type, state_ok):
        self.c, self.error, self.ok = controller, error_type, state_ok
        self.active = None
        self.in_tool_change = False
        self.fault = ""
        self.last = None
        self.feed_checked = False
        self.buffer_checked = False
        self.native_right_returns = 0
        self.rewind_checks = 0
        self.load_failures = 0
        self.interrupted_cuts = 0
        self.last_load_failure = ""
        self.last_cut_failure = ""
        self.c.gcode.register_command("CFSC_CUTTER_STATUS", self.cmd_status)
        self.c.gcode.register_command("CFSC_CUTTER_VERIFY", self.cmd_verify)
        self.c.gcode.register_command("CFSC_CUTTER_MOVE", self.cmd_move)
        self.c.printer.add_object("cfsc_cutter_guard", self)
        logging.info("ALLIANCE CUTTER V5: native sequence; one-shot endpoint checks; no extra moves")

    def get_status(self, eventtime):
        return {"version": 5, "revision": 0, "active": self.active,
                "fault": self.fault, "last_readback": self.last,
                "native_right_returns": self.native_right_returns,
                "rewind_checks": self.rewind_checks,
                "load_failures": self.load_failures,
                "last_load_failure": self.last_load_failure,
                "interrupted_cuts": self.interrupted_cuts,
                "last_cut_failure": self.last_cut_failure,
                "in_tool_change": self.in_tool_change,
                "positive_homes": 0, "fast_poll_checks": 0,
                "recovery_attempts": 0, "recovery_successes": 0}

    def fail(self, reason):
        if not self.fault:
            self.fault = reason
            logging.error("ALLIANCE CUTTER V5 HOLD: %s", reason)
        raise self.error("cut home failed: ALLIANCE CUTTER V5: " + self.fault)

    def check_latch(self):
        if self.fault:
            self.fail(self.fault)

    def read(self):
        pos = self.c.cut_action.get_motor_pos_state()
        self.last = pos
        if type(pos) is not int or pos not in (0, 1, 2, 3):
            raise ValueError("invalid endpoint %r" % (pos,))
        return pos

    def verify(self, wanted, context, latch=True):
        try:
            pos = self.read()
            if pos != wanted:
                raise ValueError("expected %d, read %d" % (wanted, pos))
            return pos
        except Exception as exc:
            message = "%s: %s" % (context, exc)
            if latch:
                self.fail(message)
            raise self.error(message)

    def interrupted_load(self, addr, num, result):
        self.load_failures += 1
        self.last_load_failure = "native load %s%s stage=5 status=%r" % (addr, num, result)
        # A terminal load fault is not a cutter fault. Do not allow a
        # subsequent native cut retry into the partly occupied path.
        self.fail(self.last_load_failure + "; native load failed; no automatic cut/re-feed")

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
        gcmd.respond_info("Cutter position=%d (RIGHT=1 LEFT=2 neither=0 both=3); cutter filament=%s; head filament=%s; latch=%s; native RIGHT returns=%d; initial load failures=%d" %
                          (pos, cut, head, self.fault or "clear", self.native_right_returns, self.load_failures))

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
    controller, box, cutter = ns["MulticolorBoxController"], ns["BoxAction"], ns["CutAction"]
    error, ok = ns["ActionError"], ns["STATE_OK"]
    orig_init, orig_load, orig_unload = controller.__init__, controller.extrude_material, controller.retrude_material
    orig_tool_change = controller.Tn_action
    orig_feed = box.extrude_process  # preserve existing calibration and DXC handoff
    orig_return, orig_retrude = box.cfs_c_box_retrude_process, box.retrude_process
    orig_cut, orig_move = cutter.cfs_c_cut_retrude_process, cutter.motor_move_process
    holder = {}

    def init(self, *args, **kwargs):
        orig_init(self, *args, **kwargs)
        holder["guard"] = _MadmanCutterGuard(self, error, ok)

    def guard(self):
        g = holder.get("guard")
        if g is None or g.c is not self:
            raise error("cut home failed: ALLIANCE CUTTER V5 not initialized")
        g.check_latch()
        return g

    def run(self, op, fn, args, kwargs):
        g = guard(self)
        if g.active is not None:
            g.fail("overlapping native operations")
        g.active, g.feed_checked, g.buffer_checked = op, False, False
        try:
            # No pre-operation forced home, no post-operation extra move.
            return fn(self, *args, **kwargs)
        finally:
            g.active = None

    def load(self, *args, **kwargs):
        return run(self, "load", orig_load, args, kwargs)

    def unload(self, *args, **kwargs):
        return run(self, "unload", orig_unload, args, kwargs)

    def tool_change(self, *args, **kwargs):
        g = guard(self)
        if g.in_tool_change or g.active is not None:
            g.fail("overlapping native operations")
        g.in_tool_change = True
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
        if g and not g.feed_checked:
            g.verify(1, "before first native feed")
            g.feed_checked = True
        # No endpoint queries in the repeated head-sensor feed loop.
        try:
            result = orig_feed(self, addr, num, stage)
        except Exception as exc:
            if g and stage == 5:
                g.interrupted_load(addr, num, exc)
            raise
        if g and stage == 5 and type(result) is int and result == 0x0c and result != ok:
            g.interrupted_load(addr, num, result)
        return result

    def return_to_cut(self, addr, num, stage):
        g = active(self, "box_action")
        if g and stage == 1:
            g.verify(1, "before native return to cutter")
        # Stage 3 is the stock short feed into the cutting position.
        # LEFT has just been verified after the native stage-1 move;
        # do not insert another move or poll into that sequence.
        try:
            result = orig_return(self, addr, num, stage)
        except Exception as exc:
            if g and stage == 3:
                g.interrupted_cuts += 1
                g.last_cut_failure = "native cut feed stage=3 exception: %s" % exc
                g.fail(g.last_cut_failure)
            raise
        if g and stage == 3 and result != ok:
            g.interrupted_cuts += 1
            g.last_cut_failure = "native cut feed %s%s stage=3 status=%r" % (addr, num, result)
            g.fail(g.last_cut_failure)
        return result

    def retrude(self, addr, num, trigger):
        g = active(self, "box_action")
        if g and (trigger == "MATERIAL" or not g.buffer_checked):
            g.verify(1, "before native rewind " + str(trigger))
            g.rewind_checks += 1
            if trigger == "BUFFER":
                g.buffer_checked = True
        return orig_retrude(self, addr, num, trigger)

    def cut(self, stage):
        g = active(self, "cut_action")
        if g and stage not in (1, 2):
            g.fail("unreviewed native cutter stage %r" % stage)
        try:
            result = orig_cut(self, stage)
        except Exception as exc:
            if g:
                g.fail("native cutter stage %s exception: %s" % (stage, exc))
            raise
        if g:
            if result != ok:
                g.fail("native cutter stage %s status=%r" % (stage, result))
            # Exactly one native operation, followed by one readback.
            g.verify(2 if stage == 1 else 1, "after native cutter stage=%s" % stage)
            g.feed_checked = False
            g.buffer_checked = False
            if stage == 2:
                g.native_right_returns += 1
            logging.info("ALLIANCE CUTTER V5: native %s verified", "LEFT" if stage == 1 else "RIGHT")
        return result

    def move(self, trigger):
        g = active(self, "cut_action")
        # Pass through the original native movement, never replace it
        # with a forced home, synthetic ACK or additional movement.
        try:
            result = orig_move(self, trigger)
        except Exception as exc:
            if g:
                g.fail("native move %s exception: %s" % (trigger, exc))
            raise
        if g:
            if result != ok:
                g.fail("native move %s status=%r" % (trigger, result))
            if trigger in ("RIGHT", "LEFT"):
                g.verify(1 if trigger == "RIGHT" else 2, "native requested " + trigger)
            g.feed_checked = False
            g.buffer_checked = False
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
