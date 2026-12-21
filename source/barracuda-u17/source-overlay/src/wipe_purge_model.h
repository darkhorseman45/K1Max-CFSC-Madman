#pragma once
#include "zoffset_model.h"
#include <array>
#include <algorithm>
namespace wp {
using json=nlohmann::json;
using cfsc::field;
using Values=std::array<double,10>;
enum class Kind { Wipe, Purge };
enum class Action { Save, Preview, Test };
inline int count(Kind k){return k==Kind::Wipe?7:10;}
inline const char* key(Kind k){return k==Kind::Wipe?"kmax_start_wipe":"kmax_start_purge";}
inline Values draft(Kind k){
 auto na=zcal::number(json());
 if(k==Kind::Wipe)return {na,na,na,na,3,30,10,na,na,na};
 return {na,na,na,.28,4,.4,60,10,.6,2};
}
inline bool valid(Kind k,const Values& v){
 for(int i=0;i<count(k);i++)if(!std::isfinite(v[i]))return false;
 auto in=zcal::in;
 if(k==Kind::Wipe)
 return in(v[0],-9,306.5)&&in(v[1],-9,306.5)&&in(v[1]-v[0],1,150)&&in(v[2],-2,306)&&in(v[3],.05,30)&&
 in(v[4],1,20)&&v[4]==std::floor(v[4])&&in(v[5],1,200)&&in(v[6],v[3]+2,60)&&
 (2*v[4]-1)*(v[1]-v[0])/v[5]<=300;
 return in(v[0],-9,306.5)&&in(v[1],-9,306.5)&&in(std::fabs(v[1]-v[0]),5,300)&&in(v[2],-2,306)&&in(v[2]+(v[4]-1)*v[5],-2,306)&&
 in(v[3],.05,5)&&in(v[4],1,10)&&v[4]==std::floor(v[4])&&in(v[5],-3,3)&&(v[4]==1||std::fabs(v[5])>=.1)&&in(v[6],1,200)&&
 in(v[7],1,60)&&in(v[8],0,2)&&in(v[9],v[3]+1,60)&&v[4]*std::fabs(v[1]-v[0])/v[7]<=300;
}
inline bool same(Kind k,const Values& a,const Values& b){
 for(int i=0;i<count(k);i++)if(!zcal::same(a[i],b[i]))return false;
 return true;
}
struct Status {
 bool available=false,idle=false,homed=false,hot=false;
 double live=zcal::number(json()),saved_z=zcal::number(json());
 bool bounds=false;
 std::array<double,3> lo{},hi{},origin{};
 Values wipe=draft(Kind::Wipe),purge=draft(Kind::Purge);
 bool has_wipe=false,has_purge=false;
};
inline json objects(){
 auto j=zcal::objects();j["gcode_macro _KMAX_WP_STATE"]=nullptr;j["extruder"]=nullptr;
 j["cfs_calibration"]=nullptr;j["cfs_tip_lab"]=nullptr;return j;
}
inline bool unpack(Kind k,const json& a,Values& v){
 if(!a.is_array()||a.size()!=count(k))return false;
 Values t=draft(k);for(int i=0;i<count(k);i++)t[i]=zcal::number(a[i]);
 if(!valid(k,t))return false;
 v=t;return true;
}
inline Status read(const json& j){
 Status s;auto z=zcal::read(j);auto q=field(field(j,"result"),"status");
 auto marker=field(q,"gcode_macro _KMAX_WP_STATE"),sv=field(field(q,"save_variables"),"variables");
 s.available=z.available&&field(marker,"version")==1&&sv.is_object();
 if(!s.available)return s;
 s.idle=z.idle&&!z.active;
 for(auto name:{"cfs_calibration","cfs_tip_lab"}){auto p=field(q,name);if(p.is_object()&&field(p,"running")!=false)s.idle=false;}
 s.homed=z.homed;s.hot=field(field(q,"extruder"),"can_extrude")==true;s.live=z.live;s.saved_z=z.saved;
 auto th=field(q,"toolhead"),gm=field(q,"gcode_move");
 auto lo=field(th,"axis_minimum"),hi=field(th,"axis_maximum"),p=field(gm,"position"),g=field(gm,"gcode_position");
 s.bounds=true;
 for(auto v:{lo,hi,p,g})if(!v.is_array()||v.size()<3)s.bounds=false;
 if(s.bounds)for(int i=0;i<3;i++){
  s.lo[i]=zcal::number(lo[i]);s.hi[i]=zcal::number(hi[i]);s.origin[i]=zcal::number(p[i])-zcal::number(g[i]);
  if(!std::isfinite(s.lo[i])||!std::isfinite(s.hi[i])||!std::isfinite(s.origin[i]))s.bounds=false;
 }
 s.has_wipe=unpack(Kind::Wipe,field(sv,key(Kind::Wipe)),s.wipe);
 s.has_purge=unpack(Kind::Purge,field(sv,key(Kind::Purge)),s.purge);
 return s;
}
inline bool within(Kind k,const Status& s,const Values& v){
 if(!s.bounds)return false;
 auto at=[&](int i,double x){return zcal::in(x+s.origin[i],s.lo[i],s.hi[i]);};
 return at(0,v[0])&&at(0,v[1])&&at(1,v[2])&&at(2,v[3])&&
 (k==Kind::Wipe?at(2,v[6]):at(1,v[2]+(v[4]-1)*v[5])&&at(2,v[9]));
}
inline bool allowed(Kind k,Action a,const Status& s,const Values& v){
 return s.available&&s.idle&&valid(k,v)&&within(k,s,v)&&
 (a==Action::Save||(s.homed&&(a!=Action::Test||k==Kind::Wipe||s.hot)&&
 (!std::isfinite(s.saved_z)||zcal::same(s.saved_z,s.live))));
}
inline std::string script(Kind k,Action a,const Status& s,const Values& v){
 if(!allowed(k,a,s,v))return "";
 static const char* wipe[]={"XL","XR","Y","Z","N","SPEED","CLEAR"};
 static const char* purge[]={"X0","X1","Y","Z","N","STEP","E","SPEED","RETRACT","LIFT"};
 std::string out=k==Kind::Wipe?"KMAX_WIPE_":"KMAX_PURGE_";
 out+=a==Action::Save?"SAVE":"TEST";
 out+=" CONFIRM=1";
 if(a!=Action::Save)out+=a==Action::Preview?" PREVIEW=1":" PREVIEW=0";
 for(int i=0;i<count(k);i++){
  out+=" ";out+=(k==Kind::Wipe?wipe[i]:purge[i]);out+="=";
  out+=i==4?std::to_string(static_cast<int>(v[i])):zcal::plain(v[i]);
 }
 return out;
}
}
