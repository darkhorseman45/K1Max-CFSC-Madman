#pragma once
#include "madman_style.h"
#include "button_container.h"

// Shared 800x480 navigation grid. Buttons keep their existing panel owners,
// callbacks, disable rules and touch areas; only their parents/positions change.
namespace category_grid {
inline void setup(lv_obj_t* parent,const char* first,const char* second,const char* third) {
    static lv_coord_t rows[]={28,LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_TEMPLATE_LAST};
    static lv_coord_t cols[]={LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_TEMPLATE_LAST};
    lv_obj_clear_flag(parent,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_pad_all(parent,8,0);
    lv_obj_set_style_pad_column(parent,8,0);
    lv_obj_set_style_pad_row(parent,5,0);
    lv_obj_set_grid_dsc_array(parent,cols,rows);
    const char* labels[]={first,second,third};
    for(int i=0;i<3;i++){
        auto* head=lv_label_create(parent);
        lv_label_set_text(head,labels[i]);
        lv_obj_set_style_text_font(head,&lv_font_montserrat_16,0);
        lv_obj_set_style_text_color(head,lv_color_hex(madman::SELECTED),0);
        lv_obj_set_style_text_align(head,LV_TEXT_ALIGN_CENTER,0);
        lv_obj_set_grid_cell(head,LV_GRID_ALIGN_STRETCH,i,1,LV_GRID_ALIGN_CENTER,0,1);
    }
}
inline void setup_system(lv_obj_t* parent) {
    static lv_coord_t rows[]={28,LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_TEMPLATE_LAST};
    static lv_coord_t cols[]={LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_FR(1),LV_GRID_TEMPLATE_LAST};
    lv_obj_clear_flag(parent,LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_pad_all(parent,8,0);lv_obj_set_style_pad_column(parent,6,0);lv_obj_set_style_pad_row(parent,5,0);
    lv_obj_set_grid_dsc_array(parent,cols,rows);
    const char* labels[]={"Connection","Maintenance","Backup / Power","Restart"};
    for(int i=0;i<4;i++){
        auto* head=lv_label_create(parent);lv_label_set_text(head,labels[i]);
        lv_obj_set_style_text_font(head,&lv_font_montserrat_14,0);
        lv_obj_set_style_text_color(head,lv_color_hex(madman::SELECTED),0);
        lv_obj_set_style_text_align(head,LV_TEXT_ALIGN_CENTER,0);
        lv_obj_set_grid_cell(head,LV_GRID_ALIGN_STRETCH,i,1,LV_GRID_ALIGN_CENTER,0,1);
    }
}
inline void place(lv_obj_t* parent,ButtonContainer& tile,int col,int row) {
    auto* o=tile.get_container();
    if(lv_obj_get_parent(o)!=parent)lv_obj_set_parent(o,parent);
    // A full-size tile has a generous touch target and balanced artwork.
    lv_obj_set_height(o,122);
    lv_obj_align(tile.get_button(),LV_ALIGN_TOP_MID,0,12);
    lv_obj_set_grid_cell(o,LV_GRID_ALIGN_STRETCH,col,1,LV_GRID_ALIGN_CENTER,row+1,1);
    lv_obj_update_layout(o);
    lv_obj_align_to(lv_obj_get_child(o,1),tile.get_button(),LV_ALIGN_OUT_BOTTOM_MID,0,0);
}
}
