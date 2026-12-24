#include "madman_style.h"
#include "category_grid.h"
#include "madman_mascots.h"
#include "control_borders.h"
#include "main_panel.h"
#include "setup_wizard.h"
#include "state.h"
#include "lvgl/lvgl.h"
#include "spdlog/spdlog.h"

#include <string>

LV_IMG_DECLARE(filament_img);
LV_IMG_DECLARE(light_img);
LV_IMG_DECLARE(move);
LV_IMG_DECLARE(print);
LV_IMG_DECLARE(extruder);
LV_IMG_DECLARE(bed);
LV_IMG_DECLARE(fan);
LV_IMG_DECLARE(heater);
LV_IMG_DECLARE(madman_barracuda);

LV_IMG_DECLARE(sidebar_home);
LV_IMG_DECLARE(sidebar_filament);
LV_IMG_DECLARE(sidebar_tune);
LV_IMG_DECLARE(sidebar_macros);
LV_IMG_DECLARE(sidebar_console);
LV_IMG_DECLARE(sidebar_system);

// Render artwork and captions within the existing tab button matrix. No
// child widgets, additional input targets, or changes to tab navigation.
static void sidebar_mascot_draw(lv_event_t* event) {
  auto* d = lv_event_get_draw_part_dsc(event);
  if (!d || !lv_obj_draw_part_check_type(d, &lv_btnmatrix_class, LV_BTNMATRIX_DRAW_PART_BTN)
      || d->id >= 6 || !d->label_dsc || !d->draw_area) return;
  static const lv_img_dsc_t* art[] = { &sidebar_home, &sidebar_filament, &sidebar_tune,
                                      &sidebar_macros, &sidebar_console, &sidebar_system };
  auto* obj = lv_event_get_target(event);
  auto* matrix = reinterpret_cast<lv_btnmatrix_t*>(obj);
  if (d->id >= matrix->btn_cnt) return;
  lv_area_t tile = matrix->button_areas[d->id];
  lv_area_t bounds;
  lv_obj_get_coords(obj, &bounds);
  tile.x1 += bounds.x1; tile.x2 += bounds.x1;
  tile.y1 += bounds.y1; tile.y2 += bounds.y1;
  const auto* image = art[d->id];
  const lv_coord_t label_h = lv_font_get_line_height(d->label_dsc->font);
  const lv_coord_t image_h = image->header.h;
  const lv_coord_t image_w = image->header.w;
  // Fall back to the stock text if another screen size cannot fit the art.
  if (lv_area_get_width(&tile) < image_w + 6 ||
      lv_area_get_height(&tile) < image_h + label_h + 7) return;
  if (lv_event_get_code(event) == LV_EVENT_DRAW_PART_BEGIN) {
    d->value = d->label_dsc->opa;
    d->label_dsc->opa = LV_OPA_TRANSP;
    return;
  }
  if (lv_event_get_code(event) != LV_EVENT_DRAW_PART_END) return;
  lv_coord_t top = tile.y1 + (lv_area_get_height(&tile)-image_h-label_h-3)/2;
  lv_coord_t left = tile.x1 + (lv_area_get_width(&tile)-image_w)/2;
  lv_area_t icon_area = {left, top, static_cast<lv_coord_t>(left+image_w-1),
                        static_cast<lv_coord_t>(top+image_h-1)};
  lv_draw_img_dsc_t img_dsc;
  lv_draw_img_dsc_init(&img_dsc);
  img_dsc.opa = static_cast<lv_opa_t>(d->value);
  lv_draw_img(d->draw_ctx, &img_dsc, &icon_area, image);
  lv_draw_label_dsc_t label = *d->label_dsc;
  label.opa = static_cast<lv_opa_t>(d->value);
  label.align = LV_TEXT_ALIGN_CENTER;
  label.ofs_x = label.ofs_y = 0;
  lv_coord_t y = top+image_h+3;
  lv_area_t label_area = {static_cast<lv_coord_t>(tile.x1+2), y,
                         static_cast<lv_coord_t>(tile.x2-2),
                         static_cast<lv_coord_t>(y+label_h-1)};
  lv_draw_label(d->draw_ctx, &label, &label_area, lv_btnmatrix_get_btn_text(obj,d->id), nullptr);
}

LV_FONT_DECLARE(materialdesign_font_40);
#define MACROS_SYMBOL "\xF3\xB1\xB2\x83"
#define CONSOLE_SYMBOL "\xF3\xB0\x86\x8D"
#define TUNE_SYMBOL "\xF3\xB1\x95\x82"
#define HOME_SYMBOL "\xF3\xB0\x8B\x9C"
#define SETTING_SYMBOL "\xF3\xB0\x92\x93"

MainPanel::MainPanel(KWebSocketClient &websocket,
		     std::mutex &lock,
		     SpoolmanPanel &sm)
  : NotifyConsumer(lock)
  , ws(websocket)
  , homing_panel(ws, lock)
  , fan_panel(ws, lock)
  , led_panel(ws, lock)    
  , tabview(lv_tabview_create(lv_scr_act(), LV_DIR_LEFT, 78))
  , main_tab(lv_tabview_add_tab(tabview, "Home"))
  , filament_tab(lv_tabview_add_tab(tabview, "Filament"))
  , printertune_tab(lv_tabview_add_tab(tabview, "Tune"))
  , macros_tab(lv_tabview_add_tab(tabview, "Macros"))
  , macros_panel(ws, lock, macros_tab)
  , console_tab(lv_tabview_add_tab(tabview, "Console"))
  , console_panel(ws, lock, console_tab)
  , setting_tab(lv_tabview_add_tab(tabview, "System"))
  , setting_panel(websocket, lock, setting_tab, sm)
  , main_cont(lv_obj_create(main_tab))
  , print_status_panel(websocket, lock, main_cont)
  , print_panel(ws, lock, print_status_panel)
  , printertune_panel(ws, lock, printertune_tab, print_status_panel.get_finetune_panel())
  , numpad(Numpad(main_cont))
  , extruder_panel(ws, lock, numpad, sm)
  , prompt_panel(websocket, lock, main_cont)
  , spoolman_panel(sm)
  , temp_cont(lv_obj_create(main_cont))
  , temp_chart(lv_chart_create(main_cont))
  , homing_btn(main_cont, &move, "Homing", &MainPanel::_handle_homing_cb, this)
  , extrude_btn(main_cont, &filament_img, "Filament", &MainPanel::_handle_extrude_cb, this)
  , action_btn(main_cont, &fan, "Fans", &MainPanel::_handle_fanpanel_cb, this)
  , led_btn(main_cont, &light_img, "LED", &MainPanel::_handle_ledpanel_cb, this)
  , print_btn(main_cont, &print, "Print", &MainPanel::_handle_print_cb, this)
  , change_btn(filament_tab, &maniac_load, "Change Filament", [](lv_event_t* e){static_cast<MainPanel*>(e->user_data)->extruder_panel.show_picker();}, this)
  , manual_btn(filament_tab, &maniac_nozzle_feed, "Manual Extrude", [](lv_event_t* e){static_cast<MainPanel*>(e->user_data)->extruder_panel.foreground();}, this)
  , colors_btn(filament_tab, &maniac_palette, "Colors / Cutter", [](lv_event_t* e){static_cast<MainPanel*>(e->user_data)->extruder_panel.show_colors();}, this)
  , spools_btn(filament_tab, &maniac_spool, "Spool Setup", [](lv_event_t* e){static_cast<MainPanel*>(e->user_data)->extruder_panel.show_spools();}, this)
  , tune_home_btn(printertune_panel.get_container(), &move, "Homing", &MainPanel::_handle_homing_cb, this)
{
    arrange_categories();
    setup_wizard::tool("spools",[this](const std::string&){extruder_panel.show_spools();});
    setup_wizard::tool("colors",[this](const std::string&){extruder_panel.show_colors();});
    setup_wizard::tool("home",[this](const std::string&){homing_panel.foreground();});
    setup_wizard::tool("mesh",[this](const std::string&){printertune_panel.get_bedmesh_panel().foreground();});
    setup_wizard::tool("shape",[this](const std::string&){printertune_panel.setup_input_shaping();});
    setup_wizard::tool("zoffset",[this](const std::string&){printertune_panel.setup_zoffset();});
    print_status_panel.set_change_filament([this](){extruder_panel.show_picker();});
    lv_style_init(&style);
    lv_style_set_img_recolor_opa(&style, LV_OPA_30);
    lv_style_set_img_recolor(&style, lv_color_black());
    lv_style_set_border_width(&style, 0);
    lv_style_set_bg_color(&style, lv_color_hex(0x08090B));

    ws.register_notify_update(this);    
}

MainPanel::~MainPanel() {
  if (tabview != NULL) {
    lv_obj_del(tabview);
    tabview = NULL;
  }

  sensors.clear();
}

void MainPanel::subscribe() {
  spdlog::trace("main panel subscribing");
  ws.send_jsonrpc("printer.gcode.help", [this](json &d) { console_panel.handle_macros(d); });
  print_panel.subscribe();
}

PrinterTunePanel& MainPanel::get_tune_panel() {
  return printertune_panel;
}

void MainPanel::init(json &j) {
  std::lock_guard<std::mutex> lock(lv_lock);
  for (const auto &el : sensors) {
    auto target_value = j[json::json_pointer(fmt::format("/result/status/{}/target", el.first))];
    if (!target_value.is_null()) {
      int target = target_value.template get<int>();
      el.second->update_target(target);
    }

    auto temp_value = j[json::json_pointer(fmt::format("/result/status/{}/temperature", el.first))];
    if (!temp_value.is_null()) {
      int value = temp_value.template get<int>();
      el.second->update_series(value);
      el.second->update_value(value);
    }
  }

  macros_panel.populate();

  auto fans = State::get_instance()->get_display_fans();
  print_status_panel.init(fans);
  printertune_panel.init(j);
}

void MainPanel::consume(json &j) {  
  std::lock_guard<std::mutex> lock(lv_lock);
  for (const auto &el : sensors) {
    auto target_value = j[json::json_pointer(fmt::format("/params/0/{}/target", el.first))];
    if (!target_value.is_null()) {
      int target = target_value.template get<int>();
      el.second->update_target(target);
    }

    auto temp_value = j[json::json_pointer(fmt::format("/params/0/{}/temperature", el.first))];
    if (!temp_value.is_null()) {
      int value = temp_value.template get<int>();
      el.second->update_series(value);
      el.second->update_value(value);
    }
  }  
}

static void scroll_begin_event(lv_event_t * e)
{
  /*Disable the scroll animations. Triggered when a tab button is clicked */
  if (lv_event_get_code(e) == LV_EVENT_SCROLL_BEGIN) {
    lv_anim_t * a = (lv_anim_t*)lv_event_get_param(e);
    if(a)  a->time = 0;
  }
}

void MainPanel::create_panel() {
  lv_obj_clear_flag(lv_tabview_get_content(tabview), LV_OBJ_FLAG_SCROLLABLE);
  lv_obj_add_event_cb(lv_tabview_get_content(tabview), scroll_begin_event, LV_EVENT_SCROLL_BEGIN, NULL);
  
  lv_obj_t * tab_btns = lv_tabview_get_tab_btns(tabview);
  lv_obj_set_style_bg_color(tab_btns, lv_color_hex(madman::BLUE), LV_STATE_CHECKED | LV_PART_ITEMS);
  lv_obj_set_style_bg_color(tab_btns, lv_color_hex(madman::PANEL), LV_PART_ITEMS);
  lv_obj_set_style_outline_width(tab_btns, 0, LV_PART_ITEMS | LV_STATE_FOCUS_KEY | LV_STATE_FOCUS_KEY);
  guppy_border(tab_btns, LV_PART_ITEMS);
  guppy_border(tab_btns, LV_PART_ITEMS | LV_STATE_CHECKED, 2, 0x5CC8FF);
  lv_obj_set_style_text_font(tab_btns, &lv_font_montserrat_14, LV_PART_ITEMS);
  lv_obj_set_style_pad_all(tab_btns, 3, 0);
  lv_obj_set_style_pad_row(tab_btns, 5, 0);
  lv_obj_add_event_cb(tab_btns, sidebar_mascot_draw, LV_EVENT_DRAW_PART_BEGIN, nullptr);
  lv_obj_add_event_cb(tab_btns, sidebar_mascot_draw, LV_EVENT_DRAW_PART_END, nullptr);

  // lv_obj_set_style_text_font(lv_scr_act(), LV_FONT_DEFAULT, 0);

  lv_obj_set_style_pad_all(main_tab, 0, 0);
  lv_obj_set_style_pad_all(macros_tab, 0, 0);
  lv_obj_set_style_pad_all(console_tab, 0, 0);
  lv_obj_set_style_pad_all(printertune_tab, 0, 0);
  lv_obj_set_style_pad_all(setting_tab, 0, 0);

  create_main(main_tab);
  
}

void MainPanel::arrange_categories() {
  category_grid::setup(filament_tab,"Filament handling","Spools","Calibration");
  category_grid::place(filament_tab,change_btn,0,0);
  category_grid::place(filament_tab,manual_btn,0,1);
  category_grid::place(filament_tab,colors_btn,0,2);
  category_grid::place(filament_tab,spools_btn,1,0);
  setting_panel.place_filament(filament_tab);
  printertune_panel.place_filament(filament_tab);
  printertune_panel.place_power(setting_panel.get_container());
  category_grid::place(printertune_panel.get_container(),tune_home_btn,1,0);
}

void MainPanel::handle_homing_cb(lv_event_t *event) {
  spdlog::trace("clicked homing1");
  if (lv_event_get_code(event) == LV_EVENT_CLICKED) {
    spdlog::trace("clicked homing");
    homing_panel.foreground();
  }
}

void MainPanel::handle_extrude_cb(lv_event_t *event) {
  if (lv_event_get_code(event) == LV_EVENT_CLICKED) {
    spdlog::trace("clicked extruder");
    lv_tabview_set_act(tabview,1,LV_ANIM_OFF);
  }
}

void MainPanel::handle_fanpanel_cb(lv_event_t *event) {
  if (lv_event_get_code(event) == LV_EVENT_CLICKED) {
    spdlog::trace("clicked fan panel");
    fan_panel.foreground();
  }
}

void MainPanel::handle_ledpanel_cb(lv_event_t *event) {
  if (lv_event_get_code(event) == LV_EVENT_CLICKED) {
    spdlog::trace("clicked led panel");
    led_panel.foreground();
  }
}

void MainPanel::handle_print_cb(lv_event_t *event) {
  if (lv_event_get_code(event) == LV_EVENT_CLICKED) {
    spdlog::trace("clicked print");
    print_panel.foreground();
  }
}

void MainPanel::create_main(lv_obj_t * parent)
{
    lv_obj_set_flex_flow(parent, LV_FLEX_FLOW_ROW_WRAP);

    static lv_coord_t grid_main_row_dsc[] = {LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_TEMPLATE_LAST};
    static lv_coord_t grid_main_col_dsc[] = {LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_FR(1), LV_GRID_FR(1),
      LV_GRID_TEMPLATE_LAST};

    lv_obj_clear_flag(main_cont, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_height(main_cont, LV_PCT(100));

    lv_obj_set_flex_grow(main_cont, 1);
    lv_obj_set_grid_dsc_array(main_cont, grid_main_col_dsc, grid_main_row_dsc);    

    lv_obj_set_grid_cell(homing_btn.get_container(), LV_GRID_ALIGN_CENTER, 2, 1, LV_GRID_ALIGN_CENTER, 0, 1);
    lv_obj_set_grid_cell(extrude_btn.get_container(), LV_GRID_ALIGN_CENTER, 3, 1, LV_GRID_ALIGN_CENTER, 0, 1);
    lv_obj_set_grid_cell(action_btn.get_container(), LV_GRID_ALIGN_CENTER, 2, 1, LV_GRID_ALIGN_CENTER, 1, 1);
    lv_obj_set_grid_cell(led_btn.get_container(), LV_GRID_ALIGN_CENTER, 3, 1, LV_GRID_ALIGN_CENTER, 1, 1);
    lv_obj_set_grid_cell(print_btn.get_container(), LV_GRID_ALIGN_CENTER, 2, 1, LV_GRID_ALIGN_START, 2, 1);
    // Decorative mascot occupies the otherwise empty right-hand bottom grid cell.
    lv_obj_t* mascot = lv_obj_create(main_cont);
    lv_obj_remove_style_all(mascot);
    lv_obj_set_size(mascot, 154, 114);
    lv_obj_clear_flag(mascot, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_grid_cell(mascot, LV_GRID_ALIGN_CENTER, 3, 1, LV_GRID_ALIGN_START, 2, 1);
    lv_obj_t* fish = lv_img_create(mascot);
    lv_img_set_src(fish, &madman_barracuda);
    lv_obj_clear_flag(fish, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_align(fish, LV_ALIGN_TOP_MID, 0, 1);
    lv_obj_t* fish_title = lv_label_create(mascot);
    lv_label_set_text(fish_title, "Sick Fish Barracuda");
    lv_obj_set_style_text_font(fish_title, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(fish_title, lv_color_hex(0xB6D0E3), 0);
    lv_obj_align(fish_title, LV_ALIGN_TOP_MID, 0, 69);
    lv_obj_t* slogan = lv_label_create(mascot);
    lv_label_set_text(slogan, "Serious Engineering.\nQuestionable Mascots.");
    lv_obj_set_style_text_font(slogan, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(slogan, lv_color_hex(0xB6D0E3), 0);
    lv_obj_set_style_text_align(slogan, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_align(slogan, LV_ALIGN_BOTTOM_MID, 0, 0);
    // Dedicated, noninteractive home-screen credit in the space below Print.
    lv_obj_t* brand = lv_label_create(main_cont);
    lv_label_set_text(brand, "Engineering By Alliance Electronics");
    lv_obj_set_style_text_font(brand, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(brand, lv_color_hex(0xB6D0E3), 0);
    lv_obj_set_style_text_align(brand, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_pad_bottom(brand, 6, 0);
    lv_obj_set_grid_cell(brand, LV_GRID_ALIGN_STRETCH, 2, 2, LV_GRID_ALIGN_END, 2, 1);

    // Shared ButtonContainer supplies the same frame on every panel.
    lv_obj_clear_flag(temp_cont, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_size(temp_cont, LV_PCT(50), LV_PCT(50));
    lv_obj_set_style_pad_all(temp_cont, 0, 0);

    lv_obj_set_flex_flow(temp_cont, LV_FLEX_FLOW_ROW_WRAP);
    lv_obj_set_grid_cell(temp_cont, LV_GRID_ALIGN_START, 0, 2, LV_GRID_ALIGN_CENTER, 0, 2);
    
    lv_obj_align(temp_chart, LV_ALIGN_CENTER, 0, 0);
    lv_obj_set_size(temp_chart, LV_PCT(45), LV_PCT(40));
    lv_obj_set_style_size(temp_chart, 0, LV_PART_INDICATOR);

    // Keep the black UI but give the temperature plot an independent,
    // high-contrast graphite grid. The series retain their original colors.
    lv_obj_set_style_bg_color(temp_chart, lv_color_hex(0x101418), LV_PART_MAIN);
    lv_obj_set_style_bg_opa(temp_chart, LV_OPA_COVER, LV_PART_MAIN);
    guppy_border(temp_chart);
    lv_obj_set_style_line_color(temp_chart, lv_color_hex(0x56636F), LV_PART_MAIN);
    lv_obj_set_style_line_width(temp_chart, 1, LV_PART_MAIN);
    lv_obj_set_style_line_opa(temp_chart, LV_OPA_COVER, LV_PART_MAIN);
    lv_obj_set_style_line_color(temp_chart, lv_color_hex(0xBBC5CF), LV_PART_TICKS);
    lv_obj_set_style_line_opa(temp_chart, LV_OPA_COVER, LV_PART_TICKS);
    lv_obj_set_style_line_width(temp_chart, 1, LV_PART_TICKS);
    lv_obj_set_style_text_color(temp_chart, lv_color_hex(0xDFE6ED), LV_PART_TICKS);
    lv_obj_set_style_text_opa(temp_chart, LV_OPA_COVER, LV_PART_TICKS);
    lv_obj_set_style_text_font(temp_chart, &lv_font_montserrat_14, LV_PART_TICKS);

    lv_chart_set_range(temp_chart, LV_CHART_AXIS_PRIMARY_Y, 0, 300);
    lv_obj_set_grid_cell(temp_chart, LV_GRID_ALIGN_END, 0, 2, LV_GRID_ALIGN_END, 2, 1);
    lv_chart_set_axis_tick(temp_chart, LV_CHART_AXIS_PRIMARY_Y, 4, 2, 6, 1, true, 50);

    // Six horizontal levels (0..300 C), with about six vertical grid
    // intervals in the visible portion of the original 5000/256 zoom.
    lv_chart_set_div_line_count(temp_chart, 6, 118);
    lv_chart_set_point_count(temp_chart, 5000);
    lv_chart_set_zoom_x(temp_chart, 5000);
    lv_obj_update_layout(temp_chart);
    lv_obj_scroll_to_x(temp_chart, LV_COORD_MAX, LV_ANIM_OFF);
}

void MainPanel::create_sensors(json &temp_sensors) {
  std::lock_guard<std::mutex> lock(lv_lock);
  sensors.clear();
  for (auto &sensor : temp_sensors.items()) {
    std::string key = sensor.key();
    bool controllable = sensor.value()["controllable"].template get<bool>();

    lv_color_t color_code = lv_palette_main(LV_PALETTE_ORANGE);
    if (!sensor.value()["color"].is_number()) {
      std::string color = sensor.value()["color"].template get<std::string>();
      if (color == "red") {
	color_code = lv_palette_main(LV_PALETTE_RED);
      } else if (color == "purple") {
	color_code = lv_palette_main(LV_PALETTE_PURPLE);
      } else if (color == "blue") {
	color_code = lv_palette_main(LV_PALETTE_BLUE);	
      }
    } else {
      color_code = lv_palette_main((lv_palette_t)sensor.value()["color"].template get<int>());
    }

    std::string display_name = sensor.value()["display_name"].template get<std::string>();

    const void* sensor_img = &maniac_dryer;
    if (key == "extruder") {
      sensor_img = &maniac_nozzle_feed;
    } else if (key == "heater_bed") {
      sensor_img = &maniac_mesh;
    }

    lv_chart_series_t *temp_series =
      lv_chart_add_series(temp_chart, color_code, LV_CHART_AXIS_PRIMARY_Y);

    sensors.insert({key, std::make_shared<SensorContainer>(ws, temp_cont, sensor_img, 150,
			   display_name.c_str(), color_code, controllable, false, numpad, key,
        		   temp_chart, temp_series)});
  }
}

void MainPanel::create_fans(json &fans) {
  fan_panel.create_fans(fans);
}

void MainPanel::create_leds(json &leds) {
  led_panel.init(leds);
}

void MainPanel::enable_spoolman() {
  spoolman_panel.init();
  setting_panel.enable_spoolman();
  extruder_panel.enable_spoolman();
}
