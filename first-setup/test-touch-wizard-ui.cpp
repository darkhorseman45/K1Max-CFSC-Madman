#include "touch_alignment.h"
#include "touch_alignment_model.h"
#include "config.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <fstream>
#include <unistd.h>
static uint32_t ticks=100;
static int setup_calls=0;
static bool setup_verified=false;
static void setup_done(bool verified){++setup_calls;setup_verified=verified;}
extern "C" uint32_t custom_tick_get(){return ticks;}
Config::Config(){}
Config* Config::get_instance(){static Config c;return &c;}
json& Config::get_json(const std::string&){static json j;return j;}
std::string Config::get_path(){return "/tmp/guppy-alignment-ui-test/guppyconfig.json";}
static lv_indev_drv_t pointers[2];
static lv_indev_data_t event_data[2];
static void read(lv_indev_drv_t* d,lv_indev_data_t* v){
    int i=d==&pointers[0]?0:1;
    v->point=event_data[i].point;
    v->state=event_data[i].state;
    v->continue_reading=false;
    guppy_alignment_filter(i,d,v);
}
static lv_color_t framebuffer[800*480];
static void flush(lv_disp_drv_t* d,const lv_area_t* a,lv_color_t* colors){
    for(int y=a->y1;y<=a->y2;++y)for(int x=a->x1;x<=a->x2;++x)
        if(x>=0&&x<800&&y>=0&&y<480)framebuffer[y*800+x]=colors[(y-a->y1)*(a->x2-a->x1+1)+x-a->x1];
    lv_disp_flush_ready(d);
}
static void snapshot(const char* path){
    std::ofstream f(path,std::ios::binary);f<<"P6\n800 480\n255\n";
    for(auto c:framebuffer){const char px[3]={(char)c.ch.red,(char)c.ch.green,(char)c.ch.blue};f.write(px,3);}
}
static void advance(){for(int i=0;i<4;++i){ticks+=35;lv_timer_handler();}}
static void click(int source,int x,int y){
    event_data[source].point.x=x;event_data[source].point.y=y;
    event_data[source].state=LV_INDEV_STATE_PR;advance();
    event_data[source].state=LV_INDEV_STATE_REL;advance();
}
static bool has_text(lv_obj_t *o,const char *text) {
    if(lv_obj_check_type(o,&lv_label_class)&&std::strstr(lv_label_get_text(o),text))return true;
    for(unsigned i=0;i<lv_obj_get_child_cnt(o);++i)if(has_text(lv_obj_get_child(o,i),text))return true;
    return false;
}
static void expect(const char *text) {
    if(!has_text(lv_layer_top(),text)){
        std::fprintf(stderr,"Missing label: %s\n",text);std::abort();
    }
}
int main(){
    system("mkdir -p /tmp/guppy-alignment-ui-test");
    std::remove("/tmp/guppy-alignment-ui-test/touch-alignment.dat");
    setenv("GUPPY_FRAMEBUFFER","/dev/fb1",1);
    lv_init();
    static lv_color_t pixels[800*32];
    static lv_disp_draw_buf_t buffer;lv_disp_draw_buf_init(&buffer,pixels,nullptr,800*32);
    static lv_disp_drv_t display;lv_disp_drv_init(&display);
    display.hor_res=800;display.ver_res=480;display.flush_cb=flush;display.draw_buf=&buffer;
    auto *d=lv_disp_drv_register(&display);guppy_alignment_init(d);assert(guppy_alignment_supported());
    for(int i=0;i<2;++i){
        lv_indev_drv_init(&pointers[i]);pointers[i].type=LV_INDEV_TYPE_POINTER;
        pointers[i].read_cb=read;pointers[i].disp=d;event_data[i].state=LV_INDEV_STATE_REL;lv_indev_drv_register(&pointers[i]);
    }
    guppy_alignment_open();advance();expect("Touch & Mouse Calibration");snapshot("alignment-menu.ppm");
    click(0,205,125);expect("Touchscreen test - Target 1");snapshot("alignment-target.ppm");
    for(auto p:alignment::targets)click(0,(int)p.x,(int)p.y);
    expect("PASS - alignment");snapshot("alignment-result.ppm");
    click(0,640,410);expect("Touch & Mouse Calibration");
    click(1,595,125);expect("Mouse test - Target 1");
    click(0,64,92);expect("Wrong input ignored");expect("Mouse test - Target 1");
    for(auto p:alignment::targets)click(1,(int)p.x,(int)p.y);
    expect("PASS - alignment");
    click(1,640,410);expect("Touch & Mouse Calibration");
    click(0,205,205);expect("Touchscreen calibration - Target 1");
    for(auto p:alignment::targets)click(0,(int)p.x-8,(int)p.y+6);
    expect("Calibration results");expect("Proposed correction");
    click(1,400,305);expect("calibration saved");
    lv_indev_data_t v={};v.point={392,246};v.state=LV_INDEV_STATE_PR;
    guppy_alignment_filter(0,&pointers[0],&v);
    assert(v.point.x==400&&v.point.y==240);
    v.point={392,246};guppy_alignment_filter(1,&pointers[1],&v);
    assert(v.point.x==392&&v.point.y==246);
    click(1,595,205);expect("Mouse calibration - Target 1");
    for(auto p:alignment::targets)click(1,(int)p.x+5,(int)p.y-4);
    expect("Proposed correction");click(1,400,305);expect("Mouse calibration saved");
    v.point={405,236};guppy_alignment_filter(1,&pointers[1],&v);assert(v.point.x==400&&v.point.y==240);
    v.point={392,246};guppy_alignment_filter(0,&pointers[0],&v);assert(v.point.x==400&&v.point.y==240);
    // Restart loader retains both.
    guppy_alignment_init(d);
    v.point={405,236};guppy_alignment_filter(1,&pointers[1],&v);assert(v.point.x==400&&v.point.y==240);
    click(1,400+5,355-4);expect("Free-touch test");click(1,405,236);expect("Mouse | Raw 405,236 | Aligned 400,240");
    click(1,722+5,450-4);expect("Touch & Mouse Calibration");
    click(1,595+5,280-4);expect("Mouse default alignment restored");
    v.point={405,236};guppy_alignment_filter(1,&pointers[1],&v);assert(v.point.x==405&&v.point.y==236);
    v.point={392,246};guppy_alignment_filter(0,&pointers[0],&v);assert(v.point.x==400&&v.point.y==240);
    click(1,205,280);expect("Touchscreen default alignment restored");
    v.point={392,246};guppy_alignment_filter(0,&pointers[0],&v);assert(v.point.x==392&&v.point.y==246);
    click(1,400,452);advance();assert(!has_text(lv_layer_top(),"Touch & Mouse Calibration"));
    // New setup entry launches physical targets directly, never the mouse menu.
    assert(guppy_alignment_begin_setup(setup_done));advance();
    expect("Touchscreen calibration - Target 1");
    assert(!guppy_alignment_begin_setup(setup_done));
    click(1,64,92);expect("Wrong input ignored");expect("Touchscreen calibration - Target 1");
    click(1,722,450);advance();assert(setup_calls==1&&!setup_verified);
    assert(guppy_alignment_begin_setup(setup_done));advance();
    for(auto p:alignment::targets)click(0,(int)p.x-8,(int)p.y+6);
    expect("Proposed correction");click(1,400,305);
    expect("Touchscreen test - Target 1");assert(setup_calls==1);
    // Verification—not just saving—is required to complete wizard calibration.
    for(auto p:alignment::targets)click(0,(int)p.x+22,(int)p.y+6);
    expect("Alignment can be improved");assert(!has_text(lv_layer_top(),"Continue setup"));
    click(1,400,305);expect("Touchscreen calibration - Target 1");
    for(auto p:alignment::targets)click(0,(int)p.x-8,(int)p.y+6);
    expect("Proposed correction");click(1,400,305);
    expect("Touchscreen test - Target 1");
    for(auto p:alignment::targets)click(0,(int)p.x-8,(int)p.y+6);
    expect("PASS - alignment");expect("Continue setup");assert(setup_calls==1);
    click(1,400,305);advance();assert(setup_calls==2&&setup_verified);
    v.point={392,246};guppy_alignment_filter(0,&pointers[0],&v);assert(v.point.x==400&&v.point.y==240);
    v.point={392,246};guppy_alignment_filter(1,&pointers[1],&v);assert(v.point.x==392&&v.point.y==246);
    std::puts("PASS: first-setup targets directly, cancel, wrong input, failed accuracy refuses completion, verified continuation and mouse independence.");
    std::puts("PASS: real LVGL events, both nine-target tests, wrong-input rejection, separate persisted calibration, free-touch coordinates, independent resets, exit.");
}
