#!/usr/bin/env python3
"""Reconstruct the exact owner-approved R12 kit and pack a verified R11 OTA."""
import argparse, hashlib, json, pathlib, runpy, shutil, struct, subprocess, sys, tempfile, zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent
B=runpy.run_path(str(HERE/'build-release-r11.py'))
ROOT=B['ROOT']; KROOT=B['KROOT']
need=B['need']; sha=B['sha']; digest=B['digest']; once=B['once']
files=B['files']; writezip=B['writezip']; manifest=B['manifest']
KIT='Alliance-Barracuda-USB-Installer-Development-R11.zip'
IMAGE='CR4CU220812S12_ota_X2000E_V1.1.0.27.20261224.img'
NEW_KIT='Alliance-Barracuda-USB-Installer-Development-R12.zip'
OLD_SCREEN='3fdbca014334c832bce9319dc9570ce2c64162af4f1cb84dfccfe888ef6a74cd'
SCREEN='4e810903b02aa2de3d6d144814ef7700ac16c664e934046d7db00b54d534f5a3'
OLD_INNER='772ab16ce0aa52cf314b4fd70c61f0df08fd7bb95d5da274da2ba28c86441b11'
INNER='51a76457a61bb84fa1e083ce5fd6656cf9d007c5c8b9b2ae038fca77fa19ecee'
KIT_SHA='e0d8502e31c7435da4f81644e971d56f3bfbf4552bfff2309f3a363164552170'
EXPECTED={KIT:'3d79959080ea69cd8a99debb15f7424fae6d5340749f6e4fedf3a4b5e08f215a',
 IMAGE:'b28d787d8748b2e3bc76cccac78de07240c675c943a5b93e1bbe49da29369649'}
def patch_release(src,dst,screen):
    old=files(src);rows=manifest(old)
    k=ROOT+'addons/sick-fish-brand/guppyscreen'
    need(digest(old[k])==OLD_SCREEN,'R11 screen mismatch')
    changes={k:screen}
    for n in ('install-release.py','tests/test_staging.py'):
        k=ROOT+n
        changes[k]=once(old[k],OLD_SCREEN.encode(),SCREEN.encode())
    changes[ROOT+'FIRST-SETUP.md']=(HERE/'R12-payload-notes.md').read_bytes()
    seen=set();newrows=[]
    for row in rows:
        d,n=row.split('  ',1);k=ROOT+n;seen.add(k)
        newrows.append(digest(changes[k])+'  '+n if k in changes else row)
    for k,v in changes.items():
        if k not in seen:newrows.append(digest(v)+'  '+k[len(ROOT):])
    changes[ROOT+'SHA256SUMS']=('\n'.join(newrows)+'\n').encode()
    writezip(src,dst,changes);result=files(dst);manifest(result)
    need(set(k for k in old if old[k]!=result[k])==set(changes),'Unexpected release change')
    need(sum(map(len,result.values()))<100*1024**2,'Provisioning expansion cap exceeded')
    need(sha(dst)==INNER,'Reconstructed embedded R12 differs from saved bytes; do not publish')
    print('PASS: exact R12 release, original CFS-C/filament/settings files preserved',flush=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('base','out','screen'):ap.add_argument(n,type=P)
    ap.add_argument('--kit-only',action='store_true',help='Build and test ZIP, not flashable image')
    a=ap.parse_args();base=a.base.resolve();out=a.out.resolve();out.mkdir(exist_ok=True)
    for n,h in EXPECTED.items():need(sha(base/n)==h,'Wrong R11 input: '+n)
    screen=a.screen.read_bytes()
    need(digest(screen)==SCREEN,'R12 display digest mismatch')
    need(screen[:6]==b'\x7fELF\x01\x01' and struct.unpack_from('<H',screen,18)[0]==8,'Not target MIPS ELF')
    with tempfile.TemporaryDirectory(prefix='rc574-') as tmp:
        t=P(tmp);k=files(base/KIT)
        old=t/'old.zip';old.write_bytes(k[KROOT+'release.zip']);need(sha(old)==OLD_INNER,'R11 payload mismatch')
        new=t/'release.zip';patch_release(old,new,screen)
        boot=once(k[KROOT+'first-boot.py'],OLD_INNER.encode(),INNER.encode())
        build=once(k[KROOT+'build.py'],OLD_INNER.encode(),INNER.encode()).replace(b'RC5.7.3 USB R11',b'RC5.7.4 USB R12')
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build,
                 KROOT+'README.txt':(HERE/'R12-payload-notes.md').read_bytes()+b'\n'+k[KROOT+'README.txt']}
        writezip(base/KIT,out/NEW_KIT,changes)
        need(sha(out/NEW_KIT)==KIT_SHA,'Reconstructed R12 kit differs from saved bytes; do not publish')
        print('PASS: R12 kit matches owner-saved ZIP byte for byte',flush=True)
        kit=t/'kit';kit.mkdir()
        for n in ('ota.py','boot_inventory.py'):(kit/n).write_bytes(k[KROOT+n])
        for n,raw in [('first-boot.py',boot),('build.py',build)]:compile(raw,n,'exec')
        extract=t/'manual';zipfile.ZipFile(new).extractall(extract)
        subprocess.check_call([sys.executable,str(extract/ROOT/'tests/test_staging.py')])
        subprocess.check_call([sys.executable,str(HERE/'test-tip-profiles.py'),str(extract/ROOT)])
        report={'status':'OFFLINE VALIDATION ONLY; NOT PHYSICALLY TESTED','baseline':EXPECTED,
                'display_sha256':SCREEN,'embedded_sha256':INNER,'kit_sha256':KIT_SHA}
        if not a.kit_only:
            # Use the audited R11 OTA packer, preserving the R11 header, kernel and RTOS.
            # Exactly two content files in the native filesystem are different.
            source=(HERE/'build-release-r11.py').read_text()
            start=source.index('def make_image(');end=source.index('\ndef main()',start)
            fn=source[start:end]
            fn=once(fn,"digest(old_kit[KROOT+'first-boot.py'])),\n             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}","digest(old_kit[KROOT+'first-boot.py']))}")
            fn=fn.replace('Unexpected R6 image component','Unexpected R11 image component').replace('USB completion parser rejects R11','USB completion parser rejects R12').replace('exactly three USB files changed','exactly two USB files changed')
            ns=dict(B,INNER=OLD_INNER,NEWIMAGE=IMAGE);exec(fn,ns)
            result=ns['make_image'](base/IMAGE,out/IMAGE,kit,k,new,boot,k[KROOT+'finish-usb.py'],t)
            report['image']=result
        (out/'RC5.7.4-offline-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    for f in list(out.iterdir()):
        if f.suffix in ('.zip','.img'):(out/(f.name+'.sha256')).write_text(sha(f)+'  '+f.name+'\n')
if __name__=='__main__':main()
