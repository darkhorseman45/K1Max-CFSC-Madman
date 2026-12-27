#!/usr/bin/env python3
"""Render the real Klipper-style Jinja macro code and execute nested macro calls
in a simulated printer. No connection to a printer or motor execution."""
import ast, configparser, copy, math, re, shlex, unittest
from pathlib import Path
import jinja2
ROOT=Path(__file__).resolve().parent.parent
cfg=configparser.RawConfigParser(interpolation=None)
cfg.read([str(ROOT/'optional/K1Max-Macro-Pack-v1/config/00_safety.cfg'),str(ROOT/'optional/K1Max-Macro-Pack-v1/config/30_paper_offset.cfg'),str(ROOT/'optional/K1Max-Macro-Pack-v1/config/70_wipe_purge.cfg')])
env=jinja2.Environment(variable_start_string='{',variable_end_string='}',block_start_string='{%',block_end_string='%}',undefined=jinja2.StrictUndefined)
templates={s.split(' ',1)[1]:env.from_string(cfg[s]['gcode']) for s in cfg.sections() if s.startswith('gcode_macro ')}
class Attr(dict):
    def __getattr__(self,k):
        try:return self[k]
        except KeyError:raise AttributeError(k)
def attrs(x):
    return Attr({k:attrs(v) for k,v in x.items()}) if isinstance(x,dict) else x
def xyz(x,y,z):return Attr(x=x,y=y,z=z)
def fresh():
    return attrs(dict(webhooks=dict(state='ready'),print_stats=dict(state='standby'),virtual_sdcard=dict(is_active=False),
      idle_timeout=dict(state='Ready'),pause_resume=dict(is_paused=False),box=dict(enable=1,state='connect',cutter_state='connect',is_preloading=False,preloading_nums={'1':0},T1=dict(state='connect')),
      toolhead=dict(homed_axes='xyz',axis_minimum=xyz(-5,-2,0),axis_maximum=xyz(306,306,300)),
      gcode_move=dict(position=xyz(100,100,3),gcode_position=xyz(100,100,3),homing_origin=xyz(0,0,0)),
      extruder=dict(can_extrude=True),configfile=dict(settings=dict(extruder=dict(filament_diameter=1.75,nozzle_diameter=.4))),
      save_variables=dict(variables=dict(k1_paper_offset=0)),**{'gcode_macro _KMAX_Z_STATE':dict(active=0)}))
class Reject(RuntimeError):pass
class Harness:
    def __init__(self):
        self.printer=fresh();self.moves=[];self.commands=[]
    def run(self,line):
        words=shlex.split(line); name=words[0] if words else ''
        if not name:return
        if name in templates:
            params=dict(x.split('=',1) for x in words[1:])
            def reject(msg):raise Reject(msg)
            result=templates[name].render(printer=self.printer,params=params,action_raise_error=reject,action_respond_info=lambda x:'')
            for l in result.strip().splitlines():self.run(l.strip())
        elif name=='SAVE_VARIABLE':
            args=dict(x.split('=',1) for x in words[1:])
            self.printer.save_variables.variables[args['VARIABLE']]=ast.literal_eval(args['VALUE'])
        else:
            self.commands.append(line)
            if name=='G1':self.moves.append(line)
    def reset(self):self.moves=[];self.commands=[]
W='XL=30 XR=70 Y=290 Z=2 N=3 SPEED=45 CLEAR=10'
P='X0=15 X1=100 Y=5 Z=0.28 N=4 STEP=0.4 E=60 SPEED=10 RETRACT=0.6 LIFT=2'
class Tests(unittest.TestCase):
    def setUp(self):self.h=Harness()
    def test_saved_profiles(self):
        h=self.h;h.run('KMAX_WIPE_SAVE CONFIRM=1 '+W);h.run('KMAX_PURGE_SAVE CONFIRM=1 '+P)
        self.assertEqual(h.moves,[]);v=h.printer.save_variables.variables
        self.assertEqual(v['kmax_start_wipe'],[30.,70.,290.,2.,3,45.,10.])
        self.assertEqual(v['kmax_start_purge'],[15.,100.,5.,.28,4,.4,60.,10.,.6,2.])
        self.assertEqual(v['k1_paper_offset'],0)
        h.printer.print_stats.state='printing';h.run('KMAX_START_WIPE')
        self.assertEqual(sum(m.startswith('G1 X30.0 F2700.0') for m in h.moves),3)
        self.assertEqual(sum(m.startswith('G1 X70.0 F2700.0') for m in h.moves),2)
        self.assertIn('RESTORE_GCODE_STATE NAME=KMAX_START_WIPE_STATE MOVE=0',h.commands)
        h.reset();h.run('KMAX_START_PURGE')
        extrusion=[float(re.search(r' E(-?[\d.]+)',m)[1]) for m in h.moves if ' E' in m and ' X' in m]
        self.assertEqual(extrusion,[15.]*4)
        self.assertEqual(sum(extrusion),60)
        self.assertTrue(any('E-0.6' in m for m in h.moves))
        self.assertIn('RESTORE_GCODE_STATE NAME=KMAX_START_PURGE_STATE MOVE=0',h.commands)
    def test_preview(self):
        for which,params in [('WIPE',W),('PURGE',P)]:
            self.h.reset();self.h.printer.extruder.can_extrude=False
            self.h.run('KMAX_'+which+'_TEST CONFIRM=1 PREVIEW=1 '+params)
            self.assertFalse(any(' E' in m for m in self.h.moves))
            heights=[float(re.search(r' Z([\d.]+)',m)[1]) for m in self.h.moves if ' Z' in m]
            self.assertTrue(all(z>=3 for z in heights))
    def test_fail_before_move(self):
        for line in ['KMAX_START_WIPE','KMAX_START_PURGE','KMAX_WIPE_TEST CONFIRM=1 '+W.replace('Z=2','Z=-1'),
                     'KMAX_WIPE_TEST CONFIRM=1 '+W.replace('XR=70','XR=310'),
                     'KMAX_WIPE_TEST CONFIRM=1 '+W.replace('N=3','N=1.5'),
                     'KMAX_PURGE_TEST CONFIRM=1 '+P.replace('E=60','E=200'),
                     'KMAX_WIPE_SAVE '+W,'KMAX_PURGE_SAVE CONFIRM=1 '+P.replace('Y=5','Y=306')]:
            with self.subTest(line=line):
                self.h.reset()
                with self.assertRaises(Reject):self.h.run(line)
                self.assertEqual(self.h.moves,[])
    def test_state_fail(self):
        for key,val in [('toolhead.homed_axes',''),('extruder.can_extrude',False),('box.is_preloading',True),('pause_resume.is_paused',True),('print_stats.state','printing')]:
            h=Harness();a,b=key.split('.');h.printer[a][b]=val
            with self.subTest(key=key),self.assertRaises(Reject):h.run('KMAX_PURGE_TEST CONFIRM=1 PREVIEW=0 '+P)
            self.assertEqual(h.moves,[])
    def test_offset_and_live_axis_limits(self):
        h=self.h;h.printer.gcode_move.homing_origin.z=.12
        with self.assertRaises(Reject):h.run('KMAX_WIPE_TEST CONFIRM=1 '+W)
        h.printer.gcode_move.homing_origin.z=0
        h.printer.toolhead.axis_maximum.x=55
        with self.assertRaises(Reject):h.run('KMAX_WIPE_TEST CONFIRM=1 '+W)
        self.assertEqual(h.moves,[])
if __name__=='__main__':unittest.main(verbosity=2)
