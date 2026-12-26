#!/usr/bin/env python3
"""Packaging-only R16 G-code addition: exact startup, owner-supplied end."""
import ast, hashlib, json, pathlib, runpy, shutil, subprocess, sys, tempfile, zipfile
P=pathlib.Path
HERE=P(__file__).resolve().parent
# On GitHub the source file is alongside the unchanged R16 startup.
R16=HERE.parent/'r16'
if not R16.exists():R16=HERE.parent/'commit/first-setup/r16'
B=runpy.run_path(str(R16/'build-r16.py'))
ROOT=B['ROOT'];KROOT=B['KROOT'];need=B['need'];sha=B['sha'];digest=B['digest']
files=B['files'];writezip=B['writezip'];manifest=B['manifest'];once=B['once']
OLD_MANUAL=B['MANUAL'];OLD_KIT=B['KIT'];IMAGE=B['IMAGE']
MANUAL=OLD_MANUAL.replace('.zip','-GCode.zip')
KIT=OLD_KIT.replace('.zip','-GCode.zip')
START='profiles/Orca-K1Max-CFSC-Start-Saved-Z.gcode'
END='profiles/Orca-K1Max-CFSC-End.gcode'
README='profiles/README.md'
END_SOURCE=R16/'Alliance-Orca-End.gcode'
if not END_SOURCE.exists():END_SOURCE=HERE/'Alliance-Orca-End.gcode'

def patch_release(src,dst):
    old=files(src);rows=manifest(old)
    need(digest(old[ROOT+START])==B['ORCA'],'R16 start G-code differs')
    need(ROOT+END not in old,'End file already present')
    end=END_SOURCE.read_bytes()
    need(end==b'{if max_layer_z <= 270}\n\nG90\n\n\nG1 Z280 F600\n\n\nG1 X306.0 F6000\n\n\nG1 Y305.5 F6000\n\n{endif}\n\n\nM400\n\n\nEND_PRINT ; Unloads CFS-C filament and turns off heaters and fans\n','Owner-supplied end file differs')
    changes={ROOT+END:end,ROOT+README:(HERE/'profiles-README.md').read_bytes()}
    seen=set();updated=[]
    for row in rows:
        h,n=row.split('  ',1);seen.add(n)
        updated.append(digest(changes[ROOT+n])+'  '+n if ROOT+n in changes else row)
    for k,v in changes.items():
        if k[len(ROOT):] not in seen:updated.append(digest(v)+'  '+k[len(ROOT):])
    changes[ROOT+'SHA256SUMS']=('\n'.join(updated)+'\n').encode()
    writezip(src,dst,changes)
    new=files(dst);manifest(new)
    need(set(new)-set(old)=={ROOT+END} and {n for n in old if old[n]!=new[n]}=={ROOT+README,ROOT+'SHA256SUMS'},'Unexpected release member changes')
    need(new[ROOT+START]==old[ROOT+START],'Startup G-code changed')
    need(sum(map(len,new.values()))<100*1024**2,'First boot expansion cap')
    print('PASS: only new end G-code, profile documentation and manifest changed',flush=True)
    return {'added':END,'updated':[README,'SHA256SUMS'],'start_sha256':digest(new[ROOT+START]),'end_sha256':digest(end)}

def verified_assets(base):
    rel=json.loads((base/'release.json').read_text())
    need(rel['tag_name']=='RC5.7.8-setup-beta' and rel['prerelease'] and not rel['draft'],'Wrong R16 published release')
    a={v['name']:v for v in rel['assets']}
    for n in (OLD_MANUAL,OLD_KIT,IMAGE):
        p=base/n;entry=a[n]
        need(entry['state']=='uploaded' and p.stat().st_size==entry['size'] and 'sha256:'+sha(p)==entry['digest'],'Published R16 asset mismatch '+n)

def usb(base,out):
    verified_assets(base);out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='r16-gcode-') as td:
        t=P(td);k=files(base/OLD_KIT)
        old=t/'old.zip';old.write_bytes(k[KROOT+'release.zip']);inner=sha(old)
        need(inner==sha(base/OLD_MANUAL),'R16 embedded/manual differ')
        new=out/MANUAL;report=patch_release(old,new);newinner=sha(new)
        boot=once(k[KROOT+'first-boot.py'],inner.encode(),newinner.encode())
        build=once(k[KROOT+'build.py'],inner.encode(),newinner.encode())
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build}
        writezip(base/OLD_KIT,out/KIT,changes)
        result=files(out/KIT)
        need(set(result)==set(k) and {n for n in k if k[n]!=result[n]}==set(changes),'Unexpected USB kit change')
        for raw,n in ((boot,'first-boot.py'),(build,'build.py')):
            ast.parse(raw.decode(),filename=n,feature_version=(3,8));compile(raw,n,'exec')
        B['test_release'](new,t)
        kit=t/'kit';kit.mkdir()
        for n in ('ota.py','boot_inventory.py'):(kit/n).write_bytes(k[KROOT+n])
        # Reuse the R16 image procedure with only the embedded ZIP and its
        # first-boot checksum pin replaced; no finish worker or native change.
        s=(R16.parent/'r14/build-release-r11.py').read_text()
        fn=s[s.index('def make_image('):s.index('\ndef main()',s.index('def make_image('))]
        fn=once(fn,"digest(old_kit[KROOT+'first-boot.py'])),\n             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}","digest(old_kit[KROOT+'first-boot.py']))}")
        fn=fn.replace('Unexpected R6 image component','Unexpected R16 image component').replace('USB completion parser rejects R11','USB completion parser rejects R16 G-code package').replace('exactly three USB files changed','exactly two USB files changed')
        ns=dict(runpy.run_path(str(R16.parent/'r14/build-release-r11.py')),INNER=inner,NEWIMAGE=IMAGE);exec(fn,ns)
        image=ns['make_image'](base/IMAGE,out/IMAGE,kit,k,new,boot,k[KROOT+'finish-usb.py'],t)
        (out/'R16-GCode-offline-validation.json').write_text(json.dumps({'status':'Packaging-only R16; offline verified, not physically reflashed','baseline':'RC5.7.8-setup-beta','manual_changes':report,'embedded_sha256':newinner,'image':image},indent=2)+'\n')
    with zipfile.ZipFile(out/MANUAL) as z:
        (out/'Alliance-Orca-Start.gcode').write_bytes(z.read(ROOT+START))
        (out/'Alliance-Orca-End.gcode').write_bytes(z.read(ROOT+END))
    for p in list(out.iterdir()):
        if p.suffix in ('.zip','.img','.gcode'):(out/(p.name+'.sha256')).write_text(sha(p)+'  '+p.name+'\n')

if __name__=='__main__':
    if sys.argv[1]=='manual-test':
        src,dst=map(P,sys.argv[2:]);patch_release(src,dst)
        with tempfile.TemporaryDirectory() as td:B['test_release'](dst,P(td))
    elif sys.argv[1]=='usb':usb(*map(P,sys.argv[2:]))
    else:raise SystemExit('manual-test R16.zip OUTPUT.zip | usb INPUT_DIR OUTPUT_DIR')
