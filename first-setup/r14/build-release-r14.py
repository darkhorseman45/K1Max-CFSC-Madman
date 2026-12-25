#!/usr/bin/env python3
"""R14 reproducible manual / USB assets from the exact R12 development kit."""
import argparse,ast,base64,hashlib,json,os,pathlib,runpy,shutil,subprocess,sys,tempfile,zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent
B=runpy.run_path(str(HERE/'build-release-r11.py'))
ROOT=B['ROOT']; KROOT=B['KROOT']
need=B['need']; sha=B['sha'];digest=B['digest'];once=B['once']
files=B['files'];writezip=B['writezip'];manifest=B['manifest']
KIT='Alliance-Barracuda-USB-Installer-Development-R12.zip'
NEW_KIT=KIT.replace('R12.zip','R14.zip')
MANUAL='Alliance-K1Max-CFSC-Release-RC5.7.6-Setup-Beta.zip'
IMAGE='CR4CU220812S12_ota_X2000E_V1.1.0.27.20261224.img'
EXPECTED={KIT:'e0d8502e31c7435da4f81644e971d56f3bfbf4552bfff2309f3a363164552170',
          IMAGE:'57b470bc46ca785279363f27cd9a878bd1c5497c4e0fab1adf9c0d3ed8f0d087'}
OLD_INNER='51a76457a61bb84fa1e083ce5fd6656cf9d007c5c8b9b2ae038fca77fa19ecee'
OLD_CAL='987fa2e3c499c759f522dc5abca001196437f47714cbeb6fe4b84b5a0f6021c2'
CAL='20df7e44d6fbbef7f994c41ff1907625f4cfa01e59be98f105105f1ab57a40cc'
OLD_SCREEN='4e810903b02aa2de3d6d144814ef7700ac16c664e934046d7db00b54d534f5a3'
SCREEN='a889cfbc60818d48e88597d2a3900e92a3dbd950072c598c11d5073de4058b52'
TIP='c73c0dbfe2adb05839cd651506da63596f84b3719aec5d05ee394aba1bb8654e'
MIRROR='fcea8a9c4483c808eb3c1c725274bba7725a2325e99a28bab45c567f14cf792e'
# This staged helper runs only for a deliberate clean-stock manual install.
FRESH_ACTIVATE=b'''#!/usr/bin/env python3
import pathlib,runpy,subprocess,sys
P=pathlib.Path
D=P('/usr/data')
B=D/'K1Max-CFSC-Release'
G=D/'GuppyScreen-CFS-C-FB1-Boot'
HERE=P(__file__).resolve().parent
tip=runpy.run_path(str(HERE/'optional/Alliance-Tip-Profiles-R1.py'))
tip['check_identity']()
control=runpy.run_path(str(B/'control.py'))
control['idle'](True)
if control['owner']():
    raise SystemExit('STOP: Core already active. Do not stage fresh defaults over an existing installation.')
setup=runpy.run_path(str(G/'setup-wizard.py'))
tip['stage_fresh']()
control['idle'](True)
setup['stage_cut']()
setup['init']()
subprocess.check_call(['sh',str(B/'start-passive.sh')],stdin=subprocess.DEVNULL)
tip['verify_active'](*tip['candidate']())
subprocess.Popen(['/usr/bin/python3','-B',str(G/'setup-wizard.py'),'sync'],stdin=subprocess.DEVNULL)
print('PASS: fresh manual setup staged and active. Follow the on-screen wizard.')
'''
def compile38(raw,name):
    ast.parse(raw.decode(),filename=name,feature_version=(3,8))
    compile(raw,name,'exec')
def patch_release(src,dst):
    old=files(src);rows=manifest(old)
    rel=lambda p:ROOT+p
    check=lambda p,h:need(digest(old[rel(p)])==h,'Unexpected R12 '+p)
    check('payload/backend/cfsc_calibration.py',OLD_CAL)
    check('addons/sick-fish-brand/guppyscreen',OLD_SCREEN)
    check('payload/backend/cfsc_tip_lab.py','9562d7a60ac0ca39bcd02b47466f7a014ae70f56a8dbdfb1eb78056df2753c8f')
    cal=(HERE/'cfsc-calibration-r14.py').read_bytes()
    need(digest(cal)==CAL,'Final R2 calibrator mismatch');compile38(cal,'calibrator')
    tip_script=HERE/'Alliance-Tip-Lab-40mm-Simplified-PLA-R1.py'
    mirror_script=HERE/'Alliance-SickFish-Wizard-Mirror-R1.py'
    need(sha(tip_script)==TIP and sha(mirror_script)==MIRROR,'Patch input mismatch')
    tip=runpy.run_path(str(tip_script));mirror=runpy.run_path(str(mirror_script))
    new_screen=tip['patch_screen'](old[rel('addons/sick-fish-brand/guppyscreen')])
    need(digest(new_screen)==SCREEN,'Unexpected R14 screen digest')
    # R12 already uses the approved maniac_wizard asset on its Setup tile.
    import zlib
    art=zlib.decompress(base64.b64decode(mirror['ICON']))
    need(new_screen.count(art)==1,'R12 approved wizard art missing')
    # Do not apply the live R7-derived icon-offset patch to the different R12 binary.
    new_mirror=mirror['patch_mirror'](old[rel('payload/guppy/guppy_mirror.py')])
    need(digest(old[rel('payload/guppy/mirror.js')])==mirror['JS_SHA'],'Browser relay mismatch')
    new_lab,api=tip['patch_backend'](old[rel('payload/backend/cfsc_tip_lab.py')])
    k=rel('optional/Alliance-Tip-Profiles-R1.py')
    # Parse only the literal catalog from the existing fresh-profile installer.
    env={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(old[k].decode()).body
         if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)
         and n.targets[0].id in ('PROFILE','PROFILE_SHA')}
    need(digest(env['PROFILE'])==env['PROFILE_SHA'],'Old catalog mismatch')
    new_profile,data=tip['patch_profiles'](env['PROFILE'],api)
    before=json.loads(env['PROFILE']);after=json.loads(new_profile)
    need({name for name in before if before[name]!=after[name]}==set(tip['NEW']),'Other profile changed')
    need(len(after)==52,'51-material catalog incomplete')
    new_source=once(old[k],('PROFILE = '+repr(env['PROFILE'])).encode(),('PROFILE = '+repr(new_profile)).encode())
    new_source=once(new_source,env['PROFILE_SHA'].encode(),digest(new_profile).encode())
    new_source=new_source.replace(b'Generic PLA and Generic PLA-Silk temperature offsets all 0 C.',b'Generic PLA and Generic PLA-Silk simplified; temperature offsets all 0 C.')
    compile38(new_source,'tip-profile installer')
    changes={
        rel('payload/backend/cfsc_calibration.py'):cal,
        rel('payload/backend/cfsc_tip_lab.py'):new_lab,
        rel('addons/sick-fish-brand/guppyscreen'):new_screen,
        rel('payload/guppy/guppy_mirror.py'):new_mirror,
        k:new_source,
        rel('runtime/boot-hook.sh'):once(old[rel('runtime/boot-hook.sh')],b'python3 "$B/control.py" bind >>',b'python3 -B "$B/control.py" bind </dev/null >>'),
        rel('install-release.py'):once(old[rel('install-release.py')],OLD_SCREEN.encode(),SCREEN.encode()),
        rel('tests/test_staging.py'):once(once(old[rel('tests/test_staging.py')],OLD_CAL.encode(),CAL.encode()),OLD_SCREEN.encode(),SCREEN.encode()),
        rel('fresh-activate.py'):FRESH_ACTIVATE,
        rel('install.sh'):once(old[rel('install.sh')],b' activate) exec sh "$B/start-passive.sh";;',b' fresh-activate) exec /usr/bin/python3 -B "$HERE/fresh-activate.py";;\n activate) exec sh "$B/start-passive.sh";;'),
        rel('QUICK-START.md'):once(old[rel('QUICK-START.md')],b'    sh install.sh activate\n',b'    sh install.sh fresh-activate\n'),
        rel('FIRST-SETUP.md'):(HERE/'README-R14.md').read_bytes(),
        rel('README.md'):(HERE/'README-R14.md').read_bytes()+b'\n---\n\n'+old[rel('README.md')],
    }
    seen=set();newrows=[]
    for row in rows:
        d,n=row.split('  ',1);key=rel(n);seen.add(key)
        newrows.append(digest(changes[key])+'  '+n if key in changes else row)
    for key,v in changes.items():
        if key not in seen:newrows.append(digest(v)+'  '+key[len(ROOT):])
    changes[rel('SHA256SUMS')]=('\n'.join(newrows)+'\n').encode()
    for name,raw in changes.items():
        if name.endswith('.py'):compile38(raw,name)
    writezip(src,dst,changes);result=files(dst);manifest(result)
    need({k for k in old if old[k]!=result[k]}==set(changes)&set(old),'Unapproved payload change')
    need(sum(map(len,result.values()))<100*1024**2,'Provisioning expansion cap exceeded')
    print('PASS: exact R2 backend, R12 screen + Tip Lab, mirror, catalog and startup staged',flush=True)
    return {'calibrator':CAL,'display':SCREEN,'mirror':digest(new_mirror),'tip_lab':digest(new_lab),'tip_catalog':digest(new_profile)}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('base','out'):ap.add_argument(n,type=P)
    ap.add_argument('--kit-only',action='store_true')
    a=ap.parse_args();base=a.base.resolve();out=a.out.resolve();out.mkdir(exist_ok=True)
    need(sha(base/KIT)==EXPECTED[KIT],'Wrong R12 kit')
    if not a.kit_only:need(sha(base/IMAGE)==EXPECTED[IMAGE],'Wrong R12 firmware')
    with tempfile.TemporaryDirectory(prefix='r14-') as td:
        t=P(td);k=files(base/KIT)
        old=t/'old.zip';old.write_bytes(k[KROOT+'release.zip']);need(sha(old)==OLD_INNER,'R12 payload mismatch')
        new=out/MANUAL;report=patch_release(old,new);inner=sha(new)
        boot=once(k[KROOT+'first-boot.py'],OLD_INNER.encode(),inner.encode())
        build=once(k[KROOT+'build.py'],OLD_INNER.encode(),inner.encode()).replace(b'RC5.7.4 USB R12',b'RC5.7.6 USB R14')
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build,
                 KROOT+'README.txt':(HERE/'README-R14.md').read_bytes()+b'\n'+k[KROOT+'README.txt']}
        writezip(base/KIT,out/NEW_KIT,changes)
        for n,raw in [('first-boot.py',boot),('build.py',build)]:compile38(raw,n)
        extract=t/'manual';zipfile.ZipFile(new).extractall(extract)
        for test in ('test_staging.py','test_tip_lab.py'):
            subprocess.check_call([sys.executable,str(extract/ROOT/'tests'/test)],env=dict(os.environ,PYTHONPATH=str(extract/ROOT/'payload/backend')))
        subprocess.check_call([sys.executable,str(HERE/'test-r14.py'),str(extract/ROOT)])
        report.update(status='OWNER R2 PRINT TEST PASSED; COMBINED BUILD OFFLINE ONLY',embedded_sha256=inner,kit_sha256=sha(out/NEW_KIT),ota_built=not a.kit_only)
        if not a.kit_only:
            kit=t/'kit';kit.mkdir()
            for n in ('ota.py','boot_inventory.py'):(kit/n).write_bytes(k[KROOT+n])
            source=(HERE/'build-release-r11.py').read_text()
            start=source.index('def make_image(');end=source.index('\ndef main()',start)
            fn=source[start:end]
            fn=once(fn,"digest(old_kit[KROOT+'first-boot.py'])),\n             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}","digest(old_kit[KROOT+'first-boot.py']))}")
            fn=fn.replace('Unexpected R6 image component','Unexpected R12 image component').replace('USB completion parser rejects R11','USB completion parser rejects R14').replace('exactly three USB files changed','exactly two USB files changed')
            ns=dict(B,INNER=OLD_INNER,NEWIMAGE=IMAGE);exec(fn,ns)
            report['image']=ns['make_image'](base/IMAGE,out/IMAGE,kit,k,new,boot,k[KROOT+'finish-usb.py'],t)
        shutil.copyfile(HERE/'Alliance-SickFish-Wizard-Mirror-R1.py',out/'Alliance-SickFish-Wizard-Mirror-R1.py')
        (out/'RC5.7.6-offline-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    for f in list(out.iterdir()):
        if f.suffix in ('.zip','.img','.py'):(out/(f.name+'.sha256')).write_text(sha(f)+'  '+f.name+'\n')
if __name__=='__main__':main()
