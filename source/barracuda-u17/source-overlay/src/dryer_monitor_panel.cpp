#include "dryer_monitor_panel.h"
#include "display_sleep_policy.h"
#include "madman_style.h"
#include <utility>
#include <cstdio>
#include <time.h>
#include <cerrno>
namespace {
constexpr unsigned HOT=0xFFAD57, RH=0x64C9FF, GOOD=0x74D9A3, WARN=0xFFC674;
void place(lv_obj_t* o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);}
void frame(lv_obj_t* o,uint32_t color){madman::action(o,color);lv_obj_set_style_border_width(o,2,0);lv_obj_set_style_border_opa(o,LV_OPA_COVER,0);lv_obj_set_style_pad_all(o,0,0);lv_obj_clear_flag(o,LV_OBJ_FLAG_SCROLLABLE);}
lv_obj_t* label(lv_obj_t* p,const char* text,int x,int y,int w,const lv_font_t* f=&lv_font_montserrat_16,uint32_t color=madman::TEXT){
 auto* o=lv_label_create(p);lv_obj_set_pos(o,x,y);lv_obj_set_width(o,w);lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);lv_label_set_text(o,text);lv_obj_set_style_text_font(o,f,0);lv_obj_set_style_text_color(o,lv_color_hex(color),0);return o;
}
lv_obj_t* card(lv_obj_t* p,int x,int y,int w,int h,uint32_t c=madman::PANEL){auto* o=lv_obj_create(p);place(o,x,y,w,h);frame(o,c);return o;}
lv_obj_t* button(lv_obj_t* p,const char* text,int x,int y,int w,int h,lv_event_cb_t cb,void* data,uint32_t c){
 auto* o=lv_btn_create(p);place(o,x,y,w,h);frame(o,c);auto* l=lv_label_create(o);lv_label_set_text(l,text);lv_obj_set_style_text_font(l,&lv_font_montserrat_20,0);lv_obj_center(l);lv_obj_add_event_cb(o,cb,LV_EVENT_CLICKED,data);return o;
}
void enable(lv_obj_t* o,bool b){if(b)lv_obj_clear_state(o,LV_STATE_DISABLED);else lv_obj_add_state(o,LV_STATE_DISABLED);}
}
DryerMonitorPanel::DryerMonitorPanel(std::function<dryer::Reading()> f,std::string path):fetch(std::move(f)),prefs(std::move(path)),limit(dryer::load_alert(prefs)){
 panel=lv_obj_create(lv_scr_act());place(panel,0,0,800,480);
 lv_obj_set_style_pad_all(panel,0,0);lv_obj_set_style_border_width(panel,0,0);lv_obj_set_style_radius(panel,0,0);
 madman::surface(panel,madman::BLACK);lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);
 label(panel,"CFS-C  |  Dryer monitor",16,10,570,&lv_font_montserrat_20);
 label(panel,"DB-07   /   Local CFS box T1 telemetry",16,36,570,&lv_font_montserrat_14,madman::MUTED);
 back=button(panel,"Back",668,8,116,42,click,this,madman::PANEL);
 auto* a=card(panel,12,60,380,90);auto* b=card(panel,408,60,380,90);
 label(a,"BOX TEMPERATURE",12,8,350,&lv_font_montserrat_16,HOT);
 temp_value=label(a,"-- C",12,31,350,&lv_font_montserrat_40,HOT);
 label(b,"RELATIVE HUMIDITY",12,8,350,&lv_font_montserrat_16,RH);
 rh_value=label(b,"-- %",12,31,350,&lv_font_montserrat_40,RH);
 for(int i=0;i<2;i++){
  int x=i?408:12;auto* g=card(panel,x,158,380,174,madman::GRAPH);
  label(g,i?"Humidity (%)":"Temperature (C)",9,5,350,&lv_font_montserrat_16,i?RH:HOT);
  auto* c=lv_chart_create(g);charts[i]=c;place(c,42,31,323,116);
  lv_obj_set_style_bg_color(c,lv_color_hex(madman::GRAPH),0);lv_obj_set_style_bg_opa(c,LV_OPA_COVER,0);
  lv_obj_set_style_border_width(c,1,0);lv_obj_set_style_border_color(c,lv_color_hex(madman::BORDER),0);
  lv_obj_set_style_pad_all(c,0,0);lv_obj_set_style_radius(c,0,0);
  lv_obj_set_style_line_color(c,lv_color_hex(0x54616C),LV_PART_MAIN);
  lv_obj_set_style_line_width(c,1,LV_PART_MAIN);
  lv_obj_set_style_line_width(c,2,LV_PART_ITEMS);
  lv_obj_set_style_size(c,0,LV_PART_INDICATOR);
  lv_chart_set_type(c,LV_CHART_TYPE_LINE);lv_chart_set_point_count(c,dryer::Points);
  lv_chart_set_range(c,LV_CHART_AXIS_PRIMARY_Y,0,100);lv_chart_set_div_line_count(c,3,5);
  values[i].fill(LV_CHART_POINT_NONE);
  series[i]=lv_chart_add_series(c,lv_color_hex(i?RH:HOT),LV_CHART_AXIS_PRIMARY_Y);
  lv_chart_set_ext_y_array(c,series[i],values[i].data());
  label(g,"100",5,25,36,&lv_font_montserrat_12,madman::MUTED);
  label(g,"50",12,83,28,&lv_font_montserrat_12,madman::MUTED);
  label(g,"0",20,136,18,&lv_font_montserrat_12,madman::MUTED);
  label(g,"60 min ago",42,148,150,&lv_font_montserrat_12,madman::MUTED);
  label(g,"Now",335,148,36,&lv_font_montserrat_12,madman::MUTED);
 }
 auto* row=card(panel,12,340,776,58);
 alert=label(row,"Waiting for sensor",10,5,440,&lv_font_montserrat_16,madman::MUTED);
 state=label(row,"Updates every 15s",10,30,465,&lv_font_montserrat_12,madman::MUTED);
 minus=button(row,"-",480,5,48,43,click,this,madman::BLUE);
 limit_text=label(row,"Alert 40%",534,15,150,&lv_font_montserrat_20);
 plus=button(row,"+",708,5,48,43,click,this,madman::BLUE);
 auto* guide=card(panel,12,406,776,66);
 label(guide,"DB-07 levels:  1 PLA   |   2 TPU / PETG / PETG-CF",10,5,752,&lv_font_montserrat_14);
 label(guide,"3 PP / ABS / PET / PC / ASA / PA / PA-CF",10,24,752,&lv_font_montserrat_14);
 label(guide,"Monitoring only - set heat and 1-48h timer on the dryer.",10,43,752,&lv_font_montserrat_14,madman::MUTED);
 timer=lv_timer_create(tick,1000,this);lv_timer_pause(timer);lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);
}
DryerMonitorPanel::~DryerMonitorPanel(){
 stop.store(true);
 if(worker_started)pthread_join(worker,nullptr);
 lv_timer_del(timer);lv_obj_del(panel);if(visible)display_sleep::set_panel(display_sleep::DryerMonitor,false);
}
void* DryerMonitorPanel::worker_entry(void* arg){
 static_cast<DryerMonitorPanel*>(arg)->work();return nullptr;
}
void DryerMonitorPanel::work(){
 // K1 Max static MIPS libc: do not use the C++ condition_variable timed wait.
 // The U10 target linked its weak pthread_cond_timedwait reference to 0.
 // Explicit pthread create/join and nanosleep keep all calls resolved at link time.
 auto next=dryer::Clock::now();
 while(!stop.load()){
  dryer::Reading r;try{r=fetch();}catch(...){}
  if(stop.load())return;
  {std::lock_guard<std::mutex> g(mu);history.add(r,dryer::Clock::now());}
  next+=std::chrono::seconds(dryer::PollSeconds);
  if(next<dryer::Clock::now())next=dryer::Clock::now()+std::chrono::seconds(dryer::PollSeconds);
  // Bounded idle sleep, checking stop at 250ms intervals. No UI lock is held.
  while(!stop.load() && dryer::Clock::now()<next){
   struct timespec delay{0,250000000L};
   while(nanosleep(&delay,&delay)!=0 && errno==EINTR && !stop.load()){}
  }
 }
}
void DryerMonitorPanel::foreground(){
 if(!worker_started){
  stop.store(false);
  worker_started=pthread_create(&worker,nullptr,&DryerMonitorPanel::worker_entry,this)==0;
  worker_failed=!worker_started;
 }
 visible=true;display_sleep::set_panel(display_sleep::DryerMonitor,true);
 lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(panel);lv_timer_resume(timer);refresh();
}
void DryerMonitorPanel::close(){
 visible=false;display_sleep::set_panel(display_sleep::DryerMonitor,false);lv_timer_pause(timer);lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);
}
void DryerMonitorPanel::tick(lv_timer_t* t){static_cast<DryerMonitorPanel*>(t->user_data)->refresh();}
void DryerMonitorPanel::click(lv_event_t* e){
 auto* s=static_cast<DryerMonitorPanel*>(e->user_data);auto* o=lv_event_get_target(e);
 if(o==s->back){s->close();return;}
 int n=s->limit+(o==s->plus?5:-5);
 if(dryer::alert_level(n)){s->limit=n;s->save_failed=!dryer::save_alert(s->prefs,n);}
 s->refresh();
}
void DryerMonitorPanel::refresh(){
 dryer::History h;{std::lock_guard<std::mutex> g(mu);h=history;}
 auto now=dryer::Clock::now();auto r=h.latest().r;
 char text[100];bool live=h.fresh(now);
 if(live){
  std::snprintf(text,sizeof text,"%.0f C",r.temperature);lv_label_set_text(temp_value,text);
  std::snprintf(text,sizeof text,"%.0f %%",r.humidity);lv_label_set_text(rh_value,text);
  bool high=dryer::high(r,limit);lv_label_set_text(alert,high?"HIGH HUMIDITY - CHECK FILAMENT":"Humidity below alert threshold");
  lv_obj_set_style_text_color(alert,lv_color_hex(high?WARN:GOOD),0);
  auto age=std::chrono::duration_cast<std::chrono::seconds>(now-h.latest().at).count();
  std::snprintf(text,sizeof text,"API read %lds ago   |   15s samples",(long)age);lv_label_set_text(state,text);
 }else{
  lv_label_set_text(temp_value,"-- C");lv_label_set_text(rh_value,"-- %");
  lv_label_set_text(alert,worker_failed?"Monitor could not start":h.count?"Sensor unavailable / offline":"Waiting for first sensor reading");
  lv_obj_set_style_text_color(alert,lv_color_hex(WARN),0);lv_label_set_text(state,"No current CFS reading; chart gaps preserved");
 }
 if(save_failed)lv_label_set_text(state,"Alert changed for this session; save failed");
 std::snprintf(text,sizeof text,"Alert %d%%",limit);lv_label_set_text(limit_text,text);
 enable(minus,limit>10);enable(plus,limit<90);
 h.graph(values[0],values[1],static_cast<lv_coord_t>(LV_CHART_POINT_NONE),now);
 for(auto* c:charts)lv_chart_refresh(c);
}
