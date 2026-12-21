#include "static_ip_panel.h"
#include "madman_style.h"
#include "tip_lab_keypad.h"
#include "display_sleep_policy.h"
#include <fstream>
#include <sstream>
#include <unistd.h>
#include <time.h>
#include <cstdio>
#include <arpa/inet.h>
namespace {
constexpr const char *root="/tmp/guppy-ip-config";
constexpr const char *keys[]={"ip","mask","gateway","dns1","dns2"};
constexpr const char *names[]={"IP address","Subnet mask","Default gateway","Primary DNS","Secondary DNS"};
using Json=nlohmann::json;
void place(lv_obj_t* o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);}
void en(lv_obj_t* o,bool v){if(v)lv_obj_clear_state(o,LV_STATE_DISABLED);else lv_obj_add_state(o,LV_STATE_DISABLED);}
lv_obj_t* label(lv_obj_t* p,const char* s,int x,int y,int w,int h,const lv_font_t* f=&lv_font_montserrat_16){
 auto* l=lv_label_create(p);place(l,x,y,w,h);lv_label_set_text(l,s);lv_obj_set_style_text_font(l,f,0);lv_label_set_long_mode(l,LV_LABEL_LONG_WRAP);return l;
}
lv_obj_t* button(lv_obj_t* p,const char* s,int x,int y,int w,int h,uint32_t c){
 auto* b=lv_btn_create(p);place(b,x,y,w,h);madman::action(b,c);lv_obj_set_style_border_width(b,2,0);
 auto* l=lv_label_create(b);lv_label_set_text(l,s);lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0);lv_obj_center(l);return b;
}
double monotonic(){timespec t{};clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9;}
bool address(const std::string& s){in_addr a{};return inet_pton(AF_INET,s.c_str(),&a)==1;}
}
StaticIpPanel::StaticIpPanel(){
 panel=lv_obj_create(lv_scr_act());lv_obj_set_size(panel,LV_PCT(100),LV_PCT(100));
 lv_obj_set_style_pad_all(panel,0,0);lv_obj_set_style_border_width(panel,0,0);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);madman::surface(panel,madman::BLACK);
 label(panel,"Wi-Fi  |  IPv4 configuration",16,12,610,34,&lv_font_montserrat_20);
 back=button(panel,"Back",656,8,128,44,madman::PANEL);
 current=label(panel,"Reading local network settings...",16,54,768,52,&lv_font_montserrat_16);
 label(panel,"Address assignment",16,111,215,27);
 mode=lv_dropdown_create(panel);place(mode,240,104,268,42);lv_dropdown_set_options(mode,"Automatic (DHCP)\nStatic IPv4");
 use_current=button(panel,"Use current settings",520,104,264,42,madman::BLUE);
 for(int i=0;i<5;i++){
  int col=i%2,row=i/2,x=16+col*388,y=159+row*57;
  label(panel,names[i],x,y+7,139,43);
  fields[i]=button(panel,"",x+139,y,237,48,madman::PANEL);
  values[i]=lv_obj_get_child(fields[i],0);
  lv_label_set_text(values[i],"--");
  lv_obj_add_event_cb(fields[i],event,LV_EVENT_CLICKED,this);
 }
 test=button(panel,"Test new settings",544,273,240,48,madman::BLUE);
 status=label(panel,"Waiting for network service...",16,331,768,68);
 undo=button(panel,"Revert / cancel test",16,404,376,58,madman::AMBER);
 keep=button(panel,"Keep & save permanently",404,404,380,58,madman::GREEN);
 for(auto* o:{back,use_current,test,keep,undo})lv_obj_add_event_cb(o,event,LV_EVENT_CLICKED,this);
 lv_obj_add_event_cb(mode,event,LV_EVENT_VALUE_CHANGED,this);
 timer=lv_timer_create(tick,900,this);lv_timer_pause(timer);
 lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);controls();
}
StaticIpPanel::~StaticIpPanel(){lv_timer_del(timer);lv_obj_del(panel);}
void StaticIpPanel::foreground(){
 visible=true;dirty=false;loaded=false;ready=false;request_wait=false;
 display_sleep::set_panel(display_sleep::Network,true);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(panel);lv_timer_resume(timer);read_status();
}
void StaticIpPanel::paint(){
 for(int i=0;i<5;i++)lv_label_set_text(values[i],draft[i].empty()?"--":draft[i].c_str());
}
void StaticIpPanel::get_fields(const Json& j){
 for(int i=0;i<5;i++)draft[i]=j.value(keys[i],std::string{});
 paint();
}
void StaticIpPanel::controls(){
 bool editable=ready&&!pending&&!working&&!request_wait&&!dialog;
 bool fixed=lv_dropdown_get_selected(mode)==1;
 en(mode,editable);en(use_current,editable);
 for(auto* f:fields)en(f,editable&&fixed);
 en(test,editable);en(keep,ready&&pending&&!working&&!request_wait&&!dialog);
 en(undo,ready&&pending&&!working&&!request_wait&&!dialog);
 en(back,!working&&!request_wait&&!dialog);
}
void StaticIpPanel::read_status(){
 if(!visible)return;
 try{
  std::ifstream in(std::string(root)+"/status.json",std::ios::binary);
  if(!in)throw 0;
  std::string raw(16385,'\0');in.read(&raw[0],raw.size());raw.resize(in.gcount());
  if(raw.size()>16384)throw 0;
  Json j=Json::parse(raw);
  double age=monotonic()-j.at("stamp").get<double>();if(age<0||age>12)throw 0;
  snapshot=j;phase=j.value("phase","");pending=phase=="test";working=phase=="working";
  ready=j.value("ready",false);
  if(request_wait&&(j.value("request",std::string{})==request_id||lv_tick_elaps(requested_at)>15000))request_wait=false;
  auto live=j.value("live",Json::object());
  auto ssid=j.value("ssid",std::string{});
  auto active=j.value("mode",std::string("dhcp"));
  auto ip=live.value("ip",std::string("--"));
  if(ip.empty())ip="--";
  auto header="Current: "+ip+"  |  "+(active=="static"?"Static IPv4":"DHCP")+"  |  "+ssid;
  lv_label_set_text(current,header.c_str());
  if((!loaded||(!dirty&&ssid!=session))&&!working&&!request_wait){
   session=ssid;
   auto saved=j.value("saved",Json::object());
   bool is_static=pending?active=="static":saved.value("mode",std::string{})=="static";
   lv_dropdown_set_selected(mode,is_static?1:0);
   get_fields(is_static&&!pending?saved:live);loaded=true;
  }
  std::string message=j.value("message",std::string("Ready."));
  if(pending)message+="  "+std::to_string(j.value("remaining",0))+"s remaining. Reconnect to new IP, then Keep or Revert.";
  lv_label_set_text(status,message.c_str());
 }catch(...){
  ready=false;pending=false;working=false;
  if(request_wait&&lv_tick_elaps(requested_at)>15000)request_wait=false;
  lv_label_set_text(status,"Network service not available. No settings changed. Use physical touchscreen or restart network service.");
 }
 controls();
}
void StaticIpPanel::tick(lv_timer_t* t){static_cast<StaticIpPanel*>(t->user_data)->read_status();}
void StaticIpPanel::edit(int i){
 if(dialog||!ready||pending||working||request_wait)return;
 editing=i;auto ed=tip_keypad::create(panel,names[i],draft[i].c_str());dialog=ed.dialog;entry=ed.input;
 lv_textarea_set_accepted_chars(entry,"0123456789.");lv_textarea_set_max_length(entry,15);
 lv_obj_add_event_cb(entry,[](lv_event_t* ev){
  auto* p=static_cast<StaticIpPanel*>(ev->user_data);
  if(lv_event_get_code(ev)==LV_EVENT_READY)p->finish_edit(true);
  else if(lv_event_get_code(ev)==LV_EVENT_CANCEL)p->finish_edit(false);
 },LV_EVENT_ALL,this);controls();
}
void StaticIpPanel::finish_edit(bool accept){
 if(!dialog||editing<0)return;
 if(accept){
  std::string s=lv_textarea_get_text(entry);
  if(!address(s)&&!(editing>=3&&s.empty()))return;
  draft[editing]=s;dirty=true;
 }
 auto* old=dialog;dialog=nullptr;entry=nullptr;editing=-1;lv_obj_del_async(old);paint();controls();
}
void StaticIpPanel::confirm_test(){
 if(!ready||pending||working||request_wait||dialog)return;
 bool fixed=lv_dropdown_get_selected(mode)==1;
 if(fixed&&(!address(draft[0])||!address(draft[1])||!address(draft[2])||
    (!draft[3].empty()&&!address(draft[3]))||(!draft[4].empty()&&!address(draft[4])))){
  lv_label_set_text(status,"Enter valid IPv4 address, subnet mask and gateway. DNS may be blank.");return;
 }
 std::string msg=fixed?("Try "+draft[0]+" using the current Wi-Fi network. Use a free/reserved address. Fluidd may disconnect; reopen at the new IP. Keep within 120 seconds or previous setup returns."):
  "Switch to automatic DHCP. The router may assign another IP. Confirm on the physical display within 120 seconds or previous setup returns.";
 static const char* buttons[]={"Test","Cancel",""};
 dialog=lv_msgbox_create(nullptr,"Test Wi-Fi settings?",msg.c_str(),buttons,false);
 lv_obj_set_width(dialog,605);lv_obj_center(dialog);
 lv_obj_set_style_text_font(dialog,&lv_font_montserrat_16,0);
 lv_obj_add_event_cb(dialog,[](lv_event_t* e){
  auto* self=static_cast<StaticIpPanel*>(e->user_data);auto* d=lv_event_get_current_target(e);auto i=lv_msgbox_get_active_btn(d);
  if(i==LV_BTNMATRIX_BTN_NONE)return;
  self->dialog=nullptr;lv_msgbox_close(d);if(i==0)self->submit("test");self->controls();
 },LV_EVENT_VALUE_CHANGED,this);controls();
}
void StaticIpPanel::submit(const char* action){
 if(!ready||working||request_wait)return;
 request_id=std::to_string(getpid())+"-"+std::to_string(lv_tick_get());
 Json j={{"action",action},{"id",request_id},{"ssid",snapshot.value("ssid",std::string{})}};
 if(std::string(action)=="test"){
  j["mode"]=lv_dropdown_get_selected(mode)==1?"static":"dhcp";
  for(int i=0;i<5;i++)j[keys[i]]=draft[i];
 }
 std::string temp=std::string(root)+"/ui-"+request_id+".tmp";
 std::ofstream out(temp,std::ios::binary|std::ios::trunc);
 if(!out){lv_label_set_text(status,"Could not access local network service.");return;}
 out<<j.dump();out.close();
 if(!out||std::rename(temp.c_str(),(std::string(root)+"/request.json").c_str())!=0){
  std::remove(temp.c_str());lv_label_set_text(status,"Could not send request.");return;
 }
 request_wait=true;requested_at=lv_tick_get();lv_label_set_text(status,"Request sent. Checking settings...");controls();
}
void StaticIpPanel::event(lv_event_t* e){
 auto* s=static_cast<StaticIpPanel*>(e->user_data);auto* o=lv_event_get_target(e);
 if(o==s->back){s->visible=false;display_sleep::set_panel(display_sleep::Network,false);lv_timer_pause(s->timer);lv_obj_add_flag(s->panel,LV_OBJ_FLAG_HIDDEN);return;}
 if(o==s->mode){s->dirty=true;s->controls();return;}
 if(o==s->use_current){s->get_fields(s->snapshot.value("live",Json::object()));s->dirty=true;return;}
 if(o==s->test){s->confirm_test();return;}
 if(o==s->keep){s->submit("keep");s->dirty=false;s->loaded=false;return;}
 if(o==s->undo){s->submit("undo");s->dirty=false;s->loaded=false;return;}
 for(int i=0;i<5;i++)if(o==s->fields[i]){s->edit(i);return;}
}
