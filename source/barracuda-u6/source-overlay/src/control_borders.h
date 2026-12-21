#pragma once
#include "lvgl/lvgl.h"

// Local styles intentionally override Guppy's borderless layout-container
// theme. Use only on interactive controls and meaningful status cards.
constexpr uint32_t GUPPY_BORDER_RGB = 0x82919E;
inline void guppy_border(lv_obj_t *obj, lv_style_selector_t part = LV_PART_MAIN,
                         lv_coord_t width = 2, uint32_t color = GUPPY_BORDER_RGB) {
    lv_obj_set_style_border_width(obj, width, part);
    lv_obj_set_style_border_color(obj, lv_color_hex(color), part);
    lv_obj_set_style_border_opa(obj, LV_OPA_COVER, part);
    lv_obj_set_style_border_side(obj, LV_BORDER_SIDE_FULL, part);
    lv_obj_set_style_border_post(obj, true, part);
}
