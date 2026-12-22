import json
import sys
from urllib.request import urlopen
MACROS={"KMAX_Z_PAPER_START","KMAX_Z_PAPER_ACCEPT","KMAX_Z_PAPER_ABORT",
        "KMAX_Z_OFFSET_SET","KMAX_Z_OFFSET_APPLY","KMAX_Z_OFFSET_SHOW","KMAX_HEAT_COOLDOWN"}
MACROS.update("KMAX_Z_BED_%s_%s"%(direction,step) for direction in ("UP","DOWN") for step in ("005","010","025","050"))

def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def get(path):
    with urlopen("http://127.0.0.1:7125/"+path,timeout=8) as f:
        return json.load(f)["result"]
def query(require_macros=True):
    names=set(get("printer/objects/list")["objects"])
    mandatory={"webhooks","print_stats","virtual_sdcard","idle_timeout","pause_resume","box"}
    if require_macros:mandatory.update(("gcode_macro _KMAX_Z_STATE","save_variables"))
    require(mandatory<=names,"Required printer objects unavailable; verify macro pack / Moonraker")
    wanted=mandatory|({"gcode_macro _KMAX_Z_STATE","cfs_calibration","cfs_tip_lab"}&names)
    url="printer/objects/query?"+"&".join(x.replace(" ","%20") for x in sorted(wanted))
    s=get(url)["status"];b=s["box"]
    require(s["webhooks"]["state"]=="ready" and s["print_stats"]["state"] in ("standby","complete","cancelled")
        and s["virtual_sdcard"]["is_active"] is False and s["pause_resume"]["is_paused"] is False
        and s["idle_timeout"]["state"].lower() in ("idle","ready")
        and b["enable"]==1 and str(b["state"]).lower() in ("connect","idle","ready")
        and str(b["cutter_state"]).lower() in ("connect","idle","ready")
        and b["is_preloading"] in (0,False,"0") and isinstance(b["preloading_nums"],dict)
        and all(v in (0,False,"0") for v in b["preloading_nums"].values()),
        "Printer/CFS-C must be connected and idle")
    for n in ("T1","T2","T3","T4"):
        state=str(b.get(n,{}).get("state","")).lower()
        require(state in ("","none","-1","offline","disconnected","connect","idle","ready"),"CFS unit busy: "+n)
    for n in ("cfs_calibration","cfs_tip_lab"):
        if n in names:require(s[n]["running"] is False,n+" running")
    if "gcode_macro _KMAX_Z_STATE" in names:
        require(s["gcode_macro _KMAX_Z_STATE"]["active"] in (0,False),"Finish or abort paper test first")
    if require_macros:
        missing=MACROS-set(get("printer/gcode/help"))
        require(not missing,"Macro pack incomplete: "+", ".join(sorted(missing)))
        require(isinstance(s["save_variables"]["variables"],dict),"Persistent variables not available")

if __name__=="__main__":
    try:
        query()
        print("PASS: printer and CFS-C ready and idle.")
    except Exception as e:
        print("STOP:", e, file=sys.stderr)
        sys.exit(1)
