"""Check packaged R17, without real printer, motor, network or heater activity."""
import ast, pathlib, runpy, sys, json, hashlib, unittest, tempfile
from unittest.mock import patch
P=pathlib.Path; root=P(sys.argv[1]); sys.path.insert(0,str(root/'tests'))
from test_wipe_macros import Harness, Reject, xyz
pack=root/'optional/K1Max-Macro-Pack-v1'
class R17(unittest.TestCase):
    def test_tip(self):
        t=runpy.run_path(str(root/'optional/Alliance-Tip-Profiles-R1.py'));p=json.loads(t['PROFILE'])
        self.assertEqual(hashlib.sha256(t['PROFILE']).hexdigest(),t['PROFILE_SHA'])
        self.assertEqual(p['Generic PLA'],[-10,6000,8,0,2,300,2,0,-10,3600,3,0,-40,6000,0,0,-40,6000,0,0,-19,6000,0,0])
        self.assertEqual(p['Generic PLA-Silk'],[-4,6000,8,0,1,200,3,0,-16,3600,2,0,-40,6000,0,0,-40,6000,0,0,-20,6000,0,0])
    def test_direct_offset_and_jogs(self):
        h=Harness();h.printer.toolhead.axis_minimum=xyz(-9,-2,-10);h.printer.toolhead.axis_maximum=xyz(306.5,306,305)
        h.printer.toolhead.position=xyz(150,150,100);h.printer.gcode_move.position=xyz(150,150,100)
        h.run('KMAX_Z_OFFSET_SET VALUE=0.375 CONFIRM=1');self.assertEqual(h.printer.save_variables.variables['k1_paper_offset'],.375);self.assertEqual(h.moves,[])
        for d in (.01,.05,.1,1,5,10,20,30,40,50):
            for direction,sign in [('UP',-1),('DOWN',1)]:
                h.reset();h.run('KMAX_Z_BED_JOG DIRECTION=%s DISTANCE=%s'%(direction,d));self.assertEqual(h.moves,['G1 Z%s F300'%(sign*float(d))]);self.assertEqual(h.printer.save_variables.variables['k1_paper_offset'],.375)
        h.printer.toolhead.position.z=20;h.printer.gcode_move.position.z=20;h.reset()
        with self.assertRaises(Reject):h.run('KMAX_Z_BED_JOG DIRECTION=UP DISTANCE=50')
        self.assertEqual(h.moves,[])
    def test_macro_manifest(self):
        for line in (pack/'SHA256SUMS').read_text().splitlines():
            h,n=line.split('  ',1);self.assertEqual(hashlib.sha256((pack/n).read_bytes()).hexdigest(),h,n)
    def test_runtime_transaction(self):
        c=runpy.run_path(str(root/'runtime/control.py'));g=c['bind'].__globals__;calls=[]
        def fail():raise RuntimeError('bind failed')
        g.update(metadata=lambda:None,end_idle=lambda:{'bind':lambda:calls.append('end bind') or True,'unbind':lambda:calls.append('end unbind') or True},_bind_controller=fail)
        with self.assertRaises(RuntimeError):c['bind']()
        self.assertEqual(calls,['end bind','end unbind'])
        g['_bind_controller']=lambda:calls.append('controller bind') or True
        self.assertTrue(c['bind']());self.assertEqual(calls[-2:],['end bind','controller bind'])
        g['_unbind_controller']=lambda:calls.append('controller unbind') or True
        self.assertTrue(c['unbind']());self.assertEqual(calls[-2:],['controller unbind','end unbind'])
        end=runpy.run_path(str(root/'runtime/end_print_idle.py')); self.assertEqual(end['PATCHED'],'77d1aa01a28557eea3d84eb72d2600ad99ce90ab537306c9dd927861285edc67')
        with self.assertRaises(RuntimeError):end['make_patch'](b'wrong native module')
if __name__=='__main__':unittest.main(argv=[sys.argv[0]],verbosity=2)
