// Trio's dynamic glucose colour: the hue slides from red (low) through green
// (at target) to purple (high). Matches calculateHueBasedGlucoseColor() in
// Trio's DynamicGlucoseColor.swift, with the fixed limits Trio passes to it.
#pragma once

#include <math.h>

#include <cstdint>

constexpr float kTrioLowMgdl = 55;
constexpr float kTrioHighMgdl = 220;
constexpr float kTrioSaturation = 0.6f;
constexpr float kTrioBrightness = 0.9f;
constexpr float kTrioNightBrightness = 0.5f;  // for in-range readings in night colours

inline float trioHue(float mgdl, float targetMgdl) {  // degrees
  if (mgdl <= kTrioLowMgdl) return 0;
  if (mgdl >= kTrioHighMgdl) return 270;
  if (mgdl <= targetMgdl) return 120 * (mgdl - kTrioLowMgdl) / (targetMgdl - kTrioLowMgdl);
  return 120 + 150 * (mgdl - targetMgdl) / (kTrioHighMgdl - targetMgdl);
}

// RGB888. targetMgdl must be between the two limits.
inline uint32_t trioColor(float mgdl, float targetMgdl, float brightness = kTrioBrightness) {
  float hue = trioHue(mgdl, targetMgdl);
  auto channel = [&](int n) -> uint32_t {  // standard HSV to RGB: n = 5, 3, 1 for R, G, B
    float k = fmodf(n + hue / 60, 6);
    float f = fmaxf(0, fminf(1, fminf(k, 4 - k)));
    return lroundf(255 * brightness * (1 - kTrioSaturation * f));
  };
  return channel(5) << 16 | channel(3) << 8 | channel(1);
}
