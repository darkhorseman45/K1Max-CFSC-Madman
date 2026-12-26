from test_wipe_macros import Harness, Reject, attrs, xyz
import math,re,unittest
class Adaptive(unittest.TestCase):
    def setup_h(self):
        h=Harness()
        h.printer.configfile.settings.extruder.max_extrude_cross_section=80
        h.printer.toolhead.axis_minimum=xyz(-9,-2,-10)
        h.printer.toolhead.axis_maximum=xyz(306.5,306,305)
        h.printer.save_variables.variables.update(kmax_start_wipe=[122.,161.,3.,4.,5,30.,35.],
          kmax_start_purge=[15.,100.,5.,.28,4,.4,60.,10.,.6,2.],k1_paper_offset=.15)
        h.printer.gcode_move.homing_origin.z=.15
        h.printer.gcode_move.position.z=3.15
        return h
    def check_line(self,h,expectedx,expectedy,profile):
        xy=[m for m in h.moves if ' X' in m]
        self.assertEqual(len(xy),1+profile[4])
        p=dict(re.findall(r'([XYEF])(-?[0-9.]+)',xy[0]))
        self.assertAlmostEqual(float(p['X']),expectedx)
        self.assertAlmostEqual(float(p['Y']),expectedy)
        extrusions=[dict(re.findall(r'([XYEF])(-?[0-9.]+)',m)) for m in xy[1:]]
        self.assertEqual(len(extrusions),profile[4])
        self.assertAlmostEqual(sum(float(d['E']) for d in extrusions),profile[6])
        for d in extrusions:self.assertAlmostEqual(float(d['F']),profile[7]*60)
        for i,d in enumerate(extrusions):
            dst=expectedx+(profile[1]-profile[0]) if i%2==0 else expectedx
            self.assertAlmostEqual(float(d['X']),dst)
        ys=[float(m.split('Y')[1].split()[0]) for m in h.moves if m.startswith('G1 Y')]
        self.assertEqual(len(ys),profile[4]-1)
        for i,y in enumerate(ys,1):self.assertAlmostEqual(y,expectedy+i*profile[5])
        self.assertIn('G1 E-0.6 F1800',h.moves) if profile[8]==.6 else None
        self.assertIn('RESTORE_GCODE_STATE NAME=KMAX_START_PURGE_STATE MOVE=0',h.commands)
    def test_fixed_by_default(self):
        h=self.setup_h();h.run('KMAX_START_PURGE XMIN=120 YMIN=120 XMAX=270 YMAX=260')
        self.check_line(h,15,5,h.printer.save_variables.variables.kmax_start_purge)
    def test_selection_model_center(self):
        h=self.setup_h();h.run('KMAX_PURGE_ADAPTIVE')
        self.assertEqual(h.printer.save_variables.variables.kmax_purge_adaptive,1)
        h.printer["exclude_object"]=attrs(dict(objects=[attrs(dict(polygon=[[120,120],[180,120],[180,180],[120,180]]))]))
        h.printer.print_stats.state='printing'
        h.run('KMAX_START_PURGE XMIN=120 YMIN=120 XMAX=270 YMAX=260')
        self.check_line(h,107.5,108.8,h.printer.save_variables.variables.kmax_start_purge)
        self.assertEqual(h.printer.save_variables.variables.kmax_start_purge,[15.,100.,5.,.28,4,.4,60.,10.,.6,2.])
        h.printer.print_stats.state='standby';h.reset();h.run('KMAX_PURGE_FIXED')
        self.assertEqual(h.printer.save_variables.variables.kmax_purge_adaptive,0)
        h.run('KMAX_START_PURGE');self.check_line(h,15,5,h.printer.save_variables.variables.kmax_start_purge)
    def test_left_right_and_reverse(self):
        for bounds,expected in [('XMIN=1 YMIN=50 XMAX=10 YMAX=90',5),('XMIN=285 YMIN=50 XMAX=299 YMAX=90',210)]:
            h=self.setup_h();h.run('KMAX_PURGE_ADAPTIVE');h.run('KMAX_START_PURGE '+bounds)
            self.check_line(h,expected,38.8,h.printer.save_variables.variables.kmax_start_purge)
        h=self.setup_h();h.run('KMAX_PURGE_ADAPTIVE')
        p=[100.,15.,25.,.28,3,-.8,45.,9.,.6,2.]
        h.printer.save_variables.variables["kmax_start_purge"]=p
        h.run('KMAX_START_PURGE XMIN=100 YMIN=100 XMAX=200 YMAX=200')
        self.check_line(h,192.5,90,p)
    def test_missing_and_no_space(self):
        for args in ['', ' XMIN=100 YMIN=12 XMAX=180 YMAX=70',' XMIN=100 YMIN=30 XMAX=180 YMAX=301']:
            h=self.setup_h();h.run('KMAX_PURGE_ADAPTIVE')
            with self.assertRaises(Reject):h.run('KMAX_START_PURGE'+args)
            self.assertEqual(h.moves,[])
        h=self.setup_h();h.run('KMAX_PURGE_ADAPTIVE')
        h.printer.save_variables.variables["kmax_start_wipe"]=[100.,200.,108.,4.,5,30.,35.]
        with self.assertRaises(Reject):h.run('KMAX_START_PURGE XMIN=120 YMIN=120 XMAX=180 YMAX=180')
        self.assertEqual(h.moves,[])
    def test_jog_absolute(self):
        for axis in 'XYZ':
            for d in [-50,-25,-10,-5,-1,-.5,-.1,.1,.5,1,5,10,25,50]:
                h=self.setup_h()
                h.printer.gcode_move.gcode_position=xyz(100,100,100)
                h.printer.gcode_move.position=xyz(100,100,100.15)
                h.run('KJ %s=%s F=20'%(axis,d))
                self.assertEqual(h.commands[0],'G90')
                self.assertIn('G0 %s%s F1200'%(axis,float(100+d)),h.commands)
                self.assertNotIn('G91',h.commands)
                self.assertIn('RESTORE_GCODE_STATE NAME=KMAX_SCREEN_JOG MOVE=0',h.commands)
        h=self.setup_h()
        h.printer.gcode_move.gcode_position['x']=300
        h.printer.gcode_move.position['x']=300
        with self.assertRaises(Reject):h.run('KJ X=50 F=20')
        self.assertFalse(h.commands)
        h=self.setup_h()
        h.printer.print_stats.state='printing'
        with self.assertRaises(Reject):h.run('KJ X=10 F=20')
        self.assertFalse(h.commands)
if __name__=='__main__':unittest.main(verbosity=2)
