import importlib.util
import pathlib
import unittest

P = pathlib.Path(__file__).resolve().parents[1]/"addons/purge-position/purge-position.py"
spec = importlib.util.spec_from_file_location("purge_position", P)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class PurgePositionTests(unittest.TestCase):
    printer = b"[gcode_macro START_PRINT]\n    G28\n    G1 X0 Y50 Z30 F6000\n    M109 S220\n[gcode_macro OTHER]\n    G1 X0 Y50 Z30 F6000\n#*# SAVE_CONFIG\n"
    box = b"[box]\nextrude_pos_x: 0#135\nextrude_pos_y: 50#380\nsafe_pos_x: 219\nsafe_pos_y: 220\nretrude_cut_material_length: 50\n"

    def test_verified_owner_patch(self):
        p, b = m.plan(self.printer, self.box, b"15", b"5")
        self.assertEqual(p, self.printer.replace(b"X0 Y50", b"X15 Y5", 1))
        self.assertEqual(b, self.box.replace(b"x: 0#", b"x: 15#").replace(b"y: 50#", b"y: 5#"))
        self.assertEqual(m.plan(p, b, b"15", b"5"), (p, b))

    def test_custom_profile_and_crlf(self):
        p, b = m.plan(self.printer.replace(b"\n", b"\r\n"), self.box, b"18.25", b"6.5")
        self.assertIn(b"G1 X18.25 Y6.5 Z30 F6000\r\n", p)
        self.assertIn(b"extrude_pos_x: 18.25#135", b)
        self.assertIn(b"retrude_cut_material_length: 50", b)

    def test_unreviewed_macro(self):
        with self.assertRaises(RuntimeError):
            m.plan(self.printer.replace(b"Z30 F6000", b"Z20 F6000"), self.box, b"15", b"5")

    def test_ambiguous_config(self):
        with self.assertRaises(RuntimeError):
            m.plan(self.printer, self.box + b"extrude_pos_x: 10\n", b"15", b"5")

    def test_profile_bounds(self):
        s = {"save_variables":{"variables":{"kmax_start_purge":[15.0,100,5.0,.28,8,.4,60,10,.6,2]}},
             "toolhead":{"axis_minimum":[-9,-2,-10,0],"axis_maximum":[306.5,306,305,0]}}
        self.assertEqual(m.coords(s), (b"15", b"5"))
        s["save_variables"]["variables"]["kmax_start_purge"][0] = 400
        with self.assertRaises(RuntimeError):
            m.coords(s)

    def test_missing_profile(self):
        with self.assertRaises(RuntimeError):
            m.coords({"save_variables":{"variables":{}}})


if __name__ == "__main__":
    unittest.main()
