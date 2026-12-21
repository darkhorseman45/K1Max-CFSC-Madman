#ifndef __EXTRUDER_PANEL_H__
#define __EXTRUDER_PANEL_H__

#include "websocket_client.h"
#include "notify_consumer.h"
#include "spoolman_panel.h"
#include "numpad.h"
#include "cfs_panel.h"
#include "filament_model.h"
#include "lvgl/lvgl.h"
#include <array>
#include <vector>
#include <string>

class ExtruderPanel : public NotifyConsumer {
 public:
  ExtruderPanel(KWebSocketClient &,std::mutex &,Numpad &,SpoolmanPanel &);
  ~ExtruderPanel();
  void foreground();
  void show_picker();
  void show_spools();
  void show_colors();
  void enable_spoolman();
  void consume(json &);
 private:
  KWebSocketClient &ws;
  lv_obj_t *panel_cont,*temp_status,*filament_status,*status;
  lv_obj_t *spool_btn,*load_btn,*unload_btn,*extrude_btn,*retract_btn,*cooldown_btn;
  lv_obj_t *temp_select,*length_select,*speed_select;
  lv_obj_t *picker=nullptr,*picker_status=nullptr,*confirm_load=nullptr,*picker_unload=nullptr,*picker_cool=nullptr,*picker_back=nullptr,*picker_temp=nullptr,*picker_result=nullptr;
  lv_obj_t *spool_setup=nullptr,*spool_type=nullptr,*spool_info=nullptr,*spool_save=nullptr,*spool_result=nullptr;
  std::array<lv_obj_t*,4> spool_units{},spool_cards{},spool_labels{},spool_chips{};
  int spool_addr=1,spool_index=0;
  std::vector<std::string> spool_names;
  std::string spool_notice,spool_command;
  bool paused_native=false;
  std::string change_notice;
  void close_spools();
  void refresh_spools(const json&);
  void save_spool();

  std::array<lv_obj_t*,16> slot_buttons{};
  SpoolmanPanel &spoolman_panel;
  CfsPanel cfs_panel;
  lv_timer_t* timer=nullptr;
  bool pending=false,showing=false;
  unsigned operation=0;
  uint32_t started=0;
  // Track native actions independently of a potentially missing RPC reply.
  bool native_dispatched=false,native_ack=false,readback_pending=false,native_transition_possible=false;
  unsigned readback_id=0,good_readbacks=0;
  uint32_t last_readback=0,ack_time=0;
  filament::Action native_action=filament::Action::Load;
  std::string native_slot;
  bool status_query_pending=false;
  uint32_t last_status_query=0;
  unsigned status_query_id=0;
  void request_status();
  void request_readback(unsigned token);
  int temperature=230,length=10,speed=3;
  std::string selected_slot;
  lv_obj_t* button(lv_obj_t*,const char*,int,int,int,int,lv_event_cb_t);
  lv_obj_t* selector(const char*,int,const char**,int);
  void refresh();
  void close_picker();
  void refresh_picker(const json&);
  void message(const std::string&);
  void start_action(filament::Action,const std::string& slot="");
  void finish(unsigned,const std::string&);
};
#endif
