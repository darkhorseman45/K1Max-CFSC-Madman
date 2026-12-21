#pragma once
#include "lvgl/lvgl.h"
#include "hv/json.hpp"
#include <array>
#include <string>
class StaticIpPanel {
public:
 StaticIpPanel();
 ~StaticIpPanel();
 void foreground();
private:
 using Json=nlohmann::json;
 lv_obj_t *panel,*mode,*current,*status,*back,*use_current,*test,*keep,*undo;
 std::array<lv_obj_t*,5> fields{}, values{};
 std::array<std::string,5> draft{};
 lv_obj_t *dialog=nullptr,*entry=nullptr;
 lv_timer_t *timer;
 int editing=-1;
 bool visible=false,dirty=false,loaded=false,ready=false,pending=false,working=false,request_wait=false;
 uint32_t requested_at=0;
 std::string request_id,phase,session;
 Json snapshot;
 void read_status();
 void controls();
 void get_fields(const Json&);
 void paint();
 void edit(int);
 void finish_edit(bool);
 void submit(const char*);
 void confirm_test();
 static void event(lv_event_t*);
 static void tick(lv_timer_t*);
};
