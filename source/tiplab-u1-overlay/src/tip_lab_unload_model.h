#pragma once
#include "filament_model.h"

namespace tip_unload {
constexpr const char* COMMAND="BOX_RETRUDE_MATERIAL";
inline cfsc::json objects(){
 return {{"cfs_tip_lab",nullptr},{"cfs_calibration",nullptr},
 {"webhooks",nullptr},{"print_stats",nullptr},{"idle_timeout",nullptr},
 {"virtual_sdcard",nullptr},{"box",nullptr},{filament::DXC_OBJECT,nullptr}};
}
inline cfsc::json state(const cfsc::json& reply){
 return cfsc::field(cfsc::field(reply,"result"),"status");
}
inline std::string check(const cfsc::json& s){
 auto tip=cfsc::field(s,"cfs_tip_lab");
 if(cfsc::field(tip,"available")!=true||cfsc::field(tip,"can_edit")!=true||
    cfsc::field(tip,"running")!=false||
    cfsc::field(cfsc::field(s,"cfs_calibration"),"running")!=false)
  return "Tip Lab/CFS-C not idle; unload not sent.";
 if(!filament::printer_idle(s)||!cfsc::cutter_ready(s)||
    filament::value(cfsc::field(cfsc::field(s,"box"),"enable"))!=1)
  return "Printer and CFS-C must be connected and idle.";
 if(filament::path_state(s)==filament::PathState::Unknown)
  return "Cutter/DXC readings unavailable; unload not sent.";
 // Permit partial and clear head/cutter states: filament may still occupy
 // the upstream tube. Native code resolves the actual slot.
 return "";
}
inline std::string result(const cfsc::json& s,bool ack){
 if(!ack)return "Native unload reported an error. "+filament::sensor_text(s)+". Check console.";
 if(filament::native_complete(filament::Action::Unload,s))
  return "Cutter and DXC clear. Check filament returned to spool.";
 return "Unload not verified. "+filament::sensor_text(s)+". Check console.";
}
}
