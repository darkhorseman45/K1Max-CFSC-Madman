#!/usr/bin/env python3
"""Read-only check before stopping/replacing the display process."""
import json, sys
from urllib.request import urlopen
try:
    with urlopen("http://127.0.0.1:7125/printer/objects/query?webhooks&print_stats&idle_timeout&virtual_sdcard&box", timeout=5) as r:
        state=json.load(r)["result"]["status"]
    assert state["webhooks"]["state"]=="ready", "Klipper not ready"
    assert state["print_stats"]["state"] in ("standby","complete","cancelled"), "Printer is not idle"
    assert state["idle_timeout"]["state"].lower() in ("idle","ready"), "Motion or printing in progress"
    assert state["virtual_sdcard"]["is_active"] is False, "Virtual SD is active"
    assert isinstance(state["box"],dict), "No native box object"
    print("PASS: Moonraker connected; printer idle; native CFS box present.")
except Exception as exc:
    print("STOP: "+str(exc), file=sys.stderr)
    sys.exit(1)
