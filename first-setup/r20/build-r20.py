#!/usr/bin/env python3
"""Integrate only the reviewed R20 patch into checksum-pinned published R19."""
import ast, hashlib, json, os, pathlib, runpy, subprocess, sys, tempfile, zipfile
P=pathlib.Path;HERE=P(__file__).resolve().parent
R16=HERE.parent/'r16';R14=HERE.parent/'r14/build-release-r11.py'
if not R16.exists():R16=HERE.parents[1]/'release-rollup/commit/first-setup/r16';R14=R16.parent/'r14/build-release-r11.py'
B=runpy.run_path(str(R16/'build-r16.py')); ROOT=B['ROOT'];KROOT=B['KROOT'];need=B['need'];sha=B['sha'];digest=B['digest'];files=B['files'];writezip=B['writezip'];manifest=B['manifest'];once=B['once']
TAG='RC5.7.11-setup-beta'
OLD_MANUAL='Alliance-K1Max-CFSC-Release-RC5.7.11-Setup-Beta.zip';MANUAL='Alliance-K1Max-CFSC-Release-RC5.7.12-Setup-Beta.zip'
OLD_KIT='Alliance-Barracuda-USB-Installer-Development-R19.zip';KIT='Alliance-Barracuda-USB-Installer-Development-R20.zip';IMAGE=B['IMAGE']
def patch_release(src,dst):
    old=files(src);rows=manifest(old);changes={};plan=json.loads((HERE/'changes.json').read_text())
    mismatches=[n for n,r in plan.items() if (digest(old[ROOT+n]) if ROOT+n in old else None)!=r['old']]
    need(not mismatches,'R19 baseline differs: '+', '.join(mismatches))
    for n,r in plan.items():
        k=ROOT+n
        raw=(HERE/'files'/n).read_bytes();need(digest(raw)==r['new'],'R20 payload differs: '+n)
        if n.endswith('.py'):ast.parse(raw.decode(),filename=n,feature_version=(3,8));compile(raw,n,'exec')
        changes[k]=raw
    # The published baseline's archival instructions are preserved byte-for-byte.
    changes[ROOT+'R20-README.md']=(HERE/'README.md').read_bytes()
    changes[ROOT+'FIRST-SETUP.md']=changes[ROOT+'R20-README.md']+b'\n---\n\n'+old[ROOT+'FIRST-SETUP.md']
    seen=set();updated=[]
    for row in rows:
        _,n=row.split('  ',1);k=ROOT+n;seen.add(k);updated.append(digest(changes[k])+'  '+n if k in changes else row)
    for k,v in changes.items():
        if k not in seen:updated.append(digest(v)+'  '+k[len(ROOT):])
    changes[ROOT+'SHA256SUMS']=('\n'.join(updated)+'\n').encode()
    writezip(src,dst,changes);new=files(dst);manifest(new)
    need(set(new)==set(old)|set(changes) and {n for n in old if old[n]!=new[n]}==set(changes)&set(old),'Unapproved release member change')
    need(sum(map(len,new.values()))<100*1024**2,'First-boot expansion cap exceeded')
    for f in ['profiles/Orca-K1Max-CFSC-Start-Saved-Z.gcode','profiles/Orca-K1Max-CFSC-End.gcode']:
        need(new[ROOT+f]==old[ROOT+f],'Owner slicer code changed')
    return {k[len(ROOT):]:{'old':digest(old[k]) if k in old else None,'new':digest(v)} for k,v in changes.items()}

def tests(archive,t):
    B['test_release'](archive,t)
    subprocess.check_call([sys.executable,str(HERE/'test-r20.py'),str(t/'manual'/ROOT)])
    subprocess.check_call([sys.executable,str(HERE/'test-shared.py'),str(t/'manual'/ROOT)])

def verified_assets(base):
    rel=json.loads((base/'release.json').read_text());need(rel['tag_name']==TAG and rel['prerelease'] and not rel['draft'],'Incorrect R19 baseline')
    a={v['name']:v for v in rel['assets']}
    for n in (OLD_MANUAL,OLD_KIT,IMAGE):
        p=base/n;r=a[n];need(r['state']=='uploaded' and p.stat().st_size==r['size'] and 'sha256:'+sha(p)==r['digest'],'Published asset mismatch '+n)

def usb(base,out):
    verified_assets(base);out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='r20-') as td:
        t=P(td);k=files(base/OLD_KIT);old=t/'old.zip';old.write_bytes(k[KROOT+'release.zip']);inner=sha(old)
        need(inner==sha(base/OLD_MANUAL),'R19 manual/embedded differ')
        new=out/MANUAL;report=patch_release(old,new);newinner=sha(new)
        boot=once(k[KROOT+'first-boot.py'],inner.encode(),newinner.encode());build=once(k[KROOT+'build.py'],inner.encode(),newinner.encode()).replace(b'RC5.7.11 USB R19',b'RC5.7.12 USB R20')
        changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build}
        writezip(base/OLD_KIT,out/KIT,changes);result=files(out/KIT)
        need(set(result)==set(k) and {n for n in k if k[n]!=result[n]}==set(changes),'Unexpected USB kit change')
        for n,r in [('first-boot.py',boot),('build.py',build)]:ast.parse(r.decode(),filename=n,feature_version=(3,8));compile(r,n,'exec')
        tests(new,t)
        kit=t/'kit';kit.mkdir()
        for n in ('ota.py','boot_inventory.py'):(kit/n).write_bytes(k[KROOT+n])
        s=R14.read_text();fn=s[s.index('def make_image('):s.index('\ndef main()',s.index('def make_image('))]
        fn=once(fn,"digest(old_kit[KROOT+'first-boot.py'])),\n             'alliance-usb/finish-usb.py':(finish,digest(old_kit[KROOT+'finish-usb.py']))}","digest(old_kit[KROOT+'first-boot.py']))}")
        fn=fn.replace('Unexpected R6 image component','Unexpected R16 image component').replace('USB completion parser rejects R11','USB completion parser rejects R20').replace('exactly three USB files changed','exactly two USB files changed')
        ns=dict(runpy.run_path(str(R14)),INNER=inner,NEWIMAGE=IMAGE);exec(fn,ns)
        image=ns['make_image'](base/IMAGE,out/IMAGE,kit,k,new,boot,k[KROOT+'finish-usb.py'],t)
        (out/'R20-offline-validation.json').write_text(json.dumps({'status':'Offline verified only; individual owner hardware results as documented','baseline':TAG,'manual_changes':report,'embedded_sha256':newinner,'image':image},indent=2)+'\n')
    with zipfile.ZipFile(out/MANUAL) as z:
        (out/'Alliance-Orca-Start.gcode').write_bytes(z.read(ROOT+'profiles/Orca-K1Max-CFSC-Start-Saved-Z.gcode'))
        (out/'Alliance-Orca-End.gcode').write_bytes(z.read(ROOT+'profiles/Orca-K1Max-CFSC-End.gcode'))
        (out/'Alliance-SickFish-R17-source-overlay.zip').write_bytes(z.read(ROOT+'source/r17-screen-overlay.zip'))
    for p in list(out.iterdir()):
        if p.suffix in ('.zip','.img','.gcode'):(out/(p.name+'.sha256')).write_text(sha(p)+'  '+p.name+'\n')
def panels(baseline,out):
    z=files(baseline)
    screen=z[ROOT+'addons/sick-fish-brand/guppyscreen']
    old=z[ROOT+'addons/sick-fish-brand/update-center.py']
    need(digest(screen)=='ba32967a3eeb63051155cc8612cd0993aec8fb8d8853028f7e27b6fe4b42a11d','Unexpected screen')
    need(digest(old)==json.loads((HERE/'changes.json').read_text())['addons/sick-fish-brand/update-center.py']['old'],'Unexpected updater')
    sums=(digest(screen)+'  guppyscreen\n').encode()
    u36=(HERE/'update-center-u36.py').read_bytes()
    u37=(HERE/'files/addons/sick-fish-brand/update-center.py').read_bytes()
    backend=(HERE/'files/payload/backend/cfsc_calibration.py').read_bytes()
    need(u37==u36.replace(b"\nVERSION='U36'\n",b"\nVERSION='U37'\n",1),'U37 worker delta mismatch')
    a={'guppyscreen':screen,'binary.sha256':sums,'update-center.py':u36}
    oldfiles=dict(a,**{'update-center.py':old})
    b={'cfsc_calibration.py':backend,'update-center.py':u37}
    for base,tag,schema,kind,payload,rows in [
            ('U35','U36',1,'incremental',a,{n:{'old':digest(oldfiles[n]),'new':digest(v)} for n,v in a.items()}),
            ('U36','U37',2,'backend',b,{n:digest(v) for n,v in b.items()})]:
        d=out/tag;d.mkdir(parents=True,exist_ok=True)
        name='K1Max-Guppy-Barracuda-'+tag+'.zip'
        plan={'schema':schema,'base_version':base,'release':tag,'files':rows}
        with zipfile.ZipFile(d/name,'w',zipfile.ZIP_DEFLATED) as f:
            f.writestr('update-plan.json',json.dumps(plan,sort_keys=True))
            for n,v in payload.items():f.writestr(n,v)
        (d/'madman-update.json').write_text(json.dumps({'schema':schema,'kind':kind,'product':'K1Max-CFS-C-Madman','base_version':base,'release':tag,'asset':name,'sha256':sha(d/name)},sort_keys=True)+'\n')
        (d/(name+'.sha256')).write_text(sha(d/name)+'  '+name+'\n')
    subprocess.check_call([sys.executable,str(HERE/'test-panel.py'),str(baseline),str(out)])

if __name__=='__main__':
    if sys.argv[1]=='usb':usb(*map(P,sys.argv[2:]))
    elif sys.argv[1]=='panels':panels(*map(P,sys.argv[2:]))
    elif sys.argv[1]=='manual-test':
        src,dst=map(P,sys.argv[2:]);patch_release(src,dst)
        with tempfile.TemporaryDirectory() as td: tests(dst,P(td))
    else:raise SystemExit('usb INPUT_DIR OUTPUT_DIR | manual-test BASE_ZIP OUT_ZIP')
