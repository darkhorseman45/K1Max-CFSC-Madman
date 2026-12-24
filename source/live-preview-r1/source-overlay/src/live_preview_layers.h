// Display-only helper: indexed G-code layer starts, never temporary toolhead Z.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <limits>
#include <string>
#include <vector>
#include <sys/stat.h>

namespace live_preview {
using offsets = std::vector<uint64_t>;

// Read only local regular G-code files. Bound memory and work on the K1 Max.
// Orca/Prusa use ;LAYER_CHANGE; some slicers use ;CHANGE_LAYER.
// A mixed or missing marker format is not treated as trustworthy.
inline offsets index(const std::string &path) {
  struct stat st{};
  if (stat(path.c_str(), &st) != 0 || !S_ISREG(st.st_mode) ||
      st.st_size <= 0 || st.st_size > 128LL * 1024 * 1024) return {};
  std::ifstream in(path, std::ios::binary);
  if (!in) return {};
  offsets result;
  char line[512];
  int kind = 0;
  while (in) {
    const auto at = in.tellg();
    if (at < 0) break;
    in.getline(line, sizeof(line));
    if (!in && !in.eof()) {
      if (in.bad()) return {};
      in.clear();
      in.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
    }
    if (!in.gcount() && !in) break;
    const auto n = std::strlen(line);
    if (n && line[n-1] == '\r') line[n-1] = 0;
    const int match = std::strcmp(line, ";LAYER_CHANGE") == 0 ? 1 :
                      std::strcmp(line, ";CHANGE_LAYER") == 0 ? 2 : 0;
    if (match) {
      if ((kind && kind != match) || result.size() >= 16384) return {};
      kind = match;
      result.push_back(static_cast<uint64_t>(at));
    }
  }
  // A read error or a file modified during indexing invalidates the result.
  struct stat after{};
  if (in.bad() || stat(path.c_str(), &after) != 0 ||
      st.st_size != after.st_size || st.st_mtime != after.st_mtime ||
      st.st_ino != after.st_ino) return {};
  return result;
}
inline int current(const offsets &starts, uint64_t position) {
  return static_cast<int>(std::upper_bound(starts.begin(), starts.end(), position) - starts.begin());
}
inline double fraction(int current_layer, int total_layer) {
  if (total_layer <= 0 || current_layer <= 0) return 0.0;
  return std::min(1.0, double(current_layer - 1) / total_layer);
}
}
