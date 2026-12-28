"""Check packaged R20, without real printer, motor, network or heater activity."""
import ast, pathlib, runpy, sys, json, hashlib, unittest, tempfile
from unittest.mock import patch
P=pathlib.Path; root=P(sys.argv[1]); sys.path.insert(0,str(root/'tests'))
from test_wipe_macros import Harness, Reject, xyz
pack=root/'optional/K1Max-Macro-Pack-v1'
class R20(unittest.TestCase):
    def test_tip(self):
        t=runpy.run_path(str(root/'optional/Alliance-Tip-Profiles-R1.py'));p=json.loads(t['PROFILE'])
        self.assertEqual(hashlib.sha256(t['PROFILE']).hexdigest(),t['PROFILE_SHA'])
        self.assertEqual(p['Generic PLA'],[-40.0, 480.0, 0.0, 0.0, 1.0, 225.0, 2.0, 0.0, -40.0, 480.0, 0.0, -12.0])
        self.assertEqual(p['Generic PLA-Silk'],[-40.0, 480.0, 0.0, -14.0, 1.0, 225.0, 2.0, 0.0, -40.0, 480.0, 0.0, -22.0])
    def test_rejected_handoff_stops_once(self):
        import types,logging
        raw=(root/'payload/backend/cfsc_calibration.py').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'51faa96f2056ca925bc04f7d1b1c42c1a4b069778a722e4429b8df3b3548f758')
        node=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='_exact_after_head')
        class ActionError(Exception):pass
        class Feeder:
            def __init__(self):self.stop=[]
            def emergency_stop_box(self,addr):self.stop.append(addr)
            def extrude_process(self,*args):raise AssertionError('Unexpected retry')
        a=Feeder();c=types.SimpleNamespace(box_action=a)
        cal=types.SimpleNamespace(c=c,active_slot='T1A',sample={},candidate=3,state_ok=0,_phase=lambda *a:None)
        def rejected(*a):raise ActionError('native forward failed')
        ns={'_alliance_dxc_gentle_forward':rejected,'logging':logging}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'test','exec'),ns)
        with self.assertRaisesRegex(ActionError,'native forward failed'):
            ns['_exact_after_head'](cal,c,1,'A',ActionError)
        self.assertEqual(a.stop,[1])
        ns['_alliance_dxc_gentle_forward']=lambda *a:25
        with self.assertRaisesRegex(ActionError,'rejected'):
            ns['_exact_after_head'](cal,c,1,'A',ActionError)
        self.assertEqual(a.stop,[1,1])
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
