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
            def __init__(self): self.calls = []; self.stage3_result = 0; self.stage3_callback = None
            def extrude_process(self, addr, num, stage): self.calls.append(("feed", stage)); return 0
            def cfs_c_box_retrude_process(self, addr, num, stage):
                self.calls.append(("return",stage))
                if stage == 3:
                    if self.stage3_callback: self.stage3_callback()
                    return self.stage3_result
                return 0
            def retrude_process(self, addr, num, trigger): self.calls.append(("retract",trigger)); return 0
        class Cut:
            def __init__(self): self.pos = 1; self.moves = []; self.fail_move = False; self.stick = False; self.stick_stage = False; self.reads = []; self.filament = 0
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
                if self.fail_move: return 26
                if not (self.stick or self.stick_stage): self.pos = 1 if stage == 2 else 2
                return 0
        class Ctrl:
            def __init__(self):
                self.gcode, self.reactor, self.printer = Gcode(), Reactor(), Printer()
                self.box_action, self.cut_action = Box(), Cut()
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
                self.box_action.extrude_process(1, "A", stage=5)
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
        signals=iter([0,0,1])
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

    def test_preserves_existing_addon(self):
        base=Path(__file__).resolve().parent.parent
        rc=base/"K1Max-CFSC-Release-RC2/payload/backend/cfsc_calibration.py"
        v2src=base/"K1Max-CFSC-Cutter-Guard-v2/cutter_guard.py"
        if not rc.exists() or not v2src.exists(): self.skipTest("reviewed baselines not shipped")
        raw=rc.read_bytes()
        anchor=b"    printer_cls.get_filament_sensor_state = head\n    action_cls.get_measuring_wheel = wheel\n"
        self.assertEqual(raw.count(anchor),1)
        v2=raw.replace(anchor,anchor+b"    _madman_attach_cutter_guard(ns, fingerprint)\n",1)
        v2+=b"\n"+install.V2_BEGIN+v2src.read_bytes()+b"\n"+install.V2_END
        self.assertEqual(install.sha(v2),install.V2_SHA)
        v3=install.transform(v2)
        self.assertEqual(v3.split(install.V3_BEGIN)[0],v2.split(install.V2_BEGIN)[0])
        self.assertEqual(v3.count(install.V3_BEGIN),1)
        self.assertNotIn(install.V2_BEGIN,v3)
        with self.assertRaises(RuntimeError): install.transform(v2+b"\n")
if __name__=="__main__":unittest.main()
