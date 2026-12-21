"""Offline evidence, persistence and failure tests; no printer connected."""
import copy, json, pathlib, tempfile, unittest, types
import cfsc_calibration as m
class Cmd:
    def __init__(self,mode="DXC",slot="ALL"): self.args={"EXTRUDER":mode,"SLOT":slot,"TEMP":220};self.responses=[]
    def get(self,key,default=None): return self.args.get(key,default)
    def get_int(self,key,default,**kw): return self.args.get(key,default)
    def error(self,x): return ValueError(x)
    def respond_info(self,x): self.responses.append(x)
class Printer:
    def __init__(self):self.objects={}
    def add_object(self,k,v):self.objects[k]=v
class Controller:
    def __init__(self):
        self.printer=Printer();self.gcode=types.SimpleNamespace(register_command=lambda *a,**k:None,run_script_from_command=lambda *a:None)
        self.reactor=types.SimpleNamespace(monotonic=lambda:0);self.boxcfg=types.SimpleNamespace(extrude_material_len_for_extruder=10.)
def sample(feed=6,path=995,probe=10,pulse=True,short=False):
    return {"loaded":True,"unloaded":True,"start":100,"head":100+path,"cutter":250,
            "pulses":[{"before":1000,"after":1000+feed,"ok":True}] if pulse else [],
            "probe_readings":[500,500+(probe-2 if short else probe)],"unload_start":1000,"unload_end":5,"errors":[]}
class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); root=pathlib.Path(self.tmp.name)
        m.ROOT=str(root);m.PROFILE=str(root/"profile.json");m.BOX_CFG=str(root/"box.cfg")
        self.original="[box]\nextrude_material_len_for_extruder: 10 # testing\nfirst_extrude_length: 25\nretrude_cut_material_length: 37\nTn_retrude: -2\n"
        pathlib.Path(m.BOX_CFG).write_text(self.original)
        self.cal=m.Calibrator(Controller(),lambda *a:0,6,0,"abc")
        self.cal._check_idle=lambda first=False: {}
        self.cal._available=lambda state:["T1A","T1B"]
        self.cal._physical=lambda:(0,0)
        self.cal._cycle=lambda slot,feed,temp:sample(feed,probe=self.cal.c.boxcfg.extrude_material_len_for_extruder)
    def tearDown(self):self.tmp.cleanup()
    def test_summary(self):
        r=m.trial_summary([sample(),sample(path=997)],6)
        self.assertEqual(r["path_mm"],996);self.assertEqual(r["tube_estimate_mm"],846)
        self.assertTrue(r["feed_evidence"]); self.assertEqual(r["unload_mm"],995)
    def test_no_stage_7(self):
        r=m.trial_summary([sample(pulse=False),sample(pulse=False)],6)
        self.assertFalse(r["feed_evidence"]);self.assertIsNone(r["pulse_mm"])
    def test_wrong_sensor(self):
        bad=sample();bad["unloaded"]=False
        with self.assertRaises(ValueError):m.trial_summary([sample(),bad],6)
    def test_inconsistent_wheel(self):
        with self.assertRaises(ValueError):m.trial_summary([sample(),sample(path=1500)],6)
    def test_calibration_save_reset(self):
        self.cal.cmd_run(Cmd())
        self.assertEqual(self.cal.phase,"Complete")
        self.assertEqual(self.cal.profile["T1A"]["feed_mm"],5)
        self.assertEqual(self.cal.c.boxcfg.extrude_material_len_for_extruder,9)
        text=pathlib.Path(m.BOX_CFG).read_text()
        self.assertIn("extrude_material_len_for_extruder: 9 # testing",text)
        self.assertIn("retrude_cut_material_length: 37",text)
        self.assertIn("T1B: measured path",text)
        self.cal.cmd_reset(Cmd())
        self.assertFalse(self.cal.profile)
        self.assertEqual(self.cal.c.boxcfg.extrude_material_len_for_extruder,10)
        self.assertIn("extrude_material_len_for_extruder: 10",pathlib.Path(m.BOX_CFG).read_text())
    def test_only_slot_no_global_change(self):
        self.cal.cmd_run(Cmd(slot="T1B"))
        self.assertEqual(self.cal.phase,"Complete")
        self.assertEqual(set(self.cal.profile),{"T1B"})
        self.assertEqual(self.cal.c.boxcfg.extrude_material_len_for_extruder,10)
    def test_underfeed_compensation_plus_one(self):
        self.cal.factory_feed=4
        self.cal._cycle=lambda slot,feed,temp:sample(feed,probe=10,short=True)
        self.cal.cmd_run(Cmd(slot="T1A"))
        self.assertEqual(self.cal.profile["T1A"]["feed_mm"],5)
    def test_failed_trial_keeps_prior(self):
        self.cal.cmd_run(Cmd(slot="T1A"))
        before=pathlib.Path(m.BOX_CFG).read_bytes();old=copy.deepcopy(self.cal.profile)
        def failed(slot,feed,temp):raise ValueError("head sensor missing")
        self.cal._cycle=failed
        self.cal.cmd_run(Cmd())
        self.assertEqual(self.cal.phase,"Stopped");self.assertEqual(self.cal.profile,old)
        self.assertEqual(pathlib.Path(m.BOX_CFG).read_bytes(),before)
    def test_not_repeat_decrease_global(self):
        self.cal.cmd_run(Cmd());self.cal.cmd_run(Cmd())
        self.assertEqual(self.cal.c.boxcfg.extrude_material_len_for_extruder,9)
    def test_profile_persistence(self):
        self.cal.cmd_run(Cmd())
        c=Controller();c.boxcfg.extrude_material_len_for_extruder=9
        cal=m.Calibrator(c,lambda *a:0,6,0,"abc")
        self.assertEqual(cal.profile,self.cal.profile)
        self.assertEqual(cal.original_probe,10)
    def test_duplicate_cfg_rejected(self):
        pathlib.Path(m.BOX_CFG).write_text(self.original+"extrude_material_len_for_extruder: 12\n")
        self.cal.cmd_run(Cmd())
        self.assertEqual(self.cal.phase,"Stopped")
        self.assertFalse(pathlib.Path(m.PROFILE).exists())
if __name__=="__main__":unittest.main(verbosity=2)
