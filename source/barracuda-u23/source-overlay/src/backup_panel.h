#pragma once
#include "lvgl/lvgl.h"
#include "hv/json.hpp"
#include <sys/types.h>
#include <string>
#include <vector>

class BackupPanel {
public:
 BackupPanel();
 ~BackupPanel();
 void foreground();
private:
 using Json=nlohmann::json;
 lv_obj_t *panel,*back,*refresh_btn,*usb,*internal,*begin,*export_btn,*status,*storage,*history,*progress,*progress_label;
 lv_obj_t *password_panel=nullptr,*pass1=nullptr,*pass2=nullptr,*keyboard=nullptr,*pass_error=nullptr;
 lv_timer_t* timer;
 pid_t child=-1;
 bool visible=false,active=false,ready=false,usb_ok=false,internal_ok=false;
 std::string operation,kind="usb",pending,job;
 Json plan=Json::object();
 std::vector<Json> entries;
 lv_obj_t* label(lv_obj_t*,const char*,int,int,int,int,const lv_font_t* f=&lv_font_montserrat_16);
 lv_obj_t* button(lv_obj_t*,const char*,int,int,int,int,unsigned);
 void launch(const char*,const std::string& password="");
 void update();
 void controls();
 void read_plan();
 void password_open(const char* action);
 void password_close();
 static void click(lv_event_t*);
 static void tick(lv_timer_t*);
};
