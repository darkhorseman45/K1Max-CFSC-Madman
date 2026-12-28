from pathlib import Path
import ast,types,math,logging,hashlib,sys
src=(Path(sys.argv[1])/'payload/backend/cfsc_calibration.py').read_text()
assert hashlib.sha256(src.encode()).hexdigest()=='51faa96f2056ca925bc04f7d1b1c42c1a4b069778a722e4429b8df3b3548f758'
tree=ast.parse(src,feature_version=(3,8))
def node(name):
    return next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name)
def runnodes(nodes,env):
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'test','exec'),env)
expected={'cfs_c_form_tip_retrude':'d75d5acf9cc220a4461f0ed6b544e3339e10df35da9c4ba2df33953d55ac7bc9',
'cfs_c_cut_retrude_process':'a4e8e8e24a347fa641390863ce2ae91b7bce8c0847cd04e90700d4f9ef13ece5',
'cfs_c_box_retrude_process':'993becbcad17412d301f1d8be113273149a5049be76c721ac5d55a85463ae2f1'}
attach=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='attach' and n.lineno>src[:src.index('# BEGIN ALLIANCE_DXC_SHARED_FILAMENT_R1')].count('\n'))
env={'math':math,'logging':logging,'SLOTS':tuple('T%d%s'%(i,x) for i in range(1,5) for x in 'ABCD')}
runnodes([node('finite'),node('_alliance_dxc_shared'),node('_alliance_run_filament_motion'),node('_print_handoff_recover')],env)
class Fault(Exception):pass
PLA=[-40.,480.,0.,0.,1.,225.,2.,0.,-40.,480.,0.,-12.]
SILK=[-40.,480.,0.,-14.,1.,225.,2.,0.,-40.,480.,0.,-22.]
class Fake:
    def __init__(self,state='printing',profile=PLA):
        self.status={'speed_factor':.8,'extrude_factor':.95}
        self.events=[]
        self.clock=0
        self.motion=0
        self.head=True
        self.clear_on_probe=2
        self.skip_tip=False
        self.clear_pending=False
        self.clear_on_motion=None
        self.slack_on_motion=False
        self.cal=types.SimpleNamespace(c=self,running=False,extruder='DXC')
        self.printer=types.SimpleNamespace(lookup_object=lambda n: {'cfs_calibration':self.cal,'gcode_move':self}[n])
        self.print_stats=types.SimpleNamespace(state=state)
        self.reactor=types.SimpleNamespace(monotonic=lambda:self.clock,pause=self.pause)
        self.gcode=types.SimpleNamespace(run_script_from_command=self.g,respond_info=lambda x:None,is_mcu_stop=lambda:False)
        self.last_finish_tnn='T1D';self.last_start_tnn='T1C'
        self.box_state=types.SimpleNamespace(get_tn_value=lambda *args:'100001',tip_count=0)
        self.material_data={'100001':{'material_name':'Generic PLA','nozzle_temp':220}}
        self.boxcfg=types.SimpleNamespace(Tn_extrude_temp=220)
        self.form_tip_retrude_data={'Generic PLA':list(profile)}
        self.printer_action=types.SimpleNamespace(get_filament_sensor_state=lambda:self.head)
        self.toolhead=types.SimpleNamespace(get_max_accel=lambda:20000,get_max_accel_to_decel=lambda:10000)
        self.extruder_heater=types.SimpleNamespace(min_extrude_temp=170)
        self.cut_action=Cut(self);self.box_action=Box(self)
    def pause(self,when):
        self.clock=when
        if self.clear_pending:self.head=False;self.clear_pending=False
    def get_status(self,t):return dict(self.status)
    def check_box_online(self,addr):return addr==1
    def g(self,cmd):
        self.events.append(cmd)
        if cmd.startswith('M220 S'):self.status['speed_factor']=float(cmd[6:])/100
        if cmd.startswith('M221 S'):self.status['extrude_factor']=float(cmd[6:])/100
        if cmd.startswith('G0 E'):
            d=float(cmd.split()[1][1:])
            self.motion+=d
            if d<0 and self.slack_on_motion:
                self.box_action.buffer=0
            if self.clear_on_motion is not None and self.motion<=self.clear_on_motion:self.head=False
class Cut:
    def __init__(self,c):self.c=c;self.pos=1
    def get_motor_pos_state(self):return self.pos
    def get_filament_sensor_state(self):return 1
    def motor_move_process(self,d):self.c.events.append(('recover cutter',d));self.pos=1;return 0
    def cfs_c_cut_retrude_process(self,stage):
        self.c.events.append(('cut',stage));self.pos=2 if stage==1 else 1;return 0
class Box:
    def __init__(self,c):
        self.c=c;self.buffer=2;self.probes=0;self.wheel=0.;self.stall=False;self.overshoot=False;self.reject=False;self.stop_fail=False;self.slack_fail=False;self.return_fail=False;self.reassert=False;self.delay_clear=False
    def get_buffer_state(self,addr):return self.buffer
    def get_measuring_wheel(self,addr):return self.wheel
    def set_box_mode(self,addr,mode):self.c.events.append(('mode',addr,mode))
    def retrude_process(self,addr,num,trigger):
        assert self.buffer in (0,1)
        self.c.events.append(('slack',addr,num,trigger))
        if self.slack_fail:return 42
        self.buffer=2;return 0
    def move_distance(self,*args):
        raise AssertionError("R3 must not use artificial handoff pulse")
    def emergency_stop_box(self,addr):
        self.c.events.append(('stop',addr))
        if self.stop_fail:raise Fault('stop failed')
    def cfs_c_box_retrude_process(self,addr,num,stage):
        self.c.events.append(('native return',addr,num,stage))
        if stage==1:
            self.c.events.append(('head at native start',self.c.head))
            if self.return_fail:raise Fault('native return failed')
            if self.delay_clear:self.c.clear_pending=True
            elif not self.reassert:self.c.head=False
        return 0
def load(self,tnn):
    assert self.status=={'speed_factor':1,'extrude_factor':1}
    self.events.append(('native load',tnn))
def tip(self,addr,num):
    self.events.append(('untouched native tip',addr,num))
    return True
def unload(self):
    if not self.skip_tip:self.cfs_c_form_tip_retrude(1,'D')
    self.box_action.cfs_c_box_retrude_process(1,'D',1)
    self.cut_action.cfs_c_cut_retrude_process(1)
    self.box_action.cfs_c_box_retrude_process(1,'D',3)
    self.cut_action.cfs_c_cut_retrude_process(2)
    self.cut_action.cfs_c_cut_retrude_process(1)
    self.cut_action.cfs_c_cut_retrude_process(2)
Fake.extrude_material=load;Fake.retrude_material=unload;Fake.cfs_c_form_tip_retrude=tip
hash_map={unload.__code__.co_code:'f60f98ed8fdd9fda3eb8630646183b66ceebbbd7dc67be0eff0ab232bcc3f010',
tip.__code__.co_code:expected['cfs_c_form_tip_retrude'],
Cut.cfs_c_cut_retrude_process.__code__.co_code:expected['cfs_c_cut_retrude_process'],
Box.cfs_c_box_retrude_process.__code__.co_code:expected['cfs_c_box_retrude_process']}
env.update({'hashlib':types.SimpleNamespace(sha256=lambda b:types.SimpleNamespace(hexdigest=lambda:hash_map[b])),
'_alliance_shared_previous_attach':lambda *a:None,'_EXACT_FINGERPRINTS':('verified',)})
runnodes([attach],env)
env['attach']({'MulticolorBoxController':Fake,'BoxAction':Box,'CutAction':Cut,'ActionError':Fault,'STATE_OK':0},'verified')
def moves(c):return [e for e in c.events if isinstance(e,str) and e.startswith('G0 E')]
def motion_groups(c):
    groups=[]
    for s in moves(c):
        d,f=s.split()[1:];d=float(d[1:]);f=float(f[1:])
        if groups and groups[-1][1]==f and (groups[-1][0]<0)==(d<0):
            groups[-1]=(groups[-1][0]+d,f)
        else:groups.append((d,f))
    return groups

c=Fake();c.extrude_material('T1D')
assert c.events==['M220 S100','M221 S100',('native load','T1D'),'M221 S95','M220 S80']
print('PASS shared native load restores motion factors')
all_events=[]
for state in ('printing','standby','paused','complete'):
    c=Fake(state);c.retrude_material()
    assert c.form_tip_retrude_data['Generic PLA']==PLA
    assert motion_groups(c)==[(-40,480),(1,225),(-40,480)]
    assert ('head at native start',True) in c.events
    assert c.events.index(('native return',1,'D',1))>c.events.index('M104 S220.0')
    assert c.clock==2 and c.box_action.probes==0
    assert c.status=={'speed_factor':.8,'extrude_factor':.95}
    assert c.events.count(('cut',1))==2 and c.events.count(('cut',2))==2
    all_events.append(c.events)
assert all(e==all_events[0] for e in all_events)
c=Fake(profile=SILK);c.retrude_material()
assert motion_groups(c)==[(-40,480),(1,225),(-40,480)]
assert [e for e in c.events if isinstance(e,str) and e.startswith('M109')]==['M109 S206.0','M109 S198.0']
c=Fake();c.box_action.delay_clear=True;c.retrude_material();assert c.clock==2.5
c=Fake();c.skip_tip=True;c.head=False;c.retrude_material()
assert ('head at native start',False) in c.events
print('PASS native return starts after saved profile while switch occupied, manual cleared path, shared contexts and delayed switch confirmation')
def blocked(c,msg,started=True):
    c.last_finish_tnn=None;c.last_start_tnn=None
    try:c.retrude_material()
    except Fault as e:assert msg in str(e),(str(e),msg)
    else:raise AssertionError('unsafe operation accepted')
    assert not any(isinstance(e,tuple) and e[0]=='cut' for e in c.events)
    assert (('native return',1,'D',1) in c.events)==started
    assert c.events.count(('stop',1))==1
    assert c.status=={'speed_factor':.8,'extrude_factor':.95}
c=Fake();c.box_action.reassert=True;blocked(c,'head still occupied')
c=Fake();c.box_action.return_fail=True;blocked(c,'native return failed')
c=Fake();c.skip_tip=True;blocked(c,'tip sequence not completed',False)
c=Fake();c.cut_action.pos=2;blocked(c,'cut home failed',False)
c=Fake();c.box_action.reassert=True;c.box_action.stop_fail=True;blocked(c,'CFS stop unconfirmed')
print('PASS true failures stop, detected slot recovered, no cut with occupied switch, no native return without completed tip')
