#pragma once
#include "lvgl/lvgl.h"
#include <cstring>
// Visual-only mascot assets. No new callbacks, commands, or state.
LV_IMG_DECLARE(maniac_homing);
LV_IMG_DECLARE(maniac_spool);
LV_IMG_DECLARE(maniac_fan);
LV_IMG_DECLARE(maniac_light);
LV_IMG_DECLARE(maniac_printer);
LV_IMG_DECLARE(maniac_mesh);
LV_IMG_DECLARE(maniac_wrench);
LV_IMG_DECLARE(maniac_zaxis);
LV_IMG_DECLARE(maniac_wave);
LV_IMG_DECLARE(maniac_belts);
LV_IMG_DECLARE(maniac_limits);
LV_IMG_DECLARE(maniac_motor);
LV_IMG_DECLARE(maniac_metrics);
LV_IMG_DECLARE(maniac_power);
LV_IMG_DECLARE(maniac_dryer);
LV_IMG_DECLARE(maniac_wifi);
LV_IMG_DECLARE(maniac_wizard);
LV_IMG_DECLARE(maniac_restart_klipper);
LV_IMG_DECLARE(maniac_restart_firmware);
LV_IMG_DECLARE(maniac_system);
LV_IMG_DECLARE(maniac_spoolman);
LV_IMG_DECLARE(maniac_restart_guppy);
LV_IMG_DECLARE(maniac_printers);
LV_IMG_DECLARE(maniac_target);
LV_IMG_DECLARE(maniac_path);
LV_IMG_DECLARE(maniac_tip);
LV_IMG_DECLARE(maniac_back);
LV_IMG_DECLARE(maniac_save);
LV_IMG_DECLARE(maniac_trash);
LV_IMG_DECLARE(maniac_reload);
LV_IMG_DECLARE(maniac_pause);
LV_IMG_DECLARE(maniac_resume);
LV_IMG_DECLARE(maniac_cancel);
LV_IMG_DECLARE(maniac_motoroff);
LV_IMG_DECLARE(maniac_status);
LV_IMG_DECLARE(maniac_nozzle_feed);
LV_IMG_DECLARE(maniac_nozzle_retract);
LV_IMG_DECLARE(maniac_cooldown);
LV_IMG_DECLARE(maniac_load);
LV_IMG_DECLARE(maniac_unload);
LV_IMG_DECLARE(maniac_palette);
LV_IMG_DECLARE(maniac_scissors);
LV_IMG_DECLARE(maniac_back_small);
LV_IMG_DECLARE(maniac_target_small);
LV_IMG_DECLARE(maniac_path_small);
LV_IMG_DECLARE(maniac_tip_small);
LV_IMG_DECLARE(maniac_load_small);
LV_IMG_DECLARE(maniac_unload_small);
LV_IMG_DECLARE(maniac_palette_small);
LV_IMG_DECLARE(maniac_scissors_small);
LV_IMG_DECLARE(maniac_cooldown_small);
LV_IMG_DECLARE(maniac_spoolman_small);
LV_IMG_DECLARE(maniac_nozzle_feed_small);
LV_IMG_DECLARE(maniac_nozzle_retract_small);
LV_IMG_DECLARE(maniac_save_small);
LV_IMG_DECLARE(maniac_printer_small);
LV_IMG_DECLARE(madman_poop_tile);
LV_IMG_DECLARE(madman_brain_tile);
LV_IMG_DECLARE(fan_on);
LV_IMG_DECLARE(light_img);
namespace maniacs {
inline const lv_img_dsc_t* tile(const char* label,const void* original){
 if (!label) return nullptr;
 if (original == &madman_poop_tile) return &madman_poop_tile;
 if (original == &madman_brain_tile) return &madman_brain_tile;
 if (!std::strcmp(label,"Max")) {if(original==&fan_on)return &maniac_fan;if(original==&light_img)return &maniac_light;}
 if (!std::strcmp(label,"Homing")) return &maniac_homing;
 if (!std::strcmp(label,"Home All")) return &maniac_homing;
 if (!std::strcmp(label,"Home XY")) return &maniac_homing;
 if (!std::strcmp(label,"Extrude")) return &maniac_spool;
 if (!std::strcmp(label,"Filament")) return &maniac_spool;
 if (!std::strcmp(label,"Change Filament")) return &maniac_load;
 if (!std::strcmp(label,"Manual Extrude")) return &maniac_nozzle_feed;
 if (!std::strcmp(label,"Colors / Cutter")) return &maniac_palette;
 if (!std::strcmp(label,"Spool Setup")) return &maniac_spool;
 if (!std::strcmp(label,"Path Calibration")) return &maniac_path;
 if (!std::strcmp(label,"Tip Forming Lab")) return &maniac_tip;
 if (!std::strcmp(label,"Touch & Mouse")) return &maniac_target;
 if (!std::strcmp(label,"Wi-Fi")) return &maniac_wifi;
 if (!std::strcmp(label,"Setup wizard")) return &maniac_wizard;
 if (!std::strcmp(label,"System Info")) return &maniac_system;
 if (!std::strcmp(label,"Fans")) return &maniac_fan;
 if (!std::strcmp(label,"LED")) return &maniac_light;
 if (!std::strcmp(label,"Print")) return &maniac_printer;
 if (!std::strcmp(label,"Bed Mesh")) return &maniac_mesh;
 if (!std::strcmp(label,"Fine Tune")) return &maniac_wrench;
 if (!std::strcmp(label,"Z Offset")) return &maniac_zaxis;
 if (!std::strcmp(label,"Input Shaper")) return &maniac_wave;
 if (!std::strcmp(label,"Belts/Shake")) return &maniac_belts;
 if (!std::strcmp(label,"Limits")) return &maniac_limits;
 if (!std::strcmp(label,"TMC Autotune")) return &maniac_motor;
 if (!std::strcmp(label,"TMC Metrics")) return &maniac_metrics;
 if (!std::strcmp(label,"Power Devices")) return &maniac_power;
 if (!std::strcmp(label,"Dryer Monitor")) return &maniac_dryer;
 if (!std::strcmp(label,"WIFI")) return &maniac_wifi;
 if (!std::strcmp(label,"Restart Klipper")) return &maniac_restart_klipper;
 if (!std::strcmp(label,"Restart\nFirmware")) return &maniac_restart_firmware;
 if (!std::strcmp(label,"System")) return &maniac_system;
 if (!std::strcmp(label,"Spoolman")) return &maniac_spoolman;
 if (!std::strcmp(label,"Restart Screen")) return &maniac_restart_guppy;
 if (!std::strcmp(label,"Printers")) return &maniac_printers;
 if (!std::strcmp(label,"Back")) return &maniac_back;
 if (!std::strcmp(label,"Save Profile")) return &maniac_save;
 if (!std::strcmp(label,"Save/Restart")) return &maniac_save;
 if (!std::strcmp(label,"Save")) return &maniac_save;
 if (!std::strcmp(label,"Clear Profile")) return &maniac_trash;
 if (!std::strcmp(label,"Reload")) return &maniac_reload;
 if (!std::strcmp(label,"Reset Z")) return &maniac_reload;
 if (!std::strcmp(label,"Reset PA")) return &maniac_reload;
 if (!std::strcmp(label,"Speed Reset")) return &maniac_reload;
 if (!std::strcmp(label,"Flow Reset")) return &maniac_reload;
 if (!std::strcmp(label,"Pause")) return &maniac_pause;
 if (!std::strcmp(label,"Resume")) return &maniac_resume;
 if (!std::strcmp(label,"Cancel")) return &maniac_cancel;
 if (!std::strcmp(label,"Motor Off")) return &maniac_motoroff;
 if (!std::strcmp(label,"Status")) return &maniac_status;
 if (!std::strcmp(label,"Calibrate")) return &maniac_target;
 if (!std::strcmp(label,"Shake Belts")) return &maniac_belts;
 if (!std::strcmp(label,"Excitate")) return &maniac_wave;
 if (!std::strcmp(label,"Off")) return &maniac_cancel;
 if (!std::strcmp(label,"Cooldown")) return &maniac_cooldown;
 return nullptr;
}
inline const lv_img_dsc_t* compact(const char* label){
 if (!label) return nullptr;
 if (!std::strcmp(label,"Back")) return &maniac_back_small;
 if (!std::strcmp(label,"Change filament")) return &maniac_load_small;
 if (!std::strcmp(label,"Spool setup")) return &maniac_spoolman_small;
 if (!std::strcmp(label,"Colors / cutter")) return &maniac_palette_small;
 if (!std::strcmp(label,"Load from CFS")) return &maniac_load_small;
 if (!std::strcmp(label,"Unload from CFS")) return &maniac_unload_small;
 if (!std::strcmp(label,"CFS colors / cutter")) return &maniac_palette_small;
 if (!std::strcmp(label,"Cooldown nozzle")) return &maniac_cooldown_small;
 if (!std::strcmp(label,"Spoolman")) return &maniac_spoolman_small;
 if (!std::strcmp(label,"Extrude")) return &maniac_nozzle_feed_small;
 if (!std::strcmp(label,"Retract")) return &maniac_nozzle_retract_small;
 if (!std::strcmp(label,"Load selected slot")) return &maniac_load_small;
 if (!std::strcmp(label,"Apply color")) return &maniac_palette_small;
 if (!std::strcmp(label,"Cutter OPEN")) return &maniac_scissors_small;
 if (!std::strcmp(label,"Cutter CLOSE")) return &maniac_scissors_small;
 if (!std::strcmp(label,"Touch & Mouse Calibration")) return &maniac_target_small;
 if (!std::strcmp(label,"Path calibration")) return &maniac_path_small;
 if (!std::strcmp(label,"Tip Forming Lab")) return &maniac_tip_small;
 return nullptr;
}
// This helper only decorates an existing labelled button. The label
// remains child zero (native filament UI depends on this), the image is
// noninteractive, and the original button owns every event.
inline void decorate(lv_obj_t* button,lv_obj_t* label,const char* text){
 const auto* src=compact(text);if(!src)return;
 lv_obj_set_style_pad_left(button,4,0);
 lv_obj_set_style_pad_right(button,4,0);
 auto* image=lv_img_create(button);lv_img_set_src(image,src);
 lv_obj_clear_flag(image,LV_OBJ_FLAG_CLICKABLE|LV_OBJ_FLAG_SCROLLABLE);
 lv_obj_set_style_img_recolor_opa(image,LV_OPA_TRANSP,0);
 lv_obj_align(image,LV_ALIGN_LEFT_MID,2,0);
 // Center caption in the remaining width; preserve the exact touch bounds.
 lv_obj_align(label,LV_ALIGN_CENTER,18,0);
}
}
