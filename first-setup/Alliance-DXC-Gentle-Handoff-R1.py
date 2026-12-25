#!/usr/bin/env python3
"""DXC exact calibration: turn the gears at F450 during the existing post-switch feed.

Only the DXC calibration handoff is edited. The CFS distance, normal printing,
automatic-feed state, retry policy, 120 mm E budget, and unloading stay unchanged.
"""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

TARGET = Path('/usr/data/GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py')
BEGIN = '# BEGIN ALLIANCE_DXC_GENTLE_HANDOFF_R1'
END = '# END ALLIANCE_DXC_GENTLE_HANDOFF_R1'
EXACT = 'def _exact_after_head(cal, controller, addr, num, error_type):'
FORWARD = 'result=a.move_distance(addr,"FORWARD",cal.candidate)'
ASSIST = 'result=_alliance_dxc_gentle_forward(cal, controller, addr, a, cal.candidate, handoff_extrusion)'
VALIDATE = '        raise error_type("DXC calibration slot mismatch")\n'
COUNT = '    handoff_extrusion=[0]\n'
HELPER = '''# BEGIN ALLIANCE_DXC_GENTLE_HANDOFF_R1
def _alliance_dxc_gentle_forward(cal, controller, addr, action, distance, budget):
    # The native switch has already been detected. Never start another
    # motor movement while the original head seek is still in progress.
    try:
        switch = controller.printer_action.filament_switch_sensor.runout_helper
        head_present = switch.filament_present
        toolhead = cal.printer.lookup_object("toolhead")
        queue = getattr(toolhead, "move_queue", None)
        if queue is None:
            queue = getattr(toolhead, "lookahead", None)
        get_last = queue.get_last
        register = toolhead.register_lookahead_callback
        flush = toolhead.flush_step_generation
        get_time = toolhead.get_last_move_time
        estimated = toolhead.mcu.estimated_print_time
        reactor = cal.reactor
        if not all(callable(f) for f in (get_last, register, flush,
                                          get_time, estimated)):
            raise AttributeError("motion planner interface missing")
    except (AttributeError, KeyError) as exc:
        logging.warning("ALLIANCE DXC GENTLE HANDOFF: unchanged native feed; planner unavailable: %s", exc)
        return action.move_distance(addr,"FORWARD",distance)
    if not head_present:
        return action.move_distance(addr,"FORWARD",distance)

    # Schedule just the existing bounded feed distance as positive E at
    # the existing F450. Count it against the existing 120 mm E budget.
    get_time()
    cal.gcode.run_script_from_command("M83")
    cal.gcode.run_script_from_command("G0 E%d F450" % distance)
    budget[0] += distance
    try:
        move = get_last()
        timing = []
        if move is not None:
            def capture(end):
                duration = move.accel_t + move.cruise_t + move.decel_t
                timing.append((end-duration, end, move.accel_t))
            register(capture)
        # Actually schedule the move on the MCU, rather than leave it in
        # lookahead while sending a serial command to the CFS.
        flush()
        if timing:
            start, end, accel = timing[0]
            target = start + min(max(accel, 0.01), (end-start)*0.25)
            now = reactor.monotonic()
            delay = target - estimated(now)
            if delay > 0:
                reactor.pause(now+delay)
            print_time = estimated(reactor.monotonic())
            logging.info("ALLIANCE DXC GENTLE HANDOFF: %s E%d F450, native forward %d mm; gear overlap at dispatch=%s",
                         cal.active_slot, distance, distance, start <= print_time < end)
        else:
            logging.warning("ALLIANCE DXC GENTLE HANDOFF: %s E%d F450; exact overlap time unavailable",
                            cal.active_slot, distance)
        # Exactly the existing one-shot command, with the existing
        # distance. No PRINT mode, speed override, or extra CFS pulse.
        return action.move_distance(addr,"FORWARD",distance)
    finally:
        # Complete this bounded E movement before returning to native
        # buffer fill or to the existing retry/error handler.
        cal.gcode.run_script_from_command("M400")
# END ALLIANCE_DXC_GENTLE_HANDOFF_R1

'''

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def patch(source):
    need(source.count('# BEGIN ALLIANCE_DXC_EXACT_V3') == 1
         and source.count(EXACT) == 1, 'DXC exact calibration not recognized')
    start = source.index(EXACT)
    end = source.index('\n_exact_original_run=', start)
    block = source[start:end]
    need('_EXACT_FEED = 3\n' in source and
         '    while extruded < 120:\n' in block and
         '        chunk=min(10,120-extruded)\n' in block and
         '    for chunk in (10,10):\n' in block and
         '        cal.gcode.run_script_from_command("G0 E10 F450")\n' in block and
         '        cal.gcode.run_script_from_command("G0 E%d F450"%chunk)\n' in block and
         'a.set_box_mode(addr,"PRINT"' not in block,
         'Existing 3 mm / 120 mm F450 / automatic-feed-off layout differs')
    if BEGIN in source or END in source:
        need(source.count(HELPER) == 1 and block.count(COUNT) == 1
             and block.count(ASSIST) in (1, 2)
             and FORWARD not in block
             and block.count('    extruded=handoff_extrusion[0]\n') == 1,
             'Existing gentle handoff differs')
        return source
    need(block.count(VALIDATE) == 1 and block.count(FORWARD) in (1, 2)
         and block.count('    extruded=0\n') == 1,
         'Existing post-switch handoff layout differs')
    updated = block.replace(VALIDATE, VALIDATE+COUNT, 1)
    updated = updated.replace(FORWARD, ASSIST)
    updated = updated.replace('    extruded=0\n', '    extruded=handoff_extrusion[0]\n', 1)
    result = source[:start]+HELPER+updated+source[end:]
    compile(result, str(TARGET), 'exec')
    # Mechanically verify that nothing other than the three intended
    # edits and helper changed.
    assert result.replace(HELPER, '', 1).replace(VALIDATE+COUNT, VALIDATE, 1).replace(
        ASSIST, FORWARD).replace('    extruded=handoff_extrusion[0]\n',
        '    extruded=0\n', 1) == source
    return result

def install():
    need(os.geteuid() == 0, 'Run as root')
    need(TARGET.is_file() and not TARGET.is_symlink(), 'Calibration source missing')
    raw = TARGET.read_bytes()
    new = patch(raw.decode('utf-8')).encode('utf-8')
    if raw == new:
        print('PASS: DXC gentle handoff already installed.')
        return
    backup = TARGET.with_name(TARGET.name+'.before-gentle-handoff-r1-'+str(time.time_ns()))
    shutil.copy2(TARGET, backup)
    attrs = TARGET.stat()
    fd, tmp = tempfile.mkstemp(prefix='.cfsc-gentle-handoff-', dir=str(TARGET.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
            os.fchown(f.fileno(), attrs.st_uid, attrs.st_gid)
            os.fchmod(f.fileno(), attrs.st_mode & 0o7777)
        need(TARGET.read_bytes() == raw, 'Calibration source changed during installation')
        os.replace(tmp, TARGET)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    print('PASS: DXC switch-triggered F450 gear assist installed for calibration.')
    print('PASS: Existing feed distance, 120 mm E budget, auto-feed off, retries and unloading unchanged.')
    print('Backup:', backup)

if __name__ == '__main__':
    try:
        need(sys.argv[1:] in ([], ['install']),
             'Usage: python3 -B '+Path(__file__).name+' install')
        install()
    except Exception as exc:
        sys.exit('STOP: '+str(exc))
