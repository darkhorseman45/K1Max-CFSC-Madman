#include "setup_return_model.h"
#include <cassert>
int main(){
 setup_wizard::ReturnRoute r;
 assert(!r.closed("home")); // ordinary navigation unchanged
 r.begin("mesh");assert(!r.closed("home"));assert(r.closed("mesh"));
 assert(!r.consume(false));assert(r.consume(true));assert(!r.consume(true));
 r.begin("spools");assert(r.closed("colors"));assert(r.consume(true));
 r.begin("shape");r.cancel();assert(!r.closed("shape"));
 r.begin("path");assert(r.closed("path"));assert(!r.closed("path"));assert(r.consume(true));
}
