#!/usr/bin/env python3
"""Read-only K1 Max eMMC backup worker, local storage/USB trial.
No restore, block writes, mounts, service changes or network publication.
"""
import argparse
import getpass
import hmac
import fcntl
import gzip
import hashlib
import io
import json
import os
import re
import stat
import sys
import tarfile
import time
import uuid
from pathlib import Path
import secure_stream as secure
from archive_verify import verify_member

CHUNK = 256 * 1024
SPLIT = 1024 ** 3
SECTOR = 512
DATA = Path('/usr/data')
SYS = Path('/sys/class/block')
DEVICE = 'mmcblk0'
ROOT = '.alliance-backups'
RUN = Path('/tmp/alliance-backup')
FORMAT = 'alliance-k1max-backup-v1'
# Verified K1 Max S11 2023 partition profile, in 512-byte sectors.
REVIEWED_DISK=15273600
REVIEWED_PARTS=[(2048,2048),(4096,2048),(6144,8192),(14336,8192),(22528,16384),(38912,16384),(55296,614400),(669696,614400),(1284096,204800),(1488896,13780992)]
REVIEWED_BOOT=8192

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def number(path):
    return int(path.read_text().strip())

def devnum(name):
    return tuple(map(int, (SYS / name / 'dev').read_text().strip().split(':')))

def unescape(s):
    return re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), s)

def mounts():
    result = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        a,b = line.split(' - ',1)
        fields, after = a.split(), b.split()
        result.append(dict(id=int(fields[0]), dev=tuple(map(int,fields[2].split(':'))),
                           root=unescape(fields[3]), path=unescape(fields[4]), opts=fields[5].split(','),
                           fs=after[0], source=unescape(after[1]), superopts=after[2].split(',')))
    return result

def layout():
    disk_size = number(SYS / DEVICE / 'size') * SECTOR
    found = sorted(p.name for p in SYS.glob(DEVICE+'p*'))
    expected = sorted(DEVICE+'p'+str(i) for i in range(1,11))
    require(found == expected, 'Unreviewed eMMC partition map')
    parts = []
    boot = []
    for i in range(1, 11):
        name = DEVICE+'p'+str(i)
        p = SYS/name
        start, size = number(p/'start')*SECTOR, number(p/'size')*SECTOR
        require(size>0 and start>=0 and start+size<=disk_size,'Invalid partition extent')
        parts.append(dict(name=name,start=start,size=size,dev=devnum(name)))
    spans = sorted(parts,key=lambda x:x['start'])
    gaps = []
    pos = 0
    for p in spans:
        require(p['start']>=pos,'Overlapping partition map')
        if p['start']>pos:
            gaps.append(dict(name=DEVICE+'-gap-%012d'%pos,start=pos,size=p['start']-pos,dev=devnum(DEVICE)))
        pos=p['start']+p['size']
    if pos<disk_size:
        gaps.append(dict(name=DEVICE+'-gap-%012d'%pos,start=pos,size=disk_size-pos,dev=devnum(DEVICE)))
    for suffix in ('boot0','boot1'):
        name=DEVICE+suffix
        p=SYS/name
        if p.exists():
            size=number(p/'size')*SECTOR
            require(size>0,'Empty eMMC boot partition')
            boot.append(dict(name=name,start=0,size=size,dev=devnum(name)))
    return dict(disk_size=disk_size,parts=parts,gaps=gaps,boot=boot)

def writable_sources(ms):
    # Creality p7 reports per-mount rw but a read-only SquashFS superblock.
    # Exempt only that reviewed mount; any other writable alias still blocks.
    return {m['dev'] for m in ms
            if ('rw' in m['opts'] or 'rw' in m['superopts'])
            and not (m.get('dev') == (179, 7)
                     and m.get('fs') == 'squashfs'
                     and m.get('source') == '/dev/mmcblk0p7'
                     and m.get('root') == '/'
                     and m.get('path') == '/usr/deplibs'
                     and 'ro' in m['superopts']
                     and 'rw' not in m['superopts'])}

def usb_mounts(ms):
    results=[]
    for m in ms:
        name=os.path.basename(m['source'])
        if not re.fullmatch(r'sd[a-z]+[0-9]+',name):
            continue
        if m['root']!='/' or m['path']!='/media/creality/'+name or 'rw' not in m['opts'] or 'rw' not in m['superopts']:
            continue
        if m['fs'] not in ('vfat','exfat','ext4','ntfs','fuseblk'):
            continue
        try:
            path=(SYS/name).resolve(strict=True)
            if not any(re.fullmatch(r'usb[0-9]+',part) for part in path.parts):
                continue
            if devnum(name)!=m['dev']:
                continue
            st=os.stat(m['path'])
            if (os.major(st.st_dev),os.minor(st.st_dev))!=m['dev']:
                # Some FUSE mounts have synthetic device IDs; don't guess.
                continue
            results.append(m)
        except (OSError,ValueError):
            continue
    return results

def show_plan():
    lm=layout(); ms=mounts()
    require(lm['disk_size']==REVIEWED_DISK*SECTOR and [(p['start']//SECTOR,p['size']//SECTOR) for p in lm['parts']]==REVIEWED_PARTS and [(p['name'],p['size']//SECTOR) for p in lm['boot']]==[(DEVICE+'boot0',REVIEWED_BOOT),(DEVICE+'boot1',REVIEWED_BOOT)],'Unreviewed K1 Max partition profile')
    data_dev=devnum(DEVICE+'p10')
    require(any(m['path']==str(DATA) and m['dev']==data_dev and m['fs']=='ext4' and m['root']=='/' for m in ms),
            'Unexpected /usr/data mount')
    raw_sources=lm['parts'][:-1]+lm['boot']
    require(not (set(p['dev'] for p in raw_sources)&writable_sources(ms)),
            'One or more system image partitions are mounted writable')
    raw=sum(p['size'] for p in raw_sources+lm['gaps'])
    fs=os.statvfs(str(DATA))
    used=(fs.f_blocks-fs.f_bfree)*fs.f_frsize
    # Reservation is deliberately conservative, not a promise of space.
    estimated=raw+used*2+128*1024**2
    candidates=[m for m in ms if m['path']==str(DATA)]+usb_mounts(ms)
    dest=[]
    for m in candidates:
        s=os.statvfs(m['path']); available=s.f_bavail*s.f_frsize
        dest.append(dict(kind='internal' if m['path']==str(DATA) else 'usb',path=m['path'],
                         device=m['source'],available=available,eligible=available>=estimated,mount=m))
    return dict(format=FORMAT,layout=lm,raw_bytes=raw,data_used=used,estimated_required=estimated,
                destinations=dest,mode='online system images + live /usr/data file archive',
                excluded=['eMMC RPMB','raw mmcblk0p10','runtime RAM filesystems','backup destination','nested mounts','sockets'])

def private_dir(path):
    path.mkdir(mode=0o700,exist_ok=True)
    st=path.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid==0 and stat.S_IMODE(st.st_mode)==0o700,
            'Unsafe private directory: '+str(path))

def emit(**status):
    tmp=RUN/('status-'+uuid.uuid4().hex)
    status['stamp']=int(time.time())
    fd=os.open(str(tmp),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'w') as f:
        json.dump(status,f,sort_keys=True)
    os.replace(str(tmp),str(RUN/'status.json'))

class SplitWriter:
    """Compressed stream -> numbered parts, each <= split size."""
    def __init__(self, folder, name, limit=SPLIT):
        self.folder,self.name,self.limit=Path(folder),name,limit
        self.segments=[]; self.file=None; self.count=0
    def _next(self):
        self.close_segment()
        name='%s.%03d'%(self.name,len(self.segments)+1)
        self.file=(self.folder/name).open('xb')
        self.count=0; self.sha=hashlib.sha256(); self.current=name
    def close_segment(self):
        if self.file is not None:
            self.file.flush(); os.fsync(self.file.fileno()); self.file.close()
            self.segments.append(dict(file=self.current,size=self.count,sha256=self.sha.hexdigest()))
            self.file=None
    def write(self,data):
        view=memoryview(data)
        while len(view):
            if self.file is None or self.count==self.limit: self._next()
            chunk=view[:self.limit-self.count]
            self.file.write(chunk);self.sha.update(chunk);self.count+=len(chunk)
            view=view[len(chunk):]
        return len(data)
    def flush(self):
        if self.file is not None:self.file.flush()
    def close(self):
        self.close_segment()

class DigestWriter:
    def __init__(self, out):
        self.out=out;self.sha=hashlib.sha256();self.size=0
    def write(self,data):
        self.sha.update(data);self.size+=len(data);self.out.write(data);return len(data)
    def flush(self):self.out.flush()

def member(folder,name,copy,check,progress,limit=SPLIT,key=None):
    writer=SplitWriter(folder,name+('.gz.abk' if key is not None else '.gz'),limit)
    try:
        stream=secure.EncryptWriter(writer,key,name) if key is not None else writer
        with gzip.GzipFile(fileobj=stream,mode='wb',compresslevel=1,mtime=0) as zipped:
            d=DigestWriter(zipped);copy(d)
        if stream is not writer:stream.close()
        writer.close()
    finally:
        if writer.file is not None:writer.file.close()
    result=dict(name=name,size=d.size,sha256=d.sha.hexdigest(),segments=writer.segments)
    progress('Verifying '+name)
    verify_member(folder,result,check,key)
    return result

def read_range(out,part,check,progress):
    gap=part['name'].startswith(DEVICE+'-gap-')
    dev=DEVICE if gap else part['name']
    require(devnum(dev)==tuple(part['dev']),'Source device changed')
    fd=os.open('/dev/'+dev,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb',buffering=0) as f:
        st=os.fstat(f.fileno())
        require(stat.S_ISBLK(st.st_mode) and (os.major(st.st_rdev),os.minor(st.st_rdev))==tuple(part['dev']),
                'Source is not the expected block device')
        f.seek(part['start'] if gap else 0)
        remaining=part['size']
        while remaining:
            check()
            b=f.read(min(CHUNK,remaining))
            require(bool(b),'Short source read')
            out.write(b);remaining-=len(b);progress(len(b))

def archive_data(out,check,progress,base=DATA,excluded_paths=None):
    """Streaming POSIX archive. Never descend into backup directory or submounts."""
    if excluded_paths is None:
        excluded_paths={Path(m['path']) for m in mounts() if m['path'].startswith(str(base)+'/')}
    excluded_paths=set(excluded_paths)|{base/ROOT,base/'fluidd'/'alliance-backups'}
    warnings={'special_files_omitted':0,'files_changed_during_capture':0}
    base_dev=base.stat().st_dev
    class CheckedReader:
        def __init__(self,f):self.f=f
        def read(self,n):
            check()
            data=self.f.read(n)
            progress(len(data))
            return data
    def add(path, tf):
        check()
        if path in excluded_paths:return
        before=path.lstat()
        if before.st_dev!=base_dev:return
        if not (stat.S_ISDIR(before.st_mode) or stat.S_ISREG(before.st_mode) or stat.S_ISLNK(before.st_mode)):
            warnings['special_files_omitted']+=1;return
        arcname='usr/data'+('' if path==base else '/'+str(path.relative_to(base)))
        info=tf.gettarinfo(str(path),arcname)
        if info.isreg():
            fd=os.open(str(path),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(fd,'rb') as f:
                st=os.fstat(f.fileno())
                require(stat.S_ISREG(st.st_mode) and (st.st_ino,st.st_dev,st.st_size)==(before.st_ino,before.st_dev,info.size),'File changed before archive read')
                tf.addfile(info,CheckedReader(f))
        else:
            tf.addfile(info)
        tf.members.clear()
        if stat.S_ISREG(before.st_mode) and before.st_nlink<=1:
            tf.inodes.pop((before.st_ino,before.st_dev),None)
        if stat.S_ISDIR(before.st_mode):
            with os.scandir(str(path)) as entries:
                for entry in entries:add(Path(entry.path),tf)
        elif stat.S_ISREG(before.st_mode):
            after=path.lstat()
            if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
                warnings['files_changed_during_capture']+=1
    with tarfile.open(fileobj=out,mode='w|',format=tarfile.PAX_FORMAT,dereference=False) as tf:
        add(base,tf)
    return warnings

def mem_available_kb():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):return int(line.split()[1])
    raise RuntimeError('MemAvailable unavailable')

def run_backup(kind, password, chosen=None):
    from check_idle import query
    query(False)
    require(mem_available_kb()>=40*1024,'Not enough available RAM; close camera/mirror streams before trying again')
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    require(len(password)>=12,'Use a backup passphrase at least 12 characters long')
    salt=secure.new_salt();key=secure.master_key(password,salt)
    plan=show_plan()
    matches=[x for x in plan['destinations'] if x['kind']==kind and (chosen is None or x['path']==chosen)]
    require(len(matches)==1,'Select exactly one mounted destination')
    dest=matches[0];require(dest['eligible'],'Not enough free space for backup estimate')
    fd=os.open(dest['path'],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    parentfd=None;jobfd=None
    try:
        st=os.fstat(fd)
        require((os.major(st.st_dev),os.minor(st.st_dev))==tuple(dest['mount']['dev']),'Destination device changed')
        # Directory fd pins the actual filesystem; never fall back to RAM after USB removal.
        if kind=='internal':
            private_dir(DATA/ROOT)
        else:
            try:os.mkdir(ROOT,0o700,dir_fd=fd)
            except FileExistsError:pass
        parentfd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
        st=os.fstat(parentfd)
        require((os.major(st.st_dev),os.minor(st.st_dev))==tuple(dest['mount']['dev']),'Backup directory is on a different filesystem')
        if kind=='internal':
            require(st.st_uid==0 and stat.S_IMODE(st.st_mode)==0o700,'Unsafe internal backup store')
        job='backup-'+time.strftime('%Y%m%d-%H%M%S',time.gmtime())+'-'+uuid.uuid4().hex[:8]
        pending=job+'.partial'
        os.mkdir(pending,0o700,dir_fd=parentfd)
        jobfd=os.open(pending,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parentfd)
        st=os.fstat(jobfd)
        require((os.major(st.st_dev),os.minor(st.st_dev))==tuple(dest['mount']['dev']),'Backup job is on a different filesystem')
        folder=Path('/proc/self/fd/'+str(jobfd))
        last_check=0;last_emit=0;done=0;phase='Preparing';active_source=None
        def check(force=False):
            nonlocal last_check
            now=time.monotonic()
            if not force and now-last_check<2:return
            last_check=now
            require(any(m['path']==str(DATA) and m['dev']==tuple(plan['layout']['parts'][-1]['dev']) and m['root']=='/' for m in mounts()),'Data source mount changed')
            require(any(m['id']==dest['mount']['id'] and m['path']==dest['path'] and m['dev']==tuple(dest['mount']['dev']) and 'rw' in m['opts'] for m in mounts()),'Destination removed or remounted')
            if active_source is not None:
                require(active_source not in writable_sources(mounts()),'Source mounted writable')
            require(os.fstatvfs(jobfd).f_bavail*os.fstatvfs(jobfd).f_frsize>32*1024**2,'Free space too low')
            require(mem_available_kb()>=32*1024,'Available RAM dropped below trial threshold')
            query(False)
        def status(message=None,n=0,force=False):
            nonlocal done,phase,last_emit
            if message is not None:
                phase=message
                print(phase,flush=True)
            done+=n
            now=time.monotonic()
            if force or now-last_emit>=1:
                last_emit=now;emit(busy=True,message=phase,captured=done,destination=dest['path'],job=job)
        check(True); status('Capturing system partitions',force=True)
        results=[]
        for part in plan['layout']['parts'][:-1]+plan['layout']['boot']+plan['layout']['gaps']:
            status('Imaging '+part['name'],force=True)
            # Prevent raw imaging of any partition that becomes writable-mounted.
            require(tuple(part['dev']) not in writable_sources(mounts()),'Source mounted writable')
            active_source=tuple(part['dev'])
            def source_check():
                check()
            item=member(folder,part['name']+'.img',lambda o:read_range(o,part,source_check,lambda n:status(n=n)),check,lambda x:status(x,force=True),key=key)
            item['extent']=part;results.append(item)
        active_source=None
        status('Archiving /usr/data',force=True)
        warnings={}
        def data_copy(out):
            warnings.update(archive_data(out,check,lambda n:status(n=n)))
        results.append(member(folder,'usr-data.tar',data_copy,check,lambda x:status(x,force=True),key=key))
        check(True)
        manifest=dict(format=FORMAT,created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
                      layout=plan['layout'],members=results,excluded=plan['excluded'],warnings=warnings,
                      consistency='Online live file archive; not atomic and not an offline p10 image.',
                      confidentiality='Authenticated AES-256-GCM encrypted members; manifest exposes partition sizes and hashes, not file names within the archive.',
                      encryption=dict(salt=salt.hex(),iterations=secure.ITERATIONS,method='ABK1-AES-256-GCM-PBKDF2-SHA256'),
                      data_metadata='POSIX mode/owner/time/links; ACLs and extended attributes not captured.')
        canonical=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode('utf-8')
        manifest['authentication']=secure.manifest_mac(key,canonical)
        with (folder/'manifest.json.partial').open('x') as f:
            json.dump(manifest,f,indent=2,sort_keys=True);f.flush();os.fsync(f.fileno())
        os.rename(str(folder/'manifest.json.partial'),str(folder/'manifest.json'))
        os.fsync(jobfd)
        os.rename(pending,job,src_dir_fd=parentfd,dst_dir_fd=parentfd)
        os.fsync(parentfd)
        emit(busy=False,message='Backup verified',verified=True,destination=dest['path'],job=job,captured=done,warnings=sum(warnings.values()))
        print('PASS: Backup verified at '+str(Path(dest['path'])/ROOT/job),flush=True)
        print('Live-archive warnings: '+str(sum(warnings.values())),flush=True)
    finally:
        if jobfd is not None:os.close(jobfd)
        if parentfd is not None:os.close(parentfd)
        os.close(fd)

def run_locked(destination,password):
    updater=Path('/tmp/guppy-update-center')
    private_dir(updater)
    updatefd=os.open(str(updater/'worker.lock'),os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    with os.fdopen(updatefd,'a') as update_lock:
        st=os.fstat(update_lock.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid==0,'Invalid update-worker lock')
        fcntl.flock(update_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run_backup(destination,password)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('inspect','backup'))
    p.add_argument('--destination',choices=('internal','usb'),default='usb')
    args=p.parse_args()
    require(os.geteuid()==0,'Run with root privileges')
    # Close inherited Guppy descriptors (including touchscreen); never retain console log handles.
    for n in os.listdir('/proc/self/fd'):
        if n.isdigit() and int(n)>2:
            try:os.close(int(n))
            except OSError:pass
    os.umask(0o077)
    if args.action=='inspect':
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        a=AESGCM(os.urandom(32));nonce=os.urandom(12)
        require(a.decrypt(nonce,a.encrypt(nonce,b'backup test',b'preflight'),b'preflight')==b'backup test','Encryption self-test failed')
        plan=show_plan();plan['crypto_selftest']='PASS';plan['available_ram_kib']=mem_available_kb()
        print(json.dumps(plan,indent=2));return
    private_dir(RUN)
    with (RUN/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            os.nice(10)
            require(sys.stdin.isatty(),'Use a local PuTTY/SSH terminal for the trial passphrase prompt')
            password=getpass.getpass('Backup password (12 or more characters): ')
            require(password==getpass.getpass('Confirm backup password: '),'Passwords did not match')
            run_locked(args.destination,password)
        except Exception as exc:
            emit(busy=False,verified=False,message=str(exc))
            raise
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('STOP:',e,file=sys.stderr);sys.exit(1)
