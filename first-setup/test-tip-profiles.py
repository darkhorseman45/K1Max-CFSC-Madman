import json, pathlib, runpy, tempfile, copy, sys
P=pathlib.Path
HERE=P(__file__).resolve().parent
root=P(sys.argv[1])
api=runpy.run_path(str(root/'payload/backend/cfsc_tip_lab.py'))
m=runpy.run_path(str(HERE/'Alliance-Tip-Profiles-R1.py'))
g=m['install'].__globals__
g['LAB']=root/'payload/backend/cfsc_tip_lab.py'
old=(root/'optional/form_tip-reference.json').read_bytes()
data=api['validate'](json.loads(old)); new=api['validate'](json.loads(m['PROFILE']))
assert len(data)==len(new)==52
assert m['sha'](m['PROFILE'])==m['PROFILE_SHA']
for k,v in data.items():
    if k in ('Generic PLA','Generic PLA-Silk'):
        assert all(x==0 for x in new[k][3::4])
        assert all(x==y for i,(x,y) in enumerate(zip(v,new[k])) if i%4!=3)
    else:assert v==new[k]
print('PASS: all 51 valid; only the two PLA temperature-offset columns changed')
with tempfile.TemporaryDirectory() as tmp:
    core=P(tmp);cfg=core/'form_tip.json';cfg.write_bytes(old);cfg.chmod(0o640)
    g.update(CFG=cfg,CORE=core,idle=lambda *a:None,check_identity=lambda:None)
    state=copy.deepcopy(data)
    g['status']=lambda:{'revision':api['revision'](state),'profiles':state,'dirty':False,'external_change':False}
    def reload(rev):
        assert rev==api['revision'](state), 'Missing or stale reload revision'
        state.clear();state.update(json.loads(cfg.read_bytes()))
    g['reload_live']=reload
    m['install']()
    assert cfg.read_bytes()==m['PROFILE'] and cfg.stat().st_mode&0o777==0o640
    assert len(list((core/'tip-profile-backups').glob('*')))==1
    m['install']()
    assert len(list((core/'tip-profile-backups').glob('*')))==1
    cfg.write_bytes(old);state.clear();state.update(data)
    def fail(rev):
        assert rev==api['revision'](state)
        raise RuntimeError('mock reload failure')
    g['reload_live']=fail
    try:m['install']()
    except RuntimeError:pass
    else:raise AssertionError('Should refuse failed reload')
    assert cfg.read_bytes()==old
    g['status']=lambda:{'revision':api['revision'](state),'profiles':state,'dirty':True,'external_change':False}
    try:m['install']()
    except RuntimeError:pass
    else:raise AssertionError('Should refuse dirty state')
    assert cfg.read_bytes()==old
print('PASS: manual install, repeat, rollback, original permission and dirty-state rejection')
with tempfile.TemporaryDirectory() as tmp:
    core=P(tmp)
    cfg=core/'form_tip.json';cfg.write_bytes(old)
    (core/'original-config').mkdir()
    (core/'original-config/form_tip.json').write_bytes(old)
    (core/'control.py').write_text('def owner(): return False\n')
    g.update(CFG=cfg,CORE=core,idle=lambda *a:None,check_identity=lambda:None)
    assert m['stage_fresh']() is True
    assert cfg.read_bytes()==m['PROFILE']
    assert m['stage_fresh']() is False
    cfg.write_bytes(old+b' ')
    try:m['stage_fresh']()
    except RuntimeError:pass
    else:raise AssertionError('Should refuse config changed after staging')
    assert cfg.read_bytes()==old+b' '
print('PASS: fresh USB stage, idempotence and changed-config refusal')

# Exercise the actual HTTP request rather than replacing the request builder.
import io
rev=api['revision'](data)
sent=[]
def http(req,timeout):
    sent.append(json.loads(req.data.decode())['script'])
    return io.BytesIO(b'{"result":"ok"}')
g['urlopen']=http
m['reload_live'](rev)
assert sent==['CFS_TIP_RELOAD REV='+rev]
print('PASS: real request includes the exact required REV argument')

# Test the real read-side request, too: first-boot stage and live install share this helper.
queries=[]
def read_http(url,timeout):
    queries.append(url)
    return io.BytesIO(b'{"result":{"status":{"probe":"ok"}}}')
g['urlopen']=read_http
for objects in ('box&extruder&heater_bed','cfs_tip_lab&cfs_calibration'):
    assert m['get_status'](objects)=={'probe':'ok'}
assert queries==[
    'http://127.0.0.1:7125/printer/objects/query?box&extruder&heater_bed',
    'http://127.0.0.1:7125/printer/objects/query?cfs_tip_lab&cfs_calibration',
]
print('PASS: real status requests use the full printer objects query URL')
