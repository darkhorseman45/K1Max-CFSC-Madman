#pragma once
#include "wipe_guide_model.h"
#include "websocket_client.h"
#include "lvgl/lvgl.h"
#include <mutex>
#include <functional>
class WipeGuide {
public:
 WipeGuide(KWebSocketClient& w,std::mutex& m):ws(w),lock(m){}
 void open(std::function<void(bool)>);
private:
 enum Stage {Home,Place,Left,Right,Settings};
 enum Action {StartHome,Installed,Capture,Save,Close,Stop,XMinus,XPlus,YMinus,YPlus,ZMinus,ZPlus,Step10,Step1,Step01,Count,Speed,Recover};
 KWebSocketClient& ws;std::mutex& lock;
 lv_obj_t *panel=nullptr,*note=nullptr,*dialog=nullptr,*entry=nullptr;
 lv_timer_t* timer=nullptr;
 std::function<void(bool)> done;
 Stage stage=Home;
 wg::Status current{},expected{},left{},right{};
 bool pending=false,owned=false,unknown=false;
 unsigned epoch=0;uint32_t started=0;
 double step=1,speed=30;int count=3;bool edit_count=false;
 std::string message;
 void render();
 void act(Action);
 void fresh(std::function<void(const wg::Status&)>);
 void run(const std::string&,std::function<void(const wg::Status&)>);
 void fail(const std::string&,bool);
 void lift_after_home(const wg::Status&);
 void finish(bool);
 void edit(bool);
 void label(const std::string&,int,int,int,const lv_font_t*);
 void button(const char*,Action,int,int,int,int=48,bool=false);
 static void click(lv_event_t*);
 static void tick(lv_timer_t*);
};
