#pragma once
#include "lvgl/lvgl.h"
#include "websocket_client.h"
#include "zoffset_model.h"
#include <mutex>
#include <string>
#include <cstdint>

class ZOffsetPanel {
 public:
  ZOffsetPanel(KWebSocketClient&,std::mutex&);
  void foreground();
 private:
  KWebSocketClient& ws;
  std::mutex& lock;
  lv_obj_t *panel,*live_text,*saved_text,*candidate_text,*status_text,*paper,*bed,*nozzle,*mesh,*step,
   *start,*up,*down,*save,*save_live,*apply,*abort,*back,*refresh_btn,*stop,*dialog=nullptr;
  lv_timer_t* timer;
  zcal::Status current,before;
  zcal::Args args;
  zcal::Action action=zcal::Action::Start;
  bool visible=false,querying=false,pending=false,checking=false,uncertain=false,verifying=false;
  uint64_t query_id=0,command_id=0;
  uint32_t query_at=0,command_at=0,last_state=0;
  std::string message;
  lv_obj_t* label(const char*,int,int,int,int);
  lv_obj_t* button(const char*,int,int,int,int);
  lv_obj_t* dropdown(const char*,int,int,int,int);
  void controls();
  void refresh();
  void update(const json&);
  zcal::Args settings()const;
  void request(zcal::Action,bool);
  void dispatch(zcal::Action,zcal::Args);
  void hide();
  static void click(lv_event_t*);
  static void tick(lv_timer_t*);
};
