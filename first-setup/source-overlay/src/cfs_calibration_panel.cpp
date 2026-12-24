#include "setup_wizard.h"
#include "display_sleep_policy.h"
#include "cfs_calibration_panel.h"
#include "cfs_model.h"
#include <sstream>
#include <iomanip>
namespace {
void place(lv_obj_t* o,int x,int y,int w,int h) {
 lv_obj_set_pos(o,x,y); lv_obj_set_size(o,w,h);
}
void border(lv_obj_t* o) {
 lv_obj_set_style_bg_color(o,lv_color_hex(0x14191F),0);
 lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
 lv_obj_set_style_border_color(o,lv_color_hex(0x82919E),0);
 lv_obj_set_style_border_width(o,2,0);
 lv_obj_set_style_radius(o,6,0);
}
void enabled(lv_obj_t* o,bool e) { if(e) lv_obj_clear_state(o,LV_STATE_DISABLED); else lv_obj_add_state(o,LV_STATE_DISABLED); }
std::string value(const json& j,const char* k,const char* fallback="--") {
 auto v=cfsc::field(j,k);
 if(v.is_string()) return v.get<std::string>();
 if(v.is_number()) { std::ostringstream s; s<<std::fixed<<std::setprecision(v.is_number_integer()?0:1)<<v.get<double>(); return s.str(); }
 return fallback;
}
std::string selected(lv_obj_t* o) { char b[32]={0}; lv_dropdown_get_selected_str(o,b,sizeof b); return b; }
}
lv_obj_t* CfsCalibrationPanel::label(const char* t,int x,int y,int w,int h) {
 auto* a=lv_label_create(panel); place(a,x,y,w,h); lv_label_set_text(a,t);
 lv_label_set_long_mode(a,LV_LABEL_LONG_WRAP);
 lv_obj_set_style_text_font(a,&lv_font_montserrat_16,0); return a;
}
lv_obj_t* CfsCalibrationPanel::button(const char* t,int x,int y,int w,int h) {
 auto* o=lv_btn_create(panel); place(o,x,y,w,h); border(o);
 auto* a=lv_label_create(o); lv_label_set_text(a,t); lv_obj_set_style_text_font(a,&lv_font_montserrat_20,0); lv_obj_center(a);
 lv_obj_add_event_cb(o,event,LV_EVENT_CLICKED,this); return o;
}
lv_obj_t* CfsCalibrationPanel::dropdown(const char* opts,int x,int y,int w,int h) {
 auto* o=lv_dropdown_create(panel); place(o,x,y,w,h); border(o);
 lv_dropdown_set_options(o,opts); lv_obj_set_style_text_font(o,&lv_font_montserrat_20,0); return o;
}
CfsCalibrationPanel::CfsCalibrationPanel(KWebSocketClient& w,std::mutex& l):ws(w),lock(l) {
 panel=lv_obj_create(lv_scr_act()); lv_obj_set_size(panel,800,480); lv_obj_set_style_pad_all(panel,0,0);
 lv_obj_set_style_border_width(panel,0,0); lv_obj_set_style_radius(panel,0,0); lv_obj_set_style_bg_color(panel,lv_color_hex(0x08090B),0); lv_obj_set_style_bg_opa(panel,LV_OPA_COVER,0);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);
 auto* title=label("CFS-C  |  Filament path calibration",16,12,508,34);
 lv_obj_set_style_text_font(title,&lv_font_montserrat_20,0);
 back=button("Back",666,7,118,42);
 stop=button("E-STOP",538,7,116,42); lv_obj_set_style_bg_color(stop,lv_color_hex(0x802D35),0);
 label("Extruder",16,58,200,22); label("Occupied slots",280,58,210,22); label("Preheat (C)",544,58,235,22);
 mode=dropdown("DXC\nCREALITY",16,82,248,46);
 slot=dropdown("ALL\nT1A\nT1B\nT1C\nT1D\nT2A\nT2B\nT2C\nT2D\nT3A\nT3B\nT3C\nT3D\nT4A\nT4B\nT4C\nT4D",280,82,248,46);
 temp=dropdown("180\n185\n190\n195\n200\n205\n210\n215\n220\n225\n230\n235\n240\n245\n250\n255\n260",544,82,240,46); lv_dropdown_set_selected(temp,8);
 start=button("Start calibration",16,140,390,46); reset=button("Restore original settings",418,140,366,46);
 summary=label("Checking calibration service...",16,198,768,46);
 detail=label("Wheel: --   |   Cutter: --   |   Head: --",16,252,768,47);
 progress=lv_bar_create(panel); place(progress,16,307,768,12); lv_bar_set_range(progress,0,100);
 lv_obj_set_style_bg_color(progress,lv_color_hex(0x63B5E8),LV_PART_INDICATOR);
 auto* frame=lv_obj_create(panel); place(frame,16,333,768,135); border(frame); lv_obj_set_style_pad_all(frame,7,0);
 results=lv_label_create(frame); lv_obj_set_width(results,742); lv_label_set_long_mode(results,LV_LABEL_LONG_WRAP);
 lv_obj_set_style_text_font(results,&lv_font_montserrat_16,0); lv_label_set_text(results,"Results appear after verified load/unload trials.");
 timer=lv_timer_create(tick,1200,this); lv_timer_pause(timer);
 lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN); controls();
}
void CfsCalibrationPanel::foreground() {
 showing=true; monitor_hidden=false; display_sleep::set_panel(display_sleep::CfsCalibration,true); available=false; can_start=false;
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN); lv_obj_move_foreground(panel);
 controls(); lv_timer_resume(timer); refresh();
}
void CfsCalibrationPanel::controls() {
 bool en=available && can_start && !running && !pending;
 enabled(start,en); enabled(reset,en); enabled(mode,!running&&!pending); enabled(slot,!running&&!pending); enabled(temp,!running&&!pending);
}
void CfsCalibrationPanel::tick(lv_timer_t* t) { static_cast<CfsCalibrationPanel*>(t->user_data)->refresh(); }
void CfsCalibrationPanel::refresh() {
 if(!showing&&!monitor_hidden) return;
 if(monitor_hidden&&!ws.isConnected())return;
 if(query_pending && lv_tick_elaps(query_at)<3500) return;
 query_pending=true; query_at=lv_tick_get(); auto q=++query_token;
 // Never retry a motion request merely because its RPC response is late.
 ws.loop()->queueInLoop([this,q](){
  ws.send_jsonrpc("printer.objects.query",{{"objects",{{"cfs_calibration",nullptr},{"print_stats",nullptr},{"virtual_sdcard",nullptr},{"webhooks",nullptr},{"box",nullptr}}}},[this,q](json& j){
   std::lock_guard<std::mutex> g(lock);
   if(q!=query_token) return;
   query_pending=false; update(j);
  });
 });
}
void CfsCalibrationPanel::update(json& reply) {
 auto status=cfsc::field(cfsc::field(reply,"result"),"status");
 auto cal=cfsc::field(status,"cfs_calibration");
 auto box=cfsc::field(status,"box");
 if(!cal.is_object() || cal.empty()) {
  available=false; can_start=false; running=false;
  lv_label_set_text(summary,"Calibration backend unavailable. Check installation / Klipper."); controls(); return;
 }
 available=true;
 auto ps=value(cfsc::field(status,"print_stats"),"state");
 auto hook=value(cfsc::field(status,"webhooks"),"state");
 can_start=hook=="ready" && (ps=="standby"||ps=="complete"||ps=="cancelled") && cfsc::field(cfsc::field(status,"virtual_sdcard"),"is_active")==false && cfsc::field(box,"enable")==1;
 running=cfsc::field(cal,"running")==true;
 if(running) pending=false;
 std::string title=value(cal,"phase")+": "+value(cal,"message");
 lv_label_set_text(summary,title.c_str());
 auto sc=[](const json& v)->std::string { return v==1?"FILAMENT":v==0?"CLEAR":"--"; };
 std::string live="Wheel: "+value(cal,"wheel")+"  |  Cutter: "+sc(cfsc::field(cal,"cutter_sensor"))+"  |  Head: "+sc(cfsc::field(cal,"head_sensor"));
 live+="\nSlot: "+value(cal,"selected_slot")+"  |  Post-feed: "+value(cal,"candidate")+" mm   |  Native probe: "+value(cal,"probe_mm")+" mm";
 lv_label_set_text(detail,live.c_str());
 auto a=cfsc::field(cal,"completed"),b=cfsc::field(cal,"total");
 lv_bar_set_value(progress,a.is_number()&&b.is_number()&&b.get<double>()>0?int(100*a.get<double>()/b.get<double>()):0,LV_ANIM_OFF);
 std::string r=(cfsc::field(cal,"profile_active")==true?"ACTIVE PROFILE":"MEASUREMENT RESULTS");
 r+="   |   Installed feed "+value(cal,"factory_feed")+" mm";
 auto list=cfsc::field(cal,"results"); if(list.is_object()) for(auto it=list.begin();it!=list.end();++it) {
  r+="\n"+it.key()+"  path "+value(it.value(),"path_mm")+" mm  |  tube est. "+value(it.value(),"tube_estimate_mm")+" mm  |  return "+value(it.value(),"unload_mm")+" mm  |  feed "+value(it.value(),"feed_mm")+" mm";
 }
 lv_label_set_text(results,r.c_str()); controls();
 if(monitor_hidden&&!showing&&!running&&!pending){
  monitor_hidden=false;display_sleep::set_panel(display_sleep::CfsCalibration,false);lv_timer_pause(timer);setup_wizard::return_from("path");
 }
}
void CfsCalibrationPanel::execute(bool restore) {
 if(!available||running||pending||!can_start) return;
 std::string s=restore?"CFS_CAL_RESET":"CFS_CAL_RUN EXTRUDER="+selected(mode)+" SLOT="+selected(slot)+" TEMP="+selected(temp);
 pending=true; request_at=lv_tick_get(); auto id=++token; controls();
 lv_label_set_text(summary,restore?"Restoring original settings...":"Calibration requested. Watch the printer.");
 ws.loop()->queueInLoop([this,s,id](){
  ws.send_jsonrpc("printer.gcode.script",{{"script",s}},[this,id](json& j){
   std::lock_guard<std::mutex> g(lock);
   if(id!=token) return;
   pending=false;
   if(cfsc::field(j,"error").is_object()) lv_label_set_text(summary,"Calibration request rejected. Check printer console.");
   controls();
  });
 });
}
void CfsCalibrationPanel::event(lv_event_t* e) {
 auto* p=static_cast<CfsCalibrationPanel*>(e->user_data);
 auto* o=lv_event_get_target(e);
 if(o==p->stop) { p->ws.loop()->queueInLoop([p](){ p->ws.send_jsonrpc("printer.emergency_stop"); }); return; }
 if(o==p->back) {
  p->showing=false; p->monitor_hidden=p->running||p->pending;
  if(!p->monitor_hidden){display_sleep::set_panel(display_sleep::CfsCalibration,false);lv_timer_pause(p->timer);}
  lv_obj_add_flag(p->panel,LV_OBJ_FLAG_HIDDEN); if(!p->monitor_hidden)setup_wizard::return_from("path"); return;
 }
 if(o==p->start||o==p->reset) {
  if(p->confirm) return;
  bool restore=o==p->reset;
  static const char* buttons[]={"Continue","Cancel",""};
  p->confirm=lv_msgbox_create(nullptr,restore?"Restore original settings?":"Start CFS-C calibration?",
   restore?"This restores the installed feeder byte and native probe length. Unload first.":"Unload first. Use filament rated for preheat and its native material temperature. Watch all cycles; keep hands clear of motors, cutter and hotend.",buttons,false);
  lv_obj_center(p->confirm); lv_obj_set_width(p->confirm,550);
  lv_obj_set_style_text_font(p->confirm,&lv_font_montserrat_16,0);
  lv_obj_set_user_data(p->confirm,reinterpret_cast<void*>(static_cast<uintptr_t>(restore?1:2)));
  lv_obj_add_event_cb(p->confirm,[](lv_event_t* ev){
    auto* self=static_cast<CfsCalibrationPanel*>(ev->user_data);
    auto* m=lv_event_get_current_target(ev);
    auto n=lv_msgbox_get_active_btn(m);
    if(n==LV_BTNMATRIX_BTN_NONE) return;
    bool restore=reinterpret_cast<uintptr_t>(lv_obj_get_user_data(m))==1;
    self->confirm=nullptr; lv_msgbox_close(m); if(n==0) self->execute(restore);
  },LV_EVENT_VALUE_CHANGED,p);
 }
}

void CfsCalibrationPanel::foreground_for_setup(const std::string& e){ if(e=="DXC"||e=="CREALITY")lv_dropdown_set_selected(mode,e=="DXC"?0:1); foreground(); }
