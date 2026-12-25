#include "wipe_guide_model.h"
#include <cassert>
#include <iostream>
using wg::json;
static json fixture(){
 json box={{"enable",1},{"state","connect"},{"cutter_state","connect"},
   {"is_preloading",false},{"preloading_nums",{{"1",0},{"2",0},{"3",0},{"4",0}}},
   {"T1",{{"state","connect"}}},{"cutter_filament_sensor",0}};
 json s={
 {"webhooks",{{"state","ready"}}},{"print_stats",{{"state","standby"}}},
 {"idle_timeout",{{"state","Ready"}}},{"virtual_sdcard",{{"is_active",false}}},{"pause_resume",{{"is_paused",false}}},
 {"box",box},{"filament_switch_sensor filament_sensor",{{"filament_detected",false}}},
 {"gcode_move",{{"position",{20,30,35.15,0}},{"gcode_position",{20,30,35,0}},{"homing_origin",{0,0,.15,0}}}},
 {"toolhead",{{"homed_axes","xyz"},{"axis_minimum",{-9,-2,0}},{"axis_maximum",{306.5,306,300}},{"position",{20,30,35.15,0}}}},
 {"gcode_macro _KMAX_Z_STATE",{{"active",0}}},{"gcode_macro _KMAX_WP_STATE",{{"version",1}}},
 {"save_variables",{{"variables",{{"k1_paper_offset",.15},{"kmax_start_purge",{15,100,5,.28,4,.4,60,10,.6,2}}}}}},
 {"cfs_calibration",{{"running",false}}},{"cfs_tip_lab",{{"running",false}}},
 {"extruder",{{"temperature",25},{"target",0},{"can_extrude",false}}},
 {"heater_bed",{{"temperature",25},{"target",0}}}};
 return {{"result",{{"status",s}}}};
}
static void position(json& j,double x,double y,double z){
 auto& g=j["result"]["status"]["gcode_move"];
 g["position"]={x,y,z+.15,0};g["gcode_position"]={x,y,z,0};
}
int main(){
 auto j=fixture();auto s=wg::read(j,false);
 assert(s.valid&&s.cold&&s.profile.homed&&wg::calibrated(s));
 assert(wg::jog(s,false,0,0,10).find("G1 X30.000 F1200")!=std::string::npos);
 assert(wg::jog(s,false,0,2,-1).find("G1 Z34.000 F120")!=std::string::npos);
 assert(wg::jog(s,false,0,2,-10).empty());
 position(j,20,30,3);auto left=wg::read(j,true);
 assert(wg::left_ok(left));assert(wg::jog(left,false,0,0,1).empty());
 assert(wg::jog(left,true,20,1,1).empty());assert(wg::jog(left,true,20,0,-1).empty());
 assert(!wg::jog(left,true,20,0,10).empty());
 position(j,60,30,3);auto right=wg::read(j,true);assert(wg::right_ok(right,left));
 auto v=wg::values(left,right,5,30);
 assert(wp::valid(wp::Kind::Wipe,v)&&wp::within(wp::Kind::Wipe,right.profile,v));
 auto cmd=wp::script(wp::Kind::Wipe,wp::Action::Save,right.profile,v);
 assert(cmd=="KMAX_WIPE_SAVE CONFIRM=1 XL=20.000 XR=60.000 Y=30.000 Z=3.000 N=5 SPEED=30.000 CLEAR=35.000");
 assert(right.profile.has_purge);assert(!right.profile.has_wipe);
 position(j,60,31,3);assert(!wg::right_ok(wg::read(j,true),left));
 position(j,60,30,4);assert(!wg::right_ok(wg::read(j,true),left));
 position(j,180,30,3);assert(!wg::right_ok(wg::read(j,true),left));
 position(j,60,30,3);auto& q=j["result"]["status"];
 q["idle_timeout"]["state"]="Printing";assert(!wg::read(j,false).valid&&wg::read(j,true).valid);
 q["print_stats"]["state"]="printing";assert(!wg::read(j,true).valid);
 q["print_stats"]["state"]="standby";q["pause_resume"]["is_paused"]=true;assert(!wg::read(j,true).valid);
 q["pause_resume"]["is_paused"]=false;q["box"]["is_preloading"]=true;assert(!wg::read(j,true).valid);
 q["box"]["is_preloading"]=false;q["cfs_tip_lab"]["running"]=true;assert(!wg::read(j,true).valid);
 q["cfs_tip_lab"]["running"]=false;q["extruder"]["target"]=220;assert(!wg::read(j,true).cold);
 q["extruder"]["target"]=0;q["toolhead"]["homed_axes"]="xy";assert(wg::jog(wg::read(j,true),true,20,0,1).empty());
 q["toolhead"]["homed_axes"]="xyz";q["gcode_move"]["homing_origin"]={0,0,.05,0};assert(!wg::calibrated(wg::read(j,true)));
 std::cout<<"PASS: guided coordinate capture, bounds, motion gating, same Y/Z, existing wipe-profile save, no purge change\n";
}
