#!/usr/bin/env python3
"""Organize Tony's K1 Max Macro Pack v1 in Fluidd only. Python 3.8+, stdlib.

Read/write exactly server.database.item namespace=fluidd key=macros.
No firmware, printer.cfg, Fluidd UI source, CFS, webcam, or Klipper changes.
Usage: self-test | check | apply | status | rollback
"""
import argparse
import copy
import json
import os
from pathlib import Path
import time
import urllib.request
import uuid

API = "http://127.0.0.1:7125"
ITEM = "/server/database/item"
QUERY = ITEM + "?namespace=fluidd&key=macros"
BACKUPS = Path("/usr/data/.kmax-fluidd-macro-organizer")
EXPECTED = frozenset(
    """KMAX_CAL_ACCEL_NOISE
KMAX_CAL_ACCEL_QUERY
KMAX_CAL_BELT_A
KMAX_CAL_BELT_B
KMAX_CAL_CONFIG_SAVE
KMAX_CAL_FULL_MESH
KMAX_CAL_INPUT_SHAPER
KMAX_CAL_MESH_CLEAR
KMAX_CAL_MESH_LOAD_DEFAULT
KMAX_CAL_MESH_REPORT
KMAX_CAL_PID_BED
KMAX_CAL_PID_HOTEND
KMAX_CAL_PROBE_ACCURACY
KMAX_CAL_RESONANCE_X
KMAX_CAL_RESONANCE_Y
KMAX_CAL_SCREW_MANUAL_INFO
KMAX_CAL_SCREW_PREVIEW
KMAX_CAL_SCREW_TEST
KMAX_CFS_AUTO_REFILL
KMAX_CFS_BUFFER
KMAX_CFS_CAL_STATUS
KMAX_CFS_COLOR
KMAX_CFS_CUTTER_CLOSE
KMAX_CFS_CUTTER_OPEN
KMAX_CFS_CUTTER_SENSOR
KMAX_CFS_DXC_SENSOR
KMAX_CFS_FIRMWARE
KMAX_CFS_HARDWARE
KMAX_CFS_LOAD_A
KMAX_CFS_LOAD_B
KMAX_CFS_LOAD_C
KMAX_CFS_LOAD_D
KMAX_CFS_PATH_CALIBRATE
KMAX_CFS_REFILL_IGNORE_COLOR
KMAX_CFS_REMAINING
KMAX_CFS_RFID
KMAX_CFS_SLOT_STATUS
KMAX_CFS_STATUS
KMAX_CFS_TIP_RELOAD
KMAX_CFS_TIP_SAVE
KMAX_CFS_TIP_STATUS
KMAX_CFS_TIP_TEST_PLA
KMAX_CFS_TIP_TEST_SILK
KMAX_CFS_TIP_UNDO
KMAX_CFS_UNLOAD
KMAX_CFS_WHEEL
KMAX_DIAG_ENDSTOPS
KMAX_DIAG_FIRMWARE_RESTART
KMAX_DIAG_POSITION
KMAX_DIAG_PRINTER
KMAX_DIAG_PROBE
KMAX_DIAG_RESTART
KMAX_DIAG_TMC_E
KMAX_DIAG_TMC_X
KMAX_DIAG_TMC_Y
KMAX_DIAG_TMC_Z
KMAX_FAN_ALL_OFF
KMAX_FAN_CHASSIS
KMAX_FAN_MODEL
KMAX_FAN_SIDE
KMAX_FILAMENT_EXTRUDE
KMAX_FILAMENT_NOZZLE_CLEAN
KMAX_FILAMENT_RETRACT
KMAX_HEAT_ABS
KMAX_HEAT_ASA
KMAX_HEAT_COOLDOWN
KMAX_HEAT_PETG
KMAX_HEAT_PLA
KMAX_HEAT_SILK
KMAX_LED
KMAX_MOVE_BED_DOWN
KMAX_MOVE_BED_UP
KMAX_MOVE_CENTER
KMAX_MOVE_HOME_ALL
KMAX_MOVE_HOME_X
KMAX_MOVE_HOME_Y
KMAX_MOVE_HOME_Z
KMAX_MOVE_MAINTENANCE
KMAX_MOVE_MOTORS_OFF
KMAX_MOVE_PARK
KMAX_TUNE_ACCELERATION
KMAX_TUNE_FLOW
KMAX_TUNE_PRESSURE_ADVANCE
KMAX_TUNE_RESET_SPEED_FLOW
KMAX_TUNE_SPEED
KMAX_Z_BED_DOWN_005
KMAX_Z_BED_DOWN_010
KMAX_Z_BED_DOWN_025
KMAX_Z_BED_DOWN_050
KMAX_Z_BED_UP_005
KMAX_Z_BED_UP_010
KMAX_Z_BED_UP_025
KMAX_Z_BED_UP_050
KMAX_Z_OFFSET_APPLY
KMAX_Z_OFFSET_SET
KMAX_Z_OFFSET_SHOW
KMAX_Z_PAPER_ABORT
KMAX_Z_PAPER_ACCEPT
KMAX_Z_PAPER_START
KMAX_WIPE_SAVE
KMAX_WIPE_TEST
KMAX_PURGE_SAVE
KMAX_PURGE_TEST
KMAX_START_WIPE
KMAX_START_PURGE""".split()
)

GROUPS = [
    ("Motion / Parking", ("MOVE",)),
    ("Calibration", ("CAL",)),
    ("Z-Offset / Paper Test", ("Z",)),
    ("CFS-C / DXC / Tip Lab", ("CFS",)),
    ("Heat / Filament", ("HEAT", "FILAMENT")),
    ("Wipe / Purge", ("WIPE", "PURGE", "START")),
    ("Fans / Lighting", ("FAN", "LED")),
    ("Live Tuning", ("TUNE",)),
    ("Diagnostics / Service", ("DIAG",)),
]

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def request(path, body=None):
    req=urllib.request.Request(API+path)
    if body is not None:
        req=urllib.request.Request(API+path,
            data=json.dumps(body,separators=(",",":"),allow_nan=False).encode("utf-8"),
            headers={"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=15) as f:
        response=json.load(f)
    require(isinstance(response,dict) and "result" in response,
            "NEXUSP returned an error: "+str(response)[:500])
    return response["result"]

def validate(value):
    require(isinstance(value,dict),"Unexpected macro settings value")
    require(isinstance(value.get("categories"),list) and
            isinstance(value.get("stored"),list),"Unexpected Fluidd macro schema")
    seen=set()
    for category in value["categories"]:
        require(isinstance(category,dict) and isinstance(category.get("id"),str)
                and isinstance(category.get("name"),str) and category["id"],
                "Invalid category entry")
        require(category["id"] not in seen,"Duplicate category ID; nothing changed")
        seen.add(category["id"])
    seen=set()
    for entry in value["stored"]:
        require(isinstance(entry,dict) and isinstance(entry.get("name"),str)
                and entry["name"],"Invalid stored macro entry")
        name=entry["name"].upper()
        require(name not in seen,"Duplicate macro settings for "+name)
        seen.add(name)
    return value

def get():
    r=request(QUERY)
    require(r.get("namespace")=="fluidd" and r.get("key")=="macros",
            "Unexpected database item; refusing to write")
    return validate(r["value"])

def active_macros():
    r=request("/printer/objects/query?configfile")
    sections=r["status"]["configfile"]["config"]
    return {s.split(None,1)[1].upper() for s in sections
            if s.lower().startswith("gcode_macro ")}

def check_installed():
    missing=EXPECTED-active_macros()
    require(not missing,"Missing active macro(s): "+", ".join(sorted(missing))+
            ". Restart Klipper or check original pack first.")

def require_idle():
    r=request("/printer/objects/query?print_stats&virtual_sdcard&pause_resume")
    s=r["status"]
    require(s["print_stats"]["state"] in ("standby","complete","cancelled")
            and s["virtual_sdcard"]["is_active"] is False
            and s["pause_resume"]["is_paused"] is False,
            "Finish the current print before changing Fluidd settings.")

def group_for(name):
    prefix=name.split("_",2)[1]
    return next(group for group,prefixes in GROUPS if prefix in prefixes)

def plan(before):
    validate(before)
    after=copy.deepcopy(before)
    category_ids={}
    newly_created=[]
    for label,_ in GROUPS:
        matches=[x for x in after["categories"] if x["name"].strip().casefold()==label.casefold()]
        require(len(matches)<=1,"Duplicate category name "+label+"; resolve it first")
        if matches:
            category_ids[label]=matches[0]["id"]
        else:
            # UUIDs generated per apply, existing category IDs always retained.
            ident=str(uuid.uuid4())
            after["categories"].append({"id":ident,"name":label})
            category_ids[label]=ident
            newly_created.append(label)
    entries={s["name"].upper():s for s in after["stored"]}
    added=changed=0
    for name in sorted(EXPECTED):
        ident=category_ids[group_for(name)]
        if name in entries:
            entry=entries[name]
            if entry.get("categoryId")!=ident:
                entry["categoryId"]=ident
                changed+=1
        else:
            # Mirror the exact field format observed in Tony's Fluidd v1.38.2.
            # Macro guards already enforce idle-dependent operations.
            after["stored"].append({
                "alias":"","visible":True,"disabledWhilePrinting":False,
                "color":"","categoryId":ident,"name":name,
            })
            added+=1
    validate(after)
    return after,added,changed,newly_created

def report(value):
    by_id={c["id"]:c["name"] for c in value["categories"]}
    counts={name:0 for name,_ in GROUPS}
    unassigned=[]
    for name in sorted(EXPECTED):
        entry=next((s for s in value["stored"] if s["name"].upper()==name),None)
        cat=by_id.get(entry.get("categoryId")) if entry else None
        label=group_for(name)
        if cat is not None and cat.strip().casefold()==label.casefold():
            counts[label]+=1
        else:
            unassigned.append(name)
    for label,_ in GROUPS:
        print("%-28s %2d"%(label,counts[label]))
    print("Organized: %d/%d"%(sum(counts.values()),len(EXPECTED)))
    if unassigned:
        print("Not assigned to target group:",len(unassigned))
    return not unassigned

def write_backup(before,after):
    BACKUPS.mkdir(mode=0o700,exist_ok=True)
    require(not BACKUPS.is_symlink(),"Backup directory is a symlink; stop")
    path=BACKUPS/("macro-categories-%d.json"%time.time_ns())
    blob={"format":1,"namespace":"fluidd","key":"macros","before":before,"after":after}
    fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump(blob,f,indent=2,allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    require(json.loads(path.read_text())==blob,"Backup verification failed")
    return path

def write_checked(expected,value):
    # Refuse overwrite if another Fluidd tab changed settings since GET.
    require(get()==expected,"Macro settings changed since read; close Fluidd tabs and rerun check")
    try:
        request(ITEM,{"namespace":"fluidd","key":"macros","value":value})
    except Exception as e:
        # An HTTP timeout can mean the write succeeded. Never blindly retry.
        try:
            actual=get()
        except Exception:
            raise RuntimeError("Write outcome uncertain. Backup retained. Run status; do not retry blindly: "+str(e))
        if actual==value:
            print("API response failed but read-back matches requested settings.")
            return
        if actual==expected:
            raise RuntimeError("Database write rejected; read-back confirms original settings retained: "+str(e))
        raise RuntimeError("Unexpected database value after request. Backup retained. Do not retry: "+str(e))
    require(get()==value,
            "Write response received, but read-back differs. Backup retained; inspect status before retry.")

def check():
    check_installed()
    before=get()
    after,added,changed,created=plan(before)
    print("PASS: exact active 105 KMAX macros and Fluidd macro settings schema")
    print("Existing categories:",len(before["categories"]))
    print("New categories:",", ".join(created) if created else "none")
    print("New assignments:",added,"; existing assignments to update:",changed)
    print("Existing custom macro aliases, visibility, colors, other fields and non-KMAX macros preserved.")
    report(after)
    print("No database writes performed.")

def apply():
    require_idle()
    check_installed()
    before=get()
    after,added,changed,created=plan(before)
    if after==before:
        print("Already organized; no database write needed.")
        report(before)
        return
    backup=write_backup(before,after)
    print("Verified backup:",backup,flush=True)
    write_checked(before,after)
    print("PASS: Fluidd macro categories saved and verified")
    report(get())
    print("Open or hard-refresh Fluidd. No Klipper restart required.")

def seed_fresh():
    """First-boot only: initialize a missing macro key, never overwrite it.

    Default state is from the bundled official Fluidd 1.38.2 asset:
    stored:[], categories:[], expanded:[0].
    """
    require_idle()
    check_installed()
    def absent():
        r=request("/server/database/list")
        ns=r.get("namespaces")
        require(isinstance(ns,list) and all(isinstance(n,str) for n in ns),
                "Unrecognized database list schema")
        if "fluidd" not in ns:
            return True
        r=request("/server/database/item?namespace=fluidd")
        require(r.get("namespace")=="fluidd" and isinstance(r.get("value"),dict),
                "Unexpected Fluidd namespace schema")
        return "macros" not in r["value"]
    if not absent():
        apply()
        return
    after,_,_,_=plan({"categories":[],"stored":[],"expanded":[0]})
    require_idle()
    require(absent(),"Macro settings appeared during installation; left unchanged")
    # The new web server has not started yet. A lost response is checked once;
    # we do not retry a POST that could have succeeded.
    try:
        request(ITEM,{"namespace":"fluidd","key":"macros","value":after})
    except Exception:
        require(get()==after,"Macro settings write not confirmed")
    require(get()==after,"New macro categories did not read back")
    print("PASS: new Fluidd macro settings initialized and verified")

def rollback():
    require_idle()
    candidates=sorted(BACKUPS.glob("macro-categories-*.json"))
    require(candidates,"No organizer backup found")
    path=candidates[-1]
    b=json.loads(path.read_text())
    require(b.get("format")==1 and b.get("namespace")=="fluidd" and b.get("key")=="macros",
            "Unexpected backup format; refusing rollback")
    before=validate(b["before"]); after=validate(b["after"])
    current=get()
    if current==before:
        print("Already at backed-up settings; no write.")
        return
    require(current==after,"Settings have changed since organizer ran. Refusing to overwrite newer edits.")
    write_checked(after,before)
    print("PASS: exact earlier Fluidd macro settings restored:",path)
    print("Refresh Fluidd; no Klipper restart required.")

def self_test():
    sample={"categories":[{"id":"fa4b9c31-e7f4-4ec1-8b42-458d32d3f5b9","name":"Calibration"}],
            "stored":[{"alias":"","visible":True,"disabledWhilePrinting":False,"color":"",
                       "categoryId":"fa4b9c31-e7f4-4ec1-8b42-458d32d3f5b9","name":"KMAX_CAL_FULL_MESH"},
                      {"name":"CANCEL_PRINT","alias":"Stop Print","visible":False,
                       "disabledWhilePrinting":False,"color":"#ffffff","categoryId":None}],
            "unrelated":{"keep":True}}
    original=copy.deepcopy(sample)
    after,added,changed,created=plan(sample)
    assert sample==original and added==104 and changed==0 and len(created)==8
    assert after["stored"][0]==original["stored"][0] and after["stored"][1]==original["stored"][1]
    assert after["unrelated"]==original["unrelated"]
    assert len(after["categories"])==9 and len(after["stored"])==106
    assert report(after)
    second,*_=plan(after)
    assert second==after
    altered=copy.deepcopy(after)
    entry=next(s for s in altered["stored"] if s["name"]=="KMAX_CFS_LOAD_A")
    entry.update(alias="Blue",visible=False,color="custom",disabledWhilePrinting=True,categoryId=None)
    fixed,*_=plan(altered)
    f=next(s for s in fixed["stored"] if s["name"]=="KMAX_CFS_LOAD_A")
    assert f["alias"]=="Blue" and not f["visible"] and f["color"]=="custom" and f["disabledWhilePrinting"]
    assert f["categoryId"] is not None
    bad=copy.deepcopy(sample);bad["categories"].append({"id":"other","name":"Calibration"})
    try:plan(bad)
    except RuntimeError:pass
    else:raise AssertionError("Duplicate category not rejected")
    # Mock database: check write is exactly the target item and reject races.
    from unittest.mock import patch
    state=copy.deepcopy(sample)
    def fake_get():return copy.deepcopy(state)
    def fake_request(path,body=None):
        assert path==ITEM and body["namespace"]=="fluidd" and body["key"]=="macros"
        state.clear();state.update(copy.deepcopy(body["value"]))
        return body
    with patch(__name__+".get",fake_get),patch(__name__+".request",fake_request):
        write_checked(sample,after)
        assert state==after
        try:write_checked(sample,after)
        except RuntimeError:pass
        else:raise AssertionError("Stale write not blocked")
        write_checked(after,sample)
        assert state==sample
    print("PASS: all 105 assignments, preserve existing settings, idempotency, stale-write rejection, exact rollback")
    print("No real printer API or database writes in self-test.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("self-test","check","apply","status","rollback","seed-fresh"))
    arg=parser.parse_args().action
    try:
        if arg=="self-test":self_test()
        elif arg=="check":check()
        elif arg=="apply":apply()
        elif arg=="seed-fresh":seed_fresh()
        elif arg=="status":report(get())
        elif arg=="rollback":rollback()
    except Exception as e:
        print("STOP:",e)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
