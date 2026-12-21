#include "display_sleep_policy.h"
#include <cassert>
#include <iostream>
using namespace display_sleep;
int main(){
 Policy p;
 const auto none=Transition::None,sleep=Transition::Sleep,wake=Transition::Wake;
 assert(normalize(-1)==-1);assert(normalize(0)==-1);assert(normalize(INT64_MAX)==-1);
 assert(normalize(86400)==86400);
 assert(p.step(-1,false,0xffffffff).transition==none);
 assert(p.step(-1,false,0xffffffff).transition==none);
 assert(p.step(300,false,999999).reset_inactivity);
 assert(p.step(300,false,299999).transition==none);
 assert(p.step(300,false,300000).transition==sleep);
 assert(p.step(300,false,0).transition==wake);
 assert(p.step(300,false,300000).transition==sleep);
 assert(p.step(-1,false,900000).transition==wake);
 assert(p.step(-1,false,0xffffffff).transition==none);
 set_seconds(300);assert(seconds()==300);
 assert(p.step(seconds(),false,999999).reset_inactivity);
 assert(p.step(seconds(),false,300000).transition==sleep);
 set_panel(ZOffset,true);assert(protected_activity());
 assert(p.step(seconds(),protected_activity(),900000).transition==wake);
 assert(p.step(seconds(),protected_activity(),0xffffffff).transition==none);
 set_panel(CfsCalibration,true);set_panel(ZOffset,false);assert(protected_activity());
 set_backend_active(true);set_panel(CfsCalibration,false);assert(protected_activity());
 assert(p.step(seconds(),protected_activity(),0xffffffff).reset_inactivity);
 set_backend_active(false);assert(!protected_activity());
 assert(p.step(seconds(),protected_activity(),0xffffffff).reset_inactivity);
 assert(p.step(seconds(),false,299999).transition==none);
 assert(p.step(seconds(),false,300000).transition==sleep);
 set_panel(TipLab,true);assert(p.step(seconds(),protected_activity(),0xffffffff).transition==wake);
 set_panel(TipLab,false);
 assert(p.step(seconds(),false,0xffffffff).reset_inactivity);
 std::cout<<"PASS: Never, numeric timeouts, live changes, overflow guard, wake, overlapping calibration protections, and fresh inactivity interval."<<std::endl;
}
