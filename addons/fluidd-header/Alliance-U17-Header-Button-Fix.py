#!/usr/bin/env python3
"""Move the existing Guppy mirror button to the Fluidd title row.
Requires the previously installed Alliance U17 header update.
No printer configuration, motion commands, daemon restart or binary changes.
"""
import fcntl
import os
from pathlib import Path
import stat
import sys
import tempfile

LIVE=Path('/usr/data/fluidd')
PATCHES=Path('/usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/patches')
LOCK=Path('/tmp/guppy-update-center/worker.lock')
SUFFIX='.before-alliance-header-button-v2'
V1=b'/* BEGIN ALLIANCE_BARRACUDA_HEADER_V1 */'
CSS=b'''
/* BEGIN ALLIANCE_HEADER_BUTTON_V2 */
.toolbar-title > .printer-title {
  flex: 0 1 auto;
  min-width: 0;
}
.toolbar-title > .printer-title:has(> a)::after {
  content: none;
  display: none;
}
body:has(.toolbar-title > .printer-title > a) #guppy-screen-addon::after {
  display: inline-block;
}
.toolbar-title > #guppy-screen-addon {
  position: static;
  inset: auto;
  z-index: auto;
  display: inline-flex;
  align-items: center;
  flex: 0 0 auto;
  align-self: center;
  gap: 6px;
  margin-inline-start: 8px;
  padding: 4px 8px;
  height: 38px;
  box-sizing: border-box;
  white-space: nowrap;
  font-size: 13px;
  box-shadow: none;
}
.toolbar-title > #guppy-screen-addon::after {
  width: 64px;
  height: 28px;
}
@media (max-width: 600px) {
  .toolbar-title > #guppy-screen-addon {
    font-size: 0;
    gap: 0;
    padding: 3px 5px;
    margin-inline-start: 4px;
    height: 32px;
  }
  .toolbar-title > #guppy-screen-addon::after {
    width: 36px;
    height: 24px;
  }
}
/* END ALLIANCE_HEADER_BUTTON_V2 */
'''
JS=b'''
/* BEGIN ALLIANCE_HEADER_BUTTON_V2 */
(()=>{
  // Keep the ORIGINAL button and its click handler; do not clone or recreate.
  let button=null, scheduled=false;
  function place(){
    scheduled=false;
    if(!button){
      button=document.getElementById('guppy-screen-addon');
      if(!button)return;
      button.setAttribute('aria-label','Guppy Screen');
      button.title='Guppy Screen';
    }
    const title=document.querySelector('.toolbar-title > .printer-title');
    if(title && title.querySelector('a')){
      if(button.parentElement!==title.parentElement ||
          button.previousElementSibling!==title){
        title.insertAdjacentElement('afterend',button);
      }
    }else if(button.parentElement!==document.body){
      // A missing or replaced Fluidd toolbar must not disable the mirror.
      document.body.appendChild(button);
    }
  }
  function schedule(){
    if(!scheduled){scheduled=true;requestAnimationFrame(place);}
  }
  function start(){
    const observer=new MutationObserver(()=>{
      const title=document.querySelector('.toolbar-title > .printer-title');
      if(!button || !button.isConnected ||
          (title && title.querySelector('a') &&
            (button.parentElement!==title.parentElement ||
             button.previousElementSibling!==title)) ||
          ((!title || !title.querySelector('a')) &&
              button.parentElement!==document.body))schedule();
    });
    observer.observe(document.body,{childList:true,subtree:true});
    place();
  }
  if(document.readyState==='loading'){
    document.addEventListener('DOMContentLoaded',start,{once:true});
  }else start();
})();
/* END ALLIANCE_HEADER_BUTTON_V2 */
'''
MARK=b'/* BEGIN ALLIANCE_HEADER_BUTTON_V2 */'

def need(ok,msg):
    if not ok:raise RuntimeError(msg)

def read(path):
    need(path.is_file() and not path.is_symlink(),'Missing or unsafe file: '+str(path))
    need(path.stat().st_size<=512*1024,'Unexpected size: '+str(path))
    return path.read_bytes()

def append_patch(path,raw,block):
    if MARK in raw:
        need(raw.count(MARK)==1 and raw.endswith(block),'Unknown or modified V2 patch: '+str(path))
        return raw
    if path.suffix=='.css':
        need(raw.count(V1)==1 and b'--alliance-barracuda-image:' in raw,
             'Install U17 header V1 first: '+str(path))
    else:
        need(all(x in raw for x in (b"guppy-screen-addon",b"guppy-screen-dialog",b"/guppy-screen/",b"addEventListener")),
             'Unrecognized existing mirror JavaScript: '+str(path))
    return raw+block

def write(path,value,meta):
    fd,tmp=tempfile.mkstemp(prefix='.alliance-header-button-',dir=str(path.parent))
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchown(f.fileno(),meta.st_uid,meta.st_gid)
            os.fchmod(f.fileno(),stat.S_IMODE(meta.st_mode))
            f.write(value);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
        dfd=os.open(str(path.parent),os.O_RDONLY)
        try:os.fsync(dfd)
        finally:os.close(dfd)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def run(mode):
    plan=[]
    for folder in (LIVE,PATCHES):
        need(folder.is_dir() and not folder.is_symlink(),'Missing directory: '+str(folder))
        for name,block in (('guppy-screen-link.css',CSS),('guppy-screen-link.js',JS)):
            path=folder/name;old=read(path);new=append_patch(path,old,block)
            backup=path.with_name(path.name+SUFFIX)
            if mode=='restore':
                if new!=old:continue
                past=read(backup)
                need(past+block==old,'Backup mismatch: '+str(path))
                new=past
            elif new!=old and (backup.exists() or backup.is_symlink()):
                need(read(backup)==old,'Conflicting backup: '+str(backup))
            if new!=old:plan.append((path,old,new,backup))
            else:print('Already correct:',path)
    if mode=='status':
        print('Header button update pending.' if plan else 'PASS: Header button update installed.')
        return
    changed=[]
    try:
        # Backup every original before replacing any file.
        for path,old,new,backup in plan:
            need(read(path)==old,'File changed: '+str(path))
            if mode=='install' and not backup.exists():write(backup,old,path.stat())
        for path,old,new,backup in plan:
            need(read(path)==old,'File changed: '+str(path))
            changed.append((path,old,path.stat()))
            write(path,new,path.stat())
            need(read(path)==new,'Readback mismatch: '+str(path))
            print('Patched:' if mode=='install' else 'Restored:',path)
    except BaseException:
        for path,old,meta in reversed(changed):
            try:write(path,old,meta)
            except Exception as exc:print('Rollback failed:',path,exc,file=sys.stderr)
        raise
    print('PASS: Header button moved; refresh Fluidd with Ctrl+F5.' if mode=='install' else 'PASS: Previous header restored; refresh Fluidd.')

if __name__=='__main__':
    try:
        mode=sys.argv[1] if len(sys.argv)>1 else 'install'
        need(mode in ('install','status','restore'),'Use install, status, or restore')
        need(os.geteuid()==0,'Run as root')
        LOCK.parent.mkdir(exist_ok=True)
        with LOCK.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            run(mode)
    except Exception as exc:
        print('STOP:',exc,file=sys.stderr)
        sys.exit(1)
