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
            def __init__(self): self.calls = []
            def extrude_process(self, addr, num, stage): self.calls.append(("feed", stage)); return 0
            def cfs_c_box_retrude_process(self, addr, num, stage): self.calls.append(("return",stage)); return 0
            def retrude_process(self, addr, num, trigger): self.calls.append(("retract",trigger)); return 0
        class Cut:
            def __init__(self): self.pos = 1; self.moves = []; self.fail_move = False; self.stick = False; self.reads = []
            def get_motor_pos_state(self):
                if self.reads:
                    x = self.reads.pop(0)
                    if isinstance(x, Exception): raise x
                    return x
                return self.pos
            def get_filament_sensor_state(self): return 0
            def motor_move_process(self, trigger):
                self.moves.append(trigger)
                if self.fail_move: return 26
                if not self.stick: self.pos = 1 if trigger == "RIGHT" else 2
                return 0
            def cfs_c_cut_retrude_process(self, stage):
                trigger = "LEFT" if stage == 1 else "RIGHT"
                self.moves.append(trigger)
                if self.fail_move: return 26
                if not self.stick: self.pos = 1 if stage == 2 else 2
                return 0
        class Ctrl:
            def __init__(self):
                self.gcode, self.reactor, self.printer = Gcode(), Reactor(), Printer()
                self.box_action, self.cut_action = Box(), Cut()
                self.printer_action = SimpleNamespace(get_filament_sensor_state=lambda: False)
                self.native_load_calls = 0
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
                self.box_action.cfs_c_box_retrude_process(1, "A", 3)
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
    def test_neither_switch_blocks(self):
        self.c.cut_action.pos = 0
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.box_action.calls,[])
        self.assertTrue(self.g.fault)
        self.c.cut_action.pos = 1
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.native_load_calls,1)
    def test_both_switches_block(self):
        self.c.cut_action.pos = 3
        with self.assertRaises(Error): self.c.extrude_material("T1A")
        self.assertEqual(self.c.box_action.calls,[])
    def test_sticky_ack(self):
        self.c.cut_action.stick = True
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.box_action.calls,[("return",1)])
        self.assertEqual(self.c.cut_action.moves,["LEFT"])
        with self.assertRaises(Error): self.c.retrude_material()
        self.assertEqual(self.c.cut_action.moves,["LEFT"])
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
    def test_preserves_existing_addon(self):
        base=Path(__file__).resolve().parent.parent/"recovered"
        if not base.exists(): self.skipTest("reviewed baselines are not shipped")
        for name in ("cfsc_calibration.py","cfsc_calibration(1).py"):
            old=(base/name).read_bytes()
            new=install.transform(old)
            self.assertTrue(new.startswith(old+b"    _madman_attach_cutter_guard"))
            self.assertEqual(new.count(install.MARKER),1)
        old=(base/"box(2).cfg").read_bytes()
        self.assertEqual(install.set_length(old).replace(b"retrude_cut_material_length: 35",b"retrude_cut_material_length: 37"),old)
        with self.assertRaises(RuntimeError): install.set_length(b"retrude_cut_material_length:20\n")
if __name__=="__main__":unittest.main()
