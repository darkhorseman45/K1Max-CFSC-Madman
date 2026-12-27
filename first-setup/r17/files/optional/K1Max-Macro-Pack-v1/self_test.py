#!/usr/bin/env python3
"""Offline tests: fake Klipper state and temporary installer files. No printer I/O."""
import configparser
import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import tempfile
from unittest import mock
import jinja2

BASE=Path(__file__).resolve().parent
cfg=configparser.RawConfigParser(strict=True,inline_comment_prefixes=('#',';'))
cfg.read([str(p) for p in sorted((BASE/'config').glob('*.cfg'))])
env=jinja2.Environment('{%', '%}', '{', '}', undefined=jinja2.StrictUndefined)
templates={s.split()[1]:env.from_string(cfg[s]['gcode']) for s in cfg.sections() if s.startswith('gcode_macro ')}
class Reject(Exception):pass
def error(msg):raise Reject(msg)
class Sim:
    def __init__(self):
        u={'state':'connect','material_sensor':15,'material_id':['100002','100001','100002','100001'],'color_value':['0000000']*4}
        self.p={
            'print_stats':{'state':'standby'},
            'webhooks':{'state':'ready'},
            'virtual_sdcard':{'is_active':False},
            'pause_resume':{'is_paused':False},
            'idle_timeout':{'state':'Ready'},
            'box':{'enable':1,'state':'connect','cutter_state':'connect',
                   'is_preloading':False,'preloading_nums':{'1':0,'2':0,'3':0,'4':0},
                   'cutter_filament_sensor':0,'T1':u},
            'cfs_calibration':{'running':False,'phase':'Idle','profile_active':True,
                               'factory_feed':6,'probe_mm':10.0,'results':{}},
            'cfs_tip_lab':{'running':False,'revision':'a'*64,'message':'Ready','dirty':False,
                           'external_change':False,'phase':'Idle'},
            'filament_switch_sensor filament_sensor':{'filament_detected':False},
            'toolhead':{'homed_axes':'xyz','position':{'x':150.0,'y':150.0,'z':30.0},'axis_minimum':{'z':-10.0},'axis_maximum':{'z':305.0}},
            'gcode_move':{'position':{'x':150.0,'y':150.0,'z':30.0},'absolute_coordinates':True,'homing_origin':{'z':-0.065},
                          'gcode_position':{'x':150.0,'y':150.0,'z':30.065}},
            'save_variables':{'variables':{}},
            'gcode_macro _KMAX_Z_STATE':{'active':0,'paper':0.1,'old_offset':0.0,'old_absolute':1,'target':0.3,'mesh':0},
        }
        self.calls=[];self.info=[];self.saved={}
    def render(self,name,**params):
        return templates[name].render(printer=self.p,params={k:str(v) for k,v in params.items()},
                           action_raise_error=error,action_respond_info=lambda msg:self.info.append(msg) or '')
    def run(self,name,**params):
        for line in self.render(name,**params).splitlines():
            line=line.strip()
            if not line:continue
            tokens=shlex.split(line);cmd=tokens[0]
            args=dict(x.split('=',1) for x in tokens[1:] if '=' in x)
            if cmd in templates:
                self.run(cmd,**args)
                continue
            self.calls.append(line)
            g=self.p['gcode_move']; pos=self.p['toolhead']['position']
            if cmd=='SET_GCODE_VARIABLE':
                self.p['gcode_macro '+args['MACRO']][args['VARIABLE']]=float(args['VALUE'])
            elif cmd=='SAVE_VARIABLE':
                self.p['save_variables']['variables'][args['VARIABLE']]=float(args['VALUE'])
            elif cmd=='SET_GCODE_OFFSET':
                g['homing_origin']['z']=float(args['Z'])
            elif cmd in ('G90','G91'):g['absolute_coordinates']=cmd=='G90'
            elif cmd=='SAVE_GCODE_STATE':self.saved[args['NAME']]=g['absolute_coordinates']
            elif cmd=='RESTORE_GCODE_STATE':g['absolute_coordinates']=self.saved[args['NAME']]
            elif cmd=='G28':self.p['toolhead']['homed_axes']='xyz'
            elif cmd=='G1':
                for token in tokens[1:]:
                    if token[0] in 'XYZ':
                        k=token[0].lower();v=float(token[1:])
                        p=g['gcode_position']
                        p[k]=v if g['absolute_coordinates'] else p[k]+v
                        pos[k]=p[k]+(g['homing_origin']['z'] if k=='z' else 0)
            elif cmd=='BOX_EXTRUDE_MATERIAL':
                self.p['box']['cutter_filament_sensor']=1
                self.p['filament_switch_sensor filament_sensor']['filament_detected']=True
            elif cmd=='BOX_RETRUDE_MATERIAL':
                self.p['box']['cutter_filament_sensor']=0
                self.p['filament_switch_sensor filament_sensor']['filament_detected']=False

def rejects(sim,name,**kw):
    before=len(sim.calls)
    try:sim.run(name,**kw)
    except Reject:
        assert len(sim.calls)==before,(name,sim.calls[before:])
        return
    raise AssertionError('Expected rejection '+name)

# Render each visible macro with a valid state and plausible arguments, then test
# dynamic guarded sequences separately. No hardware or actual API is involved.
for name in templates:
    assert re.fullmatch('[A-Z_]+[0-9]*',name),name
    if name in ('KJ','NOZZLE_CLEAR') or name.startswith('_') or name.startswith(('KMAX_WIPE_','KMAX_PURGE_','KMAX_START_')) or name=='KMAX_Z_BED_JOG':continue
    s=Sim()
    s.p['save_variables']['variables']['k1_paper_offset']=-0.065
    s.p['gcode_macro _KMAX_Z_STATE']['active']=1 if name.startswith('KMAX_Z_BED_') or name in ('KMAX_Z_PAPER_ACCEPT','KMAX_Z_PAPER_ABORT') else 0
    # Certain macros validate direct inputs during rendering.
    params={'CONFIRM':1,'ENABLE':1,'SLOT':'A' if name=='KMAX_CFS_COLOR' else 'T1A','RGB':'00FF80','VALUE':0.04}
    s.render(name,**params)

s=Sim()
s.run('KMAX_Z_PAPER_START',CONFIRM=1)
assert s.p['gcode_macro _KMAX_Z_STATE']['active']==1
assert 'G28' in s.calls and 'BED_MESH_CALIBRATE' in s.calls
# Target starts at .30; observed paper drag at .035 implies offset -.065.
for _ in range(5):s.run('KMAX_Z_BED_UP_050')
s.run('KMAX_Z_BED_UP_010')
s.run('KMAX_Z_BED_UP_005')
assert abs(s.p['gcode_macro _KMAX_Z_STATE']['target']-.035)<1e-8
rejects(s,'KMAX_Z_BED_UP_025') # lower mechanical bound
s.run('KMAX_Z_PAPER_ACCEPT',CONFIRM=1)
assert s.p['save_variables']['variables']['k1_paper_offset']==-0.065
assert not s.p['gcode_macro _KMAX_Z_STATE']['active']
assert s.p['toolhead']['position']['z']>=10
s.p['print_stats']['state']='printing'
s.p['virtual_sdcard']['is_active']=True
s.run('KMAX_Z_OFFSET_APPLY')
assert s.calls[-1]=='SET_GCODE_OFFSET Z=-0.065 MOVE=1'
for n in ('KMAX_MOVE_HOME_ALL','KMAX_CAL_SCREW_TEST','KMAX_CFS_LOAD_A','KMAX_CFS_UNLOAD','KMAX_HEAT_COOLDOWN','KMAX_Z_PAPER_START'):
    rejects(s,n,CONFIRM=1)
s=Sim();s.run('KMAX_Z_PAPER_START',CONFIRM=1,MESH=0);s.run('KMAX_Z_PAPER_ABORT')
assert 'k1_paper_offset' not in s.p['save_variables']['variables']
assert 'BED_MESH_CALIBRATE' not in s.calls
s=Sim();s.run('KMAX_Z_PAPER_START',CONFIRM=1)
s.p['gcode_move']['gcode_position']['x']=151
rejects(s,'KMAX_Z_BED_UP_005');s.run('KMAX_Z_PAPER_ABORT')
s=Sim();rejects(s,'KMAX_Z_OFFSET_APPLY')
s.p['save_variables']['variables']['k1_paper_offset']=-0.065
s.p['toolhead']['position']['z']=0.2
rejects(s,'KMAX_Z_OFFSET_APPLY')
s=Sim();rejects(s,'KMAX_CFS_LOAD_A')
s.run('KMAX_CFS_LOAD_A',CONFIRM=1)
assert s.calls[-1]=='BOX_EXTRUDE_MATERIAL TNN=T1A'
rejects(s,'KMAX_CFS_LOAD_C',CONFIRM=1)
rejects(s,'KMAX_CFS_CUTTER_CLOSE',CONFIRM=1)
s.run('KMAX_CFS_UNLOAD',CONFIRM=1)
assert 'BOX_RETRUDE_MATERIAL' in s.calls
s.run('KMAX_CFS_CUTTER_OPEN',CONFIRM=1);assert 'CUT_MOTOR_MOVE_PROCESS TRIGGER=RIGHT' in s.calls
s.p['box']['T1']['material_sensor']=0
rejects(s,'KMAX_CFS_LOAD_A',CONFIRM=1)
s=Sim();s.p['box']['is_preloading']=True;rejects(s,'KMAX_CFS_LOAD_A',CONFIRM=1)
s=Sim();s.p['print_stats']['state']='paused';rejects(s,'KMAX_CFS_UNLOAD',CONFIRM=1)
s=Sim();rejects(s,'KMAX_CFS_COLOR',CONFIRM=1,SLOT='A',RGB='BOZ123')
s.run('KMAX_CFS_COLOR',CONFIRM=1,SLOT='A',RGB='08a43f')
assert s.calls[-2]=='BOX_MODIFY_TN_DATA ADDR=1 NUM=A PART=color_value DATA=008A43F'
s=Sim();rejects(s,'KMAX_CFS_AUTO_REFILL',CONFIRM=1)
s.run('KMAX_CFS_AUTO_REFILL',CONFIRM=1,ENABLE=1)
assert s.calls[-1]=='BOX_ENABLE_AUTO_REFILL ENABLE=1'
s=Sim();s.run('KMAX_CFS_TIP_TEST_SILK',CONFIRM=1,SLOT='T1C')
assert 'PROFILE_HEX=47656e6572696320504c412d53696c6b' in s.calls[-1]
s=Sim();rejects(s,'KMAX_FILAMENT_RETRACT',CONFIRM=1)
s=Sim();s.p['toolhead']['position']['z']=279;rejects(s,'KMAX_MOVE_BED_DOWN',DISTANCE=5)
s=Sim();s.p['toolhead']['position']['z']=2;rejects(s,'KMAX_MOVE_BED_UP',DISTANCE=5)
s=Sim();s.run('KMAX_MOVE_BED_UP',DISTANCE=5);assert 'G1 Z-5.0 F300' in s.calls
s=Sim();s.run('KMAX_MOVE_BED_DOWN',DISTANCE=5);assert 'G1 Z5.0 F300' in s.calls
s=Sim();s.p['box']['enable']=0;s.run('KMAX_FILAMENT_RETRACT',CONFIRM=1,DISTANCE=5);assert 'G1 E-5.0 F180.0' in s.calls
s=Sim();s.run('KMAX_CAL_SCREW_TEST',CONFIRM=1)
assert 'SCREWS_TILT_CALCULATE' in s.calls and 'SAVE_CONFIG' not in s.calls
s=Sim();rejects(s,'KMAX_CAL_PID_BED',CONFIRM=1,TEMP=200)
print('PASS: %d visible macro templates; paper calibration, save/apply/abort, no-print and CFS interlocks, bounds, and native command construction' %
      sum(n.startswith('KMAX_') for n in templates))

# Installer transaction simulation: all paths confined to TemporaryDirectory;
# machine/API checks replaced by stubs, ownership set to the current uid/gid.
spec=importlib.util.spec_from_file_location('installer',BASE/'install.py')
i=importlib.util.module_from_spec(spec);spec.loader.exec_module(i)
with tempfile.TemporaryDirectory() as d:
    root=Path(d);i.PRINTER=root/'printer.cfg';i.TARGET=root/'k1_macro_pack';i.BACKUP=root/'backups'
    original=b'[printer]\nkinematics: corexy\n# original config retained\n#*# save config area\n'
    i.PRINTER.write_bytes(original)
    i.live_cfg=lambda:{'config':{'printer':{}},'settings':{},'save_config_pending':False}
    i.check_machine=lambda c: None
    i.idle=lambda:True
    with mock.patch.object(i.os,'geteuid',return_value=0):
        i.install()
        assert i.PRINTER.read_bytes()==i.MARK+original
        assert (i.TARGET/'offset.vars').read_bytes()==b'[Variables]\n'
        # Never overwrite on repeated install.
        try:i.install()
        except RuntimeError:pass
        else:raise AssertionError('reinstall should refuse')
        # Preserve a later edit by removing only the exact marker, not restoring stale backup.
        later=b'# later change\n'
        i.PRINTER.write_bytes(i.PRINTER.read_bytes()+later)
        i.rollback()
        assert i.PRINTER.read_bytes()==original+later
        assert (i.TARGET/'offset.vars').exists()
        assert len(list(i.BACKUP.glob('*/printer.cfg.before')))==2
print('PASS: backup, atomic include edit, refusal to overwrite, surgical rollback preserving later changes')
print('No real API calls, heater commands, or hardware movements performed.')
