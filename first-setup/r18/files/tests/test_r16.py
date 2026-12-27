"""Offline tests for the exact R16 payload and fresh setup integration."""
import hashlib, pathlib, runpy, tempfile, unittest
from test_wipe_macros import Harness, Reject, attrs
ROOT=pathlib.Path(__file__).resolve().parents[1]
PACK=ROOT/'optional/K1Max-Macro-Pack-v1'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class R16(unittest.TestCase):
    def test_exact_payload_and_install_validation(self):
        self.assertEqual(digest(ROOT/'addons/sick-fish-brand/guppyscreen'),'ba32967a3eeb63051155cc8612cd0993aec8fb8d8853028f7e27b6fe4b42a11d')
        self.assertEqual(digest(ROOT/'payload/backend/cfsc_calibration.py'),'491c8cedcc7b1c2f3d8a16706b4cd10c996b8b9b78f8ed8a0b1c5d19c06a8635')
        cfg=PACK/'config/70_wipe_purge.cfg'
        self.assertEqual(digest(cfg),'6af368b0c9f039a1dbd2c11b9567df805e8034227c0f7e7a356d5992413973f7')
        installer=runpy.run_path(str(PACK/'install.py'))
        names=installer['validated_files']()
        self.assertIn('gcode_macro NOZZLE_CLEAR',names)
        self.assertIn('gcode_macro KJ',names)
        self.assertIn(b'variable_guide_result_token: 0',cfg.read_bytes())
        # No fixed owner coordinates or saved settings staged.
        self.assertIn(b"b'[Variables]\\n'",(PACK/'install.py').read_bytes())
    def test_native_clean_uses_saved_profile(self):
        h=Harness()
        h.printer.configfile.settings.extruder.max_temp=320
        h.printer.configfile.settings.prtouch_v3=attrs(dict(prth_clr_tnoz=[140,180]))
        h.printer.extruder.temperature=25
        h.printer.bed_mesh=attrs(dict(mesh_matrix=[]))
        with self.assertRaises(Reject):h.run('NOZZLE_CLEAR')
        self.assertEqual(h.commands,[])
        h.printer.save_variables.variables['kmax_start_wipe']=[30.,70.,5.,2.,3,45.,10.]
        h.run('NOZZLE_CLEAR')
        self.assertIn('G1 X70.0 Y5.0 F3000',h.moves)
        self.assertEqual(sum(m.startswith('G1 X30.0 F2700.0') for m in h.moves),3)
        self.assertFalse(any('_KMAX_STOCK_NOZZLE_CLEAR' in m for m in h.commands))
        self.assertIn('M109 S140',h.commands)
        self.assertEqual(h.printer.save_variables.variables['kmax_start_wipe'],[30.,70.,5.,2.,3,45.,10.])
    def test_fresh_cut_length(self):
        helper=runpy.run_path(str(ROOT/'payload/guppy/setup-wizard.py'))
        fn=helper['stage_cut']
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);cfg=root/'box.cfg'
            fn.__globals__.update(ROOT=root,CFG=cfg,report=lambda **kw:None)
            cfg.write_bytes(b'[box]\nretrude_cut_material_length: 50 # keep comment\nTn_extrude: 140\n')
            self.assertTrue(fn())
            self.assertEqual(cfg.read_bytes(),b'[box]\nretrude_cut_material_length: 40 # keep comment\nTn_extrude: 140\n')
            self.assertFalse(fn())
if __name__=='__main__':unittest.main(verbosity=2)
