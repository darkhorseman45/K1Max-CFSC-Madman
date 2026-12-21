#pragma once
#include "lvgl/lvgl.h"

// Compact numeric editor for the 800x480 Tip Lab screen.
// All coordinates are explicitly relative to the content's top left.
namespace tip_keypad {
struct Editor {
 lv_obj_t *dialog,*input,*keyboard,*clear,*cancel,*apply;
};
inline void place(lv_obj_t* o,int x,int y,int w,int h) {
 lv_obj_set_size(o,w,h);
 lv_obj_align(o,LV_ALIGN_TOP_LEFT,x,y);
}
inline lv_obj_t* button(lv_obj_t* parent,const char* caption,int x,int y,int w,int h,bool primary=false) {
 auto* b=lv_btn_create(parent);
 place(b,x,y,w,h);
 lv_obj_set_style_bg_color(b,lv_color_hex(primary?0x205b7c:0x151b22),0);
 lv_obj_set_style_border_color(b,lv_color_hex(0x71818e),0);
 lv_obj_set_style_border_width(b,2,0);
 lv_obj_set_style_radius(b,6,0);
 auto* l=lv_label_create(b);lv_label_set_text(l,caption);
 lv_obj_set_style_text_font(l,&lv_font_montserrat_16,0);lv_obj_center(l);
 return b;
}
inline Editor create(lv_obj_t* parent,const char* name,const char* initial) {
 Editor e{};
 e.dialog=lv_obj_create(parent);
 lv_obj_set_size(e.dialog,580,394);
 lv_obj_center(e.dialog);
 lv_obj_clear_flag(e.dialog,LV_OBJ_FLAG_SCROLLABLE);
 lv_obj_set_style_bg_color(e.dialog,lv_color_hex(0x151b22),0);
 lv_obj_set_style_bg_opa(e.dialog,LV_OPA_COVER,0);
 lv_obj_set_style_border_color(e.dialog,lv_color_hex(0x71818e),0);
 lv_obj_set_style_border_width(e.dialog,2,0);
 lv_obj_set_style_radius(e.dialog,6,0);
 lv_obj_set_style_pad_all(e.dialog,12,0);
 auto* title=lv_label_create(e.dialog);
 lv_label_set_text(title,name);
 lv_obj_set_style_text_font(title,&lv_font_montserrat_20,0);
 lv_obj_align(title,LV_ALIGN_TOP_MID,0,0);
 e.input=lv_textarea_create(e.dialog);
 place(e.input,0,30,430,47);
 lv_obj_set_style_text_font(e.input,&lv_font_montserrat_20,0);
 lv_obj_set_style_pad_all(e.input,7,0);
 lv_textarea_set_one_line(e.input,true);
 lv_obj_set_height(e.input,47);
 lv_textarea_set_accepted_chars(e.input,"-0123456789.");
 lv_textarea_set_max_length(e.input,12);
 lv_textarea_set_text(e.input,initial);
 lv_textarea_set_cursor_pos(e.input,LV_TEXTAREA_CURSOR_LAST);
 e.clear=button(e.dialog,"Clear",438,30,114,47);
 lv_obj_add_event_cb(e.clear,[](lv_event_t* ev){
  lv_textarea_set_text(static_cast<lv_obj_t*>(lv_event_get_user_data(ev)),"");
 },LV_EVENT_CLICKED,e.input);
 e.keyboard=lv_keyboard_create(e.dialog);
 // The LVGL constructor uses LV_ALIGN_BOTTOM_MID. Setting x/y alone
 // leaves that alignment in place and clips the bottom row. Reset it.
 place(e.keyboard,0,84,552,224);
 lv_obj_clear_flag(e.keyboard,LV_OBJ_FLAG_SCROLLABLE);
 lv_obj_set_style_pad_all(e.keyboard,4,LV_PART_MAIN);
 lv_obj_set_style_pad_row(e.keyboard,6,LV_PART_MAIN);
 lv_obj_set_style_pad_column(e.keyboard,6,LV_PART_MAIN);
 lv_obj_set_style_text_font(e.keyboard,&lv_font_montserrat_20,LV_PART_ITEMS);
 // Tip Lab owns USER_2. Guppy's existing general numpad uses USER_1;
 // its map and the default LVGL number mode are not modified.
 static const char* map[]={
  "1","2","3",LV_SYMBOL_BACKSPACE,"\n",
  "4","5","6",LV_SYMBOL_LEFT,"\n",
  "7","8","9",LV_SYMBOL_RIGHT,"\n",
  "+/-","0",".",""
 };
 static const lv_btnmatrix_ctrl_t ctrl[]={1,1,1,1,1,1,1,1,1,1,1,1,1,1,1};
 lv_keyboard_set_map(e.keyboard,LV_KEYBOARD_MODE_USER_2,map,ctrl);
 lv_keyboard_set_mode(e.keyboard,LV_KEYBOARD_MODE_USER_2);
 lv_keyboard_set_textarea(e.keyboard,e.input);
 // Separate always-visible actions; the keypad only edits the input.
 e.cancel=button(e.dialog,"Cancel",0,316,268,48);
 e.apply=button(e.dialog,"Apply value",276,316,276,48,true);
 lv_obj_add_event_cb(e.cancel,[](lv_event_t* ev){
  lv_event_send(static_cast<lv_obj_t*>(lv_event_get_user_data(ev)),LV_EVENT_CANCEL,nullptr);
 },LV_EVENT_CLICKED,e.input);
 lv_obj_add_event_cb(e.apply,[](lv_event_t* ev){
  lv_event_send(static_cast<lv_obj_t*>(lv_event_get_user_data(ev)),LV_EVENT_READY,nullptr);
 },LV_EVENT_CLICKED,e.input);
 return e;
}
}
