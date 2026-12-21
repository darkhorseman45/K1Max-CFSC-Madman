#!/usr/bin/env python3
"""Add a stylesheet-only header mascot; preserve existing mirror and updater."""
import fcntl
import os
from pathlib import Path
import stat
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LIVE = Path('/usr/data/fluidd')
PATCHES = Path('/usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/patches')
LOCK = Path('/tmp/guppy-update-center/worker.lock')
BEGIN = b'/* BEGIN ALLIANCE_BARRACUDA_HEADER_V1 */'
END = b'/* END ALLIANCE_BARRACUDA_HEADER_V1 */'
NAME = 'guppy-screen-link.css'
SUFFIX = '.before-alliance-header-v1'

def need(value, message):
    if not value:
        raise RuntimeError(message)

def read(path):
    need(path.is_file() and not path.is_symlink(), 'Missing or unsafe file: ' + str(path))
    need(path.stat().st_size <= 512 * 1024, 'Unexpected file size: ' + str(path))
    return path.read_bytes()

def desired(raw, block):
    if BEGIN in raw or END in raw:
        need(raw.count(BEGIN)==1 and raw.count(END)==1 and raw.endswith(b'\n'+block),
             'Unknown header patch; manual review needed')
        return raw
    need(b'#guppy-screen-addon' in raw and b'#guppy-screen-dialog' in raw, 'Unrecognized Guppy mirror stylesheet')
    return raw+b'\n'+block

def write_atomic(path, value, metadata):
    fd,tmp = tempfile.mkstemp(prefix='.alliance-header-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            os.fchown(f.fileno(), metadata.st_uid, metadata.st_gid)
            os.fchmod(f.fileno(), stat.S_IMODE(metadata.st_mode))
            f.write(value)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        fd_dir=os.open(str(path.parent), os.O_RDONLY)
        try: os.fsync(fd_dir)
        finally: os.close(fd_dir)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def build_plan(mode):
    block = read(HERE/'header.css')
    need(block.startswith(BEGIN) and block.rstrip().endswith(END), 'Invalid package CSS')
    for directory in (LIVE, PATCHES):
        need(directory.is_dir() and not directory.is_symlink(), 'Missing directory: ' + str(directory))
    index=read(LIVE/'index.html')
    need(b'GUPPY_SCREEN_MIRROR' in index and b'guppy-screen-link.css' in index,
         'Existing mirror integration is missing; repair it before installing')
    plan=[]
    for directory in (LIVE, PATCHES):
        path=directory/NAME
        original=read(path)
        backup=path.with_name(NAME+SUFFIX)
        patched=desired(original,block)
        if mode=='restore':
            if original != patched:
                continue
            prior=read(backup)
            need(desired(prior,block)==original and prior!=original,'Backup mismatch: '+str(path))
            plan.append((path,original,prior,backup))
        elif original!=patched:
            if backup.exists() or backup.is_symlink():
                need(read(backup)==original,'Existing backup is different: '+str(backup))
            plan.append((path,original,patched,backup))
        else:
            print('Already patched: '+str(path))
    return plan

def run(mode):
    plan=build_plan(mode)
    if mode in ('check','status'):
        print(('Header patch pending' if plan else 'Header patch active in live and updater stylesheets'))
        return
    changed=[]
    try:
        for path,original,new,backup in plan:
            need(read(path)==original,'File changed since check: '+str(path))
            meta=path.stat()
            if mode=='install' and not backup.exists():
                # A durable, exact backup before activation.
                write_atomic(backup,original,meta)
            changed.append((path,original,meta))
            write_atomic(path,new,meta)
            need(read(path)==new,'Verification failed: '+str(path))
            print(('Restored: ' if mode=='restore' else 'Patched: ')+str(path))
    except BaseException:
        for path,original,meta in reversed(changed):
            try: write_atomic(path,original,meta)
            except Exception as e: print('Rollback failed for '+str(path)+': '+str(e),file=sys.stderr)
        raise

if __name__=='__main__':
    try:
        mode=sys.argv[1] if len(sys.argv)>1 else 'install'
        need(mode in ('check','install','status','restore'),'Use check/install/status/restore')
        if mode in ('install','restore'):
            # Same lock path as existing Update Center; do not race its writes.
            LOCK.parent.mkdir(exist_ok=True)
            with LOCK.open('a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                run(mode)
        else:
            run(mode)
    except Exception as exc:
        print('STOP: '+str(exc),file=sys.stderr)
        sys.exit(1)
