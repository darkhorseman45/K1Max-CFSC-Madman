#include <bits/stdc++.h>
#include "hv/json.hpp"
#include "lvgl/lvgl.h"
#include "websocket_client.h"
#include "config.h"
#include "state.h"
#include "touch_alignment.h"
#include "madman_style.h"
#include "display_sleep_policy.h"
#define private public
#include "guppyscreen.h"
#undef private
#include <cassert>
#include <fstream>
static uint32_t ticks=100;
extern "C" uint32_t custom_tick_get(){return ticks;}
static lv_color_t frame[800*480];
static lv_indev_data_t data{};
static lv_theme_t custom_theme;
static lv_style_t layout_style,pressed_style,disabled_style;
void GuppyScreen::refresh_theme(){}
GuppyScreen* GuppyScreen::get(){return nullptr;}
void GuppyScreen::connect_ws(const std::string&){}
static void style_cb(lv_theme_t*,lv_obj_t* o){
 if(lv_obj_check_type(o,&lv_obj_class))lv_obj_add_style(o,&layout_style,0);
 if(lv_obj_check_type(o,&lv_imgbtn_class)){
  lv_obj_add_style(o,&pressed_style,LV_STATE_PRESSED);
  lv_obj_add_style(o,&disabled_style,LV_STATE_DISABLED);
 }
}
static void read_touch(lv_indev_drv_t*,lv_indev_data_t* v){v->point=data.point;v->state=data.state;v->continue_reading=false;}
static void flush(lv_disp_drv_t* d,const lv_area_t* a,lv_color_t* px){
 for(int y=a->y1;y<=a->y2;y++)for(int x=a->x1;x<=a->x2;x++)
  if(x>=0&&x<800&&y>=0&&y<480)frame[y*800+x]=px[(y-a->y1)*(a->x2-a->x1+1)+x-a->x1];
 lv_disp_flush_ready(d);
}
static void advance(){for(int i=0;i<4;i++){ticks+=40;lv_timer_handler();}}
static void tap(lv_obj_t* o){
 lv_obj_update_layout(lv_scr_act());lv_area_t a;lv_obj_get_coords(o,&a);
 assert(a.x1>=0&&a.y1>=0&&a.x2<800&&a.y2<480);
 data.point.x=(a.x1+a.x2)/2;data.point.y=(a.y1+a.y2)/2;
 data.state=LV_INDEV_STATE_PR;advance();data.state=LV_INDEV_STATE_REL;advance();
}
static void snapshot(const std::string& f){
 lv_obj_invalidate(lv_scr_act());advance();
 std::ofstream out("renders/"+f+".ppm",std::ios::binary);out<<"P6\n800 480\n255\n";
 for(auto c:frame){char p[3]={(char)c.ch.red,(char)c.ch.green,(char)c.ch.blue};out.write(p,3);}
 std::cout<<"RENDER "<<f<<std::endl;
}
static lv_obj_t* find_label(lv_obj_t* root,const char* t){
 if(lv_obj_check_type(root,&lv_label_class)&&strcmp(lv_label_get_text(root),t)==0)return root;
 for(unsigned i=0;i<lv_obj_get_child_cnt(root);i++){if(auto* f=find_label(lv_obj_get_child(root,i),t))return f;}
 return nullptr;
}
static void assert_area(lv_obj_t* o){lv_area_t a;lv_obj_get_coords(o,&a);assert(a.x1>=0&&a.y1>=0&&a.x2<800&&a.y2<480);}
static void view(lv_obj_t* root,const std::string& f){lv_obj_clear_flag(root,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(root);snapshot(f);lv_obj_move_background(root);}
int main(){
 lv_init();
 static lv_color_t pix[800*32];static lv_disp_draw_buf_t buf;lv_disp_draw_buf_init(&buf,pix,nullptr,800*32);
 static lv_disp_drv_t disp;lv_disp_drv_init(&disp);disp.hor_res=800;disp.ver_res=480;disp.dpi=130;disp.flush_cb=flush;disp.draw_buf=&buf;
 auto* d=lv_disp_drv_register(&disp);
 auto* base=lv_theme_default_init(d,lv_color_hex(0x2196f3),lv_color_hex(0xf44336),true,&lv_font_montserrat_16);
 lv_style_init(&layout_style);lv_style_set_border_width(&layout_style,0);lv_style_set_radius(&layout_style,0);
 lv_style_set_bg_color(&layout_style,lv_color_hex(madman::BLACK));lv_style_set_text_color(&layout_style,lv_color_hex(madman::TEXT));
 lv_style_init(&pressed_style);lv_style_set_img_recolor_opa(&pressed_style,LV_OPA_COVER);lv_style_set_img_recolor(&pressed_style,lv_color_hex(0x2196f3));
 lv_style_init(&disabled_style);lv_style_set_img_recolor_opa(&disabled_style,LV_OPA_COVER);lv_style_set_img_recolor(&disabled_style,lv_palette_darken(LV_PALETTE_GREY,1));
 custom_theme=*base;lv_theme_set_parent(&custom_theme,base);lv_theme_set_apply_cb(&custom_theme,style_cb);lv_disp_set_theme(d,&custom_theme);
 static lv_indev_drv_t input;lv_indev_drv_init(&input);input.type=LV_INDEV_TYPE_POINTER;input.read_cb=read_touch;input.disp=d;lv_indev_drv_register(&input);
 std::filesystem::create_directories("renders");std::filesystem::create_directories("config");
 Config::get_instance()->init("config/guppyconfig.json","config");
 setenv("GUPPY_FRAMEBUFFER","/dev/fb1",1);guppy_alignment_init(d);
 KWebSocketClient ws;std::mutex lock;
 auto& s=State::get_instance()->get_data();
 s["printer_state"]["toolhead"]["homed_axes"]="xyz";
 s["printer_state"]["print_stats"]["state"]="standby";
 auto* sm=new SpoolmanPanel(ws,lock);auto* p=new MainPanel(ws,lock,*sm);
 p->create_panel();
 json sensors={{"extruder",{{"display_name","Extruder"},{"controllable",true},{"color","red"}}},
 {"heater_bed",{{"display_name","Bed"},{"controllable",true},{"color","purple"}}},
 {"temperature_sensor chassis",{{"display_name","Chamber"},{"controllable",false},{"color","blue"}}}};
 p->create_sensors(sensors);
 json fans={{"fan_generic model_fan",{{"display_name","Toolhead Fan"}}},{"fan_generic side_fan",{{"display_name","Side Fan"}}},{"fan_generic chassis_fan",{{"display_name","Chassis Fan"}}}};
 p->create_fans(fans);
 json leds={{"output_pin LED",{{"display_name","LED"}}}};p->create_leds(leds);
 auto* tab=p->tabview;lv_obj_move_foreground(tab);lv_tabview_set_act(tab,0,LV_ANIM_OFF);snapshot("01-home");
 auto* brand=find_label(p->main_cont,"Engineering By Madman Industries");assert(brand);assert_area(brand);
 lv_area_t a,b;lv_obj_get_coords(brand,&a);lv_obj_get_coords(p->print_btn.get_container(),&b);
 assert(a.y1>b.y2);
 auto* fish_title=find_label(p->main_cont,"Guppy Screen");assert(fish_title);assert_area(fish_title);
 lv_area_t f;lv_obj_get_coords(fish_title,&f);assert(f.x1>b.x2);assert(f.y2<a.y1);
 assert(lv_obj_get_style_border_width(p->homing_btn.get_container(),0)==2);
 assert(lv_color_to32(lv_obj_get_style_bg_color(p->homing_btn.get_container(),0))==lv_color_to32(lv_color_hex(madman::BLUE)));
 tap(p->homing_btn.get_container());snapshot("02-homing");
 tap(p->homing_panel.home_all_btn.get_container());assert(!ws.scripts.empty()&&ws.scripts.back().find("G28")!=std::string::npos);
 lv_obj_move_foreground(tab);tap(p->extrude_btn.get_container());snapshot("03-filament");
 p->extruder_panel.cfs_panel.foreground();snapshot("04-cfs");
 lv_obj_add_flag(p->extruder_panel.cfs_panel.panel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(tab);
 tap(p->action_btn.get_container());snapshot("05-fans");lv_obj_move_foreground(tab);
 tap(p->led_btn.get_container());snapshot("06-led");lv_obj_move_foreground(tab);
 lv_tabview_set_act(tab,3,LV_ANIM_OFF);snapshot("07-tuning");
 auto& t=p->printertune_panel;
 for(auto* o:{t.bedmesh_btn.get_container(),t.finetune_btn.get_container(),t.zoffset_btn.get_container(),t.inputshaper_btn.get_container(),t.belts_calibration_btn.get_container(),t.limits_btn.get_container(),t.tmc_tune_btn.get_container(),t.tmc_status_btn.get_container(),t.power_devices_btn.get_container()})assert_area(o);
 tap(t.zoffset_btn.get_container());snapshot("08-zoffset");assert(!lv_obj_has_flag(t.zoffset_panel.panel,LV_OBJ_FLAG_HIDDEN));
 assert(display_sleep::protected_activity());
 t.zoffset_panel.hide();assert(!display_sleep::protected_activity());lv_obj_move_foreground(tab);
 tap(t.finetune_btn.get_container());snapshot("09-finetune");lv_obj_move_foreground(tab);
 view(t.bedmesh_panel.cont,"10-bedmesh");
 view(t.inputshaper_panel.cont,"11-inputshaper");
 view(t.belts_calibration_panel.cont,"12-belts");
 view(t.limits_panel.cont,"13-limits");
 view(t.tmc_tune_panel.cont,"14-tmc-tune");
 view(t.tmc_status_panel.cont,"15-tmc-status");
 view(t.power_panel.cont,"16-power");
 lv_obj_move_foreground(tab);lv_tabview_set_act(tab,4,LV_ANIM_OFF);snapshot("17-settings");
 auto& settings=p->setting_panel;
 view(settings.sysinfo_panel.cont,"18-system");
 lv_dropdown_set_selected(settings.sysinfo_panel.display_sleep_dd,0);
 lv_event_send(settings.sysinfo_panel.display_sleep_dd,LV_EVENT_VALUE_CHANGED,nullptr);
 assert(display_sleep::seconds()==-1);
 lv_dropdown_set_selected(settings.sysinfo_panel.display_sleep_dd,1);
 lv_event_send(settings.sysinfo_panel.display_sleep_dd,LV_EVENT_VALUE_CHANGED,nullptr);
 assert(display_sleep::seconds()==300);
 // Native state subscriptions must also hold the wake guard when panels are closed.
 json j={{"status",{{"gcode_macro _KMAX_Z_STATE",{{"active",1}}}}}};
 State::get_instance()->set_data("printer_state",j,"/status");assert(display_sleep::protected_activity());
 j["status"]["gcode_macro _KMAX_Z_STATE"]["active"]=0;
 State::get_instance()->set_data("printer_state",j,"/status");assert(!display_sleep::protected_activity());
 j["status"]={{"cfs_calibration",{{"running",true}}}};
 State::get_instance()->set_data("printer_state",j,"/status");assert(display_sleep::protected_activity());
 j["status"]["cfs_calibration"]["running"]=false;
 State::get_instance()->set_data("printer_state",j,"/status");assert(!display_sleep::protected_activity());
 view(settings.wifi_panel.cont,"19-wifi");
 view(settings.printer_select_panel.cont,"20-printers");
 settings.calibration_panel.foreground();snapshot("21-cfs-calibration");assert(display_sleep::protected_activity());
 settings.calibration_panel.running=true;
 tap(settings.calibration_panel.back);
 assert(settings.calibration_panel.monitor_hidden&&display_sleep::protected_activity());
 json complete={{"result",{{"status",{{"cfs_calibration",{{"running",false},{"phase","Idle"}}}}}}}};
 settings.calibration_panel.update(complete);
 assert(!settings.calibration_panel.monitor_hidden&&!display_sleep::protected_activity());
 settings.tip_lab_panel.foreground();snapshot("22-tip-lab");assert(display_sleep::protected_activity());
 tap(settings.tip_lab_panel.back);assert(!display_sleep::protected_activity());
 lv_obj_move_foreground(tab);guppy_alignment_open();snapshot("23-touch-alignment");
 // A separate representative screen with original panel tree, keyboard and dialog.
 // Close alignment by moving its top-layer child back to hidden for the rest.
 for(unsigned i=0;i<lv_obj_get_child_cnt(lv_layer_top());++i)lv_obj_add_flag(lv_obj_get_child(lv_layer_top(),i),LV_OBJ_FLAG_HIDDEN);
 view(sm->cont,"24-spoolman");
 view(p->print_panel.files_cont,"25-print-files");
 view(p->print_status_panel.status_cont,"26-print-status");
 view(p->print_panel.prompt_cont,"27-print-prompt");
 lv_obj_move_foreground(tab);lv_tabview_set_act(tab,1,LV_ANIM_OFF);snapshot("28-macros");
 lv_tabview_set_act(tab,2,LV_ANIM_OFF);snapshot("29-console");
 static const char* buttons[]={"Confirm","Cancel",""};
 auto* msg=lv_msgbox_create(nullptr,"Confirm operation","Example confirmation with existing button behavior.",buttons,false);lv_obj_set_width(msg,560);lv_obj_center(msg);snapshot("30-confirmation");
 std::cout<<"PASS: 30 actual LVGL panel/widget renders, home credit clearance, visible tuning controls, mock Home All G28, Z Offset navigation, live sleep picker, calibration visibility and CFS hidden monitoring."<<std::endl;
 std::_Exit(0);
}
