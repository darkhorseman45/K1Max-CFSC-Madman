#pragma once
#include "lvgl/lvgl.h"
#ifdef __cplusplus
extern "C" {
#endif
// Native FB1 only. source=0 physical, source=1 remote mouse.
void guppy_alignment_init(lv_disp_t *display);
bool guppy_alignment_supported(void);
void guppy_alignment_filter(int source, lv_indev_drv_t *drv, lv_indev_data_t *data);
void guppy_alignment_open(void);
// Direct physical calibration for first setup; callback occurs on close.
// true means a saved fit passed a subsequent physical accuracy test.
typedef void (*guppy_alignment_setup_cb)(bool verified);
bool guppy_alignment_begin_setup(guppy_alignment_setup_cb callback);
#ifdef __cplusplus
}
#endif
