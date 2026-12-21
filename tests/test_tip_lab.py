#!/usr/bin/env python3
"""Offline mock test; no network or printer access."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from cfsc_tip_lab import TipLab, FINGERPRINT, revision, validate, read_disk

PROFILE = [-4,6000,8,-30,1,200,3,0,-16,3600,2,0,-20,6000,0,0,
           -20,6000,0,0,-20,6000,0,0,-20,6000,0,0,-20,6000,0,0]
KEY = "Generic PLA-Silk"

class GCmd:
 def __init__(self,**data):self.data=data
 def get(self,key,default=None):return self.data.get(key,default)
 def respond_info(self,msg):pass
 def error(self,s):return RuntimeError(s)

def rejected(fn):
 try:fn()
 except (ValueError,RuntimeError):return
 raise AssertionError("Expected refusal")

class Mock:
 def __init__(self,base):
  self.running=False;self.idle=True;self.sensors=(0,0);self.five=0
  self.wheel=0.;self.mid="123";self.vendor="unknown";self.paused=False;self.job="test.gcode";self.commands=[];self.handlers={};self.target=0;self.temp=220;self.can_extrude=True
  self.printer=SimpleNamespace(add_object=lambda k,v:None,lookup_object=lambda n:SimpleNamespace(get_status=lambda t:self.status(n)))
  self.reactor=SimpleNamespace(monotonic=lambda:0)
  self.gcode=SimpleNamespace(register_command=lambda n,f,**kw:self.handlers.update({n:f}),
                             run_script_from_command=self.run)
  a=SimpleNamespace(get_filament_sensor_state=lambda a,p:self.five,
                    get_measuring_wheel=lambda a:self.wheel)
  data={"version":"1.0.0.2",KEY:copy.deepcopy(PROFILE),"Generic PLA":copy.deepcopy(PROFILE),"Other":[]}
  self.path=Path(base)/"config"/"form_tip.json";self.path.parent.mkdir()
  self.path.write_text(json.dumps(data))
  self.c=SimpleNamespace(form_tip_retrude_data=copy.deepcopy(data),base_dir=base,
                         _load_tip_data=lambda b:json.loads(self.path.read_text()),
                         box_action=a,box_state=SimpleNamespace(get_tn_value=lambda a,k,n:self.vendor if k=="vender" else self.mid),
                         material_data={"123":{"material_name":KEY,"nozzle_temp":220},"124":{"material_name":"Generic PLA","nozzle_temp":210}},
                         get_status=lambda t:self.native(),last_start_tnn="T1A",last_finish_tnn=None)
 def status(self,n):
  if n=="print_stats":return {"state":"paused" if self.paused else "standby","filename":self.job}
  if n=="pause_resume":return {"is_paused":self.paused}
  if n=="virtual_sdcard":return {"is_active":False,"file_position":100}
  return {"target":self.target,"temperature":self.temp,"can_extrude":self.can_extrude}
 def native(self):return {"enable":1,"state":"connect","cutter_state":"connect","is_preloading":False,"preloading_nums":{"1":0},"T1":{"state":"connect"}}
 def _check_idle(self,first=False):
  if not self.idle or self.paused:raise ValueError("Not idle")
  return self.native()
 def _physical(self):return self.sensors
 def _available(self,s):return ["T1A"]
 def run(self,s):
  self.commands.append(s)
  if s.startswith("M109 S"):self.target=float(s.split("S")[1]);self.temp=self.target
  elif s.startswith("M104 S"):self.target=float(s.split("S")[1])
  elif s.startswith("BOX_MODIFY_TN_DATA "):self.mid=s.split("DATA=")[1]
  elif s.startswith("BOX_EXTRUDE_MATERIAL"):
   self.sensors=(1,1);self.five=1;self.wheel+=1450;self.c.last_finish_tnn=s.split("TNN=")[1]
  elif s=="BOX_RETRUDE_MATERIAL":
   self.sensors=(0,0);self.five=0;self.wheel-=1490;self.c.last_finish_tnn=None

def new_tests():
 with TemporaryDirectory() as d:
  m=Mock(d); lab=TipLab(m,FINGERPRINT,str(Path(d)/"backups"))
  assert lab.get_status(0)["materials"]["Generic PLA"]=="124"
  before=m.path.read_bytes()
  set_type=GCmd(REV=revision(m.c.form_tip_retrude_data),PROFILE_HEX="Generic PLA".encode().hex(),SLOT="T1A")
  m.vendor="RFID-protected-vendor"
  rejected(lambda:lab.set_material(set_type));assert m.mid=="123" and not m.commands
  m.vendor="unknown";lab.set_material(set_type)
  assert m.mid=="124" and m.path.read_bytes()==before
  assert m.commands==["BOX_MODIFY_TN_DATA ADDR=1 NUM=A PART=material_id DATA=124","BOX_UPDATE_SAME_MATERIAL_LIST"]
  assert lab.get_status(0)["slots"]["T1A"]["profile"]=="Generic PLA"
  m.commands.clear();m.paused=True;m.sensors=(1,1);m.five=1;m.c.last_finish_tnn="T1A";m.target=215
  def op(a,slot="T1A",confirm="1"):return GCmd(ACTION=a,SLOT=slot,CONFIRM=confirm)
  assert lab.get_status(0)["paused_change"]["unload"]
  rejected(lambda:lab.paused_change(op("UNLOAD","T1B")))
  rejected(lambda:lab.paused_change(op("UNLOAD",confirm="0")))
  assert not m.commands
  lab.paused_change(op("UNLOAD"))
  assert m.sensors==(0,0) and m.target==215 and m.c.last_start_tnn=="T1A"
  assert lab.get_status(0)["paused_change"]["load"]
  m.mid="123";rejected(lambda:lab.paused_change(op("LOAD")));m.mid="124"
  lab.paused_change(op("LOAD"))
  assert m.sensors==(1,1) and m.target==215 and m.c.last_finish_tnn=="T1A" and m.paused
  assert all("RESUME" not in cmd for cmd in m.commands)
  assert lab.get_status(0)["paused_change"]["phase"]=="Loaded"
 print("PASS: native material IDs, RFID protection, exact readback, unchanged tip JSON; paused same-slot unload/load, mapping and previous heater target preserved, no auto resume")
 
def main():
 with TemporaryDirectory() as d:
  m=Mock(d); lab=TipLab(m,FINGERPRINT,str(Path(d)/"backups"))
  def cmd(**kw):
   return GCmd(REV=revision(m.c.form_tip_retrude_data),PROFILE_HEX=KEY.encode().hex(),**kw)
  before=m.path.read_bytes()
  vals=PROFILE.copy();vals[4]=2
  csv=",".join(map(str,vals))
  lab.apply(cmd(STEPS=csv))
  assert m.c.form_tip_retrude_data[KEY][4]==2 and m.path.read_bytes()==before
  assert lab.get_status(0)["dirty"] and not m.commands
  lab.undo(cmd());assert m.c.form_tip_retrude_data[KEY]==PROFILE
  lab.apply(cmd(STEPS=csv));lab.save(cmd())
  assert read_disk(str(m.path))[1][KEY][4]==2
  assert Path(lab.last_backup).read_bytes()==before
  assert not lab.get_status(0)["dirty"]
  m.path.write_bytes(before)
  rejected(lambda:lab.save(cmd()))
  assert lab.get_status(0)["external_change"]
  lab.reload(cmd());assert m.c.form_tip_retrude_data[KEY]==PROFILE
  stale=GCmd(REV="bad",PROFILE_HEX=KEY.encode().hex(),STEPS=csv)
  rejected(lambda:lab.apply(stale))
  rejected(lambda:lab.apply(cmd(STEPS="1,600,0,0")))
  rejected(lambda:lab.apply(cmd(STEPS="-4,6000,8,100")))
  rejected(lambda:lab.apply(cmd(STEPS="-4,6000,8")))
  rejected(lambda:lab.apply(cmd(STEPS="-4,6000,8,-30,1e999,600,0,0")))
  m.idle=False;rejected(lambda:lab.apply(cmd(STEPS=csv)));m.idle=True
  m.running=True;rejected(lambda:lab.apply(cmd(STEPS=csv)));m.running=False
  m.sensors=(0,1);rejected(lambda:lab.apply(cmd(STEPS=csv)));m.sensors=(0,0)
  m.five=1;rejected(lambda:lab.run_test(cmd(SLOT="T1A")));m.five=0
  rejected(lambda:lab.run_test(cmd(SLOT="T1C")))
  m.commands.clear()
  rejected(lambda:lab.run_test(cmd(SLOT="T1A",PURGE_MM="101")))
  assert not m.commands
  lab.run_test(cmd(SLOT="T1A"))
  assert m.commands==["M109 S220","BOX_EXTRUDE_MATERIAL TNN=T1A","M109 S220",
                     "SAVE_GCODE_STATE NAME=CFSC_TIP_LAB_PURGE","M83","M220 S100","M221 S100"]+[
                      "G1 E10 F120","M400"]*6+["RESTORE_GCODE_STATE NAME=CFSC_TIP_LAB_PURGE",
                      "BOX_RETRUDE_MATERIAL","M104 S0"]
  assert lab.test["purged_mm"]==60 and m.target==0
  # Save only the tested profile, not another unsaved material.
  lab.apply(cmd(STEPS=csv))
  rejected(lambda:lab.save_tested(cmd()))
  m.c.form_tip_retrude_data["Other"]=[-1,600,0,0]
  lab.run_test(cmd(SLOT="T1A",PURGE_MM="20"))
  m.target=220
  lab.save_tested(cmd())
  assert read_disk(str(m.path))[1][KEY][4]==2
  assert read_disk(str(m.path))[1]["Other"]==[] and m.target==0
  assert lab.get_status(0)["dirty"]
  lab.save(cmd())
  assert read_disk(str(m.path))[1]["Other"]==[-1,600,0,0]
  m.target=220
  lab.save(cmd())
  assert m.target==0
  m.target=220;m.idle=False
  rejected(lambda:lab.cool(cmd()));assert m.target==220
  m.idle=True;lab.cool(cmd());assert m.target==0
  assert lab.phase=="Complete" and not lab.running
  assert lab.test["load_mm"]==1450 and lab.test["unload_mm"]==1490
  assert m.sensors==(0,0)
  # Simulate a failed native load: stop and cool; never retry or force-feed.
  m.commands.clear()
  def broken(s):
   m.commands.append(s)
   if s=="M104 S0":m.target=0
   if s.startswith("BOX_EXTRUDE_MATERIAL"):raise RuntimeError("native feed failed")
  m.gcode.run_script_from_command=broken
  rejected(lambda:lab.run_test(cmd(SLOT="T1A")))
  assert m.commands==["M109 S220","BOX_EXTRUDE_MATERIAL TNN=T1A","M104 S0"]
  assert not lab.running and lab.phase=="Stopped"
  # Sensor loss during purge must stop without additional E or unload.
  for lost in ((1,0),(0,1)):
   m.sensors=(0,0);m.five=0;m.commands.clear()
   def loss(s):
    m.run(s)
    if s=="M400":m.sensors=lost
   m.gcode.run_script_from_command=loss
   rejected(lambda:lab.run_test(cmd(SLOT="T1A")))
   assert m.commands.count("G1 E10 F120")==1
   assert "BOX_RETRUDE_MATERIAL" not in m.commands and m.commands[-1]=="M104 S0"
   assert m.target==0 and lab.phase=="Stopped"
  # If the nozzle target refuses to clear, no completed/savable result.
  m.sensors=(0,0);m.five=0;m.commands.clear()
  def stuck(s):
   if s=="M104 S0":m.commands.append(s)
   else:m.run(s)
  m.gcode.run_script_from_command=stuck
  rejected(lambda:lab.run_test(cmd(SLOT="T1A",PURGE_MM="20")))
  assert m.target==220 and lab.phase=="Stopped" and not lab.running
  m.gcode.run_script_from_command=m.run;lab.cool(cmd());assert m.target==0
 print("PASS: live apply, exact backup, save, reload, undo, stale/invalid rejection,")
 print("print/calibration/sensor interlocks, native test success and failure stop.")
 print("No hardware operations performed.")

if __name__=="__main__":main();new_tests()
