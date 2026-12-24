#include "setup_wizard.h"
#include "display_sleep_policy.h"
#include "zoffset_panel.h"
#include <cstdlib>
#include <sstream>
namespace {
void place(lv_obj_t* o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);}
void framed(lv_obj_t* o){
 lv_obj_set_style_bg_color(o,lv_color_hex(0x151b22),0);
 lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
 lv_obj_set_style_border_color(o,lv_color_hex(0x82919e),0);
 lv_obj_set_style_border_width(o,2,0);lv_obj_set_style_radius(o,6,0);
}
void en(lv_obj_t* o,bool b){if(b)lv_obj_clear_state(o,LV_STATE_DISABLED);else lv_obj_add_state(o,LV_STATE_DISABLED);}
std::string selected(lv_obj_t* o){char b[32]={0};lv_dropdown_get_selected_str(o,b,sizeof b);return b;}
}
lv_obj_t* ZOffsetPanel::label(const char* s,int x,int y,int w,int h){
 auto* o=lv_label_create(panel);place(o,x,y,w,h);lv_label_set_text(o,s);
 lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);lv_obj_set_style_text_font(o,&lv_font_montserrat_16,0);return o;
}
lv_obj_t* ZOffsetPanel::button(const char* s,int x,int y,int w,int h){
 auto* o=lv_btn_create(panel);place(o,x,y,w,h);framed(o);
 auto* l=lv_label_create(o);lv_label_set_text(l,s);lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0);lv_obj_center(l);
 lv_obj_add_event_cb(o,click,LV_EVENT_CLICKED,this);return o;
}
lv_obj_t* ZOffsetPanel::dropdown(const char* s,int x,int y,int w,int h){
 auto* o=lv_dropdown_create(panel);place(o,x,y,w,h);framed(o);lv_dropdown_set_options(o,s);
 lv_obj_set_style_text_font(o,&lv_font_montserrat_16,0);
 lv_obj_add_event_cb(o,click,LV_EVENT_VALUE_CHANGED,this);return o;
}
ZOffsetPanel::ZOffsetPanel(KWebSocketClient& w,std::mutex& l):ws(w),lock(l) {
 panel=lv_obj_create(lv_scr_act());place(panel,0,0,800,480);
 lv_obj_set_style_pad_all(panel,0,0);lv_obj_set_style_border_width(panel,0,0);lv_obj_set_style_radius(panel,0,0);
 lv_obj_set_style_bg_color(panel,lv_color_hex(0x08090b),0);lv_obj_set_style_bg_opa(panel,LV_OPA_COVER,0);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);
 auto* title=label("Z Offset  |  Paper Calibration",16,13,450,34);lv_obj_set_style_text_font(title,&lv_font_montserrat_20,0);
 refresh_btn=button("Refresh",470,8,100,40);stop=button("E-STOP",578,8,102,40);
 lv_obj_set_style_bg_color(stop,lv_color_hex(0x812e36),0);back=button("Back",688,8,96,40);
 label("LIVE OFFSET",16,59,244,22);label("SAVED OFFSET",278,59,244,22);label("PAPER CANDIDATE",540,59,244,22);
 live_text=label("--",16,83,244,35);saved_text=label("--",278,83,244,35);candidate_text=label("--",540,83,244,35);
 for(auto* o:{live_text,saved_text,candidate_text}){framed(o);lv_obj_set_style_pad_all(o,6,0);lv_obj_set_style_text_font(o,&lv_font_montserrat_20,0);lv_obj_set_style_text_align(o,LV_TEXT_ALIGN_CENTER,0);}
 label("Gauge (mm)",16,128,170,22);label("Bed (C)",192,128,142,22);label("Nozzle (C)",340,128,142,22);label("Homing / mesh",488,128,296,22);
 std::string opts;for(int i=50;i<=300;i+=5){if(!opts.empty())opts+="\n";opts+=zcal::plain(i/1000.0);}
 paper=dropdown(opts.c_str(),16,150,170,42);lv_dropdown_set_selected(paper,10);
 bed=dropdown("0\n40\n50\n55\n58\n60\n65\n70\n80\n90\n100\n110",192,150,142,42);lv_dropdown_set_selected(bed,4);
 nozzle=dropdown("130\n135\n140\n145\n150",340,150,142,42);lv_dropdown_set_selected(nozzle,2);
 mesh=dropdown("Full native mesh\nHome only",488,150,296,42);
 start=button("Start paper test",16,204,242,48);lv_obj_set_style_bg_color(start,lv_color_hex(0x205b7c),0);
 label("Step (mm)",272,204,116,22);
 step=dropdown("0.005\n0.010\n0.025\n0.050",270,226,118,38);
 up=button("Bed UP / closer",402,204,186,60);down=button("Bed DOWN / farther",596,204,188,60);
 save=button("Save paper offset",16,280,242,50);lv_obj_set_style_bg_color(save,lv_color_hex(0x205b43),0);
 save_live=button("Save live offset",278,280,244,50);lv_obj_set_style_bg_color(save_live,lv_color_hex(0x205b43),0);
 apply=button("Apply saved now",540,280,244,50);
 abort=button("Abort test / cool",16,344,242,48);lv_obj_set_style_bg_color(abort,lv_color_hex(0x665020),0);
 status_text=label("Checking printer and macro pack...",278,339,506,96);
 label("Saved values survive restart. Use KMAX_Z_OFFSET_APPLY in print start.",16,443,768,30);
 timer=lv_timer_create(tick,1100,this);lv_timer_pause(timer);
 lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);controls();
}
zcal::Args ZOffsetPanel::settings()const{
 zcal::Args p;
 p.paper=std::atof(selected(paper).c_str());p.bed=std::atoi(selected(bed).c_str());p.nozzle=std::atoi(selected(nozzle).c_str());
 p.mesh=lv_dropdown_get_selected(mesh)==0;p.step=std::atof(selected(step).c_str());
 p.live=current.live;p.saved=current.saved;p.candidate=current.candidate();return p;
}
void ZOffsetPanel::controls(){
 bool fresh=visible&&current.available&&lv_tick_elaps(last_state)<5000&&ws.isConnected()&&!pending&&!checking&&!verifying&&!uncertain&&!dialog;
 auto p=settings();auto can=[&](zcal::Action a){return fresh&&zcal::allowed(a,current,p);};
 en(start,can(zcal::Action::Start));en(up,can(zcal::Action::Up));en(down,can(zcal::Action::Down));
 en(save,can(zcal::Action::Accept));en(save_live,can(zcal::Action::SaveLive));en(apply,can(zcal::Action::Apply));
 en(abort,can(current.active?zcal::Action::Abort:zcal::Action::Cool));
 for(auto* o:{paper,bed,nozzle,mesh})en(o,fresh&&!current.active);
 en(step,fresh);en(back,!current.active&&!pending&&!checking&&!verifying&&!dialog);en(refresh_btn,!pending&&!checking&&!verifying&&!dialog);
 lv_label_set_text(live_text,(zcal::mm(current.live)+" mm").c_str());
 lv_label_set_text(saved_text,(zcal::mm(current.saved)+" mm").c_str());
 lv_label_set_text(candidate_text,(zcal::mm(current.candidate())+" mm").c_str());
}
void ZOffsetPanel::foreground(){
 visible=true;display_sleep::set_panel(display_sleep::ZOffset,true);current=zcal::Status();message.clear();last_state=0;
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(panel);lv_timer_resume(timer);
 lv_label_set_text(status_text,"Checking native state and macro pack...");controls();refresh();
}
void ZOffsetPanel::hide(){visible=false;display_sleep::set_panel(display_sleep::ZOffset,false);lv_timer_pause(timer);lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);}
void ZOffsetPanel::tick(lv_timer_t* t){
 auto* p=static_cast<ZOffsetPanel*>(t->user_data);
 if(!p->visible)return;
 if((p->pending||p->checking||p->verifying)&&(!p->ws.isConnected()||lv_tick_elaps(p->command_at)>600000)){
  ++p->command_id;p->pending=false;p->checking=false;p->verifying=false;p->uncertain=true;
  p->message="Command result unknown. Inspect printer, then Refresh. Never repeat blindly.";
 }
 p->refresh();p->controls();
}
void ZOffsetPanel::refresh(){
 if(!visible||pending||checking)return;
 if(!ws.isConnected()){current.available=false;lv_label_set_text(status_text,"Printer disconnected. Controls blocked.");controls();return;}
 if(querying&&lv_tick_elaps(query_at)<4000)return;
 querying=true;query_at=lv_tick_get();auto id=++query_id;
 ws.loop()->queueInLoop([this,id](){
  ws.send_jsonrpc("printer.objects.query",{{"objects",zcal::objects()}},[this,id](json& j){
   std::lock_guard<std::mutex> g(lock);if(id!=query_id)return;querying=false;update(j);
  });
 });
}
void ZOffsetPanel::update(const json& j){
 current=zcal::read(j);last_state=lv_tick_get();
 if(verifying){
  if(current.available){
   bool ok=zcal::verified(action,before,current,args);
   message=ok?(action==zcal::Action::Accept||action==zcal::Action::SaveLive?"Saved offset verified in persistent variables.": "Command completed; state verified."):"Readback did not confirm the requested result. Inspect the printer.";
   if(!ok)uncertain=true;
   verifying=false;
  }else if(lv_tick_elaps(command_at)>600000){verifying=false;uncertain=true;message="Could not verify result. Inspect printer and Refresh.";}
 }
 std::string m;
 if(!current.available)m="Paper calibration macro pack unavailable. Install K1 Max Macro Pack and restart Klipper.";
 else if(uncertain)m=message.empty()?"Unconfirmed result. Inspect printer and Refresh.":message;
 else if(verifying)m="Waiting for native state readback...";
 else if(!current.idle)m="Printer or CFS-C busy. Wait until idle.";
 else if(current.active&&!current.position_ok)m="Paper-test position changed. Abort and restart.";
 else if(current.active&&!current.unloaded)m="Filament path occupied. Abort; inspect before movement.";
 else if(!message.empty())m=message;
 else if(current.active)m="Insert the measured gauge. Raise bed in small steps until slight drag. Keep clear of hot nozzle.";
 else if(!current.unloaded)m="Unload filament before starting the paper test.";
 else m="Ready. Remove gauge during homing/mesh. Start test or save verified live offset.";
 lv_label_set_text(status_text,m.c_str());controls();
}
void ZOffsetPanel::request(zcal::Action a,bool confirm){
 auto p=settings();if(!visible||!ws.isConnected()||lv_tick_elaps(last_state)>=5000||!zcal::allowed(a,current,p)||pending||checking||verifying||uncertain||dialog)return;
 if(!confirm){dispatch(a,p);return;}
 action=a;args=p;std::string title,detail;
 if(a==zcal::Action::Start){title="Start Z paper test?";detail="Unload filament and clean nozzle. Remove gauge, clear plate and supervise native homing and heat. Insert gauge only after the test position is reached.";}
 else if(a==zcal::Action::Accept){title="Save paper Z offset?";detail="Confirm the gauge just drags. Save "+zcal::mm(p.candidate)+" mm permanently. Bed retreats and heaters cool.";}
 else if(a==zcal::Action::SaveLive){title="Save live Z offset?";detail="Save verified live offset "+zcal::mm(p.live)+" mm to persistent storage. Replaces the previous saved value; no movement.";}
 else if(a==zcal::Action::Apply){title="Apply saved offset?";detail="Apply "+zcal::mm(p.saved)+" mm now. Printer must be homed at safe Z; this moves the bed.";}
 else {title="Abort paper test?";detail="Discard candidate, retreat when safe, restore previous live offset and cool heaters.";}
 static const char* buttons[]={"Confirm","Cancel",""};
 dialog=lv_msgbox_create(nullptr,title.c_str(),detail.c_str(),buttons,false);
 lv_obj_set_width(dialog,560);lv_obj_center(dialog);
 lv_obj_set_style_text_font(dialog,&lv_font_montserrat_16,0);
 lv_obj_add_event_cb(dialog,[](lv_event_t* e){
  auto* self=static_cast<ZOffsetPanel*>(e->user_data);
  auto* d=lv_event_get_current_target(e);auto i=lv_msgbox_get_active_btn(d);
  if(i==LV_BTNMATRIX_BTN_NONE)return;
  self->dialog=nullptr;lv_msgbox_close(d);
  if(i==0)self->dispatch(self->action,self->args);else self->controls();
 },LV_EVENT_VALUE_CHANGED,this);
 controls();
}
void ZOffsetPanel::dispatch(zcal::Action a,zcal::Args p){
 if(!visible||pending||checking||verifying||uncertain||!ws.isConnected())return;
 // No action is dispatched solely on the cached display state.
 checking=true;current.available=false;command_at=lv_tick_get();
 ++query_id;querying=false;auto id=++command_id;controls();
 lv_label_set_text(status_text,"Checking fresh native printer state...");
 ws.loop()->queueInLoop([this,a,p,id](){
  ws.send_jsonrpc("printer.objects.query",{{"objects",zcal::objects()}},[this,a,p,id](json& q){
   std::lock_guard<std::mutex> g(lock);if(id!=command_id)return;
   checking=false;current=zcal::read(q);last_state=lv_tick_get();
   auto script=zcal::script(a,current,p);
   if(script.empty()||!ws.isConnected()){
    message="Printer state changed or check failed. No command sent.";lv_label_set_text(status_text,message.c_str());controls();return;
   }
   before=current;args=p;action=a;pending=true;command_at=lv_tick_get();message.clear();
   lv_label_set_text(status_text,"Native command running. Please wait; supervise printer.");controls();
   ws.send_jsonrpc("printer.gcode.script",{{"script",script}},[this,id](json& reply){
    std::lock_guard<std::mutex> g2(lock);if(id!=command_id)return;pending=false;
    if(!reply.contains("result")||reply.contains("error")){
     uncertain=true;message="Native command rejected or unconfirmed. Check console, then Refresh.";
    }else{verifying=true;message="Checking command readback...";}
    lv_label_set_text(status_text,message.c_str());controls();refresh();
   });
  });
 });
}
void ZOffsetPanel::click(lv_event_t* e){
 auto* p=static_cast<ZOffsetPanel*>(e->user_data);auto* o=lv_event_get_target(e);
 if(lv_event_get_code(e)==LV_EVENT_VALUE_CHANGED){p->controls();return;}
 if(o==p->stop){
  ++p->command_id;++p->query_id;p->pending=false;p->checking=false;p->verifying=false;p->querying=false;p->uncertain=true;p->current.available=false;
  p->message="Emergency stop requested. Inspect printer and recover before Refresh.";p->controls();
  p->ws.loop()->queueInLoop([p](){p->ws.send_jsonrpc("printer.emergency_stop");});return;
 }
 if(o==p->back){if(!p->current.active&&!p->pending&&!p->checking&&!p->verifying){p->hide();setup_wizard::return_from("zoffset");}return;}
 if(o==p->refresh_btn){if(p->pending||p->checking||p->verifying||p->dialog)return;p->uncertain=false;p->message.clear();p->current.available=false;++p->query_id;p->querying=false;p->refresh();p->controls();return;}
 if(o==p->start)p->request(zcal::Action::Start,true);
 else if(o==p->up)p->request(zcal::Action::Up,false);
 else if(o==p->down)p->request(zcal::Action::Down,false);
 else if(o==p->save)p->request(zcal::Action::Accept,true);
 else if(o==p->save_live)p->request(zcal::Action::SaveLive,true);
 else if(o==p->apply)p->request(zcal::Action::Apply,true);
 else if(o==p->abort)p->request(p->current.active?zcal::Action::Abort:zcal::Action::Cool,p->current.active);
}
