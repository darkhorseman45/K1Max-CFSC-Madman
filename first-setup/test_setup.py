import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
p=Path(__file__).with_name('setup-wizard.py')
spec=importlib.util.spec_from_file_location('wizard', p)
w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)

class SetupTest(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        d=Path(self.t.name)
        self.patch=patch.multiple(w,ROOT=d,CFG=d/'box.cfg',STATE=d/'state.json',STATUS=d/'status.json')
        self.patch.start()
    def tearDown(self):
        self.patch.stop();self.t.cleanup()
    def test_exact_change(self):
        raw=b'[box]\r\nretrude_cut_material_length: 35 # cut\r\npurge_length: 50\r\n'
        w.CFG.write_bytes(raw)
        self.assertTrue(w.stage_cut())
        self.assertEqual(w.CFG.read_bytes(),raw.replace(b': 35',b': 40'))
        self.assertEqual((w.ROOT/'box.cfg.before-first-setup-cut').read_bytes(),raw)
        self.assertFalse(w.stage_cut())
    def test_refuse_unknown_and_duplicate(self):
        for raw in (b'retrude_cut_material_length: 39\n',b'retrude_cut_material_length: 35\nretrude_cut_material_length: 50\n',b'purge_length: 50\n'):
            w.CFG.write_bytes(raw)
            with self.assertRaises(ValueError): w.stage_cut()
            self.assertEqual(w.CFG.read_bytes(),raw)
    def test_preserve_in_progress(self):
        raw=b'{"schema":1,"step":5,"complete":false,"steps":{"0":"acknowledged"},"extruder":"DXC"}'
        w.atomic(w.STATE,raw)
        w.init()
        self.assertEqual(w.STATE.read_bytes(),raw)
    def test_init_does_not_reset(self):
        w.init()
        rec=w.read_json(w.STATE)
        self.assertFalse(rec['complete'])
        self.assertEqual(rec['touch_calibration'],'pending')
        w.atomic(w.STATE,b'{"schema":1,"step":11,"complete":true,"steps":{}}')
        w.init()
        self.assertTrue(w.read_json(w.STATE)['complete'])
if __name__=='__main__':unittest.main()
