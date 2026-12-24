#!/usr/bin/env python3
"""Offline R11 package, using only SHA-verified RC5.5/R6 inputs."""
import copy
import hashlib
import json
import os
import pathlib
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
P=pathlib.Path
HERE=P(__file__).resolve().parent
ROOT='Alliance-K1Max-CFSC-Release-RC5/'
KROOT='Alliance-USB-Installer-Development-R5/'
MANUAL='Alliance-K1Max-CFSC-Release-RC5.5.zip'
KIT='Alliance-Barracuda-USB-Installer-Development-R6.zip'
IMAGE='CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img'
NEWIMAGE=IMAGE.replace('20261222','20261224')
NEW_MANUAL='Alliance-K1Max-CFSC-Release-RC5.7.3-Setup-Beta.zip'
NEW_KIT='Alliance-Barracuda-USB-Installer-Development-R11.zip'
EXPECTED={
 MANUAL:'3968e6893644227c2159e28ddd408346dcab0124c54196e337d7304bdfee45fa',
 KIT:'2f00fff5c0a67c3f409bce0c62462700fc658167fbd3c9989ffaa0742665cd8c',
 IMAGE:'40976bb1db4332fc2b31e34340c252b40cfeef010b72f8e893f93effe16e1349',
}
INNER='9f0f6a132783b55fdcac79ec2483992911addf3390ce7f47b4fa4ad905cce498'
DISPLAY='cbbf215ee60c4028aa28601e9e4fe7f6c97c0579e9ac556c414893ff93da1017'
NATIVE='987fa2e3c499c759f522dc5abca001196437f47714cbeb6fe4b84b5a0f6021c2'
WORKER='4595d6fd66dfeed8a7c4480c9e73afb4ef7a4629106e5a8123f88f8c42b77ea9'

def need(test, msg):
    if not test: raise RuntimeError(msg)
def digest(raw): return hashlib.sha256(raw).hexdigest()
def sha(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
        return h.hexdigest()
def once(raw,a,b):
    need(raw.count(a)==1,'Unexpected source anchor: '+str(a))
    return raw.replace(a,b)
def files(src):
    with zipfile.ZipFile(src) as z:
        need(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),'Invalid ZIP')
        return {i.filename:z.read(i) for i in z.infolist() if not i.is_dir()}
def writezip(src,dst,changes):
    old=files(src)
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as out:
        for i in zin.infolist():
            if i.is_dir():out.writestr(i,b'');continue
            j=copy.copy(i)
            out.writestr(j,changes.get(i.filename,old[i.filename]))
        for k,v in changes.items():
            if k not in old:
                j=zipfile.ZipInfo(k,date_time=(2026,12,24,0,0,0));j.external_attr=0o100644<<16
                out.writestr(j,v,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    expected=dict(old,**changes)
    need(files(dst)==expected,'ZIP readback mismatch')
def manifest(values):
    rows=values[ROOT+'SHA256SUMS'].decode().splitlines()
    for row in rows:
        d,n=row.split('  ',1)
        need(digest(values[ROOT+n])==d,'Manifest mismatch: '+n)
    return rows
def patch_release(src,dst,screen,include_source=False):
    values=files(src);rows=manifest(values)
    for rel,expected in [('payload/backend/cfsc_calibration.py',NATIVE),('addons/sick-fish-brand/guppyscreen',DISPLAY),('addons/sick-fish-brand/update-center.py',WORKER)]:
        need(digest(values[ROOT+rel])==expected,'Baseline differs: '+rel)
    newsha=digest(screen)
    changes={
        ROOT+'addons/sick-fish-brand/guppyscreen':screen,
        ROOT+'payload/guppy/setup-wizard.py':(HERE/'setup-wizard.py').read_bytes(),
        ROOT+'optional/Alliance-Tip-Profiles-R1.py':(HERE/'Alliance-Tip-Profiles-R1.py').read_bytes(),
    }
    rel=ROOT+'install-release.py'
    line=b"        runpy.run_path(str(PACKAGE/'addons/sick-fish-brand/stage.py'))['stage'](GUPPY)\n"
    stage=(line+f"""        need(file_sha(GUPPY/'guppyscreen')=='{newsha}','New setup screen verification failed')
""".encode())
    changes[rel]=once(values[rel],line,stage)
    rel=ROOT+'payload/guppy/run-fb1-trial.sh'
    changes[rel]=once(values[rel],b'REMOTE=0\n',b'''# Reapply a user-selected zone; never block screen startup.
if [ -f "$HERE/setup-wizard-timezone" ]; then
    python3 -B "$HERE/setup-wizard.py" apply-zone >> "$HERE/setup-wizard.log" 2>&1 || true
fi
REMOTE=0
''')
    if ROOT+'tests/test_staging.py' in values:
        rel=ROOT+'tests/test_staging.py'
        changes[rel]=once(values[rel],DISPLAY.encode(),newsha.encode())
    changes[ROOT+'FIRST-SETUP.md']=(HERE/'README-R11.md').read_bytes()
    if include_source:
        for f in (HERE/'source-overlay').rglob('*'):
            if f.is_file():changes[ROOT+'source/first-setup/'+str(f.relative_to(HERE))]=f.read_bytes()
        for test in ('test_setup.py','test_return.cpp','test-touch-wizard-ui.cpp','test-touch-wizard-ui.sh'):
            changes[ROOT+'source/first-setup/'+test]=(HERE/test).read_bytes()
    newrows=[]
    seen=set()
    for row in rows:
        d,n=row.split('  ',1);seen.add(ROOT+n)
        newrows.append((digest(changes[ROOT+n])+'  '+n) if ROOT+n in changes else row)
    for k,v in changes.items():
        if k not in seen:newrows.append(digest(v)+'  '+k[len(ROOT):])
    changes[ROOT+'SHA256SUMS']=('\n'.join(newrows)+'\n').encode()
    writezip(src,dst,changes)
    result=files(dst);manifest(result)
    for k in values:
        if k not in changes:need(result[k]==values[k],'Unapproved change: '+k)
    if not include_source:
        need(sum(map(len,result.values()))<100*1024**2,'R6 provisioning expansion cap exceeded')
    print('PASS: checked payload, native backend and U26 worker unchanged',dst,flush=True)
def update_boot(raw,newsha):
    raw=once(raw,INNER.encode(),newsha.encode())
    raw=once(raw,b"    run(PY,'-B',CORE/'control.py','passive')\n",b'''    # Stage the owner-approved catalog before the first Klipper restart.
    # The original is already backed up by install-release.py.
    tip=runpy.run_path(str(DEST/'optional/Alliance-Tip-Profiles-R1.py'))
    tip['stage_fresh']()
    run(PY,'-B',CORE/'control.py','passive')
    tip['verify_active'](*tip['candidate']())
''')
    raw=once(raw,b'    if macro_ok or plr_ok:\n',b'''    # Exact native cut key, only in a fresh installation and while idle.
    need(ready(),'Printer must be idle with a clear filament path to set the cut length')
    setup = runpy.run_path(str(D/'GuppyScreen-CFS-C-FB1-Boot'/'setup-wizard.py'))
    cut_changed=setup['stage_cut']()
    if macro_ok or plr_ok or cut_changed:
''')
    raw=once(raw,b'    verify_startup()\n',b'''    verify_startup()
    setup['init']()
    subprocess.Popen([PY,'-B',str(D/'GuppyScreen-CFS-C-FB1-Boot'/'setup-wizard.py'),'sync'],stdin=subprocess.DEVNULL)
''')
    raw=raw.replace(b'No motion, saved profile, network setting or Z offset changed.',b'Cut length is 40 mm; no automatic motion, heating or Z offset changes; touchscreen calibration opens first.')
    return raw
def make_image(src,dst,kit,old_kit,embed,boot,finish,working):
    sys.path.insert(0,str(kit))
    import ota,boot_inventory as bi
    r=ota.inspect(src);sq=r['records'][4]
    oldsq=working/'old.squashfs';newsq=working/'new.squashfs'
    with src.open('rb') as f,oldsq.open('wb') as o:
        f.seek(sq['offset']);shutil.copyfileobj(f,o)
    need(sha(oldsq)==sq['sha256'],'Rootfs mismatch')
    tree=working/'tree';check=working/'check'
    subprocess.check_call(['unsquashfs','-d',str(tree),str(oldsq)])
    before=bi.inventory(tree,skip=None);rootst=tree.stat()
    changed={'alliance-usb/release.zip':(embed.read_bytes(),INNER),
             'alliance-usb/first-boot.py':(boot,digest(old_kit[KROOT+'first-boot.py'])),
             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}
    for rel,(raw,expected) in changed.items():
        f=tree/rel;need(f.is_file() and not f.is_symlink() and sha(f)==expected,'Unexpected R6 image component: '+rel)
        st=f.stat();need(st.st_nlink==1,'Unexpected hardlink')
        f.write_bytes(raw);os.utime(f,ns=(st.st_atime_ns,st.st_mtime_ns))
    os.utime(tree,ns=(rootst.st_atime_ns,rootst.st_mtime_ns))
    expected=bi.inventory(tree,skip=None)
    need(before[1]==expected[1] and set(before[0])==set(expected[0]),'Native tree structure changed')
    need({k for k,v in before[0].items() if v!=expected[0][k]}==set(changed),'Unexpected filesystem differences')
    for k in changed:need(before[0][k][:-1]==expected[0][k][:-1],'Metadata changed: '+k)
    subprocess.check_call(['mksquashfs',str(tree),str(newsq),'-comp','lzo','-b','131072','-noappend','-processors','2'])
    need(newsq.stat().st_size<=ota.CAP,'Rootfs exceeds partition')
    subprocess.check_call(['unsquashfs','-d',str(check),str(newsq)])
    need(bi.inventory(check,skip=None)==expected,'SquashFS readback differs')
    off=sq['offset'];prefix=bytearray(src.open('rb').read(off));data=newsq.read_bytes()
    def field(offset,size,value):
        raw=value.encode();need(len(raw)<size,'Metadata too long');prefix[offset:offset+size]=raw.ljust(size,b'\0')
    field(0,128,NEWIMAGE);field(0x100,32,'V1.1.0.27.20261224')
    struct.pack_into('<Q',prefix,0x128,off+len(data))
    struct.pack_into('<I',prefix,ota.HEADER-4,zlib.crc32(prefix[:ota.HEADER-4])&0xffffffff)
    for i in range(6):
        a=ota.HEADER+i*ota.RECORD
        field(a,128,r['records'][i]['name'].replace('20261222','20261224'))
        if i>=4:
            struct.pack_into('<Q',prefix,a+192,len(data))
            struct.pack_into('<I',prefix,a+216,zlib.crc32(data)&0xffffffff)
        struct.pack_into('<I',prefix,a+220,zlib.crc32(prefix[a:a+220])&0xffffffff)
    with dst.open('xb') as o:o.write(prefix);o.write(data)
    result=ota.inspect(dst)
    for a,b in zip(result['records'][:4],r['records'][:4]):
        need(a==dict(b,name=b['name'].replace('20261222','20261224')),'Native kernel/RTOS changed')
    need(result['records'][4]['sha256']==sha(newsq),'Final rootfs mismatch')
    finish_api=runpy.run_path(str(check/'alliance-usb/finish-usb.py'))
    need(finish_api['matches'](dst,newsq),'USB completion parser rejects R11')
    print('PASS: native RTOS and kernel bytes unchanged; exactly three USB files changed',flush=True)
    return result
def main():
    base,out,screen=map(P,sys.argv[1:]);base=base.resolve();out=out.resolve();out.mkdir(exist_ok=True)
    for n,h in EXPECTED.items():need(sha(base/n)==h,'Wrong RC5.5 input: '+n)
    screen=screen.read_bytes()
    need(digest(screen)==(HERE/'screen-r11.sha256').read_text().split()[0],'R11 display digest mismatch')
    need(screen[:6]==b'\x7fELF\x01\x01' and struct.unpack_from('<H',screen,18)[0]==8,'Not MIPS ELF32 LSB')
    patch_release(base/MANUAL,out/NEW_MANUAL,screen,True)
    with tempfile.TemporaryDirectory(prefix='rc56-') as tmp:
        t=P(tmp);k=files(base/KIT)
        old=t/'old.zip';old.write_bytes(k[KROOT+'release.zip']);need(sha(old)==INNER,'Embedded ZIP mismatch')
        new=t/'release.zip';patch_release(old,new,screen)
        newsha=sha(new)
        boot=update_boot(k[KROOT+'first-boot.py'],newsha)
        finish=k[KROOT+'finish-usb.py'].replace(b'20261222',b'20261224')
        # Retain R6 parsing for the verified input; accept R7 and stock too.
        original_ota=k[KROOT+'ota.py']
        ota_raw=once(original_ota,b"ALLIANCE_VERSION='V1.1.0.27.20261222'",b"ALLIANCE_VERSION='V1.1.0.27.20261224'\nR6_VERSION='V1.1.0.27.20261222'")
        ota_raw=once(ota_raw,b'(VERSION,ALLIANCE_VERSION)',b'(VERSION,ALLIANCE_VERSION,R6_VERSION)')
        build=once(k[KROOT+'build.py'],INNER.encode(),newsha.encode()).replace(b'U26 R6',b'RC5.7.3 USB R11').replace(b'20261222',b'20261224')
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'finish-usb.py':finish,KROOT+'ota.py':ota_raw,KROOT+'build.py':build}
        if KROOT+'README.txt' in k:changes[KROOT+'README.txt']=(HERE/'README-R11.md').read_bytes()+b'\n'+k[KROOT+'README.txt'].replace(b'20261222',b'20261224')
        writezip(base/KIT,out/NEW_KIT,changes)
        kit=t/'kit';kit.mkdir()
        (kit/'ota.py').write_bytes(ota_raw);(kit/'boot_inventory.py').write_bytes(k[KROOT+'boot_inventory.py'])
        # compile and test the actual embedded installer without accessing hardware.
        compile(boot,'first-boot.py','exec');compile(finish,'finish-usb.py','exec')
        extract=t/'manual';zipfile.ZipFile(out/NEW_MANUAL).extractall(extract)
        subprocess.check_call([sys.executable,str(extract/ROOT/'tests/test_staging.py')])
        subprocess.check_call([sys.executable,str(HERE/'test-tip-profiles.py'),str(extract/ROOT)])
        result=make_image(base/IMAGE,out/NEWIMAGE,kit,k,new,boot,finish,t)
        (out/'RC5.7.3-offline-validation.json').write_text(json.dumps({'status':'OFFLINE TESTED; NOT PHYSICALLY TESTED','baseline':EXPECTED,'display_sha256':digest(screen),'embedded_sha256':newsha,'image':result},indent=2)+'\n')
    shutil.copyfile(HERE/'Alliance-Tip-Profiles-R1.py',out/'Alliance-Tip-Profiles-R1.py')
    for f in list(out.iterdir()):
        if f.suffix in ('.zip','.img','.py'):(out/(f.name+'.sha256')).write_text(sha(f)+'  '+f.name+'\n')
if __name__=='__main__':main()
