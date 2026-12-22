#!/usr/bin/env python3
"""PC-side archive verification/decryption. NEVER writes block devices."""
import argparse
import getpass
import hmac
import json
import os
import re
import shutil
import sys
from pathlib import Path
import secure_stream as secure

# backup.py also imports Linux-only fcntl. Offline verifier uses its
# portable streaming helpers, without importing platform-specific code.
import archive_verify as av

MAX_MANIFEST=1024*1024
NAME=re.compile(r'(mmcblk0p[1-9]\.img|mmcblk0boot[01]\.img|mmcblk0-gap-[0-9]{12}\.img|usr-data\.tar)\Z')

def load_manifest(folder,password):
    with (folder/'manifest.json').open('rb') as f:
        raw=f.read(MAX_MANIFEST+1)
    if len(raw)>MAX_MANIFEST:raise ValueError('Manifest is too large')
    manifest=json.loads(raw)
    if manifest.get('format')!='alliance-k1max-backup-v1':raise ValueError('Unsupported backup manifest')
    e=manifest['encryption']
    if e['method']!='ABK1-AES-256-GCM-PBKDF2-SHA256':raise ValueError('Unsupported encryption')
    key=secure.master_key(password,bytes.fromhex(e['salt']),e['iterations'])
    tag=manifest.pop('authentication')
    canonical=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode('utf-8')
    if not hmac.compare_digest(tag,secure.manifest_mac(key,canonical)):
        raise ValueError('Incorrect password or altered backup manifest')
    seen=set()
    for m in manifest['members']:
        name=m['name']
        if not NAME.fullmatch(name) or name in seen or not isinstance(m['size'],int) or m['size']<0:
            raise ValueError('Unexpected member')
        seen.add(name)
        if not re.fullmatch(r'[0-9a-f]{64}',m['sha256']):raise ValueError('Invalid member hash')
        for i,seg in enumerate(m['segments'],1):
            if seg['file']!='%s.gz.abk.%03d'%(name,i) or not 0<seg['size']<=1024**3 or not re.fullmatch(r'[0-9a-f]{64}',seg['sha256']):
                raise ValueError('Unexpected encrypted segment')
            p=folder/seg['file']
            if p.is_symlink() or not p.is_file():raise ValueError('Missing or nonregular segment')
    need={'mmcblk0p%d.img'%i for i in range(1,10)}|{'mmcblk0boot0.img','mmcblk0boot1.img','usr-data.tar'}
    if not need<=seen:raise ValueError('Required backup members are missing')
    manifest['authentication']=tag
    return manifest,key

def process(folder,password,out=None):
    manifest,key=load_manifest(folder,password)
    if out is not None:
        if out.exists():raise ValueError('Use a new output directory')
        if shutil.disk_usage(str(out.parent)).free<sum(m['size'] for m in manifest['members'])+32*1024**2:
            raise ValueError('Insufficient space for decrypted archive')
        out.mkdir(mode=0o700)
    for m in manifest['members']:
        print('Verifying',m['name'],flush=True)
        if out is None:
            av.verify_member(folder,m,key=key)
        else:
            partial=out/(m['name']+'.partial')
            try:
                with partial.open('xb') as f:
                    av.verify_member(folder,m,key=key,output=f)
                    f.flush();os.fsync(f.fileno())
                partial.rename(out/m['name'])
            except BaseException:
                partial.unlink(missing_ok=True) if sys.version_info>=(3,8) else (partial.unlink() if partial.exists() else None)
                raise
    if out is not None:
        with (out/'manifest.json').open('x') as f:json.dump(manifest,f,indent=2)
    print('PASS: Manifest and all encrypted archives verified')
    print('Live archive warnings:',manifest['warnings'])

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['verify','extract'])
    p.add_argument('folder',type=Path)
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    if args.action=='extract' and args.output is None:p.error('extract needs --output NEW_DIRECTORY')
    if args.action=='verify' and args.output is not None:p.error('verify does not accept --output')
    os.umask(0o077)
    process(args.folder,getpass.getpass('Backup password: '),args.output)

if __name__=='__main__':
    try:main()
    except Exception as e:print('STOP:',e,file=sys.stderr);sys.exit(1)
