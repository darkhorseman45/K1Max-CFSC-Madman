#include "wipe_guide.h"
#include "display_sleep_policy.h"
#include "tip_lab_keypad.h"
#include <cstdlib>
#include <cerrno>
#include <utility>
void WipeGuide::open(std::function<void(bool)> cb){
 if(panel)return;
 done=std::move(cb);stage=Home;current=expected=left=right=wg::Status();
 pending=owned=unknown=false;step=1;count=3;speed=30;message.clear();++epoch;
 display_sleep::set_panel(display_sleep::WipePurge,true);
 timer=lv_timer_create(tick,500,this);render();
}
void WipeGuide::label(const std::string& t,int x,int y,int w,const lv_font_t* font){
 auto* l=lv_label_create(panel);lv_obj_set_pos(l,x,y);lv_obj_set_width(l,w);lv_label_set_long_mode(l,LV_LABEL_LONG_WRAP);
 lv_obj_set_style_text_font(l,font,0);lv_obj_set_style_text_color(l,lv_color_hex(0xe5f9fc),0);lv_label_set_text(l,t.c_str());
}
void WipeGuide::button(const char* title,Action a,int x,int y,int w,int h,bool disabled){
 auto* b=tip_keypad::button(panel,title,x,y,w,h,a==Capture||a==Save||a==StartHome||a==Installed);
 lv_obj_add_event_cb(b,click,LV_EVENT_CLICKED,this);lv_obj_set_user_data(b,reinterpret_cast<void*>(static_cast<intptr_t>(a)));
 if(disabled||(pending&&a!=Stop)||(unknown&&a!=Close&&a!=Stop&&a!=Recover))lv_obj_add_state(b,LV_STATE_DISABLED);
}
void WipeGuide::render(){
 if(panel){lv_obj_del(panel);panel=nullptr;dialog=entry=nullptr;}
 panel=lv_obj_create(lv_layer_top());lv_obj_remove_style_all(panel);lv_obj_set_size(panel,800,480);lv_obj_center(panel);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);lv_obj_add_flag(panel,LV_OBJ_FLAG_CLICKABLE);
 lv_obj_set_style_bg_color(panel,lv_color_hex(0x10151e),0);lv_obj_set_style_bg_opa(panel,LV_OPA_COVER,0);
 label("SICK FISH BARRACUDA  /  WIPE & PURGE",20,12,610,&lv_font_montserrat_16);
 button("E-STOP",Stop,668,9,112,40);
 const char* titles[]={"Home printer","Attach wipe pad","Set LEFT endpoint","Set RIGHT endpoint","Wipe settings"};
 label(std::to_string(int(stage)+1)+" / 5   "+titles[stage],20,60,760,&lv_font_montserrat_20);
 if(stage==Home){
  label("Remove any model and wipe pad from the plate. Stay at the printer. Home with the bed and nozzle cool.",20,111,755,&lv_font_montserrat_20);
  button("Home printer",StartHome,20,220,370);
 }else if(stage==Place){
  label("Homing finished. Attach the wipe pad securely to the plate. Keep hands clear before pressing Continue. The nozzle and bed must be cool.",20,111,755,&lv_font_montserrat_20);
  button("Pad attached - Continue",Installed,20,222,370);
 }else if(stage==Left||stage==Right){
  label(stage==Left?"Jog X/Y above the pad, then lower Z until the nozzle just contacts the LEFT end. Raise Z to reposition X/Y.":"Jog X to the RIGHT end of the pad at the same Y and contact height.",20,104,755,&lv_font_montserrat_16);
  label("X "+zcal::plain(current.pos[0])+"    Y "+zcal::plain(current.pos[1])+"    Z "+zcal::plain(current.pos[2])+" mm",20,151,755,&lv_font_montserrat_20);
  button("X -",XMinus,20,192,120);button("X +",XPlus,148,192,120);
  if(stage==Left){
   button("Y -",YMinus,284,192,120);button("Y +",YPlus,412,192,120);
   button("Z closer",ZMinus,548,192,112);button("Z away",ZPlus,668,192,112);
  }
  label("Jog step: "+zcal::plain(step)+" mm (Z max 1 mm)",20,252,755,&lv_font_montserrat_16);
  button("10 mm",Step10,20,280,116,42);button("1 mm",Step1,144,280,116,42);button("0.1 mm",Step01,268,280,116,42);
  button(stage==Left?"Save LEFT":"Save RIGHT",Capture,493,280,287,42);
 }else{
  label("Left X "+zcal::plain(left.pos[0])+"   Right X "+zcal::plain(right.pos[0])+"\nY "+zcal::plain(left.pos[1])+"   Contact Z "+zcal::plain(left.pos[2])+" mm",20,112,755,&lv_font_montserrat_20);
  button(("Wipes: "+std::to_string(count)).c_str(),Count,20,204,370,57);
  button(("Speed: "+zcal::plain(speed)+" mm/s").c_str(),Speed,410,204,370,57);
  label("Saves the existing wipe profile. No purge or extrusion is started.",20,277,755,&lv_font_montserrat_16);
  button("Save profile",Save,493,332,287,48);
 }
 label(pending?"Working... stay clear.":message,20,stage==Settings?390:344,755,&lv_font_montserrat_16);
 button("Back / cancel",Close,20,424,245,44);
 if(unknown)button("Restart guide",Recover,280,424,245,44);
}
void WipeGuide::click(lv_event_t* ev){
 auto* p=static_cast<WipeGuide*>(lv_event_get_user_data(ev));
 auto a=static_cast<Action>(reinterpret_cast<intptr_t>(lv_obj_get_user_data(lv_event_get_current_target(ev))));
 p->act(a);
}
void WipeGuide::tick(lv_timer_t* t){
 auto* p=static_cast<WipeGuide*>(t->user_data);
 if(p->pending&&(!p->ws.isConnected()||lv_tick_elaps(p->started)>180000)){
  ++p->epoch;p->fail("Connection or command result lost. Inspect the printer before restarting.",true);
 }
}
void WipeGuide::fail(const std::string& why,bool uncertain){
 pending=false;unknown=uncertain;message=why;render();
}
void WipeGuide::fresh(std::function<void(const wg::Status&)> cb){
 if(!ws.isConnected()){fail("Printer disconnected.",owned);return;}
 pending=true;started=lv_tick_get();auto id=++epoch;render();
 ws.loop()->queueInLoop([this,id,cb](){
  ws.send_jsonrpc("printer.objects.query",{{"objects",wg::objects()}},[this,id,cb](json& j){
   std::lock_guard<std::mutex> g(lock);if(id!=epoch||!panel)return;
   pending=false;
   try{current=wg::read(j,owned);}catch(...){fail("Position query failed.",owned);return;}
   if(!current.valid){fail("Printer busy or wipe macro pack unavailable.",owned);return;}
   cb(current);
  });
 });
}
void WipeGuide::run(const std::string& script,std::function<void(const wg::Status&)> cb){
 if(script.empty()){fail("Move outside allowed path or invalid profile.",false);return;}
 pending=true;started=lv_tick_get();auto id=++epoch;render();
 ws.loop()->queueInLoop([this,id,script,cb](){
  ws.send_jsonrpc("printer.gcode.script",{{"script",script}},[this,id,cb](json& reply){
   std::lock_guard<std::mutex> g(lock);if(id!=epoch||!panel)return;
   if(!reply.contains("result")||reply.contains("error")){fail("Command failed. Inspect before restarting the guide.",true);return;}
   fresh(cb);
  });
 });
}
void WipeGuide::lift_after_home(const wg::Status& s){
 if(!s.profile.homed||!wg::at(s,2,wg::clearance)){fail("Homing or clearance could not be verified.",true);return;}
 auto ready=[this](const wg::Status& after){
  if(!after.profile.homed||after.pos[2]<wg::clearance-.001){fail("Clearance not verified.",true);return;}
  if(!wg::calibrated(after)){
   if(!zcal::valid_offset(after.profile.saved_z)){fail("Saved Z offset is invalid.",true);return;}
   run("_KMAX_IDLE\nKMAX_Z_OFFSET_APPLY\nM400",[this](const wg::Status& v){
    if(!v.profile.homed||!wg::calibrated(v)||v.pos[2]<wg::clearance-.001){fail("Saved Z offset could not be applied.",true);return;}
    expected=v;stage=Place;message.clear();render();
   });return;
  }
  expected=after;stage=Place;message.clear();render();
 };
 if(zcal::same(s.pos[2],wg::clearance))ready(s);
 else run(wg::move(2,wg::clearance),ready);
}
void WipeGuide::act(Action a){
 if(a==Stop){
  ++epoch;pending=false;unknown=true;message="Emergency stop requested. Inspect and recover printer.";
  ws.loop()->queueInLoop([this](){ws.send_jsonrpc("printer.emergency_stop");});render();return;
 }
 if(pending||dialog)return;
 if(a==Close){finish(false);return;}
 if(a==Recover){owned=false;unknown=false;stage=Home;message="Clear the plate and remove pad before homing again.";render();return;}
 if(unknown)return;
 if(a==Step10||a==Step1||a==Step01){step=a==Step10?10:a==Step1?1:.1;render();return;}
 if(a==Count||a==Speed){edit(a==Count);return;}
 fresh([this,a](const wg::Status& s){
  if(a==StartHome){
   if(!s.initial_idle||!s.cold){fail("Wait for idle and cool nozzle/bed (heaters off).",false);return;}
   if(s.profile.has_wipe){count=int(s.profile.wipe[4]);speed=s.profile.wipe[5];}
   owned=true;run("_KMAX_IDLE\nG28 X Y Z\nM400",[this](const wg::Status& v){lift_after_home(v);});return;
  }
  if(!wg::matching_pos(s,expected)){fail("Position or coordinate frame changed. Restart guide.",true);return;}
  if(!s.cold){fail("Wait for the nozzle and bed to cool, then continue.",false);return;}
  if(a==Installed){stage=Left;message.clear();render();return;}
  if(a==Capture&&stage==Left){
   if(!wg::left_ok(s)){fail("Set a reachable LEFT contact point (Z 0.05-30 mm).",false);return;}
   left=s;stage=Right;message.clear();render();return;
  }
  if(a==Capture&&stage==Right){
   if(!wg::right_ok(s,left)){fail("RIGHT must be 1-150 mm to the right of LEFT, at the same Y and Z.",false);return;}
   right=s;run(wg::move(2,wg::clearance),[this](const wg::Status& v){
    if(!wg::matching_frame(v,right)||!zcal::same(v.pos[0],right.pos[0])||!zcal::same(v.pos[1],right.pos[1])||!zcal::same(v.pos[2],wg::clearance)){fail("Post-capture lift not verified.",true);return;}
    expected=v;stage=Settings;message.clear();render();
   });return;
  }
  if(a==Save&&stage==Settings){
   auto v=wg::values(left,right,count,speed);
   auto script=wp::script(wp::Kind::Wipe,wp::Action::Save,s.profile,v);
   if(script.empty()){fail("Invalid wipe count, speed or travel. Check settings.",false);return;}
   run(script,[this,v](const wg::Status& r){
    if(!r.profile.has_wipe||!wp::same(wp::Kind::Wipe,r.profile.wipe,v)){fail("Save readback did not match. Verify before retrying.",true);return;}
    finish(true);
   });return;
  }
  if(a>=XMinus&&a<=ZPlus&&(stage==Left||stage==Right)){
   int axis=(int(a)-int(XMinus))/2;
   double d=(axis==2?std::min(step,1.):step)*(int(a)%2==int(XMinus)%2?-1:1);
   auto script=wg::jog(s,stage==Right,left.pos[0],axis,d);
   if(script.empty()){fail("Jog rejected: travel limit or lift to 35 mm before adjusting X/Y.",false);return;}
   auto target=s;target.pos[axis]=std::round((s.pos[axis]+d)*1000)/1000;
   run(script,[this,target](const wg::Status& r){
    if(!wg::matching_pos(r,target)){fail("Jog readback differs from requested position.",true);return;}
    expected=r;message.clear();render();
   });return;
  }
  fail("Action not available.",false);
 });
}
void WipeGuide::edit(bool n){
 edit_count=n;
 auto e=tip_keypad::create(panel,n?"Number of wipes (1-20)":"Wipe speed (mm/s, 1-200)",n?std::to_string(count).c_str():zcal::plain(speed).c_str());
 dialog=e.dialog;entry=e.input;
 lv_obj_add_event_cb(entry,[](lv_event_t* ev){
  auto* p=static_cast<WipeGuide*>(lv_event_get_user_data(ev));auto ec=lv_event_get_code(ev);
  if(ec!=LV_EVENT_CANCEL&&ec!=LV_EVENT_READY)return;
  if(ec==LV_EVENT_READY){
   const char* t=lv_textarea_get_text(p->entry);char* end=nullptr;errno=0;double v=std::strtod(t,&end);
   if(end==t||*end||errno||!zcal::in(v,1,p->edit_count?20:200)||(p->edit_count&&v!=std::floor(v)))return;
   if(p->edit_count)p->count=int(v);else p->speed=std::round(v*1000)/1000;
  }
  auto* old=p->dialog;p->dialog=p->entry=nullptr;lv_obj_del_async(old);
  // Repaint after keypad events complete.
  lv_async_call([](void* data){auto* q=static_cast<WipeGuide*>(data);if(q->panel)q->render();},p);
 },LV_EVENT_ALL,this);
}
void WipeGuide::finish(bool saved){
 ++epoch;pending=false;owned=false;
 if(timer){lv_timer_del(timer);timer=nullptr;}
 if(panel){lv_obj_del(panel);panel=nullptr;dialog=entry=nullptr;}
 display_sleep::set_panel(display_sleep::WipePurge,false);
 auto cb=std::move(done);if(cb)cb(saved);
}
