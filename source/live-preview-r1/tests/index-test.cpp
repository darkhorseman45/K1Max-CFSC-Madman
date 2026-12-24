#include "live_preview_layers.h"
#include <cassert>
#include <iostream>
int main(int argc,char **argv) {
  assert(argc == 2);
  auto starts = live_preview::index(argv[1]);
  assert(starts.size() == 293);
  for (size_t i=0;i<starts.size();++i) {
    assert(live_preview::current(starts, starts[i]) == int(i+1));
    assert(live_preview::current(starts, starts[i]-1) == int(i));
  }
  assert(live_preview::current(starts,0) == 0);
  assert(std::abs(live_preview::fraction(67,293)-66.0/293) < 1e-12);
  assert(live_preview::fraction(67,293) < live_preview::fraction(190,293));
  std::cout << "PASS: exact original multicolor G-code: " << starts.size()
            << " layer boundaries, layer 67 = " << live_preview::fraction(67,293)*100
            << "% bright; boundary positions verified.\n";
}
