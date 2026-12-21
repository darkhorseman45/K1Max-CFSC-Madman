#pragma once
#include "websocket_client.h"
#include "lvgl/lvgl.h"
#include <array>
#include <mutex>
#include <string>
#include <vector>

class CfsTipLabPanel {
public:
 CfsTipLabPanel(KWebSocketClient& w,std::mutex& l);
 void foreground();
private:
 KWebSocketClient& ws;
 std::mutex& lock;
 lv_obj_t *panel,*material,*slot,*back,*stop,*status,*step_text,*prev,*next,*add,*remove,*up,*down,
          *apply,*save,*reload,*undo,*discard,*test,*unload,*test_status,*purge,*cool,*save_tested,*minus_purge,*plus_purge,*set_material,*slot_info;
 std::array<lv_obj_t*,4> fields{}, values{};
 lv_obj_t *dialog=nullptr,*edit_input=nullptr;
 lv_timer_t* timer;
 bool showing=false, available=false, ready=false, running=false, pending=false,
      querying=false, modified=false, dirty=false, external=false, can_undo=false;
 int purge_mm=60;
 bool lab_v2=false, tested=false;
 unsigned query_token=0, command_token=0;
 uint32_t queried_at=0;
 std::string rev, draft_rev, profile, unload_result;
 json profiles,material_catalog,slot_materials;
 std::vector<std::string> occupied;
 std::vector<std::string> names;
 std::vector<double> draft;
 size_t step=0;
 int editing=-1;
 lv_obj_t* label(const char*,int,int,int,int);
 lv_obj_t* button(const char*,int,int,int,int);
 lv_obj_t* dropdown(const char*,int,int,int,int);
 void select_slot_profile();
 void refresh(); void update(const json&); void load_draft(); void paint(); void controls();
 void field_editor(int); void close_editor(bool);
 void confirm(const std::string&, const std::string&, const std::string&);
 void execute(const std::string&);
 void unload_current();
 std::string args() const;
 static void event(lv_event_t*);
 static void tick(lv_timer_t*);
};
