import logging
import unittest
from pathlib import Path
from types import SimpleNamespace
import install
import cutter_guard as guard
guard.logging = logging
class Error(Exception): pass
class Gcode:
    def __init__(self): self.commands = {}
    def register_command(self, name, callback): self.commands[name] = callback
class Reactor:
    now = 0
    def monotonic(self): return self.now
    def pause(self, until): self.now = until
class Printer:
    def __init__(self): self.objects = {}
    def add_object(self, name, obj): self.objects[name] = obj
    def lookup_object(self, name): return self.objects[name]
class Tests(unittest.TestCase):
    def setup_controller(self):
        class Box:
            def __init__(self):
                self.calls = []; self.stage3_result = 0; self.stage3_callback = None
                self.stage5_result = 0; self.stage5_callback = None
                self.wheel = 100.0
            def extrude_process(self, addr, num, stage):
                self.calls.append(("feed", stage))
                if stage == 5:
                    if self.stage5_callback: self.stage5_callback()
                    if isinstance(self.stage5_result, Exception):
                        raise self.stage5_result
                    return self.stage5_result
                return 0
            def get_measuring_wheel(self, addr):
                return self.wheel
            def cfs_c_box_retrude_process(self, addr, num, stage):
                self.calls.append(("return",stage))
                if stage == 1:
                    self.wheel += 35.0
                if stage == 3:
                    if self.stage3_callback: self.stage3_callback()
                    return self.stage3_result
                return 0
            def retrude_process(self, addr, num, trigger):
                self.calls.append(("retract",trigger))
                self.wheel += 150.0
                return 0
        class Cut:
            def __init__(self): self.pos = 1; self.moves = []; self.fail_move = False; self.stick = False; self.stick_stage = False; self.reads = []; self.filament = 0; self.right_times = []
            def get_motor_pos_state(self):
                if self.reads:
                    x = self.reads.pop(0)
                    if isinstance(x, Exception): raise x
                    return x
                return self.pos
            def get_filament_sensor_state(self): return self.filament
            def motor_move_process(self, trigger):
                self.moves.append(trigger)
                if self.fail_move: return 26
                if not self.stick: self.pos = 1 if trigger == "RIGHT" else 2
                return 0
            def cfs_c_cut_retrude_process(self, stage):
                trigger = "LEFT" if stage == 1 else "RIGHT"
                self.moves.append(trigger)
                if stage == 2:
                    self.right_times.append(self.reactor.monotonic())
                if self.fail_move: return 26
                if not (self.stick or self.stick_stage): self.pos = 1 if stage == 2 else 2
                return 0
        class Ctrl:
            def __init__(self):
                self.gcode, self.reactor, self.printer = Gcode(), Reactor(), Printer()
                self.box_action, self.cut_action = Box(), Cut()
                self.cut_action.reactor = self.reactor
                self.printer_action = SimpleNamespace(get_filament_sensor_state=lambda: False)
                self.native_load_calls = 0
            def Tn_action(self, tnn):
                self.retrude_material()
                return self.extrude_material(tnn)
            def extrude_material(self, tnn):
                self.native_load_calls += 1
                if self.cut_action.get_motor_pos_state() == 2:
                    self.cut_action.motor_move_process("RIGHT")
                self.box_action.extrude_process(1, "A", stage=0)
                status = self.box_action.extrude_process(1, "A", stage=5)
                if status != 0: raise Error("feeding into pointer sensor failed")
                return "loaded"
            def retrude_material(self):
                self.box_action.cfs_c_box_retrude_process(1, "A", 1)
                self.cut_action.cfs_c_cut_retrude_process(1)
                result = self.box_action.cfs_c_box_retrude_process(1, "A", 3)
                if result != 0: raise Error("send material to cut failed")
                self.cut_action.cfs_c_cut_retrude_process(2)
                self.box_action.retrude_process(1, "A", "MATERIAL")
                self.cut_action.cfs_c_cut_retrude_process(1)
                self.cut_action.cfs_c_cut_retrude_process(2)
                return "unloaded"
            def get_status(self, now):
                return {"state":"connect","cutter_state":"connect","enable":1,"is_preloading":False,
                        "preloading_nums":{"1":0},"T1":{"state":"connect","five_way_sensor":0}}
        guard._madman_attach_cutter_guard({"MulticolorBoxController":Ctrl,"BoxAction":Box,"CutAction":Cut,
                                           "ActionError":Error,"STATE_OK":0},guard._MADMAN_CUTTER_FINGERPRINT)
        c = Ctrl()
        for name, values in {"print_stats":{"state":"standby"}, "virtual_sdcard":{"is_active":False},
                             "idle_timeout":{"state":"Idle"},"pause_resume":{"is_paused":False},
                             "cfs_calibration":{"running":False}}.items():
            c.printer.objects[name] = SimpleNamespace(get_status=lambda now, v=values:v)
        self.c = c
        self.g = c.printer.objects["cfsc_cutter_guard"]
    def setUp(self): self.setup_controller()
    def test_normal(self):
        self.assertEqual(self.c.retrude_material(),"unloaded")
        self.assertEqual(self.c.cut_action.moves,["LEFT","RIGHT","LEFT","RIGHT"])
        self.assertEqual(self.c.extrude_material("T1B"),"loaded")
        self.assertEqual(self.c.cut_action.moves, ["LEFT","RIGHT","LEFT","RIGHT","RIGHT"])
        self.assertEqual(self.g.positive_homes, 1)
        self.assertEqual(self.g.last_pullback["delta"], 150.0)
        self.assertEqual(self.g.last_return_to_cutter["delta"], 35.0)
        self.assertEqual(self.c.box_action.calls,[("return",1),("return",3),("retract","MATERIAL"),("feed",0),("feed",5)])
        self.assertEqual(self.g.fault,"")
    def test_failed_recovery_latches(self):
        self.c.cut_action.pos = 0
        self.c.cut_action.stick = True
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.box_action.calls,[])
        self.assertTrue(self.g.fault)
        self.c.cut_action.pos = 1
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.native_load_calls,0)
        self.assertEqual(self.c.cut_action.moves, ["RIGHT"])
        self.assertEqual(self.g.recovery_attempts, 1)
        self.assertEqual(self.g.recovery_successes, 0)
    def test_both_switches_block(self):
        self.c.cut_action.pos = 3
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.box_action.calls,[])
    def test_sticky_ack(self):
        self.c.cut_action.stick = True
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.box_action.calls,[("return",1)])
        self.assertEqual(self.c.cut_action.moves,["LEFT","LEFT"])
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.cut_action.moves,["LEFT","LEFT"])
    def test_ack_error(self):
        self.c.cut_action.fail_move=True
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.box_action.calls,[("return",1)])
    def test_read_failure(self):
        self.c.cut_action.reads=[Error("CAN disconnected")]
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.box_action.calls,[])
    def test_two_samples(self):
        self.c.cut_action.reads=[1,0,1,1]
        self.assertEqual(self.g.verify(1,"test"),1)
        self.assertAlmostEqual(self.c.reactor.now,0.3)
    def test_move_idle_only_and_empty_only(self):
        messages=[]
        gcmd=SimpleNamespace(get=lambda name, default:"RIGHT",error=Error,respond_info=messages.append)
        self.g.fault="test latch"
        self.c.printer.objects["print_stats"].get_status=lambda t:{"state":"printing"}
        with self.assertRaises(Error): self.g.cmd_move(gcmd)
        self.assertEqual(self.c.cut_action.moves,[])
        self.c.printer.objects["print_stats"].get_status=lambda t:{"state":"standby"}
        self.c.printer_action.get_filament_sensor_state=lambda:True
        with self.assertRaises(Error): self.g.cmd_move(gcmd)
        self.assertEqual(self.c.cut_action.moves,[])
        self.c.printer_action.get_filament_sensor_state=lambda:False
        self.g.cmd_move(gcmd)
        self.assertEqual(self.c.cut_action.moves,["RIGHT"])
        self.assertFalse(self.g.fault)
    def test_verify_no_motion(self):
        gcmd=SimpleNamespace(get=lambda name, default:"RIGHT",error=Error,respond_info=lambda x:None)
        self.c.printer.objects["print_stats"].get_status=lambda t:{"state":"printing"}
        self.g.cmd_verify(gcmd)
        self.assertEqual(self.c.cut_action.moves,[])
    def test_recover_right_before_feed(self):
        self.c.cut_action.pos = 0
        self.assertEqual(self.c.extrude_material("T1A"),"loaded")
        self.assertEqual(self.c.cut_action.moves,["RIGHT"])
        self.assertEqual(self.c.box_action.calls,[("feed",0),("feed",5)])
        self.assertEqual(self.g.recovery_attempts,1)
        self.assertEqual(self.g.recovery_successes,1)
        self.assertFalse(self.g.fault)
    def test_recover_left_after_ack(self):
        # Only first native cut sticks; the absolute recovery and later
        # native strokes succeed. No repeat of stage 1 itself.
        cut = self.c.cut_action
        original = cut.cfs_c_cut_retrude_process
        first = [True]
        def once(stage):
            cut.stick_stage = first[0]
            first[0] = False
            try: return original(stage)
            finally: cut.stick_stage = False
        cut.cfs_c_cut_retrude_process = once
        self.assertEqual(self.c.retrude_material(),"unloaded")
        self.assertEqual(cut.moves,["LEFT","LEFT","RIGHT","LEFT","RIGHT"])
        self.assertEqual(self.g.recovery_attempts,1)
        self.assertEqual(self.g.recovery_successes,1)
    def test_loaded_filament_blocks_recovery(self):
        for where in ("cutter", "head"):
            self.setup_controller()
            self.c.cut_action.pos = 0
            if where == "cutter": self.c.cut_action.filament=1
            else: self.c.printer_action.get_filament_sensor_state=lambda:True
            with self.assertRaises(Error): self.c.extrude_material("T1A")
            self.assertEqual(self.c.cut_action.moves,[])
            self.assertEqual(self.c.box_action.calls,[])
            self.assertTrue(self.g.fault)
    def test_invalid_or_oscillating_no_recovery(self):
        for readings in ([0,3], [0,2,0,2,0,2], [0,Error("CAN lost")]):
            self.setup_controller()
            self.c.cut_action.reads=list(readings)
            self.c.cut_action.pos=0
            with self.assertRaises(Error): self.c.extrude_material("T1A")
            self.assertEqual(self.c.cut_action.moves,[])
            self.assertEqual(self.g.recovery_attempts,0)
    def test_no_recovery_when_preloading(self):
        self.c.cut_action.pos = 0
        old = self.c.get_status
        self.c.get_status = lambda now: dict(old(now),is_preloading=True)
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves,[])
    def test_one_attempt_per_toolchange(self):
        # Unload begins in neither-switch state and is recovered. Native
        # second cut's final home then sticks; no second recovery allowed.
        self.c.cut_action.pos = 0
        cut = self.c.cut_action
        orig = cut.cfs_c_cut_retrude_process
        counts=[0]
        def fail_last(stage):
            counts[0]+=1
            if counts[0] == 4:
                cut.stick_stage=True
            return orig(stage)
        cut.cfs_c_cut_retrude_process=fail_last
        with self.assertRaises(Error): self.c.Tn_action("T1B")
        self.assertEqual(self.g.recovery_attempts,1)
        self.assertEqual(self.g.recovery_successes,1)
        self.assertEqual(cut.moves,["RIGHT","LEFT","RIGHT","LEFT","RIGHT"])
        self.assertTrue(self.g.fault)
        self.assertEqual(self.c.native_load_calls,0)
    def test_budget_shared_between_unload_and_load(self):
        # First mismatch recovers during unload; mismatch in subsequent
        # load must not spend another recovery attempt.
        self.c.cut_action.pos=0
        cut=self.c.cut_action
        orig=cut.cfs_c_cut_retrude_process
        count=[0]
        def last(stage):
            count[0]+=1
            r=orig(stage)
            if count[0] == 4:
                # allow two matching position reports for this stage,
                # then force later load entry and feed checks to neither.
                cut.reads=[1,1]
                cut.pos=0
            return r
        cut.cfs_c_cut_retrude_process=last
        with self.assertRaises(Error): self.c.Tn_action("T1B")
        self.assertEqual(self.g.recovery_attempts,1)
        self.assertEqual(self.g.recovery_successes,1)
        self.assertEqual(cut.moves,["RIGHT","LEFT","RIGHT","LEFT","RIGHT"])
        self.assertTrue(self.g.fault)
    def test_sensor_changes_during_qualification(self):
        self.c.cut_action.pos=0
        signals=iter([0,1])
        self.c.cut_action.get_filament_sensor_state=lambda:next(signals)
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves,[])
        self.assertEqual(self.g.recovery_attempts,0)
    def test_recovery_ack_failure(self):
        self.c.cut_action.pos=0
        self.c.cut_action.fail_move=True
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves,["RIGHT"])
        self.assertEqual(self.g.recovery_attempts,1)
        self.assertEqual(self.g.recovery_successes,0)
        self.assertEqual(self.c.box_action.calls,[])
    def test_sensor_changes_after_recovery(self):
        self.c.cut_action.pos=0
        signals=iter([0,0,0,1])
        self.c.cut_action.get_filament_sensor_state=lambda:next(signals)
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves,["RIGHT"])
        self.assertEqual(self.g.recovery_attempts,1)
        self.assertEqual(self.g.recovery_successes,0)
        self.assertEqual(self.c.box_action.calls,[])
    def test_interrupted_empty_recovers_and_preserves_error(self):
        # Exercise the exact stage-3 handler with the same native status as
        # the supplied log. The wrapper uses this handler only on non-OK.
        self.g.active = "unload"
        self.c.cut_action.pos = 2
        self.g.interrupted_cut(1, "C", 0x1a)
        self.assertEqual(self.c.cut_action.moves, ["RIGHT"])
        self.assertEqual(self.c.cut_action.pos, 1)
        self.assertEqual(self.g.interrupted_homes, 1)
        self.assertEqual(self.g.recovery_successes, 1)
        self.assertFalse(self.g.fault)

    def test_interrupted_occupied_exact_case_latches_no_motion(self):
        self.g.active = "unload"
        self.c.cut_action.pos = 2
        self.c.cut_action.filament = 1
        with self.assertRaises(Error): self.g.interrupted_cut(1, "C", 0x1a)
        self.assertEqual(self.c.cut_action.moves, [])
        self.assertEqual(self.g.interrupted_homes, 0)
        self.assertIn("stage=3", self.g.fault)
        self.assertIn("cutter=1 head=False", self.g.fault)
        self.g.active = None
        with self.assertRaises(Error): self.c.extrude_material("T1C")
        self.assertEqual(self.c.box_action.calls, [])

    def test_interrupted_unknown_status_no_recovery(self):
        self.g.active = "unload"
        self.c.cut_action.pos = 2
        with self.assertRaises(Error): self.g.interrupted_cut(1, "C", 12)
        self.assertEqual(self.c.cut_action.moves, [])
        self.assertTrue(self.g.fault)

    def test_interrupted_head_occupied_no_recovery(self):
        self.g.active = "unload"
        self.c.cut_action.pos = 2
        self.c.printer_action.get_filament_sensor_state = lambda: True
        with self.assertRaises(Error): self.g.interrupted_cut(1, "C", 0x1a)
        self.assertEqual(self.c.cut_action.moves, [])

    def test_repeat_poll_still_reads_twice_without_extra_pause(self):
        self.g.active = "load"
        self.c.cut_action.reads = [1, 1]
        now = self.c.reactor.now
        self.g.verify_repeat_poll("stage 5")
        self.assertEqual(self.c.cut_action.reads, [])
        self.assertEqual(self.c.reactor.now, now)
        self.assertEqual(self.g.fast_poll_checks, 1)

    def test_repeat_poll_both_switches_fail(self):
        self.g.active = "load"
        self.c.cut_action.reads = [1, 3]
        with self.assertRaises(Error): self.g.verify_repeat_poll("stage 5")
        self.assertEqual(self.c.cut_action.moves, [])

    def test_repeat_poll_wrong_position_occupied(self):
        self.g.active = "load"
        self.c.cut_action.pos = 2
        self.c.cut_action.filament = 1
        with self.assertRaises(Error): self.g.verify_repeat_poll("stage 5")
        self.assertEqual(self.c.cut_action.moves, [])

    def test_native_stage3_empty_retry_starts_at_right(self):
        box = self.c.box_action
        box.stage3_result = 0x1a
        with self.assertRaisesRegex(Error, "send material to cut failed"):
            self.c.retrude_material()
        self.assertEqual(self.c.cut_action.moves, ["LEFT", "RIGHT"])
        self.assertEqual(self.c.cut_action.pos, 1)
        self.assertEqual(box.calls, [("return",1),("return",3)])
        self.assertEqual(self.g.interrupted_homes, 1)
        box.stage3_result = 0
        self.assertEqual(self.c.retrude_material(), "unloaded")
        self.assertEqual(self.c.cut_action.pos, 1)

    def test_native_stage3_occupied_blocks_native_retry(self):
        box = self.c.box_action
        box.stage3_result = 0x1a
        box.stage3_callback = lambda: setattr(self.c.cut_action, "filament", 1)
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.cut_action.moves, ["LEFT"])
        self.assertEqual(box.calls, [("return",1),("return",3)])
        with self.assertRaises(Error): self.c.retrude_material()
        with self.assertRaises(Error): self.c.extrude_material("T1C")
        self.assertEqual(box.calls, [("return",1),("return",3)])
        self.assertEqual(self.c.cut_action.moves, ["LEFT"])

    def test_repeat_stage5_wrapper_keeps_fresh_checks(self):
        self.g.active = "load"
        box = self.c.box_action
        box.extrude_process(1, "C", 4)
        box.extrude_process(1, "C", 5)
        self.c.cut_action.reads = [1,1]
        now = self.c.reactor.now
        box.extrude_process(1, "C", 5)
        self.assertEqual(self.c.reactor.now, now)
        self.assertEqual(self.c.cut_action.reads, [])
        self.assertEqual(self.g.fast_poll_checks, 1)
        self.assertEqual(box.calls, [("feed",4),("feed",5),("feed",5)])

    def test_positive_home_already_right_actual_move_and_settling(self):
        cut = self.c.cut_action
        timestamps = []
        original = self.c.box_action.extrude_process
        def capture(addr, num, stage):
            timestamps.append((stage, self.c.reactor.now))
            return original(addr,num,stage)
        self.c.box_action.extrude_process = capture
        self.c.extrude_material("T1A")
        self.assertEqual(cut.moves, ["RIGHT"])
        self.assertEqual(self.g.positive_homes, 1)
        self.assertGreaterEqual(timestamps[0][1], 0.50)
        self.assertEqual(self.g.get_status(0)["version"],4)
        self.assertEqual(self.g.get_status(0)["revision"],1)

    def test_positive_home_occupied_already_right_no_motion(self):
        self.c.cut_action.pos = 1
        self.c.cut_action.filament = 1
        with self.assertRaisesRegex(Error, "not confirmed clear"):
            self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves, [])
        self.assertEqual(self.c.box_action.calls, [])

    def test_positive_home_ack_failure_already_right_no_feed(self):
        self.c.cut_action.fail_move = True
        with self.assertRaises(Error):
            self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves, ["RIGHT"])
        self.assertEqual(self.c.box_action.calls, [])
        self.assertEqual(self.g.positive_homes, 0)

    def test_positive_home_clear_before_command_occupied_after(self):
        original = self.g.native_move
        def occupy(trigger):
            result = original(trigger)
            self.c.cut_action.filament = 1
            return result
        self.g.native_move = occupy
        with self.assertRaisesRegex(Error, "not confirmed clear"):
            self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves, ["RIGHT"])
        self.assertEqual(self.c.box_action.calls, [])

    def test_first_load_failure_stays_right_blocks_native_retry(self):
        self.c.box_action.stage5_result = 0x0c
        self.c.box_action.stage5_callback = lambda: setattr(self.c.cut_action,"filament",1)
        with self.assertRaisesRegex(Error,"stage=5 status=0x0c"):
            self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.pos,1)
        self.assertEqual(self.c.cut_action.moves,["RIGHT"])
        self.assertIn("cutter=1 head=False",self.g.last_load_failure)
        self.assertEqual(self.g.load_failures,1)
        for retry in range(2):
            with self.assertRaises(Error):
                self.c.retrude_material()
        self.assertEqual(self.c.box_action.calls,[("feed",0),("feed",5)])
        self.assertEqual(self.c.cut_action.moves,["RIGHT"])

    def test_stage5_exception_no_cut(self):
        self.c.box_action.stage5_result = Error("CAN failure")
        with self.assertRaisesRegex(Error,"stage=5"):
            self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves,["RIGHT"])
        self.assertEqual(self.g.load_failures,1)

    def test_unknown_status_preserved(self):
        self.g.active = "load"
        self.c.box_action.stage5_result = 0x31
        self.assertEqual(self.c.box_action.extrude_process(1,"A",5),0x31)
        self.assertEqual(self.g.load_failures,0)
        self.assertFalse(self.g.fault)

    def test_native_requested_right_issues_real_command(self):
        self.g.active = "load"
        self.g.home_done = True
        self.assertEqual(self.c.cut_action.motor_move_process("RIGHT"),0)
        self.assertEqual(self.c.cut_action.moves,["RIGHT"])
        self.assertEqual(self.g.positive_homes,1)

    def test_native_right_return_settles_before_rewind(self):
        c = self.c
        old = c.box_action.retrude_process
        checked = []
        def rewind(addr,num,trigger):
            checked.append(c.reactor.monotonic() - c.cut_action.right_times[-1])
            return old(addr,num,trigger)
        c.box_action.retrude_process = rewind
        self.assertEqual(c.retrude_material(),"unloaded")
        self.assertGreaterEqual(checked[0],0.50)
        self.assertEqual(self.g.native_right_returns,2)
        self.assertEqual(self.g.rewind_checks,1)

    def test_incomplete_right_return_occupied_blocks_rewind(self):
        c = self.c
        old = c.cut_action.cfs_c_cut_retrude_process
        def stick(stage):
            if stage == 2:
                c.cut_action.stick_stage = True
                c.cut_action.filament = 1
            return old(stage)
        c.cut_action.cfs_c_cut_retrude_process = stick
        with self.assertRaises(Error):
            c.retrude_material()
        self.assertEqual(c.cut_action.moves,["LEFT","RIGHT"])
        self.assertEqual(c.box_action.calls,[("return",1),("return",3)])
        self.assertEqual(self.g.rewind_checks,0)
        self.assertTrue(self.g.fault)

    def test_final_unload_sensors_must_clear(self):
        original = self.c.cut_action.cfs_c_cut_retrude_process
        count = [0]
        def last(stage):
            count[0] += 1
            r = original(stage)
            if count[0] == 4:
                self.c.cut_action.filament = 1
            return r
        self.c.cut_action.cfs_c_cut_retrude_process = last
        with self.assertRaisesRegex(Error,"pullback not confirmed"):
            self.c.retrude_material()
        self.assertEqual(self.c.cut_action.moves,["LEFT","RIGHT","LEFT","RIGHT"])
        with self.assertRaises(Error):
            self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves,["LEFT","RIGHT","LEFT","RIGHT"])

    def test_unload_then_occupied_path_blocks_next_load(self):
        self.c.retrude_material()
        self.c.cut_action.filament = 1
        prior = list(self.c.cut_action.moves)
        with self.assertRaises(Error):
            self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves,prior)
        self.assertEqual(self.g.last_pullback["delta"],150.0)

    def test_buffer_poll_no_extra_wheel_reads(self):
        self.g.active = "unload"
        reads = []
        original = self.c.box_action.get_measuring_wheel
        def wheel(addr):
            reads.append(addr)
            return original(addr)
        self.c.box_action.get_measuring_wheel = wheel
        for _ in range(8):
            self.c.box_action.retrude_process(1,"A","BUFFER")
        self.assertEqual(reads,[])
        self.assertEqual(self.g.rewind_checks,8)
        self.assertIsNone(self.g.last_pullback)
        self.c.box_action.retrude_process(1,"A","MATERIAL")
        self.assertEqual(reads,[1,1])
        self.assertEqual(self.g.last_pullback["phase"],"final_retraction")
    def test_wheel_unavailable_does_not_invent_distance(self):
        self.c.box_action.get_measuring_wheel = lambda addr: None
        self.c.retrude_material()
        self.assertIsNone(self.g.last_pullback["delta"])
        self.assertFalse(self.g.fault)

    def test_calibrator_wheel_stream_not_perturbed(self):
        self.c.printer.objects["cfs_calibration"].get_status = lambda now: {"running": True}
        def forbidden(addr): self.fail("unexpected extra wheel read during calibration")
        self.c.box_action.get_measuring_wheel = forbidden
        self.c.retrude_material()
        self.assertIsNone(self.g.last_pullback["delta"])

    def test_repeated_tool_changes_always_new_home(self):
        for i in range(20):
            self.assertEqual(self.c.Tn_action("T1" + "ABCD"[i % 4]),"loaded")
        self.assertEqual(self.g.positive_homes,20)
        self.assertEqual(self.c.cut_action.moves, ["LEFT","RIGHT","LEFT","RIGHT","RIGHT"] * 20)
        self.assertEqual(self.g.last_return_to_cutter["delta"],35.0)
        self.assertEqual(self.g.last_pullback["delta"],150.0)
        self.assertFalse(self.g.fault)
        self.assertIsNone(self.g.active)
        self.assertFalse(self.g.in_tool_change)

    def test_preserves_existing_addon(self):
        base=Path(__file__).resolve().parent.parent
        rc=base/"K1Max-CFSC-Release-RC2/payload/backend/cfsc_calibration.py"
        v3src=base/"K1Max-CFSC-Cutter-Guard-v3/cutter_guard.py"
        if not rc.exists() or not v3src.exists(): self.skipTest("reviewed baselines not shipped")
        raw=rc.read_bytes()
        anchor=b"    printer_cls.get_filament_sensor_state = head\n    action_cls.get_measuring_wheel = wheel\n"
        self.assertEqual(raw.count(anchor),1)
        prefix=raw.replace(anchor,anchor+b"    _madman_attach_cutter_guard(ns, fingerprint)\n",1)+b"\n"
        v3=prefix+install.V3_BEGIN+v3src.read_bytes()+b"\n"+install.V3_END
        self.assertEqual(install.sha(v3),install.V3_SHA)
        v4=install.transform(v3)
        self.assertEqual(v4.split(install.V4_BEGIN)[0],v3.split(install.V3_BEGIN)[0])
        self.assertEqual(v4.count(install.V4_BEGIN),1)
        self.assertNotIn(install.V3_BEGIN,v4)
        with self.assertRaises(RuntimeError): install.transform(v3+b"\n")
if __name__=="__main__":unittest.main()
