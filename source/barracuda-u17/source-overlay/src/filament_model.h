#pragma once
#include "cfs_model.h"
#include <cstdlib>
#include <string>

namespace filament {
enum class Action { Load, Unload, Extrude, Retract, Cooldown };
inline std::string slot_name(int addr,int slot) {
    if(addr<1||addr>4||slot<0||slot>3)return "";
    return "T"+std::to_string(addr)+std::string(1,'A'+slot);
}
inline bool valid_slot(const std::string& t) {
    return t.size()==3&&t[0]=='T'&&t[1]>='1'&&t[1]<='4'&&t[2]>='A'&&t[2]<='D';
}
inline int value(const cfsc::json& v,int fallback=-1) {
    if(v.is_number_integer())return v.get<int>();
    if(v.is_boolean())return v.get<bool>()?1:0;
    if(v.is_string()){
        auto s=v.get<std::string>();if(s.empty())return fallback;
        char* end=nullptr;long n=std::strtol(s.c_str(),&end,10);
        if(end!=s.c_str()&&!*end&&n>=-1&&n<=65535)return (int)n;
    }
    return fallback;
}
// Native box.filament and last_tnn can remain stale after a successful
// cycle. The physical CFS-C cutter and DXC switch are authoritative.
constexpr const char* DXC_OBJECT="filament_switch_sensor filament_sensor";
enum class PathState { Unknown, Clear, Loaded, Partial };
inline int sensor_bit(const cfsc::json& v) {
    int n=value(v);return n==0||n==1?n:-1;
}
inline int cutter_detected(const cfsc::json& state) {
    return sensor_bit(cfsc::field(cfsc::field(state,"box"),"cutter_filament_sensor"));
}
inline int dxc_detected(const cfsc::json& state) {
    return sensor_bit(cfsc::field(cfsc::field(state,DXC_OBJECT),"filament_detected"));
}
inline PathState path_state(const cfsc::json& state) {
    const int cutter=cutter_detected(state),dxc=dxc_detected(state);
    if(cutter<0||dxc<0)return PathState::Unknown;
    if(cutter==0&&dxc==0)return PathState::Clear;
    if(cutter==1&&dxc==1)return PathState::Loaded;
    return PathState::Partial;
}
inline const char* sensor_label(int value) {
    return value==1?"Detected":value==0?"Clear":"Unknown";
}
inline std::string sensor_text(const cfsc::json& state) {
    return std::string("Cutter: ")+sensor_label(cutter_detected(state))+
        " | DXC: "+sensor_label(dxc_detected(state));
}
inline bool available(const cfsc::json& box,int addr,int slot) {
    if(slot_name(addr,slot).empty())return false;
    auto u=cfsc::unit(box,addr);
    if(!cfsc::online(u))return false;
    int mask=value(cfsc::field(u,"material_sensor"));
    if(mask>=0&&mask<=15)return (mask&(1<<slot))!=0;
    const auto material=cfsc::slot(u,"material_id",slot);
    return !material.empty()&&material!="-1"&&material!="0";
}
inline std::string material_name(const cfsc::json& box,const std::string& tnn) {
    auto same=cfsc::field(box,"same_material");
    if(same.is_array())for(const auto& group:same)
        if(group.is_array()&&group.size()>=4&&group[2].is_array())
            for(const auto& v:group[2])
                if(cfsc::str(v)==tnn&&group[3].is_string())return group[3].get<std::string>();
    return "";
}
inline bool printer_idle(const cfsc::json& state) {
    if(cfsc::str(cfsc::field(cfsc::field(state,"webhooks"),"state"))!="ready")return false;
    const auto p=cfsc::str(cfsc::field(cfsc::field(state,"print_stats"),"state"));
    if(p!="standby"&&p!="complete"&&p!="cancelled")return false;
    const auto i=cfsc::upper(cfsc::str(cfsc::field(cfsc::field(state,"idle_timeout"),"state")));
    if(i!="IDLE"&&i!="READY")return false;
    auto sd=cfsc::field(cfsc::field(state,"virtual_sdcard"),"is_active");
    return sd.is_boolean()&&!sd.get<bool>();
}
inline std::string check(const cfsc::json& state,Action action,const std::string& slot) {
    if(!printer_idle(state))return "Printer must be idle; no motion while printing or paused.";
    const auto box=cfsc::field(state,"box");
    const bool native=action==Action::Load||action==Action::Unload;
    const int enabled=value(cfsc::field(box,"enable"));
    if(native&&(enabled!=1||!cfsc::idle(state)))return "CFS-C must be enabled, connected and idle.";
    if(!native&&action!=Action::Cooldown&&enabled==1&&!cfsc::idle(state))return "Wait for the CFS-C cycle to finish.";
    if(action==Action::Load){
        if(!valid_slot(slot))return "Select a filament slot.";
        if(path_state(state)==PathState::Unknown)return "Waiting for cutter and DXC sensor readings.";
        if(path_state(state)!=PathState::Clear)return "Unload the current filament before loading another.";
        if(!available(box,slot[1]-'0',slot[2]-'A'))return "Selected slot is empty or offline.";
    }
    return "";
}
inline std::string script(Action action,const std::string& slot,int temp,int length,int speed) {
    if(action==Action::Cooldown)return "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=0";
    if(temp<180||temp>260)return "";
    const std::string heat="M109 S"+std::to_string(temp)+"\n";
    if(action==Action::Load)return valid_slot(slot)?heat+"BOX_EXTRUDE_MATERIAL TNN="+slot:"";
    if(action==Action::Unload)return heat+"BOX_RETRUDE_MATERIAL";
    if(length<1||length>50||speed<1||speed>10)return "";
    const std::string distance=(action==Action::Retract?"-":"")+std::to_string(length);
    return heat+"SAVE_GCODE_STATE NAME=GUPPY_CFS_MANUAL_E\nM83\nG1 E"+distance+
        " F"+std::to_string(speed*60)+"\nM400\nRESTORE_GCODE_STATE NAME=GUPPY_CFS_MANUAL_E";
}
// A native action may finish even when the websocket omits its reply.
inline bool native_complete(Action action,const cfsc::json& state) {
    const auto box=cfsc::field(state,"box");
    if(value(cfsc::field(box,"enable"))!=1||!cfsc::cutter_ready(state))return false;
    if(action==Action::Load)return path_state(state)==PathState::Loaded;
    if(action==Action::Unload)return path_state(state)==PathState::Clear;
    return false;
}
inline std::string result_text(Action action,const cfsc::json& state,const std::string& slot) {
    const auto physical=path_state(state);
    const auto box=cfsc::field(state,"box");
    auto last=cfsc::str(cfsc::field(box,"last_tnn"));
    if(action==Action::Load&&physical==PathState::Loaded) {
        if(valid_slot(last)&&last!=slot)return "Both sensors detect filament; requested "+slot+", CFS reported "+last+".";
        return "Loaded "+slot+" - cutter and DXC sensors detect filament.";
    }
    if(action==Action::Unload&&physical==PathState::Clear)
        return "Unloaded - cutter and DXC sensors clear.";
    if(action==Action::Load||action==Action::Unload)
        return std::string(action==Action::Load?"Load":"Unload")+" not verified. "+sensor_text(state)+".";
    return "";
}
}
