#!/usr/bin/env python3
"""Inspect the known S12 July X2000E OTA container; no device operations."""
import argparse, hashlib, json, mmap, os, pathlib, struct, zlib
P=pathlib.Path
HEADER=0x13c
RECORD=0xe0
COUNT=6
CAP=300*1024*1024
STOCK='8a9f4b9ebbf30de501d8bf0dbf6692668d8203d7b9d8e8268df8f49ea3afdd17'
VERSION='V1.1.0.27.20260703'
NAME='CR4CU220812S12_ota_X2000E_'+VERSION+'.img'
# This is the actual Alliance distribution build date, not a Creality firmware release.
# The kernel and RTOS still report/use the reviewed July base.
ALLIANCE_VERSION='V1.1.0.27.20261222'
ALLIANCE_NAME='CR4CU220812S12_ota_X2000E_'+ALLIANCE_VERSION+'.img'
def version_name(version):
    need(version in (VERSION,ALLIANCE_VERSION),'Unexpected distribution version')
    return 'CR4CU220812S12_ota_X2000E_'+version+'.img'
def need(x,msg):
    if not x: raise RuntimeError(msg)
def crc(b): return zlib.crc32(b)&0xffffffff
def sha(b): return hashlib.sha256(b).hexdigest()
def sha_file(p):
    with P(p).open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m: return sha(m)
def cstr(b): return b.split(b'\0',1)[0].decode('ascii')
def parse(m):
    need(len(m)>HEADER+RECORD*COUNT, 'Truncated image')
    h=m[:HEADER]
    version=cstr(h[0x100:0x120])
    need(cstr(h[:128])==version_name(version),'Unexpected board/build')
    need(struct.unpack_from('<Q',h,0x128)[0]==len(m),'Length mismatch')
    need(struct.unpack_from('<I',h,0x130)[0]==COUNT,'Unexpected record count')
    need(crc(h[:-4])==struct.unpack_from('<I',h,HEADER-4)[0],'Header CRC mismatch')
    rows=[]
    for i in range(COUNT):
        d=m[HEADER+i*RECORD:HEADER+(i+1)*RECORD]
        name,part=cstr(d[:128]),cstr(d[128:192])
        need(part=='mmcblk0p%d'%(i+3),'Wrong partition order')
        need(name.startswith('CR4CU220812S12_') and version in name,'Unexpected record name')
        length,offset=struct.unpack_from('<QQ',d,192)
        need(length>0 and offset>=HEADER+COUNT*RECORD and offset+length<=len(m),'Invalid record bounds')
        pcrc,rcrc=struct.unpack_from('<II',d,216)
        need(crc(d[:-4])==rcrc,'Record CRC mismatch '+part)
        data=memoryview(m)[offset:offset+length]
        try:
            need(crc(data)==pcrc,'Payload CRC mismatch '+part)
            rows.append(dict(partition=part,name=name,length=length,offset=offset,crc32='%08x'%pcrc,sha256=sha(data)))
        finally: data.release()
    cursor=HEADER+COUNT*RECORD
    for i,cap in ((0,4*1024**2),(2,8*1024**2),(4,CAP)):
        a,b=rows[i:i+2]
        need(all(a[k]==b[k] for k in ('name','length','offset','sha256')),'Bank payload mismatch')
        need(a['offset']==cursor and a['length']<=cap,'Partition size or contiguity mismatch')
        cursor+=a['length']
    need(cursor==len(m),'Unexpected trailer')
    sq=rows[4]; b=m[sq['offset']:sq['offset']+96]
    s=struct.unpack('<5I6H8Q',b)
    need(s[0]==0x73717368 and s[3]==131072 and s[5]==3 and s[9:11]==(4,0) and 96<=s[12]<=sq['length'],'Unexpected SquashFS format')
    return {'filename':version_name(version),'version':version,'size':len(m),'sha256':sha(m),'records':rows,'squashfs_bytes_used':s[12]}
def inspect(p,stock=False):
    with P(p).open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
        r=parse(m)
    if stock: need(r['sha256']==STOCK,'Stock image SHA256 mismatch')
    return r
def extract_stock(src,rootfs):
    r=inspect(src,True)['records'][4]
    with P(src).open('rb') as f, P(rootfs).open('xb') as o:
        f.seek(r['offset'])
        remain=r['length']
        while remain:
            b=f.read(min(remain,1024*1024)); need(b,'Unexpected EOF'); o.write(b); remain-=len(b)
    need(sha_file(rootfs)==r['sha256'],'Extracted rootfs hash mismatch')
def pack_candidate(src,rootfs,out,version=VERSION):
    """Preserve native RTOS/kernel payloads. Set an honest Alliance distribution
    version in the package and descriptor metadata; recalculate CRCs.
    Output suffix deliberately cannot trigger a native firmware update."""
    src,rootfs,out=map(P,(src,rootfs,out))
    need(out.suffix=='.candidate','Output must use .candidate extension')
    stock=inspect(src,True)
    version_name(version)
    length=rootfs.stat().st_size
    need(96<=length<=CAP,'Rebuilt filesystem exceeds partition')
    with rootfs.open('rb') as rf, mmap.mmap(rf.fileno(),0,access=mmap.ACCESS_READ) as rm:
        sb=struct.unpack('<5I6H8Q',rm[:96])
        need(sb[0]==0x73717368 and sb[3]==131072 and sb[5]==3 and sb[9:11]==(4,0) and sb[12]<=length,'Rebuilt filesystem format mismatch')
        with src.open('rb') as sf, mmap.mmap(sf.fileno(),0,access=mmap.ACCESS_READ) as sm:
            off=stock['records'][4]['offset']
            h=bytearray(sm[:HEADER+COUNT*RECORD])
            def field(off,size,value):
                raw=value.encode('ascii')
                need(len(raw)<size,'Metadata too long')
                h[off:off+size]=raw.ljust(size,b'\0')
            if version!=VERSION:
                field(0,128,version_name(version))
                field(0x100,32,version)
            struct.pack_into('<Q',h,0x128,off+length)
            struct.pack_into('<I',h,HEADER-4,crc(h[:HEADER-4]))
            for i in range(COUNT):
                a=HEADER+i*RECORD
                if version!=VERSION:
                    field(a,128,stock['records'][i]['name'].replace(VERSION,version))
                if i in (4,5):
                    struct.pack_into('<Q',h,a+192,length)
                    struct.pack_into('<I',h,a+216,crc(rm))
                struct.pack_into('<I',h,a+220,crc(h[a:a+220]))
            with out.open('xb') as o:
                o.write(h)
                o.write(sm[len(h):off])
                o.write(rm)
                o.flush(); os.fsync(o.fileno())
    result=inspect(out)
    for a,b in zip(result['records'][:4],stock['records'][:4]):
        need(a==dict(b,name=b['name'].replace(VERSION,version)),'Native RTOS/kernel altered')
    need(result['records'][4]['sha256']==sha_file(rootfs),'Rebuilt filesystem mismatch')
    return result
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('image',type=P); a.add_argument('--stock',action='store_true')
    args=a.parse_args()
    print(json.dumps(inspect(args.image,args.stock),indent=2))
