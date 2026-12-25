#pragma once
#include "lvgl/lvgl.h"
#include "websocket_client.h"
#include "wipe_purge_model.h"
#include "wipe_guide.h"
#include <mutex>
class WipePurgePanel {
public:
 WipePurgePanel(KWebSocketClient&,std::mutex&);
 void foreground();
private:
 KWebSocketClient& ws;
 std::mutex& lock;
 WipeGuide guide;
 lv_obj_t *guide_btn=nullptr;
 lv_obj_t *panel,*wipe,*purge,*back,*refresh_btn,*stop,*save,*preview,*test,*heading,*status,*summary,*dialog=nullptr,*entry=nullptr;
 std::array<lv_obj_t*,10> fields{},names{},values{};
 lv_timer_t* timer;
 wp::Status current;
 wp::Kind kind=wp::Kind::Wipe;
 wp::Action action=wp::Action::Save;
 wp::Values drafts[2]={wp::draft(wp::Kind::Wipe),wp::draft(wp::Kind::Purge)},requested{};
 bool loaded[2]={false,false},dirty[2]={false,false};
 bool visible=false,querying=false,pending=false,checking=false,verifying=false,uncertain=false;
 uint64_t query_id=0,command_id=0;
 uint32_t query_at=0,command_at=0,last_state=0;
 int editing=-1;
 std::string message;
 int index()const{return kind==wp::Kind::Wipe?0:1;}
 wp::Values& draft(){return drafts[index()];}
 const wp::Values& draft()const{return drafts[index()];}
 lv_obj_t* label(const char*,int,int,int,int);
 lv_obj_t* button(const char*,int,int,int,int,uint32_t=0x151b22);
 void controls();
 void paint();
 void refresh();
 void update(const json&);
 void edit(int);
 void finish_edit(bool);
 void request(wp::Action);
 void dispatch(wp::Action,wp::Values);
 void hide();
 static void click(lv_event_t*);
 static void tick(lv_timer_t*);
};

