#include "madman_style.h"
#include "setting_panel.h"
#include "config.h"
#include "touch_alignment.h"
#include "spdlog/spdlog.h"
#include "subprocess.hpp"

#include <experimental/filesystem>

namespace fs = std::experimental::filesystem;
namespace sp = subprocess;

LV_IMG_DECLARE(network_img);
LV_IMG_DECLARE(refresh_img);
LV_IMG_DECLARE(spoolman_img);
LV_IMG_DECLARE(update_img);

#ifdef ZBOLT
LV_IMG_DECLARE(info_img);
#else
LV_IMG_DECLARE(sysinfo_img);
#endif

LV_IMG_DECLARE(print);

SettingPanel::SettingPanel(KWebSocketClient &c, std::mutex &l, lv_obj_t *parent, SpoolmanPanel &sm)
  : ws(c)
  , cont(lv_obj_create(parent))
#ifndef OS_ANDROID
  , wifi_panel(l)
#endif
  , sysinfo_panel()
  , calibration_panel(c,l)
  , tip_lab_panel(c,l)
  , spoolman_panel(sm)
  , wifi_btn(cont, &network_img, "WIFI", &SettingPanel::_handle_callback, this)
  , restart_klipper_btn(cont, &refresh_img, "Restart Klipper", &SettingPanel::_handle_callback, this)
  , restart_firmware_btn(cont, &refresh_img, "Restart\nFirmware", &SettingPanel::_handle_callback, this)
#ifdef ZBOLT
  , sysinfo_btn(cont, &info_img, "System", &SettingPanel::_handle_callback, this)
#else
  , sysinfo_btn(cont, &sysinfo_img, "System", &SettingPanel::_handle_callback, this)
#endif
  , spoolman_btn(cont, &spoolman_img, "Spoolman", &SettingPanel::_handle_callback, this)
  , guppy_restart_btn(cont, &refresh_img, "Restart Guppy", &SettingPanel::_handle_callback, this)
  , guppy_update_btn(cont, &update_img, "Update Guppy", &SettingPanel::_handle_callback, this)
  , printer_select_btn(cont, &print, "Printers", &SettingPanel::_handle_callback, this)
{
  lv_obj_clear_flag(cont, LV_OBJ_FLAG_SCROLLABLE);
  lv_obj_set_size(cont, LV_PCT(100), LV_PCT(100));

  spoolman_btn.disable();
#ifdef OS_ANDROID
  wifi_btn.disable();
#endif

  static lv_coord_t grid_main_row_dsc[] = {LV_GRID_FR(2), LV_GRID_FR(5), LV_GRID_FR(5), LV_GRID_TEMPLATE_LAST};
  static lv_coord_t grid_main_col_dsc[] = {LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_FR(1),
      LV_GRID_TEMPLATE_LAST};

  lv_obj_set_grid_dsc_array(cont, grid_main_col_dsc, grid_main_row_dsc);

  if (guppy_alignment_supported()) {
    lv_obj_t *alignment_btn = lv_btn_create(cont);
    lv_obj_set_size(alignment_btn, 340, 48);
    lv_obj_set_style_radius(alignment_btn, 6, 0);
    lv_obj_set_style_bg_color(alignment_btn, lv_color_hex(0x101418), 0);
    lv_obj_set_style_border_width(alignment_btn, 2, 0);
    lv_obj_set_style_border_color(alignment_btn, lv_color_hex(0x91A0AD), 0);
    lv_obj_set_style_border_opa(alignment_btn, LV_OPA_COVER, 0);
    lv_obj_t *alignment_label = lv_label_create(alignment_btn);
    lv_obj_set_style_text_font(alignment_label, &lv_font_montserrat_20, 0);
    lv_label_set_text(alignment_label, "Touch & Mouse Calibration");
    lv_obj_center(alignment_label);
    lv_obj_set_grid_cell(alignment_btn, LV_GRID_ALIGN_CENTER, 0, 2, LV_GRID_ALIGN_CENTER, 0, 1);
    lv_obj_add_event_cb(alignment_btn, [](lv_event_t*) { guppy_alignment_open(); }, LV_EVENT_CLICKED, nullptr);
  }
  auto* cal_btn=lv_btn_create(cont);
  lv_obj_set_size(cal_btn,168,48);
  lv_obj_set_style_border_width(cal_btn,2,0);
  lv_obj_set_style_border_color(cal_btn,lv_color_hex(0x91A0AD),0);
  lv_obj_set_style_bg_color(cal_btn,lv_color_hex(0x101418),0);
  madman::action(cal_btn,madman::BLUE);
  auto* cal_label=lv_label_create(cal_btn);
  lv_label_set_text(cal_label,"Path calibration");
  lv_obj_set_style_text_font(cal_label,&lv_font_montserrat_16,0); lv_obj_center(cal_label);
  lv_obj_set_grid_cell(cal_btn,LV_GRID_ALIGN_CENTER,2,1,LV_GRID_ALIGN_CENTER,0,1);
  lv_obj_add_event_cb(cal_btn,[](lv_event_t* e){ static_cast<SettingPanel*>(e->user_data)->calibration_panel.foreground(); },LV_EVENT_CLICKED,this);
  auto* tip_btn=lv_btn_create(cont);
  lv_obj_set_size(tip_btn,168,48);
  lv_obj_set_style_border_width(tip_btn,2,0);
  lv_obj_set_style_border_color(tip_btn,lv_color_hex(0x91A0AD),0);
  lv_obj_set_style_bg_color(tip_btn,lv_color_hex(0x101418),0);
  madman::action(tip_btn,madman::BLUE);
  auto* tip_label=lv_label_create(tip_btn);
  lv_label_set_text(tip_label,"Tip Forming Lab");
  lv_obj_set_style_text_font(tip_label,&lv_font_montserrat_16,0); lv_obj_center(tip_label);
  lv_obj_set_grid_cell(tip_btn,LV_GRID_ALIGN_CENTER,3,1,LV_GRID_ALIGN_CENTER,0,1);
  lv_obj_add_event_cb(tip_btn,[](lv_event_t* e){ static_cast<SettingPanel*>(e->user_data)->tip_lab_panel.foreground(); },LV_EVENT_CLICKED,this);
  // row 1
  lv_obj_set_grid_cell(wifi_btn.get_container(), LV_GRID_ALIGN_CENTER, 0, 1, LV_GRID_ALIGN_START, 1, 1);
  lv_obj_set_grid_cell(restart_klipper_btn.get_container(), LV_GRID_ALIGN_CENTER, 1, 1, LV_GRID_ALIGN_START, 1, 1);
  lv_obj_set_grid_cell(restart_firmware_btn.get_container(), LV_GRID_ALIGN_CENTER, 2, 1, LV_GRID_ALIGN_START, 1, 1);
  lv_obj_set_grid_cell(sysinfo_btn.get_container(), LV_GRID_ALIGN_CENTER, 3, 1, LV_GRID_ALIGN_START, 1, 1);

  // row 2
  lv_obj_set_grid_cell(spoolman_btn.get_container(), LV_GRID_ALIGN_CENTER, 0, 1, LV_GRID_ALIGN_START, 2, 1);
  lv_obj_set_grid_cell(guppy_restart_btn.get_container(), LV_GRID_ALIGN_CENTER, 1, 1, LV_GRID_ALIGN_START, 2, 1);
  lv_obj_set_grid_cell(guppy_update_btn.get_container(), LV_GRID_ALIGN_CENTER, 2, 1, LV_GRID_ALIGN_START, 2, 1);
  lv_obj_set_grid_cell(printer_select_btn.get_container(), LV_GRID_ALIGN_CENTER, 3, 1, LV_GRID_ALIGN_START, 2, 1);
  
}

SettingPanel::~SettingPanel() {
  if (cont != NULL) {
    lv_obj_del(cont);
    cont = NULL;
  }
}

lv_obj_t *SettingPanel::get_container() {
  return cont;
}

void SettingPanel::handle_callback(lv_event_t *event) {
  if (lv_event_get_code(event) == LV_EVENT_CLICKED) {
    lv_obj_t *btn = lv_event_get_current_target(event);

    if (btn == wifi_btn.get_container()) {
      spdlog::trace("wifi pressed");
#ifndef OS_ANDROID
      wifi_panel.foreground();
#endif
    } else if (btn == sysinfo_btn.get_container()) {
      spdlog::trace("setting system info pressed");
      sysinfo_panel.foreground();
    } else if (btn == restart_klipper_btn.get_container()) {
      spdlog::trace("setting restart klipper pressed");
      ws.send_jsonrpc("printer.restart");
    } else if (btn == restart_firmware_btn.get_container()) {
      spdlog::trace("setting restart klipper pressed");
      ws.send_jsonrpc("printer.firmware_restart");
    } else if (btn == spoolman_btn.get_container()) {
      spdlog::trace("setting spoolman pressed");
      spoolman_panel.foreground();
    } else if (btn == guppy_restart_btn.get_container()) {
      spdlog::trace("restart guppy pressed");
      Config *conf = Config::get_instance();
      auto init_script = conf->get<std::string>("/guppy_init_script");
      const fs::path script(init_script);
      if (fs::exists(script) || init_script.rfind("service guppyscreen", 0) == 0) {
        sp::call({init_script, "restart"});
      } else {
        	spdlog::warn("Failed to restart Guppy Screen. Did not find restart script.");
      }
    } else if (btn == guppy_update_btn.get_container()) {
      spdlog::trace("update guppy pressed");
      // TODO: throw this inside the global threadpool to make it async
      auto update_script = fs::canonical("/proc/self/exe").parent_path() / "update.sh";
      const fs::path script(update_script);
      if (fs::exists(script)) {
	sp::call(script);
      } else {
	spdlog::warn("Failed to update Guppy Screen. Did not find update script.");
      }
    } else if (btn == printer_select_btn.get_container()) {
      spdlog::trace("setting printers pressed");
      printer_select_panel.foreground();
    }
  }
}

void SettingPanel::enable_spoolman() {
  spoolman_btn.enable();
}
