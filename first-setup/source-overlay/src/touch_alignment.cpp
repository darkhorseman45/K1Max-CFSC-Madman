#include "touch_alignment.h"
#include "touch_alignment_model.h"
#include "config.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <string>
#include <vector>
#include <unistd.h>

namespace {
using alignment::Point;
using alignment::Map;
constexpr int W=800,H=480,TOP=50,BOTTOM=430;
constexpr uint32_t BG=0x08090B,PANEL=0x101418,BORDER=0x91A0AD,TEXT=0xE4E9ED,
    MUTED=0xAEBBC5,BLUE=0x39B7FF,GREEN=0x65D88F,RED=0xFF7777;
bool supported=false;
std::string filename;
struct Input {
    Map map;
    Point raw{0,0},mapped{0,0};
    lv_indev_drv_t* drv=nullptr;
};
Input inputs[2];
lv_obj_t *overlay=nullptr,*canvas=nullptr,*cross=nullptr,*dot=nullptr,*status=nullptr,*heading=nullptr;
enum class Mode { Menu, Test, Calibrate, Free, Result };
Mode mode=Mode::Menu;
int selected=0,step=0;
std::array<Point,9> samples;
double sum_sq=0,max_error=0;
alignment::Fit candidate;
bool result_calibrate=false;
guppy_alignment_setup_cb setup_callback=nullptr;
std::string feedback;
const char* name(int i){return i==0?"Touchscreen":"Mouse";}
bool save_maps(const Map& physical,const Map& remote) {
    std::string tmp=filename+".tmp";
    std::ofstream f(tmp,std::ios::trunc);
    if(!f)return false;
    f<<std::setprecision(15);
    for(const Map* m:{&physical,&remote})
        f<<m->a<<' '<<m->b<<' '<<m->c<<' '<<m->d<<' '<<m->e<<' '<<m->f<<'\n';
    f.flush();
    if(!f){f.close();std::remove(tmp.c_str());return false;}
    f.close();
    if(std::rename(tmp.c_str(),filename.c_str())!=0){std::remove(tmp.c_str());return false;}
    inputs[0].map=physical;inputs[1].map=remote;return true;
}
void load_maps() {
    std::ifstream f(filename);
    if(f) {
        Map m[2];
        for(auto &a:m)if(!(f>>a.a>>a.b>>a.c>>a.d>>a.e>>a.f))return;
        if(alignment::sane(m[0])&&alignment::sane(m[1])) {inputs[0].map=m[0];inputs[1].map=m[1];}
        return;
    }
    // Preserve a valid earlier Guppy physical calibration if one existed.
    try {
        auto *conf=Config::get_instance();
        auto enabled=conf->get_json("/touch_calibrated");
        auto coeff=conf->get_json("/touch_calibration_coeff");
        if(enabled.is_boolean()&&enabled.get<bool>()&&coeff.is_array()&&coeff.size()==6) {
            auto c=coeff.get<std::vector<double>>();
            Map m{c[0],c[1],c[2],c[3],c[4],c[5]};
            if(alignment::sane(m))inputs[0].map=m;
        }
    } catch(...) {}
}
lv_obj_t *rect(lv_obj_t *parent,int x,int y,int w,int h,uint32_t color,int border=0,int radius=0) {
    lv_obj_t* obj=lv_obj_create(parent);
    lv_obj_set_pos(obj,x,y);lv_obj_set_size(obj,w,h);
    lv_obj_clear_flag(obj,LV_OBJ_FLAG_SCROLLABLE|LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_pad_all(obj,0,0);
    lv_obj_set_style_bg_color(obj,lv_color_hex(color),0);
    lv_obj_set_style_bg_opa(obj,LV_OPA_COVER,0);
    lv_obj_set_style_border_width(obj,border,0);lv_obj_set_style_border_color(obj,lv_color_hex(BORDER),0);
    lv_obj_set_style_border_opa(obj,LV_OPA_COVER,0);
    lv_obj_set_style_radius(obj,radius,0);
    lv_obj_set_style_shadow_width(obj,0,0);
    return obj;
}
lv_obj_t *label(lv_obj_t *parent,const char *s,int x,int y,int width,const lv_font_t *font,uint32_t color) {
    lv_obj_t *o=lv_label_create(parent);
    lv_obj_set_pos(o,x,y);lv_obj_set_width(o,width);
    lv_obj_set_style_text_font(o,font,0);lv_obj_set_style_text_color(o,lv_color_hex(color),0);
    lv_obj_set_style_text_align(o,LV_TEXT_ALIGN_CENTER,0);
    lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);lv_label_set_text(o,s);
    lv_obj_clear_flag(o,LV_OBJ_FLAG_CLICKABLE);return o;
}
lv_obj_t *btn(lv_obj_t *parent,const char *text,int x,int y,int w,int h,lv_event_cb_t cb) {
    lv_obj_t *o=lv_btn_create(parent);
    lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);
    lv_obj_set_style_bg_color(o,lv_color_hex(PANEL),0);lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);
    lv_obj_set_style_border_width(o,2,0);lv_obj_set_style_border_color(o,lv_color_hex(BORDER),0);
    lv_obj_set_style_border_opa(o,LV_OPA_COVER,0);
    lv_obj_set_style_radius(o,7,0);lv_obj_set_style_shadow_width(o,0,0);
    lv_obj_t *l=lv_label_create(o);lv_label_set_text(l,text);
    lv_obj_set_style_text_font(l,&lv_font_montserrat_20,0);
    lv_obj_set_style_text_color(l,lv_color_hex(TEXT),0);lv_obj_center(l);
    lv_obj_add_event_cb(o,cb,LV_EVENT_CLICKED,nullptr);
    return o;
}
void menu();
void begin(Mode m,int input);
void results();
void close_alignment(bool verified) {
    if(!overlay)return;
    // Delete after LVGL finishes dispatching the button release.
    lv_obj_t* o=overlay;
    overlay=nullptr;canvas=nullptr;cross=nullptr;dot=nullptr;status=nullptr;heading=nullptr;
    auto cb=setup_callback;setup_callback=nullptr;
    lv_obj_del_async(o);
    if(cb)cb(verified);
}
void dismiss(lv_event_t*) {close_alignment(false);}
void back(lv_event_t*) {
    feedback.clear();
    if(setup_callback)close_alignment(false);else menu();
}
void clear() {
    lv_obj_clean(overlay);
    canvas=nullptr;cross=nullptr;dot=nullptr;status=nullptr;heading=nullptr;
}
void header(const char* caption) {
    heading=label(overlay,caption,0,12,W,&lv_font_montserrat_20,TEXT);
}
void menu() {
    clear();mode=Mode::Menu;header("Touch & Mouse Calibration");
    label(overlay,"PHYSICAL TOUCHSCREEN",30,64,350,&lv_font_montserrat_16,MUTED);
    label(overlay,"FLUIDD MOUSE",420,64,350,&lv_font_montserrat_16,MUTED);
    btn(overlay,"Test touchscreen",30,96,350,64,[](lv_event_t*){begin(Mode::Test,0);});
    btn(overlay,"Test mouse",420,96,350,64,[](lv_event_t*){begin(Mode::Test,1);});
    btn(overlay,"Calibrate touchscreen",30,174,350,64,[](lv_event_t*){begin(Mode::Calibrate,0);});
    btn(overlay,"Calibrate mouse",420,174,350,64,[](lv_event_t*){begin(Mode::Calibrate,1);});
    btn(overlay,"Reset touch alignment",30,252,350,58,[](lv_event_t*){
        feedback=save_maps(Map{},inputs[1].map)?"Touchscreen default alignment restored.":"Could not save alignment.";menu();
    });
    btn(overlay,"Reset mouse alignment",420,252,350,58,[](lv_event_t*){
        feedback=save_maps(inputs[0].map,Map{})?"Mouse default alignment restored.":"Could not save alignment.";menu();
    });
    btn(overlay,"Free-touch test",225,326,350,60,[](lv_event_t*){begin(Mode::Free,0);});
    status=label(overlay,feedback.empty()?"Choose the input you want to test.":feedback.c_str(),12,395,776,&lv_font_montserrat_16,MUTED);
    btn(overlay,"Back",330,434,140,38,dismiss);
}
void mark_cross(Point p) {
    lv_obj_set_pos(cross,(int)std::lround(p.x)-21,(int)std::lround(p.y)-TOP-21);
}
void show_dot(Point p,uint32_t color) {
    lv_obj_set_pos(dot,(int)std::lround(p.x)-5,(int)std::lround(p.y)-TOP-5);
    lv_obj_set_style_bg_color(dot,lv_color_hex(color),0);lv_obj_clear_flag(dot,LV_OBJ_FLAG_HIDDEN);
}
int source() {
    auto* active=lv_indev_get_act();
    if(!active)return -1;
    for(int i=0;i<2;++i)if(inputs[i].drv&&inputs[i].drv==active->driver)return i;
    return -1;
}
void touch_event(lv_event_t *e) {
    auto code=lv_event_get_code(e);
    if(code!=LV_EVENT_PRESSED&&code!=LV_EVENT_PRESSING)return;
    int i=source();if(i<0)return;
    auto raw=inputs[i].raw, mapped=inputs[i].mapped;
    if(mode==Mode::Free) {
        show_dot(mapped,i?BLUE:GREEN);
        lv_label_set_text_fmt(status,"%s | Raw %d,%d | Aligned %d,%d",name(i),(int)raw.x,(int)raw.y,(int)mapped.x,(int)mapped.y);
        return;
    }
    if(code!=LV_EVENT_PRESSED||step>=9||(mode!=Mode::Test&&mode!=Mode::Calibrate))return;
    if(i!=selected) {
        lv_label_set_text_fmt(status,"Use %s for these targets. Wrong input ignored.",selected?"the mouse":"the physical touchscreen");
        return;
    }
    const Point target=alignment::targets[step];
    const double er=alignment::error(mapped,target);
    samples[step]=raw;
    sum_sq+=er*er;max_error=std::max(max_error,er);
    show_dot(mapped,er<=(selected?8:15)?GREEN:RED);
    ++step;
    if(step==9) {
        result_calibrate=mode==Mode::Calibrate;
        mode=Mode::Result;
        // Delay changing the screen until after the active press is released.
        lv_obj_add_flag(cross,LV_OBJ_FLAG_HIDDEN);
        lv_label_set_text(status,"Targets complete. Release to view results.");
        return;
    }
    mark_cross(alignment::targets[step]);
    lv_label_set_text_fmt(heading,"%s %s - Target %d of 9",name(selected),mode==Mode::Calibrate?"calibration":"test",step+1);
    char msg[120]; std::snprintf(msg,sizeof msg,"Last: %d,%d | Error %.1f px | Tap the blue crosshair",(int)mapped.x,(int)mapped.y,er);
    lv_label_set_text(status,msg);
}
void begin(Mode m,int input) {
    clear();mode=m;selected=input;step=0;sum_sq=0;max_error=0;candidate=alignment::Fit{};
    char message[100];
    if(m==Mode::Free)std::snprintf(message,sizeof message,"Free-touch test - finger or mouse");
    else std::snprintf(message,sizeof message,"%s %s - Target 1 of 9",name(input),m==Mode::Calibrate?"calibration":"test");
    header(message);
    canvas=rect(overlay,0,TOP,W,BOTTOM-TOP,BG,0);
    lv_obj_add_flag(canvas,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_add_event_cb(canvas,touch_event,LV_EVENT_PRESSED,nullptr);
    lv_obj_add_event_cb(canvas,touch_event,LV_EVENT_PRESSING,nullptr);
    lv_obj_add_event_cb(canvas,[](lv_event_t*){
        if(mode==Mode::Result)results();
    },LV_EVENT_RELEASED,nullptr);
    lv_obj_add_event_cb(canvas,[](lv_event_t*){
        if(mode==Mode::Result)results();
    },LV_EVENT_PRESS_LOST,nullptr);
    if(m!=Mode::Free) {
        cross=rect(canvas,0,0,42,42,BG,0);
        lv_obj_set_style_bg_opa(cross,LV_OPA_TRANSP,0);
        lv_obj_t *ring=rect(cross,5,5,32,32,BG,2,LV_RADIUS_CIRCLE);
        lv_obj_set_style_bg_opa(ring,LV_OPA_TRANSP,0);lv_obj_set_style_border_color(ring,lv_color_hex(BLUE),0);
        rect(cross,0,20,42,2,BLUE);rect(cross,20,0,2,42,BLUE);
        mark_cross(alignment::targets[0]);
    }
    dot=rect(canvas,0,0,11,11,GREEN,0,LV_RADIUS_CIRCLE);
    lv_obj_add_flag(dot,LV_OBJ_FLAG_HIDDEN);
    status=label(overlay,m==Mode::Free?"Touch or click anywhere inside the test area.":"Tap the exact center of each blue crosshair.",8,432,642,&lv_font_montserrat_16,TEXT);
    btn(overlay,"Back",656,430,132,42,back);
}
void results() {
    clear();mode=Mode::Result;
    header(result_calibrate?"Calibration results":"Touch accuracy results");
    char text[160];
    const double rms=std::sqrt(sum_sq/9);
    std::snprintf(text,sizeof text,"%s\nAverage error (RMS): %.1f px\nLargest error: %.1f px",name(selected),rms,max_error);
    label(overlay,text,60,75,680,&lv_font_montserrat_20,TEXT);
    if(result_calibrate) {
        candidate=alignment::fit(samples);
        if(candidate.valid) {
            std::snprintf(text,sizeof text,"Proposed correction\nFit RMS %.1f px | Largest residual %.1f px",candidate.rms,candidate.max);
            label(overlay,text,40,177,720,&lv_font_montserrat_20,GREEN);
            btn(overlay,"Save calibration",225,276,350,62,[](lv_event_t*){
                const Map& a=selected==0?candidate.map:inputs[0].map;
                const Map& b=selected==1?candidate.map:inputs[1].map;
                if(candidate.valid&&save_maps(a,b)) {
                    if(setup_callback) {
                        // A fit is not proof of accurate touch: verify separately.
                        feedback.clear();begin(Mode::Test,0);return;
                    }
                    feedback=std::string(name(selected))+" calibration saved. Run the accuracy test to verify.";
                } else {
                    feedback="Calibration was not saved.";
                    if(setup_callback){results();return;}
                }
                menu();
            });
        } else {
            label(overlay,"Samples are inconsistent or correction is excessive.\nNo settings changed. Repeat the targets carefully.",40,178,720,&lv_font_montserrat_20,RED);
        }
    } else {
        bool pass=max_error<=(selected?8:15);
        label(overlay,pass?"PASS - alignment is within tolerance.":"Alignment can be improved. Calibrate and test again.",32,182,736,&lv_font_montserrat_20,pass?GREEN:RED);
        if(setup_callback&&pass&&selected==0)
            btn(overlay,"Continue setup",225,276,350,62,[](lv_event_t*){close_alignment(true);});
        else
            btn(overlay,"Calibrate this input",225,276,350,62,[](lv_event_t*){feedback.clear();begin(Mode::Calibrate,selected);});
    }
    if(setup_callback&&!feedback.empty())
        label(overlay,feedback.c_str(),32,343,736,&lv_font_montserrat_16,RED);
    btn(overlay,"Test again",50,378,220,62,[](lv_event_t*){feedback.clear();begin(result_calibrate?Mode::Calibrate:Mode::Test,selected);});
    btn(overlay,"Back",530,378,220,62,back);
}
}
extern "C" void guppy_alignment_init(lv_disp_t *display) {
    const char *fb=std::getenv("GUPPY_FRAMEBUFFER");
    supported=fb&&std::strcmp(fb,"/dev/fb1")==0&&display&&lv_disp_get_hor_res(display)==W&&
        lv_disp_get_ver_res(display)==H&&lv_disp_get_rotation(display)==LV_DISP_ROT_NONE;
    if(!supported)return;
    const std::string config=Config::get_instance()->get_path();
    filename=config.substr(0,config.find_last_of('/')+1)+"touch-alignment.dat";
    load_maps();
    std::fprintf(stderr,"Guppy touch/mouse alignment ready (independent maps).\n");
}
extern "C" bool guppy_alignment_supported(void){return supported;}
extern "C" void guppy_alignment_filter(int source,lv_indev_drv_t *drv,lv_indev_data_t *data) {
    if(!supported||source<0||source>1||drv->type!=LV_INDEV_TYPE_POINTER)return;
    auto& in=inputs[source];in.drv=drv;
    in.raw={(double)data->point.x,(double)data->point.y};
    auto p=in.map.apply(in.raw);
    const int x=std::max(0,std::min(W-1,(int)std::lround(p.x)));
    const int y=std::max(0,std::min(H-1,(int)std::lround(p.y)));
    in.mapped={(double)x,(double)y};
    data->point.x=x;data->point.y=y;
}
extern "C" void guppy_alignment_open(void) {
    if(!supported||overlay)return;
    overlay=rect(lv_layer_top(),0,0,W,H,BG,0);
    lv_obj_add_flag(overlay,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_move_foreground(overlay);
    feedback.clear();menu();
}
extern "C" bool guppy_alignment_begin_setup(guppy_alignment_setup_cb callback) {
    if(!supported||overlay||!callback)return false;
    setup_callback=callback;
    overlay=rect(lv_layer_top(),0,0,W,H,BG,0);
    lv_obj_add_flag(overlay,LV_OBJ_FLAG_CLICKABLE);
    lv_obj_move_foreground(overlay);
    feedback.clear();begin(Mode::Calibrate,0);
    return true;
}
