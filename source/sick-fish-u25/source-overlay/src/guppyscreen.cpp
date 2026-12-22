#include "display_sleep_policy.h"
#include "madman_style.h"
#include "guppyscreen.h"

#include "config.h"
#ifndef OS_ANDROID
  #include "lv_drivers/display/fbdev.h"
  #include "lv_drivers/indev/evdev.h"
  
  #include "spdlog/sinks/rotating_file_sink.h"
  #include "spdlog/sinks/stdout_sinks.h"

#else
  #include "spdlog/sinks/android_sink.h"
#endif

#include "printer_select_panel.h"
#include "spdlog/spdlog.h"
#include "state.h"
#include "cfs_model.h"
#include <cstdlib>
#include <cstring>
#include "theme.h"
#include "touch_alignment.h"

GuppyScreen *GuppyScreen::instance = NULL;
lv_style_t GuppyScreen::style_container;
lv_style_t GuppyScreen::style_imgbtn_default;
lv_style_t GuppyScreen::style_imgbtn_pressed;
lv_style_t GuppyScreen::style_imgbtn_disabled;
lv_theme_t GuppyScreen::th_new;

#ifndef OS_ANDROID
lv_obj_t *GuppyScreen::screen_saver = NULL;
#endif

KWebSocketClient GuppyScreen::ws(NULL);

std::mutex GuppyScreen::lv_lock;

LV_IMG_DECLARE(sick_fish_splash);

namespace {
void show_sick_fish_splash() {
    if (lv_disp_get_hor_res(nullptr) != 800 || lv_disp_get_ver_res(nullptr) != 480) return;
    lv_obj_t *splash = lv_obj_create(lv_layer_top());
    lv_obj_remove_style_all(splash);
    lv_obj_set_size(splash, 800, 480);
    lv_obj_center(splash);
    lv_obj_clear_flag(splash, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_add_flag(splash, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_t *img = lv_img_create(splash);
    lv_img_set_src(img, &sick_fish_splash);
    lv_obj_center(img);
    lv_obj_t *title = lv_label_create(splash);
    lv_label_set_text(title, "SICK FISH BARRACUDA");
    lv_obj_set_style_text_color(title, lv_color_hex(0xD6F9FF), 0);
    lv_obj_set_style_text_font(title, &lv_font_montserrat_40, 0);
    lv_obj_align(title, LV_ALIGN_BOTTOM_MID, 0, -66);
    lv_obj_t *slogan = lv_label_create(splash);
    lv_label_set_text(slogan, "Old hardware never dies. The Madman just modifies it.");
    lv_obj_set_style_text_font(slogan, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(slogan, lv_color_hex(0x79DCE7), 0);
    lv_obj_align(slogan, LV_ALIGN_BOTTOM_MID, 0, -43);
    lv_obj_t *stock = lv_label_create(splash);
    lv_label_set_text(stock, "STOCK SUCKS!");
    lv_obj_set_style_text_color(stock, lv_color_hex(0xFFFFFF), 0);
    lv_obj_set_style_text_font(stock, &lv_font_montserrat_20, 0);
    lv_obj_align(stock, LV_ALIGN_BOTTOM_MID, 0, -14);
    lv_refr_now(nullptr);
    lv_timer_t *timer = lv_timer_create([](lv_timer_t *t) {
        lv_obj_del(static_cast<lv_obj_t *>(t->user_data));
    }, 2200, splash);
    if (timer) lv_timer_set_repeat_count(timer, 1);
    else lv_obj_del(splash);
}

// During an early-boot handoff, display the actual GUI immediately, but block
// all local and remote touch actions until native initialization is complete.
struct BootGuard {
    lv_obj_t *overlay = nullptr;
    lv_obj_t *message = nullptr;
    unsigned ready_count = 0;
    KWebSocketClient *ws = nullptr;
};
BootGuard boot_guard;

void boot_guard_tick(lv_timer_t *timer) {
    if (!boot_guard.overlay) return;
    const auto snapshot = State::get_instance()->snapshot();
    const bool ready = boot_guard.ws && boot_guard.ws->isConnected() && cfsc::idle(snapshot);
    bool pointer_down = false;
    for (lv_indev_t *i = lv_indev_get_next(NULL); i; i = lv_indev_get_next(i)) {
        if (i->proc.state == LV_INDEV_STATE_PR) pointer_down = true;
    }
    if (ready && !pointer_down) {
        if (++boot_guard.ready_count >= 3) {
            lv_obj_del(boot_guard.overlay);
            boot_guard.overlay = nullptr;
            lv_timer_del(timer);
            spdlog::info("Early boot: native CFS-C ready; touchscreen controls unlocked.");
        }
    } else {
        boot_guard.ready_count = 0;
        if (cfsc::str(cfsc::field(cfsc::field(snapshot,"webhooks"),"state")) == "ready")
            lv_label_set_text(boot_guard.message,"CFS-C is initializing.\nControls unlock automatically when ready.");
        else lv_label_set_text(boot_guard.message,"Waiting for printer services.\nControls are temporarily locked.");
    }
}

void setup_boot_guard(KWebSocketClient &ws) {
    const char *mode = std::getenv("GUPPY_BOOT_WAIT_CFS");
    if (!mode || std::strcmp(mode,"1")) return;
    boot_guard.ws = &ws;
    boot_guard.overlay = lv_obj_create(lv_layer_top());
    lv_obj_set_size(boot_guard.overlay, LV_PCT(100), LV_PCT(100));
    lv_obj_center(boot_guard.overlay);
    lv_obj_clear_flag(boot_guard.overlay, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_add_flag(boot_guard.overlay, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_bg_color(boot_guard.overlay, lv_color_black(), LV_PART_MAIN);
    lv_obj_set_style_bg_opa(boot_guard.overlay, LV_OPA_50, LV_PART_MAIN);
    lv_obj_set_style_border_width(boot_guard.overlay, 0, LV_PART_MAIN);
    lv_obj_t *card = lv_obj_create(boot_guard.overlay);
    lv_obj_set_size(card, LV_PCT(74), 100);
    lv_obj_center(card);
    lv_obj_clear_flag(card, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_add_flag(card, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_bg_color(card, lv_color_hex(0x101418), LV_PART_MAIN);
    lv_obj_set_style_bg_opa(card, LV_OPA_COVER, LV_PART_MAIN);
    lv_obj_set_style_border_width(card, 2, LV_PART_MAIN);
    lv_obj_set_style_border_color(card, lv_color_hex(0x91A0AD), LV_PART_MAIN);
    boot_guard.message = lv_label_create(card);
    lv_obj_set_width(boot_guard.message, LV_PCT(98));
    lv_obj_set_style_text_align(boot_guard.message, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_font(boot_guard.message, &lv_font_montserrat_20, 0);
    lv_label_set_long_mode(boot_guard.message, LV_LABEL_LONG_WRAP);
    lv_label_set_text(boot_guard.message,"CFS-C is initializing.\nControls unlock automatically when ready.");
    lv_obj_center(boot_guard.message);
    lv_timer_create(boot_guard_tick, 500, nullptr);
    spdlog::info("Early boot: touchscreen controls locked until native CFS-C is ready.");
}
}

GuppyScreen::GuppyScreen()
  : spoolman_panel(ws, lv_lock)
  , main_panel(ws, lv_lock, spoolman_panel)
  , init_panel(main_panel, main_panel.get_tune_panel().get_bedmesh_panel(), lv_lock)
{
  main_panel.create_panel();
}

GuppyScreen *GuppyScreen::get() {
  if (instance == NULL) {
    instance = new GuppyScreen();
  }

  return instance;
}

GuppyScreen *GuppyScreen::init(std::function<void(lv_color_t, lv_color_t)> hal_init) {
  hlog_disable();

  // config
  Config *conf = Config::get_instance();
  const auto sleep_value=conf->get_json("/display_sleep_sec");
  display_sleep::set_seconds(sleep_value.is_number_integer()?sleep_value.get<int64_t>():-1);
  const std::string ll_path = conf->df() + "log_level";
  auto ll = spdlog::level::from_str(
      conf->get_json("/printers").empty() 
      ? "debug" 
      : conf->get<std::string>(ll_path));

  auto selected_theme = conf->get_json("/theme").empty()
          ? "blue.json"
          : conf->get<std::string>("/theme") + ".json";
  auto theme_config = fs::canonical(conf->get_path()).parent_path() / "themes" / selected_theme;

  ThemeConfig *theme_conf = ThemeConfig::get_instance();
  theme_conf->init(theme_config);

  auto primary_color = theme_conf->get_json("/primary_color").empty()
          ? lv_color_hex(0x2196F3)
          : lv_color_hex(std::stoul(theme_conf->get<std::string>("/primary_color"), nullptr, 16));

  auto secondary_color = theme_conf->get_json("/secondary_color").empty()
          ? lv_color_hex(0xF44336)
          : lv_color_hex(std::stoul(theme_conf->get<std::string>("/secondary_color"), nullptr, 16));

#ifndef OS_ANDROID
  auto console_sink = std::make_shared<spdlog::sinks::stdout_sink_mt>();
  auto file_sink = std::make_shared<spdlog::sinks::rotating_file_sink_mt>(
      conf->get<std::string>("/log_path"), 1048576 * 10, 3);
  spdlog::sinks_init_list log_sinks{console_sink, file_sink};

#else
  auto android_sink = std::make_shared<spdlog::sinks::android_sink_mt>();
  spdlog::sinks_init_list log_sinks{android_sink};
#endif  // OS_ANDROID

  auto klogger = std::make_shared<spdlog::logger>("guppyscreen", log_sinks);
  spdlog::register_logger(klogger);

  spdlog::set_level(ll);
  spdlog::set_default_logger(klogger);
  klogger->flush_on(ll);

#ifdef GUPPYSCREEN_VERSION
  spdlog::info("Sick Fish Barracuda Version: {}", GUPPYSCREEN_VERSION);
#endif  // GUPPYSCREEN_VERSION

  spdlog::info("DPI: {}", LV_DPI_DEF);
  /*LittlevGL init*/
  lv_init();

#if !defined(SIMULATOR) && !defined(OS_ANDROID)
  /*Linux frame buffer device init*/
  fbdev_init();
  fbdev_unblank();
#endif  // OS_ANDROID

  hal_init(primary_color, secondary_color);
  lv_png_init();

  lv_style_init(&style_container);
  lv_style_set_border_width(&style_container, 0);
  lv_style_set_radius(&style_container, 0);
  lv_style_set_bg_color(&style_container, lv_color_hex(madman::BLACK));
  lv_style_set_text_color(&style_container, lv_color_hex(madman::TEXT));

//  lv_style_init(&style_imgbtn_default);
//  lv_style_set_img_recolor_opa(&style_imgbtn_default, LV_OPA_100);
//  lv_style_set_img_recolor(&style_imgbtn_default, lv_color_black());

  lv_style_init(&style_imgbtn_pressed);
  lv_style_set_img_recolor_opa(&style_imgbtn_pressed, LV_OPA_100);
  lv_style_set_img_recolor(&style_imgbtn_pressed, primary_color);

  lv_style_init(&style_imgbtn_disabled);
  lv_style_set_img_recolor_opa(&style_imgbtn_disabled, LV_OPA_100);
  lv_style_set_img_recolor(&style_imgbtn_disabled, lv_palette_darken(LV_PALETTE_GREY, 1));

  /*Initia1ize the new theme from the current theme*/

  lv_theme_t *th_act = lv_disp_get_theme(NULL);
  th_new = *th_act;

  /*Set the parent theme and the style apply callback for the new theme*/
  lv_theme_set_parent(&th_new, th_act);
  lv_theme_set_apply_cb(&th_new, &GuppyScreen::new_theme_apply_cb);

  /*Assign the new theme to the current display*/
  lv_disp_set_theme(NULL, &th_new);

  ws.register_notify_update(State::get_instance());

  GuppyScreen *gs = GuppyScreen::get();
  auto printers = conf->get_json("/printers");
  if (!printers.empty()) {
    // start initializing all guppy components
    std::string ws_url = fmt::format("ws://{}:{}/websocket",
                                     conf->get<std::string>(conf->df() + "moonraker_host"),
                                     conf->get<uint32_t>(conf->df() + "moonraker_port"));

    spdlog::info("connecting to printer at {}", ws_url);
    gs->connect_ws(ws_url);
  }

#ifndef OS_ANDROID
  screen_saver = lv_obj_create(lv_layer_top());
  lv_obj_remove_style_all(screen_saver);
  lv_obj_set_size(screen_saver, LV_PCT(100), LV_PCT(100));
  lv_obj_set_style_bg_color(screen_saver, lv_color_black(), 0);
  lv_obj_set_style_bg_opa(screen_saver, LV_OPA_COVER, 0);
  lv_obj_add_flag(screen_saver, LV_OBJ_FLAG_CLICKABLE | LV_OBJ_FLAG_HIDDEN);
  lv_obj_clear_flag(screen_saver, LV_OBJ_FLAG_SCROLLABLE);

  lv_obj_t *main_screen = lv_disp_get_scr_act(NULL);
  auto touch_calibrated = conf->get_json("/touch_calibrated");
  if (!guppy_alignment_supported() && !touch_calibrated.is_null()) {
    auto is_calibrated = touch_calibrated.template get<bool>();
    if (is_calibrated) {
      auto calibration_coeff = conf->get_json("/touch_calibration_coeff");
      if (calibration_coeff.is_null()) {
        lv_tc_register_coeff_save_cb(&GuppyScreen::save_calibration_coeff);
        lv_obj_t *touch_calibrate_scr = lv_tc_screen_create();

        lv_disp_load_scr(touch_calibrate_scr);

        lv_tc_screen_start(touch_calibrate_scr);
        lv_obj_add_event_cb(touch_calibrate_scr, &GuppyScreen::handle_calibrated, LV_EVENT_READY, main_screen);
        spdlog::info("running touch calibration");
      } else {
        // load calibration data
        auto c = calibration_coeff.template get<std::vector<float>>();
        lv_tc_coeff_t coeff = {true, c[0], c[1], c[2], c[3], c[4], c[5]};
        lv_tc_set_coeff(coeff, false);
        spdlog::info("loaded calibration coefficients");
      }
    }
  }
#endif // OS_ANDROID

  setup_boot_guard(ws);
  show_sick_fish_splash();
  return gs;
}

void GuppyScreen::loop() {
  /*Handle LitlevGL tasks (tickless mode)*/
#if !defined(SIMULATOR) && !defined(OS_ANDROID)
  display_sleep::Policy sleep_policy;
  bool wake_wait_release=false;
  spdlog::info("Display sleep: {} seconds (-1 = Never); calibration wake protection enabled.", display_sleep::seconds());
#endif

  while (1) {
    lv_lock.lock();
    lv_timer_handler();

#if !defined(SIMULATOR) && !defined(OS_ANDROID)
    const auto decision=sleep_policy.step(display_sleep::seconds(),
      display_sleep::protected_activity(),lv_disp_get_inactive_time(NULL));
    if(decision.reset_inactivity)lv_disp_trig_activity(NULL);
    if(decision.transition==display_sleep::Transition::Sleep){
      spdlog::debug("putting display to sleeping");
      wake_wait_release=false;
      lv_obj_clear_flag(screen_saver,LV_OBJ_FLAG_HIDDEN);
      lv_obj_move_foreground(screen_saver);
      fbdev_blank(); // shared fb1 remains untouched by the driver.
    } else if(decision.transition==display_sleep::Transition::Wake){
      spdlog::debug("waking up display");
      fbdev_unblank();
      wake_wait_release=true;
    }
    if(wake_wait_release){
      // Consume the wake gesture, rather than passing it to a printer control.
      bool pressed=false;
      for(lv_indev_t* i=lv_indev_get_next(NULL);i;i=lv_indev_get_next(i))
        if(i->proc.state==LV_INDEV_STATE_PR)pressed=true;
      if(!pressed){
        lv_obj_add_flag(screen_saver,LV_OBJ_FLAG_HIDDEN);
        lv_disp_trig_activity(NULL);
        wake_wait_release=false;
      }
    }
#endif  // SIMULATOR/OS_ANDROID
    lv_lock.unlock();

    usleep(5000);
  }
}

std::mutex &GuppyScreen::get_lock() {
    return lv_lock;
}

void GuppyScreen::connect_ws(const std::string &url) {
  init_panel.set_message(LV_SYMBOL_WARNING " Waiting for printer to initialize...");
  ws.connect(url.c_str(),
   [this]() { init_panel.connected(ws); },
   [this]() { init_panel.disconnected(ws); });
}

void GuppyScreen::new_theme_apply_cb(lv_theme_t *th, lv_obj_t *obj) {
  LV_UNUSED(th);

  if (lv_obj_check_type(obj, &lv_obj_class)) {
    lv_obj_add_style(obj, &style_container, 0);
  }

  if (lv_obj_check_type(obj, &lv_imgbtn_class)) {
//    lv_obj_add_style(obj, &style_imgbtn_default, LV_STATE_DEFAULT);
    lv_obj_add_style(obj, &style_imgbtn_pressed, LV_STATE_PRESSED);
    lv_obj_add_style(obj, &style_imgbtn_disabled, LV_STATE_DISABLED);
  }
}

void GuppyScreen::handle_calibrated(lv_event_t *event) {
  spdlog::info("finished calibration");
  lv_obj_t *main_screen = (lv_obj_t *)event->user_data;
  lv_disp_load_scr(main_screen);
}

void GuppyScreen::save_calibration_coeff(lv_tc_coeff_t coeff) {
  Config *conf = Config::get_instance();
  conf->set<std::vector<float>>("/touch_calibration_coeff",
                                {coeff.a, coeff.b, coeff.c, coeff.d, coeff.e, coeff.f});
  conf->save();
}

void GuppyScreen::refresh_theme() {
  lv_theme_t *th = lv_theme_default_get();
  ThemeConfig *theme_conf = ThemeConfig::get_instance();
  auto primary_color = theme_conf->get_json("/primary_color").empty()
                       ? lv_color_hex(0x2196F3)
                       : lv_color_hex(std::stoul(theme_conf->get<std::string>("/primary_color"), nullptr, 16));

  auto secondary_color = theme_conf->get_json("/secondary_color").empty()
                         ? lv_color_hex(0xF44336)
                         : lv_color_hex(std::stoul(theme_conf->get<std::string>("/secondary_color"), nullptr, 16));

  lv_disp_t *disp = lv_disp_get_default();
  lv_theme_t * new_theme =  lv_theme_default_init(disp, primary_color, secondary_color, true, th->font_normal);
  th_new = *new_theme;
  lv_theme_set_parent(&th_new, new_theme);
  lv_theme_set_apply_cb(&th_new, &GuppyScreen::new_theme_apply_cb);
  lv_disp_set_theme(disp, &th_new);
  lv_style_set_img_recolor(&style_imgbtn_pressed, primary_color);
}

/*Set in lv_conf.h as `LV_TICK_CUSTOM_SYS_TIME_EXPR`*/
uint32_t custom_tick_get(void) {
  static uint64_t start_ms = 0;
  if (start_ms == 0) {
    struct timeval tv_start;
    gettimeofday(&tv_start, NULL);
    start_ms = (tv_start.tv_sec * 1000000 + tv_start.tv_usec) / 1000;
  }

  struct timeval tv_now;
  gettimeofday(&tv_now, NULL);
  uint64_t now_ms;
  now_ms = (tv_now.tv_sec * 1000000 + tv_now.tv_usec) / 1000;

  uint32_t time_ms = now_ms - start_ms;
  return time_ms;
}
