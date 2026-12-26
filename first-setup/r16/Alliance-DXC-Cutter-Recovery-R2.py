#!/usr/bin/env python3
"""Repair DXC print cutter failure handling; keep one cut, 35 mm, and 208 C."""
import dis
import hashlib
import json
import marshal
import os
import stat
import sys
import tempfile
import time
import types
from pathlib import Path
from urllib.request import urlopen

ROOT = Path('/usr/data/GuppyScreen-CFS-C-Calibrator')
ACTIVE = ROOT / 'cfsc_calibration.py'
NATIVE = ROOT / 'native-box_control.pyc'
BOX = Path('/usr/data/printer_data/config/box.cfg')
NATIVE_HASH = '7c58dc0573350ecb9e4d139a963149a07315344c68e43219ccec9097ed4ad496'
DOUBLE_HASH = 'f60f98ed8fdd9fda3eb8630646183b66ceebbbd7dc67be0eff0ab232bcc3f010'
SINGLE_HASH = 'db07285229dc72da5aef888a40fe24a3b8397d7a9e12f96b6fe3c5c35933752d'
BEGIN = b'# BEGIN ALLIANCE_DXC_PRINT_UNLOAD_R1\n'
END = b'# END ALLIANCE_DXC_PRINT_UNLOAD_R1'
MARK = b'    # BEGIN ALLIANCE_DXC_PRINT_SINGLE_CUT_R1\n'
ANCHOR = b'    tool_scope=set()\n    unload_scope={}\n    cutter_scope={}\n'
ORIGINAL_CALL = b'        cutter_scope[cut_key]=ctx\n        try:\n            return native_unload(controller,*args,**kwargs)\n'
NEW_CALL = ORIGINAL_CALL.replace(b'return native_unload(', b'return print_unload(')

# This is inserted only in the existing print-unload attach scope.
# Both branches have completed all native first-cut/rewind work when
# they skip to bookkeeping. Manual/calibration keep native_unload.
PATCH = b'''    # BEGIN ALLIANCE_DXC_PRINT_SINGLE_CUT_R1
    print_unload=native_unload
    try:
        code=native_unload.__code__
        before=hashlib.sha256(code.co_code).hexdigest()
        if before not in (
            "7c58dc0573350ecb9e4d139a963149a07315344c68e43219ccec9097ed4ad496",
            "f60f98ed8fdd9fda3eb8630646183b66ceebbbd7dc67be0eff0ab232bcc3f010"):
            raise ValueError("Unrecognized native unload")
        bc=bytearray(code.co_code)
        # Five-way clear -> existing bookkeeping (native behavior).
        # Five-way occupied -> keep native rewind, including failures/retries;
        # only successful rewind skips the second left/right cutter cycle.
        for off in (1782,1886):
            if bc[off]!=144 or bc[off+2]!=114:
                raise ValueError("Unexpected unload branch")
            bc[off+1]=2062 >> 8
            bc[off+3]=2062 & 255
        if hashlib.sha256(bc).hexdigest()!=(
                "db07285229dc72da5aef888a40fe24a3b8397d7a9e12f96b6fe3c5c35933752d"):
            raise ValueError("Single-cut code mismatch")
        print_unload=types.FunctionType(code.replace(co_code=bytes(bc)),
            native_unload.__globals__,native_unload.__name__,
            native_unload.__defaults__,native_unload.__closure__)
        print_unload.__kwdefaults__=native_unload.__kwdefaults__
        logging.info("ALLIANCE DXC PRINT SINGLE CUT R1 ACTIVE: first cut and native rewind retained")
    except Exception:
        logging.exception("ALLIANCE DXC PRINT SINGLE CUT R1: existing unload retained")
    # END ALLIANCE_DXC_PRINT_SINGLE_CUT_R1
'''

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def walk(code):
    yield code
    for item in code.co_consts:
        if isinstance(item, types.CodeType):
            yield from walk(item)

def native_check(raw):
    entries = [c for c in walk(marshal.loads(raw[16:])) if c.co_name == 'retrude_material']
    need(len(entries) == 1, 'Native unload method not unique')
    code = entries[0]
    need(digest(code.co_code) == NATIVE_HASH, 'Native unload bytecode differs; no change')
    ins = {i.offset: i for i in dis.get_instructions(code)}
    need(ins[1784].opname == ins[1888].opname == 'POP_JUMP_IF_FALSE'
         and ins[1784].argval == 2062 and ins[1888].argval == 1926
         and ins[1930].argval == 'cut second set left begin 0x011'
         and ins[2056].argval == 'cut second cut_down succ 0x022'
         and ins[2062].opname == 'LOAD_FAST',
         'Native unload control flow differs; no change')
    double = bytearray(code.co_code)
    double[1783], double[1785] = 1926 >> 8, 1926 & 255
    need(digest(double) == DOUBLE_HASH, 'Prior double-cut bytecode mismatch')
    for off in (1782, 1886):
        double[off+1], double[off+3] = 2062 >> 8, 2062 & 255
    need(digest(double) == SINGLE_HASH, 'Single-cut bytecode mismatch')

def prepare_single_cut(raw):
    need(raw.count(BEGIN) == raw.count(END) == 1,
         'Existing DXC print unload R1 not found; no change')
    start = raw.index(BEGIN)
    end = raw.index(END, start)
    block = raw[start:end]
    need(b'_PRINT_UNLOAD_TEMP = 208\n' in block
         and b'_PRINT_UNLOAD_F = 480\n' in block
         and b'controller.gcode.run_script_from_command("M109 S208")' in block,
         'Existing 208 C print unload differs; no change')
    need(b'ALLIANCE_DOUBLE_CUT_V1' in raw and b'ALLIANCE DXC PRINT HANDOFF R2' in raw,
         'Expected current native double cut / DXC R2 handoff not found')
    if MARK in block:
        need(block.count(PATCH) == 1 and block.count(NEW_CALL) == 1,
             'Different single-cut patch exists; no change')
        return raw
    need(block.count(ANCHOR) == block.count(ORIGINAL_CALL) == 1
         and b'        if key not in tool_scope or key in unload_scope:\n            return native_unload(controller,*args,**kwargs)' in block,
         'Existing print unload wrapper differs; no change')
    new = block.replace(ANCHOR, PATCH + ANCHOR).replace(ORIGINAL_CALL, NEW_CALL)
    return raw[:start] + new + raw[end:]

def idle():
    # Only inhibit installation during print/calibration. No temperature
    # check, motion, cutter command, or hardware change is performed here.
    url = ('http://127.0.0.1:7125/printer/objects/query?'
           'print_stats&virtual_sdcard&pause_resume&cfs_calibration&cfs_tip_lab')
    with urlopen(url, timeout=5) as f:
        s = json.load(f)['result']['status']
    need(s['print_stats']['state'] in ('standby', 'complete', 'cancelled', 'error')
         and s['virtual_sdcard']['is_active'] is False
         and s['pause_resume']['is_paused'] is False
         and s['cfs_calibration']['running'] is False
         and s['cfs_tip_lab']['running'] is False,
         'Finish or cancel the current print/calibration before installing')

def atomic(path, raw, st):
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            os.fchown(f.fileno(), st.st_uid, st.st_gid)
            os.fchmod(f.fileno(), stat.S_IMODE(st.st_mode))
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, str(path))
        d = os.open(str(path.parent), os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
    finally:
        if os.path.exists(name):
            os.unlink(name)

# The native Python 3.8 exception handler at offset 500 is entered only
# after the exception triple has been consumed. Re-raise immediately;
# native surrounding exception/finally handlers and PAUSE remain intact.
TN_HASH = '2828bb6a40cd070aa09d1a5e6f13f389b7772b59b78fc133d73d19a854316060'
TN_FIXED_HASH = 'a7c62e713c6d3700b00f4a53cfd483302d4158872b7918c3b7f3239e4d63a702'
TN_OLD = bytes((136,0,106,18,160,33,161,0,144,2,114,2,130,0))
TN_NEW = bytes((130,0)+(9,0)*6)
METHOD_HASHES = {
    'Tn_action': TN_HASH,
    'get_motor_pos_state': '027acf993b2c4c3ff0670350390b4961a11fb86415b62cec97dd1e2658fdeb2a',
    'motor_move_process': '69e3618c8383cd6f0e49b717bd02bac18d72f943a31017f7250ef55f184f93ee',
    'emergency_stop_box': 'b1351ce438392f86a6f5b8acf66af4ec387c9005a91fb4db354673ab449dd092',
    'cmd_BOX_TNN_RETRY': '45a8775cbfc3c9a4090d38cf1b420218837011ab18692eb768846cf3da6d0477',
    'check_box_online': 'c8756a64e44a3a294e5f0170cbf8c431e42f56087674b4eedc30daee7442f04a',
}
RECOVERY_MARK = b'# BEGIN ALLIANCE_DXC_CUTTER_RECOVERY_R2\n'

# This helper is placed exactly where the previous R2 stop-only helper lived.
# The motion on a successful tool change is unchanged except for a single
# cut and position checks. On failure, no new filament feed signal is sent.
RECOVERY = b"""# BEGIN ALLIANCE_DXC_CUTTER_RECOVERY_R2
def _print_handoff_no_retry(native):
    code=native.__code__
    if (hashlib.sha256(code.co_code).hexdigest()!=
            '2828bb6a40cd070aa09d1a5e6f13f389b7772b59b78fc133d73d19a854316060'
            or code.co_code[500:514]!=bytes((136,0,106,18,160,33,161,0,144,2,114,2,130,0))):
        raise ValueError("Unrecognized native tool-change retry")
    bc=bytearray(code.co_code)
    bc[500:514]=bytes((130,0)+(9,0)*6)
    if hashlib.sha256(bc).hexdigest()!=(
            'a7c62e713c6d3700b00f4a53cfd483302d4158872b7918c3b7f3239e4d63a702'):
        raise ValueError("Unexpected native retry patch")
    result=types.FunctionType(code.replace(co_code=bytes(bc)),native.__globals__,
                              native.__name__,native.__defaults__,native.__closure__)
    result.__kwdefaults__=native.__kwdefaults__
    return result

def _print_handoff_recover(controller,tnn,previous,error_type,state_ok):
    # Stop the involved boxes (including any box the native unload could
    # have discovered by scanning) before commanding the cutter.
    involved={int(slot[1]) for slot in (tnn,previous) if slot in SLOTS}
    failed=False
    for addr in range(1,5):
        try:
            if addr in involved or controller.check_box_online(addr):
                controller.box_action.emergency_stop_box(addr)
        except Exception:
            failed=True
            logging.exception("ALLIANCE CUTTER R2: CFS stop failed addr=%d",addr)
    if failed or not involved:
        raise error_type("CFS stop unconfirmed; cutter recovery not attempted")
    if controller.gcode.is_mcu_stop():
        return
    action=controller.cut_action
    pos=action.get_motor_pos_state()
    if type(pos) is not int or pos not in (0,1,2):
        raise error_type("cut home failed")
    if pos!=1:
        # Exactly one native RIGHT move. Never drive against both switches,
        # never fake a home result, and never issue another feed command.
        if action.motor_move_process("RIGHT")!=state_ok:
            raise error_type("cut home failed")
        if action.get_motor_pos_state()!=1:
            raise error_type("cut home failed")
    logging.warning("ALLIANCE CUTTER R2: feeder stopped; cutter RIGHT=1; native retry cancelled")
# END ALLIANCE_DXC_CUTTER_RECOVERY_R2
"""

OLD_STOP_START = b'def _print_handoff_stop_box(controller,tnn):\n'
OLD_STOP_END = b'# END ALLIANCE_DXC_PRINT_GENTLE_HANDOFF_R1'
EDITS = (
    # Recheck the live position on all incoming feed stages during a DXC
    # print; calibration and non-print paths retain the original checks.
    (b'''    def dispatch(self, addr, num, stage):
        load = holder.get("load")
        if load is not None and not load[1] and getattr(load[0], "box_action", None) is self:
''',
     b'''    def dispatch(self, addr, num, stage):
        load = holder.get("load")
        cal = holder.get("cal")
        if (load is not None and getattr(load[0], "box_action", None) is self
                and (not load[1] or (cal is not None and cal.c is load[0]
                     and not cal.running and cal.extruder == "DXC"
                     and load[0].print_stats.state in ("printing","paused")
                     and not getattr(load[0],"is_refilling",False)))):
'''),
    (b'''            load[1] = True
            logging.info("CFS-C pre-feed: cutter RIGHT=1 verified")
        cal = holder.get("cal")
''',
     b'''            if not load[1]:
                logging.info("CFS-C pre-feed: cutter RIGHT=1 verified")
            load[1] = True
'''),
    (b'''        native_tool_change=cls.Tn_action
        print_code=_print_handoff_native_code(original.__code__)
''',
     b'''        native_tool_change=cls.Tn_action
        no_retry_tool_change=_print_handoff_no_retry(native_tool_change)
        print_code=_print_handoff_native_code(original.__code__)
'''),
    (b'''            try:
                return native_tool_change(controller,*args,**kwargs)
            except Exception:
                # Stop again if the final native retry propagates an error.
                if active:
                    _print_handoff_stop_box(controller,tnn)
                raise
''',
     b'''            previous=getattr(controller,"last_finish_tnn",None)
            try:
                fn=no_retry_tool_change if active else native_tool_change
                return fn(controller,*args,**kwargs)
            except Exception:
                if active:
                    try:
                        _print_handoff_recover(controller,tnn,previous,ns["ActionError"],ns["STATE_OK"])
                    except Exception:
                        logging.exception("ALLIANCE CUTTER R2: recovery failed; inspect cutter before resuming")
                        raise
                raise
'''),
    (b'''            try:
                return print_load(controller,tnn)
            except Exception:
                _print_handoff_stop_box(controller,tnn)
                raise
''',
     b'''            return print_load(controller,tnn)
'''),
    # The paused-print Retry button sometimes calls unload directly rather
    # than Tn_action. Keep that one direct unload in the same cut scope;
    # ordinary manual operations and calibration stay unchanged.
    (b'''    tool_scope=set()
    unload_scope={}
    cutter_scope={}
''',
     b'''    tool_scope=set()
    retry_scope=set()
    unload_scope={}
    cutter_scope={}
    native_retry=cls.cmd_BOX_TNN_RETRY
'''),
    (b'''    def unload(controller,*args,**kwargs):
        key=id(controller)
        if key not in tool_scope or key in unload_scope:
            return native_unload(controller,*args,**kwargs)
''',
     b'''    def retry(controller,*args,**kwargs):
        key=id(controller)
        try:
            cal=controller.printer.lookup_object("cfs_calibration")
            active=(cal.c is controller and not cal.running and cal.extruder=="DXC"
                    and controller.print_stats.state=="paused"
                    and not getattr(controller,"is_refilling",False)
                    and not (controller.is_retrude_finish and controller.last_start_tnn))
        except Exception:
            active=False
        if not active or key in retry_scope:
            return native_retry(controller,*args,**kwargs)
        retry_scope.add(key)
        try:
            return native_retry(controller,*args,**kwargs)
        finally:
            retry_scope.discard(key)

    def unload(controller,*args,**kwargs):
        key=id(controller)
        direct_retry=key in retry_scope and key not in tool_scope
        if (key not in tool_scope and not direct_retry) or key in unload_scope:
            return native_unload(controller,*args,**kwargs)
'''),
    (b'''        cutter_scope[cut_key]=ctx
        try:
            return print_unload(controller,*args,**kwargs)
        finally:
''',
     b'''        cutter_scope[cut_key]=ctx
        try:
            return print_unload(controller,*args,**kwargs)
        except Exception:
            if direct_retry:
                _print_handoff_recover(controller,controller.last_start_tnn,slot,
                                       error_type,ns["STATE_OK"])
            raise
        finally:
'''),
    # Native trim stage 1 is LEFT preparation, not a load-through command.
    # Require the expected physical endpoint before the existing trim
    # sequence sends its material-to-cut command. After stage 2 the
    # cutter must be RIGHT/home again. No extra normal cutter movements.
    (b'''        return native_cut(action,stage)

    cls.Tn_action=tool
''',
     b'''        if ctx is not None and stage==1 and action.get_motor_pos_state()!=1:
            raise error_type("cut home failed")
        result=native_cut(action,stage)
        if ctx is not None and result==ns["STATE_OK"] and stage in (1,2):
            if action.get_motor_pos_state()!=(2 if stage==1 else 1):
                raise error_type("cut home failed")
        return result

    cls.Tn_action=tool
    cls.cmd_BOX_TNN_RETRY=retry
'''),
)

def prepare(raw):
    if RECOVERY_MARK in raw:
        need(raw.count(RECOVERY)==1 and all(raw.count(new)==1 for old,new in EDITS)
             and raw.count(PATCH)==1, 'Different recovery patch exists; no change')
        return raw
    raw=prepare_single_cut(raw)
    need(raw.count(OLD_STOP_START)==raw.count(OLD_STOP_END)==1,
         'Existing R2 handoff differs; no change')
    start=raw.index(OLD_STOP_START)
    end=raw.index(OLD_STOP_END,start)
    need(raw[start:end].count(b'controller.box_action.emergency_stop_box(addr)')==1,
         'Existing R2 stop helper differs')
    raw=raw[:start]+RECOVERY+raw[end:]
    for old,new in EDITS:
        need(raw.count(old)==1,'Current calibrator differs at: '+old.splitlines()[0].decode())
        raw=raw.replace(old,new,1)
    need(b'_print_handoff_stop_box(' not in raw,'An old stop-only path remains')
    return raw

def check_recovery_native(raw):
    native_check(raw)
    entries=list(walk(marshal.loads(raw[16:])))
    for name,expected in METHOD_HASHES.items():
        matches=[c for c in entries if c.co_name==name]
        need(len(matches)==1 and digest(matches[0].co_code)==expected,
             'Native '+name+' differs; no change')
        if name=='Tn_action':
            code=matches[0]
            need(code.co_code[500:514]==TN_OLD,'Retry instruction mismatch')
            ins={i.offset:i for i in dis.get_instructions(code)}
            need(ins[500].opname=='LOAD_DEREF' and ins[512].opname=='RAISE_VARARGS',
                 'Retry exception handler differs')
            need(digest(code.co_code[:500]+TN_NEW+code.co_code[514:])==TN_FIXED_HASH,
                 'Retry replacement mismatch')

def cut35(raw):
    import re
    pattern=rb'(?m)^(retrude_cut_material_length[ \t]*:[ \t]*)(30(?:\.0+)?|35(?:\.0+)?)([ \t]*(?:[#;][^\r\n]*)?)(\r?)$'
    need(len(re.findall(rb'(?m)^\s*retrude_cut_material_length\s*:',raw))==1,
         'Cut length not unique; no change')
    new,n=re.subn(pattern,rb'\g<1>35\g<3>\g<4>',raw)
    need(n==1,'Expected current cut length 30 or 35 mm; no change')
    return new

def main():
    need(sys.argv[1:]==['install'],'Usage: Alliance-DXC-Cutter-Recovery-R2.py install')
    need(sys.version_info[:2]==(3,8),'Run on printer Python 3.8')
    for p in (ACTIVE,BOX,NATIVE):
        need(p.is_file() and not p.is_symlink(),'Required regular file not found: '+str(p))
    old=ACTIVE.read_bytes()
    cfg=BOX.read_bytes()
    native=NATIVE.read_bytes()
    check_recovery_native(native)
    new=prepare(old)
    newcfg=cut35(cfg)
    compile(new,str(ACTIVE),'exec')
    idle()
    changes=[(p,b,a,p.stat()) for p,b,a in ((ACTIVE,old,new),(BOX,cfg,newcfg)) if b!=a]
    if not changes:
        print('PASS: cutter recovery R2 and 35 mm already installed.')
        return
    stamp=str(time.time_ns())
    for p,b,a,st in changes:
        need(p.read_bytes()==b,'File changed; no replacement: '+str(p))
        backup=p.with_name(p.name+'.before-cutter-recovery-r2-'+stamp)
        with backup.open('xb') as f:
            os.fchown(f.fileno(),st.st_uid,st.st_gid)
            os.fchmod(f.fileno(),stat.S_IMODE(st.st_mode))
            f.write(b); f.flush(); os.fsync(f.fileno())
    idle()
    need(ACTIVE.read_bytes()==old and BOX.read_bytes()==cfg and NATIVE.read_bytes()==native,
         'Files changed; no replacement')
    try:
        for p,b,a,st in changes:
            atomic(p,a,st)
            need(p.read_bytes()==a,'Readback failed: '+str(p))
    except Exception:
        for p,b,a,st in changes:
            if p.read_bytes()==a:
                atomic(p,b,st)
        raise
    print('PASS: one print cut, verified cutter endpoints, no automatic failed-tool retry.')
    print('PASS: CFS stops on failure; one RIGHT recovery move if needed; 35 mm; 208 C retained.')
    print('Backups: .before-cutter-recovery-r2-'+stamp)

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('STOP:',exc,file=sys.stderr)
        sys.exit(1)
