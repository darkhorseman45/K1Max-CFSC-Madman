#pragma once
#include "wipe_purge_model.h"
namespace wg {
using wp::json;
constexpr double clearance=35.;
struct Status {
 wp::Status profile;
 std::array<double,3> pos{};
 bool cold=false,valid=false,initial_idle=false;
};
inline json objects(){
 auto j=wp::objects();j["heater_bed"]=nullptr;return j;
}
inline Status read(json j,bool owned_motion){
 Status s;
 auto& q=j["result"]["status"];
 if(!q.is_object())return s;
 auto idle=cfsc::upper(cfsc::str(cfsc::field(cfsc::field(q,"idle_timeout"),"state")));
 s.initial_idle=idle=="IDLE"||idle=="READY";
 // Klipper can report Printing during an interactive jog, even with SD and
 // print_stats idle. Only accept that state after this guide initiated homing.
 if(owned_motion&&idle=="PRINTING")q["idle_timeout"]["state"]="Ready";
 s.profile=wp::read(j);
 auto p=cfsc::field(cfsc::field(q,"gcode_move"),"gcode_position");
 if(!p.is_array()||p.size()<3||!s.profile.bounds)return s;
 for(int i=0;i<3;i++){s.pos[i]=zcal::number(p[i]);if(!std::isfinite(s.pos[i]))return s;}
 auto cool=[&](const char* k){
   auto h=cfsc::field(q,k);
   return zcal::in(zcal::number(cfsc::field(h,"temperature")),0,50)&&
     zcal::number(cfsc::field(h,"target"))==0;
 };
 s.cold=cool("extruder")&&cool("heater_bed");
 s.valid=s.profile.available&&s.profile.idle;
 return s;
}
inline bool at(const Status& s,int i,double v){
 return s.profile.bounds&&zcal::in(v+s.profile.origin[i],s.profile.lo[i],s.profile.hi[i]);
}
inline bool matching_frame(const Status& a,const Status& b){
 if(!a.profile.homed||!b.profile.homed)return false;
 for(int i=0;i<3;i++)if(!zcal::same(a.profile.origin[i],b.profile.origin[i]))return false;
 return true;
}
inline bool matching_pos(const Status& a,const Status& b){
 if(!matching_frame(a,b))return false;
 for(int i=0;i<3;i++)if(!zcal::same(a.pos[i],b.pos[i]))return false;
 return true;
}
inline bool calibrated(const Status& s){
 return !std::isfinite(s.profile.saved_z)||zcal::same(s.profile.live,s.profile.saved_z);
}
inline std::string move(int axis,double target){
 static const char names[]="XYZ";
 return std::string("_KMAX_IDLE\nSAVE_GCODE_STATE NAME=KMAX_WIPE_GUIDE\nG90\nM220 S100\nG1 ")+names[axis]+zcal::plain(target)+
       (axis==2?" F120":" F1200")+"\nM400\nRESTORE_GCODE_STATE NAME=KMAX_WIPE_GUIDE MOVE=0\nM400";
}
inline std::string jog(const Status& s,bool right,double left,int axis,double distance){
 if(!s.valid||!s.cold||!s.profile.homed||!calibrated(s)||axis<0||axis>2||!std::isfinite(distance)||distance==0)return "";
 double target=std::round((s.pos[axis]+distance)*1000)/1000;
 if(!at(s,axis,target))return "";
 if(axis==2){
   if(right||std::fabs(distance)>1.0001||!zcal::in(target,.05,60))return "";
 }else if(right){
   if(axis!=0||std::fabs(distance)>10.0001||!zcal::in(target,left,left+150))return "";
 }else{
   // Align above pad before lowering to contact.
   if(s.pos[2]<clearance-.001||std::fabs(distance)>10.0001)return "";
 }
 return move(axis,target);
}
inline bool left_ok(const Status& s){
 return s.valid&&s.cold&&s.profile.homed&&calibrated(s)&&
   zcal::in(s.pos[0],-9,306.5)&&zcal::in(s.pos[1],-2,306)&&zcal::in(s.pos[2],.05,30)&&at(s,2,clearance);
}
inline bool right_ok(const Status& s,const Status& left){
 return left_ok(s)&&matching_frame(s,left)&&zcal::same(s.pos[1],left.pos[1])&&
   zcal::same(s.pos[2],left.pos[2])&&zcal::in(s.pos[0]-left.pos[0],1,150);
}
inline wp::Values values(const Status& left,const Status& right,int n,double speed){
 auto v=wp::draft(wp::Kind::Wipe);
 v[0]=left.pos[0];v[1]=right.pos[0];v[2]=left.pos[1];v[3]=left.pos[2];v[4]=n;v[5]=speed;v[6]=clearance;
 for(int i=0;i<7;i++)v[i]=std::round(v[i]*1000)/1000;
 return v;
}
}
