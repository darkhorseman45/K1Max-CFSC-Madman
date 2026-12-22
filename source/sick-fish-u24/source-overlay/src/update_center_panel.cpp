#include "update_center_panel.h"
#include "madman_style.h"
#include "display_sleep_policy.h"
#include "tip_lab_keypad.h"
#include <fstream>
#include <sstream>
#include <spawn.h>
#include <sys/wait.h>
#include <unistd.h>
#include <cerrno>
#include <cstring>
extern char **environ;
LV_IMG_DECLARE(madman_brain);
namespace {
#ifndef MADMAN_UPDATE_WORKER
#define MADMAN_UPDATE_WORKER "/usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/update-center.py"
#endif
#ifndef MADMAN_UPDATE_STATUS
#define MADMAN_UPDATE_STATUS "/tmp/guppy-update-center/status.json"
#endif
constexpr const char* worker=MADMAN_UPDATE_WORKER;
constexpr const char* state=MADMAN_UPDATE_STATUS;
void place(lv_obj_t* o,int x,int y,int w,int h){tip_keypad::place(o,x,y,w,h);}
void frame(lv_obj_t* o,uint32_t c){madman::action(o,c);lv_obj_set_style_border_width(o,2,0);}
void en(lv_obj_t* o,bool b){if(b)lv_obj_clear_state(o,LV_STATE_DISABLED);else lv_obj_add_state(o,LV_STATE_DISABLED);}
std::string str(const nlohmann::json& j,const char* key,const char* fallback="--"){
 auto i=j.find(key);return i!=j.end()&&i->is_string()?i->get<std::string>():fallback;
}
bool flag(const nlohmann::json& j,const char* key){auto i=j.find(key);return i!=j.end()&&*i==true;}
}
lv_obj_t* UpdateCenterPanel::label(const char* t,int x,int y,int w,int h){
 auto* o=lv_label_create(panel);place(o,x,y,w,h);lv_label_set_text(o,t);lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);
 lv_obj_set_style_text_font(o,&lv_font_montserrat_16,0);lv_obj_set_style_text_color(o,lv_color_hex(madman::TEXT),0);return o;
}
lv_obj_t* UpdateCenterPanel::button(const char* t,int x,int y,int w,int h,uint32_t c){
 auto* o=lv_btn_create(panel);place(o,x,y,w,h);frame(o,c);lv_obj_set_style_pad_all(o,0,0);
 auto* l=lv_label_create(o);lv_label_set_text(l,t);lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0);lv_obj_center(l);
 lv_obj_add_event_cb(o,click,LV_EVENT_CLICKED,this);return o;
}
UpdateCenterPanel::UpdateCenterPanel(){
 panel=lv_obj_create(lv_scr_act());place(panel,0,0,800,480);
 lv_obj_set_style_pad_all(panel,0,0);lv_obj_set_style_radius(panel,0,0);lv_obj_set_style_border_width(panel,0,0);
 lv_obj_set_style_bg_color(panel,lv_color_hex(madman::BLACK),0);lv_obj_set_style_bg_opa(panel,LV_OPA_COVER,0);lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);
 auto* mascot=lv_img_create(panel);lv_img_set_src(mascot,&madman_brain);lv_obj_set_style_img_recolor_opa(mascot,LV_OPA_TRANSP,0);lv_obj_align(mascot,LV_ALIGN_TOP_LEFT,8,3);
 auto* title=label("Alliance Electronics Update Center",88,10,430,28);lv_obj_set_style_text_font(title,&lv_font_montserrat_20,0);
 label("Firmware-safe software updates",88,39,430,23);
 check=button("Check updates",544,12,138,44,madman::BLUE);back=button("Back",690,12,98,44,madman::PANEL);
 const char* headings[]={"Fluidd web interface","Moonraker / printer API","Alliance Electronics software"};
 for(int i=0;i<3;i++){
  int y=76+i*81;
  auto* row=lv_obj_create(panel);place(row,12,y,776,75);frame(row,madman::PANEL);lv_obj_set_style_pad_all(row,0,0);lv_obj_clear_flag(row,LV_OBJ_FLAG_SCROLLABLE);
  auto* h=label(headings[i],24,y+7,535,24);lv_obj_set_style_text_font(h,&lv_font_montserrat_20,0);
  installed[i]=label("Installed: --",24,y+32,548,21);
  latest[i]=label("Available: --",24,y+52,548,21);lv_obj_set_style_text_color(latest[i],lv_color_hex(madman::SELECTED),0);
 }
 fluidd=button("Update Fluidd",578,90,198,47,madman::GREEN);
 moon=button("Update API",578,171,198,47,madman::GREEN);
 madman=button("Install update",578,252,198,47,madman::BLUE);
 patchinfo=label("Barracuda web patches: checking...",16,324,768,22);
 repo=label("GitHub: darkhorseman45/K1Max-CFSC-Madman",16,348,768,22);
 lv_obj_set_style_text_color(repo,lv_color_hex(madman::MUTED),0);
 status=label("Ready.",16,374,768,59);
 repair=button("Repair Fluidd patches",12,437,380,38,madman::AMBER);
 rollback=button("Rollback Fluidd",400,437,388,38,madman::PANEL);
 timer=lv_timer_create(tick,600,this);lv_timer_pause(timer);lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);controls();
}
void UpdateCenterPanel::foreground(){
 visible=true;display_sleep::set_panel(display_sleep::UpdateCenter,true);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(panel);lv_timer_resume(timer);refresh();
 if(child<0)launch("inspect");
}
void UpdateCenterPanel::close(){
 visible=false;display_sleep::set_panel(display_sleep::UpdateCenter,false);lv_timer_pause(timer);lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);
}
void UpdateCenterPanel::tick(lv_timer_t* t){static_cast<UpdateCenterPanel*>(t->user_data)->refresh();}
void UpdateCenterPanel::controls(){
 bool busy=child>=0||dialog;
 en(check,!busy);en(back,!busy);en(fluidd,!busy&&flag(snapshot,"can_fluidd"));
 en(moon,!busy&&flag(snapshot,"can_moon"));en(madman,!busy&&flag(snapshot,"can_madman"));
 en(repair,!busy&&str(snapshot,"fluidd_installed","Unknown")!="Unknown");en(rollback,!busy&&flag(snapshot,"can_rollback"));
 auto* text=lv_obj_get_child(moon,0);lv_label_set_text(text,str(snapshot,"moon_mode")=="native"?"Firmware managed":"Update API");
}
void UpdateCenterPanel::refresh(){
 if(!visible)return;
 if(child>=0){int stat=0;auto n=waitpid(child,&stat,WNOHANG);
  if(n==child||(n<0&&errno==ECHILD)){child=-1;failed=(n<0||!WIFEXITED(stat)||WEXITSTATUS(stat)!=0);}
 }
 try{
  std::ifstream f(state,std::ios::binary);if(f){std::string body;char buf[8192];f.read(buf,sizeof buf);body.assign(buf,f.gcount());if(body.size()<sizeof buf){auto next=Json::parse(body);if(next.is_object())snapshot=next;}}
 }catch(...){}
 const char* in[]={"fluidd_installed","moon_installed","madman_installed"};
 const char* av[]={"fluidd_latest","moon_latest","madman_latest"};
 for(int i=0;i<3;i++){
  auto a="Installed: "+str(snapshot,in[i]);lv_label_set_text(installed[i],a.c_str());
  auto b=std::string(i==1?"Upstream: ":"Available: ")+str(snapshot,av[i],"Check updates");lv_label_set_text(latest[i],b.c_str());
 }
 auto p=str(snapshot,"patch_state","Barracuda integration: unknown")+" | "+str(snapshot,"bridge_state","Bridge: unknown");
 lv_label_set_text(patchinfo,p.c_str());
 auto m=str(snapshot,"message","Ready. Check for updates.");
 if(failed&&flag(snapshot,"busy"))m="Worker interrupted. Check updates or rollback before retrying.";
 if(!message.empty())m=message;
 lv_label_set_text(status,m.c_str());controls();
}
void UpdateCenterPanel::launch(const std::string& act,const std::string& arg){
 if(child>=0)return;
 if(access(worker,R_OK)!=0){message="Update helper missing. Install complete U9 package.";refresh();return;}
 failed=false;message.clear();
 const char* python="/usr/bin/python3";const char* flag="-B";
 // Only fixed actions are generated by this panel; no shell or arbitrary commands.
 char* argv[]={const_cast<char*>(python),const_cast<char*>(flag),const_cast<char*>(worker),
   const_cast<char*>(act.c_str()),arg.empty()?nullptr:const_cast<char*>(arg.c_str()),nullptr};
 pid_t pid=0;int rc=posix_spawn(&pid,python,nullptr,nullptr,argv,environ);
 if(rc){message=std::string("Unable to start update worker: ")+std::strerror(rc);refresh();return;}
 child=pid;lv_label_set_text(status,"Starting local update worker...");controls();
}
void UpdateCenterPanel::confirm(const std::string& act,const std::string& arg,const char* title,const char* body){
 if(child>=0||dialog)return;
 pending_action=act;pending_arg=arg;
 static const char* buttons[]={"Confirm","Cancel",""};
 dialog=lv_msgbox_create(nullptr,title,body,buttons,false);lv_obj_set_width(dialog,600);lv_obj_center(dialog);lv_obj_set_style_text_font(dialog,&lv_font_montserrat_16,0);
 lv_obj_add_event_cb(dialog,[](lv_event_t* e){
  auto* p=static_cast<UpdateCenterPanel*>(e->user_data);auto* d=lv_event_get_current_target(e);auto i=lv_msgbox_get_active_btn(d);if(i==LV_BTNMATRIX_BTN_NONE)return;
  p->dialog=nullptr;lv_msgbox_close(d);if(i==0)p->launch(p->pending_action,p->pending_arg);else p->controls();
 },LV_EVENT_VALUE_CHANGED,this);controls();
}
void UpdateCenterPanel::click(lv_event_t* e){
 auto* p=static_cast<UpdateCenterPanel*>(e->user_data);auto* o=lv_event_get_current_target(e);
 if(p->child>=0||p->dialog)return;
 if(o==p->back)p->close();
 else if(o==p->check)p->launch("check");
 else if(o==p->fluidd&&flag(p->snapshot,"can_fluidd")){
  auto tag=str(p->snapshot,"fluidd_latest");auto text="Install official Fluidd "+tag+"? Reapply the Barracuda web patch; keep camera, nginx and local settings. Printer must be idle. Refresh browser afterward.";
  p->confirm("fluidd",tag,"Update Fluidd?",text.c_str());
 }else if(o==p->moon&&flag(p->snapshot,"can_moon"))p->confirm("moonraker","","Update standalone Moonraker?","Use its own verified official update manager. This can restart the API; no Klipper, OS or Creality firmware update.");
 else if(o==p->madman&&flag(p->snapshot,"can_madman"))p->confirm("madman",str(p->snapshot,"madman_latest"),"Install Alliance update?","Download, verify and install the Barracuda update? Printer must be idle. Only the screen restarts; Klipper is untouched.");
 else if(o==p->repair)p->confirm("repair","","Repair Fluidd integration?","Restore the known Barracuda web patch without overwriting custom files. Camera/bridge and native printer services remain untouched.");
 else if(o==p->rollback&&flag(p->snapshot,"can_rollback"))p->confirm("rollback","","Restore previous Fluidd?","Restore the last web-file transaction. Later manual edits are never overwritten. Printer must be idle.");
}
