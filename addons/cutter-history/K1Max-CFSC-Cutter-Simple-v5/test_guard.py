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
    def test_native_sequence_unchanged(self):
        self.assertEqual(self.c.retrude_material(), "unloaded")
        self.assertEqual(self.c.extrude_material("T1B"), "loaded")
        self.assertEqual(self.c.cut_action.moves, ["LEFT","RIGHT","LEFT","RIGHT"])
        self.assertEqual(self.c.box_action.calls,
            [("return",1),("return",3),("retract","MATERIAL"),("feed",0),("feed",5)])
        self.assertEqual(self.c.reactor.now, 0)
        self.assertEqual(self.g.native_right_returns, 2)
        self.assertEqual(self.g.fault, "")
    def test_native_home_only_once(self):
        self.c.cut_action.pos = 2
        self.assertEqual(self.c.extrude_material("T1A"), "loaded")
        self.assertEqual(self.c.cut_action.moves, ["RIGHT"])
    def test_position_mismatch_no_recovery(self):
        self.c.cut_action.pos = 3
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.cut_action.moves, [])
        self.assertEqual(self.c.box_action.calls, [])
    def test_return_mismatch_blocks_rewind(self):
        original = self.c.cut_action.cfs_c_cut_retrude_process
        def stick(stage):
            if stage == 2:
                self.c.cut_action.stick_stage = True
            return original(stage)
        self.c.cut_action.cfs_c_cut_retrude_process = stick
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.cut_action.moves, ["LEFT","RIGHT"])
        self.assertEqual(self.c.box_action.calls, [("return",1),("return",3)])
    def test_no_repeat_stage5_failure(self):
        self.c.box_action.stage5_result = 0x0c
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.cut_action.moves, [])
        self.assertEqual(self.c.box_action.calls, [("feed",0),("feed",5)])
        self.assertEqual(self.g.load_failures, 1)
    def test_native_cut_error_no_second_move(self):
        self.c.box_action.stage3_result = 0x1a
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.cut_action.moves, ["LEFT"])
        self.assertEqual(self.g.interrupted_cuts, 1)
    def test_manual_move_and_latch(self):
        gcmd=SimpleNamespace(get=lambda name, default:"RIGHT",error=Error,respond_info=lambda x:None)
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
    def test_no_extra_feed_poll_readback(self):
        original = self.c.cut_action.get_motor_pos_state
        reads = []
        def read():
            reads.append(1)
            return original()
        self.c.cut_action.get_motor_pos_state = read
        self.c.extrude_material("T1A")
        self.assertEqual(len(reads), 2) # stock initial query + one added check
    def test_reject_wrong_fingerprint(self):
        with self.assertRaises(ValueError): guard._madman_attach_cutter_guard({}, "wrong")
    def test_installer_rejects_unknown(self):
        with self.assertRaises(RuntimeError): install.transform(b"not a reviewed addon")

if __name__ == "__main__":
    unittest.main()
