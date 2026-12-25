#!/usr/bin/env python3
"""Measurement only: DXC calibration's native stage-5 head approach.

Replaces the R1 post-switch measurement with pre-switch measuring-wheel
observations at existing stage-5 checkpoints. No additional movement, no
changed motor settings or calibration logic, and no sensor configuration edits.
"""
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time

TARGET = Path('/usr/data/GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py')
R1_BEGIN = '# BEGIN ALLIANCE_CFS_SPEED_MEASURE_R1'
R1_END = '# END ALLIANCE_CFS_SPEED_MEASURE_R1'
R1_HELPER_SHA = '39788fcdeed02f699d8d9ab9f313fee0ce26daa1756d4ca94928388377d0d57f'
R1_FORWARD = 'result=_alliance_cfs_measure_forward(cal, controller, addr, a, cal.candidate)'
ORIGINAL_FORWARD = 'result=a.move_distance(addr,"FORWARD",cal.candidate)'
BEGIN = '# BEGIN ALLIANCE_CFS_APPROACH_SPEED_R2'
END = '# END ALLIANCE_CFS_APPROACH_SPEED_R2'
HELPER = '''# BEGIN ALLIANCE_CFS_APPROACH_SPEED_R2
def _alliance_approach_speed_sample(cal, action, addr):
    # This helper runs only after successful native stage-5 checkpoints.
    # Read the same cached switch state as native PrinterAction, directly,
    # so diagnostic sampling cannot trigger record_head early.
    if (not getattr(cal, "_dxc_exact_mode", False) or not cal.running
            or cal.sample is None or cal.sample.get("head") is not None
            or cal.phase != "Measuring path"):
        return
    try:
        import math
        helper = cal.c.printer_action.filament_switch_sensor.runout_helper
        if helper.filament_present:
            return
        t0 = cal.reactor.monotonic()
        wheel = float(action.get_measuring_wheel(addr))
        t1 = cal.reactor.monotonic()
        # Reject a reading that straddled the trigger. No poll after detection.
        if helper.filament_present or not math.isfinite(wheel):
            return
        samples = cal.sample.setdefault("_alliance_approach_speed", [])
        samples.append(((t0+t1)/2, wheel, t1-t0,
                        cal.sample.get("cutter") is not None))
        if len(samples) > 32:
            del samples[:-32]
    except Exception as exc:
        # Diagnostic failure must not introduce a new movement or retry.
        logging.warning("ALLIANCE CFS APPROACH SPEED: %s sample unavailable: %s",
                        cal.active_slot, exc)

def _alliance_approach_speed_report(cal):
    # Called after the original record_head logic has confirmed the switch.
    # The wheel value taken at/after the switch is deliberately not used.
    if not getattr(cal, "_dxc_exact_mode", False) or cal.sample is None:
        return
    try:
        import statistics
        points = cal.sample.pop("_alliance_approach_speed", [])
        now = cal.reactor.monotonic()
        if not points:
            logging.info("ALLIANCE CFS APPROACH SPEED: %s INCONCLUSIVE: no usable pre-switch readings", cal.active_slot)
            return
        distance = points[-1][1] - points[0][1]
        direction = 1 if distance >= 0 else -1
        intervals = []
        for a, b in zip(points, points[1:]):
            elapsed = b[0]-a[0]
            travel = direction*(b[1]-a[1])
            # Use the actual encoder delta and real elapsed time. Prefer
            # intervals whose cutter presence has already been established.
            if a[3] and b[3] and elapsed > 0 and elapsed <= 3.0 and travel > 0.5:
                intervals.append((travel/elapsed, travel, elapsed))
        raw = ",".join("%.3fs:%+.3fmm/q%.1fms/c%d" %
                       (t-points[0][0], w-points[0][1], q*1000, int(c))
                       for t,w,q,c in points)
        logging.info("ALLIANCE CFS APPROACH SPEED: %s pre-switch samples=[%s] last=%.1fms before confirmation",
                     cal.active_slot, raw, (now-points[-1][0])*1000)
        if len(intervals) < 2:
            logging.info("ALLIANCE CFS APPROACH SPEED: %s INCONCLUSIVE: fewer than two moving post-cutter intervals",
                         cal.active_slot)
            return
        recent = intervals[-3:]
        rates = [a[0] for a in recent]
        median = statistics.median(rates)
        logging.info("ALLIANCE CFS APPROACH SPEED: %s OBSERVED %.2f mm/s (F%.0f) range %.2f-%.2f mm/s, last %.2f mm/s, %d intervals",
                     cal.active_slot, median, median*60, min(rates), max(rates), rates[-1], len(recent))
    except Exception as exc:
        logging.warning("ALLIANCE CFS APPROACH SPEED: %s report unavailable: %s",
                        cal.active_slot, exc)
# END ALLIANCE_CFS_APPROACH_SPEED_R2

'''

# The exact current native calibration method, as inspected in RC5.
DISPATCH_ANCHOR = '''            except Exception as e:
                self.sample["errors"].append(str(e))
        if active and stage == 7:
            try:
                after = self._wheel(action, addr)
'''
DISPATCH_HOOK = '''            except Exception as e:
                self.sample["errors"].append(str(e))
        if active and stage == 5 and result == self.state_ok:
            _alliance_approach_speed_sample(self, action, addr)
        if active and stage == 7:
            try:
                after = self._wheel(action, addr)
'''
HEAD_ANCHOR = '''                self._phase("Head detected", self.active_slot + ": measured native feed path")
'''
HEAD_HOOK = HEAD_ANCHOR + '''                _alliance_approach_speed_report(self)
'''
EXACT = 'def _exact_after_head(cal, controller, addr, num, error_type):'

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def patch(source):
    if BEGIN in source or END in source:
        need(source.count(HELPER) == 1 and source.count(DISPATCH_HOOK) == 1
             and source.count(HEAD_HOOK) == 1 and R1_BEGIN not in source,
             'Existing approach-measurement patch differs')
        return source
    need(source.count('# BEGIN ALLIANCE_DXC_EXACT_V3') == 1 and
         source.count(EXACT) == 1, 'DXC exact calibration not recognized')
    if R1_BEGIN in source or R1_END in source:
        need(source.count(R1_BEGIN) == source.count(R1_END) == 1,
             'R1 measurement markers differ')
        left = source.index(R1_BEGIN)
        right = source.index(R1_END, left) + len(R1_END)
        need(source[right:right+2] == '\n\n', 'Unexpected R1 helper ending')
        right += 2
        need(hashlib.sha256(source[left:right].encode('utf-8')).hexdigest() == R1_HELPER_SHA,
             'R1 measurement helper changed; no overwrite')
        source = source[:left] + source[right:]
        need(source.count(R1_FORWARD) in (1,2), 'R1 forward call layout differs')
        source = source.replace(R1_FORWARD, ORIGINAL_FORWARD)
    need(source.count(DISPATCH_ANCHOR)==1 and source.count(HEAD_ANCHOR)==1,
         'Existing head-approach layout not recognized')
    source = source.replace(DISPATCH_ANCHOR, DISPATCH_HOOK, 1)
    source = source.replace(HEAD_ANCHOR, HEAD_HOOK, 1)
    source = source.replace(EXACT, HELPER+EXACT, 1)
    compile(source, str(TARGET), 'exec')
    return source

def install():
    need(os.geteuid()==0, 'Run as root')
    need(TARGET.is_file() and not TARGET.is_symlink(), 'Calibration source missing')
    raw = TARGET.read_bytes()
    new = patch(raw.decode('utf-8')).encode('utf-8')
    if raw == new:
        print('PASS: Pre-switch approach speed measurement already installed.')
        return
    backup = TARGET.with_name(TARGET.name+'.before-approach-speed-r2-'+str(time.time_ns()))
    shutil.copy2(TARGET, backup)
    attrs = TARGET.stat()
    fd, tmp = tempfile.mkstemp(prefix='.cfsc-approach-speed-', dir=str(TARGET.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
            os.fchown(f.fileno(), attrs.st_uid, attrs.st_gid)
            os.fchmod(f.fileno(), attrs.st_mode & 0o7777)
        need(TARGET.read_bytes()==raw, 'Calibration source changed during installation')
        os.replace(tmp, TARGET)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    print('PASS: Pre-switch approach measurement installed. R1 post-switch sampling removed if present.')
    print('PASS: Existing movement commands, calibration settings, tips and unloading unchanged.')
    print('Backup:', backup)

if __name__ == '__main__':
    try:
        need(sys.argv[1:] in ([], ['install']),
             'Usage: python3 -B '+Path(__file__).name+' install')
        install()
    except Exception as exc:
        sys.exit('STOP: '+str(exc))
