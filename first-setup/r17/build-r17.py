#!/usr/bin/env python3
"""Integrate only the reviewed R17 patches into checksum-pinned published R16 GCode."""
import ast, hashlib, json, os, pathlib, runpy, subprocess, sys, tempfile, zipfile
P=pathlib.Path;HERE=P(__file__).resolve().parent
R16=HERE.parent/'r16';R14=HERE.parent/'r14/build-release-r11.py'
if not R16.exists():R16=HERE.parents[1]/'release-rollup/commit/first-setup/r16';R14=R16.parent/'r14/build-release-r11.py'
B=runpy.run_path(str(R16/'build-r16.py')); ROOT=B['ROOT'];KROOT=B['KROOT'];need=B['need'];sha=B['sha'];digest=B['digest'];files=B['files'];writezip=B['writezip'];manifest=B['manifest'];once=B['once']
TAG='RC5.7.8-setup-beta-gcode'
OLD_MANUAL='Alliance-K1Max-CFSC-Release-RC5.7.8-Setup-Beta-GCode.zip';MANUAL='Alliance-K1Max-CFSC-Release-RC5.7.9-Setup-Beta.zip'
OLD_KIT='Alliance-Barracuda-USB-Installer-Development-R16-GCode.zip';KIT='Alliance-Barracuda-USB-Installer-Development-R17.zip';IMAGE=B['IMAGE']
SCREEN_PATH='addons/sick-fish-brand/guppyscreen';OLD_SCREEN='3e27ec0e6f6987f69660646e1ad5a55f50b4b5008393dc1ee2980f65044cb638';SCREEN='ba32967a3eeb63051155cc8612cd0993aec8fb8d8853028f7e27b6fe4b42a11d';DELTA='39bfe64a06446a8c7366efcbd360bfdd58d3654b97158abcb9878958db4fe528'
def screen(raw):
    need(digest(raw)==OLD_SCREEN,'Unexpected R16 screen')
    delta=b''.join(p.read_bytes() for p in sorted((HERE/'patches').glob('screen-*')))
    need(digest(delta)==DELTA,'Screen delta mismatch')
    with tempfile.TemporaryDirectory() as td:
        t=P(td);(t/'old').write_bytes(raw);(t/'delta').write_bytes(delta)
        subprocess.check_call(['zstd','-q','-d','--patch-from='+str(t/'old'),str(t/'delta'),'-o',str(t/'new')])
        out=(t/'new').read_bytes();need(digest(out)==SCREEN,'Screen readback mismatch');return out

def patch_release(src,dst):
    old=files(src);rows=manifest(old);changes={};plan=json.loads((HERE/'changes.json').read_text())
    mismatches=[n for n,r in plan.items() if (digest(old[ROOT+n]) if ROOT+n in old else None)!=r['old']]
    need(not mismatches,'R16 baseline differs: '+', '.join(mismatches))
    for n,r in plan.items():
        k=ROOT+n
        raw=(HERE/'files'/n).read_bytes();need(digest(raw)==r['new'],'R17 payload differs: '+n)
        if n.endswith('.py'):ast.parse(raw.decode(),filename=n,feature_version=(3,8));compile(raw,n,'exec')
        changes[k]=raw
    # The published baseline's archival instructions are preserved byte-for-byte.
    changes[ROOT+'FIRST-SETUP.md']=changes[ROOT+'R17-README.md']+b'\n---\n\n'+old[ROOT+'FIRST-SETUP.md']
    changes[ROOT+SCREEN_PATH]=screen(old[ROOT+SCREEN_PATH]);seen=set();updated=[]
    for row in rows:
        _,n=row.split('  ',1);k=ROOT+n;seen.add(k);updated.append(digest(changes[k])+'  '+n if k in changes else row)
    for k,v in changes.items():
        if k not in seen:updated.append(digest(v)+'  '+k[len(ROOT):])
    changes[ROOT+'SHA256SUMS']=('\n'.join(updated)+'\n').encode()
    writezip(src,dst,changes);new=files(dst);manifest(new)
    need({n for n in old if old[n]!=new[n]}==set(changes)&set(old),'Unapproved release member change')
    need(sum(map(len,new.values()))<100*1024**2,'First-boot expansion cap exceeded')
    for f in ['profiles/Orca-K1Max-CFSC-Start-Saved-Z.gcode','profiles/Orca-K1Max-CFSC-End.gcode']:
        need(new[ROOT+f]==old[ROOT+f],'Owner slicer code changed')
    return {k[len(ROOT):]:{'old':digest(old[k]) if k in old else None,'new':digest(v)} for k,v in changes.items()}

def tests(archive,t):
    B['test_release'](archive,t)
    subprocess.check_call([sys.executable,str(HERE/'test-r17.py'),str(t/'manual'/ROOT)])

def verified_assets(base):
    rel=json.loads((base/'release.json').read_text());need(rel['tag_name']==TAG and rel['prerelease'] and not rel['draft'],'Incorrect R16 G-code baseline')
    a={v['name']:v for v in rel['assets']}
    for n in (OLD_MANUAL,OLD_KIT,IMAGE):
        p=base/n;r=a[n];need(r['state']=='uploaded' and p.stat().st_size==r['size'] and 'sha256:'+sha(p)==r['digest'],'Published asset mismatch '+n)

def usb(base,out):
    verified_assets(base);out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='r17-') as td:
        t=P(td);k=files(base/OLD_KIT);old=t/'old.zip';old.write_bytes(k[KROOT+'release.zip']);inner=sha(old)
        need(inner==sha(base/OLD_MANUAL),'R16 manual/embedded differ')
        new=out/MANUAL;report=patch_release(old,new);newinner=sha(new)
        boot=once(k[KROOT+'first-boot.py'],inner.encode(),newinner.encode());build=once(k[KROOT+'build.py'],inner.encode(),newinner.encode()).replace(b'RC5.7.8 USB R16',b'RC5.7.9 USB R17')
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build}
        writezip(base/OLD_KIT,out/KIT,changes);result=files(out/KIT)
        need(set(result)==set(k) and {n for n in k if k[n]!=result[n]}==set(changes),'Unexpected USB kit change')
        for n,r in [('first-boot.py',boot),('build.py',build)]:ast.parse(r.decode(),filename=n,feature_version=(3,8));compile(r,n,'exec')
        tests(new,t)
        kit=t/'kit';kit.mkdir()
        for n in ('ota.py','boot_inventory.py'):(kit/n).write_bytes(k[KROOT+n])
        s=R14.read_text();fn=s[s.index('def make_image('):s.index('\ndef main()',s.index('def make_image('))]
        fn=once(fn,"digest(old_kit[KROOT+'first-boot.py'])),\n             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}","digest(old_kit[KROOT+'first-boot.py']))}")
        fn=fn.replace('Unexpected R6 image component','Unexpected R16 image component').replace('USB completion parser rejects R11','USB completion parser rejects R17').replace('exactly three USB files changed','exactly two USB files changed')
        ns=dict(runpy.run_path(str(R14)),INNER=inner,NEWIMAGE=IMAGE);exec(fn,ns)
        image=ns['make_image'](base/IMAGE,out/IMAGE,kit,k,new,boot,k[KROOT+'finish-usb.py'],t)
        (out/'R17-offline-validation.json').write_text(json.dumps({'status':'Offline verified only; individual owner hardware results as documented','baseline':TAG,'manual_changes':report,'embedded_sha256':newinner,'image':image},indent=2)+'\n')
    with zipfile.ZipFile(out/MANUAL) as z:
        (out/'Alliance-Orca-Start.gcode').write_bytes(z.read(ROOT+'profiles/Orca-K1Max-CFSC-Start-Saved-Z.gcode'))
        (out/'Alliance-Orca-End.gcode').write_bytes(z.read(ROOT+'profiles/Orca-K1Max-CFSC-End.gcode'))
        (out/'Alliance-SickFish-R17-source-overlay.zip').write_bytes(z.read(ROOT+'source/r17-screen-overlay.zip'))
    for p in list(out.iterdir()):
        if p.suffix in ('.zip','.img','.gcode'):(out/(p.name+'.sha256')).write_text(sha(p)+'  '+p.name+'\n')
if __name__=='__main__':
    if sys.argv[1]=='usb':usb(*map(P,sys.argv[2:]))
    elif sys.argv[1]=='manual-test':
        src,dst=map(P,sys.argv[2:]);patch_release(src,dst)
        with tempfile.TemporaryDirectory() as td: tests(dst,P(td))
    else:raise SystemExit('usb INPUT_DIR OUTPUT_DIR | manual-test BASE_ZIP OUT_ZIP')
