#pragma once
#include "lvgl/lvgl.h"
#include "hv/json.hpp"
#include <string>
#include <sys/types.h>
class UpdateCenterPanel {
public:
 UpdateCenterPanel();
 void foreground();
private:
 using Json=nlohmann::json;
 lv_obj_t *panel,*back,*check,*fluidd,*moon,*madman,*repair,*rollback,*status,*patchinfo,*repo,*dialog=nullptr;
 lv_obj_t *installed[3],*latest[3];
 lv_timer_t* timer;
 Json snapshot=Json::object();
 pid_t child=-1;
 bool visible=false,failed=false;
 std::string pending_action,pending_arg,message;
 lv_obj_t* label(const char*,int,int,int,int);
 lv_obj_t* button(const char*,int,int,int,int,uint32_t);
 void refresh();
 void controls();
 void launch(const std::string&,const std::string& arg="");
 void confirm(const std::string&,const std::string&,const char*,const char*);
 void close();
 static void click(lv_event_t*);
 static void tick(lv_timer_t*);
};
