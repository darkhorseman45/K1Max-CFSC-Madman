#include "display_sleep_policy.h"
#include "cfs_tip_lab_panel.h"
#include "cfs_model.h"
#include "tip_lab_unload_model.h"
#include "tip_lab_keypad.h"
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <sstream>
#include <cstdlib>

namespace {
void place(lv_obj_t* o,int x,int y,int w,int h) { lv_obj_set_pos(o,x,y); lv_obj_set_size(o,w,h); }
void style(lv_obj_t* o) {
 lv_obj_set_style_bg_color(o,lv_color_hex(0x151b22),0);
 lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
 lv_obj_set_style_border_color(o,lv_color_hex(0x71818e),0);
 lv_obj_set_style_border_width(o,2,0);
 lv_obj_set_style_radius(o,6,0);
}
void en(lv_obj_t* o,bool v) { if(v) lv_obj_clear_state(o,LV_STATE_DISABLED); else lv_obj_add_state(o,LV_STATE_DISABLED); }
std::string str(const json& v) {
 if(v.is_string()) return v.get<std::string>();
 if(v.is_number()) return v.dump();
 return "--";
}
std::string num(double v) {
 std::ostringstream s; s<<std::fixed<<std::setprecision(3)<<v;
 auto out=s.str(); while(!out.empty()&&out.back()=='0')out.pop_back();
 if(!out.empty()&&out.back()=='.')out.pop_back();
 return out=="-0"?"0":out;
}
std::string hexkey(const std::string& s) {
 const char* h="0123456789ABCDEF"; std::string out;
 for(unsigned char c:s) { out+=h[c>>4]; out+=h[c&15]; } return out;
}
std::string selected(lv_obj_t* o) { char b[32]={0}; lv_dropdown_get_selected_str(o,b,sizeof b); return b; }
const char* field_names[]={"Move (mm)","Feed (mm/min)","Dwell (sec)","Temp offset (C)"};
const double lo[]={-20,60,0,-50}, hi[]={20,15000,25,0};
}
lv_obj_t* CfsTipLabPanel::label(const char* s,int x,int y,int w,int h) {
 auto* o=lv_label_create(panel); place(o,x,y,w,h); lv_label_set_text(o,s);
 lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP); lv_obj_set_style_text_font(o,&lv_font_montserrat_16,0); return o;
}
lv_obj_t* CfsTipLabPanel::button(const char* s,int x,int y,int w,int h) {
 auto* o=lv_btn_create(panel); place(o,x,y,w,h); style(o);
 auto* l=lv_label_create(o); lv_label_set_text(l,s); lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0); lv_obj_center(l);
 lv_obj_add_event_cb(o,event,LV_EVENT_CLICKED,this); return o;
}
lv_obj_t* CfsTipLabPanel::dropdown(const char* s,int x,int y,int w,int h) {
 auto* o=lv_dropdown_create(panel); place(o,x,y,w,h); style(o);
 lv_dropdown_set_options(o,s); lv_obj_set_style_text_font(o,&lv_font_montserrat_16,0);
 return o;
}
CfsTipLabPanel::CfsTipLabPanel(KWebSocketClient& w,std::mutex& l):ws(w),lock(l) {
 panel=lv_obj_create(lv_scr_act()); place(panel,0,0,800,480);
 lv_obj_set_style_pad_all(panel,0,0); lv_obj_set_style_border_width(panel,0,0);
 lv_obj_set_style_radius(panel,0,0); lv_obj_set_style_bg_color(panel,lv_color_hex(0x08090b),0);
 lv_obj_set_style_bg_opa(panel,LV_OPA_COVER,0); lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);
 auto* title=label("CFS-C  |  Tip Forming Lab",16,12,480,32);
 lv_obj_set_style_text_font(title,&lv_font_montserrat_20,0);
 stop=button("E-STOP",538,7,116,42); lv_obj_set_style_bg_color(stop,lv_color_hex(0x802D35),0);
 back=button("Back",666,7,118,42);
 label("Filament type / tip profile",16,55,500,24); label("Occupied test slot",540,55,244,24);
 material=dropdown("Waiting for backend",16,78,345,42);
 lv_obj_add_event_cb(material,event,LV_EVENT_VALUE_CHANGED,this);
 set_material=button("Set slot type",370,78,156,42);
 lv_obj_set_style_bg_color(set_material,lv_color_hex(0x205b7c),0);
 slot=dropdown("No occupied slot",540,78,244,42);
 lv_obj_add_event_cb(slot,event,LV_EVENT_VALUE_CHANGED,this);
 status=label("Connecting to native profile cache...",16,124,768,24);
 lv_obj_set_style_text_font(status,&lv_font_montserrat_14,0);
 lv_label_set_long_mode(status,LV_LABEL_LONG_DOT);
 slot_info=label("Assigned material: --",16,148,768,24);
 lv_obj_set_style_text_font(slot_info,&lv_font_montserrat_14,0);
 lv_label_set_long_mode(slot_info,LV_LABEL_LONG_DOT);
 prev=button("<",16,174,52,40); next=button(">",74,174,52,40);
 step_text=label("Step -- / --",140,182,170,30);
 add=button("Add",320,174,88,40); remove=button("Delete",414,174,88,40);
 up=button("Move up",508,174,132,40); down=button("Move down",646,174,138,40);
 for(int i=0;i<4;i++){
  int x=16+194*i; label(field_names[i],x,223,186,25);
  fields[i]=button("--",x,249,186,49);
  values[i]=lv_obj_get_child(fields[i],0);
  lv_obj_set_style_text_font(values[i],&lv_font_montserrat_20,0);
 }
 discard=button("Discard draft",16,305,150,42);
 apply=button("Apply live",172,305,148,42); lv_obj_set_style_bg_color(apply,lv_color_hex(0x205b7c),0);
 save=button("Save all + cool",326,305,148,42); lv_obj_set_style_bg_color(save,lv_color_hex(0x205b43),0);
 reload=button("Reload JSON",480,305,152,42); undo=button("Undo live",638,305,146,42);
 test=button("Run tip test",16,353,156,41);
 lv_obj_set_style_bg_color(test,lv_color_hex(0x205b7c),0);
 minus_purge=button("-",180,353,42,41);
 purge=button("Extrude 60 mm",228,353,168,41);
 plus_purge=button("+",402,353,42,41);
 unload=button("Unload",450,353,160,41);
 lv_obj_set_style_bg_color(unload,lv_color_hex(0x665020),0);
 cool=button("Cool nozzle",616,353,168,41);
 lv_obj_set_style_bg_color(cool,lv_color_hex(0x205b7c),0);
 save_tested=button("Save Profile",16,401,244,58);
 lv_obj_set_style_bg_color(save_tested,lv_color_hex(0x205b43),0);
 test_status=label("Run test, inspect tip, then Save Profile. Nozzle cools automatically.",274,400,510,74);
 timer=lv_timer_create(tick,1300,this); lv_timer_pause(timer);
 lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN); controls();
}
void CfsTipLabPanel::foreground() {
 showing=true; display_sleep::set_panel(display_sleep::TipLab,true); available=false; ready=false; lab_v2=false; tested=false;
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN); lv_obj_move_foreground(panel);
 lv_timer_resume(timer); controls(); refresh();
}
void CfsTipLabPanel::tick(lv_timer_t* t) { static_cast<CfsTipLabPanel*>(t->user_data)->refresh(); }
void CfsTipLabPanel::refresh() {
 if(!showing) return;
 if(querying&&lv_tick_elaps(queried_at)<4000) return;
 querying=true; queried_at=lv_tick_get(); auto q=++query_token;
 ws.loop()->queueInLoop([this,q](){
  ws.send_jsonrpc("printer.objects.query",{{"objects",{{"cfs_tip_lab",nullptr}}}},[this,q](json& j){
   std::lock_guard<std::mutex> g(lock); if(q!=query_token)return;
   querying=false; update(j);
  });
 });
}
void CfsTipLabPanel::update(const json& reply) {
 using cfsc::field;
 auto data=field(field(field(reply,"result"),"status"),"cfs_tip_lab");
 auto p=field(data,"profiles");
 if(!p.is_object() || p.empty() || !field(data,"revision").is_string()) {
  available=false; ready=false; lab_v2=false; tested=false;
  lv_label_set_text(status,"Tip Lab backend unavailable. Check Klipper and installation."); controls(); return;
 }
 available=true; ready=field(data,"can_edit")==true; running=field(data,"running")==true;
 dirty=field(data,"dirty")==true; external=field(data,"external_change")==true;
 can_undo=field(data,"can_undo")==true; rev=field(data,"revision").get<std::string>();
 profiles=p; lab_v2=field(data,"lab_version")==3;
 material_catalog=field(data,"materials");slot_materials=field(data,"slots");
 std::vector<std::string> new_names; std::string opts;
 for(auto it=profiles.begin();it!=profiles.end();++it){
  if(it.key()=="version"||!it.value().is_array())continue;
  if(!opts.empty())opts+="\n";
  opts+=it.key(); new_names.push_back(it.key());
 }
 if(names!=new_names) {
  names=new_names; lv_dropdown_set_options(material,opts.c_str());
  auto it=std::find(names.begin(),names.end(),profile);
  if(it==names.end())it=std::find(names.begin(),names.end(),"Generic PLA-Silk");
  if(it==names.end())it=names.begin();
  if(it!=names.end()){ profile=*it; lv_dropdown_set_selected(material,it-names.begin()); }
 }
 std::vector<std::string> live_slots; std::string slot_opts;
 if(slot_materials.is_object())for(auto it=slot_materials.begin();it!=slot_materials.end();++it){
  if(it.key().size()!=3)continue;
  live_slots.push_back(it.key());if(!slot_opts.empty())slot_opts+="\n";slot_opts+=it.key();
 }
 if(live_slots!=occupied&&!dialog){
  auto was=selected(slot);occupied=live_slots;
  lv_dropdown_set_options(slot,slot_opts.empty()?"No occupied slot":slot_opts.c_str());
  auto it=std::find(occupied.begin(),occupied.end(),was);
  if(it!=occupied.end())lv_dropdown_set_selected(slot,it-occupied.begin());
  else if(!occupied.empty()&&!modified&&!pending)select_slot_profile();
 }
 if(!modified && !pending && !dialog && draft_rev!=rev)load_draft();
 std::string msg=str(field(data,"message"));
 if(external) msg="Disk edited externally. Reload before saving.";
 else if(modified&&draft_rev!=rev) msg="Active profile changed. Discard draft before continuing.";
 else if(modified)msg="Draft not applied.";
 else if(dirty)msg="Applied live; not saved to disk. "+msg;
 if(pending&&!running)msg="Request pending. Do not repeat. "+msg;
 lv_label_set_text(status,msg.c_str());
 auto t=field(data,"test");
 tested=lab_v2&&field(data,"phase")=="Complete"&&field(t,"profile")==profile&&field(t,"revision")==rev;
 if(!lab_v2)lv_label_set_text(status,"U14 Tip Lab backend not loaded. Finish the update.");
 auto slot_data=field(slot_materials,selected(slot));
 auto assigned=str(field(slot_data,"profile"));
 std::string assigned_text="Assigned: "+assigned;
 if(slot_data.is_object()&&assigned!=profile)assigned_text+=" | Match the selected material or use Set slot type.";
 if(field(slot_data,"rfid")==true)assigned_text+=" | RFID protected";
 lv_label_set_text(slot_info,assigned_text.c_str());
 if(!unload_result.empty()) {
  lv_label_set_text(test_status,unload_result.c_str());
 } else if(t.is_object()&&!t.empty()) {
  std::string s=str(field(data,"phase"))+" | "+str(field(t,"slot"))+" | Test "+str(field(t,"temperature"))+" C";
  s+=" | Purged "+str(field(t,"purged_mm"))+"/"+str(field(t,"purge_mm"))+" mm";
  s+="\nLoad "+str(field(t,"load_mm"))+" | Return "+str(field(t,"unload_mm"))+" mm";
  s+="\nCutter: "+str(field(t,"cutter"))+" | Head: "+str(field(t,"head"));
  lv_label_set_text(test_status,s.c_str());
 }
 paint();
}
void CfsTipLabPanel::select_slot_profile() {
 if(modified)return;
 auto assigned=cfsc::field(cfsc::field(slot_materials,selected(slot)),"profile");
 if(!assigned.is_string())return;
 auto it=std::find(names.begin(),names.end(),assigned.get<std::string>());
 if(it==names.end())return;
 profile=*it;lv_dropdown_set_selected(material,it-names.begin());tested=false;load_draft();
}
void CfsTipLabPanel::load_draft() {
 draft.clear(); auto p=cfsc::field(profiles,profile);
 if(p.is_array())for(auto& x:p)if(x.is_number())draft.push_back(x.get<double>());
 step=0; modified=false; draft_rev=rev;
}
void CfsTipLabPanel::paint() {
 size_t count=draft.size()/4; if(count&&step>=count)step=count-1;
 if(!count)step=0;
 std::string s=count?"Step "+std::to_string(step+1)+" / "+std::to_string(count):"Empty profile";
 if(modified)s+=" *";
 lv_label_set_text(step_text,s.c_str());
 for(size_t i=0;i<4;i++){
  std::string a=count?num(draft[step*4+i]):"--"; lv_label_set_text(values[i],a.c_str());
 }
 controls();
}
void CfsTipLabPanel::controls() {
 bool local=available&&!running&&!pending&&!dialog&&lab_v2;
 bool can=local&&ready;
 size_t n=draft.size()/4;
 auto data=cfsc::field(slot_materials,selected(slot));
 bool has_slot=data.is_object();
 bool matches=has_slot&&cfsc::field(data,"profile")==profile;
 en(material,local&&!modified); en(slot,local&&!modified&&!occupied.empty()); en(back,!pending&&!running&&!dialog);
 en(set_material,can&&!modified&&has_slot&&!matches&&cfsc::field(data,"rfid")==false&&cfsc::field(material_catalog,profile).is_string());
 en(prev,can&&step>0); en(next,can&&step+1<n); en(add,can&&n<16);
 en(remove,can&&n>1); en(up,can&&step>0); en(down,can&&step+1<n);
 for(auto* o:fields)en(o,can&&n>0);
 en(discard,local&&modified); en(apply,can&&modified&&draft_rev==rev&&n>0);
 en(save,can&&!modified&&!external); en(reload,can&&!modified);
 en(undo,can&&!modified&&can_undo);
 en(test,can&&matches&&!modified&&n>0&&draft_rev==rev);
 en(unload,can);
 en(purge,local); en(minus_purge,local&&purge_mm>20); en(plus_purge,local&&purge_mm<100);
 lv_label_set_text(lv_obj_get_child(purge,0),("Extrude "+std::to_string(purge_mm)+" mm").c_str());
 en(cool,can);
 en(save_tested,can&&!modified&&!external&&tested&&draft_rev==rev);
}
std::string CfsTipLabPanel::args() const { return " REV="+rev+" PROFILE_HEX="+hexkey(profile); }
void CfsTipLabPanel::execute(const std::string& script) {
 if(script==tip_unload::COMMAND){unload_current();return;}
 if(!available||!ready||running||pending||!lab_v2)return;
 if(script.find("CFS_TIP_TEST")==0){unload_result.clear();tested=false;}
 pending=true; auto id=++command_token; controls();
 lv_label_set_text(status,"Request sent. Wait for native response.");
 ws.loop()->queueInLoop([this,script,id](){
  ws.send_jsonrpc("printer.gcode.script",{{"script",script}},[this,id,script](json& j){
   std::lock_guard<std::mutex> g(lock); if(id!=command_token)return;
   pending=false;
   if(cfsc::field(j,"error").is_object()) {
    lv_label_set_text(status,"Request rejected. Check Fluidd console / Tip Lab status.");
   } else {
    if(script!="CFS_TIP_COOL"){modified=false; draft_rev.clear();}
    ready=false;
   }
   controls(); refresh();
  });
 });
}
void CfsTipLabPanel::unload_current() {
 // Native unload identifies the actual loaded filament. Never pass the
 // test-slot dropdown, guess a temperature, or command extra motor travel.
 if(!available||!ready||running||pending||!ws.isConnected())return;
 pending=true; const auto token=++command_token;
 unload_result="Checking idle printer and CFS-C before unload...";
 lv_label_set_text(test_status,unload_result.c_str()); controls();
 ws.loop()->queueInLoop([this,token](){
  ws.send_jsonrpc("printer.objects.query",{{"objects",tip_unload::objects()}},[this,token](json& q){
   std::lock_guard<std::mutex> g(lock);
   if(!pending||token!=command_token)return;
   auto state=tip_unload::state(q);
   auto error=tip_unload::check(state);
   if(!ws.isConnected()||!error.empty()){
    pending=false;ready=false;
    unload_result=error.empty()?"Printer offline; unload not sent.":error;
    lv_label_set_text(test_status,unload_result.c_str());controls();refresh();return;
   }
   unload_result="Native unload running. Keep hands clear.";
   lv_label_set_text(test_status,unload_result.c_str());
   ws.send_jsonrpc("printer.gcode.script",{{"script",tip_unload::COMMAND}},[this,token](json& r){
    std::lock_guard<std::mutex> g(lock);
    if(!pending||token!=command_token)return;
    bool ok=r.contains("result")&&!r.contains("error");
    unload_result=ok?"Checking cutter and DXC after native unload...":"Native unload error; checking sensors...";
    lv_label_set_text(test_status,unload_result.c_str());
    ws.send_jsonrpc("printer.objects.query",{{"objects",tip_unload::objects()}},[this,token,ok](json& v){
     std::lock_guard<std::mutex> g(lock);
     if(!pending||token!=command_token)return;
     pending=false;ready=false;
     // Preserve any unsaved draft, applied revision and saved JSON.
     unload_result=tip_unload::result(tip_unload::state(v),ok);
     lv_label_set_text(test_status,unload_result.c_str());controls();refresh();
    });
   });
  });
 });
}
void CfsTipLabPanel::confirm(const std::string& title,const std::string& msg,const std::string& script) {
 if(dialog)return;
 static const char* btns[]={"Continue","Cancel",""};
 dialog=lv_msgbox_create(nullptr,title.c_str(),msg.c_str(),btns,false);
 lv_obj_set_width(dialog,570); lv_obj_center(dialog);
 auto* command=new std::string(script);
 lv_obj_set_user_data(dialog,command);
 lv_obj_add_event_cb(dialog,[](lv_event_t* e){
  auto* p=static_cast<CfsTipLabPanel*>(e->user_data); auto* m=lv_event_get_current_target(e);
  auto i=lv_msgbox_get_active_btn(m); if(i==LV_BTNMATRIX_BTN_NONE)return;
  auto* s=static_cast<std::string*>(lv_obj_get_user_data(m)); std::string script=*s; delete s;
  p->dialog=nullptr; lv_msgbox_close(m); p->controls();
  if(i==0)p->execute(script);
 },LV_EVENT_VALUE_CHANGED,this);
 controls();
}
void CfsTipLabPanel::field_editor(int i) {
 if(dialog||(i!=4&&draft.empty()))return;
 editing=i;
 auto editor=tip_keypad::create(panel,i==4?"Test extrusion (20-100 mm)":field_names[i],i==4?std::to_string(purge_mm).c_str():num(draft[step*4+i]).c_str());
 dialog=editor.dialog;edit_input=editor.input;
 lv_obj_add_event_cb(edit_input,[](lv_event_t* e){
  auto* p=static_cast<CfsTipLabPanel*>(e->user_data);
  if(lv_event_get_code(e)==LV_EVENT_READY)p->close_editor(true);
  if(lv_event_get_code(e)==LV_EVENT_CANCEL)p->close_editor(false);
 },LV_EVENT_ALL,this);
 controls();
}
void CfsTipLabPanel::close_editor(bool accept) {
 if(!dialog||editing<0)return;
 if(accept){
  const char* s=lv_textarea_get_text(edit_input); char* end=nullptr; double d=std::strtod(s,&end);
  bool valid=end!=s&&!*end&&std::isfinite(d);
  if(editing==4){
   if(!valid||d<20||d>100||std::floor(d)!=d){lv_textarea_set_text(edit_input,std::to_string(purge_mm).c_str());return;}
   purge_mm=static_cast<int>(d);
   lv_label_set_text(lv_obj_get_child(purge,0),("Extrude "+std::to_string(purge_mm)+" mm").c_str());
  }else{
   if(!valid||d<lo[editing]||d>hi[editing]){
    lv_textarea_set_text(edit_input,num(draft[step*4+editing]).c_str()); return;
   }
   draft[step*4+editing]=d; modified=true;
  }
 }
 auto* old=dialog; dialog=nullptr; editing=-1; lv_obj_del_async(old); paint();
}
void CfsTipLabPanel::event(lv_event_t* e) {
 auto* p=static_cast<CfsTipLabPanel*>(e->user_data); auto* o=lv_event_get_target(e);
 if(o==p->stop){p->ws.loop()->queueInLoop([p](){p->ws.send_jsonrpc("printer.emergency_stop");});return;}
 if(o==p->back){if(!p->pending&&!p->running){p->showing=false; display_sleep::set_panel(display_sleep::TipLab,false); lv_timer_pause(p->timer); lv_obj_add_flag(p->panel,LV_OBJ_FLAG_HIDDEN);}return;}
 if(!p->available||p->pending||p->running||p->dialog||!p->lab_v2)return;
 if(o==p->purge){p->field_editor(4);return;}
 if(o==p->minus_purge||o==p->plus_purge){
  p->purge_mm=std::max(20,std::min(100,p->purge_mm+(o==p->plus_purge?5:-5)));p->paint();return;
 }
 if(o==p->discard){p->load_draft();p->paint();return;}
 if(o==p->slot){p->select_slot_profile();p->paint();p->refresh();return;}
 if(o==p->material) {
  auto n=lv_dropdown_get_selected(o);
  if(!p->modified&&n<p->names.size()){p->profile=p->names[n];p->tested=false;p->load_draft();p->refresh();}
  p->paint();return;
 }
 if(!p->ready)return;
 if(o==p->set_material){
  auto s=selected(p->slot);
  p->confirm("Change slot filament type?",s+" -> "+p->profile+". Confirm the real spool matches. Native assignment resets remaining estimate to 100%. RFID slots stay protected.","CFS_TIP_SET_MATERIAL"+p->args()+" SLOT="+s);
 }else if(o==p->prev&&p->step>0)p->step--;
 else if(o==p->next&&p->step+1<p->draft.size()/4)p->step++;
 else if(o==p->add&&p->draft.size()/4<16){
  // A neutral, slow nonzero retract is only added to the draft.
  size_t at=p->draft.empty()?0:(p->step+1)*4;
  p->draft.insert(p->draft.begin()+at,{-1,600,0,0});p->step=at/4;p->modified=true;
 }else if(o==p->remove&&p->draft.size()>4){
  p->draft.erase(p->draft.begin()+p->step*4,p->draft.begin()+p->step*4+4);p->modified=true;
 }else if(o==p->up&&p->step>0){
  for(int i=0;i<4;i++)std::swap(p->draft[p->step*4+i],p->draft[(p->step-1)*4+i]);
  p->step--;p->modified=true;
 }else if(o==p->down&&p->step+1<p->draft.size()/4){
  for(int i=0;i<4;i++)std::swap(p->draft[p->step*4+i],p->draft[(p->step+1)*4+i]);
  p->step++;p->modified=true;
 }else if(o==p->discard)p->load_draft();
 else if(o==p->apply&&p->modified&&p->draft_rev==p->rev){
  std::string vals;
  for(auto v:p->draft){if(!vals.empty())vals+=","; vals+=num(v);}
  p->execute("CFS_TIP_APPLY"+p->args()+" STEPS="+vals);
 }else if(o==p->save&&!p->modified&&!p->external)
  p->confirm("Save all applied profiles?","Writes the active cache to form_tip.json, backs up the previous file and turns nozzle heat off.","CFS_TIP_SAVE REV="+p->rev);
 else if(o==p->save_tested&&!p->modified&&!p->external&&p->tested&&p->draft_rev==p->rev)
  p->execute("CFS_TIP_SAVE_TESTED"+p->args());
 else if(o==p->cool)p->execute("CFS_TIP_COOL");
 else if(o==p->reload&&!p->modified)
  p->confirm("Reload saved JSON?","Replaces unsaved live changes with the validated disk file.","CFS_TIP_RELOAD REV="+p->rev);
 else if(o==p->undo&&!p->modified&&p->can_undo)
  p->execute("CFS_TIP_UNDO REV="+p->rev);
 else if(o==p->unload)
  p->confirm("Unload current filament?","Uses the native unload and active tip profile for the loaded filament, not the test-slot selection. Preheat first if the profile needs it. Keep hands clear.",tip_unload::COMMAND);
 else if(o==p->test&&!p->modified)
  p->confirm("Run tip test?","Unload first; position nozzle with a clear purge area. Test loads, extrudes "+std::to_string(p->purge_mm)+" mm, unloads and cools. Watch the printer; keep hands clear.","CFS_TIP_TEST"+p->args()+" SLOT="+selected(p->slot)+" PURGE_MM="+std::to_string(p->purge_mm));
 else for(int i=0;i<4;i++)if(o==p->fields[i]){p->field_editor(i);break;}
 p->paint();
}
