#!/usr/bin/env python3
"""Read-only validation used by the low-memory installer."""
import os,sys
from pathlib import Path
from importlib.machinery import SourceFileLoader
check=SourceFileLoader("check_idle",str(Path(__file__).with_name("check-idle.py"))).load_module()
ROOT=Path('/usr/data/printer_data/config')
REQUIRED={'KMAX_WIPE_SAVE','KMAX_PURGE_SAVE','KMAX_WIPE_TEST','KMAX_PURGE_TEST','KMAX_START_WIPE','KMAX_START_PURGE'}
def run(mode):
    check.query()
    src=ROOT/'printer.cfg';pack=ROOT/'k1_macro_pack'
    check.require(pack.is_dir() and not pack.is_symlink(),"Existing K1 macro pack required")
    text=src.read_text()
    check.require(any(l.strip()=='[include k1_macro_pack/*.cfg]' for l in text.splitlines()),"Macro pack wildcard include missing")
    check.require((pack/'offset.vars').is_file(),"Existing save_variables file missing")
    objects=set(check.get("printer/objects/list")["objects"])
    commands=set(check.get("printer/objects/query?gcode")["status"]["gcode"]["commands"])
    check.require({'SAVE_VARIABLE','_KMAX_IDLE','_KMAX_HOMED','_KMAX_CONFIRM'}<=commands,"Native persistent-storage or guard commands missing")
    if mode=='active':
        check.require(REQUIRED<=commands and 'gcode_macro _KMAX_WP_STATE' in objects,"U8 macros not loaded")
        check.require(check.get("printer/objects/query?gcode_macro%20_KMAX_WP_STATE")["status"]["gcode_macro _KMAX_WP_STATE"]["version"]==1,"U8 schema mismatch")
    elif mode=='check':
        check.require(not REQUIRED.intersection(commands) and 'gcode_macro _KMAX_WP_STATE' not in objects,"Wipe/purge macros already present; use status or finish")
    elif mode=='idle':
        pass
    else:raise RuntimeError("unknown check")
    print("PASS: "+mode+" - existing persistent macro pack and idle native CFS-C.")
if __name__=='__main__':
    try:run(sys.argv[1])
    except Exception as e:print("STOP:",e,file=sys.stderr);sys.exit(1)
