#!/usr/bin/env python3
"""Set stage-7 override to 4 mm and retain one cutter endpoint read before normal loading."""
import base64, hashlib, json, marshal, os, shutil, sys, time, types, dis, zlib
from pathlib import Path
from urllib.request import urlopen
ROOT=Path('/usr/data/GuppyScreen-CFS-C-Calibrator')
NATIVE=ROOT/'native-box_control.pyc'
LOADER=Path('/usr/data/box_control.pyc')
ACTIVE=Path('/usr/share/klipper/klippy/extras/box_control.pyc')
META=ROOT/'native-install.json'
PROFILE=ROOT/'profile.json'
ADDON=ROOT/'cfsc_calibration.py'
OLD='4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5'
STOCK='0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e'
OLD_ADDON='be34b7246f8c6857adcc5f62822a9014604ffb638d5930a68b5120ebc2d75026'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x,msg):
    if not x:raise RuntimeError(msg)
def read(p):return p.read_bytes()
def query(q):
    with urlopen('http://127.0.0.1:7125/printer/objects/query?'+q,timeout=5) as f:return json.load(f)['result']['status']
def idle():
    s=query('webhooks&print_stats&idle_timeout&pause_resume&virtual_sdcard&box&cfs_calibration')
    need(s['webhooks']['state']=='ready' and s['print_stats']['state'] in ('standby','complete','cancelled')
         and s['idle_timeout']['state'].lower() in ('idle','ready') and not s['pause_resume']['is_paused']
         and not s['virtual_sdcard']['is_active'] and s['box']['state']=='connect'
         and s['box']['cutter_state']=='connect' and not s['box']['is_preloading']
         and not any(s['box']['preloading_nums'].values()) and not s['cfs_calibration']['running'],
         'Printer and CFS-C must be ready and idle')
def walk(c):
    yield c
    for v in c.co_consts:
        if isinstance(v,types.CodeType):yield from walk(v)
def getfeed(raw):
    c=marshal.loads(raw[16:])
    cl=[x for x in walk(c) if x.co_name=='BoxAction']
    need(len(cl)==1,'BoxAction layout mismatch')
    fn=[x for x in cl[0].co_consts if isinstance(x,types.CodeType) and x.co_name=='extrude_process']
    need(len(fn)==1,'extrude_process layout mismatch')
    ins={x.offset:x for x in dis.get_instructions(fn[0])}
    need(ins[34].argval==7 and ins[36].argval=='==' and ins[42].opname=='LOAD_CONST'
         and ins[44].opname=='INPLACE_ADD','Stage 7 layout mismatch')
    val=ins[42].argval
    need(isinstance(val,bytes) and len(val)==1,'Stage 7 value mismatch')
    return val[0]
def replace_fingerprint(c):
    count=0; consts=[]
    for v in c.co_consts:
        if isinstance(v,types.CodeType):
            v,n=replace_fingerprint(v);count+=n
        elif v==OLD:v=STOCK;count+=1
        consts.append(v)
    return c.replace(co_consts=tuple(consts)),count
def replace_once(s,a,b):
    need(s.count(a)==1,'Unexpected calibration source layout')
    return s.replace(a,b,1)
def patch_addon(s):
    # Track each complete native extrude_material invocation, not boot/spool preload.
    # No cutter command, retry, latch, sensor-clearing or unload changes.
    s=replace_once(s,'    original_init = cls.__init__\n',
        '    original_init = cls.__init__\n    original_load = cls.extrude_material\n')
    s=replace_once(s,'    def dispatch(self, addr, num, stage):\n        cal = holder.get("cal")\n',
        '''    def checked_load(self, *args, **kwargs):
        previous = holder.get("load")
        holder["load"] = [self, False]
        try:
            return original_load(self, *args, **kwargs)
        finally:
            holder["load"] = previous
    def dispatch(self, addr, num, stage):
        load = holder.get("load")
        if load is not None and not load[1] and getattr(load[0], "box_action", None) is self:
            try:
                pos = load[0].cut_action.get_motor_pos_state()
            except Exception:
                logging.exception("CFS-C pre-feed: cutter position unavailable")
                raise ns["ActionError"]("cut home failed")
            if type(pos) is not int or pos != 1:
                logging.error("CFS-C pre-feed blocked: RIGHT=1 required, read %r", pos)
                raise ns["ActionError"]("cut home failed")
            load[1] = True
            logging.info("CFS-C pre-feed: cutter RIGHT=1 verified")
        cal = holder.get("cal")
''')
    s=replace_once(s,'    cls.__init__ = init\n','    cls.__init__ = init\n    cls.extrude_material = checked_load\n')
    # The old DXC-silk stage-7 override is automatically inactive with stock feed/fingerprint.
    compile(s,str(ADDON),'exec')
    return s
def write(p,b):
    # Preserve ownership, mode, inode (loader is bind mounted).
    with p.open('r+b') as f:
        f.write(b);f.truncate();f.flush();os.fsync(f.fileno())
    need(read(p)==b,'Write verification failed '+str(p))
PREVIOUS_ADDON = "38bc5841a51ed4a680cdf046af93f16f7028baf53b7824b35b02246c8eb8c335"
def four_mm_addon(source):
    fingerprint=sha(source.encode())
    if fingerprint==OLD_ADDON:
        source=patch_addon(source)
    else:
        need(fingerprint==PREVIOUS_ADDON,'Unexpected calibration addon; no changes made')
    # Clone only native stage-7 distance. The stock bytecode stays intact.
    source=replace_once(source,
        '    fn = action_cls.extrude_process\n    factory_feed = feed_constant(fn)\n',
        '    fn = function_for_feed(action_cls.extrude_process, 4)\n    factory_feed = feed_constant(fn)\n')
    compile(source,str(ADDON),'exec')
    return source

def main():
    need(os.geteuid()==0 and sys.version_info[:2]==(3,8),'Run as root with printer Python 3.8')
    need(os.path.samefile(ACTIVE,LOADER),'Expected existing calibration loader bind mount')
    idle()
    original={p:read(p) for p in (NATIVE,LOADER,META,PROFILE,ADDON)}
    stock=read(Path('/usr/data/box_control.stock.pyc')) if sha(original[NATIVE])==OLD else original[NATIVE]
    current=sha(original[NATIVE])
    need(sha(stock)==STOCK and current in (OLD,STOCK),'Unexpected native driver checksum')
    native_feed=6 if current==OLD else 2
    need(getfeed(stock)==2 and getfeed(original[NATIVE])==native_feed,'Unexpected native feed layout')
    need(sha(original[ADDON])==(OLD_ADDON if current==OLD else PREVIOUS_ADDON),
         'Unexpected calibration addon; no changes made')
    m=json.loads(original[META]);p=json.loads(original[PROFILE])
    need(m.get('native_sha256')==current and m.get('wrapper_sha256')==sha(original[LOADER]) and m.get('feed')==native_feed,'Loader metadata mismatch')
    need(p.get('fingerprint')==current,'Profile fingerprint mismatch')
    if current==OLD:
        code,n=replace_fingerprint(marshal.loads(original[LOADER][16:]))
        need(n==1,'Unexpected loader fingerprint layout')
        wrapper=original[LOADER][:16]+marshal.dumps(code)
    else:
        wrapper=original[LOADER]
    m.update(native_sha256=STOCK,wrapper_sha256=sha(wrapper),feed=2)
    p['fingerprint']=STOCK
    for name,record in p.get('slots',{}).items():
        feed=record.get('feed_mm')
        need(type(feed) is int and 1<=feed<=6,'Unknown slot setting '+name)
        if feed!=4: # only the explicitly requested post-feed setting changes
            record['feed_mm']=4
            record['feed_evidence']=False
            record['pulse_mm']=None
    addon=four_mm_addon(original[ADDON].decode()).encode()
    updated={NATIVE:stock,LOADER:wrapper,META:json.dumps(m,indent=2).encode()+b'\n',
             PROFILE:json.dumps(p,indent=2).encode()+b'\n',ADDON:addon}
    d=ROOT/('backup-four-mm-feed-'+str(int(time.time())))
    d.mkdir(mode=0o700)
    for f in original:shutil.copy2(str(f),str(d/f.name))
    idle()
    need(all(read(f)==b for f,b in original.items()),'Files changed during staging')
    try:
        for f,b in updated.items():
            if b!=original[f]:write(f,b)
        need(read(ACTIVE)==wrapper,'Active bind-mount verification failed')
    except BaseException:
        for f,b in original.items():write(f,b)
        raise
    print('SUCCESS: 4 mm stage-7 override installed, stock native bytecode retained.')
    print('One RIGHT=1 check before first native load feed; no latch or added motor motion.')
    print('box.cfg, tip profiles, cutter retraction, Guppy and Fluidd unchanged.')
    print('Backup:',d)
    print('Restart Klipper once while idle to activate.')
if __name__=='__main__':
    try:main()
    except Exception as e:sys.exit('STOP: '+str(e))
