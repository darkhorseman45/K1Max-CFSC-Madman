#!/usr/bin/env python3
"""Stage only the persistent camera server; reboot separately when idle."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from urllib.request import urlopen
from urllib.error import HTTPError

HERE=Path(__file__).resolve().parent
TARGET=Path('/usr/data/fluidd/camera-server-v2.py')
BACKUP=TARGET.with_name('camera-server-v2.py.before-alliance-on-demand-v1')
NEW=HERE/'camera-server-v2.py'
EXPECTED='96ff16452ca2f488e29506e65774dd11b130e1edd3b0c157a0148ff77ce0912f'
MARK=b'VERSION = "alliance-on-demand-v1"'

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def read(path):
    need(path.is_file() and not path.is_symlink(),'Missing or unsafe file: '+str(path))
    need(path.stat().st_size<256*1024,'Unexpected file size: '+str(path))
    return path.read_bytes()

def sha(raw):return hashlib.sha256(raw).hexdigest()

def known_old(raw):
    # Verify the exact original FFmpeg arguments supplied by Tony, and old server API.
    expected=["/usr/bin/ffmpeg","-hide_banner","-loglevel","error","-nostdin",
              "-f","v4l2","-input_format","mjpeg","-video_size","640x480",
              "-framerate","10","-i","/dev/video0","-an","-c:v","copy",
              "-f","mpjpeg","pipe:1"]
    tree=ast.parse(raw)
    for node in ast.walk(tree):
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='cmd' for t in node.targets):
            try:
                if ast.literal_eval(node.value)==expected:
                    return all(x in raw for x in (b'ThreadingHTTPServer(("0.0.0.0", 8080)',b'/snapshot',b'/stream',b'target=capture'))
            except (ValueError,TypeError):pass
    return False

def preflight(recover):
    path='http://127.0.0.1:7125/printer/objects/query?webhooks&print_stats&virtual_sdcard&pause_resume&extruder&heater_bed'
    try:
        with urlopen(path,timeout=5) as r:
            result=json.load(r)
    except HTTPError as e:
        if e.code==503 and recover:
            print('Klipper unavailable; recovery mode requires physically confirmed idle and cool printer.')
            return
        raise
    if result.get('error',{}).get('code')==503 and recover:
        print('Klipper unavailable; recovery mode requires physically confirmed idle and cool printer.')
        return
    s=result['result']['status']
    need(s['webhooks']['state']=='ready' and s['print_stats']['state'] in ('standby','complete','cancelled','error') and
         s['virtual_sdcard']['is_active'] is False and s['pause_resume']['is_paused'] is False and
         s['extruder']['target']==0 and s['heater_bed']['target']==0,
         'Printer must be ready, not printing or paused, with heaters off.')

def write(path,data,meta):
    fd,tmp=tempfile.mkstemp(prefix='.camera-on-demand-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchown(f.fileno(),meta.st_uid,meta.st_gid)
            os.fchmod(f.fileno(),stat.S_IMODE(meta.st_mode))
            f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
        dfd=os.open(str(path.parent),os.O_RDONLY)
        try:os.fsync(dfd)
        finally:os.close(dfd)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('install','status','restore'),nargs='?',default='install')
    parser.add_argument('--recover',action='store_true',help='Only if Klipper is unavailable AND printer visibly idle, cool, with no active job')
    a=parser.parse_args()
    need(os.geteuid()==0,'Run as root')
    need(TARGET.parent.is_dir() and not TARGET.parent.is_symlink(),'Unexpected Fluidd directory')
    new=read(NEW)
    need(sha(new)==EXPECTED and MARK in new,'Package checksum mismatch')
    ast.parse(new)
    old=read(TARGET)
    if a.action=='status':
        print('Camera file:', 'installed' if old==new else 'original' if known_old(old) else 'unrecognized')
        try:
            with urlopen('http://127.0.0.1:8080/status',timeout=3) as f:
                print('Running:',json.load(f))
        except Exception as exc:
            print('Running on-demand status unavailable:',exc)
        return
    preflight(a.recover)
    if a.action=='install':
        if old==new:
            print('Already installed on disk. Reboot while idle and cool if not yet active.')
            return
        need(known_old(old),'Existing camera server differs from reviewed source; no change made')
        if BACKUP.exists() or BACKUP.is_symlink():
            need(read(BACKUP)==old,'Existing backup mismatch; no change made')
        else:write(BACKUP,old,TARGET.stat())
        desired=new
    else:
        need(old==new,'Expected installed on-demand server before restoring')
        desired=read(BACKUP)
        need(known_old(desired),'Backup is not the reviewed original camera server')
    need(read(TARGET)==old,'Camera server changed during install')
    write(TARGET,desired,TARGET.stat())
    need(read(TARGET)==desired,'Readback failed; backup retained')
    print('PASS: Camera server staged. Backup:',BACKUP)
    print('Only camera-server-v2.py changed. No services restarted.')
    print('Close camera viewers, then reboot the printer when idle and cool.')
if __name__=='__main__':
    try:main()
    except Exception as exc:
        print('STOP:',exc,file=sys.stderr)
        sys.exit(1)
