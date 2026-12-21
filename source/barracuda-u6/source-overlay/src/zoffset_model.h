#pragma once
// Readback + command model for the existing guarded KMAX macro pack.
// Pure helpers, no printer movement or file writes.
#include "cfs_model.h"
#include <cmath>
#include <cstdio>
#include <limits>
#include <string>
namespace zcal {
using cfsc::field;
using cfsc::str;
using json = nlohmann::json;
inline double number(const json& v) {
 return v.is_number() ? v.get<double>() : std::numeric_limits<double>::quiet_NaN();
}
inline double z(const json& v) {return v.is_array()&&v.size()>=3?number(v[2]):number(json());}
inline bool in(double v,double lo,double hi){return std::isfinite(v)&&v>=lo&&v<=hi;}
inline bool same(double a,double b){return std::isfinite(a)&&std::isfinite(b)&&std::fabs(a-b)<0.00051;}
inline std::string mm(double v){
 if(!std::isfinite(v))return "--";
 char b[48]; std::snprintf(b,sizeof b,"%+.3f",v);return b;
}
inline std::string plain(double v){char b[48];std::snprintf(b,sizeof b,"%.3f",v);return b;}
struct Status{
 bool available=false,idle=false,unloaded=false,active=false,homed=false,position_ok=false;
 double live=number(json()), saved=number(json()), target=number(json()), paper=number(json()), tool_z=number(json());
 double candidate()const{return active?target-paper:number(json());}
};
inline json objects(){
 return {{"webhooks",nullptr},{"print_stats",nullptr},{"idle_timeout",nullptr},{"virtual_sdcard",nullptr},
 {"pause_resume",nullptr},{"box",nullptr},{"filament_switch_sensor filament_sensor",nullptr},
 {"gcode_move",nullptr},{"toolhead",nullptr},{"gcode_macro _KMAX_Z_STATE",nullptr},{"save_variables",nullptr}};
}
inline Status read(const json& reply){
 Status r;
 auto s=field(field(reply,"result"),"status");
 auto q=field(s,"gcode_macro _KMAX_Z_STATE"), sv=field(field(s,"save_variables"),"variables");
 auto active=field(q,"active");
 r.available=q.is_object()&&sv.is_object()&&(active==0||active==1||active==false||active==true);
 if(!r.available)return r;
 r.active=(active==1||active==true);
 auto gm=field(s,"gcode_move"),th=field(s,"toolhead");
 r.live=z(field(gm,"homing_origin"));r.saved=number(field(sv,"k1_paper_offset"));
 r.paper=number(field(q,"paper"));r.target=number(field(q,"target"));r.tool_z=z(field(th,"position"));
 r.homed=field(th,"homed_axes")=="xyz";
 auto pos=field(gm,"gcode_position");
 r.position_ok=r.homed&&pos.is_array()&&pos.size()>=3&&
   std::fabs(number(pos[0])-150)<=.15&&std::fabs(number(pos[1])-150)<=.15&&
   std::fabs(number(pos[2])-r.target)<=.015&&std::fabs(r.live)<=.0001;
 auto b=field(s,"box");
 auto print=str(field(field(s,"print_stats"),"state"));
 auto idle=cfsc::upper(str(field(field(s,"idle_timeout"),"state")));
 auto connected=[](const json& v){ auto x=cfsc::upper(str(v));return x=="CONNECT"||x=="IDLE"||x=="READY"; };
 r.idle=field(field(s,"webhooks"),"state")=="ready"&&
   (print=="standby"||print=="complete"||print=="cancelled")&&
   (idle=="IDLE"||idle=="READY")&&field(field(s,"virtual_sdcard"),"is_active")==false&&
   field(field(s,"pause_resume"),"is_paused")==false&&b.is_object()&&
   field(b,"enable")==1&&connected(field(b,"state"))&&connected(field(b,"cutter_state"))&&
   cfsc::zero(field(b,"is_preloading"))&&field(b,"preloading_nums").is_object();
 if(r.idle){
  auto counts=field(b,"preloading_nums");
  for(auto it=counts.begin();it!=counts.end();++it)if(!cfsc::zero(it.value()))r.idle=false;
  for(int n=1;n<=4;++n){auto unit=field(b,"T"+std::to_string(n));if(cfsc::online(unit)&&!connected(field(unit,"state")))r.idle=false;}
 }
 r.unloaded=cfsc::zero(field(b,"cutter_filament_sensor"))&&
     field(field(s,"filament_switch_sensor filament_sensor"),"filament_detected")==false;
 return r;
}
enum class Action {Start,Up,Down,Accept,Abort,SaveLive,Apply,Cool};
struct Args{double paper=.1,step=.005,live=number(json()),candidate=number(json()),saved=number(json());int bed=58,nozzle=140;bool mesh=true;};
inline bool valid_offset(double x){return in(x,-.25,.25);}
inline bool allowed(Action a,const Status& s,const Args& p){
 if(!s.available||!s.idle)return false;
 switch(a){
 case Action::Start:return !s.active&&s.unloaded&&in(p.paper,.05,.3)&&p.bed>=0&&p.bed<=110&&p.nozzle>=130&&p.nozzle<=150;
 case Action::Up:case Action::Down:{
  bool step=same(p.step,.005)||same(p.step,.010)||same(p.step,.025)||same(p.step,.050);
  double t=s.target+(a==Action::Up?-p.step:p.step);
  return s.active&&s.position_ok&&s.unloaded&&step&&in(t,.019999,1.000001);
 }
 case Action::Accept:return s.active&&s.position_ok&&s.unloaded&&valid_offset(s.candidate())&&same(s.candidate(),p.candidate);
 case Action::Abort:return s.active;
 case Action::SaveLive:return !s.active&&valid_offset(s.live)&&same(s.live,p.live);
 case Action::Apply:return !s.active&&valid_offset(s.saved)&&same(s.saved,p.saved)&&s.homed&&in(s.tool_z,2,279);
 case Action::Cool:return !s.active;
 }
 return false;
}
inline std::string script(Action a,const Status& s,const Args& p){
 if(!allowed(a,s,p))return "";
 switch(a){
 case Action::Start:return "KMAX_Z_PAPER_START CONFIRM=1 PAPER="+plain(p.paper)+" BED="+std::to_string(p.bed)+" NOZZLE="+std::to_string(p.nozzle)+" MESH="+(p.mesh?"1":"0");
 case Action::Up:case Action::Down:{
  int v=std::lround(p.step*1000);char b[4];std::snprintf(b,sizeof b,"%03d",v);
  return std::string("KMAX_Z_BED_")+(a==Action::Up?"UP_":"DOWN_")+b;
 }
 case Action::Accept:return "KMAX_Z_PAPER_ACCEPT CONFIRM=1";
 case Action::Abort:return "KMAX_Z_PAPER_ABORT";
 case Action::SaveLive:return "KMAX_Z_OFFSET_SET CONFIRM=1 VALUE="+mm(s.live);
 case Action::Apply:return "KMAX_Z_OFFSET_APPLY";
 case Action::Cool:return "KMAX_HEAT_COOLDOWN";
 }
 return "";
}
inline bool verified(Action a,const Status& before,const Status& after,const Args& p){
 if(!after.available)return false;
 switch(a){
 case Action::Start:return after.active&&after.position_ok&&same(after.paper,p.paper)&&same(after.target,p.paper+.20);
 case Action::Up:return after.active&&after.position_ok&&same(after.target,before.target-p.step);
 case Action::Down:return after.active&&after.position_ok&&same(after.target,before.target+p.step);
 case Action::Accept:return !after.active&&same(after.saved,p.candidate);
 case Action::Abort:return !after.active;
 case Action::SaveLive:return same(after.saved,p.live);
 case Action::Apply:return same(after.live,p.saved);
 case Action::Cool:return true;
 }
 return false;
}
}
