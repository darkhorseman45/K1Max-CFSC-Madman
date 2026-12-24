#include <bits/stdc++.h>
#include "live_preview_layers.h"
#include "hv/json.hpp"
#include "lvgl/lvgl.h"
#include "websocket_client.h"
#include "config.h"
#include "state.h"
#include "touch_alignment.h"
#include "madman_style.h"
#include "madman_mascots.h"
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
static void tap_at(lv_coord_t x,lv_coord_t y){
 data.point.x=x;data.point.y=y;
 data.state=LV_INDEV_STATE_PR;advance();data.state=LV_INDEV_STATE_REL;advance();
}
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
static void assert_tile(lv_obj_t* o){
 assert_area(o);lv_area_t a,b,c;lv_obj_get_coords(o,&a);
 lv_obj_get_coords(lv_obj_get_child(o,0),&b);lv_obj_get_coords(lv_obj_get_child(o,1),&c);
 assert(b.x1>=a.x1&&b.x2<=a.x2&&b.y1>=a.y1&&b.y2<=a.y2);
 assert(c.x1>=a.x1&&c.x2<=a.x2&&c.y1>b.y2&&c.y2<=a.y2);
 assert(lv_obj_get_style_border_width(o,0)==2);
}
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
 // Real pointer presses on artwork and label zones of each of six native tabs.
 auto* side=lv_tabview_get_tab_btns(tab);
 auto* matrix=reinterpret_cast<lv_btnmatrix_t*>(side);
 assert(matrix->btn_cnt==6);
 lv_area_t side_bounds;lv_obj_get_coords(side,&side_bounds);
 const char* tabs[]={"Home","Filament","Tune","Macros","Console","System"};
 auto before_nav=ws.scripts.size();
 for(unsigned i=0;i<6;i++){
   assert(std::string(lv_btnmatrix_get_btn_text(side,i))==tabs[i]);
   const lv_area_t tile=matrix->button_areas[i];
   assert(lv_area_get_height(&tile)>=66);
   auto x=side_bounds.x1+(tile.x1+tile.x2)/2;
   auto y=side_bounds.y1+tile.y1+15;
   tap_at(x,y); assert(lv_tabview_get_tab_act(tab)==i);
   tap_at(x,side_bounds.y1+tile.y2-8); assert(lv_tabview_get_tab_act(tab)==i);
   assert(ws.scripts.size()==before_nav);
   snapshot(std::string("sidebar-")+tabs[i]);
 }
 tap_at(side_bounds.x1+35,side_bounds.y1+matrix->button_areas[0].y1+15);
 assert(lv_tabview_get_tab_act(tab)==0);
 std::cout<<"PASS: all six sidebar art and caption areas select their native tabs without sending G-code."<<std::endl;
 auto* brand=find_label(p->main_cont,"Engineering By Alliance Electronics");assert(brand);assert_area(brand);
 lv_area_t a,b;lv_obj_get_coords(brand,&a);lv_obj_get_coords(p->print_btn.get_container(),&b);
 assert(a.y1>b.y2);
 auto* slogan=find_label(p->main_cont,"Serious Engineering.\nQuestionable Mascots.");assert(slogan);assert_area(slogan);lv_area_t sl;lv_obj_get_coords(slogan,&sl);assert(sl.y2<a.y1);
 auto* fish_title=find_label(p->main_cont,"Guppy Screen");assert(fish_title);assert_area(fish_title);
 lv_area_t f;lv_obj_get_coords(fish_title,&f);assert(f.x1>b.x2);assert(f.y2<a.y1);
 assert(lv_obj_get_style_border_width(p->homing_btn.get_container(),0)==2);
 assert(lv_color_to32(lv_obj_get_style_bg_color(p->homing_btn.get_container(),0))==lv_color_to32(lv_color_hex(madman::BLUE)));
 tap(p->homing_btn.get_container());snapshot("02-homing");
 tap(p->homing_panel.home_all_btn.get_container());assert(!ws.scripts.empty()&&ws.scripts.back().find("G28")!=std::string::npos);
 lv_obj_move_foreground(tab);tap(p->extrude_btn.get_container());assert(lv_tabview_get_tab_act(tab)==1);
 snapshot("03-filament-hub");
 for(auto* o:{p->change_btn.get_container(),p->manual_btn.get_container(),p->colors_btn.get_container(),p->spools_btn.get_container(),p->setting_panel.spoolman_btn.get_container(),p->setting_panel.cal_btn.get_container(),p->setting_panel.tip_btn.get_container(),p->printertune_panel.dryer_monitor_btn.get_container(),p->printertune_panel.wipe_purge_btn.get_container()})assert_tile(o);
 assert(lv_obj_has_state(p->setting_panel.spoolman_btn.get_container(),LV_STATE_DISABLED));
 auto motion_count=ws.scripts.size();
 tap(p->change_btn.get_container());assert(p->extruder_panel.picker);p->extruder_panel.close_picker();advance();
 tap(p->spools_btn.get_container());assert(p->extruder_panel.spool_setup);p->extruder_panel.close_spools();advance();
 tap(p->colors_btn.get_container());assert(!lv_obj_has_flag(p->extruder_panel.cfs_panel.panel,LV_OBJ_FLAG_HIDDEN));
 tap(lv_obj_get_parent(find_label(p->extruder_panel.cfs_panel.panel,"Back")));advance();
 assert(lv_tabview_get_tab_act(tab)==1);
 assert(ws.scripts.size()==motion_count);
 tap(p->manual_btn.get_container());snapshot("03-manual-extrude");
 // Touch the artwork itself; the unchanged parent receives the event.
 auto* load=p->extruder_panel.load_btn;
 assert(!lv_obj_has_flag(lv_obj_get_child(load,1),LV_OBJ_FLAG_CLICKABLE));
 tap(lv_obj_get_child(load,1));assert(p->extruder_panel.picker!=nullptr);
 auto& machine=s["printer_state"];
 machine["box"]={{"enable",1},{"state","connect"},{"cutter_state","connect"},{"is_preloading",false},{"preloading_nums",{{"1",0},{"2",0},{"3",0},{"4",0}}},{"cutter_filament_sensor",0},{"T1",{{"state","connect"},{"material_sensor",15},{"five_way_sensor",0},{"color_value",{"072A530","0000000","08A43FF","0FFFFFF"}}}},{"same_material",json::array({json::array({"100002","072A530",json::array({"T1A","T1C","T1D"}),"Generic PLA-Silk"}),json::array({"100001","0000000",json::array({"T1B"}),"Generic PLA"})})}};
 machine["webhooks"]={{"state","ready"}};machine["virtual_sdcard"]={{"is_active",false}};machine["idle_timeout"]={{"state","Ready"}};
 machine["filament_switch_sensor filament_sensor"]={{"filament_detected",false}};
 machine["cfs_tip_lab"]={{"lab_version",3},{"can_edit",true},{"running",false},{"revision","abc"},{"materials",{{"Generic PLA","100001"},{"Generic PLA-Silk","100002"}}},{"slots",{{"T1A",{{"profile","Generic PLA-Silk"},{"rfid",false}}},{"T1B",{{"profile","Generic PLA"},{"rfid",false}}},{"T1C",{{"profile","Generic PLA-Silk"},{"rfid",false}}},{"T1D",{{"profile","Generic PLA-Silk"},{"rfid",false}}}}}};
 auto& ex=p->extruder_panel;ex.refresh();advance();
 tap(ex.slot_buttons[0]);assert(ex.selected_slot=="T1A");assert(!lv_obj_has_state(ex.confirm_load,LV_STATE_DISABLED));
 snapshot("31-change-filament");
 machine["print_stats"]["state"]="paused";machine["pause_resume"]={{"is_paused",true}};machine["cfs_tip_lab"]["paused_change"]={{"slot","T1B"},{"unload",true},{"load",false}};
 machine["box"]["cutter_filament_sensor"]=1;machine["filament_switch_sensor filament_sensor"]["filament_detected"]=true;
 ex.refresh();assert(ex.selected_slot=="T1B");assert(lv_obj_has_state(ex.slot_buttons[0],LV_STATE_DISABLED));assert(!lv_obj_has_state(ex.picker_unload,LV_STATE_DISABLED));
 snapshot("32-paused-filament");ex.close_picker();advance();
 machine["print_stats"]["state"]="standby";machine["pause_resume"]["is_paused"]=false;machine["box"]["cutter_filament_sensor"]=0;machine["filament_switch_sensor filament_sensor"]["filament_detected"]=false;
 tap(lv_obj_get_child(lv_obj_get_parent(find_label(ex.panel_cont,"Spool setup")),1));assert(ex.spool_setup);ex.refresh();advance();snapshot("33-spool-setup");
 tap(ex.spool_cards[1]);assert(ex.spool_index==1);assert(lv_dropdown_get_selected(ex.spool_type)==1);
 lv_dropdown_set_selected(ex.spool_type,2);ex.refresh();assert(!lv_obj_has_state(ex.spool_save,LV_STATE_DISABLED));
 tap(lv_obj_get_parent(find_label(ex.spool_setup,"Colors / cutter")));assert(!ex.spool_setup);advance();
 assert(!lv_obj_has_flag(ex.cfs_panel.panel,LV_OBJ_FLAG_HIDDEN));
 snapshot("04-cfs");
 lv_obj_add_flag(p->extruder_panel.cfs_panel.panel,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(tab);lv_tabview_set_act(tab,0,LV_ANIM_OFF);
 tap(p->action_btn.get_container());snapshot("05-fans");lv_obj_move_foreground(tab);
 tap(p->led_btn.get_container());snapshot("06-led");lv_obj_move_foreground(tab);
 lv_tabview_set_act(tab,2,LV_ANIM_OFF);snapshot("07-tuning");
 auto& t=p->printertune_panel;
 for(auto* o:{t.bedmesh_btn.get_container(),t.finetune_btn.get_container(),t.zoffset_btn.get_container(),t.inputshaper_btn.get_container(),t.belts_calibration_btn.get_container(),t.limits_btn.get_container(),t.tmc_tune_btn.get_container(),t.tmc_status_btn.get_container(),p->tune_home_btn.get_container()})assert_tile(o);
 assert(lv_imgbtn_get_src_middle(p->homing_btn.get_button(),LV_IMGBTN_STATE_RELEASED)==&maniac_homing);
 assert(lv_imgbtn_get_src_middle(t.dryer_monitor_btn.get_button(),LV_IMGBTN_STATE_RELEASED)==&maniac_dryer);
 assert(lv_imgbtn_get_src_middle(t.wipe_purge_btn.get_button(),LV_IMGBTN_STATE_RELEASED)==&madman_poop_tile);
 assert(lv_obj_has_state(t.tmc_tune_btn.get_button(),LV_STATE_DISABLED));
 tap(t.zoffset_btn.get_container());snapshot("08-zoffset");assert(!lv_obj_has_flag(t.zoffset_panel.panel,LV_OBJ_FLAG_HIDDEN));
 t.zoffset_panel.hide();lv_obj_move_foreground(tab);
 tap(t.finetune_btn.get_container());snapshot("09-finetune");lv_obj_move_foreground(tab);
 view(t.bedmesh_panel.cont,"10-bedmesh");
 view(t.inputshaper_panel.cont,"11-inputshaper");
 view(t.belts_calibration_panel.cont,"12-belts");
 view(t.limits_panel.cont,"13-limits");
 view(t.tmc_tune_panel.cont,"14-tmc-tune");
 view(t.tmc_status_panel.cont,"15-tmc-status");
 lv_obj_move_foreground(tab);lv_tabview_set_act(tab,5,LV_ANIM_OFF);
 tap(t.power_devices_btn.get_container());snapshot("16-power");lv_obj_move_foreground(tab);
 lv_obj_move_foreground(tab);lv_tabview_set_act(tab,5,LV_ANIM_OFF);snapshot("17-system-hub");
 auto& settings=p->setting_panel;
 for(auto* o:{settings.wifi_btn.get_container(),settings.printer_select_btn.get_container(),settings.alignment_btn.get_container(),settings.sysinfo_btn.get_container(),settings.guppy_update_btn.get_container(),t.power_devices_btn.get_container(),settings.restart_klipper_btn.get_container(),settings.restart_firmware_btn.get_container(),settings.guppy_restart_btn.get_container()})assert_tile(o);
 assert(lv_obj_get_parent(t.power_devices_btn.get_container())==settings.cont);
 assert(lv_obj_get_parent(t.dryer_monitor_btn.get_container())==p->filament_tab);
 assert(lv_obj_get_parent(t.wipe_purge_btn.get_container())==p->filament_tab);
 assert(lv_obj_get_parent(settings.cal_btn.get_container())==p->filament_tab);
 assert(lv_obj_get_parent(settings.tip_btn.get_container())==p->filament_tab);
 assert(lv_imgbtn_get_src_middle(settings.guppy_update_btn.get_button(),LV_IMGBTN_STATE_RELEASED)==&madman_brain_tile);
 assert(lv_imgbtn_get_src_middle(settings.wifi_btn.get_button(),LV_IMGBTN_STATE_RELEASED)==&maniac_wifi);
 assert(lv_imgbtn_get_src_middle(p->homing_panel.emergency_btn.get_button(),LV_IMGBTN_STATE_RELEASED)!=&maniac_cancel);

 view(settings.sysinfo_panel.cont,"18-system");
 view(settings.update_center_panel.panel,"37-update-center");
 auto* update_brand=find_label(settings.update_center_panel.panel,"Alliance Electronics Update Center");assert(update_brand);assert_area(update_brand);
 assert(find_label(settings.update_center_panel.panel,"Alliance Electronics software"));
 lv_obj_add_flag(settings.update_center_panel.panel,LV_OBJ_FLAG_HIDDEN);
 view(settings.wifi_panel.cont,"19-wifi");
 view(settings.printer_select_panel.cont,"20-printers");
 lv_obj_move_foreground(tab);lv_tabview_set_act(tab,1,LV_ANIM_OFF);
 tap(t.dryer_monitor_btn.get_container());assert(!lv_obj_has_flag(t.dryer_monitor_panel.panel,LV_OBJ_FLAG_HIDDEN));snapshot("35-dryer");tap(t.dryer_monitor_panel.back);advance();
 tap(t.wipe_purge_btn.get_container());assert(!lv_obj_has_flag(t.wipe_purge_panel.panel,LV_OBJ_FLAG_HIDDEN));snapshot("36-wipe-purge");tap(t.wipe_purge_panel.back);advance();
 tap(settings.cal_btn.get_container());assert(!lv_obj_has_flag(settings.calibration_panel.panel,LV_OBJ_FLAG_HIDDEN));snapshot("21-cfs-calibration");lv_obj_add_flag(settings.calibration_panel.panel,LV_OBJ_FLAG_HIDDEN);
 tap(settings.tip_btn.get_container());assert(!lv_obj_has_flag(settings.tip_lab_panel.panel,LV_OBJ_FLAG_HIDDEN));
 auto& tip=settings.tip_lab_panel;
 json mocktip={{"lab_version",3},{"can_edit",true},{"running",false},{"dirty",true},{"external_change",false},{"can_undo",true},{"revision","mockrev"},{"profiles",{{"Generic PLA-Silk",{-4,6000,8,-25}}}},{"materials",{{"Generic PLA-Silk","100002"}}},{"slots",{{"T1A",{{"profile","Generic PLA-Silk"},{"rfid",false}}}}},{"message","Test passed. Inspect tip, then Save Profile."},{"phase","Complete"},{"test",{{"profile","Generic PLA-Silk"},{"revision","mockrev"},{"slot","T1A"},{"temperature",220},{"purged_mm",60},{"purge_mm",60},{"load_mm",1450},{"unload_mm",1490},{"cutter",0},{"head",0}}}};
 tip.update({{"result",{{"status",{{"cfs_tip_lab",mocktip}}}}}});
 snapshot("22-tip-lab");
 tap(tip.plus_purge);assert(tip.purge_mm==65);tap(tip.minus_purge);assert(tip.purge_mm==60);
 assert(!lv_obj_has_state(tip.save_tested,LV_STATE_DISABLED));assert_area(tip.save_tested);assert_area(tip.purge);
 assert_area(tip.cool);assert_area(tip.test_status);
 mocktip["test"]["revision"]="stale";tip.update({{"result",{{"status",{{"cfs_tip_lab",mocktip}}}}}});
 assert(lv_obj_has_state(tip.save_tested,LV_STATE_DISABLED));
 mocktip["lab_version"]=1;tip.update({{"result",{{"status",{{"cfs_tip_lab",mocktip}}}}}});
 assert(lv_obj_has_state(tip.test,LV_STATE_DISABLED));lv_obj_add_flag(settings.tip_lab_panel.panel,LV_OBJ_FLAG_HIDDEN);
 lv_obj_move_foreground(tab);lv_tabview_set_act(tab,5,LV_ANIM_OFF);tap(settings.alignment_btn.get_container());snapshot("23-touch-alignment");
 // A separate representative screen with original panel tree, keyboard and dialog.
 // Close alignment by moving its top-layer child back to hidden for the rest.
 for(unsigned i=0;i<lv_obj_get_child_cnt(lv_layer_top());++i)lv_obj_add_flag(lv_obj_get_child(lv_layer_top(),i),LV_OBJ_FLAG_HIDDEN);
 view(sm->cont,"24-spoolman");
 view(p->print_panel.files_cont,"25-print-files");
 {
 auto &preview = p->print_status_panel;
 preview.show_change(false);
 lv_obj_clear_flag(preview.pause_btn.get_container(),LV_OBJ_FLAG_HIDDEN);
 lv_obj_add_flag(preview.resume_btn.get_container(),LV_OBJ_FLAG_HIDDEN);
 lv_obj_move_foreground(preview.status_cont);
 lv_obj_update_layout(lv_scr_act());
 lv_area_t a,b,c,pb,image;
 lv_obj_get_coords(preview.thumbnail_cont,&a);
 lv_obj_get_coords(preview.detail_cont,&b);
 lv_obj_get_coords(preview.buttons_cont,&c);
 lv_obj_get_coords(preview.progress_bar,&pb);
 lv_obj_get_coords(preview.thumbnail,&image);
 assert(a.y1==b.y1 && a.y2==b.y2 && a.y2<c.y1);
 assert(lv_area_get_width(&a)==lv_area_get_width(&b));
 assert(pb.x1>=a.x1 && pb.x2<=a.x2 && pb.y1>image.y2 && pb.y2<a.y2);
 std::cout<<"PASS: aligned cards, separate thumbnail and full-width progress row, no overlap"<<std::endl;
 assert(preview.set_preview("A:"+std::filesystem::absolute("preview-test.png").string()));
 lv_bar_set_value(preview.progress_bar,52,LV_ANIM_OFF);
 lv_label_set_text(preview.progress_label,"52%");
 auto &state=State::get_instance()->get_data();
 state["printer_state"]["print_stats"]["state"]="printing";
 json info={{"current_layer",1},{"total_layer",294}};
 preview.update_layers(info);assert(preview.preview_fraction==0.0);snapshot("preview-0");
 info["current_layer"]=90;
 preview.update_layers(info);assert(std::abs(preview.preview_fraction-89.0/294)<0.00001);snapshot("preview-30");
 info["current_layer"]=148;
 preview.update_layers(info);assert(preview.preview_fraction==0.5);snapshot("preview-50");
 info["current_layer"]=130;
 preview.update_layers(info);assert(std::abs(preview.preview_fraction-129.0/294)<0.00001);
 state["printer_state"]["print_stats"]["state"]="paused";
 info["current_layer"]=200;
 preview.update_layers(info);assert(std::abs(preview.preview_fraction-199.0/294)<0.00001);
 state["printer_state"]["print_stats"]["state"]="printing";
 info["current_layer"]=250;
 preview.update_layers(info);assert(preview.preview_fraction>0.8);snapshot("preview-85");
 state["printer_state"]["print_stats"]["state"]="complete";
 preview.update_layers(info);assert(preview.preview_fraction==1.0);snapshot("preview-100");
 state["printer_state"]["print_stats"]["state"]="printing";
 auto starts=live_preview::index("../../upload/ChristmasTreeDragonAndEgg_Multicolor_crealityours_PLA_5h6m.gcode");
 assert(starts.size()==293);
 preview.current_file={{"_alliance_layer_starts",starts}};
 state["printer_state"]["virtual_sdcard"]["file_position"]=starts[66];
 state["printer_state"]["gcode_move"]["gcode_position"]={100,100,35,0};
 info={{"current_layer",190},{"total_layer",294}};
 preview.update_layers(info);
 assert(std::abs(preview.preview_fraction-66.0/293)<0.00001); snapshot("preview-layer67");
 state["printer_state"]["gcode_move"]["gcode_position"]={100,100,47,0};
 preview.update_layers(info);
 assert(std::abs(preview.preview_fraction-66.0/293)<0.00001);
 state["printer_state"]["virtual_sdcard"]["file_position"]=starts[67];
 preview.update_layers(info);
 assert(std::abs(preview.preview_fraction-67.0/293)<0.00001);
 std::cout<<"PASS: actual G-code layer, ignores temporary Z lifts and stale native layer estimate, live advance, percentage bar unchanged."<<std::endl;
 assert(lv_bar_get_value(preview.progress_bar)==52);
 preview.reset();assert(preview.preview_path.empty() && preview.preview_fraction==0.0);
 lv_obj_move_background(preview.status_cont);
 }
 view(p->print_panel.prompt_cont,"27-print-prompt");
 lv_obj_move_foreground(tab);lv_tabview_set_act(tab,3,LV_ANIM_OFF);snapshot("28-macros");
 lv_tabview_set_act(tab,4,LV_ANIM_OFF);snapshot("29-console");
 static const char* buttons[]={"Confirm","Cancel",""};
 auto* msg=lv_msgbox_create(nullptr,"Confirm operation","Example confirmation with existing button behavior.",buttons,false);lv_obj_set_width(msg,560);lv_obj_center(msg);snapshot("30-confirmation");
 std::cout<<"PASS: U17 actual LVGL panel/widget renders, mascot identity, safety icon and disabled-state checks, home credit clearance, visible tuning controls, mock Home All G28, Z Offset navigation, compact artwork touch targets and settings label clearance."<<std::endl;
 std::_Exit(0);
}
