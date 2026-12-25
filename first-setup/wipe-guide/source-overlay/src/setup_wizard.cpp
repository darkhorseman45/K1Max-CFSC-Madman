#include "setup_wizard.h"
#include "setup_return_model.h"
#include "touch_alignment.h"
#include "state.h"
#include "cfs_model.h"
#include "websocket_client.h"
#include "lvgl/lvgl.h"
#include <fstream>
#include <map>
#include <cstdio>
#include <ctime>
#include <unistd.h>
#include <sys/wait.h>
#include <fcntl.h>
#include <spawn.h>
extern char **environ;

namespace setup_wizard {
namespace {
using cfsc::json;
const std::string dir="/usr/data/GuppyScreen-CFS-C-FB1-Boot/";
const std::string marker=dir+"setup-wizard-state.json";
const std::string status=dir+"setup-wizard-status.json";
KWebSocketClient* socket=nullptr;
lv_obj_t *panel=nullptr,*info=nullptr,*zones=nullptr;
json record;
pid_t child=-1;
bool offered=false;
ReturnRoute back_route;
lv_timer_t* wizard_timer=nullptr;
unsigned idle_ticks=0;
bool touch_active=false,touch_return_pending=false,touch_verified=false;
std::map<std::string,std::function<void(const std::string&)>> tools;
const char* titles[]={"Welcome","Network & time","Extruder","CFS-C detection","Spools & colors","Filament path","Homing","Bed level","Input shaping","Z offset","Wipe & Purge","System check","Finish"};
constexpr int count=13;
const char* zone_names="Keep current zone\nUS Eastern\nUS Central\nUS Mountain\nUS Pacific\nUS Alaska\nHawaii\nUTC\nUK\nCentral Europe\nIndia\nJapan\nAustralia Eastern";
const char* zone_ids[]={"","America/New_York","America/Chicago","America/Denver","America/Los_Angeles","America/Anchorage","Pacific/Honolulu","UTC","Europe/London","Europe/Berlin","Asia/Kolkata","Asia/Tokyo","Australia/Sydney"};
json read(const std::string& p) {try{std::ifstream f(p);json j;f>>j;return j.is_object()?j:json::object();}catch(...){return json::object();}}
bool valid(const json& j){return j.is_object()&&(j.value("schema",0)==1||j.value("schema",0)==2)&&j.contains("step")&&j["step"].is_number_integer()&&j["step"].get<int>()>=0&&j["step"].get<int>()<(j.value("schema",0)==1?12:count)&&j.contains("complete")&&j["complete"].is_boolean()&&j.contains("steps")&&j["steps"].is_object();}
void migrate(json& j){
 if(j.value("schema",0)!=1)return;
 auto& steps=j["steps"];
 if(steps.contains("11")){steps["12"]=steps["11"];steps.erase("11");}
 if(steps.contains("10")){steps["11"]=steps["10"];steps.erase("10");}
 if(j["complete"]==true)j["step"]=12;
 else if(j["step"].get<int>()>=10)j["step"]=10;
 j["schema"]=2;
}
bool save(){
  auto tmp=marker+".screen-tmp"; auto data=record.dump(2)+"\n";
  int fd=::open(tmp.c_str(),O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600); if(fd<0)return false;
  size_t n=0; while(n<data.size()){auto w=::write(fd,data.data()+n,data.size()-n);if(w<=0)break;n+=static_cast<size_t>(w);}
  bool ok=n==data.size()&&fsync(fd)==0; close(fd);
  if(!ok||rename(tmp.c_str(),marker.c_str())!=0){unlink(tmp.c_str());return false;}
  fd=::open(dir.c_str(),O_RDONLY|O_DIRECTORY);if(fd>=0){fsync(fd);close(fd);}return true;
}
bool printer_idle(){
  if(!socket||!socket->isConnected())return false;
  auto s=State::get_instance()->snapshot();
  auto p=cfsc::str(cfsc::field(cfsc::field(s,"print_stats"),"state"));
  auto i=cfsc::upper(cfsc::str(cfsc::field(cfsc::field(s,"idle_timeout"),"state")));
  return cfsc::str(cfsc::field(cfsc::field(s,"webhooks"),"state"))=="ready" &&
   (p=="standby"||p=="complete"||p=="cancelled")&&(i=="IDLE"||i=="READY")&&cfsc::field(cfsc::field(s,"virtual_sdcard"),"is_active")==false;
}
void worker(const char* action,const std::string& arg=""){
 if(child>0&&waitpid(child,nullptr,WNOHANG)==0)return;
 const std::string script=dir+"setup-wizard.py";
 char* argv[]={const_cast<char*>("python3"),const_cast<char*>("-B"),const_cast<char*>(script.c_str()),const_cast<char*>(action),const_cast<char*>(arg.c_str()),nullptr};
 if(posix_spawn(&child,"/usr/bin/python3",nullptr,nullptr,argv,environ)!=0)child=-1;
}
void hide(){if(panel){lv_obj_del(panel);panel=nullptr;info=nullptr;zones=nullptr;}}
void render();
bool needs_touch(){
    auto it=record.find("touch_calibration");
    return record["complete"]==false&&
        (it==record.end()||(*it!="verified"&&*it!="skipped"));
}
void touch_closed(bool verified){
    touch_active=false;touch_return_pending=true;touch_verified=verified;
    if(wizard_timer)lv_timer_ready(wizard_timer);
}
bool start_touch(){
    if(!needs_touch()||!printer_idle()||touch_active)return false;
    if(!guppy_alignment_supported())return false;
    if(!guppy_alignment_begin_setup(touch_closed))return false;
    touch_active=true;hide();return true;
}
void offer(){if(!start_touch())render();}
void msg(const std::string& s){if(info)lv_label_set_text(info,s.c_str());}
void finish_touch(const char* outcome){
    auto prev=record;record["touch_calibration"]=outcome;
    if(!save()){record=prev;render();msg("Could not save touchscreen setup progress. Try again.");return;}
    render();
}
void next(const char* outcome){
 if(!printer_idle()){msg("Printer is busy or disconnected. Wait for idle.");return;}
 auto prev=record;
 int x=record["step"].get<int>();
 record["steps"][std::to_string(x)]=outcome;
 if(x==count-1)record["complete"]=true;else record["step"]=x+1;
 if(!save()){record=prev;msg("Could not save setup progress. Try again.");return;}
 if(x==count-1)hide();else render();
}
void jump(const std::string& name){
 if(!printer_idle()){msg("Printer is busy or disconnected.");return;}
 auto t=tools.find(name);if(t==tools.end()){msg("Tool is not available yet.");return;}
 if(!save()){msg("Unable to save setup progress.");return;}
 auto e=record.value("extruder",std::string(""));back_route.begin(name);hide();t->second(e);
}
lv_obj_t* label(const std::string& text,int x,int y,int w,const lv_font_t* font){
 auto* o=lv_label_create(panel);lv_obj_set_pos(o,x,y);lv_obj_set_width(o,w);lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);
 lv_obj_set_style_text_font(o,font,0);lv_obj_set_style_text_color(o,lv_color_hex(0xE5F9FC),0);lv_label_set_text(o,text.c_str());return o;
}
enum Act {NEXT=1,SKIP,BACK,LATER,DXC,STOCK,SYNC,CHECK,WIFI,SPOOLS,COLORS,PATH,HOME,MESH,SHAPE,ZOFF,RESET,TOUCH,TOUCH_SKIP,WIPE};
void click(lv_event_t* e){
 auto a=static_cast<Act>(reinterpret_cast<intptr_t>(lv_event_get_user_data(e)));
 switch(a){
 case TOUCH: if(!start_touch())msg("Touchscreen calibration unavailable or printer busy. Retry when idle.");break;
 case TOUCH_SKIP: if(printer_idle())finish_touch("skipped");else msg("Wait until the printer is idle.");break;
 case NEXT: next(record["step"]==10?"saved":"acknowledged");break;
 case SKIP: next("skipped");break;
 case BACK: if(record["step"].get<int>()>0){auto old=record;record["step"]=record["step"].get<int>()-1;if(save())render();else{record=old;msg("Could not save progress.");}}break;
 case LATER: hide();break;
 case DXC: case STOCK: {auto old=record;record["extruder"]=a==DXC?"DXC":"CREALITY";if(!save()){record=old;msg("Could not save extruder choice.");}else next("selected");break;}
 case SYNC: {auto i=zones?lv_dropdown_get_selected(zones):0;auto z=std::string(zone_ids[i]);record["timezone"]=z;if(save()){worker("sync",z);msg("Time synchronization requested. Wait for result.");}else msg("Could not save time zone.");break;}
 case CHECK:worker("check");msg("Checking local services...");break;
 case WIFI:jump("wifi");break;case SPOOLS:jump("spools");break;case COLORS:jump("colors");break;case PATH:if(record.value("extruder",std::string("")).empty())msg("Go back and select your physical extruder first.");else jump("path");break;
 case WIPE:jump("wipe-guide");break;
 case HOME:jump("home");break;case MESH:jump("mesh");break;case SHAPE:jump("shape");break;case ZOFF:jump("zoffset");break;
 case RESET:{auto old=record;record={{"schema",2},{"step",0},{"complete",false},{"steps",json::object()},{"touch_calibration","pending"}};if(save())offer();else{record=old;msg("Could not reset setup progress.");}break;}
 }
}
void btn(const char* t,Act a,int x,int y,int w=240){
 auto* b=lv_btn_create(panel);lv_obj_set_pos(b,x,y);lv_obj_set_size(b,w,48);lv_obj_set_style_bg_color(b,lv_color_hex(0x197680),0);lv_obj_set_style_radius(b,7,0);
 auto* l=lv_label_create(b);lv_label_set_text(l,t);lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0);lv_obj_center(l);
 lv_obj_add_event_cb(b,click,LV_EVENT_CLICKED,reinterpret_cast<void*>(static_cast<intptr_t>(a)));
}
void update_info(){
 if(!panel||!info||needs_touch())return;
 int i=record["step"].get<int>();auto st=read(status);
 if(i==1){
   std::string t=std::string("Clock: ")+st.value("clock",std::string("Not checked"))+"\n"+st.value("time_sync",std::string("Waiting for network / automatic sync"));
   msg(t);
 }else if(i==3){
   auto s=State::get_instance()->snapshot();auto b=cfsc::field(s,"box");std::string t;
   for(int n=1;n<=4;n++){auto u=cfsc::unit(b,n);if(cfsc::online(u))t+="Box "+std::to_string(n)+": "+cfsc::str(cfsc::field(u,"state"))+"   ";}
   t+=t.empty()?"No CFS-C box reported yet.":"\nNative CFS-C detected.";
   auto c=cfsc::str(cfsc::field(b,"cutter_filament_sensor"));if(!c.empty())t+="  Cutter sensor: "+c;
   t+="\n"+st.value("sensor",std::string("Head/rear sensor not checked"));msg(t);
 }else if(i==11){
   msg(st.value("services",std::string("Service check not run"))+"\n"+st.value("cut",std::string("Cut length: not verified")));
 }
}
void render(){
 hide();
 panel=lv_obj_create(lv_layer_top());lv_obj_remove_style_all(panel);lv_obj_set_size(panel,800,480);lv_obj_center(panel);
 lv_obj_set_style_bg_color(panel,lv_color_hex(0x10151E),0);lv_obj_set_style_bg_opa(panel,LV_OPA_COVER,0);lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);lv_obj_add_flag(panel,LV_OBJ_FLAG_CLICKABLE);
 label("SICK FISH BARRACUDA   /   FIRST SETUP",24,15,752,&lv_font_montserrat_16);
 if(record["complete"]==true){label("Setup is complete",24,64,752,&lv_font_montserrat_40);label("Start the guided setup again without resetting printer settings or calibration.",24,136,750,&lv_font_montserrat_20);info=label("",24,240,750,&lv_font_montserrat_16);btn("Run setup again",RESET,24,370);btn("Close",LATER,536,370);return;}
 if(needs_touch()){
   label("1 / 14     Touchscreen calibration",24,48,750,&lv_font_montserrat_40);
   label("Calibrate the physical touchscreen first. Tap the nine crosshairs, save the correction, then pass the accuracy test. Fluidd mouse alignment is unchanged.",24,120,752,&lv_font_montserrat_20);
   info=label("",24,280,752,&lv_font_montserrat_16);
   if(guppy_alignment_supported())btn("Calibrate touchscreen",TOUCH,24,218,370);
   else msg("Physical calibration is not supported on this display. You can skip this step.");
   btn("Later",LATER,210,410,170);
   btn("Skip calibration",TOUCH_SKIP,544,410,232);
   return;
 }
 int i=record["step"].get<int>();
 label(std::to_string(i+2)+" / "+std::to_string(count+1)+"     "+titles[i],24,48,750,&lv_font_montserrat_40);
 auto* bar=lv_bar_create(panel);lv_obj_set_pos(bar,24,98);lv_obj_set_size(bar,752,7);lv_bar_set_range(bar,0,count+1);lv_bar_set_value(bar,i+2,LV_ANIM_OFF);
 const char* desc[]={
 "Welcome to your custom K1 Max CFS-C. We'll check the network, hardware and calibration. No movement or heating starts automatically.",
 "Connect your printer to Wi-Fi if needed. The installer tries to synchronize the clock automatically; choose your time zone and retry if required.",
 "Select the extruder actually fitted to this printer. This choice is used to preselect the matching native path calibration.",
 "Review live CFS-C detection and the filament sensors. Connect the CFS-C and verify hardware before continuing.",
 "Review each installed spool's material and color in the existing Sick Fish controls. Tap Back in the tool to return here.",
 "Use the existing CFS-C path calibration with your selected extruder. Clear the filament path, verify hardware and deliberately start the calibration in that panel.",
 "Ensure the build area is clear. Open native homing and deliberately select the home action. Return after successful homing.",
 "Ensure the bed is clear and the nozzle clean. Open existing bed mesh controls and start leveling yourself. Return after it finishes.",
 "Clear the motion area and follow the existing input shaping controls. Start the measurement only when ready.",
 "Review the current Z offset. Use the existing adjustment panel; save only a verified offset. No value is changed automatically.",
 "Home, attach the wipe pad and use the jog keys to teach its left and right endpoints. Then enter the number of wipes and speed. This step is optional.",
 "Review connectivity, local service availability and the cut length result. Retry if a check fails.",
 "Review your acknowledged and skipped steps. Skipped calibration is not reported as completed. Finish saves this checklist; it does not modify motion settings."
 };
 label(desc[i],24,120,752,&lv_font_montserrat_20);
 info=label("",24,260,752,&lv_font_montserrat_16);
 switch(i){
 case 1: zones=lv_dropdown_create(panel);lv_obj_set_pos(zones,24,215);lv_obj_set_size(zones,360,43);lv_dropdown_set_options(zones,zone_names);for(unsigned j=0;j<sizeof(zone_ids)/sizeof(zone_ids[0]);j++)if(record.value("timezone",std::string(""))==zone_ids[j])lv_dropdown_set_selected(zones,j);btn("Wi-Fi",WIFI,402,215,160);btn("Sync time",SYNC,576,215,200);break;
 case 2:btn("Stock Creality",STOCK,24,220,360);btn("DXC",DXC,416,220,360);msg("Selected: "+record.value("extruder",std::string("Not selected")));break;
 case 3:btn("Refresh sensors",CHECK,24,210);worker("check");break;
 case 4:btn("Spool setup",SPOOLS,24,218,360);btn("Colors",COLORS,416,218,360);break;
 case 5:btn("Open path calibration",PATH,24,218,360);msg("Extruder: "+record.value("extruder",std::string("Not selected")));break;
 case 6:btn("Open homing",HOME,24,218,360);break;
 case 7:btn("Open bed mesh",MESH,24,218,360);break;
 case 8:btn("Open input shaping",SHAPE,24,218,360);break;
 case 9:btn("Open Z offset",ZOFF,24,218,360);break;
 case 10:btn("Set up wipe pad",WIPE,24,218,360);msg(record["steps"].value("10",std::string(""))=="saved"?"Wipe profile saved and verified.":"No coordinates to type.");break;
 case 11:btn("Run checks",CHECK,24,218,360);worker("check");break;
 case 12:{int ok=record.value("touch_calibration",std::string(""))=="verified"?1:0,skip=record.value("touch_calibration",std::string(""))=="skipped"?1:0;for(auto it=record["steps"].begin();it!=record["steps"].end();++it){if(it.value()=="skipped")++skip;else ++ok;}msg(std::to_string(ok)+" acknowledged / "+std::to_string(skip)+" skipped");break;}
 }
 if(i>0)btn("Back",BACK,24,410,170);
 btn("Later",LATER,210,410,170);
 if(i>0&&i<count-1&&i!=2)btn("Skip",SKIP,396,410,170);
 if(i!=2&&(i!=10||record["steps"].value("10",std::string(""))=="saved"))btn(i==count-1?"Finish":i>=3&&i<=9?"Reviewed / done":"Continue",NEXT,582,410,194);
 update_info();
}
}
void tool(const std::string& name,std::function<void(const std::string&)> callback){tools[name]=std::move(callback);}
void return_from_wipe(bool saved){
 if(saved&&valid(record)&&record["step"]==10){auto old=record;record["steps"]["10"]="saved";if(!save())record=old;}
 return_from("wipe-guide");
}
void return_from(const std::string& name){
 if(back_route.closed(name)&&wizard_timer)lv_timer_ready(wizard_timer);
}
void open(){
 if(!printer_idle()||touch_active||touch_return_pending)return;
 back_route.cancel();
 record=read(marker);
 if(!valid(record)){record={{"schema",2},{"step",0},{"complete",true},{"steps",json::object()}};}
 migrate(record);offered=true;offer();
}
void init(KWebSocketClient& ws){
 socket=&ws;
 wizard_timer=lv_timer_create([](lv_timer_t*){
   if(child>0&&waitpid(child,nullptr,WNOHANG)!=0)child=-1;
   if(touch_active)return;
   if(touch_return_pending){
     if(printer_idle()&&cfsc::idle(State::get_instance()->snapshot())){
       touch_return_pending=false;
       if(touch_verified)finish_touch("verified");else render();
     }
     return;
   }
   if(panel){if(!printer_idle()){hide();return;}update_info();return;}
   if(back_route.requested){
     if(back_route.consume(printer_idle()&&cfsc::idle(State::get_instance()->snapshot())))render();
     return;
   }
   if(offered)return;
   auto j=read(marker);if(!valid(j)||j["complete"]==true)return;
   if(printer_idle()&&cfsc::idle(State::get_instance()->snapshot())){if(++idle_ticks>=6){record=j;migrate(record);offered=true;offer();}}
   else idle_ticks=0;
 },1000,nullptr);
}
}

