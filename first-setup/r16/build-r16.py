#!/usr/bin/env python3
"""Exact R15 rollup of the owner-tested R2 cutter, final screen and wipe/purge.
Only approved files and the validation/deployment plumbing they require change.
"""
import ast,hashlib,json,os,pathlib,runpy,shutil,subprocess,sys,tempfile,zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent
B=runpy.run_path(str(HERE.parent/'r14/build-release-r11.py'))
ROOT=B['ROOT']; KROOT=B['KROOT']; need=B['need']; sha=B['sha']; digest=B['digest']; once=B['once']
files=B['files']; writezip=B['writezip']; manifest=B['manifest']
OLD_MANUAL='Alliance-K1Max-CFSC-Release-RC5.7.7-Setup-Beta.zip'
OLD_KIT='Alliance-Barracuda-USB-Installer-Development-R15.zip'
MANUAL=OLD_MANUAL.replace('5.7.7','5.7.8')
KIT=OLD_KIT.replace('R15.zip','R16.zip')
IMAGE='CR4CU220812S12_ota_X2000E_V1.1.0.27.20261224.img'
OLD_SCREEN='a889cfbc60818d48e88597d2a3900e92a3dbd950072c598c11d5073de4058b52'
SCREEN='3e27ec0e6f6987f69660646e1ad5a55f50b4b5008393dc1ee2980f65044cb638'
DELTA='3f2943a839e1e92c07b624c8a2c2f1e00e9255467baa3d2baf477d7898450e15'
OLD_CAL='20df7e44d6fbbef7f994c41ff1907625f4cfa01e59be98f105105f1ab57a40cc'
CAL='5a3d62512b50e57ec2184a0c335fd6ab24b3fe68f555c8d4bf600cc0abdcac3f'
OLD_CFG='539249b98324566f3ca7c43eadc2e21befe49e7d74018d004869fb514007a514'
CFG='75f031b2c940f3eeef94a1732ed742b97ad2b3c1e3f3f0cfdfa0512725a6e581'
CUT_SCRIPT='98c2323e5a96f97a6301ecd61e3a9036e94c9d2c14df1cf17710b26903c8c981'
SOURCE='5f2d723f2e21cd3997621f748fd4f7012aa121430b13f14b0fd99db37e75e6de'
ORCA='44e2841602d8967d70e9b4064558f1e09bddf223b908bef68cc087d08f83f359'
NATIVE={
 'gcode_macro_cmd.pyc':'39c48380b3ea4eee4c25d185a22bff8d616112009452b57f3eb628b9b1e3d64a',
 'prtouch_v3_wrapper.pyc':'5044ec028a155443071d5cfc77ea97ef7918a75edffef9977b10c43b96968118',
 'gcode_macro.pyc':'7d6eaf36ef6f368ed5a021c18ad09eb491a1f9fa492a691e380ded743ead0a37',
}
def compile38(raw,name):
    ast.parse(raw.decode(),filename=name,feature_version=(3,8))
    compile(raw,name,'exec')

def verified(path,expected):
    raw=path.read_bytes()
    need(digest(raw)==expected,'Unexpected source: '+str(path))
    return raw

def reconstruct_screen(raw):
    need(digest(raw)==OLD_SCREEN,'Unexpected R15 screen')
    with tempfile.TemporaryDirectory(prefix='r16-screen-') as td:
        t=P(td); old=t/'old'; old.write_bytes(raw)
        delta=b''.join(p.read_bytes() for p in sorted((HERE/'patches').glob('screen-*.part')))
        need(digest(delta)==DELTA,'Screen delta mismatch')
        (t/'delta').write_bytes(delta)
        subprocess.check_call(['zstd','-q','-d','--patch-from='+str(old),str(t/'delta'),'-o',str(t/'new')])
        return verified(t/'new',SCREEN)

def macro_installer(raw):
    # Permit only the exact two additions, not arbitrary native overrides.
    old=b"""        need(n.startswith(('gcode_macro KMAX_','gcode_macro _KMAX_')),
             'Native macro override is not permitted')
        need(parser[n].get('gcode'), 'Empty macro '+n)
        need(not parser[n].get('rename_existing'),'Native command override is not permitted')"""
    new=b"""        need(n.startswith(('gcode_macro KMAX_','gcode_macro _KMAX_')) or
             n in ('gcode_macro KJ','gcode_macro NOZZLE_CLEAR'),
             'Native macro override is not permitted')
        need(parser[n].get('gcode'), 'Empty macro '+n)
        if n in ('gcode_macro KJ','gcode_macro NOZZLE_CLEAR'):
            need(sha((BASE/'config/70_wipe_purge.cfg').read_bytes())==b'CFG'.decode(),
                 'Unreviewed wipe/purge config')
        if n=='gcode_macro NOZZLE_CLEAR':
            need(parser[n].get('rename_existing')=='_KMAX_STOCK_NOZZLE_CLEAR',
                 'Unexpected native wipe redirect')
        else:
            need(not parser[n].get('rename_existing'),'Native command override is not permitted')"""
    new=new.replace(b"b'CFG'.decode()",repr(CFG).encode())
    raw=once(raw,old,new)
    old=b"    cmd=api('/printer/gcode/help')\n    missing=REQUIRED-set(cmd)"
    text="    # Saved-wipe replacement is authorized only on the reviewed pressure-probe build.\n"
    text+="    for filename,expected in "+repr(NATIVE)+".items():\n"
    text+="        need((EXTRAS/filename).is_file() and sha((EXTRAS/filename).read_bytes())==expected,\n             'Unreviewed native wipe module: '+filename)\n"
    text+="    cmd=api('/printer/gcode/help')\n    need('KJ' not in cmd and '_KMAX_STOCK_NOZZLE_CLEAR' not in cmd, 'Existing jog or native wipe override')\n    missing=REQUIRED-set(cmd)"
    raw=once(raw,old,text.encode())
    raw=once(raw,b'no active section collisions or native overrides',b'no active section collisions; only reviewed saved-wipe override')
    return raw

def cut_helper(raw):
    raw=once(raw,b'if old == 40:',b'if old == 35:')
    raw=once(raw,b'if old not in (35, 50):',b'if old not in (40, 50):')
    raw=once(raw,b"b'40' + raw[m.end(2):]",b"b'35' + raw[m.end(2):]")
    return raw.replace(b'Cut length: 40 mm',b'Cut length: 35 mm')

def patch_release(src,dst):
    old=files(src); rows=manifest(old)
    rel=lambda x:ROOT+x
    screen_key=rel('addons/sick-fish-brand/guppyscreen')
    cal_key=rel('payload/backend/cfsc_calibration.py')
    cfg_key=rel('optional/K1Max-Macro-Pack-v1/config/70_wipe_purge.cfg')
    need(digest(old[cal_key])==OLD_CAL,'Unexpected R15 calibrator')
    need(digest(old[cfg_key])==OLD_CFG,'Unexpected R15 wipe/purge config')
    verified(HERE/'Alliance-DXC-Cutter-Recovery-R2.py',CUT_SCRIPT)
    cut=runpy.run_path(str(HERE/'Alliance-DXC-Cutter-Recovery-R2.py'))
    cal=cut['prepare'](old[cal_key])
    need(digest(cal)==CAL,'Cutter patch differs')
    need(cut['prepare'](cal)==cal,'Cutter patch not idempotent')
    screen=reconstruct_screen(old[screen_key])
    cfg=verified(HERE/'70_wipe_purge.cfg',CFG)
    inst=rel('install-release.py'); test=rel('tests/test_staging.py')
    pack=rel('optional/K1Max-Macro-Pack-v1/install.py')
    helper=rel('payload/guppy/setup-wizard.py')
    selftest=rel('optional/K1Max-Macro-Pack-v1/self_test.py')
    changes={
        screen_key:screen,cal_key:cal,cfg_key:cfg,
        inst:once(old[inst],OLD_SCREEN.encode(),SCREEN.encode()),
        test:once(once(old[test],OLD_CAL.encode(),CAL.encode()),OLD_SCREEN.encode(),SCREEN.encode()),
        pack:macro_installer(old[pack]),
        helper:cut_helper(old[helper]),
        selftest:once(old[selftest],b"if name.startswith('_') or name.startswith(('KMAX_WIPE_','KMAX_PURGE_','KMAX_START_')):continue",b"if name in ('KJ','NOZZLE_CLEAR') or name.startswith('_') or name.startswith(('KMAX_WIPE_','KMAX_PURGE_','KMAX_START_')):continue"),
        rel('profiles/Orca-K1Max-CFSC-Start-Saved-Z.gcode'):verified(HERE/'Alliance-Orca-Start.gcode',ORCA),
        rel('tests/test_adaptive.py'):(HERE/'test_adaptive.py').read_bytes(),
        rel('tests/test_r16.py'):(HERE/'test_r16.py').read_bytes(),
        rel('source/guided-wipe-r16-overlay.zip'):verified(HERE/'screen-source-overlay.zip',SOURCE),
        rel('FIRST-SETUP.md'):(HERE/'README-R16.md').read_bytes()+b'\n---\n\n'+old[rel('FIRST-SETUP.md')],
    }
    seen=set(); sums=[]
    for row in rows:
        h,n=row.split('  ',1); k=rel(n); seen.add(k)
        sums.append(digest(changes[k])+'  '+n if k in changes else row)
    for k,v in changes.items():
        if k not in seen:sums.append(digest(v)+'  '+k[len(ROOT):])
    changes[rel('SHA256SUMS')]=('\n'.join(sums)+'\n').encode()
    for k,v in changes.items():
        if k.endswith('.py'):compile38(v,k)
    writezip(src,dst,changes)
    new=files(dst);manifest(new)
    need({k for k in old if old[k]!=new[k]}==set(changes)&set(old),'Unapproved release file change')
    need(sum(map(len,new.values()))<100*1024**2,'First-boot expansion cap exceeded')
    return {k[len(ROOT):]:{'old':digest(old[k]) if k in old else None,'new':digest(v)} for k,v in changes.items()}

def verify_assets(base):
    rel=json.loads((base/'release.json').read_text())
    need(rel['tag_name']=='RC5.7.7-setup-beta' and rel['prerelease'] and not rel['draft'],'Wrong published R15')
    entries={x['name']:x for x in rel['assets']}
    for name in (OLD_MANUAL,OLD_KIT,IMAGE):
        a=entries[name];p=base/name
        need(a['state']=='uploaded' and p.stat().st_size==a['size'] and 'sha256:'+sha(p)==a['digest'],'R15 asset mismatch '+name)

def test_release(archive,t):
    extract=t/'manual';zipfile.ZipFile(archive).extractall(extract)
    root=extract/ROOT
    env=dict(os.environ,PYTHONPATH=str(root/'payload/backend'))
    for test in ('test_staging.py','test_wipe_macros.py','test_adaptive.py','test_r16.py','test_tip_lab.py'):
        subprocess.check_call([sys.executable,str(root/'tests'/test)],env=env)
    subprocess.check_call([sys.executable,str(root/'optional/K1Max-Macro-Pack-v1/self_test.py')],env=env)

def usb(base,out):
    verify_assets(base);out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='r16-') as td:
        t=P(td);k=files(base/OLD_KIT);old=t/'old.zip'
        old.write_bytes(k[KROOT+'release.zip']);inner=sha(old)
        need(inner==sha(base/OLD_MANUAL),'R15 embedded/manual differ')
        new=out/MANUAL;report=patch_release(old,new);newinner=sha(new)
        boot=once(k[KROOT+'first-boot.py'],inner.encode(),newinner.encode())
        build=once(k[KROOT+'build.py'],inner.encode(),newinner.encode()).replace(b'RC5.7.7 USB R15',b'RC5.7.8 USB R16')
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build}
        writezip(base/OLD_KIT,out/KIT,changes)
        result=files(out/KIT)
        need(set(result)==set(k) and {n for n in k if k[n]!=result[n]}==set(changes),'Unapproved USB kit change')
        for n,r in [('first-boot.py',boot),('build.py',build)]:compile38(r,n)
        test_release(new,t)
        kit=t/'kit';kit.mkdir()
        for n in ('ota.py','boot_inventory.py'):(kit/n).write_bytes(k[KROOT+n])
        # Use the already-reviewed image rebuilding procedure with an unchanged
        # finish-usb worker, kernel, RTOS and every native filesystem member.
        s=(HERE.parent/'r14/build-release-r11.py').read_text()
        fn=s[s.index('def make_image('):s.index('\ndef main()',s.index('def make_image('))]
        fn=once(fn,"digest(old_kit[KROOT+'first-boot.py'])),\n             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}","digest(old_kit[KROOT+'first-boot.py']))}")
        fn=fn.replace('Unexpected R6 image component','Unexpected R15 image component').replace('USB completion parser rejects R11','USB completion parser rejects R16').replace('exactly three USB files changed','exactly two USB files changed')
        ns=dict(B,INNER=inner,NEWIMAGE=IMAGE);exec(fn,ns)
        image=ns['make_image'](base/IMAGE,out/IMAGE,kit,k,new,boot,k[KROOT+'finish-usb.py'],t)
        (out/'RC5.7.8-offline-validation.json').write_text(json.dumps({'status':'Owner verified installed screen/wipe/home/purge and cutter patch; combined fresh USB image offline verified only','baseline':'RC5.7.7-setup-beta USB R15','changed_members':report,'embedded_sha256':newinner,'image':image},indent=2)+'\n')
    (out/'Alliance-Orca-Start.gcode').write_bytes(verified(HERE/'Alliance-Orca-Start.gcode',ORCA))
    (out/'Alliance-SickFish-R16-source-overlay.zip').write_bytes(verified(HERE/'screen-source-overlay.zip',SOURCE))
    for p in list(out.iterdir()):
        if p.suffix in ('.zip','.img','.gcode'):(out/(p.name+'.sha256')).write_text(sha(p)+'  '+p.name+'\n')
if __name__=='__main__':
    if sys.argv[1]=='usb':usb(*map(P,sys.argv[2:]))
    elif sys.argv[1]=='manual-test':
        src,out=map(P,sys.argv[2:]);patch_release(src,out)
        with tempfile.TemporaryDirectory() as td:test_release(out,P(td))
    else:raise SystemExit('usb BASE OUT or manual-test R15_ZIP OUT_ZIP')
