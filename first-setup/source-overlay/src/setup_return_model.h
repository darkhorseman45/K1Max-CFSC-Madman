#pragma once
#include <string>
namespace setup_wizard {
struct ReturnRoute {
    std::string tool;
    bool requested=false;
    void begin(const std::string& name){tool=name;requested=false;}
    void cancel(){tool.clear();requested=false;}
    bool closed(const std::string& name){
        if(tool.empty()||requested)return false;
        // Spool setup may open Colors / Cutter before its own panel closes.
        bool filament=(tool=="spools"||tool=="colors")&&(name=="spools"||name=="colors");
        if(tool!=name&&!filament)return false;
        requested=true;return true;
    }
    bool consume(bool idle){
        if(!requested||!idle)return false;
        cancel();return true;
    }
};
}
