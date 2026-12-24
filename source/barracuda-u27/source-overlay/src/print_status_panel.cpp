#include "madman_style.h"
#include "control_borders.h"
#include "print_status_panel.h"
#include "finetune_panel.h"
#include "state.h"
#include "utils.h"
#include "spdlog/spdlog.h"
#include <algorithm>
#include "live_preview_layers.h"


LV_IMG_DECLARE(extruder);
LV_IMG_DECLARE(speed_up_img);
LV_IMG_DECLARE(extrude);
LV_IMG_DECLARE(clock_img);
LV_IMG_DECLARE(hourglass);
LV_IMG_DECLARE(bed);
LV_IMG_DECLARE(home_z);
LV_IMG_DECLARE(fan);
LV_IMG_DECLARE(layers_img);

LV_IMG_DECLARE(fine_tune_img);
LV_IMG_DECLARE(pause_img);
LV_IMG_DECLARE(resume);
LV_IMG_DECLARE(cancel);
LV_IMG_DECLARE(emergency);
LV_IMG_DECLARE(back);

double pi() { return std::atan(1)*4; }

PrintStatusPanel::PrintStatusPanel(KWebSocketClient &websocket_client,
				   std::mutex &lock,
				   lv_obj_t *mini_parent)
  : NotifyConsumer(lock)
  , ws(websocket_client)
  , finetune_panel(websocket_client, lock)
  , mini_print_status(mini_parent, &PrintStatusPanel::_handle_callback, this)
  , status_cont(lv_obj_create(lv_scr_act()))
  , buttons_cont(lv_obj_create(status_cont))
  , finetune_btn(buttons_cont, &fine_tune_img, "Fine Tune", &PrintStatusPanel::_handle_callback, this)
  , pause_btn(buttons_cont, &pause_img, "Pause", &PrintStatusPanel::_handle_callback, this)
  , resume_btn(buttons_cont, &resume, "Resume", &PrintStatusPanel::_handle_callback, this)
  , change_btn(buttons_cont, &extrude, "Filament", &PrintStatusPanel::_handle_callback, this)
  , cancel_btn(buttons_cont, &cancel, "Cancel", &PrintStatusPanel::_handle_callback, this,
	       "Do you want to cancel the print?",
	       [&websocket_client]() {
		 spdlog::debug("cancel print prompt");
		 websocket_client.send_jsonrpc("printer.print.cancel");
	       })
  , emergency_btn(buttons_cont, &emergency, "Stop", &PrintStatusPanel::_handle_callback, this,
		  "Do you want to emergency stop?",
		  [&websocket_client]() {
		    spdlog::debug("emergency stop pressed");
		    websocket_client.send_jsonrpc("printer.emergency_stop");
		  })
  , back_btn(buttons_cont, &back, "Back", &PrintStatusPanel::_handle_callback, this)
  , thumbnail_cont(lv_obj_create(status_cont))
  , thumbnail(lv_obj_create(thumbnail_cont))
  , pbar_cont(lv_obj_create(thumbnail_cont))
  , progress_bar(lv_bar_create(pbar_cont))
  , progress_label(lv_label_create(pbar_cont))
  , detail_cont(lv_obj_create(status_cont))
  , extruder_temp(detail_cont, &extruder, 100, "20")
  , bed_temp(detail_cont, &bed, 100, "21")
  , print_speed(detail_cont, &speed_up_img, 100, "0 mm/s")
  , z_offset(detail_cont, &home_z, 100, "0.0 mm")
  , flow_rate(detail_cont, &extrude, 100, "0.0 mm3/s")
  , layers(detail_cont, &layers_img, 100, "...")
  , fan0(detail_cont, &fan, 100, "0%")
  , elapsed(detail_cont, &clock_img, 100, "0s")
  , time_left(detail_cont, &hourglass, 100, "...")
  , estimated_time_s(0)
  , filament_diameter(1.75) // XXX: check config
  , extruder_target(-1)
  , heater_bed_target(-1)
{
  lv_obj_move_background(status_cont);
  lv_obj_clear_flag(status_cont, LV_OBJ_FLAG_SCROLLABLE);  
  lv_obj_set_size(status_cont, LV_PCT(100), LV_PCT(100));
  guppy_border(status_cont);
  lv_obj_set_style_pad_all(status_cont, 7, 0);
  lv_obj_set_style_pad_gap(status_cont, 8, 0);
  lv_obj_set_style_pad_all(detail_cont, 6, 0);
  lv_obj_set_style_pad_gap(detail_cont, 5, 0);
  lv_obj_set_style_pad_all(buttons_cont, 5, 0);
  lv_obj_set_style_pad_gap(buttons_cont, 5, 0);
  guppy_border(detail_cont);
  guppy_border(thumbnail_cont);
  guppy_border(buttons_cont);
  madman::surface(detail_cont);
  madman::surface(thumbnail_cont,madman::GRAPH);
  madman::surface(buttons_cont);
  lv_obj_set_style_radius(detail_cont, 5, 0);
  lv_obj_set_style_radius(thumbnail_cont, 5, 0);
  lv_obj_set_style_radius(buttons_cont, 5, 0);

  static lv_coord_t grid_main_row_dsc_detail[] = {LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_FR(1),
    LV_GRID_FR(1), LV_GRID_TEMPLATE_LAST};
  static lv_coord_t grid_main_col_dsc_detail[] = {LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_TEMPLATE_LAST};
  lv_obj_set_grid_dsc_array(detail_cont, grid_main_col_dsc_detail, grid_main_row_dsc_detail);

  lv_obj_clear_flag(detail_cont, LV_OBJ_FLAG_SCROLLABLE);  
  lv_obj_set_size(detail_cont, LV_PCT(60), LV_PCT(60));

  //detail containter row 1
  lv_obj_set_grid_cell(extruder_temp.get_container(), LV_GRID_ALIGN_STRETCH, 0, 1, LV_GRID_ALIGN_STRETCH, 0, 1);
  lv_obj_set_grid_cell(bed_temp.get_container(), LV_GRID_ALIGN_STRETCH, 1, 1, LV_GRID_ALIGN_STRETCH, 0, 1);  

  //detail containter row 2
  lv_obj_set_grid_cell(print_speed.get_container(), LV_GRID_ALIGN_STRETCH, 0, 1, LV_GRID_ALIGN_STRETCH, 1, 1);
  lv_obj_set_grid_cell(z_offset.get_container(), LV_GRID_ALIGN_STRETCH, 1, 1, LV_GRID_ALIGN_STRETCH, 1, 1);  

  //detail containter row 3
  lv_obj_set_grid_cell(flow_rate.get_container(), LV_GRID_ALIGN_STRETCH, 0, 1, LV_GRID_ALIGN_STRETCH, 2, 1);
  lv_obj_set_grid_cell(layers.get_container(), LV_GRID_ALIGN_STRETCH, 1, 1, LV_GRID_ALIGN_STRETCH, 2, 1);

  //detail containter row 4
  lv_obj_set_grid_cell(elapsed.get_container(), LV_GRID_ALIGN_STRETCH, 0, 1, LV_GRID_ALIGN_STRETCH, 3, 1);
  lv_obj_set_grid_cell(fan0.get_container(), LV_GRID_ALIGN_STRETCH, 1, 1, LV_GRID_ALIGN_STRETCH, 3, 1);

  //detail containter row 5
  lv_obj_set_grid_cell(time_left.get_container(), LV_GRID_ALIGN_STRETCH, 0, 1, LV_GRID_ALIGN_STRETCH, 4, 1);
  // lv_obj_set_grid_cell(fan2.get_container(), LV_GRID_ALIGN_STRETCH, 1, 1, LV_GRID_ALIGN_STRETCH, 4, 1);  
  
  static lv_coord_t grid_main_row_dsc[] = {LV_GRID_FR(2), LV_GRID_FR(1), LV_GRID_TEMPLATE_LAST};
  static lv_coord_t grid_main_col_dsc[] = {LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_TEMPLATE_LAST};

  lv_obj_set_grid_dsc_array(status_cont, grid_main_col_dsc, grid_main_row_dsc);

  lv_obj_set_size(buttons_cont, LV_PCT(100), LV_PCT(40));
  lv_obj_clear_flag(buttons_cont, LV_OBJ_FLAG_SCROLLABLE);  
  lv_obj_set_flex_flow(buttons_cont, LV_FLEX_FLOW_ROW);
  lv_obj_set_flex_align(buttons_cont, LV_FLEX_ALIGN_SPACE_EVENLY, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);

  // The preview occupies precisely the same grid row as the telemetry card.
  // Reserve a separate, fixed-height row for the existing percentage bar.
  static lv_coord_t preview_cols[] = {LV_GRID_FR(1), LV_GRID_TEMPLATE_LAST};
  static lv_coord_t preview_rows[] = {LV_GRID_FR(1), 20, LV_GRID_TEMPLATE_LAST};
  lv_obj_set_style_pad_all(thumbnail_cont, 6, 0);
  lv_obj_set_style_pad_gap(thumbnail_cont, 5, 0);
  lv_obj_clear_flag(thumbnail_cont, LV_OBJ_FLAG_SCROLLABLE);
  lv_obj_set_grid_dsc_array(thumbnail_cont, preview_cols, preview_rows);
  lv_obj_remove_style_all(thumbnail);
  lv_obj_clear_flag(thumbnail, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
  lv_obj_set_grid_cell(thumbnail, LV_GRID_ALIGN_STRETCH, 0, 1, LV_GRID_ALIGN_STRETCH, 0, 1);
  lv_obj_add_event_cb(thumbnail, [](lv_event_t *e) {
    static_cast<PrintStatusPanel *>(lv_event_get_user_data(e))->draw_preview(e);
  }, LV_EVENT_DRAW_MAIN, this);

  lv_obj_remove_style_all(pbar_cont);
  lv_obj_clear_flag(pbar_cont, LV_OBJ_FLAG_SCROLLABLE);
  lv_obj_set_grid_cell(pbar_cont, LV_GRID_ALIGN_STRETCH, 0, 1, LV_GRID_ALIGN_STRETCH, 1, 1);
  guppy_border(progress_bar);
  lv_obj_set_size(progress_bar, LV_PCT(100), LV_PCT(100));
  lv_bar_set_value(progress_bar, 0, LV_ANIM_OFF);
  lv_obj_center(progress_bar);
  lv_label_set_text(progress_label, "0%");
  lv_obj_center(progress_label);

  // row 1: matching edges and equal width.
  lv_obj_set_grid_cell(thumbnail_cont, LV_GRID_ALIGN_STRETCH, 0, 1, LV_GRID_ALIGN_STRETCH, 0, 1);
  lv_obj_set_grid_cell(detail_cont, LV_GRID_ALIGN_STRETCH, 1, 1, LV_GRID_ALIGN_STRETCH, 0, 1);  

  //row 2
  lv_obj_set_grid_cell(buttons_cont, LV_GRID_ALIGN_STRETCH, 0, 2, LV_GRID_ALIGN_STRETCH, 1, 1);
  // Five visible action tiles (Pause and Resume share one position).
  lv_obj_t *actions[] = {finetune_btn.get_container(), pause_btn.get_container(),
    resume_btn.get_container(), cancel_btn.get_container(),
    emergency_btn.get_container(), back_btn.get_container()};
  for (auto *action : actions)
    lv_obj_set_width(action, 140 * lv_disp_get_physical_hor_res(NULL) / 800);
  
  show_change(false);
  ws.register_notify_update(this);
}

void PrintStatusPanel::show_change(bool paused) {
  lv_obj_t *actions[] = {finetune_btn.get_container(),pause_btn.get_container(),resume_btn.get_container(),change_btn.get_container(),cancel_btn.get_container(),emergency_btn.get_container(),back_btn.get_container()};
  for(auto* action:actions)lv_obj_set_width(action,(paused?116:140)*lv_disp_get_physical_hor_res(NULL)/800);
  if(paused)lv_obj_clear_flag(change_btn.get_container(),LV_OBJ_FLAG_HIDDEN);
  else lv_obj_add_flag(change_btn.get_container(),LV_OBJ_FLAG_HIDDEN);
}
PrintStatusPanel::~PrintStatusPanel() {
  if (status_cont != NULL) {
    lv_obj_del(status_cont);
    status_cont = NULL;
  }

  ws.unregister_notify_update(this);
}

void PrintStatusPanel::foreground() {
  // populate();
  lv_obj_move_foreground(status_cont);
}

void PrintStatusPanel::background() {
  lv_obj_move_background(status_cont);
}

void PrintStatusPanel::reset() {
  resume_pending = false;
  ++resume_token;
  lv_bar_set_value(progress_bar, 0, LV_ANIM_OFF);
  lv_label_set_text(progress_label, "0%");
  print_speed.update_label("0 mm/s");
  flow_rate.update_label("0.0 mm3/s");
  elapsed.update_label("0s");
  time_left.update_label("...");
  estimated_time_s = 0;

  auto v = State::get_instance()
    ->get_data("/printer_state/configfile/config/extruder/filament_diameter"_json_pointer);
  filament_diameter = v.is_null() ? 1.750 : std::stod(v.template get<std::string>());
  extruder_target = -1;
  heater_bed_target = -1;

  preview_path.clear();
  preview_width = preview_height = preview_top = preview_bottom = preview_left = preview_right = 0;
  preview_fraction = 0.0;
  current_file = json();
  lv_obj_invalidate(thumbnail);

  mini_print_status.reset();
}

void PrintStatusPanel::init(json &fans) {
  fan_speeds.clear();
  std::vector<std::string> values;
  for (auto &f : fans.items()) {
    std::string fan_name = f.key();

    auto fan_value = State::get_instance()
      ->get_data(json::json_pointer(fmt::format("/printer_state/{}/value", fan_name)));    
    if (!fan_value.is_null()) {
      int v = static_cast<int>(fan_value.template get<double>() * 100);
      fan_speeds.insert({fan_name, v});
      values.push_back(fmt::format("{}%", v));
    }

    fan_value = State::get_instance()
      ->get_data(json::json_pointer(fmt::format("/printer_state/{}/speed", fan_name)));
    if (!fan_value.is_null()) {
      int v = static_cast<int>(fan_value.template get<double>() * 100);
      fan_speeds.insert({fan_name, v});
      values.push_back(fmt::format("{}%", v));
    }
  }

  fan0.update_label(fmt::format("{}", fmt::join(values, ", ")).c_str());

  reset();
  populate();
  json &pstat_state = State::get_instance()
    ->get_data("/printer_state/print_stats/state"_json_pointer);
  if (!pstat_state.is_null()) {
    auto pstatus = pstat_state.template get<std::string>();
    if (pstatus != "printing" && pstatus != "paused") {
      mini_print_status.hide();
    }
    mini_print_status.update_status(pstatus);
  } else {
    mini_print_status.show();
  }
  
}

void PrintStatusPanel::populate() {
  State* s = State::get_instance();
  json& printfile = s->get_data("/printer_state/print_stats/filename"_json_pointer);
  if (!printfile.is_null()) {
    const std::string fname = printfile.template get<std::string>();
    if (fname.length() > 0) {
      json fname_input = {{"filename", fname }};
      ws.send_jsonrpc("server.files.metadata", fname_input,
		      [fname, this](json &d) { this->handle_metadata(fname, d); });

      mini_print_status.show();
    }
  }

  auto pstate = s->get_data("/printer_state/print_stats/state"_json_pointer);
  auto paused = s->get_data("/printer_state/pause_resume/is_paused"_json_pointer);
  sync_pause_buttons(paused.is_boolean() ? paused.get<bool>() : pstate == "paused");

  // progress percentage
  auto v = s->get_data("/printer_state/virtual_sdcard/progress"_json_pointer);
  if (!v.is_null()) {
    int new_value = static_cast<int>(v.template get<double>() * 100);
    lv_bar_set_value(progress_bar, new_value, LV_ANIM_ON);
    lv_label_set_text(progress_label, fmt::format("{}%", new_value).c_str());
    mini_print_status.update_progress(new_value);
  }

  v = s->get_data(
      "/printer_state/gcode_move/homing_origin/2"_json_pointer);
  if (!v.is_null()) {
    z_offset.update_label(fmt::format("{:.5} mm", v.template get<double>()).c_str());
  }
}

void PrintStatusPanel::handle_metadata(const std::string &gcode_file, json &j) {
  auto eta = j["/result/estimated_time"_json_pointer];
  if (!eta.is_null()) {
    estimated_time_s = static_cast<uint32_t>(eta.template get<float>());
    spdlog::trace("updated eta {}", estimated_time_s);        

    json &v = State::get_instance()->get_data("/printer_state/print_stats/print_duration"_json_pointer);
    if (!v.is_null()) {
      uint32_t passed = static_cast<uint32_t>(v.template get<float>());
      spdlog::trace("updated time progress in handle metadata, passed {}", passed);

      std::lock_guard<std::mutex> lock(lv_lock);
      update_time_progress(passed);
    }
  }

  // Index the actual G-code layer boundaries once, outside the LVGL lock.
  // Native print_stats can omit layer numbers on Creality firmware.
  live_preview::offsets starts;
  const auto root = std::string("/usr/data/printer_data/gcodes/");
  const auto file_path = State::get_instance()->get_data("/printer_state/virtual_sdcard/file_path"_json_pointer);
  if (!gcode_file.empty() && gcode_file.front() != '/' &&
      gcode_file.find("..") == std::string::npos &&
      (file_path.is_null() || (file_path.is_string() && file_path == root + gcode_file))) {
    starts = live_preview::index(root + gcode_file);
  }

  auto width_scale = (double)lv_disp_get_physical_hor_res(NULL) / 800.0;
  auto thumb_detail = KUtils::get_thumbnail(gcode_file, j, width_scale);
  std::lock_guard<std::mutex> lock(lv_lock);
  auto filename = State::get_instance()->get_data("/printer_state/print_stats/filename"_json_pointer);
  if (!filename.is_string() || filename != gcode_file) return;
  current_file = j["/result"_json_pointer];
  if (!starts.empty()) current_file["_alliance_layer_starts"] = std::move(starts);
  if (!thumb_detail.first.empty()) {
    const std::string img_path = "A:" + thumb_detail.first;
    if (set_preview(img_path))
      mini_print_status.update_img(img_path, preview_width);
  }
  auto info = State::get_instance()->get_data("/printer_state/print_stats/info"_json_pointer);
  update_layers(info);
}


void PrintStatusPanel::consume(json &j) {
  std::lock_guard<std::mutex> lock(lv_lock);

  auto printfile = j["/params/0/print_stats/filename"_json_pointer];
  if (!printfile.is_null()) {
    // filename change indicates a start of a print
    reset();
    populate();
    foreground(); // auto move to front when print is detected
  }

  auto& pstate = j["/params/0/print_stats/state"_json_pointer];
  if (!pstate.is_null()) {
    auto print_status = pstate.template get<std::string>();
    if (print_status != "printing" && print_status != "paused") {
      mini_print_status.hide();
    } else {
      mini_print_status.show();
    }

    mini_print_status.update_status(print_status);
  }

  auto v = j["/params/0/extruder/target"_json_pointer];
  if (!v.is_null()) {
    extruder_target = v.template get<int>();
  }

  v = j["/params/0/heater_bed/target"_json_pointer];
  if (!v.is_null()) {
    heater_bed_target = v.template get<int>();
  }  
  
  v = j["/params/0/extruder/temperature"_json_pointer];
  if (!v.is_null()) {
    if (extruder_target > 0) {
      extruder_temp.update_label(fmt::format("{} / {}", v.template get<int>(), extruder_target).c_str());
    } else {
      extruder_temp.update_label(fmt::format("{}", v.template get<int>()).c_str());
    }
  }

  v = j["/params/0/heater_bed/temperature"_json_pointer];
  if (!v.is_null()) {
    if (heater_bed_target > 0) {
      bed_temp.update_label(fmt::format("{} / {}", v.template get<int>(), heater_bed_target).c_str());
    } else {
      bed_temp.update_label(fmt::format("{}", v.template get<int>()).c_str());
    }
  }

  // speed
  auto speed = j["/params/0/motion_report/live_velocity"_json_pointer];
  if (!speed.is_null()) {
    int s = static_cast<int>(speed.template get<double>());
    print_speed.update_label((std::to_string(s) + " mm/s").c_str());
  }
  
  // zoffset
  v = j["/params/0/gcode_move/homing_origin/2"_json_pointer];
  if (!v.is_null()) {
    z_offset.update_label(fmt::format("{:.5} mm", v.template get<double>()).c_str());
  }

  std::vector<std::string> values;
  for (auto &f : fan_speeds) {
    std::string fan_name = f.first;

    int fv = f.second;
    auto fan_value = j[json::json_pointer(fmt::format("/params/0/{}/value", fan_name))];
    if (!fan_value.is_null()) {
      fv = static_cast<int>(fan_value.template get<double>() * 100);
      f.second = fv;
    }

    fan_value = j[json::json_pointer(fmt::format("/params/0/{}/speed", fan_name))];
    if (!fan_value.is_null()) {
      fv = static_cast<int>(fan_value.template get<double>() * 100);
      f.second = fv;
    }
    values.push_back(fmt::format("{}%", fv));
  }

  fan0.update_label(fmt::format("{}", fmt::join(values, ", ")).c_str());

  // progress
  v = j["/params/0/print_stats/print_duration"_json_pointer];
  if (!v.is_null()) {
    uint32_t passed = static_cast<uint32_t>(v.template get<float>());
    update_time_progress(passed);
  }

  // progress percentage
  v = j["/params/0/virtual_sdcard/progress"_json_pointer];
  if (!v.is_null()) {
    int new_value = static_cast<int>(v.template get<double>() * 100);
    lv_bar_set_value(progress_bar, new_value, LV_ANIM_ON);
    lv_label_set_text(progress_label, fmt::format("{}%", new_value).c_str());
    mini_print_status.update_progress(new_value);
  }

  v = j["/params/0/motion_report/live_extruder_velocity"_json_pointer];
  if (!v.is_null()) {
    double flow = pi() / 4 * std::pow(filament_diameter, 2) * v.template get<double>();
    flow_rate.update_label(fmt::format("{:.1f} mm3/s", flow > 0.0 ? flow : 0.0).c_str());
  }

  v = j["/params/0/pause_resume/is_paused"_json_pointer];
  if (v.is_boolean()) {
    ++pause_revision;
    sync_pause_buttons(v.get<bool>());
  } else if (pstate.is_string() && (pstate == "printing" || pstate == "paused")) {
    ++pause_revision;
    sync_pause_buttons(pstate == "paused");
  }

  // layers
  v = State::get_instance()->get_data("/printer_state/print_stats/info"_json_pointer);
  update_layers(v);
}

// Only a completed request or a new connection/print can release the
// outstanding Resume request. A repeated paused notification cannot unlock it.
void PrintStatusPanel::sync_pause_buttons(bool paused) {
  printer_paused = paused;
  show_change(paused);
  if (paused) {
    lv_obj_clear_flag(resume_btn.get_container(), LV_OBJ_FLAG_HIDDEN);
    if (resume_pending) resume_btn.disable();
    else resume_btn.enable();
    pause_btn.disable();
    lv_obj_add_flag(pause_btn.get_container(), LV_OBJ_FLAG_HIDDEN);
  } else {
    pause_btn.enable();
    lv_obj_clear_flag(pause_btn.get_container(), LV_OBJ_FLAG_HIDDEN);
    resume_btn.disable();
    lv_obj_add_flag(resume_btn.get_container(), LV_OBJ_FLAG_HIDDEN);
  }
}

void PrintStatusPanel::finish_resume(const json &reply, uint64_t token) {
  std::lock_guard<std::mutex> guard(lv_lock);
  if (!resume_pending || token != resume_token) return;
  // Even a successful RPC may leave CFS-C paused. Query after its reply,
  // rather than requiring a pause-state transition to arrive unsolicited.
  if (reply.contains("error"))
    spdlog::warn("Resume request failed; checking actual pause state");
  const auto revision = pause_revision;
  int sent = ws.send_jsonrpc("printer.objects.query",
    {{"objects", {{"pause_resume", {"is_paused"}}, {"print_stats", {"state"}}}}},
    [this, token, revision](json &j) {
      std::lock_guard<std::mutex> lock(lv_lock);
      if (!resume_pending || token != resume_token) return;
      bool paused = printer_paused;
      // Prefer a state notification received since sending the query.
      if (revision == pause_revision && j.contains("result")) {
        auto v = j["/result/status/pause_resume/is_paused"_json_pointer];
        auto state = j["/result/status/print_stats/state"_json_pointer];
        if (v.is_boolean()) paused = v.get<bool>();
        else if (state.is_string()) paused = state == "paused";
      }
      resume_pending = false;
      sync_pause_buttons(paused);
    });
  if (sent <= 0) {
    resume_pending = false;
    sync_pause_buttons(printer_paused);
  }
}

void PrintStatusPanel::handle_callback(lv_event_t *event) {
  lv_obj_t *btn = lv_event_get_current_target(event);
  if (btn == back_btn.get_container()) {
    lv_obj_move_background(status_cont);

  } else if (btn == emergency_btn.get_container()) {
    ws.send_jsonrpc("printer.emergency_stop");
  } else if (btn == pause_btn.get_container()) {
    ws.send_jsonrpc("printer.print.pause");
    pause_btn.disable();

  } else if (btn == change_btn.get_container()) {
    if(change_filament)change_filament();
  } else if (btn == resume_btn.get_container()) {
    if (resume_pending || !printer_paused) return;
    resume_pending = true;
    const auto token = ++resume_token;
    resume_btn.disable();
    if (ws.send_jsonrpc("printer.print.resume", [this, token](json &reply) {
          finish_resume(reply, token);
        }) <= 0) {
      resume_pending = false;
      sync_pause_buttons(printer_paused);
    }
  } else if (btn == cancel_btn.get_container()) {
    ws.send_jsonrpc("printer.print.cancel");
  } else if (btn == finetune_btn.get_container()) {
    finetune_panel.foreground();
  } else if (btn == mini_print_status.get_container()) {
    foreground();
  }
}

void PrintStatusPanel::update_time_progress(uint32_t time_passed) {
    int32_t remaining = estimated_time_s - time_passed;
    if (remaining < 0) {
      // XXX: better estimate
      time_left.update_label("...");
    } else {
      auto eta_str = KUtils::eta_string(remaining);
      time_left.update_label(eta_str.c_str());
      mini_print_status.update_eta(eta_str);
    }

    elapsed.update_label(KUtils::eta_string(time_passed).c_str());
}

void PrintStatusPanel::update_layers(json &info) {
  const int current = current_layer(info);
  const int total = max_layer(info);
  layers.update_label(fmt::format("{} / {}", current, total).c_str());
  const auto state = State::get_instance()->get_data("/printer_state/print_stats/state"_json_pointer);
  double fraction = preview_fraction;
  if (state == "complete") {
    fraction = 1.0;
  } else if ((state == "printing" || state == "paused") && total > 0) {
    // A fresh layer reading must replace (not max-latch) prior estimates.
    // The current layer is in progress; only completed layers are bright.
    fraction = live_preview::fraction(current, total);
  }
  if (fraction != preview_fraction) {
    preview_fraction = fraction;
    lv_obj_invalidate(thumbnail);
  }
}

int PrintStatusPanel::max_layer(json &info) {
  if (current_file.is_object() && current_file.contains("_alliance_layer_starts")) {
    const auto position = State::get_instance()->get_data("/printer_state/virtual_sdcard/file_position"_json_pointer);
    if (position.is_number_integer() && position.get<int64_t>() >= 0)
      return static_cast<int>(current_file["_alliance_layer_starts"].size());
  }
  if (!info.is_null()) {
    auto v = info["/total_layer"_json_pointer];
    if (!v.is_null()) {
      return v.template get<int>();
    }
  }

  if (!current_file.is_null()) {
    auto v = current_file["/layer_count"_json_pointer];
    if (!v.is_null()) {
      return v.template get<int>();
    } else {
      auto first_layer_height = current_file["/first_layer_height"_json_pointer];
      auto layer_height = current_file["/layer_height"_json_pointer];
      auto object_height = current_file["/object_height"_json_pointer];

      if (!first_layer_height.is_null() && !layer_height.is_null() && !object_height.is_null()) {
        auto layer = static_cast<int>(std::ceil((object_height.template get<double>() - first_layer_height.template get<double>()) / layer_height.template get<double>() + 1));
        return layer > 0 ? layer : 0;
      }
    }
  }
  return 0;
}

int PrintStatusPanel::current_layer(json &info) {
  if (current_file.is_object() && current_file.contains("_alliance_layer_starts")) {
    const auto position = State::get_instance()->get_data("/printer_state/virtual_sdcard/file_position"_json_pointer);
    if (position.is_number_integer() && position.get<int64_t>() >= 0) {
      // Binary search in the stored array without copying it on every status update.
      const auto &starts = current_file["_alliance_layer_starts"];
      return static_cast<int>(std::upper_bound(starts.begin(), starts.end(), position.get<uint64_t>(),
        [](uint64_t pos, const json &start) { return pos < start.get<uint64_t>(); }) - starts.begin());
    }
  }
  if (!info.is_null()) {
    auto v = info["/current_layer"_json_pointer];
    if (!v.is_null()) {
      return v.template get<int>();
    }
  }

  if (!current_file.is_null()) {
    State *s = State::get_instance();
    auto pd = s->get_data("/printer_state/print_stats/print_duration"_json_pointer);
    auto zpos = s->get_data("/printer_state/gcode_move/gcode_position/2"_json_pointer);

    auto first_layer_height = current_file["/first_layer_height"_json_pointer];
    auto layer_height = current_file["/layer_height"_json_pointer];

    if (!pd.is_null()
        && pd.template get<int>() > 0
        && !zpos.is_null()
        && !first_layer_height.is_null()
        && !layer_height.is_null()) {
      auto layer = static_cast<int>(std::ceil((zpos.template get<double>() - first_layer_height.template get<double>()) / layer_height.template get<double>() + 1));
      auto total = max_layer(info);
      if (layer > total) {
        return total;
      }

      if (layer > 0) {
        return layer;
      }
    }
  }

  return 0;
}

FineTunePanel &PrintStatusPanel::get_finetune_panel() {
  return finetune_panel;
}

// Scan the visible height of a transparent PNG once, not on every redraw.
// Other image formats retain their full image bounds.
bool PrintStatusPanel::set_preview(const std::string &path) {
  lv_img_header_t header{};
  if (lv_img_decoder_get_info(path.c_str(), &header) != LV_RES_OK || !header.w || !header.h)
    return false;
  preview_path = path;
  preview_width = header.w;
  preview_height = header.h;
  preview_top = 0;
  preview_bottom = preview_height;
  preview_left = 0;
  preview_right = preview_width;
#if LV_COLOR_DEPTH == 32
  if (header.cf == LV_IMG_CF_TRUE_COLOR_ALPHA && header.w <= 640 && header.h <= 640) {
    lv_img_decoder_dsc_t decoded{};
    if (lv_img_decoder_open(&decoded, path.c_str(), lv_color_black(), 0) == LV_RES_OK) {
      if (decoded.img_data && decoded.header.cf == LV_IMG_CF_TRUE_COLOR_ALPHA) {
        int top = preview_height, bottom = 0, left = preview_width, right = 0;
        for (int y = 0; y < preview_height; ++y) {
          for (int x = 0; x < preview_width; ++x) {
            if (decoded.img_data[(y * preview_width + x) * LV_IMG_PX_SIZE_ALPHA_BYTE + 3] >= 16) {
              top = std::min(top, y);
              bottom = y + 1;
              left = std::min(left, x);
              right = std::max(right, x + 1);
            }
          }
        }
        if (bottom > top && right > left) {
          preview_top = top; preview_bottom = bottom;
          preview_left = left; preview_right = right;
        }
      }
      lv_img_decoder_close(&decoded);
    }
  }
#endif
  lv_obj_invalidate(thumbnail);
  return true;
}

void PrintStatusPanel::draw_preview(lv_event_t *event) {
  if (preview_path.empty() || preview_width < 1 || preview_height < 1) return;
  lv_draw_ctx_t *ctx = lv_event_get_draw_ctx(event);
  if (!ctx || !ctx->clip_area) return;
  lv_area_t box;
  lv_obj_get_coords(thumbnail, &box);
  const int aw = lv_area_get_width(&box), ah = lv_area_get_height(&box);
  if (aw <= 0 || ah <= 0) return;
  const int visible_w = std::max(1, preview_right - preview_left);
  const int visible_h = std::max(1, preview_bottom - preview_top);
  // Fit the actual visible model, leaving breathing room at every edge.
  // Cap enlargement for tiny thumbnails. Transparent padding may lie outside the clip.
  const int zoom = std::max(1, std::min(512, std::min(std::max(1, aw - 16) * 256 / visible_w,
                                                    std::max(1, ah - 16) * 256 / visible_h)));
  const int w = std::max(1, visible_w * zoom / 256);
  const int h = std::max(1, visible_h * zoom / 256);
  lv_area_t image;
  image.x1 = box.x1 + (aw - w) / 2 - preview_left * zoom / 256;
  image.y1 = box.y1 + (ah - h) / 2 - preview_top * zoom / 256;
  image.x2 = image.x1 + preview_width - 1;
  image.y2 = image.y1 + preview_height - 1;
  const lv_area_t *original_clip = ctx->clip_area;
  lv_area_t clipped;
  if (!_lv_area_intersect(&clipped, &box, original_clip)) return;
  int boundary = image.y1 + int((preview_bottom - preview_fraction * (preview_bottom - preview_top)) * zoom / 256);
  if (preview_fraction <= 0.0) boundary = box.y2 + 1;
  if (preview_fraction >= 1.0) boundary = box.y1;

  lv_draw_img_dsc_t dsc;
  lv_draw_img_dsc_init(&dsc);
  dsc.zoom = zoom;
  dsc.pivot.x = dsc.pivot.y = 0;
  dsc.recolor = lv_color_black();
  // The two draws have non-overlapping clips. No overlay or duplicate bitmap.
  if (clipped.y1 < boundary) {
    lv_area_t upper = clipped;
    upper.y2 = std::min(int(upper.y2), boundary - 1);
    ctx->clip_area = &upper;
    dsc.recolor_opa = LV_OPA_60;
    lv_draw_img(ctx, &dsc, &image, preview_path.c_str());
  }
  if (clipped.y2 >= boundary) {
    lv_area_t lower = clipped;
    lower.y1 = std::max(int(lower.y1), boundary);
    ctx->clip_area = &lower;
    dsc.recolor_opa = LV_OPA_TRANSP;
    lv_draw_img(ctx, &dsc, &image, preview_path.c_str());
  }
  ctx->clip_area = original_clip;
}
