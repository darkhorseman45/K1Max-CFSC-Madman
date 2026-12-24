#pragma once
#include "websocket_client.h"
#include "lvgl/lvgl.h"
#include <mutex>
class CfsCalibrationPanel {
public:
 CfsCalibrationPanel(KWebSocketClient& w, std::mutex& l);
 void foreground();
 void foreground_for_setup(const std::string&);
private:
 KWebSocketClient& ws; std::mutex& lock;
 lv_obj_t *panel,*mode,*slot,*temp,*start,*reset,*back,*stop,*summary,*detail,*results,*progress,*confirm=nullptr;
 lv_timer_t* timer;
 bool showing=false, available=false, running=false, pending=false, query_pending=false, can_start=false, monitor_hidden=false;
 uint32_t request_at=0, query_at=0;
 unsigned token=0, query_token=0;
 lv_obj_t* button(const char*,int,int,int,int);
 lv_obj_t* label(const char*,int,int,int,int);
 lv_obj_t* dropdown(const char*,int,int,int,int);
 void refresh(); void update(json&); void execute(bool reset_profile); void controls();
 static void event(lv_event_t*); static void tick(lv_timer_t*);
};
