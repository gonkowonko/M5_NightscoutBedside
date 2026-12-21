// The clock-screen layouts, and their names in M5NS.INI and the settings API.
#pragma once

#include <strings.h>

#include <cstdint>

enum class LayoutId : uint8_t {
  BigClock,      // the time fills the screen, glucose in a strip below
  Balanced,      // the same arrangement with a smaller clock and larger strip
  GlucoseFirst,  // a huge reading, the time small at the top
  EqualRows,     // time and reading the same size
};

constexpr int kLayoutCount = 4;
constexpr const char* kLayoutNames[kLayoutCount] = {"big_clock", "balanced", "glucose_first",
                                                    "equal_rows"};

inline const char* layoutName(LayoutId id) { return kLayoutNames[(int)id]; }

// Returns false, leaving `out` alone, if the name isn't known.
inline bool parseLayout(const char* s, LayoutId& out) {
  for (int i = 0; s && i < kLayoutCount; i++) {
    if (strcasecmp(s, kLayoutNames[i]) == 0) {
      out = (LayoutId)i;
      return true;
    }
  }
  return false;
}
