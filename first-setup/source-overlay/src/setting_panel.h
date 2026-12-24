#ifndef __SETTING_PANEL_H__
#define __SETTING_PANEL_H__

#include "platform.h"

#ifndef OS_ANDROID
#include "wifi_panel.h"
#endif

#include "sysinfo_panel.h"
#include "update_center_panel.h"
#include "backup_panel.h"
#include "cfs_calibration_panel.h"
#include "cfs_tip_lab_panel.h"
#include "spoolman_panel.h"
#include "printer_select_panel.h"
#include "button_container.h"
#include "websocket_client.h"
#include "lvgl/lvgl.h"

#include <mutex>

class SettingPanel {
 public:
  SettingPanel(KWebSocketClient &c, std::mutex &l, lv_obj_t *parent, SpoolmanPanel &sm);
  ~SettingPanel();

  lv_obj_t *get_container();
  void enable_spoolman();
  void place_filament(lv_obj_t*);

  void handle_callback(lv_event_t *event);

  static void _handle_callback(lv_event_t *event) {
    SettingPanel *panel = (SettingPanel*)event->user_data;
    panel->handle_callback(event);
  };

 private:
  KWebSocketClient &ws;
  lv_obj_t *cont;

#ifndef OS_ANDROID
  WifiPanel wifi_panel;
#endif

  SysInfoPanel sysinfo_panel;
  UpdateCenterPanel update_center_panel;
  BackupPanel backup_panel;
  CfsCalibrationPanel calibration_panel;
  CfsTipLabPanel tip_lab_panel;
  SpoolmanPanel &spoolman_panel;
  PrinterSelectPanel printer_select_panel;
  ButtonContainer wifi_btn;
  ButtonContainer restart_klipper_btn;
  ButtonContainer restart_firmware_btn;
  ButtonContainer sysinfo_btn;
  ButtonContainer spoolman_btn;
  ButtonContainer guppy_restart_btn;
  ButtonContainer guppy_update_btn;
  ButtonContainer printer_select_btn;
  ButtonContainer alignment_btn,cal_btn,tip_btn,backup_btn,setup_btn;
  
};

#endif // __SETTING_PANEL_H__

