import ast,logging,hashlib
from pathlib import Path
from types import SimpleNamespace as NS
path=Path(__file__).resolve().parents[1]/'payload/backend/cfsc_calibration.py'
updated=path.read_text()
assert 'handoff_extrusion=[0]' in updated
assert '_EXACT_FEED = 3' in updated
assert '    while extruded < 120:' in updated
assert '        chunk=min(10,120-extruded)' in updated
assert 'ALLIANCE CFS APPROACH SPEED' in updated
tree=ast.parse(updated)
chosen=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('_alliance_dxc_gentle_forward','_exact_after_head')]
ns={'logging':logging}
exec(compile(ast.Module(body=chosen,type_ignores=[]),'test','exec'),ns)
class Sim:
    def __init__(self,feed,grasp=True,fail=False,head=True,planner=True):
        self.t=1.0;self.moves=[];self.pulses=[];self.stages=[];self.waits=0;self.start=0;self.end=0;self.move=None;self.callback=None;self.fail=fail;self.grasp=grasp
        self.switch=NS(filament_present=head)
        self.controller=NS(box_action=self, printer_action=NS(filament_switch_sensor=NS(runout_helper=self.switch)),first_in_extrude=True)
        self.printer=NS(lookup_object=lambda k:self if planner else NS())
        self.cal=NS(c=self.controller, active_slot="T1A", sample={}, candidate=feed, state_ok=0, printer=self.printer, reactor=self, gcode=self, _physical=lambda:(1,1), _phase=lambda *_:None, _wheel=lambda *_:0)
        self.move_queue=NS(get_last=lambda:self.move)
        self.mcu=NS(estimated_print_time=lambda t:t)
    def monotonic(self):return self.t
    def pause(self,t):self.t=t
    def get_last_move_time(self):return self.t
    def register_lookahead_callback(self,c):self.callback=c
    def flush_step_generation(self):
        self.start=self.t+0.2
        self.end=self.start+self.move.accel_t+self.move.cruise_t+self.move.decel_t
        self.callback(self.end)
    def run_script_from_command(self,cmd):
        if cmd.startswith('G0 E'):
            value=int(cmd.split()[1][1:]);self.moves.append(value)
            assert cmd.endswith('F450')
            self.move=NS(accel_t=.01,cruise_t=value/7.5-.02,decel_t=.01)
        if cmd=='M400':
            self.t=max(self.t,self.end);self.waits+=1
    def move_distance(self,addr,direction,distance):
        self.pulses.append((distance,self.start<=self.t<self.end))
        if self.fail:raise ValueError('native rejection')
        return 0
    def extrude_process(self,addr,num,stage):
        self.stages.append(stage);return 0
    def get_buffer_state(self,addr):
        return 1 if len(self.moves)==1 else 0
    def respond_info(self,*_):pass
for feed in range(3,11):
    s=Sim(feed)
    ns['_exact_after_head'](s.cal,s.controller,1,'A',ValueError)
    assert sum(s.moves)==120, s.moves
    assert s.pulses==[(feed,True)],s.pulses
    assert s.moves[:2]==[feed,10] and all(i==6 for i in s.stages)
print('PASS 3–10 mm: one native forward pulse, F450 gear movement in progress, 120 mm total, native buffer fill unchanged')
for kwargs in ({'head':False},{'planner':False}):
    s=Sim(3,**kwargs);b=[0]
    assert ns['_alliance_dxc_gentle_forward'](s.cal,s.controller,1,s,3,b)==0
    assert b==[0] and s.pulses==[(3,False)] and not s.moves
print('PASS fallback retains exactly original native feed without extra E')
s=Sim(3,fail=True);b=[0]
try:ns['_alliance_dxc_gentle_forward'](s.cal,s.controller,1,s,3,b)
except ValueError as e:assert str(e)=='native rejection'
else:raise AssertionError('error swallowed')
assert b==[3] and s.waits==1 and len(s.pulses)==1
print('PASS native error preserved; bounded gear motion completed before returning')
