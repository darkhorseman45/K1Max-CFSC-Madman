#pragma once
#include "dryer_monitor_model.h"
#include "lvgl/lvgl.h"
#include <functional>
#include <pthread.h>
#include <mutex>
#include <atomic>
class DryerMonitorPanel {
public:
 explicit DryerMonitorPanel(std::function<dryer::Reading()> fetch=dryer::fetch_local,
  std::string prefs="/usr/data/GuppyScreen-CFS-C-FB1-Boot/dryer-alert.txt");
 ~DryerMonitorPanel();
 void foreground();
private:
 std::function<dryer::Reading()> fetch;
 std::string prefs;
 std::mutex mu;
 pthread_t worker{};
 bool worker_started=false;
 std::atomic<bool> stop{false};
 bool visible=false,save_failed=false,worker_failed=false;
 int limit;
 dryer::History history;
 lv_obj_t *panel,*back,*minus,*plus,*alert,*temp_value,*rh_value,*state,*limit_text;
 lv_obj_t *charts[2];
 lv_chart_series_t *series[2];
 std::array<lv_coord_t,dryer::Points> values[2];
 lv_timer_t* timer;
 static void* worker_entry(void*);
 void work();
 void close();
 void refresh();
 static void click(lv_event_t*);
 static void tick(lv_timer_t*);
};
