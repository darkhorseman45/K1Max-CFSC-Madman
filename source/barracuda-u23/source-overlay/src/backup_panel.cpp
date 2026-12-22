#include "backup_panel.h"
#include "madman_style.h"
#include "display_sleep_policy.h"
#include <fstream>
#include <sstream>
#include <iomanip>
#include <spawn.h>
#include <sys/wait.h>
#include <sys/socket.h>
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
#include <cstring>
#include <algorithm>
extern char **environ;
LV_IMG_DECLARE(backup_mascot);
namespace {
constexpr const char* worker="/usr/data/GuppyScreen-CFS-C-FB1-Boot/backup-tool/backup-ui.py";
constexpr const char* root="/tmp/alliance-backup/";
void place(lv_obj_t* o,int x,int y,int w,int h){lv_obj_set_align(o,LV_ALIGN_TOP_LEFT);lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);}
void en(lv_obj_t* o,bool on){if(on)lv_obj_clear_state(o,LV_STATE_DISABLED);else lv_obj_add_state(o,LV_STATE_DISABLED);}
bool read_json(const char* name,nlohmann::json& j){
 try {std::ifstream in(std::string(root)+name,std::ios::binary);if(!in)return false;
 std::string body(65537,'\0');in.read(&body[0],body.size());body.resize(in.gcount());if(body.size()>65536)return false;
 j=nlohmann::json::parse(body);return j.is_object();} catch(...){return false;}
}
std::string gib(uint64_t n){std::ostringstream s;s<<std::fixed<<std::setprecision(1)<<double(n)/(1024.*1024.*1024.)<<" GiB";return s.str();}
void clear_secret(std::string& s){volatile char* p=s.empty()?nullptr:&s[0];for(size_t i=0;i<s.size();i++)p[i]=0;s.clear();}
}
lv_obj_t* BackupPanel::label(lv_obj_t* parent,const char* t,int x,int y,int w,int h,const lv_font_t* f){
 auto* l=lv_label_create(parent);place(l,x,y,w,h);lv_label_set_text(l,t);lv_label_set_long_mode(l,LV_LABEL_LONG_WRAP);
 lv_obj_set_style_text_font(l,f,0);lv_obj_set_style_text_color(l,lv_color_hex(madman::TEXT),0);return l;
}
lv_obj_t* BackupPanel::button(lv_obj_t* parent,const char* t,int x,int y,int w,int h,unsigned c){
 auto* b=lv_btn_create(parent);place(b,x,y,w,h);madman::action(b,c);lv_obj_set_style_border_width(b,2,0);
 lv_obj_set_style_pad_all(b,0,0);auto* l=lv_label_create(b);lv_label_set_text(l,t);lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0);lv_obj_center(l);
 lv_obj_add_event_cb(b,click,LV_EVENT_CLICKED,this);return b;
}
BackupPanel::BackupPanel(){
 panel=lv_obj_create(lv_scr_act());place(panel,0,0,800,480);
 madman::surface(panel,madman::BLACK);lv_obj_set_style_pad_all(panel,0,0);lv_obj_set_style_radius(panel,0,0);lv_obj_set_style_border_width(panel,0,0);lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);
 auto* mascot=lv_img_create(panel);lv_img_set_src(mascot,&backup_mascot);lv_obj_set_pos(mascot,8,3);lv_obj_set_style_img_recolor_opa(mascot,LV_OPA_TRANSP,0);
 label(panel,"Alliance Electronics System Backup",88,10,540,28,&lv_font_montserrat_20);
 label(panel,"Encrypted system images + live data archive",88,39,540,23);
 back=button(panel,"Back",690,12,98,44,madman::PANEL);
 usb=button(panel,"USB storage",16,80,376,47,madman::BLUE);
 internal=button(panel,"Internal storage",408,80,376,47,madman::PANEL);
 storage=label(panel,"Checking available storage...",16,139,768,48);
 begin=button(panel,"Create encrypted backup",16,196,480,46,madman::GREEN);
 refresh_btn=button(panel,"Refresh",512,196,272,46,madman::PANEL);
 status=label(panel,"Ready",16,255,768,52);
 progress=lv_bar_create(panel);place(progress,16,314,768,16);lv_bar_set_range(progress,0,100);lv_bar_set_value(progress,0,LV_ANIM_OFF);
 lv_obj_set_style_bg_color(progress,lv_color_hex(madman::SELECTED),LV_PART_INDICATOR);
 progress_label=label(panel,"Backup history",16,338,768,22);
 history=lv_dropdown_create(panel);place(history,16,365,768,42);lv_dropdown_set_options(history,"No completed backup detected");
 export_btn=button(panel,"Export selected backup for Fluidd",16,416,768,48,madman::BLUE);
 lv_obj_add_event_cb(history,[](lv_event_t* e){static_cast<BackupPanel*>(e->user_data)->controls();},LV_EVENT_VALUE_CHANGED,this);
 timer=lv_timer_create(tick,750,this);lv_timer_pause(timer);lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);controls();
}
BackupPanel::~BackupPanel(){lv_timer_del(timer);if(password_panel)lv_obj_del(password_panel);lv_obj_del(panel);}
void BackupPanel::foreground(){
 visible=true;display_sleep::set_panel(display_sleep::Backup,true);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(panel);lv_timer_resume(timer);
 if(child<0)launch("inspect");
}
void BackupPanel::controls(){
 bool free=child<0&&!password_panel;
 en(back,free);en(refresh_btn,free);en(usb,free&&usb_ok);en(internal,free&&internal_ok);
 en(begin,free&&ready&&(kind=="usb"?usb_ok:internal_ok));en(history,free&&!entries.empty());en(export_btn,free&&ready&&!entries.empty());
 lv_obj_set_style_bg_color(usb,lv_color_hex(kind=="usb"?madman::BLUE:madman::PANEL),0);
 lv_obj_set_style_bg_color(internal,lv_color_hex(kind=="internal"?madman::BLUE:madman::PANEL),0);
}
void BackupPanel::read_plan(){
 Json j;
 ready=false;usb_ok=false;internal_ok=false;entries.clear();
 if(!read_json("plan.json",j)||!j.value("ready",false)){lv_label_set_text(storage,"Backup helper unavailable or partition check failed");controls();return;}
 plan=j;std::string text;int usb_count=0;
 for(auto& d:j["destinations"]){
  auto k=d.value("kind",std::string{});bool ok=d.value("eligible",false);
  if(k=="usb"){++usb_count;usb_ok=ok;}else if(k=="internal")internal_ok=ok;
  text+=(k=="usb"?"USB: ":"Internal: ")+gib(d.value("available",uint64_t(0)))+" free   ";
 }
 usb_ok=usb_count==1&&usb_ok;
 text+="\nEstimated space: "+gib(j.value("estimated_required",uint64_t(0)));
 lv_label_set_text(storage,text.c_str());
 ready=j.value("idle",false);
 if(kind=="usb"&&!usb_ok&&internal_ok)kind="internal";
 if(kind=="internal"&&!internal_ok&&usb_ok)kind="usb";
 std::string opts;
 for(auto& h:j["history"]){
  if(entries.size()>=16)break;
  auto line=h.value("job",std::string{})+"  |  "+h.value("kind",std::string{})+"  |  "+gib(h.value("bytes",uint64_t(0)))+"  |  Warnings: "+std::to_string(h.value("warnings",0));
  if(!opts.empty())opts+="\n";
  opts+=line;entries.push_back(h);
 }
 lv_dropdown_set_options(history,opts.empty()?"No completed backup detected":opts.c_str());
 controls();
}
void BackupPanel::tick(lv_timer_t* t){static_cast<BackupPanel*>(t->user_data)->update();}
void BackupPanel::update(){
 if(!visible||operation.empty())return;
 bool completed=false,failed=false;
 if(child>=0){int stat=0;pid_t r=waitpid(child,&stat,WNOHANG);
 if(r==child||(r<0&&errno==ECHILD)){completed=true;failed=r<0||!WIFEXITED(stat)||WEXITSTATUS(stat)!=0;child=-1;}}
 if(operation=="inspect"&&completed){
  read_plan();if(failed)ready=false;lv_label_set_text(status,ready?"Printer idle. Choose backup storage.":(failed?"Preflight failed. Refresh to retry.":"Printer must be idle."));
 }else if(operation!="inspect"){
  Json j;if(read_json("status.json",j)){
    auto m=j.value("message",std::string("Working..."));lv_label_set_text(status,m.c_str());
    uint64_t captured=j.value("captured",uint64_t(0)),total=j.value("total",uint64_t(0));
    if(total==0)total=plan.value("expected_capture",uint64_t(0));
    int pct=total?int(std::min<uint64_t>(99,captured*100/total)):0;
    if(completed&&!failed&&j.value("verified",false))pct=100;
    lv_bar_set_value(progress,pct,LV_ANIM_OFF);
  }
  if(completed){read_plan();if(failed)lv_label_set_text(progress_label,"Stopped — see status above");else lv_label_set_text(progress_label,"Backup history");}
 }
 if(completed)operation.clear();
 controls();
}
void BackupPanel::launch(const char* act,const std::string& password){
 if(child>=0)return;
 if(access(worker,R_OK)!=0){lv_label_set_text(status,"Backup helper not installed.");return;}
 operation=act;
 int fds[2]={-1,-1};
 bool secret=operation!="inspect";
 if(secret&&socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,fds)!=0){lv_label_set_text(status,"Could not create secure password pipe.");return;}
 posix_spawn_file_actions_t actions;posix_spawn_file_actions_init(&actions);
 if(secret){
  posix_spawn_file_actions_adddup2(&actions,fds[0],STDIN_FILENO);
  posix_spawn_file_actions_addclose(&actions,fds[0]);posix_spawn_file_actions_addclose(&actions,fds[1]);
 }else posix_spawn_file_actions_addopen(&actions,STDIN_FILENO,"/dev/null",O_RDONLY,0);
 posix_spawn_file_actions_addopen(&actions,STDOUT_FILENO,"/dev/null",O_WRONLY,0);
 posix_spawn_file_actions_addopen(&actions,STDERR_FILENO,"/dev/null",O_WRONLY,0);
 const char* python="/usr/bin/python3";
 char* argv[]={const_cast<char*>(python),const_cast<char*>("-B"),const_cast<char*>(worker),const_cast<char*>(act),
  secret?const_cast<char*>(kind.c_str()):nullptr,operation=="export"?const_cast<char*>(job.c_str()):nullptr,nullptr};
 pid_t pid=0;int rc=posix_spawn(&pid,python,&actions,nullptr,argv,environ);
 posix_spawn_file_actions_destroy(&actions);
 if(secret){
  close(fds[0]);
  if(!rc){
   // The passed string is below PIPE_BUF; a short write is treated as failure.
   size_t n=0;while(n<password.size()){ssize_t wrote=send(fds[1],password.data()+n,password.size()-n,MSG_NOSIGNAL);if(wrote<=0)break;n+=wrote;}
  }
  close(fds[1]);
 }
 if(rc){lv_label_set_text(status,"Unable to start backup worker.");return;}
 child=pid;lv_bar_set_value(progress,0,LV_ANIM_OFF);lv_label_set_text(status,secret?"Starting backup operation...":"Checking partition layout...");
 controls();
}
void BackupPanel::password_open(const char* action){
 pending=action;password_panel=lv_obj_create(lv_scr_act());place(password_panel,0,0,800,480);
 madman::surface(password_panel,madman::BLACK);lv_obj_set_style_pad_all(password_panel,0,0);lv_obj_clear_flag(password_panel,LV_OBJ_FLAG_SCROLLABLE);
 label(password_panel,pending=="export"?"Unlock encrypted backup for export":"Create backup password",16,10,630,30,&lv_font_montserrat_20);
 button(password_panel,"Cancel",660,8,124,42,madman::PANEL);
 label(password_panel,"Close remote mirrors before entering the password. Keep the password offline.",16,44,768,38);
 auto create_input=[&](const char* text,int y){
  auto* ta=lv_textarea_create(password_panel);place(ta,16,y,768,48);
  lv_textarea_set_one_line(ta,true);lv_textarea_set_password_mode(ta,true);lv_textarea_set_password_show_time(ta,0);lv_textarea_set_max_length(ta,128);lv_textarea_set_placeholder_text(ta,text);
  lv_obj_add_event_cb(ta,[](lv_event_t* e){auto* p=static_cast<BackupPanel*>(e->user_data);if(p->keyboard)lv_keyboard_set_textarea(p->keyboard,lv_event_get_current_target(e));},LV_EVENT_FOCUSED,this);
  return ta;
 };
 pass1=create_input("Password (12+ characters)",84);
 pass2=pending=="backup"?create_input("Confirm password",140):nullptr;
 pass_error=label(password_panel,"",16,192,520,36);
 button(password_panel,"Confirm",574,190,210,44,madman::GREEN);
 keyboard=lv_keyboard_create(password_panel);place(keyboard,12,246,776,226);lv_keyboard_set_textarea(keyboard,pass1);
 // Suppress the built-in cancel/ready action; use our explicit Confirm or Cancel buttons.
 lv_obj_add_event_cb(keyboard,[](lv_event_t* e){auto code=lv_event_get_code(e);if(code==LV_EVENT_READY||code==LV_EVENT_CANCEL)lv_event_stop_bubbling(e);},LV_EVENT_ALL,this);
 lv_obj_move_foreground(password_panel);controls();
}
void BackupPanel::password_close(){
 if(!password_panel)return;
 if(pass1)lv_textarea_set_text(pass1,"");
 if(pass2)lv_textarea_set_text(pass2,"");
 lv_obj_del(password_panel);password_panel=nullptr;keyboard=nullptr;pass1=nullptr;pass2=nullptr;pass_error=nullptr;controls();
}
void BackupPanel::click(lv_event_t* e){
 auto* p=static_cast<BackupPanel*>(e->user_data);auto* o=lv_event_get_current_target(e);
 if(p->password_panel){
  auto* l=lv_obj_get_child(o,0);const char* t=lv_label_get_text(l);
  if(!std::strcmp(t,"Cancel"))p->password_close();
  else if(!std::strcmp(t,"Confirm")){
   std::string pw=lv_textarea_get_text(p->pass1);
   if(pw.size()<12||pw.size()>512||(p->pass2&&pw!=lv_textarea_get_text(p->pass2))){
    lv_label_set_text(p->pass_error,"Use matching passwords of at least 12 characters.");clear_secret(pw);return;
   }
   auto action=p->pending;p->password_close();p->launch(action.c_str(),pw);clear_secret(pw);
  }return;
 }
 if(p->child>=0)return;
 if(o==p->back){p->visible=false;display_sleep::set_panel(display_sleep::Backup,false);lv_timer_pause(p->timer);lv_obj_add_flag(p->panel,LV_OBJ_FLAG_HIDDEN);}
 else if(o==p->usb){p->kind="usb";p->controls();}
 else if(o==p->internal){p->kind="internal";p->controls();}
 else if(o==p->refresh_btn)p->launch("inspect");
 else if(o==p->begin&&p->ready)p->password_open("backup");
 else if(o==p->export_btn&&p->ready&&!p->entries.empty()){
  unsigned i=lv_dropdown_get_selected(p->history);if(i>=p->entries.size())return;
  p->job=p->entries[i].value("job",std::string{});p->kind=p->entries[i].value("kind",std::string{});p->password_open("export");
 }
}
