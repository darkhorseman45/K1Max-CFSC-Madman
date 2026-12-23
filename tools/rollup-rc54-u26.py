#!/usr/bin/env python3
"""Integrate exact owner-tested U26 worker into the original RC5.4/R5 archives.
No printer access; no hardware or UI executable changes."""
import argparse, copy, hashlib, io, json, os, pathlib, shutil, struct, subprocess, tempfile, zipfile, zlib
P=pathlib.Path
OLD='5435d6ae8aa762d5f987398d99600941e85d9f3c7806cfeec773126a563d89e1'
NEW='4595d6fd66dfeed8a7c4480c9e73afb4ef7a4629106e5a8123f88f8c42b77ea9'
R5='98b9f7eb10b41b2be90338ade1876ac40a6cdb1e51ab82036d3bad75e7f99d17'
KIT='6b29482cd9962099554bb0d57367b57711744fcaf41b5929ebc3254c292781de'
INNER='bf5b83a20a9cd47c10223c558d00c7557e62f8988d0d75d7d9409f703a5d12bc'
PUBLIC='67e5402f42d4b9f02e357f77d51d799de63108bc659c04e65a268d0e3171948d'
NAME='CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img'
PUBNAME='Alliance-K1Max-CFSC-Release-RC5.4.zip'
KITNAME='Alliance-Barracuda-USB-Installer-Development-R5.zip'
ROOT='Alliance-K1Max-CFSC-Release-RC5/'
KROOT='Alliance-USB-Installer-Development-R5/'
W='addons/sick-fish-brand/update-center.py'
B='addons/sick-fish-brand/brand.py'
S='addons/sick-fish-brand/stage.py'
NOTE='RC5.4 now includes the owner-tested U26 Update Center worker. Fresh manual and USB installations start with U26; no updater bootstrap is needed. Only the update worker and its packaging/checksums changed. Existing U25 installations predating this rollup use the documented one-time compatibility fix; already-running U26 installations need no action. The rebuilt USB image has offline verification; clean-stock physical provisioning has not been tested.\n'
def need(p,m):
    if not p: raise RuntimeError(m)
def h(raw):return hashlib.sha256(raw).hexdigest()
def sha(p):
    with P(p).open('rb') as f:
        d=hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024),b''):d.update(block)
    return d.hexdigest()
def replace_once(raw,a,b):
    need(raw.count(a)==1,'Unexpected anchor '+repr(a))
    return raw.replace(a,b)
def readzip(src):
    with zipfile.ZipFile(src) as z:
        need(z.testzip() is None,'Invalid ZIP')
        need(len(z.namelist())==len(set(z.namelist())),'Duplicate ZIP entries')
        return {i.filename:z.read(i) for i in z.infolist() if not i.is_dir()}
def patchzip(src,dst,changes):
    # Copy the original compressed records verbatim. Changed entries are stored
    # uncompressed, so output hashes do not depend on the host's zlib version.
    with zipfile.ZipFile(src) as zin,zipfile.ZipFile(dst,'w') as zout:
        infos=sorted(zin.infolist(),key=lambda i:i.header_offset)
        need(set(changes)<=set(zin.namelist()),'Unexpected ZIP path')
        for k,i in enumerate(infos):
            j=copy.copy(i)
            if i.filename in changes:
                j.compress_type=zipfile.ZIP_STORED
                zout.writestr(j,changes[i.filename])
                continue
            end=infos[k+1].header_offset if k+1<len(infos) else zin.start_dir
            zin.fp.seek(i.header_offset)
            j.header_offset=zout.fp.tell()
            remaining=end-i.header_offset
            while remaining:
                data=zin.fp.read(min(1024*1024,remaining))
                need(data,'Truncated ZIP record');zout.fp.write(data);remaining-=len(data)
            zout.filelist.append(j);zout.NameToInfo[j.filename]=j;zout.start_dir=zout.fp.tell();zout._didModify=True
        zout.comment=zin.comment
    a,b=readzip(src),readzip(dst)
    need(set(a)==set(b),'ZIP member list changed')
    need({k for k in a if a[k]!=b[k]}=={k for k,v in changes.items() if a[k]!=v},'Unexpected ZIP difference')
    for k,v in changes.items():need(b[k]==v,'Changed member mismatch '+k)
def verify_manifest(files):
    for line in files[ROOT+'SHA256SUMS'].decode().splitlines():
        digest,rel=line.split('  ',1)
        need(h(files[ROOT+rel])==digest,'Manifest mismatch '+rel)
def patch_release(src,dst,worker,docs=None):
    files=readzip(src);verify_manifest(files)
    need(h(files[ROOT+W])==OLD,'Expected exact U25 worker')
    need(h(worker)==NEW,'Wrong U26 worker')
    changes={ROOT+W:worker, ROOT+B:files[ROOT+B].replace(OLD.encode(),NEW.encode()).replace(b'U25',b'U26'),ROOT+S:files[ROOT+S].replace(b'U25',b'U26')}
    # Keep the complete distribution's original July/legacy distinctions.
    for rel in ('README.md','QUICK-START.md','wiki/Update-Center.md','wiki/USB-Installation.md','VALIDATION.md'):
        if ROOT+rel not in files:continue
        raw=files[ROOT+rel]
        if docs and (docs/rel).is_file(): raw=(docs/rel).read_bytes()
        else:
            raw=raw.replace(b'current fresh installer includes U25',b'current fresh installer includes U26').replace(b'installed U25 if the fresh install',b'installed U26 if the fresh install').replace(b'The U25 worker verifies',b'The U26 worker verifies')
            raw=raw.split(b'\n',1)[0]+b'\n\n'+NOTE.encode()+b'\n'+raw.split(b'\n',1)[1]
        changes[ROOT+rel]=raw
    if docs:
        for rel in ('usb-installer/build.py','usb-installer/first-boot.py','usb-installer/README.md'):
            if ROOT+rel in files and (docs/rel).is_file():
                changes[ROOT+rel]=(docs/rel).read_bytes()
    manifest=[]
    for line in files[ROOT+'SHA256SUMS'].decode().splitlines():
        digest,rel=line.split('  ',1)
        manifest.append(h(changes[ROOT+rel])+'  '+rel if ROOT+rel in changes else line)
    changes[ROOT+'SHA256SUMS']=('\n'.join(manifest)+'\n').encode()
    patchzip(src,dst,changes);result=readzip(dst);verify_manifest(result)
    need(h(result[ROOT+W])==NEW,'Final worker mismatch')
    # Exercise the actual fresh-staging hook with the reviewed U23 baseline.
    import runpy
    with tempfile.TemporaryDirectory(prefix='u26-stage-') as td:
        t=P(td);g=t/'guppy';(g/'update-center-tool').mkdir(parents=True);a=t/'assets';a.mkdir()
        prior=zipfile.ZipFile(io.BytesIO(result[ROOT+'addons/system-backup/ui-update.zip']))
        for name,target in [('guppyscreen',g/'guppyscreen'),('binary.sha256',g/'binary.sha256'),('update-center.py',g/'update-center-tool/update-center.py')]:
            target.write_bytes(prior.read(name))
        for name in ('stage.py','guppyscreen','update-center.py'):
            (a/name).write_bytes(result[ROOT+'addons/sick-fish-brand/'+name])
        runpy.run_path(str(a/'stage.py'))['stage'](g)
        need(sha(g/'update-center-tool/update-center.py')==NEW,'Fresh installer did not stage U26')
        need(sha(g/'guppyscreen')=='0fa3d03690163df1acce38f26f78809c9ba1b45cc543b02a1a8e3715b0d9c8fc','Display binary changed')
        need(sha(g/'binary.sha256')=='e0a689ba96e56ea901aecd3b3ebfa4508b0e1db2b52a97c99ec0e4e98f6597d8','Display checksum changed')
    print('PASS: ZIP verified; only U26 worker, its branding checks/labels, docs and manifest changed:',dst,flush=True)
def make_kit(src,dst,worker,working):
    need(sha(src)==KIT,'Wrong original builder kit')
    files=readzip(src)
    orig=working/'original-inner.zip';new=working/'release.zip'
    orig.write_bytes(files[KROOT+'release.zip']);need(sha(orig)==INNER,'Wrong original USB payload')
    patch_release(orig,new,worker)
    newsha=sha(new)
    boot=replace_once(files[KROOT+'first-boot.py'],INNER.encode(),newsha.encode())
    build=replace_once(files[KROOT+'build.py'],INNER.encode(),newsha.encode()).replace(b'U25',b'U26')
    readme=files[KROOT+'README.txt'].replace(b'Alliance-Sick-Fish-Barracuda-U25-S12-R5.candidate',b'Alliance-Sick-Fish-Barracuda-U26-S12-R5.candidate')
    readme=(NOTE+'\n').encode()+readme
    changes={KROOT+'release.zip':new.read_bytes(),KROOT+'first-boot.py':boot,KROOT+'build.py':build,KROOT+'README.txt':readme}
    patchzip(src,dst,changes)
    print('PASS: R5 kit verified; original native OTA, completion, Fluidd and test code unchanged',flush=True)
    return new,boot
def image(src,dst,newzip,boot,kit,working):
    need(os.geteuid()==0,'Use root only in offline image builder')
    need(sha(src)==R5,'Not the exact tested R5 image')
    # Imports from the exact original tested kit.
    import sys
    sys.path.insert(0,str(kit))
    import ota,boot_inventory as bi
    r=ota.inspect(src);sq=r['records'][4]
    oldsq=working/'old.squashfs';newsq=working/'new.squashfs'
    with src.open('rb') as f,oldsq.open('wb') as o:
        f.seek(sq['offset']);remaining=sq['length']
        while remaining:
            b=f.read(min(remaining,1024*1024));need(b,'Truncated rootfs');o.write(b);remaining-=len(b)
    need(sha(oldsq)==sq['sha256'],'Rootfs mismatch')
    tree=working/'old';check=working/'check'
    subprocess.check_call(['unsquashfs','-d',str(tree),str(oldsq)])
    before=bi.inventory(tree,skip=None)
    rootst=tree.stat()
    for rel,data,expected in [('alliance-usb/release.zip',newzip.read_bytes(),INNER),('alliance-usb/first-boot.py',boot,sha(kit/'first-boot.py'))]:
        f=tree/rel; need(f.is_file() and not f.is_symlink() and sha(f)==expected,'Unexpected image file '+rel)
        st=f.stat();need(st.st_nlink==1,'Unexpected hardlink');f.write_bytes(data);os.utime(f,ns=(st.st_atime_ns,st.st_mtime_ns))
    os.utime(tree,ns=(rootst.st_atime_ns,rootst.st_mtime_ns))
    expected=bi.inventory(tree,skip=None)
    need(before[1]==expected[1] and set(before[0])==set(expected[0]),'Native tree structure changed')
    changed={k for k,v in before[0].items() if v!=expected[0][k]}
    need(changed=={'alliance-usb/release.zip','alliance-usb/first-boot.py'},'Unexpected filesystem differences '+str(changed))
    for k in changed:need(before[0][k][:-1]==expected[0][k][:-1],'Metadata changed '+k)
    subprocess.check_call(['mksquashfs',str(tree),str(newsq),'-comp','lzo','-b','131072','-noappend','-processors','2'])
    need(newsq.stat().st_size<=ota.CAP,'Rebuilt rootfs exceeds partition')
    subprocess.check_call(['unsquashfs','-d',str(check),str(newsq)])
    need(bi.inventory(check,skip=None)==expected,'Rebuilt rootfs readback differs')
    # Preserve the exact tested OTA prefix; update only length and CRCs of rootfs.
    off=sq['offset'];prefix=bytearray(src.open('rb').read(off));data=newsq.read_bytes()
    struct.pack_into('<Q',prefix,0x128,off+len(data))
    struct.pack_into('<I',prefix,ota.HEADER-4,zlib.crc32(prefix[:ota.HEADER-4])&0xffffffff)
    for i in (4,5):
        a=ota.HEADER+i*ota.RECORD
        struct.pack_into('<Q',prefix,a+192,len(data))
        struct.pack_into('<I',prefix,a+216,zlib.crc32(data)&0xffffffff)
        struct.pack_into('<I',prefix,a+220,zlib.crc32(prefix[a:a+220])&0xffffffff)
    with dst.open('xb') as o:o.write(prefix);o.write(data)
    result=ota.inspect(dst)
    need(result['records'][:4]==r['records'][:4],'Native kernel/RTOS changed')
    need(result['records'][4]['sha256']==sha(newsq),'Final rootfs mismatch')
    import runpy
    finish=runpy.run_path(str(check/'alliance-usb/finish-usb.py'))
    need(finish['matches'](dst,newsq),'USB completion parser does not accept rebuilt image')
    print('PASS: all rootfs files and metadata unchanged except embedded release ZIP and its first-boot digest; native kernel/RTOS unchanged; USB archival parser accepts image',flush=True)
    return result
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--old',type=P,required=True);ap.add_argument('--out',type=P,required=True);ap.add_argument('--worker',type=P,required=True);ap.add_argument('--docs',type=P);ap.add_argument('--zip-only',action='store_true');ap.add_argument('--allow-local-full',action='store_true');a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    worker=a.worker.read_bytes();need(h(worker)==NEW,'U26 fingerprint mismatch')
    need(a.allow_local_full or sha(a.old/PUBNAME)==PUBLIC,'Wrong original full release')
    with tempfile.TemporaryDirectory(prefix='rc54-u26-') as d:
        t=P(d);patch_release(a.old/PUBNAME,a.out/PUBNAME,worker,a.docs)
        newzip,boot=make_kit(a.old/KITNAME,a.out/KITNAME,worker,t)
        if not a.zip_only:
            kit=t/'kit';kit.mkdir()
            with zipfile.ZipFile(a.old/KITNAME) as z:
                for name in ('ota.py','boot_inventory.py','first-boot.py'):
                    (kit/name).write_bytes(z.read(KROOT+name))
            result=image(a.old/NAME,a.out/NAME,newzip,boot,kit,t)
            (a.out/'RC5.4-U26-USB-validation.json').write_text(json.dumps(result,indent=2)+'\n')
        print('USB embedded release sha256:',sha(newzip),flush=True)
    for p in a.out.iterdir():
        if p.suffix in ('.zip','.img'):(a.out/(p.name+'.sha256')).write_text(sha(p)+'  '+p.name+'\n')
if __name__=='__main__':main()
