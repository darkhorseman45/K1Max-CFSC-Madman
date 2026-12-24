#!/usr/bin/env python3
"""Build offline validation candidate on Linux/WSL. Never accesses printer or /dev."""
import argparse, hashlib, json, os, pathlib, shutil, stat, subprocess, sys, tempfile
import ota
import boot_inventory as bi
P=pathlib.Path
HERE=P(__file__).resolve().parent
RELEASE='9f0f6a132783b55fdcac79ec2483992911addf3390ce7f47b4fa4ad905cce498'
FLUIDD='fe57a4a7cd22f6bd9d39922f0f8a5e26475d823bd1e5f0763186391587f49d2d'
NATIVE='e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200'
HOOK=P('apps/etc/init.d/S51user')
DRIVER=P('apps/usr/share/klipper/klippy/extras/box_control.pyc')
GUI=P('apps/usr/bin/vectorp')
NATIVE_GUI='11f5e048018f5732eb16b3fe735a399c2f1d8b3eef2147fd9d89a32d8f92449e'
def need(x,msg):
    if not x: raise RuntimeError(msg)
def run(cmd):
    subprocess.check_call([str(s) for s in cmd])
def add_hook(previous):
    b=bi.patch_bytes(previous)
    old=b'    sh /usr/data/patch.sh || echo "K1 Max persistent patch failed" >&2\nfi\n'
    new=b'''    sh /usr/data/patch.sh || echo "K1 Max persistent patch failed" >&2
elif [ "$_k1max_native_status" -eq 0 ] && [ "${1:-}" = start ] && [ ! -e /usr/data/patch.sh ] && [ ! -L /usr/data/patch.sh ] && [ ! -e /usr/data/alliance-usb-disable ]; then
    if mkdir /tmp/alliance-usb-first-boot.lock 2>/dev/null; then
        nohup /usr/bin/python3 -B /usr/deplibs/alliance-usb/first-boot.py </dev/null >>/tmp/alliance-usb-first-boot.log 2>&1 &
    fi
fi
'''
    need(b.count(old)==1,'Boot hook anchor mismatch')
    result=b.replace(old,new)
    anchor=b'\nif [ "$_k1max_native_status" -eq 0 ]'
    if result.count(anchor)!=1: raise RuntimeError('Unexpected first boot hook structure')
    prefix=b"""
if [ "$_k1max_native_status" -eq 0 ] && [ "${1:-}" = start ] && [ -f /usr/deplibs/alliance-usb/finish-usb.py ]; then
    /usr/bin/python3 -B /usr/deplibs/alliance-usb/finish-usb.py </dev/null >>/tmp/alliance-usb-completion.log 2>&1 || true
fi
"""
    return result.replace(anchor,prefix+anchor[1:],1)
def build(src,release,fluidd,outdir):
    original=ota.inspect(src,True)
    need(ota.sha_file(release)==RELEASE,'Wrong private RC5.3 July R4 ZIP')
    need(ota.sha_file(fluidd)==FLUIDD,'Wrong Fluidd ZIP')
    need(os.geteuid()==0,'Run from WSL Linux filesystem with sudo')
    need(all(shutil.which(x) for x in ('unsquashfs','mksquashfs')),'Install Ubuntu squashfs-tools')
    need(not outdir.exists(),'Output directory must not exist')
    need(not str(outdir).startswith('/mnt/'),'Build on Linux filesystem, not Windows mount')
    need(shutil.disk_usage(outdir.parent).free>3*1024**3,'Need 3 GiB free')
    outdir.mkdir(mode=0o700)
    stock=outdir/'stock-rootfs.squashfs'
    rebuilt=outdir/'rebuilt-rootfs.squashfs'
    candidate=outdir/'Alliance-Sick-Fish-Barracuda-RC5.5-S12-R6.candidate'
    ota.extract_stock(src,stock)
    bi.superblock(stock)
    with tempfile.TemporaryDirectory(prefix='verify-',dir=outdir) as td:
        old=P(td)/'old'; readback=P(td)/'readback'
        run(['unsquashfs','-d',old,stock])
        p=old/HOOK; driver=old/DRIVER
        need(p.is_file() and not p.is_symlink(),'Native S51user missing')
        st=p.stat()
        need(st.st_uid==0 and st.st_nlink==1 and st.st_mode&0o111,'Unexpected S51user metadata')
        need(driver.is_file() and not driver.is_symlink() and ota.sha_file(driver)==NATIVE,'Native box controller differs from the reviewed July fingerprint; stop without image')
        need((old/GUI).is_file() and not (old/GUI).is_symlink() and ota.sha_file(old/GUI)==NATIVE_GUI,'Unreviewed native update GUI')
        patched=add_hook(p.read_bytes())
        original_rows,original_links=bi.inventory(old)
        root_stat=old.stat()
        p.write_bytes(patched)
        os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns))
        run(['sh','-n',p])
        payload=old/'alliance-usb'
        need(not payload.exists(),'Unexpected existing payload')
        payload.mkdir(mode=0o755)
        for source,name in ((release,'release.zip'),(fluidd,'fluidd.zip'),(HERE/'first-boot.py','first-boot.py'),(HERE/'finish-usb.py','finish-usb.py')):
            shutil.copyfile(source,payload/name)
            (payload/name).chmod(0o644)
        os.utime(old,ns=(root_stat.st_atime_ns,root_stat.st_mtime_ns))
        expected=bi.inventory(old)
        orig_only={k:v for k,v in expected[0].items() if k!='alliance-usb' and not k.startswith('alliance-usb/')}
        need(orig_only==original_rows and expected[1]==original_links,'Unexpected native change before rebuild')
        run(['mksquashfs',old,rebuilt,'-comp','lzo','-b','131072','-noappend','-processors','2'])
        need(rebuilt.stat().st_size<=ota.CAP,'Rebuilt SquashFS too big')
        bi.superblock(rebuilt)
        run(['unsquashfs','-d',readback,rebuilt])
        need(bi.inventory(readback)==expected,'Rebuilt filesystem content/metadata/hardlink mismatch')
        need((readback/HOOK).read_bytes()==patched,'Rebuilt hook differs')
        need(ota.sha_file(readback/'alliance-usb/release.zip')==RELEASE and ota.sha_file(readback/'alliance-usb/fluidd.zip')==FLUIDD,'Embedded archive hash mismatch')
        run(['sh','-n',readback/HOOK])
        result=ota.pack_candidate(src,rebuilt,candidate,ota.ALLIANCE_VERSION)
        manifest={'original':original,'candidate':result,'distribution':'Alliance Electronics Sick Fish Barracuda U26 R5','stock_base_version':ota.VERSION,'native_gui_sha256':NATIVE_GUI,'native_driver_sha256':NATIVE,'release_sha256':RELEASE,'fluidd_sha256':FLUIDD,'rootfs_size':rebuilt.stat().st_size,'free_in_partition':ota.CAP-rebuilt.stat().st_size,'status':'OFFLINE-CANDIDATE-ONLY: native acceptance and boot not verified'}
        (outdir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    if os.environ.get('SUDO_UID'):
        uid=int(os.environ['SUDO_UID']); gid=int(os.environ['SUDO_GID'])
        for p in outdir.iterdir(): os.chown(p,uid,gid)
        os.chown(outdir,uid,gid)
    print('PASS: Offline candidate generated; NOT a flash-ready release.')
    print(outdir/'manifest.json')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('firmware',type=P)
    ap.add_argument('--release',type=P,default=HERE/'release.zip')
    ap.add_argument('--fluidd',type=P,default=HERE/'fluidd.zip')
    ap.add_argument('--output',type=P,required=True)
    a=ap.parse_args()
    build(a.firmware.resolve(),a.release.resolve(),a.fluidd.resolve(),a.output.resolve())
if __name__=='__main__':
    try: main()
    except (Exception,KeyboardInterrupt) as e: sys.exit('STOP: '+str(e))
