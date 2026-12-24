#include "setup_wizard.h"
#include "cfs_panel.h"
#include "madman_mascots.h"
#include "cfs_model.h"
#include "state.h"
#include "spdlog/spdlog.h"
#include <string>

namespace {
static const unsigned palette[] = {0xFFFFFF,0x111111,0x808080,0xC9BCA7,0xE53935,0xFB8C00,0xFDD835,0x8BC34A,
0x008A48,0x00B8D4,0x1976D2,0x183A80,0x7E57C2,0xCC2591,0xF5A9C9,0x795548};
void color_bg(lv_obj_t* o,unsigned rgb) {
    lv_obj_set_style_bg_color(o,lv_color_hex(rgb),LV_PART_MAIN);
    lv_obj_set_style_bg_opa(o,LV_OPA_COVER,LV_PART_MAIN);
}
void enable(lv_obj_t* o,bool en) {
    if(en) lv_obj_clear_state(o,LV_STATE_DISABLED); else lv_obj_add_state(o,LV_STATE_DISABLED);
}
void pos(lv_obj_t* o,int x,int y,int w,int h) {
    lv_obj_set_pos(o,LV_PCT(x),LV_PCT(y));
    lv_obj_set_size(o,LV_PCT(w),LV_PCT(h));
}
lv_obj_t* lbl(lv_obj_t* p,const char* t,int x,int y,int w,int h) {
    auto* l=lv_label_create(p); lv_label_set_text(l,t); pos(l,x,y,w,h); return l;
}
}
lv_obj_t* CfsPanel::button(const char* text,int x,int y,int w,int h) {
    auto* b=lv_btn_create(panel); pos(b,x,y,w,h);
    auto* l=lv_label_create(b); lv_label_set_text(l,text); lv_obj_center(l);
    maniacs::decorate(b,l,text);
    lv_obj_add_event_cb(b,event,LV_EVENT_CLICKED,this); return b;
}
CfsPanel::CfsPanel(KWebSocketClient& w,std::mutex& l):ws(w),lock(l) {
    panel=lv_obj_create(lv_scr_act());
    lv_obj_set_size(panel,LV_PCT(100),LV_PCT(100));
    lv_obj_set_style_pad_all(panel,6,0);
    lv_obj_clear_flag(panel,LV_OBJ_FLAG_SCROLLABLE);
    color_bg(panel,0x000000);
    title=lbl(panel,"CFS-C  |  Filament",2,1,58,8);
    lv_obj_set_style_text_font(title,&lv_font_montserrat_20,0);
    button("Back",82,0,17,9);
    for(int i=0;i<4;i++) {
        units[i]=button(("Box "+std::to_string(i+1)).c_str(),2+i*24,11,22,9);
        slots[i]=button("",2+i*24,23,22,16);
        lv_obj_set_style_pad_all(slots[i],3,0);
        chips[i]=lv_obj_create(slots[i]);
        lv_obj_set_size(chips[i],LV_PCT(30),LV_PCT(85));
        lv_obj_align(chips[i],LV_ALIGN_LEFT_MID,0,0);
        lv_obj_clear_flag(chips[i],LV_OBJ_FLAG_CLICKABLE|LV_OBJ_FLAG_SCROLLABLE);
        lv_obj_set_style_border_color(chips[i],lv_color_hex(0x9EA8B2),0);
        lv_obj_set_style_border_width(chips[i],1,0);
        auto* old=lv_obj_get_child(slots[i],0); lv_obj_del(old);
        slot_labels[i]=lv_label_create(slots[i]);
        lv_obj_set_width(slot_labels[i],LV_PCT(65));
        lv_label_set_long_mode(slot_labels[i],LV_LABEL_LONG_CLIP);
        lv_obj_align(slot_labels[i],LV_ALIGN_RIGHT_MID,0,0);
    }
    selected_label=lbl(panel,"Select a slot",2,41,66,6);
    for(int i=0;i<16;i++) {
        auto* b=button("",2+(i%8)*8,49+(i/8)*11,7,9);
        color_bg(b,palette[i]);
        lv_obj_set_style_border_color(b,lv_color_hex(0x9EA8B2),0);
        lv_obj_set_style_border_width(b,2,0);
        // Store index as a non-owning integer in the object's user data.
        lv_obj_set_user_data(b,reinterpret_cast<void*>(static_cast<uintptr_t>(i+1)));
    }
    preview=lv_obj_create(panel); pos(preview,69,41,12,10);
    lv_obj_clear_flag(preview,LV_OBJ_FLAG_SCROLLABLE|LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_border_width(preview,1,0);
    rgb_label=lbl(panel,"#000000",83,42,16,7);
    for(int i=0;i<3;i++){
        lbl(panel,i==0?"R":i==1?"G":"B",69,53+i*6,4,6);
        sliders[i]=lv_slider_create(panel);
        pos(sliders[i],75,54+i*6,23,2);
        lv_slider_set_range(sliders[i],0,255);
        lv_obj_set_style_bg_color(sliders[i],lv_color_hex(i==0?0xE53935:i==1?0x43A047:0x1976D2),LV_PART_INDICATOR);
        lv_obj_add_event_cb(sliders[i],event,LV_EVENT_VALUE_CHANGED,this);
    }
    apply_btn=button("Apply color",2,75,29,10);
    open_btn=button("Cutter OPEN",35,75,30,10);
    close_btn=button("Cutter CLOSE",69,75,29,10);
    status=lbl(panel,"Waiting for printer...",2,88,63,10);
    lv_label_set_long_mode(status,LV_LABEL_LONG_WRAP);
    lv_obj_set_style_text_font(status,&lv_font_montserrat_14,0);
    cutter_status=lbl(panel,"Cutter: unknown",67,88,31,10);
    lv_obj_set_style_text_font(cutter_status,&lv_font_montserrat_14,0);
    ws.register_method_callback("notify_gcode_response","cfs_cutter_status",[this](json& msg){
        auto params=cfsc::field(msg,"params");
        if(!params.is_array() || params.empty() || !params[0].is_string()) return;
        auto line=params[0].get<std::string>();
        auto at=line.find("切刀电机位置状态");
        if(at==std::string::npos) return;
        auto colon=line.find(':',at);
        if(colon==std::string::npos) return;
        auto val=line.substr(colon+1);
        val.erase(std::remove_if(val.begin(),val.end(),[](char c){return std::isspace(static_cast<unsigned char>(c));}),val.end());
        std::lock_guard<std::mutex> guard(lock);
        cutter_readback=true;
        spdlog::info("Native cutter position readback: {}",val);
        auto text=std::string("Cutter position: ")+(val=="1"||val=="2"?val:"Unknown");
        lv_label_set_text(cutter_status,text.c_str());
    });
    lv_obj_add_flag(panel,LV_OBJ_FLAG_HIDDEN);
    timer=lv_timer_create(tick,500,this);
    set_color(0);
}
void CfsPanel::tick(lv_timer_t* t) { auto* self=static_cast<CfsPanel*>(t->user_data); if(self->showing) self->refresh(); }
void CfsPanel::foreground() {
    showing=true; dirty=false; verifying=false; message("Read live CFS status");
    lv_obj_clear_flag(panel,LV_OBJ_FLAG_HIDDEN); lv_obj_move_foreground(panel);
    select_slot(selected); refresh();
}
void CfsPanel::message(const std::string& msg) {lv_label_set_text(status,msg.c_str());}
void CfsPanel::set_color(unsigned color) {
    chosen=color; color_bg(preview,color);
    lv_label_set_text(rgb_label,("#"+cfsc::hex(chosen)).c_str());
    for(int i=0;i<3;i++) lv_slider_set_value(sliders[i],(chosen>>(16-8*i))&255,LV_ANIM_OFF);
}
void CfsPanel::select_unit(int i) { addr=i; selected=0; select_slot(0); refresh(); }
void CfsPanel::select_slot(int i) {
    selected=i; dirty=false;
    auto box=cfsc::field(State::get_instance()->snapshot(),"box");
    unsigned v=0;
    if(cfsc::rgb(cfsc::slot(cfsc::unit(box,addr),"color_value",i),v)) set_color(v);
    else set_color(0);
    lv_label_set_text(selected_label,("Edit Box "+std::to_string(addr)+" / Slot "+std::string(1,'A'+selected)).c_str());
}
void CfsPanel::refresh() {
    auto state=State::get_instance()->snapshot();
    auto box=cfsc::field(state,"box");
    auto u=cfsc::unit(box,addr);
    bool on=cfsc::online(u);
    bool can=ws.isConnected() && cfsc::idle(state);
    if(!dirty&&!pending) {
        unsigned current=0;
        if(cfsc::rgb(cfsc::slot(u,"color_value",selected),current) && current!=chosen) set_color(current);
    }
    if(!ws.isConnected()) lv_label_set_text(cutter_status,"Cutter: offline");
    if(pending && lv_tick_elaps(started)>45000) {
        pending=false; verifying=false; ++operation; message("No reply. Check console.");
    }
    for(int i=0;i<4;i++) {
        bool connected=cfsc::online(cfsc::unit(box,i+1));
        enable(units[i],connected&&!pending);
        lv_obj_set_style_border_width(units[i],addr==i+1?3:2,0);
        lv_obj_set_style_border_color(units[i],lv_color_hex(addr==i+1?0x5CC8FF:0x91A0AD),0);
        enable(slots[i],on&&!pending);
        lv_obj_set_style_border_width(slots[i],selected==i?3:2,0);
        lv_obj_set_style_border_color(slots[i],lv_color_hex(selected==i?0x5CC8FF:0x91A0AD),0);
        unsigned v=0;
        bool valid=cfsc::rgb(cfsc::slot(u,"color_value",i),v);
        color_bg(chips[i],valid?v:0x505761);
        auto name=std::string("Slot ")+static_cast<char>('A'+i);
        if(cfsc::str(cfsc::field(u,"filament"))==std::string(1,'A'+i)) name+=" *";
        name+="\n"+(valid?"#"+cfsc::hex(v):"Unset");
        lv_label_set_text(slot_labels[i],name.c_str());
    }
    enable(apply_btn,can&&on&&dirty&&!pending);
    bool can_cut=ws.isConnected() && cfsc::cutter_ready(state);
    enable(open_btn,can_cut&&!pending); enable(close_btn,can_cut&&!pending);
    if(verifying) {
        unsigned actual=0;
        if(cfsc::rgb(cfsc::slot(cfsc::unit(box,pending_addr),"color_value",pending_slot),actual) && actual==pending_color) {
            verifying=false; pending=false; dirty=false; message("Color saved and verified.");
        }
    }
}
void CfsPanel::event(lv_event_t* e) {
    auto* self=static_cast<CfsPanel*>(lv_event_get_user_data(e));
    auto* target=lv_event_get_current_target(e);
    if(lv_event_get_code(e)==LV_EVENT_VALUE_CHANGED) {
        if(self->pending)return;
        unsigned rgb=0;
        for(int i=0;i<3;i++)rgb|=static_cast<unsigned>(lv_slider_get_value(self->sliders[i]))<<(16-8*i);
        self->set_color(rgb); self->dirty=true; self->refresh(); return;
    }
    for(int i=0;i<4;i++) {
        if(target==self->units[i]) {self->select_unit(i+1);return;}
        if(target==self->slots[i]) {self->select_slot(i);self->refresh();return;}
    }
    if(target==self->apply_btn){self->execute(0);return;}
    if(target==self->open_btn || target==self->close_btn) {
        if(self->pending)return;
        static const char* buttons[]={"Confirm","Cancel",""};
        bool open=target==self->open_btn;
        auto* m=lv_msgbox_create(NULL,open?"Open cutter":"Close cutter","Keep fingers clear. Only cycle while the printer and CFS are idle.",buttons,false);
        lv_obj_center(m);
        lv_obj_set_user_data(m,reinterpret_cast<void*>(static_cast<uintptr_t>(open?1:2)));
        lv_obj_add_event_cb(m,[](lv_event_t* ev){
            auto* s=static_cast<CfsPanel*>(lv_event_get_user_data(ev));
            auto* box=lv_event_get_current_target(ev);
            int action=static_cast<int>(reinterpret_cast<uintptr_t>(lv_obj_get_user_data(box)));
            bool confirm=lv_msgbox_get_active_btn(box)==0;
            lv_msgbox_close(box);
            if(confirm)s->execute(action);
        },LV_EVENT_VALUE_CHANGED,self);
        return;
    }
    auto index=reinterpret_cast<uintptr_t>(lv_obj_get_user_data(target));
    if(index>=1&&index<=16) {
        if(!self->pending){self->set_color(palette[index-1]);self->dirty=true;self->refresh();}
        return;
    }
    // Back, the only other button.
    if(!self->pending){self->showing=false;lv_obj_add_flag(self->panel,LV_OBJ_FLAG_HIDDEN);setup_wizard::return_from("colors");}
}
void CfsPanel::execute(int action) {
    auto cached=State::get_instance()->snapshot();
    if(pending || !ws.isConnected() || !(action==0?cfsc::idle(cached):cfsc::cutter_ready(cached))) {
        message("Printer/CFS must be idle and connected.");
        spdlog::warn("CFS action {} blocked by cached preflight",action);return;
    }
    spdlog::info("CFS action {} requested (0=color, 1=open, 2=close)",action);
    pending=true; verifying=false; cutter_readback=false; started=lv_tick_get();
    const unsigned token=++operation;
    pending_addr=addr;pending_slot=selected;pending_color=chosen;
    message("Checking printer..."); refresh();
    json objects={{"box",nullptr},{"webhooks",nullptr},{"print_stats",nullptr},{"idle_timeout",nullptr},{"virtual_sdcard",nullptr}};
    // Run registration and dispatch on the websocket event loop.
    ws.loop()->queueInLoop([this,action,token,objects](){
    ws.send_jsonrpc("printer.objects.query",{{"objects",objects}},[this,action,token](json& reply){
        std::lock_guard<std::mutex> guard(lock);
        if(!pending || token!=operation || lv_tick_elaps(started)>45000) return;
        auto fresh=cfsc::field(cfsc::field(reply,"result"),"status");
        if(!ws.isConnected()|| !(action==0?cfsc::idle(fresh):cfsc::cutter_ready(fresh)) || (action==0&&!cfsc::online(cfsc::unit(cfsc::field(fresh,"box"),pending_addr)))) {
            spdlog::warn("CFS action {} blocked by fresh preflight",action);
            pending=false;message("Blocked: printer/CFS not idle or connected.");return;
        }
        auto script=action==0?cfsc::color_script(pending_addr,pending_slot,pending_color):cfsc::cutter_script(action==1);
        spdlog::info("CFS dispatch: {}",script);
        message(action==0?"Writing color...":"Moving cutter...");
        ws.send_jsonrpc("printer.gcode.script",{{"script",script}},[this,action,token](json& result){
            std::lock_guard<std::mutex> guard(lock);
            if(!pending || token!=operation || lv_tick_elaps(started)>45000)return;
            if(result.contains("error") || !result.contains("result")) {
                spdlog::warn("CFS action {} failed: {}",action,result.dump());
                pending=false; message("Command failed. See console.");return;
            }
            spdlog::info("CFS action {} accepted by Moonraker",action);
            if(action==0){verifying=true;message("Awaiting color readback.");}
            else{pending=false;message(cutter_readback?"Cutter response received.":"Cutter command sent; position unconfirmed.");}
        });
    });
    });
}
