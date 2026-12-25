"""Targeted offline R14 checks. No printer I/O or hardware commands."""
import ast,hashlib,importlib.util,json,logging,pathlib,runpy,sys,types
root=pathlib.Path(sys.argv[1])
cal=root/'payload/backend/cfsc_calibration.py'
lab=root/'payload/backend/cfsc_tip_lab.py'
screen=root/'addons/sick-fish-brand/guppyscreen'
src=cal.read_text()
tree=ast.parse(src,feature_version=(3,8))
nodes={n.name:n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef)}
def method(name,ns):
    exec(compile(ast.Module(body=[nodes[name]],type_ignores=[]),'mock','exec'),ns)
    return ns[name]
ns={'SLOTS':tuple('T1'+c for c in 'ABCD'),'logging':logging}
for n in ('_print_handoff_distance','_print_handoff_stop_box','_print_handoff_after_head'):
    method(n,ns)
class Mock:
    def __init__(self):self.commands=[];self.stops=[]
    def run_script_from_command(self,cmd):self.commands.append(cmd)
    def emergency_stop_box(self,addr):self.stops.append(addr)
    def move_distance(self,*a):raise AssertionError('CFS pulse during print')
g=Mock()
c=types.SimpleNamespace(gcode=g,box_action=g,print_stats=types.SimpleNamespace(state='printing'),is_refilling=False)
calobj=types.SimpleNamespace(c=c,running=False,extruder='DXC',profile={'T1B':{'post_switch_forward_mm':3}})
c.printer=types.SimpleNamespace(lookup_object=lambda _:calobj)
for d in range(3,11):
    calobj.profile['T1B']['post_switch_forward_mm']=d;g.commands=[]
    ns['_print_handoff_after_head'](calobj,c,1,'B',RuntimeError)
    assert g.commands==['M83',f'G0 E{d} F450']+([f'G0 E{10-d} F35'] if d<10 else [])
c.print_stats.state='standby';g.commands=[]
ns['_print_handoff_after_head'](calobj,c,1,'B',RuntimeError)
assert g.commands==['M83','G0 E10 F35']
c.print_stats.state='printing'
def fail(*a,**kw):raise ValueError('expected')
ns.update(print_scope={id(c)},print_load=fail,original=lambda *a:'native',exact_load=lambda *a:'cal')
select=method('select_load',ns)
try:select(c,'T1B')
except ValueError as e:assert str(e)=='expected'
else:raise AssertionError('failure swallowed')
assert g.stops==[1]
calobj.running=True;calobj._dxc_exact_mode=True;calobj.active_slot='T1B'
assert select(c,'T1B')=='cal'
calobj.running=False;ns['print_scope']=set()
assert select(c,'T1B')=='native'
ns['native_tool_change']=fail
scoped=method('scoped_tool_change',ns)
try:scoped(c,'T1B')
except ValueError:pass
else:raise AssertionError('failure swallowed')
assert g.stops==[1,1] and not ns['print_scope']
# catalog and editor retain the verified operating values
l=runpy.run_path(str(lab))
assert l['LIMITS'][0]==(-40,40)
tip=runpy.run_path(str(root/'optional/Alliance-Tip-Profiles-R1.py'))
data=l['validate'](json.loads(tip['PROFILE']))
assert len(data)==52
assert hashlib.sha256(tip['PROFILE']).hexdigest()==tip['PROFILE_SHA']
for name,shape,last in [('Generic PLA',[-10,6000,8,0,2.,300,2,0,-10,3600,1,0],19),('Generic PLA-Silk',[-4,6000,8,0,1,200,3,0,-16,3600,2,0],20)]:
    assert data[name]==shape+[-40,6000,0,0]*2+[-last,6000,0,0]
assert '_PRINT_UNLOAD_TEMP = 208' in src and '_PRINT_UNLOAD_F = 480' in src
assert 'ALLIANCE_DISABLE_STOCK_L_PURGE_R1' in src
assert b'bind </dev/null' in (root/'runtime/boot-hook.sh').read_bytes()
assert b"('down','move','up','cancel','tap','drag')" in (root/'payload/guppy/guppy_mirror.py').read_bytes()
print('PASS: R14 print handoff/no pulse, failure stop, calibration fallback, 51-material catalog, 40 mm Tip Lab, print unload, startup and mirror')
