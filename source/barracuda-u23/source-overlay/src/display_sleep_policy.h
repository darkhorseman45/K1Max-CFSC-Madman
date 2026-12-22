#pragma once
#include <atomic>
#include <cstdint>
#include <limits>

// UI-only display policy. No motion, heater, firmware or G-code operations.
namespace display_sleep {
enum Panel : unsigned { ZOffset=1, CfsCalibration=2, TipLab=4, Network=8, WipePurge=16, UpdateCenter=32, DryerMonitor=64, Backup=128 };
inline std::atomic<int32_t>& seconds_store(){static std::atomic<int32_t> v{600};return v;}
inline std::atomic<unsigned>& panels_store(){static std::atomic<unsigned> v{0};return v;}
inline std::atomic<bool>& backend_store(){static std::atomic<bool> v{false};return v;}
inline int32_t normalize(int64_t sec){
    return sec>0 && sec<=std::numeric_limits<uint32_t>::max()/1000u ? static_cast<int32_t>(sec) : -1;
}
inline void set_seconds(int64_t sec){seconds_store().store(normalize(sec));}
inline int32_t seconds(){return seconds_store().load();}
inline void set_panel(Panel p,bool open){
    if(open)panels_store().fetch_or(static_cast<unsigned>(p));
    else panels_store().fetch_and(~static_cast<unsigned>(p));
}
inline void set_backend_active(bool active){backend_store().store(active);}
inline bool protected_activity(){return panels_store().load()!=0||backend_store().load();}
enum class Transition { None, Sleep, Wake };
struct Decision { Transition transition; bool reset_inactivity; };
class Policy{
    int32_t previous=-2;
    bool previously_protected=false, sleeping=false;
public:
    Decision step(int32_t timeout_sec,bool protected_now,uint32_t inactive_ms){
        timeout_sec=normalize(timeout_sec);
        bool reset=timeout_sec!=previous||protected_now||previously_protected;
        previous=timeout_sec;previously_protected=protected_now;
        bool should_sleep=timeout_sec>0&&!reset&&inactive_ms>=static_cast<uint32_t>(timeout_sec)*1000u;
        auto t=should_sleep==sleeping?Transition::None:(should_sleep?Transition::Sleep:Transition::Wake);
        sleeping=should_sleep;
        return {t,reset};
    }
};
}
