#!/usr/bin/env python3
"""Fresh-install R13 development kit and OTA, based on the verified R12 release."""
import argparse, json, pathlib, runpy, shutil, subprocess, sys, tempfile, zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent
B=runpy.run_path(str(HERE/'build-release-r11.py'))
ROOT=B['ROOT']; KROOT=B['KROOT']
need=B['need']; sha=B['sha']; digest=B['digest']; once=B['once']
files=B['files']; writezip=B['writezip']; manifest=B['manifest']
KIT='Alliance-Barracuda-USB-Installer-Development-R12.zip'
NEW_KIT=KIT.replace('R12.zip','R13.zip')
IMAGE='CR4CU220812S12_ota_X2000E_V1.1.0.27.20261224.img'
OLD_INNER='51a76457a61bb84fa1e083ce5fd6656cf9d007c5c8b9b2ae038fca77fa19ecee'
OLD_CAL='987fa2e3c499c759f522dc5abca001196437f47714cbeb6fe4b84b5a0f6021c2'
CAL='c501aee57375c61ace0e5fbe391f1c528cadb2268aea94cbd855c5188f8a9ca7'
HANDOFF='b37e601cc675f6fde04934a8828c11029d90e82266f2325f776c43682b03f77a'
EXPECTED={KIT:'e0d8502e31c7435da4f81644e971d56f3bfbf4552bfff2309f3a363164552170',
          IMAGE:'57b470bc46ca785279363f27cd9a878bd1c5497c4e0fab1adf9c0d3ed8f0d087'}

def patch_release(src,dst):
    old=files(src);rows=manifest(old)
    k=ROOT+'payload/backend/cfsc_calibration.py'
    need(digest(old[k])==OLD_CAL,'R12 calibrator mismatch')
    cal=(HERE/'cfsc-calibration-r13.py').read_bytes()
    need(digest(cal)==CAL,'Calibrator differs from owner-confirmed printer checksum')
    compile(cal,k,'exec')
    gentle=HERE/'Alliance-DXC-Gentle-Handoff-R1.py'
    need(sha(gentle)==HANDOFF,'Gentle handoff installer mismatch')
    need(runpy.run_path(str(gentle))['patch'](cal.decode())==cal.decode(),'Verified handoff not already installed')
    changes={k:cal,ROOT+'tests/test_staging.py':once(old[ROOT+'tests/test_staging.py'],OLD_CAL.encode(),CAL.encode()),
             ROOT+'tests/test_gentle_handoff.py':(HERE/'test-gentle-handoff-r13.py').read_bytes(),
             ROOT+'FIRST-SETUP.md':(HERE/'README-R13.md').read_bytes()}
    seen=set();newrows=[]
    for row in rows:
        d,n=row.split('  ',1);k=ROOT+n;seen.add(k)
        newrows.append(digest(changes[k])+'  '+n if k in changes else row)
    for k,v in changes.items():
        if k not in seen:newrows.append(digest(v)+'  '+k[len(ROOT):])
    changes[ROOT+'SHA256SUMS']=('\n'.join(newrows)+'\n').encode()
    writezip(src,dst,changes);result=files(dst);manifest(result)
    need({k for k in old if old[k]!=result[k]}==set(changes)&set(old),'Unexpected release change')
    need(sum(map(len,result.values()))<100*1024**2,'Provisioning expansion cap exceeded')
    print('PASS: exact live calibrator included; all other R12 runtime files untouched',flush=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('base','out'):ap.add_argument(n,type=P)
    ap.add_argument('--kit-only',action='store_true')
    a=ap.parse_args();base=a.base.resolve();out=a.out.resolve();out.mkdir(exist_ok=True)
    need(sha(base/KIT)==EXPECTED[KIT],'Wrong R12 kit')
    if not a.kit_only:need(sha(base/IMAGE)==EXPECTED[IMAGE],'Wrong R12 firmware')
    with tempfile.TemporaryDirectory(prefix='r13-') as tmp:
        t=P(tmp);k=files(base/KIT)
        old=t/'old.zip';old.write_bytes(k[KROOT+'release.zip']);need(sha(old)==OLD_INNER,'R12 payload mismatch')
        new=t/'release.zip';patch_release(old,new);inner=sha(new)
        boot=once(k[KROOT+'first-boot.py'],OLD_INNER.encode(),inner.encode())
        build=once(k[KROOT+'build.py'],OLD_INNER.encode(),inner.encode()).replace(b'RC5.7.4 USB R12',b'RC5.7.5 USB R13')
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build,
                 KROOT+'README.txt':(HERE/'README-R13.md').read_bytes()+b'\n'+k[KROOT+'README.txt']}
        writezip(base/KIT,out/NEW_KIT,changes)
        for n,raw in [('first-boot.py',boot),('build.py',build)]:compile(raw,n,'exec')
        extract=t/'manual';zipfile.ZipFile(new).extractall(extract)
        for test in ('test_staging.py','test_gentle_handoff.py'):
            subprocess.check_call([sys.executable,str(extract/ROOT/'tests'/test)])
        subprocess.check_call([sys.executable,str(HERE/'test-tip-profiles.py'),str(extract/ROOT)])
        report={'status':'CALIBRATION HANDOFF OWNER TESTED; FRESH USB BUILD OFFLINE VALIDATED ONLY',
                'baseline':EXPECTED,'calibrator_sha256':CAL,'handoff_installer_sha256':HANDOFF,
                'embedded_sha256':inner,'kit_sha256':sha(out/NEW_KIT)}
        if not a.kit_only:
            kit=t/'kit';kit.mkdir()
            for n in ('ota.py','boot_inventory.py'):(kit/n).write_bytes(k[KROOT+n])
            # Reuse the R11 packer's reviewed readback checks; restrict to two content files.
            source=(HERE/'build-release-r11.py').read_text()
            start=source.index('def make_image(');end=source.index('\ndef main()',start)
            fn=source[start:end]
            fn=once(fn,"digest(old_kit[KROOT+'first-boot.py'])),\n             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}","digest(old_kit[KROOT+'first-boot.py']))}")
            fn=fn.replace('Unexpected R6 image component','Unexpected R12 image component').replace('USB completion parser rejects R11','USB completion parser rejects R13').replace('exactly three USB files changed','exactly two USB files changed')
            ns=dict(B,INNER=OLD_INNER,NEWIMAGE=IMAGE);exec(fn,ns)
            report['image']=ns['make_image'](base/IMAGE,out/IMAGE,kit,k,new,boot,k[KROOT+'finish-usb.py'],t)
        shutil.copyfile(HERE/'Alliance-DXC-Gentle-Handoff-R1.py',out/'Alliance-DXC-Gentle-Handoff-R1.py')
        (out/'RC5.7.5-offline-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    for f in list(out.iterdir()):
        if f.suffix in ('.zip','.img','.py'):(out/(f.name+'.sha256')).write_text(sha(f)+'  '+f.name+'\n')
if __name__=='__main__':main()
