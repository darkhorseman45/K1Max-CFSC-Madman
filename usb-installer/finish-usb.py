#!/usr/bin/env python3
"""Archive only an Alliance update whose bytes match the booted system.
No writes to any partition device or native firmware/version setting.
"""
import hashlib, os, re, struct, time, zlib, sys, stat
from pathlib import Path
NAME='CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img'
VERSION='V1.1.0.27.20261222'
HEADER=0x13c; RECORD=0xe0; COUNT=6; START=HEADER+COUNT*RECORD
P=Path
STOCK_PAYLOADS=(('5caafac3','8c2a5b7fba2d3d29bd5092ee24ec8fa20af812126a9d951634f29508bae8de90',708012),
                ('aa294029','f2221c694cfb40973f1e92e00c9e745673de9a08243f7610e6f4f1bbc6f2eb96',7471168))
def need(x,s):
    if not x:raise RuntimeError(s)
def cstr(b):return b.split(b'\0',1)[0].decode('ascii')
def crc(b):return zlib.crc32(b)&0xffffffff
def parse(f,total):
    h=f.read(START)
    need(len(h)==START,'Truncated header')
    need(cstr(h[:128])==NAME and cstr(h[0x100:0x120])==VERSION,'Not this Alliance image')
    need(struct.unpack_from('<Q',h,0x128)[0]==total and struct.unpack_from('<I',h,0x130)[0]==COUNT,'Invalid package size/count')
    need(crc(h[:HEADER-4])==struct.unpack_from('<I',h,HEADER-4)[0],'Invalid header CRC')
    rows=[]
    for i in range(COUNT):
        d=h[HEADER+i*RECORD:HEADER+(i+1)*RECORD]
        name,part=cstr(d[:128]),cstr(d[128:192])
        size,off=struct.unpack_from('<QQ',d,192)
        pcrc,rcrc=struct.unpack_from('<II',d,216)
        need(name.startswith('CR4CU220812S12_') and VERSION in name and part=='mmcblk0p%d'%(3+i),'Unexpected image descriptor')
        need(crc(d[:-4])==rcrc and size>0 and off+size<=total,'Invalid descriptor')
        rows.append((name,size,off,pcrc))
    cursor=START
    for i,cap in ((0,4*1024**2),(2,8*1024**2),(4,300*1024**2)):
        a,b=rows[i:i+2]
        need(a==b and a[2]==cursor and a[1]<=cap,'Unexpected A/B image layout')
        cursor+=a[1]
    need(cursor==total,'Unexpected image size')
    return rows
def sha_range(f,off,size):
    f.seek(off);h=hashlib.sha256();c=0
    while size:
        b=f.read(min(size,128*1024));need(b,'Truncated payload');size-=len(b);h.update(b);c=zlib.crc32(b,c)
    return h.hexdigest(),c&0xffffffff
def matches(image,active):
    """Streaming compare of the complete rootfs and untouched native payloads."""
    with image.open('rb') as f, active.open('rb') as disk:
        identity=os.fstat(f.fileno());rows=parse(f,identity.st_size)
        for row,known in zip(rows[::2][:2],STOCK_PAYLOADS):
            _,size,off,checksum=row
            need(size==known[2] and checksum==int(known[0],16),'Native payload descriptor changed')
            need(sha_range(f,off,size)==(known[1],checksum),'Native payload changed')
        _,size,off,checksum=rows[4]
        f.seek(off);disk.seek(0);c=0
        while size:
            n=min(size,128*1024);a=f.read(n);b=disk.read(n)
            if len(a)!=n or a!=b:return False
            c=zlib.crc32(a,c);size-=n
        need(c&0xffffffff==checksum,'Rootfs CRC mismatch')
        final=image.stat()
        need((final.st_dev,final.st_ino,final.st_size,final.st_mtime_ns)==(identity.st_dev,identity.st_ino,identity.st_size,identity.st_mtime_ns),'Image changed while checking')
    return True
def scan(mounts):
    active=[];usb=[]
    for line in mounts.splitlines():
        row=line.split()
        if len(row)<4:continue
        dev,path,fs,opts=row[:4]
        if path=='/usr/deplibs' and dev in ('/dev/mmcblk0p7','/dev/mmcblk0p8') and fs=='squashfs' and 'ro' in opts.split(','):active.append(P(dev))
        if re.fullmatch('/dev/sd[a-z][0-9]+',dev) and re.fullmatch('/media/creality/sd[a-z][0-9]+',path) and path.split('/')[-1]==dev.split('/')[-1] and 'rw' in opts.split(','):usb.append(P(path))
    need(len(active)==1,'Unexpected active system mount')
    return active[0],usb
def retire(image,disk):
    target=image.with_suffix('.installed')
    need(image.is_file() and not image.is_symlink() and not image.parent.is_symlink(),'Unsafe update image')
    if target.exists() or target.is_symlink():
        for i in range(2,100):
            alternate=image.with_name(image.stem+'-'+str(i)+'.installed')
            if not alternate.exists() and not alternate.is_symlink():
                target=alternate;break
        else:
            print('No free archive name; remove update USB when finished. No overwrite.');return False
    if not matches(image,disk):
        print('USB installer differs from the booted image; left unchanged.');return False
    # Native seed.sh clears the state file only after completing the write and before reboot.
    need(not P('/usr/data/upgrade/state').exists(),'Native upgrade pending')
    need(not target.exists() and not target.is_symlink(),'Archive name became occupied')
    os.rename(str(image),str(target))
    os.sync()
    print('PASS: installed USB image archived as '+target.name,flush=True)
    return True
def main():
    need(os.geteuid()==0,'Root boot only')
    need(P('/etc/version').read_text().strip()=='K1MAX_V1.1.0.27.20260703','Unexpected host base')
    need(not P('/usr/data/upgrade/state').exists(),'Native upgrade pending')
    # The native updater may already have deleted upgresult. mdev automount
    # runs independently of S51user; allow its asynchronous mount to finish.
    attempts=12
    for i in range(attempts):
        active,dirs=scan(P('/proc/mounts').read_text())
        need(active.is_block_device(),'Not a native partition')
        files=[d/NAME for d in dirs if (d/NAME).is_file()]
        if files:
            for f in files:retire(f,active)
            return
        if dirs:
            print('USB completion: no matching update file on mounted USB.',flush=True)
            return
        if i+1<attempts:time.sleep(1)
    print('USB completion: no writable USB mount after bounded wait.',flush=True)
if __name__=='__main__':
    try:main()
    except Exception as e:print('USB completion: '+str(e),file=sys.stderr)
