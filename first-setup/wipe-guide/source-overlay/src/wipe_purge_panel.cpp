#include "wipe_purge_panel.h"
#include "setup_wizard.h"
#include "display_sleep_policy.h"
#include "tip_lab_keypad.h"
#include "madman_style.h"
#include <cstdlib>
#include <cerrno>
LV_IMG_DECLARE(madman_poop);
namespace {
const char* wipe_names[]={"Left X (mm)","Right X (mm)","Wipe Y (mm)","Contact Z (mm)","R-to-L wipes","Speed (mm/s)","Clearance Z (mm)"};
const char* purge_names[]={"Start X (mm)","End X (mm)","Start Y (mm)","Line Z (mm)","Passes","Y step (mm)","Total E (mm)","Speed (mm/s)","Retract E (mm)","Exit Z (mm)"};
void frame(lv_obj_t* o,uint32_t c){madman::action(o,c);lv_obj_set_style_border_width(o,2,0);}
void enable(lv_obj_t* o,bool b){if(b)lv_obj_clear_state(o,LV_STATE_DISABLED);else lv_obj_add_state(o,LV_STATE_DISABLED);}
void place(lv_obj_t* o,int x,int y,int w,int h){tip_keypad::place(o,x,y,w,h);}
}
lv_obj_t* WipePurgePanel::label(const char* t,int x,int y,int w,int h){
 auto* o=lv_label_create(panel);place(o,x,y,w,h);lv_label_set_text(o,t);lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);
 lv_obj_set_style_text_font(o,&lv_font_montserrat_16,0);lv_obj_set_style_text_color(o,lv_color_hex(madman::TEXT),0);return o;
}
lv_obj_t* WipePurgePanel::button(const char* t,int x,int y,int w,int h,uint32_t c){
 auto* o=lv_btn_create(panel);place(o,x,y,w,h);frame(o,c);lv_obj_set_style_pad_all(o,0,0);
 auto* l=lv_label_create(o);lv_label_set_text(l,t);lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0);lv_obj_center(l);
 lv_obj_add_event_cb(o,click,LV_EVENT_CLICKED,this);return o;
}
WipePurgePanel::WipePurgePanel(KWebSocketClient& w,std::mutex& l):ws(w),lock(l),guide(w,l){
 panel=lv_obj_create(lv_scr_act());place(panel,0,0,800,480);
 lv_obj_set_style_pad_all(panel,0,0);lv_obj_set_style_radius(panel,0,0);lv_obj_set_style_border_width(panel,0,0);
 lv_obj_set_style_bg_color(panel,lv_color_hex(madman::BLACK),0);lv_obj_set_style_bg_opa(panel,LV_OPA_COVER,0);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);
 auto* mascot=lv_img_create(panel);lv_img_set_src(mascot,&madman_poop);lv_obj_set_style_img_recolor_opa(mascot,LV_OPA_TRANSP,0);lv_obj_align(mascot,LV_ALIGN_TOP_LEFT,8,4);
 auto* title=label("Wipe & Purge",88,9,210,30);lv_obj_set_style_text_font(title,&lv_font_montserrat_20,0);
 label("Start-of-print settings",88,39,212,24);
 guide_btn=button("Guided wipe",310,12,154,44,madman::BLUE);
 setup_wizard::tool("wipe-guide",[this](const std::string&){
  guide.open([](bool saved){setup_wizard::return_from_wipe(saved);});
 });
 refresh_btn=button("Reload",466,12,100,44);stop=button("E-STOP",574,12,104,44,madman::RED);back=button("Back",686,12,100,44);
 wipe=button("Nozzle wipe",12,78,378,43,madman::BLUE);purge=button("Prime / purge",400,78,388,43);
 heading=label("",14,128,770,23);
 for(int i=0;i<10;i++){
  int x=12+(i%2)*394,y=154+(i/2)*42;
  fields[i]=button("",x,y,382,38);
  names[i]=lv_obj_get_child(fields[i],0);lv_obj_align(names[i],LV_ALIGN_LEFT_MID,10,0);
  values[i]=lv_label_create(fields[i]);lv_obj_set_style_text_font(values[i],&lv_font_montserrat_16,0);
  lv_obj_set_style_text_color(values[i],lv_color_hex(madman::SELECTED),0);lv_obj_align(values[i],LV_ALIGN_RIGHT_MID,-12,0);
 }
 summary=label("",14,369,772,20);
 status=label("Checking printer...",14,393,772,40);
 save=button("Save profile",12,435,248,39,madman::GREEN);
 preview=button("Preview path",268,435,256,39,madman::BLUE);
 test=button("Run test",532,435,256,39,madman::AMBER);
 timer=lv_timer_create(tick,1100,this);lv_timer_pause(timer);lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);paint();controls();
}
void WipePurgePanel::paint(){
 int n=wp::count(kind);
 for(int i=0;i<10;i++){
  if(i>=n){lv_obj_add_flag(fields[i],LV_OBJ_FLAG_HIDDEN);continue;}
  lv_obj_clear_flag(fields[i],LV_OBJ_FLAG_HIDDEN);
  lv_label_set_text(names[i],(kind==wp::Kind::Wipe?wipe_names:purge_names)[i]);
  const auto v=draft()[i];
  std::string txt=!std::isfinite(v)?"Set…":i==4?std::to_string(static_cast<int>(v)):zcal::plain(v);
  lv_label_set_text(values[i],txt.c_str());lv_obj_align(values[i],LV_ALIGN_RIGHT_MID,-12,0);
 }
 lv_obj_set_style_bg_color(wipe,lv_color_hex(kind==wp::Kind::Wipe?madman::BLUE:madman::PANEL),0);
 lv_obj_set_style_bg_color(purge,lv_color_hex(kind==wp::Kind::Purge?madman::BLUE:madman::PANEL),0);
 bool configured=kind==wp::Kind::Wipe?current.has_wipe:current.has_purge;
 lv_label_set_text(heading,dirty[index()]?"UNSAVED EDITS - Save to use on next print":configured?"SAVED PROFILE - ready for slicer start macro":"NOT CONFIGURED - enter your own coordinates");
 std::string s=kind==wp::Kind::Wipe?"KMAX_START_WIPE  |  Right to left; returns between wipes":"KMAX_START_PURGE  |  Alternating passes; total E split evenly";
 if(std::isfinite(current.live))s+="  |  Z "+zcal::mm(current.live);
 lv_label_set_text(summary,s.c_str());
}
void WipePurgePanel::controls(){
 bool busy=pending||checking||verifying||dialog;
 bool fresh=visible&&current.available&&lv_tick_elaps(last_state)<5000&&ws.isConnected()&&!busy&&!uncertain;
 for(auto* o:fields)enable(o,!busy);
 enable(guide_btn,!busy&&ws.isConnected());enable(wipe,!busy);enable(purge,!busy);enable(back,!busy);enable(refresh_btn,!busy);
 enable(save,fresh&&wp::allowed(kind,wp::Action::Save,current,draft()));
 enable(preview,fresh&&wp::allowed(kind,wp::Action::Preview,current,draft()));
 enable(test,fresh&&wp::allowed(kind,wp::Action::Test,current,draft()));
}
void WipePurgePanel::foreground(){
 visible=true;current=wp::Status();message.clear();last_state=0;loaded[0]=loaded[1]=false;
 display_sleep::set_panel(display_sleep::WipePurge,true);lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(panel);lv_timer_resume(timer);
 lv_label_set_text(status,"Checking printer and stored profiles...");controls();refresh();
}
void WipePurgePanel::hide(){visible=false;++query_id;querying=false;display_sleep::set_panel(display_sleep::WipePurge,false);lv_timer_pause(timer);lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);}
void WipePurgePanel::tick(lv_timer_t* t){
 auto* p=static_cast<WipePurgePanel*>(t->user_data);if(!p->visible)return;
 if((p->pending||p->checking||p->verifying)&&(!p->ws.isConnected()||lv_tick_elaps(p->command_at)>600000)){
  ++p->command_id;p->pending=p->checking=p->verifying=false;p->uncertain=true;p->message="Result unknown. Inspect printer, then Reload. Do not repeat blindly.";
 }
 p->refresh();p->controls();
}
void WipePurgePanel::refresh(){
 if(!visible||pending||checking)return;
 if(!ws.isConnected()){current.available=false;lv_label_set_text(status,"Printer disconnected.");controls();return;}
 if(querying&&lv_tick_elaps(query_at)<4000)return;
 querying=true;query_at=lv_tick_get();auto id=++query_id;
 ws.loop()->queueInLoop([this,id](){
  ws.send_jsonrpc("printer.objects.query",{{"objects",wp::objects()}},[this,id](json& j){
   std::lock_guard<std::mutex> g(lock);if(id!=query_id)return;querying=false;update(j);
  });
 });
}
void WipePurgePanel::update(const json& j){
 current=wp::read(j);last_state=lv_tick_get();
 if(verifying&&current.available){
  bool ok=action!=wp::Action::Save||((index()==0?current.has_wipe:current.has_purge)&&wp::same(kind,requested,index()==0?current.wipe:current.purge));
  if(ok&&action==wp::Action::Save){dirty[index()]=false;draft()=requested;}
  message=ok?(action==wp::Action::Save?"Saved and verified. Next print uses these settings.":"Command completed. Verify the physical result before saving."):"Save readback mismatch. Inspect printer and Reload.";
  uncertain=!ok;verifying=false;
 }
 if(current.available){
  for(int i=0;i<2;i++)if(!loaded[i]||!dirty[i]){
   if(!dirty[i])drafts[i]=(i==0?current.wipe:current.purge);
   loaded[i]=true;
  }
 }
 std::string m;
 if(!current.available)m="Wipe/purge macro pack unavailable. Install U8 and restart Klipper.";
 else if(uncertain||!message.empty())m=message;
 else if(!current.idle)m="Printer / CFS-C busy. Wait for idle.";
 else if(!wp::valid(kind,draft()))m="Enter valid coordinates, count, speed and clearance (see guide).";
 else if(!wp::within(kind,current,draft()))m="Coordinates outside live machine limits or readback unavailable.";
 else if(!current.homed)m="Home printer before Preview or Test. Saving does not move.";
 else if(std::isfinite(current.saved_z)&&!zcal::same(current.live,current.saved_z))m="Apply saved Z offset from Z Offset panel before motion tests.";
 else if(kind==wp::Kind::Purge&&!current.hot)m="Preview cold; heat nozzle to filament's print temperature for Test.";
 else m="Preview at clearance first. Check actual wiper height / path before testing.";
 lv_label_set_text(status,m.c_str());paint();controls();
}
void WipePurgePanel::edit(int i){
 if(dialog||pending||checking||verifying||i>=wp::count(kind))return;
 editing=i;double v=draft()[i];std::string t=std::isfinite(v)?zcal::plain(v):"";
 auto e=tip_keypad::create(panel,(kind==wp::Kind::Wipe?wipe_names:purge_names)[i],t.c_str());dialog=e.dialog;entry=e.input;
 lv_obj_add_event_cb(entry,[](lv_event_t* ev){
  auto* p=static_cast<WipePurgePanel*>(ev->user_data);
  if(lv_event_get_code(ev)==LV_EVENT_READY)p->finish_edit(true);
  if(lv_event_get_code(ev)==LV_EVENT_CANCEL)p->finish_edit(false);
 },LV_EVENT_ALL,this);controls();
}
void WipePurgePanel::finish_edit(bool accept){
 if(!dialog||editing<0)return;
 if(accept){
  auto s=lv_textarea_get_text(entry);char* end=nullptr;errno=0;double v=std::strtod(s,&end);
  if(end==s||*end||errno||!std::isfinite(v)||std::fabs(v)>10000||(editing==4&&v!=std::floor(v)))return;
  draft()[editing]=std::round(v*1000)/1000;dirty[index()]=true;message.clear();
 }
 auto* old=dialog;dialog=nullptr;entry=nullptr;editing=-1;lv_obj_del_async(old);paint();controls();
}
void WipePurgePanel::request(wp::Action a){
 if(dialog||pending||checking||verifying||uncertain||!ws.isConnected()||lv_tick_elaps(last_state)>=5000||!wp::allowed(kind,a,current,draft()))return;
 action=a;requested=draft();
 const char* title=a==wp::Action::Save?"Save printer profile?":a==wp::Action::Preview?"Preview motion path?":"Run physical test?";
 const char* detail=a==wp::Action::Save?"Save these settings permanently. Verify the fixture and working height before using in a print. No motion now.":
 a==wp::Action::Preview?"Moves at clearance above the path. No contact or extrusion. Ensure fixture, clips and bed are clear. Preview does not verify Z height.":
 kind==wp::Kind::Wipe?"Moves at entered contact height and speed. Confirm wiper placement, correct Z offset and clear path. Supervise at printer.":
 "Extrudes hot filament along entered path. Confirm clear bed, correct Z offset, material temperature and loaded filament. Supervise at printer.";
 static const char* buttons[]={"Confirm","Cancel",""};
 dialog=lv_msgbox_create(nullptr,title,detail,buttons,false);lv_obj_set_width(dialog,600);lv_obj_center(dialog);
 lv_obj_set_style_text_font(dialog,&lv_font_montserrat_16,0);
 lv_obj_add_event_cb(dialog,[](lv_event_t* e){
  auto* p=static_cast<WipePurgePanel*>(e->user_data);auto* d=lv_event_get_current_target(e);auto i=lv_msgbox_get_active_btn(d);
  if(i==LV_BTNMATRIX_BTN_NONE)return;
  p->dialog=nullptr;lv_msgbox_close(d);
  if(i==0)p->dispatch(p->action,p->requested);else p->controls();
 },LV_EVENT_VALUE_CHANGED,this);controls();
}
void WipePurgePanel::dispatch(wp::Action a,wp::Values v){
 if(!visible||pending||checking||verifying||uncertain||!ws.isConnected())return;
 checking=true;command_at=lv_tick_get();++query_id;querying=false;auto id=++command_id;auto k=kind;controls();
 lv_label_set_text(status,"Checking fresh native printer state...");
 ws.loop()->queueInLoop([this,a,k,v,id](){
  ws.send_jsonrpc("printer.objects.query",{{"objects",wp::objects()}},[this,a,k,v,id](json& q){
   std::lock_guard<std::mutex> guard(lock);if(id!=command_id)return;checking=false;
   current=wp::read(q);last_state=lv_tick_get();auto script=wp::script(k,a,current,v);
   if(script.empty()||!ws.isConnected()){message="Printer state changed or invalid settings. No command sent.";lv_label_set_text(status,message.c_str());controls();return;}
   action=a;requested=v;pending=true;command_at=lv_tick_get();message.clear();
   lv_label_set_text(status,"Command running. Stay at printer for motion tests.");controls();
   ws.send_jsonrpc("printer.gcode.script",{{"script",script}},[this,id](json& reply){
    std::lock_guard<std::mutex> guard2(lock);if(id!=command_id)return;pending=false;
    if(!reply.contains("result")||reply.contains("error")){uncertain=true;message="Command rejected or uncertain. Check console; inspect and Reload.";}
    else{verifying=true;message="Checking printer readback...";}
    lv_label_set_text(status,message.c_str());controls();refresh();
   });
  });
 });
}
void WipePurgePanel::click(lv_event_t* e){
 auto* p=static_cast<WipePurgePanel*>(e->user_data);auto* o=lv_event_get_current_target(e);
 if(o==p->stop){
  ++p->command_id;++p->query_id;p->pending=p->checking=p->verifying=p->querying=false;p->uncertain=true;p->current.available=false;
  p->message="Emergency stop requested. Inspect and recover before Reload.";lv_label_set_text(p->status,p->message.c_str());p->controls();
  p->ws.loop()->queueInLoop([p](){p->ws.send_jsonrpc("printer.emergency_stop");});return;
 }
 if(p->pending||p->checking||p->verifying||p->dialog)return;
 if(o==p->back){p->hide();return;}
 if(o==p->guide_btn){p->hide();p->guide.open([p](bool saved){if(saved){p->dirty[0]=false;p->kind=wp::Kind::Wipe;}p->foreground();});return;}
 if(o==p->refresh_btn){p->dirty[p->index()]=false;p->loaded[p->index()]=false;p->uncertain=false;p->message.clear();++p->query_id;p->querying=false;p->current.available=false;p->refresh();p->controls();return;}
 if(o==p->wipe||o==p->purge){p->kind=o==p->wipe?wp::Kind::Wipe:wp::Kind::Purge;p->message.clear();p->paint();p->controls();return;}
 if(o==p->save)p->request(wp::Action::Save);
 else if(o==p->preview)p->request(wp::Action::Preview);
 else if(o==p->test)p->request(wp::Action::Test);
 else for(int i=0;i<wp::count(p->kind);i++)if(o==p->fields[i])p->edit(i);
}

