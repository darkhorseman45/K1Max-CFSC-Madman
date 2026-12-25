#!/usr/bin/env python3
"""R15 USB and U28 direct update: exact R14 plus worker ownership fix only."""
import hashlib,json,os,pathlib,runpy,shutil,subprocess,sys,tempfile,zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent
B=runpy.run_path(str(HERE.parent/'r14/build-release-r11.py'))
F=runpy.run_path(str(HERE/'update-permissions.py'))
ROOT=B['ROOT']; KROOT=B['KROOT']; need=B['need']; sha=B['sha']; digest=B['digest']; once=B['once']
files=B['files']; writezip=B['writezip']; manifest=B['manifest']
MANUAL='Alliance-K1Max-CFSC-Release-RC5.7.6-Setup-Beta.zip'
KIT='Alliance-Barracuda-USB-Installer-Development-R14.zip'
IMAGE='CR4CU220812S12_ota_X2000E_V1.1.0.27.20261224.img'
NEW_MANUAL=MANUAL.replace('5.7.6','5.7.7')
NEW_KIT=KIT.replace('R14.zip','R15.zip')
UI='K1Max-Guppy-Barracuda-U28.zip'
WORKER=ROOT+'addons/sick-fish-brand/update-center.py'
LIVE='891bd14ac72e282e5fc643dc20db0dddae4b1b0938ac6e2fed2aa70c1f0e7249'
CHECK='7d255931b7787ebc76af65a466ba92063be80e65f39ced8004bfea9c23948f72'
CAL='20df7e44d6fbbef7f994c41ff1907625f4cfa01e59be98f105105f1ab57a40cc'
R14_SCREEN='a889cfbc60818d48e88597d2a3900e92a3dbd950072c598c11d5073de4058b52'
def verify_assets(base):
    rel=json.loads((base/'release.json').read_text())
    need(rel['tag_name']=='RC5.7.6-setup-beta' and rel['prerelease'] and not rel['draft'],'Wrong R14 published baseline')
    entries={x['name']:x for x in rel['assets']}
    for name in (MANUAL,KIT,IMAGE):
        a=entries[name];p=base/name
        need(a['state']=='uploaded' and p.stat().st_size==a['size'] and 'sha256:'+sha(p)==a['digest'],'R14 asset mismatch '+name)
def patch_release(src,dst):
    old=files(src);rows=manifest(old)
    need(digest(old[ROOT+'payload/backend/cfsc_calibration.py'])==CAL,'Wrong R14 backend')
    need(digest(old[ROOT+'addons/sick-fish-brand/guppyscreen'])==R14_SCREEN,'Wrong R14 display')
    worker=F['patch_worker'](old[WORKER])
    test=ROOT+'tests/test_staging.py'
    changes={WORKER:worker,test:once(old[test],F['OLD'].encode(),digest(worker).encode())}
    sums=[]
    for line in rows:
        h,n=line.split('  ',1);k=ROOT+n
        sums.append((digest(changes[k])+'  '+n) if k in changes else line)
    changes[ROOT+'SHA256SUMS']=('\n'.join(sums)+'\n').encode()
    writezip(src,dst,changes)
    new=files(dst);manifest(new)
    need(set(new)==set(old) and {k for k in old if old[k]!=new[k]}==set(changes),'Unexpected manual file changes')
    need(sum(map(len,new.values()))<100*1024**2,'Provisioning expansion cap exceeded')
    print('PASS: only updater worker and its manifest/test checksums changed in R14 payload',flush=True)
    return digest(worker)
def direct(screen,worker,out):
    raw=screen.read_bytes();need(digest(raw)==LIVE,'Wrong owner-tested screen')
    checks=(LIVE+'  guppyscreen\n').encode();need(digest(checks)==CHECK,'Wrong binary checksum file')
    original=worker.read_bytes();new=F['patch_worker'](original)
    before={'guppyscreen':raw,'binary.sha256':checks,'update-center.py':original}
    after=dict(before,**{'update-center.py':new})
    plan={'schema':1,'base_version':'U26','release':'U28','files':{k:{'old':digest(v),'new':digest(after[k])} for k,v in before.items()}}
    need(plan['files']['guppyscreen']['old']==plan['files']['guppyscreen']['new'] and plan['files']['binary.sha256']['old']==plan['files']['binary.sha256']['new'],'Screen changed')
    out.mkdir(exist_ok=True)
    with zipfile.ZipFile(out/UI,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        z.writestr('update-plan.json',json.dumps(plan,indent=2)+'\n')
        for k,v in after.items():z.writestr(k,v)
    api=runpy.run_path(str(worker))
    with zipfile.ZipFile(out/UI) as z:need(api['ui_validate'](z,'U26','U28')==plan['files'],'U26 validator rejected U28')
    (out/'madman-update.json').write_text(json.dumps({'schema':1,'product':'K1Max-CFS-C-Madman','kind':'incremental','base_version':'U26','release':'U28','asset':UI,'sha256':sha(out/UI)},indent=2)+'\n')
    (out/(UI+'.sha256')).write_text(sha(out/UI)+'  '+UI+'\n')
    print('PASS: direct U28 archive accepted by original U26 validator; both screen files byte-identical; worker only',flush=True)
def usb(base,out):
    verify_assets(base);out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='r15-') as td:
        t=P(td);k=files(base/KIT);old=t/'old.zip';old.write_bytes(k[KROOT+'release.zip'])
        inner=sha(old);need(inner==sha(base/MANUAL),'R14 manual differs from embedded payload')
        new=out/NEW_MANUAL;worker=patch_release(old,new);newinner=sha(new)
        boot=once(k[KROOT+'first-boot.py'],inner.encode(),newinner.encode())
        build=once(k[KROOT+'build.py'],inner.encode(),newinner.encode())
        build=build.replace(b'RC5.7.6 USB R14',b'RC5.7.7 USB R15')
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build}
        writezip(base/KIT,out/NEW_KIT,changes)
        readback=files(out/NEW_KIT)
        need(set(readback)==set(k) and {n for n in k if k[n]!=readback[n]}==set(changes),'Unexpected USB kit changes')
        for n,r in [('first-boot.py',boot),('build.py',build)]:compile(r,n,'exec')
        ext=t/'manual';zipfile.ZipFile(new).extractall(ext)
        subprocess.check_call([sys.executable,str(ext/ROOT/'tests/test_staging.py')])
        kit=t/'kit';kit.mkdir()
        for n in ('ota.py','boot_inventory.py'):(kit/n).write_bytes(k[KROOT+n])
        s=(HERE.parent/'r14/build-release-r11.py').read_text();fn=s[s.index('def make_image('):s.index('\ndef main()',s.index('def make_image('))]
        fn=once(fn,"digest(old_kit[KROOT+'first-boot.py'])),\n             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}","digest(old_kit[KROOT+'first-boot.py']))}")
        fn=fn.replace('Unexpected R6 image component','Unexpected R14 image component').replace('USB completion parser rejects R11','USB completion parser rejects R15').replace('exactly three USB files changed','exactly two USB files changed')
        ns=dict(B,INNER=inner,NEWIMAGE=IMAGE);exec(fn,ns)
        image=ns['make_image'](base/IMAGE,out/IMAGE,kit,k,new,boot,k[KROOT+'finish-usb.py'],t)
        (out/'RC5.7.7-offline-validation.json').write_text(json.dumps({'status':'OFFLINE ONLY; owner still to validate hardware updater/reboot','changed':'Update Center directory ownership; no screen or printer settings changed','worker_sha256':worker,'embedded_sha256':newinner,'image':image},indent=2)+'\n')
    for p in list(out.iterdir()):
        if p.suffix in ('.zip','.img'):(out/(p.name+'.sha256')).write_text(sha(p)+'  '+p.name+'\n')
if __name__=='__main__':
    if sys.argv[1]=='direct':direct(*map(P,sys.argv[2:]))
    elif sys.argv[1]=='usb':usb(*map(P,sys.argv[2:]))
    else:raise SystemExit('direct SCREEN OLD_WORKER OUT or usb BASE OUT')
