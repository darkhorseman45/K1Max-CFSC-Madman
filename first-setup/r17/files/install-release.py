#!/usr/bin/env python3
"""Fresh, fingerprinted installation. Stages files; activation is separate."""
import argparse, dis, grp, hashlib, json, marshal, os, pathlib, runpy, shutil, stat, subprocess, sys, tempfile, types, zipfile
from urllib.request import urlopen
P=pathlib.Path
PACKAGE=P(__file__).resolve().parent
DATA=P('/usr/data')
BASE=DATA/'K1Max-CFSC-Release'
GUPPY=DATA/'GuppyScreen-CFS-C-FB1-Boot'
CAL=DATA/'GuppyScreen-CFS-C-Calibrator'
FLUIDD=DATA/'fluidd'
ACTIVE=P('/usr/share/klipper/klippy/extras/box_control.pyc')
CFG=DATA/'printer_data/config'
STOCK='0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e'
JULY_STOCK='e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200'
MODIFIED='4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5'
VERSIONS=('1.0.0.26','1.0.0.27')
LIMIT=100*1024*1024
def need(x,msg):
    if not x: raise RuntimeError(msg)
def sha(raw): return hashlib.sha256(raw).hexdigest()
CHUNK=64*1024
def file_sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(CHUNK),b''): h.update(block)
    return h.hexdigest()
def stream_write(p, source, mode=0o644):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f: shutil.copyfileobj(source,f,CHUNK)
    p.chmod(mode)
def copy_file(src,dst,mode=0o644):
    with src.open('rb') as f: stream_write(dst,f,mode)
def query(objects):
    with urlopen('http://127.0.0.1:7125/printer/objects/query?'+objects,timeout=5) as r:
        return json.load(r)['result']['status']
def idle():
    s=query('webhooks&print_stats&idle_timeout&virtual_sdcard&pause_resume&box')
    b=s['box']
    need(s['webhooks']['state']=='ready' and s['print_stats']['state'] in ('standby','complete','cancelled') and s['idle_timeout']['state'].lower() in ('idle','ready') and s['virtual_sdcard']['is_active'] is False and s['pause_resume']['is_paused'] is False,'Printer not idle/ready')
    need(b.get('enable')==1 and b.get('state') in ('connect','idle','ready') and b.get('is_preloading') in (False,0,'0','false') and all(v==0 for v in b.get('preloading_nums',{}).values()) and any(b.get('T'+str(i),{}).get('state')=='connect' for i in range(1,5)),'Native CFS not connected or still preloading')
    need(all(b.get('T%d'%i,{}).get('five_way_sensor')==0 for i in range(1,5) if b.get('T%d'%i,{}).get('state')=='connect'),'Five-way sensor occupied')
    need(b.get('cutter_filament_sensor') in (0,'0') and b.get('cutter_state') in ('connect','idle','ready'),'Unload and verify cutter sensor first')
    sensor=query('filament_switch_sensor%20filament_sensor')['filament_switch_sensor filament_sensor']
    need(sensor.get('filament_detected') is False,'Unload and verify head/rear sensor first')
    return s
def verify_package():
    seen=set()
    for line in (PACKAGE/'SHA256SUMS').read_text().splitlines():
        h,name=line.split('  ',1)
        rel=pathlib.PurePosixPath(name)
        need(len(h)==64 and all(c in '0123456789abcdef' for c in h) and not rel.is_absolute()
             and '..' not in rel.parts and name not in seen,'Bad package manifest entry: '+name)
        seen.add(name)
        p=PACKAGE/name
        need(p.is_file() and not p.is_symlink() and file_sha(p)==h,'Package checksum mismatch: '+name)
    required={'install-release.py','payload/guppy/guppyscreen','payload/guppy/binary.sha256',
              'payload/guppy/mirror.css','payload/fluidd/guppy-screen-link.css',
              'payload/backend/cfsc_calibration.py','payload/backend/cfsc_tip_lab.py',
              'addons/sick-fish-brand/stage.py','addons/sick-fish-brand/guppyscreen','addons/sick-fish-brand/update-center.py','addons/system-backup/stage-u23.py','addons/system-backup/ui-update.zip','addons/system-backup/package-hashes.json','addons/direct-update/stage-u22.py','addons/direct-update/update-center-u22.py','addons/print-preview/guppyscreen-english','addons/english-console/source/english-console.js','addons/purge-position/purge-position.py','runtime/memory-tune.sh','runtime/control.py','runtime/nginx.conf','runtime/start-passive.sh','runtime/auto-update.py',
              'payload/guppy/wifi_static.py','payload/guppy/wifi-check-idle.py',
              'payload/guppy/wifi-network-start.sh','payload/guppy/update-center-tool/update-center.py',
              'optional/K1Max-Macro-Pack-v1/config/70_wipe_purge.cfg'}
    need(required <= seen,'Incomplete package manifest')

def walk(c):
    yield c
    for v in c.co_consts:
        if isinstance(v,types.CodeType): yield from walk(v)
def native_check(raw):
    need(sys.version_info[:2]==(3,8),'Native controller requires Python 3.8')
    digest=sha(raw)
    need(digest in (STOCK,JULY_STOCK),'Unsupported or previously patched controller: '+digest)
    code=marshal.loads(raw[16:])
    classes=[c for c in walk(code) if c.co_name=='BoxAction']
    need(len(classes)==1,'Unexpected BoxAction class')
    fn=[c for c in classes[0].co_consts if isinstance(c,types.CodeType) and c.co_name=='extrude_process']
    need(len(fn)==1,'Unexpected extrude_process')
    c=fn[0]; ins={i.offset:i for i in dis.get_instructions(c)}
    need(c.co_argcount==4 and c.co_varnames[:4]==('self','addr','num','stage') and ins[34].opname=='LOAD_CONST' and ins[34].argval==7 and ins[36].opname=='COMPARE_OP' and ins[36].argval=='==' and ins[42].opname=='LOAD_CONST' and ins[44].opname=='INPLACE_ADD' and c.co_consts[1:6]==(b'\x01',b'\x02',b'\x04',b'\x08',('A','B','C','D')),'Stage 7 layout mismatch')
    b=ins[42].argval
    need(isinstance(b,bytes) and len(b)==1 and 1<=b[0]<=8,'Invalid native feed')
    need(all(any(c.co_name==n for c in walk(code)) for n in ('MulticolorBoxController','PrinterAction','get_filament_sensor_state','get_measuring_wheel')),'Required native entry points missing')
    return code,b[0]
def archive_entries(archive):
    with zipfile.ZipFile(archive) as z:
        files={}
        size=0
        for i in z.infolist():
            name=i.filename.rstrip('/')
            p=pathlib.PurePosixPath(name)
            need(name and not p.is_absolute() and '\\' not in name and all(c not in ('','.','..') for c in name.split('/')),'Unsafe archive entry '+name)
            need(not stat.S_ISLNK(i.external_attr>>16),'Symlink in archive')
            if i.is_dir(): continue
            need(name not in files,'Duplicate archive path')
            size+=i.file_size
            need(size<=LIMIT,'Fluidd archive too large')
            files[name]=i
        for f in ('index.html','config.json','release_info.json'): need(f in files,'Missing Fluidd archive file '+f)
        need(files['release_info.json'].file_size <= 65536,'Oversize Fluidd release metadata')
        m=json.loads(z.read(files['release_info.json']))
        need(m.get('project_name')=='fluidd' and m.get('project_owner')=='fluidd-core' and m.get('version')=='v1.38.2','Expected official Fluidd v1.38.2 release metadata')
        # Stream through all members to check CRC, without retaining the UI in RAM.
        for info in files.values():
            with z.open(info) as source:
                while source.read(CHUNK): pass
        return files
def extract_fluidd(archive,files,dest):
    with zipfile.ZipFile(archive) as z:
        for name,info in files.items():
            need(z.getinfo(name)==info or (z.getinfo(name).CRC==info.CRC and z.getinfo(name).file_size==info.file_size),'Fluidd archive changed after check')
            with z.open(info) as source: stream_write(dest/name,source)
def write(p, raw, mode=0o644):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f: f.write(raw)
    p.chmod(mode)
def check(args):
    need(os.geteuid()==0,'Run as root via SSH')
    verify_package()
    model=subprocess.check_output(['/usr/apps/usr/bin/x2000_get_sn_mac.sh','model'],timeout=5,text=True).strip()
    need(model in ('CR-K1 Max','GS-01'),'Unexpected machine model: '+model)
    need(args.firmware in VERSIONS,'Declare firmware based on printer About screen')
    for p in (BASE,GUPPY,CAL,FLUIDD,DATA/'patch.sh',DATA/'box_control.pyc'):
        need(not p.exists() and not p.is_symlink(),'Existing installation or hook: '+str(p)+'; use audit, not fresh install')
    need(P('/sys/class/graphics/fb1/virtual_size').read_text().strip()=='800,480' and P('/sys/class/graphics/fb1/bits_per_pixel').read_text().strip()=='32','Unexpected display geometry')
    need(P('/dev/input/event0').is_char_device(),'Expected touchscreen device')
    need((CFG/'box.cfg').is_file() and (CFG/'form_tip.json').is_file(),'Native config files missing')
    need(shutil.disk_usage(DATA).free>220*1024*1024,'Need at least 220 MiB free persistent storage')
    need(shutil.which('nginx') is not None,'Native nginx not found')
    idle()
    actual=ACTIVE.resolve()
    need(not any(l.split()[1]==str(actual) for l in P('/proc/mounts').read_text().splitlines() if len(l.split())>1),'Controller already bind-mounted')
    raw=actual.read_bytes()
    code,feed=native_check(raw)
    need(P('/etc/version').read_text().strip()=='K1MAX_V1.1.0.27.20260703' and sha(raw)==JULY_STOCK,
         'R17 requires the reviewed July 2026 base firmware and stock CFS-C driver')
    for name,expected in {'extras/creality_safe_home.pyc': '20ad0ebbc87cec7d1987f49645aea1e78846bf1ee79ef8e7e8861722a154cc9a', 'extras/homing.pyc': '5fd21540ce18c8b98efce80c4abbe3cd787d24b34dfd4e30c26a1cede925ee21', 'kinematics/corexy.pyc': 'bde92bb6a7b1291aa8f24c476d31eb7b6ee9c977ed45d11230153d3a67be6653', 'extras/gcode_macro_cmd.pyc': '39c48380b3ea4eee4c25d185a22bff8d616112009452b57f3eb628b9b1e3d64a', 'extras/prtouch_v3_wrapper.pyc': '5044ec028a155443071d5cfc77ea97ef7918a75edffef9977b10c43b96968118', 'extras/bed_mesh.pyc': 'fb36e516703ff39b063f8ff3fde16d7ee89febf5c15ecddcbec30d91f00e7260', 'extras/virtual_sdcard.pyc': '48dd85f8901a6653696461f26591265cab6b97f86df97a723e181d5a61154786'}.items():
        p=ACTIVE.parent.parent/name
        need(p.is_file() and file_sha(p)==expected,'Unreviewed native module: '+name)
    files=archive_entries(args.fluidd)
    print('PASS: model, declared firmware, display, native fingerprint and stage 7, idle sensors, Fluidd metadata. Original feed %d mm.'%feed)
    return raw,code,feed,files
def install(args):
    raw,code,feed,files=check(args)
    gid=grp.getgrnam('creality').gr_gid
    made=[]
    def mkdir(p,mode=0o755):
        p.mkdir(mode=mode)
        made.append(p)
    try:
        mkdir(BASE); mkdir(GUPPY); mkdir(CAL); mkdir(FLUIDD)
        # Group write only where Klipper must autosave profile and backups.
        os.chown(CAL,0,gid); CAL.chmod(0o775)
        for n in ('cfsc_calibration.py','cfsc_tip_lab.py'):
            write(CAL/n,(PACKAGE/'payload/backend'/n).read_bytes())
        write(CAL/'native-box_control.pyc',raw)
        loader="""import marshal as _gc_marshal
import importlib.util as _gc_import
import logging as _gc_logging
with open(%r, 'rb') as _gc_native:
    exec(_gc_marshal.loads(_gc_native.read()[16:]), globals(), globals())
try:
    _gc_spec = _gc_import.spec_from_file_location('guppy_cfsc_calibration', %r)
    _gc_addon = _gc_import.module_from_spec(_gc_spec)
    _gc_spec.loader.exec_module(_gc_addon)
    _gc_addon.attach(globals(), %r)
except Exception:
    _gc_logging.exception('Guppy CFS calibration disabled; native driver retained')
""" % (str(CAL/'native-box_control.pyc'),str(CAL/'cfsc_calibration.py'),sha(raw))
        wrapper=raw[:16]+marshal.dumps(compile(loader,code.co_filename,'exec'))
        write(BASE/'box_control.pyc',wrapper)
        write(BASE/'install.json',json.dumps({'native_sha256':sha(raw),'wrapper_sha256':sha(wrapper),'declared_firmware':args.firmware,'feed':feed,'mode':args.mode,'target':str(ACTIVE.resolve())},indent=2).encode())
        for name in ('box.cfg','form_tip.json','printer.cfg'):
            write(BASE/'original-config'/name,(CFG/name).read_bytes(),0o600)
        for p in (PACKAGE/'payload/guppy').rglob('*'):
            if p.is_file(): copy_file(p,GUPPY/p.relative_to(PACKAGE/'payload/guppy'),0o755 if p.suffix=='.sh' or p.name=='guppyscreen' else 0o644)
        cfg=json.loads((GUPPY/'guppyconfig.json').read_text())
        # Guppy sysinfo source maps Never to -1.
        need(cfg['display_sleep_sec']==-1,'Unexpected Guppy sleep setting')
        if args.remote: write(GUPPY/'remote.enabled',b'')
        # Manager is separately enabled by the operator once DHCP is healthy.
        # No network settings or credentials are changed during staging.
        extract_fluidd(args.fluidd,files,FLUIDD)
        for f in (PACKAGE/'payload/fluidd').iterdir():
            if f.name=='guppy-index-snippet.html': continue
            write(FLUIDD/f.name,f.read_bytes())
        runpy.run_path(str(PACKAGE/'addons/direct-update/stage-u22.py'))['fresh'](GUPPY,FLUIDD)
        runpy.run_path(str(PACKAGE/'addons/system-backup/stage-u23.py'))['stage'](GUPPY)
        runpy.run_path(str(PACKAGE/'addons/sick-fish-brand/stage.py'))['stage'](GUPPY)
        need(file_sha(GUPPY/'guppyscreen')=='ba32967a3eeb63051155cc8612cd0993aec8fb8d8853028f7e27b6fe4b42a11d','New setup screen verification failed')
        index=FLUIDD/'index.html'
        body=index.read_bytes()
        snippet=(PACKAGE/'payload/fluidd/guppy-index-snippet.html').read_bytes()
        need(body.count(b'</head>')==1,'Unexpected Fluidd index')
        index.write_bytes(body.replace(b'</head>',snippet+b'\n</head>',1))
        write(FLUIDD/'nginx/nginx.conf',(PACKAGE/'runtime/nginx.conf').read_bytes())
        # No bundled vendor bytecode, no existing printer settings changed.
        for f in (PACKAGE/'runtime').iterdir():
            if f.name!='nginx.conf' and f.is_file(): write(BASE/f.name,f.read_bytes(),0o755 if f.suffix=='.sh' else 0o644)
        write(BASE/'enabled',b'')
        if args.mode=='permanent':
            write(GUPPY/'autostart.enabled',b'')
            write(DATA/'patch.sh',b'#!/bin/sh\n# K1MAX CFSC RELEASE RC5\nsh /usr/data/K1Max-CFSC-Release/boot-hook.sh\n',0o755)
            made.append(DATA/'patch.sh')
        print('Staged. No firmware or config file overwritten. Activate once with: sh /usr/data/K1Max-CFSC-Release/start-passive.sh')
    except BaseException:
        for p in reversed(made):
            if p.is_dir(): shutil.rmtree(p)
            else: p.unlink()
        raise
def audit():
    print('Read-only inventory. Existing installations are never migrated automatically.')
    for p in (ACTIVE,DATA/'box_control.pyc',BASE/'install.json',CAL/'native-box_control.pyc',CAL/'cfsc_calibration.py',GUPPY/'guppyscreen',CFG/'box.cfg',CFG/'form_tip.json',DATA/'patch.sh'):
        if p.is_file(): print(file_sha(p),str(p))
        else: print('MISSING',str(p))
    try:
        print('Native API objects:', ', '.join(query('webhooks&box').keys()))
    except Exception as e: print('API unavailable:',e)
def main():
    a=argparse.ArgumentParser()
    a.add_argument('action',choices=('audit','check','install'))
    a.add_argument('--firmware',choices=VERSIONS)
    a.add_argument('--mode',choices=('passive','permanent'),default='passive')
    a.add_argument('--fluidd',type=P,default=DATA/'fluidd-v1.38.2.zip')
    a.add_argument('--remote',action='store_true',help='Opt in to authenticated Fluidd pointer and mirror')
    args=a.parse_args()
    try:
        if args.action=='audit': audit()
        elif args.action=='check': check(args)
        else: install(args)
    except Exception as e: sys.exit('STOP: '+str(e))
if __name__=='__main__': main()
