#!/usr/bin/env python3
"""Stage U2 keypad separately from a minimal, reversible mirror CSS fit.
Requires the existing extracted U2 package and its verified U1 backup.
Does not modify Klipper, native driver, guard, calibration, JSON, mirror
HTML, JS, access code, camera bridge, or Fluidd outer popup CSS.
"""
from pathlib import Path
import hashlib
import importlib.util
import os
import sys

PACKAGE = Path("/usr/data/K1Max-TipLab-Display-U2")
INSTALLER_SHA = "e986518ddddcadffa0a21ecac8b491b3d4159d5b723a8e900ab372fdbab0febe"
# Keep original mirror HTML, JS, outer dialog and normal flow. Constrain
# ONLY the screen width using the iframe viewport's available height.
# Reserve 160px for header, toolbar/login, footer and body padding.
# No flex/grid containment, hiding, transform, or changed hit targets.
FIT = b"""
/* BEGIN GUPPY_SAFE_MIRROR_FIT_U2 */
.screen {
  width: 100%;
  max-width: max(160px, calc(166.666667vh - 266.666667px));
  margin-left: auto;
  margin-right: auto;
}
/* END GUPPY_SAFE_MIRROR_FIT_U2 */
"""

def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def load_installer():
    p = PACKAGE/"install_display_update.py"
    require(p.is_file() and not p.is_symlink(), "Existing extracted U2 package missing")
    require(hashlib.sha256(p.read_bytes()).hexdigest()==INSTALLER_SHA,
            "U2 installer differs from the verified package")
    spec=importlib.util.spec_from_file_location("verified_u2_installer",str(p))
    u=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(u)
    return u

def sets(u):
    old={n:u.read(u.BACKUP/n) for n in u.destinations()}
    u.validate_set(old,True)
    new=u.read_new()
    return old,new

def check_layout(u,old,allow_fit=False):
    u.wrappers()
    u.verify_unchanged_scripts()
    for name in u.LAYOUTS:
        data=u.read(u.destinations()[name])
        allowed=[old[name]]
        if name=="mirror.css" and allow_fit:
            allowed.append(old[name]+FIT)
        require(data in allowed,"Unexpected live layout file: "+name)

def check_binary(u,old,new):
    b=u.read(u.BINARY);s=u.read(u.SUM)
    require(u.sha(b)==u.parse_sum(s),"Guppy checksum mismatch")
    require(b in (old["guppyscreen"],new["guppyscreen"]),"Unexpected Guppy executable")
    require(u.elf(b)==u.elf(new["guppyscreen"]),"MIPS ABI mismatch")
    return b

def swap_pair(u,files):
    require(not u.running(),"Guppy remains active")
    u.atomic(u.BINARY,files["guppyscreen"],u.BINARY)
    u.atomic(u.SUM,files["binary.sha256"],u.SUM)
    require(u.read(u.BINARY)==files["guppyscreen"] and
            u.read(u.SUM)==files["binary.sha256"],"Screen write verification failed")

def known_pair(u,old,new):
    require(u.read(u.BINARY) in (old["guppyscreen"],new["guppyscreen"]) and
            u.read(u.SUM) in (old["binary.sha256"],new["binary.sha256"]),
            "Unexpected concurrent modification; original backup retained")

def keypad(u):
    u.query(True)
    old,new=sets(u)
    check_layout(u,old)
    active=check_binary(u,old,new)
    if active==new["guppyscreen"]:
        print("PASS: U2 keypad already installed; original mirror layout intact")
        return
    require(active==old["guppyscreen"],"Expected working U1 executable")
    u.wrapper(u.STOP);u.wait_stopped()
    try:
        u.query(True)
        check_layout(u,old)
        require(check_binary(u,old,new)==old["guppyscreen"],"Screen changed while stopping")
        swap_pair(u,new)
        u.wrapper(u.START);u.wait_started()
    except Exception:
        print("Keypad update failed; attempting rollback",flush=True)
        try:
            u.query(True);known_pair(u,old,new)
            if u.running():u.wrapper(u.STOP);u.wait_stopped()
            swap_pair(u,old)
            u.wrapper(u.START);u.wait_started()
            print("Previous U1 screen restored")
        except Exception as e:
            print("Rollback stopped; original backup retained:",e,file=sys.stderr)
        raise
    check_layout(u,old)
    print("PASS: U2 keypad installed; all original mirror files unchanged.")
    print("Open Guppy Screen and verify image, 0, Apply value and Unload current before running fit.")

def fit(u,enable):
    u.query(True)
    old,new=sets(u)
    check_layout(u,old,allow_fit=True)
    check_binary(u,old,new)
    path=u.destinations()["mirror.css"]
    data=old["mirror.css"]+(FIT if enable else b"")
    if u.read(path)!=data:
        u.atomic(path,data,path)
    require(u.read(path)==data,"Mirror CSS verification failed")
    print("PASS: "+("safe mirror size limit installed" if enable else "original mirror CSS restored"))
    print("Close Guppy popup, Ctrl+F5 Fluidd, reopen. No service restart.")

def status(u):
    old,new=sets(u)
    check_layout(u,old,allow_fit=True)
    active=check_binary(u,old,new)
    print("Keypad:", "U2" if active==new["guppyscreen"] else "U1")
    print("Mirror:", "safe fit" if u.read(u.destinations()["mirror.css"])==old["mirror.css"]+FIT else "original")
    print("Guppy PIDs:",u.running())
    print("Original rollback backup:",u.BACKUP)

def main():
    require(os.geteuid()==0,"Run as root")
    require(len(sys.argv)==2 and sys.argv[1] in ("keypad","fit","unfit","status"),
            "Usage: K1Max_TipLab_U2_Recovery.py keypad|fit|unfit|status")
    u=load_installer()
    cmd=sys.argv[1]
    if cmd=="keypad":keypad(u)
    elif cmd=="fit":fit(u,True)
    elif cmd=="unfit":fit(u,False)
    else:status(u)

if __name__=="__main__":
    try:main()
    except Exception as e:
        print("STOP:",e,file=sys.stderr)
        sys.exit(1)
