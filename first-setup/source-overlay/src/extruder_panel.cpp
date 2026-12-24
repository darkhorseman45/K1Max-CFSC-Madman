#include "setup_wizard.h"
#include "extruder_panel.h"
#include "madman_mascots.h"
#include "state.h"
#include "spdlog/spdlog.h"
#include <cstdio>
#include <algorithm>
#include <cstring>

namespace {
constexpr unsigned BG=0x08090B,PANEL=0x101418,BORDER=0x91A0AD,TEXT=0xE4E9ED,MUTED=0xAEBBC5,BLUE=0x39B7FF,GREEN=0x65D88F;
using filament::Action;
const char* temps[]={"180","190","200","210","220","230","240","250","260",""};
const char* lengths[]={"5","10","15","20","25","30","35","50",""};
const char* speeds[]={"1","2","3","5","8","10",""};
const char* caption(Action a){
  switch(a){case Action::Load:return "Load";case Action::Unload:return "Unload";
    case Action::Extrude:return "Extrude";case Action::Retract:return "Retract";default:return "Cooldown";}
}
void enable(lv_obj_t* o,bool b){if(b)lv_obj_clear_state(o,LV_STATE_DISABLED);else lv_obj_add_state(o,LV_STATE_DISABLED);}
lv_obj_t* label(lv_obj_t* p,const char* s,int x,int y,int w,const lv_font_t* f,unsigned c=TEXT) {
    auto* o=lv_label_create(p);lv_obj_set_pos(o,x,y);lv_obj_set_width(o,w);
    lv_obj_set_style_text_font(o,f,0);lv_obj_set_style_text_color(o,lv_color_hex(c),0);
    lv_obj_set_style_text_align(o,LV_TEXT_ALIGN_CENTER,0);lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);
    lv_label_set_text(o,s);lv_obj_clear_flag(o,LV_OBJ_FLAG_CLICKABLE);return o;
}
void panel_style(lv_obj_t* o) {
    lv_obj_set_style_bg_color(o,lv_color_hex(BG),0);lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
    lv_obj_set_style_pad_all(o,0,0);lv_obj_set_style_border_width(o,0,0);lv_obj_set_style_radius(o,0,0);
    lv_obj_clear_flag(o,LV_OBJ_FLAG_SCROLLABLE);
}
void btn_style(lv_obj_t* o) {
    lv_obj_set_style_bg_color(o,lv_color_hex(PANEL),0);lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
    lv_obj_set_style_border_color(o,lv_color_hex(BORDER),0);lv_obj_set_style_border_width(o,2,0);
    lv_obj_set_style_border_opa(o,LV_OPA_COVER,0);lv_obj_set_style_radius(o,7,0);
    lv_obj_set_style_shadow_width(o,0,0);lv_obj_set_style_pad_all(o,3,0);
}
json query_objects() {
    return {{"box",nullptr},{"webhooks",nullptr},{"print_stats",nullptr},{"idle_timeout",nullptr},{"virtual_sdcard",nullptr},{"extruder",nullptr},{filament::DXC_OBJECT,nullptr},{"pause_resume",nullptr},{"cfs_tip_lab",json::array({"lab_version","can_edit","running","revision","materials","slots","paused_change"})}};
}
const char* get_text(lv_obj_t* m){auto i=lv_btnmatrix_get_selected_btn(m);return lv_btnmatrix_get_btn_text(m,i);}
std::string rpc_error(const json& reply){
    auto error=cfsc::field(reply,"error");
    if(error.is_object()) {
        auto msg=cfsc::str(cfsc::field(error,"message"));if(!msg.empty())return msg;
    }
    return "Printer rejected command. See console.";
}
}
lv_obj_t* ExtruderPanel::button(lv_obj_t* p,const char* text,int x,int y,int w,int h,lv_event_cb_t cb) {
    auto* o=lv_btn_create(p);lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);btn_style(o);
    auto* l=lv_label_create(o);lv_label_set_text(l,text);lv_obj_set_style_text_font(l,&lv_font_montserrat_20,0);
    lv_obj_set_style_text_color(l,lv_color_hex(TEXT),0);lv_obj_center(l);
    maniacs::decorate(o,l,text);
    lv_obj_add_event_cb(o,cb,LV_EVENT_CLICKED,this);return o;
}
lv_obj_t* ExtruderPanel::selector(const char* title,int y,const char** values,int selected) {
    label(panel_cont,title,395,y,385,&lv_font_montserrat_16,MUTED);
    auto* o=lv_btnmatrix_create(panel_cont);lv_obj_set_pos(o,397,y+24);lv_obj_set_size(o,385,46);
    lv_btnmatrix_set_map(o,values);lv_btnmatrix_set_btn_ctrl_all(o,LV_BTNMATRIX_CTRL_CHECKABLE);
    lv_btnmatrix_set_one_checked(o,true);lv_btnmatrix_set_btn_ctrl(o,selected,LV_BTNMATRIX_CTRL_CHECKED);
    lv_obj_set_style_pad_all(o,3,LV_PART_MAIN);lv_obj_set_style_pad_column(o,3,LV_PART_MAIN);
    lv_obj_set_style_bg_color(o,lv_color_hex(BG),LV_PART_MAIN);
    lv_obj_set_style_border_width(o,0,LV_PART_MAIN);
    lv_obj_set_style_border_width(o,2,LV_PART_ITEMS);lv_obj_set_style_border_color(o,lv_color_hex(BORDER),LV_PART_ITEMS);
    lv_obj_set_style_bg_color(o,lv_color_hex(PANEL),LV_PART_ITEMS);
    lv_obj_set_style_text_color(o,lv_color_hex(TEXT),LV_PART_ITEMS);
    lv_obj_set_style_bg_color(o,lv_color_hex(0x185B80),LV_PART_ITEMS|LV_STATE_CHECKED);
    lv_obj_set_style_text_font(o,&lv_font_montserrat_14,LV_PART_ITEMS);
    lv_obj_add_event_cb(o,[](lv_event_t* e){
        auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));
        auto* target=lv_event_get_target(e);const char* v=get_text(target);if(!v||!*v)return;
        int n=std::atoi(v);
        if(target==s->temp_select)s->temperature=n;
        else if(target==s->length_select)s->length=n;
        else if(target==s->speed_select)s->speed=n;
    },LV_EVENT_VALUE_CHANGED,this);
    return o;
}
ExtruderPanel::ExtruderPanel(KWebSocketClient &w,std::mutex &lock,Numpad &,SpoolmanPanel &sm)
 : NotifyConsumer(lock),ws(w),panel_cont(lv_obj_create(lv_scr_act())),spoolman_panel(sm),cfs_panel(ws,lock)
{
    // K1 Max FB1 runs at 800x480. All controls fit on one screen without
    // scrolling, and manual nozzle jogs are not confused with CFS cycles.
    lv_obj_set_size(panel_cont,LV_PCT(100),LV_PCT(100));panel_style(panel_cont);
    lv_obj_move_background(panel_cont);
    label(panel_cont,"Manual extrusion",18,12,320,&lv_font_montserrat_20);
    temp_status=label(panel_cont,"Nozzle: -- / -- C",348,16,285,&lv_font_montserrat_16,MUTED);
    button(panel_cont,"Back",650,4,140,44,[](lv_event_t* e){
        auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));s->showing=false;lv_obj_move_background(s->panel_cont);
    });
    label(panel_cont,"CFS-C filament",20,65,350,&lv_font_montserrat_20);
    filament_status=label(panel_cont,"Reading CFS status...",20,98,350,&lv_font_montserrat_16,MUTED);
    load_btn=button(panel_cont,"Change filament",20,140,350,58,[](lv_event_t* e){
        auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));s->show_picker();
    });
    unload_btn=button(panel_cont,"Unload from CFS",20,208,350,58,[](lv_event_t* e){
        static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->start_action(Action::Unload);
    });
    auto* spool_setup_link=button(panel_cont,"Spool setup",20,276,170,56,[](lv_event_t* e){
        static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->show_spools();
    });
    auto* color_link=button(panel_cont,"Colors / cutter",200,276,170,56,[](lv_event_t* e){
        static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->show_colors();
    });
    lv_obj_set_style_text_font(lv_obj_get_child(spool_setup_link,0),&lv_font_montserrat_16,0);
    lv_obj_set_style_text_font(lv_obj_get_child(color_link,0),&lv_font_montserrat_16,0);
    cooldown_btn=button(panel_cont,"Cooldown nozzle",20,342,350,56,[](lv_event_t* e){
        static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->start_action(Action::Cooldown);
    });
    spool_btn=button(panel_cont,"Spoolman",20,342,350,56,[](lv_event_t* e){
        static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->spoolman_panel.foreground();
    });
    lv_obj_add_flag(spool_btn,LV_OBJ_FLAG_HIDDEN);
    label(panel_cont,"Manual nozzle controls",395,65,385,&lv_font_montserrat_20);
    temp_select=selector("Nozzle temperature (C)",101,temps,5);
    length_select=selector("Extrude / retract length (mm)",175,lengths,1);
    speed_select=selector("Extrude / retract speed (mm/s)",249,speeds,2);
    extrude_btn=button(panel_cont,"Extrude",397,342,184,56,[](lv_event_t* e){
        static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->start_action(Action::Extrude);
    });
    retract_btn=button(panel_cont,"Retract",595,342,187,56,[](lv_event_t* e){
        static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->start_action(Action::Retract);
    });
    status=label(panel_cont,"Select a CFS operation or a manual nozzle jog.",12,420,776,&lv_font_montserrat_16);
    timer=lv_timer_create([](lv_timer_t* t){static_cast<ExtruderPanel*>(t->user_data)->refresh();},500,this);
    ws.register_notify_update(this);
}
ExtruderPanel::~ExtruderPanel(){
    ws.unregister_notify_update(this);if(timer)lv_timer_del(timer);
    if(picker)lv_obj_del(picker);
    if(spool_setup)lv_obj_del(spool_setup);
    if(panel_cont)lv_obj_del(panel_cont);
}
void ExtruderPanel::enable_spoolman() {
    // Preserve the optional Spoolman management button without covering
    // the cooldown control: split the bottom-left row.
    lv_obj_set_size(cooldown_btn,170,56);lv_obj_set_pos(spool_btn,200,342);lv_obj_set_size(spool_btn,170,56);
    lv_label_set_text(lv_obj_get_child(cooldown_btn,0),"Cooldown");lv_obj_clear_flag(spool_btn,LV_OBJ_FLAG_HIDDEN);
}
void ExtruderPanel::foreground(){
    showing=true;lv_obj_move_foreground(panel_cont);if(!pending)request_status();refresh();
}
void ExtruderPanel::consume(json&) {
    // The State object already receives these notifications. The UI timer
    // reads a coherent snapshot instead of updating from partial deltas.
}
void ExtruderPanel::message(const std::string& msg){
    // Keep error messages readable on the 800x480 display.
    auto display=msg.substr(0,180);lv_label_set_text(status,display.c_str());
    if(picker_result){change_notice=display;lv_label_set_text(picker_result,display.c_str());}
    if(spool_result){spool_notice=display;lv_label_set_text(spool_result,display.c_str());}
}
void ExtruderPanel::refresh(){
    if(!showing&&!picker&&!spool_setup&&!pending)return;
    const auto state=State::get_instance()->snapshot();const auto box=cfsc::field(state,"box");
    const auto nozzle=cfsc::field(state,"extruder");
    auto t=cfsc::field(nozzle,"temperature"),goal=cfsc::field(nozzle,"target");
    if(t.is_number()&&goal.is_number())lv_label_set_text_fmt(temp_status,"Nozzle: %d / %d C",(int)t.get<double>(),(int)goal.get<double>());
    auto physical=filament::path_state(state);
    std::string current=filament::sensor_text(state);
    if(physical==filament::PathState::Clear)current+="\nUnloaded";
    else if(physical==filament::PathState::Loaded)current+="\nLoaded";
    else if(physical==filament::PathState::Partial)current+="\nFilament partly in path";
    else current+="\nWaiting for both sensors";
    if(!ws.isConnected())current="Printer offline";
    lv_label_set_text(filament_status,current.c_str());
    enable(load_btn,!pending);
    enable(unload_btn,!pending);
    enable(extrude_btn,!pending);
    enable(retract_btn,!pending);
    enable(cooldown_btn,!pending);
    if(picker)refresh_picker(state);
    if(spool_setup)refresh_spools(state);
    if(!pending&&(showing||picker||spool_setup)&&ws.isConnected()&&
       lv_tick_elaps(last_status_query)>=(status_query_pending?6000u:2000u))request_status();
    // Readback RPCs are independent of the original gcode RPC, and never
    // issue a second motion command. Keep at most one recent query in flight.
    if(pending&&native_dispatched&&ws.isConnected()&&
       lv_tick_elaps(last_readback)>=(readback_pending?6000u:2000u)){
        request_readback(operation);
    }
    if(pending&&lv_tick_elaps(started)>600000){
        finish(operation,"CFS status/command reply unavailable. Check printer and console.");
    }
}
void ExtruderPanel::show_picker(){
    if(picker||spool_setup||pending)return;
    if(!ws.isConnected()){message("Printer offline.");return;}
    picker=lv_obj_create(lv_layer_top());lv_obj_set_size(picker,800,480);lv_obj_set_pos(picker,0,0);panel_style(picker);
    lv_obj_add_flag(picker,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_move_foreground(picker);selected_slot.clear();change_notice.clear();
    label(picker,"Change filament",10,12,222,&lv_font_montserrat_20);
    auto* emergency=button(picker,"E-STOP",245,4,125,43,[](lv_event_t* e){
        auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));
        s->ws.loop()->queueInLoop([s](){s->ws.send_jsonrpc("printer.emergency_stop");});
    });
    lv_obj_set_style_bg_color(emergency,lv_color_hex(0x802D35),0);
    label(picker,"Idle temp:",380,15,108,&lv_font_montserrat_16);
    picker_temp=lv_dropdown_create(picker);lv_obj_set_pos(picker_temp,490,4);lv_obj_set_size(picker_temp,148,43);btn_style(picker_temp);
    lv_dropdown_set_options(picker_temp,"180 C\n190 C\n200 C\n210 C\n220 C\n230 C\n240 C\n250 C\n260 C");
    lv_dropdown_set_selected(picker_temp,std::max(0,std::min(8,(temperature-180)/10)));
    lv_obj_add_event_cb(picker_temp,[](lv_event_t* e){auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));s->temperature=180+10*lv_dropdown_get_selected(lv_event_get_target(e));},LV_EVENT_VALUE_CHANGED,this);
    picker_back=button(picker,"Back",652,4,138,43,[](lv_event_t* e){static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->close_picker();});
    for(int row=0;row<4;++row){
        label(picker,("Box "+std::to_string(row+1)).c_str(),8,66+row*77,85,&lv_font_montserrat_16);
        for(int col=0;col<4;++col){
            const int i=row*4+col;auto name=filament::slot_name(row+1,col);
            auto* b=button(picker,name.c_str(),100+col*173,52+row*77,166,68,[](lv_event_t* e){
                auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));auto* obj=lv_event_get_current_target(e);
                for(int n=0;n<16;++n)if(s->slot_buttons[n]==obj){
                    s->selected_slot=filament::slot_name(n/4+1,n%4);
                    s->refresh_picker(State::get_instance()->snapshot());break;
                }
            });
            slot_buttons[i]=b;
            auto* l=lv_obj_get_child(b,0);lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0);lv_obj_set_width(l,150);
            lv_obj_set_style_text_align(l,LV_TEXT_ALIGN_CENTER,0);
            auto* chip=lv_obj_create(b);lv_obj_set_size(chip,18,18);lv_obj_align(chip,LV_ALIGN_TOP_LEFT,4,3);
            lv_obj_set_style_border_width(chip,1,0);lv_obj_set_style_border_color(chip,lv_color_hex(BORDER),0);
            lv_obj_set_style_pad_all(chip,0,0);lv_obj_set_style_radius(chip,3,0);
            lv_obj_clear_flag(chip,LV_OBJ_FLAG_CLICKABLE|LV_OBJ_FLAG_SCROLLABLE);
        }
    }
    picker_status=label(picker,"Choose a spool slot.",10,361,780,&lv_font_montserrat_14,MUTED);
    picker_result=label(picker,"",10,384,780,&lv_font_montserrat_14);
    lv_label_set_long_mode(picker_result,LV_LABEL_LONG_DOT);
    auto action=[](lv_event_t* e){
        auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));auto* b=lv_event_get_current_target(e);
        if(b==s->picker_cool){s->start_action(Action::Cooldown);return;}
        bool load=b==s->confirm_load;
        static const char* buttons[]={"Continue","Cancel",""};
        auto* box=lv_msgbox_create(nullptr,load?"Load selected filament?":"Unload current filament?",
            "Confirm the nozzle is parked and the discharge area is clear. Keep hands away. A paused print stays paused.",buttons,false);
        lv_obj_set_width(box,570);lv_obj_center(box);
        lv_obj_set_user_data(box,reinterpret_cast<void*>(static_cast<uintptr_t>(load?1:2)));
        lv_obj_add_event_cb(box,[](lv_event_t* ev){
            auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(ev));auto* m=lv_event_get_current_target(ev);
            if(lv_msgbox_get_active_btn(m)==LV_BTNMATRIX_BTN_NONE)return;
            bool okay=lv_msgbox_get_active_btn(m)==0;bool load=reinterpret_cast<uintptr_t>(lv_obj_get_user_data(m))==1;
            lv_msgbox_close(m);
            if(okay&&s->picker)s->start_action(load?Action::Load:Action::Unload,s->selected_slot);
        },LV_EVENT_VALUE_CHANGED,s);
    };
    picker_unload=button(picker,"Unload current",10,415,250,54,action);
    confirm_load=button(picker,"Load selected",273,415,250,54,action);
    picker_cool=button(picker,"Cool nozzle",536,415,254,54,action);
    refresh_picker(State::get_instance()->snapshot());request_status();
}
void ExtruderPanel::close_picker(){
    if(picker&&!pending){lv_obj_del_async(picker);picker=nullptr;picker_status=nullptr;picker_result=nullptr;confirm_load=nullptr;selected_slot.clear();}
}
void ExtruderPanel::refresh_picker(const json& state){
    if(!picker)return;
    const auto box=cfsc::field(state,"box");
    const auto physical=filament::path_state(state);
    const bool clear=physical==filament::PathState::Clear;
    auto paused=cfsc::field(cfsc::field(state,"cfs_tip_lab"),"paused_change");
    auto paused_slot=cfsc::str(cfsc::field(paused,"slot"));
    bool in_pause=cfsc::str(cfsc::field(cfsc::field(state,"print_stats"),"state"))=="paused"&&cfsc::field(cfsc::field(state,"pause_resume"),"is_paused")==true;
    bool idle=filament::printer_idle(state)&&cfsc::cutter_ready(state);
    if(in_pause&&filament::valid_slot(paused_slot))selected_slot=paused_slot;
    for(int i=0;i<16;++i){
        const int addr=i/4+1,slot=i%4;auto name=filament::slot_name(addr,slot);
        auto u=cfsc::unit(box,addr);
        bool on=cfsc::online(u),avail=filament::available(box,addr,slot);
        std::string material=filament::material_name(box,name);
        if(material.size()>16)material=material.substr(0,15)+"...";
        const std::string text=name+"\n"+(!on?"Offline":!avail?"Empty":material.empty()?"Available":material);
        lv_label_set_text(lv_obj_get_child(slot_buttons[i],0),text.c_str());
        auto* chip=lv_obj_get_child(slot_buttons[i],1);
        unsigned color=0x41464B;cfsc::rgb(cfsc::slot(u,"color_value",slot),color);
        lv_obj_set_style_bg_color(chip,lv_color_hex(color),0);lv_obj_set_style_bg_opa(chip,LV_OPA_COVER,0);
        enable(slot_buttons[i],avail&&!pending&&(idle||(in_pause&&name==paused_slot)));
        lv_obj_set_style_border_color(slot_buttons[i],lv_color_hex(selected_slot==name?BLUE:BORDER),0);
        lv_obj_set_style_border_width(slot_buttons[i],selected_slot==name?3:2,0);
    }
    bool valid=filament::valid_slot(selected_slot)&&filament::available(box,selected_slot[1]-'0',selected_slot[2]-'A');
    bool online=ws.isConnected()&&!pending;
    bool can_load=in_pause?cfsc::field(paused,"load")==true:idle;
    bool can_unload=in_pause?cfsc::field(paused,"unload")==true:idle;
    enable(confirm_load,online&&valid&&clear&&can_load);
    enable(picker_unload,online&&can_unload&&physical!=filament::PathState::Clear&&physical!=filament::PathState::Unknown);
    enable(picker_cool,online&&idle);enable(picker_back,!pending);enable(picker_temp,online&&idle);
    if(in_pause){
        auto text=paused_slot.empty()?"Paused: native active slot unavailable. Inspect printer.":("Paused | replace "+paused_slot+" only; original print mapping retained.");
        lv_label_set_text(picker_status,text.c_str());
    }else if(!idle)lv_label_set_text(picker_status,"Waiting for idle printer and connected CFS-C.");
    else if(physical==filament::PathState::Unknown)lv_label_set_text(picker_status,"Waiting for cutter and DXC sensors...");
    else if(!clear)lv_label_set_text(picker_status,"Unload current filament, replace spool, then load selected.");
    else if(valid)lv_label_set_text(picker_status,("Selected "+selected_slot+" | nozzle "+std::to_string(temperature)+" C").c_str());
    else lv_label_set_text(picker_status,"Choose an available spool slot.");

}
void ExtruderPanel::show_colors(){
    if(picker||spool_setup||pending)return;
    cfs_panel.foreground();
}
void ExtruderPanel::show_spools(){
    if(spool_setup||picker||pending)return;
    spool_setup=lv_obj_create(lv_layer_top());lv_obj_set_size(spool_setup,800,480);lv_obj_set_pos(spool_setup,0,0);panel_style(spool_setup);
    lv_obj_add_flag(spool_setup,LV_OBJ_FLAG_CLICKABLE);lv_obj_move_foreground(spool_setup);
    spool_addr=1;spool_index=0;spool_names.clear();spool_notice.clear();
    label(spool_setup,"CFS-C Spool Setup",10,12,590,&lv_font_montserrat_20);
    button(spool_setup,"Back",652,4,138,43,[](lv_event_t* e){auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));if(!s->pending){s->close_spools();setup_wizard::return_from("spools");}});
    for(int i=0;i<4;++i){
        spool_units[i]=button(spool_setup,("Box "+std::to_string(i+1)).c_str(),10+i*197,55,189,43,[](lv_event_t* e){
            auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));if(s->pending)return;
            for(int j=0;j<4;++j)if(s->spool_units[j]==lv_event_get_current_target(e)){
                s->spool_addr=j+1;s->spool_index=0;s->spool_names.clear();s->refresh_spools(State::get_instance()->snapshot());break;
            }
        });
        spool_cards[i]=lv_btn_create(spool_setup);lv_obj_set_pos(spool_cards[i],10+i*197,106);lv_obj_set_size(spool_cards[i],189,153);btn_style(spool_cards[i]);
        auto* face=lv_img_create(spool_cards[i]);lv_img_set_src(face,&maniac_spool);lv_img_set_zoom(face,384);
        lv_obj_align(face,LV_ALIGN_TOP_MID,0,16);lv_obj_clear_flag(face,LV_OBJ_FLAG_CLICKABLE);
        spool_chips[i]=lv_obj_create(spool_cards[i]);lv_obj_set_pos(spool_chips[i],4,8);lv_obj_set_size(spool_chips[i],27,27);btn_style(spool_chips[i]);lv_obj_clear_flag(spool_chips[i],LV_OBJ_FLAG_SCROLLABLE|LV_OBJ_FLAG_CLICKABLE);
        spool_labels[i]=label(spool_cards[i],"",3,99,177,&lv_font_montserrat_16);lv_label_set_long_mode(spool_labels[i],LV_LABEL_LONG_DOT);lv_obj_set_height(spool_labels[i],44);
        lv_obj_add_event_cb(spool_cards[i],[](lv_event_t* e){
            auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));if(s->pending)return;
            for(int j=0;j<4;++j)if(s->spool_cards[j]==lv_event_get_current_target(e)){
                s->spool_index=j;s->spool_names.clear();s->refresh_spools(State::get_instance()->snapshot());break;
            }
        },LV_EVENT_CLICKED,this);
    }
    spool_info=label(spool_setup,"Select a spool",10,267,780,&lv_font_montserrat_16,MUTED);
    spool_type=lv_dropdown_create(spool_setup);lv_obj_set_pos(spool_type,10,303);lv_obj_set_size(spool_type,505,55);btn_style(spool_type);lv_dropdown_set_options(spool_type,"Waiting for material catalog");
    lv_obj_add_event_cb(spool_type,[](lv_event_t* e){auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));s->refresh_spools(State::get_instance()->snapshot());},LV_EVENT_VALUE_CHANGED,this);
    spool_save=button(spool_setup,"Save spool type",529,303,261,55,[](lv_event_t* e){static_cast<ExtruderPanel*>(lv_event_get_user_data(e))->save_spool();});
    spool_result=label(spool_setup,"",10,365,780,&lv_font_montserrat_16);lv_label_set_long_mode(spool_result,LV_LABEL_LONG_WRAP);
    button(spool_setup,"Colors / cutter",10,419,384,52,[](lv_event_t* e){
        auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));if(s->pending)return;
        s->close_spools();s->cfs_panel.foreground();
    });
    label(spool_setup,"Select a type that matches the actual spool.",404,420,380,&lv_font_montserrat_14,MUTED);
    refresh_spools(State::get_instance()->snapshot());request_status();
}
void ExtruderPanel::close_spools(){
    if(!spool_setup||pending)return;
    lv_obj_del_async(spool_setup);spool_setup=nullptr;spool_result=nullptr;spool_names.clear();
}
void ExtruderPanel::refresh_spools(const json& state){
    if(!spool_setup)return;
    auto box=cfsc::field(state,"box"), lab=cfsc::field(state,"cfs_tip_lab"), slots=cfsc::field(lab,"slots");
    auto unit=cfsc::unit(box,spool_addr);
    for(int i=0;i<4;++i){
        auto u=cfsc::unit(box,i+1);
        lv_obj_set_style_border_color(spool_units[i],lv_color_hex(spool_addr==i+1?BLUE:BORDER),0);
        enable(spool_units[i],!pending&&cfsc::online(u));
        auto slot=filament::slot_name(spool_addr,i);
        auto record=cfsc::field(slots,slot);
        auto material=cfsc::str(cfsc::field(record,"profile"));
        if(material.empty())material=filament::material_name(box,slot);
        bool available=filament::available(box,spool_addr,i);
        std::string caption=slot+"\n"+(!cfsc::online(unit)?"Offline":!available?"Empty":material.empty()?"Unknown type":material);
        lv_label_set_text(spool_labels[i],caption.c_str());
        unsigned color=0x41464B;cfsc::rgb(cfsc::slot(unit,"color_value",i),color);
        lv_obj_set_style_bg_color(spool_chips[i],lv_color_hex(color),0);lv_obj_set_style_bg_opa(spool_chips[i],LV_OPA_COVER,0);
        lv_obj_set_style_border_color(spool_cards[i],lv_color_hex(spool_index==i?BLUE:BORDER),0);
        lv_obj_set_style_border_width(spool_cards[i],spool_index==i?3:2,0);
        enable(spool_cards[i],!pending&&available);
    }
    auto slot=filament::slot_name(spool_addr,spool_index);
    auto record=cfsc::field(slots,slot);
    auto assigned=cfsc::str(cfsc::field(record,"profile"));
    auto catalog=cfsc::field(lab,"materials");std::vector<std::string> names;
    if(catalog.is_object())for(auto it=catalog.begin();it!=catalog.end();++it)names.push_back(it.key());
    if(names!=spool_names||spool_names.empty()){
        spool_names=names;std::string options="Select filament type";int selection=0;
        for(size_t i=0;i<names.size();++i){options+="\n"+names[i];if(assigned==names[i])selection=i+1;}
        lv_dropdown_set_options(spool_type,options.c_str());lv_dropdown_set_selected(spool_type,selection);
    }
    bool rfid=cfsc::field(record,"rfid")!=false;
    bool editable=ws.isConnected()&&!pending&&cfsc::field(lab,"lab_version")==3&&cfsc::field(lab,"can_edit")==true&&cfsc::field(lab,"running")==false&&
        filament::printer_idle(state)&&cfsc::cutter_ready(state)&&filament::path_state(state)==filament::PathState::Clear&&
        filament::available(box,spool_addr,spool_index)&&!rfid;
    int sel=lv_dropdown_get_selected(spool_type);
    std::string info=slot+" | "+(assigned.empty()?"Unknown":assigned);
    info+=rfid?" | RFID or unknown vendor (read only)":!editable?" | Unload path and wait for idle": " | Select new material";
    lv_label_set_text(spool_info,info.c_str());enable(spool_type,editable&&!names.empty());
    enable(spool_save,editable&&sel>0&&size_t(sel)<=names.size()&&names[sel-1]!=assigned);
}
void ExtruderPanel::save_spool(){
    if(pending||!spool_setup)return;
    auto state=State::get_instance()->snapshot();auto lab=cfsc::field(state,"cfs_tip_lab");
    int sel=lv_dropdown_get_selected(spool_type);
    if(sel<=0||size_t(sel)>spool_names.size())return;
    auto slot=filament::slot_name(spool_addr,spool_index);auto name=spool_names[sel-1];
    auto rev=cfsc::str(cfsc::field(lab,"revision"));
    if(rev.empty()||rev.find_first_not_of("0123456789abcdefABCDEF")!=std::string::npos)return;
    std::string hex;const char* h="0123456789abcdef";
    for(unsigned char c:name){hex+=h[c>>4];hex+=h[c&15];}
    // Capture the exact selected type and revision; backend rechecks all state.
    spool_command="CFS_TIP_SET_MATERIAL REV="+rev+" PROFILE_HEX="+hex+" SLOT="+slot;
    static const char* buttons[]={"Save","Cancel",""};
    auto* m=lv_msgbox_create(nullptr,"Save spool type?",("Confirm "+slot+" physically contains "+name+". Native change resets remaining estimate to 100%.").c_str(),buttons,false);
    lv_obj_set_width(m,600);lv_obj_center(m);
    lv_obj_add_event_cb(m,[](lv_event_t* e){
        auto* s=static_cast<ExtruderPanel*>(lv_event_get_user_data(e));auto* m=lv_event_get_current_target(e);
        auto k=lv_msgbox_get_active_btn(m);if(k==LV_BTNMATRIX_BTN_NONE)return;
        lv_msgbox_close(m);if(k!=0||!s->spool_setup||s->pending)return;
        auto script=s->spool_command;s->pending=true;s->native_dispatched=false;s->started=lv_tick_get();auto token=++s->operation;
        s->message("Saving native spool assignment...");s->refresh();
        s->ws.loop()->queueInLoop([s,script,token](){
            s->ws.send_jsonrpc("printer.gcode.script",{{"script",script}},[s,token](json& r){
                std::lock_guard<std::mutex> guard(s->lv_lock);
                if(!s->pending||token!=s->operation)return;
                s->finish(token,r.contains("result")&&!r.contains("error")?"Native spool type saved.":rpc_error(r));
                s->request_status();
            });
        });
    },LV_EVENT_VALUE_CHANGED,this);
}

void ExtruderPanel::finish(unsigned token,const std::string& msg){
    if(token!=operation||!pending)return;
    pending=false;native_dispatched=false;readback_pending=false;
    message(msg);spdlog::info("Filament operation: {}",msg);refresh();
}
// Independently refresh actual sensor values while the panel is open.
void ExtruderPanel::request_status(){
    if(pending||!ws.isConnected())return;
    last_status_query=lv_tick_get();status_query_pending=true;
    const auto probe=++status_query_id,token=operation;
    ws.loop()->queueInLoop([this,probe,token](){
        ws.send_jsonrpc("printer.objects.query",{{"objects",query_objects()}},[this,probe,token](json& reply){
            std::lock_guard<std::mutex> guard(lv_lock);
            if(probe!=status_query_id)return;
            status_query_pending=false;
            if(pending||operation!=token)return;
            auto s=cfsc::field(cfsc::field(reply,"result"),"status");
            if(s.is_object())State::get_instance()->set_data("printer_state",reply,"/result/status");
        });
    });
}
void ExtruderPanel::request_readback(unsigned token){
    if(!pending||token!=operation||!native_dispatched)return;
    last_readback=lv_tick_get();readback_pending=true;
    const unsigned probe=++readback_id;
    ws.loop()->queueInLoop([this,token,probe](){
        ws.send_jsonrpc("printer.objects.query",{{"objects",query_objects()}},[this,token,probe](json& verified){
            std::lock_guard<std::mutex> guard(lv_lock);
            if(!pending||token!=operation||probe!=readback_id)return;
            readback_pending=false;
            auto state=cfsc::field(cfsc::field(verified,"result"),"status");
            if(!state.is_object()){good_readbacks=0;return;}
            // A status query is authoritative even when notification deltas
            // are missing; synchronize the slot picker with that readback.
            State::get_instance()->set_data("printer_state",verified,"/result/status");
            if(paused_native){
                auto pc=cfsc::field(cfsc::field(state,"cfs_tip_lab"),"paused_change");
                auto phase=cfsc::str(cfsc::field(pc,"phase"));
                bool confirmed=cfsc::field(cfsc::field(state,"cfs_tip_lab"),"running")==false&&
                  phase==(native_action==Action::Load?"Loaded":"Unloaded")&&
                  filament::path_state(state)==(native_action==Action::Load?filament::PathState::Loaded:filament::PathState::Clear);
                if(confirmed && cfsc::str(cfsc::field(pc,"slot"))==native_slot){finish(token,native_action==Action::Load?"Replacement loaded. Back, then Resume when ready.":"Unloaded. Replace spool in the same slot.");}
                else if(phase=="Stopped"&&!cfsc::field(cfsc::field(state,"cfs_tip_lab"),"running").is_null())finish(token,"Paused change stopped. Inspect printer; do not resume blindly.");
                return;
            }
            if(filament::native_complete(native_action,state)){
                ++good_readbacks;
                if(native_ack||(native_transition_possible&&good_readbacks>=2)){
                    auto result=filament::result_text(native_action,state,native_slot);
                    if(!native_ack)result+=" (Verified by sensors; no command reply.)";
                    finish(token,result);return;
                }
            } else {
                good_readbacks=0;
                // Native reply confirms completion, but status may lag.
                // After a short settling window unlock only if still idle;
                // explicitly report a mismatch instead of claiming success.
                if(native_ack&&lv_tick_elaps(ack_time)>15000&&cfsc::cutter_ready(state)){
                    finish(token,filament::result_text(native_action,state,native_slot));return;
                }
            }
        });
    });
}
void ExtruderPanel::start_action(Action a,const std::string& slot){
    if(pending)return;
    if(!ws.isConnected()){message("Printer offline.");return;}
    std::string script=filament::script(a,slot,temperature,length,speed);
    if(script.empty()){message("Invalid filament selection or settings.");return;}
    bool from_picker=picker!=nullptr;
    pending=true;started=lv_tick_get();unsigned token=++operation;
    paused_native=false;native_dispatched=false;native_ack=false;readback_pending=false;
    good_readbacks=0;native_action=a;native_slot=slot;native_transition_possible=false;
    message(std::string("Checking printer before ")+caption(a)+"...");refresh();
    const int temp=temperature,len=length;
    // Serialize requests on websocket loop, as for the existing CFS color/cutter panel.
    ws.loop()->queueInLoop([this,a,slot,script,token,temp,len,from_picker](){
      ws.send_jsonrpc("printer.objects.query",{{"objects",query_objects()}},[this,a,slot,script,token,temp,len,from_picker](json& reply){
        std::lock_guard<std::mutex> guard(lv_lock);
        if(!pending||token!=operation)return;
        auto fresh=cfsc::field(cfsc::field(reply,"result"),"status");
        if(fresh.is_object())State::get_instance()->set_data("printer_state",reply,"/result/status");
        std::string dispatch=script;
        auto err=filament::check(fresh,a,slot);
        bool is_paused=cfsc::str(cfsc::field(cfsc::field(fresh,"print_stats"),"state"))=="paused"&&cfsc::field(cfsc::field(fresh,"pause_resume"),"is_paused")==true;
        if(from_picker&&is_paused&&(a==Action::Load||a==Action::Unload)){
            auto pc=cfsc::field(cfsc::field(fresh,"cfs_tip_lab"),"paused_change");
            auto current=cfsc::str(cfsc::field(pc,"slot"));
            bool permitted=filament::valid_slot(current)&&cfsc::field(pc,a==Action::Load?"load":"unload")==true;
            if(a==Action::Load)permitted=permitted&&slot==current;
            if(permitted){
                err.clear();paused_native=true;
                dispatch=std::string("CFS_PAUSED_CHANGE CONFIRM=1 ACTION=")+(a==Action::Load?"LOAD":"UNLOAD")+" SLOT="+current;
                native_slot=current;
            }else err="Paused change blocked: native active slot or operation not confirmed.";
        }
        if(!ws.isConnected()||!err.empty()){
            finish(token,err.empty()?"Printer disconnected.":err);return;
        }
        spdlog::info("Filament dispatch: {}",dispatch);
        message(paused_native?"Native paused change running...":a==Action::Cooldown?"Cooling nozzle...":std::string("Heating to ")+std::to_string(temp)+" C, then "+caption(a)+(slot.empty()?"":" "+slot)+"...");
        if(a==Action::Load||a==Action::Unload){
            const auto before=filament::path_state(fresh);
            // A reply-less command requires a meaningful physical transition.
            native_transition_possible=before!=filament::PathState::Unknown&&
                (a==Action::Load?before==filament::PathState::Clear:
                                 before!=filament::PathState::Clear);
            native_dispatched=true;last_readback=lv_tick_get();
        }
        ws.send_jsonrpc("printer.gcode.script",{{"script",dispatch}},[this,a,slot,token,len](json& result){
            std::lock_guard<std::mutex> guard(lv_lock);
            if(!pending||token!=operation)return;
            if(result.contains("error")||!result.contains("result")){
                spdlog::warn("Filament command reply: {}",result.dump());
                finish(token,rpc_error(result));return;
            }
            if(a==Action::Load||a==Action::Unload){
                native_ack=true;ack_time=lv_tick_get();
                message("Native cycle returned; checking CFS status...");
                if(!readback_pending)request_readback(token);
            } else if(a==Action::Cooldown)finish(token,"Nozzle heater turned off.");
            else finish(token,std::string(caption(a))+" command completed ("+std::to_string(len)+" mm).");
        });
      });
    });
}
