#include "madman_style.h"
#include "category_grid.h"
#include "madman_mascots.h"
#include "setting_panel.h"
#include "setup_wizard.h"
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
LV_IMG_DECLARE(madman_brain_tile);
LV_IMG_DECLARE(backup_mascot_tile);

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
  , update_center_panel()
  , backup_panel()
  , calibration_panel(c,l)
  , tip_lab_panel(c,l)
  , spoolman_panel(sm)
  , wifi_btn(cont, &network_img, "Wi-Fi", &SettingPanel::_handle_callback, this)
  , restart_klipper_btn(cont, &refresh_img, "Restart Klipper", &SettingPanel::_handle_callback, this)
  , restart_firmware_btn(cont, &refresh_img, "Restart\nFirmware", &SettingPanel::_handle_callback, this)
#ifdef ZBOLT
  , sysinfo_btn(cont, &info_img, "System Info", &SettingPanel::_handle_callback, this)
#else
  , sysinfo_btn(cont, &sysinfo_img, "System Info", &SettingPanel::_handle_callback, this)
#endif
  , spoolman_btn(cont, &spoolman_img, "Spoolman", &SettingPanel::_handle_callback, this)
  , guppy_restart_btn(cont, &refresh_img, "Restart Screen", &SettingPanel::_handle_callback, this)
  , guppy_update_btn(cont, &madman_brain_tile, "Update Center", &SettingPanel::_handle_callback, this)
  , printer_select_btn(cont, &print, "Printers", &SettingPanel::_handle_callback, this)
  , alignment_btn(cont,&maniac_target,"Touch & Mouse",[](lv_event_t*){guppy_alignment_open();},this)
  , cal_btn(cont,&maniac_path,"Path Calibration",[](lv_event_t* e){static_cast<SettingPanel*>(e->user_data)->calibration_panel.foreground();},this)
  , tip_btn(cont,&maniac_tip,"Tip Forming Lab",[](lv_event_t* e){static_cast<SettingPanel*>(e->user_data)->tip_lab_panel.foreground();},this)
  , backup_btn(cont,&backup_mascot_tile,"System Backup",[](lv_event_t* e){static_cast<SettingPanel*>(e->user_data)->backup_panel.foreground();},this)
  , setup_btn(cont,&maniac_wizard,"Setup wizard",[](lv_event_t*){setup_wizard::open();},this)
{
#ifndef OS_ANDROID
  setup_wizard::tool("wifi",[this](const std::string&){wifi_panel.foreground();});
#endif
  setup_wizard::tool("path",[this](const std::string& e){calibration_panel.foreground_for_setup(e);});
  lv_obj_clear_flag(cont, LV_OBJ_FLAG_SCROLLABLE);
  lv_obj_set_size(cont, LV_PCT(100), LV_PCT(100));

  spoolman_btn.disable();
  lv_obj_set_style_img_recolor_opa(guppy_update_btn.get_button(),LV_OPA_TRANSP,0);
#ifdef OS_ANDROID
  wifi_btn.disable();
#endif

  if(!guppy_alignment_supported()) alignment_btn.disable();
  category_grid::setup_system(cont);
  category_grid::place(cont,wifi_btn,0,0);
  category_grid::place(cont,printer_select_btn,0,1);
  category_grid::place(cont,alignment_btn,0,2);
  category_grid::place(cont,sysinfo_btn,1,0);
  category_grid::place(cont,guppy_update_btn,1,1);
  category_grid::place(cont,setup_btn,1,2);
  lv_obj_set_style_img_recolor_opa(backup_btn.get_button(),LV_OPA_TRANSP,0);
  category_grid::place(cont,backup_btn,2,0);
  category_grid::place(cont,restart_klipper_btn,3,0);
  category_grid::place(cont,restart_firmware_btn,3,1);
  category_grid::place(cont,guppy_restart_btn,3,2);
}

void SettingPanel::place_filament(lv_obj_t* parent) {
  category_grid::place(parent,spoolman_btn,1,2);
  category_grid::place(parent,cal_btn,2,0);
  category_grid::place(parent,tip_btn,2,1);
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
        	spdlog::warn("Failed to restart Sick Fish Barracuda. Did not find restart script.");
      }
    } else if (btn == guppy_update_btn.get_container()) {
      update_center_panel.foreground();
    } else if (btn == printer_select_btn.get_container()) {
      spdlog::trace("setting printers pressed");
      printer_select_panel.foreground();
    }
  }
}

void SettingPanel::enable_spoolman() {
  spoolman_btn.enable();
}
