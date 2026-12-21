#!/usr/bin/env python3
"""Render a PNG preview of the clock screen from the generated .vlw fonts.

Mirrors the layout constants in src/display.cpp and reads the VLW files the
same way M5GFX does, so it doubles as a check of tools/make_fonts.py output.

    tools/.venv/bin/python tools/preview.py      # writes docs/preview.png
"""

import colorsys
import math
import os
import struct

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "fonts")

W, H = 320, 240
PAD_X = 14
CONTENT_W = W - 2 * PAD_X
DATE_LINE_H, MIN_GAP = 24, 4

# Mirrors kLayouts in src/display.cpp. Texts are (font, align, centre y).
LAYOUTS = {
    "big_clock": dict(divider=165, time=("clock", "center", 102), date=("line", 21), bg=("bg", 197),
                      arrow=(12, 34), strike=4, delta=("delta", "right", 188), age=("text14", "right", 211)),
    "balanced": dict(divider=130, time=("num104", "center", 82), date=("line", 21), bg=("num80", 182),
                     arrow=(8, 34), strike=5, delta=("num46", "right", 161), age=("text20", "right", 207)),
    "glucose_first": dict(divider=59, time=("num50", "left", 30), date=("stacked", 19), bg=("num136", 122),
                          arrow=(12, 46), strike=6, delta=("num46", "left", 208), age=("text26", "right", 208)),
    "equal_rows": dict(divider=96, time=("num96", "left", 50), date=("split", 24), bg=("num96", 142),
                       arrow=(10, 42), strike=6, delta=("num46", "right", 142), age=("text26", "left", 209)),
}

CLOCK, DIM, DIVIDER, GREY = "#F3F4F6", "#9CA3AF", "#262626", "#6B7280"
RED, AMBER, GREEN = "#F87171", "#FBBF24", "#4ADE80"


class Vlw:
    def __init__(self, path):
        data = open(path, "rb").read()
        count, _, size, _, ascent, descent = struct.unpack(">6i", data[:24])
        self.glyphs = {}
        ptr = 24 + count * 28
        max_ascent = abs(ascent)
        for i in range(count):
            code, h, w, adv, dy, dx, _ = struct.unpack(">7i", data[24 + i * 28: 52 + i * 28])
            self.glyphs[chr(code)] = (h, w, adv, dy, dx, data[ptr:ptr + w * h])
            ptr += w * h
            if code > 0x20:
                max_ascent = max(max_ascent, dy)
        self.digit_h = self.glyphs["0" if "0" in self.glyphs else "H"][3]

    def width(self, text):
        return sum(self.glyphs[c][2] for c in text if c in self.glyphs)

    def draw(self, img, text, x, cy, align, color):
        """Baseline-aligned, vertically centred on the digit height (like drawText)."""
        w = self.width(text)
        x -= {"left": 0, "center": w // 2, "right": w}[align]
        baseline = cy + self.digit_h // 2
        col = Image.new("RGB", (1, 1), color).getpixel((0, 0))
        for ch in text:
            h, gw, adv, dy, dx, bmp = self.glyphs[ch]
            if gw and h:
                mask = Image.frombytes("L", (gw, h), bmp)
                img.paste(Image.new("RGB", (gw, h), col), (x + dx, baseline - dy), mask)
            x += adv
        return w


def trio_color(mgdl, target, brightness=0.9):
    if mgdl <= target:
        hue = 120 * max(0, mgdl - 55) / (target - 55)
    else:
        hue = 120 + 150 * min(1, (mgdl - target) / (220 - target))
    return "#%02X%02X%02X" % tuple(int(255 * c + 0.5) for c in colorsys.hsv_to_rgb(hue / 360, 0.6, brightness))


def arrow(draw, cx, cy, angle, box, color):
    length, head, r = box - 6, box * 0.4, 2.5
    a = math.radians(angle)
    hx, hy = cx + math.cos(a) * length / 2, cy + math.sin(a) * length / 2
    tx, ty = cx - math.cos(a) * length / 2, cy - math.sin(a) * length / 2
    segs = [((tx, ty), (hx, hy))]
    for side in (-1, 1):
        b = a + math.pi + side * math.pi / 4
        segs.append(((hx, hy), (hx + math.cos(b) * head, hy + math.sin(b) * head)))
    for p, q in segs:
        draw.line([p, q], fill=color, width=int(r * 2))
        for x, y in (p, q):
            draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


ANGLES = {"DoubleUp": -90, "SingleUp": -90, "FortyFiveUp": -45, "Flat": 0,
          "FortyFiveDown": 45, "SingleDown": 90, "DoubleDown": 90}


def screen(f, date, temp, time, bg=None, delta="", trend=None, color=GREEN, stale=False, age="",
           layout="big_clock"):
    l = LAYOUTS[layout]
    img = Image.new("RGB", (W, H), "black")
    d = ImageDraw.Draw(img)
    edge = {"left": PAD_X, "center": PAD_X + CONTENT_W // 2, "right": PAD_X + CONTENT_W}

    font, align, cy = l["time"]
    f[font].draw(img, time, edge[align], cy, align, CLOCK)
    style, y = l["date"]
    if style == "line":
        f["text18"].draw(img, date, edge["left"], y, "left", DIM)
        f["text18"].draw(img, temp, edge["right"], y, "right", DIM)
    else:
        for text in (date.split(" ", 1) if style == "split" else [date]) + [temp]:
            f["text18"].draw(img, text, edge["right"], y, "right", DIM)
            y += DATE_LINE_H
    d.line([(PAD_X, l["divider"]), (PAD_X + CONTENT_W - 1, l["divider"])], fill=DIVIDER)

    font, cy = l["bg"]
    if bg is None or stale:
        color = GREY
    right = PAD_X + f[font].draw(img, "---" if bg is None else bg, PAD_X, cy, "left", color)
    if bg is not None and stale:
        d.rectangle([PAD_X, cy - l["strike"] // 2, right - 1, cy - l["strike"] // 2 + l["strike"] - 1], fill=GREY)
    if bg is not None and trend:
        gap, box = l["arrow"]
        x = right + gap
        arrow(d, x + box // 2, cy, ANGLES[trend], box, color)
        right = x + box
        if trend.startswith("Double"):
            arrow(d, x + box // 2 + box * 3 // 5, cy, ANGLES[trend], box, color)
            right += box * 3 // 5

    def beside(spec, small, text, c):
        font, align, cy = spec
        if align == "right" and l["delta"][1] == "right" and right + MIN_GAP + f[font].width(text) > edge["right"]:
            font = small
        f[font].draw(img, text, edge[align], cy, align, c)

    beside(l["delta"], "delta", delta.replace("-", "−"), color)
    beside(l["age"], "text14", age, RED if stale or age == "Refresh failed" else DIM)
    return img


# ---- Startup splash (mirrors displaySplash in src/display.cpp) ----
def splash(f, steps, footer, alert=False, version="1.4.0", frame=0):
    img = Image.new("RGB", (W, H), "black")
    d = ImageDraw.Draw(img)
    s = 4  # supersample the logo for smooth edges
    m = Image.new("L", (64 * s, 64 * s), 0)
    md = ImageDraw.Draw(m)
    md.ellipse([8 * s, 8 * s, 56 * s, 56 * s], fill=255)
    md.ellipse([(45 - 20) * s, (23 - 20) * s, (45 + 20) * s, (23 + 20) * s], fill=0)
    m = m.resize((64, 64), Image.LANCZOS)
    img.paste(Image.new("RGB", (64, 64), CLOCK), (160 - 32, 42 - 32), m)
    g = Image.new("L", (64 * s, 64 * s), 0)
    ImageDraw.Draw(g).ellipse([(46 - 5) * s, (40 - 5) * s, (46 + 5) * s, (40 + 5) * s], fill=255)
    g = g.resize((64, 64), Image.LANCZOS)
    img.paste(Image.new("RGB", (64, 64), GREEN), (160 - 32, 42 - 32), g)
    f["title"].draw(img, "Nightscout Bedside", 160, 85, "center", CLOCK)
    f["text14"].draw(img, f"v{version}  \u00b7  M5Stack Basic", 160, 110, "center", GREY)
    for i, (state, label, detail) in enumerate(steps):
        cy = 124 + 9 + i * 19
        x = PAD_X + 60
        if state == "ok":
            d.line([(x - 5, cy), (x - 2, cy + 3), (x + 4, cy - 4)], fill=GREEN, width=2)
        elif state == "fail":
            d.line([(x - 4, cy - 4), (x + 3, cy + 3)], fill=RED, width=2)
            d.line([(x + 3, cy - 4), (x - 4, cy + 3)], fill=RED, width=2)
        elif state == "wait":
            for j in range(3):
                c = CLOCK if j == frame else GREY
                d.ellipse([x - 6 + j * 5 - 2, cy - 2, x - 6 + j * 5 + 2, cy + 2], fill=c)
        else:
            d.ellipse([x - 3, cy - 2, x + 1, cy + 2], outline=GREY)
        f["text14"].draw(img, label, PAD_X + 70, cy, "left", GREY if state == "todo" else CLOCK)
        col = GREEN if state == "ok" else RED if state == "fail" else DIM
        f["text14"].draw(img, detail, PAD_X + 232, cy, "right", col)
    d.line([(PAD_X, 206), (PAD_X + CONTENT_W - 1, 206)], fill=DIVIDER)
    f["text14"].draw(img, footer, 160, 224, "center", RED if alert else DIM)
    return img


def main():
    f = {n: Vlw(os.path.join(FONTS, n + ".vlw")) for n in ("clock", "bg", "delta", "text18", "text14", "title",
                                                         "num46", "num50", "num80", "num96", "num104", "num136",
                                                         "text20", "text26")}
    shots = [
        screen(f, "Wed 14 Oct", "19.5°C", "23:47", "5.8", "+0.2", "Flat", GREEN, age="2 min ago"),
        screen(f, "Wed 14 Oct", "19.5°C", "03:12", "10.4", "+0.6", "FortyFiveUp", AMBER, age="just now"),
        screen(f, "Thu 15 Oct", "18.2°C", "06:58", "3.6", "-0.3", "DoubleDown", RED, age="4 min ago"),
        screen(f, "Thu 15 Oct", "", "07:30", "6.1", "0.0", "SingleDown", GREEN, stale=True, age="23 min ago"),
    ]
    gap = 12
    sheet = Image.new("RGB", (2 * W + gap, 2 * H + gap), "#444")
    for i, s in enumerate(shots):
        sheet.paste(s, ((i % 2) * (W + gap), (i // 2) * (H + gap)))
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    out = os.path.join(ROOT, "docs", "preview.png")
    sheet.save(out)
    print(out)
    # Every layout (columns) in two states (rows).
    names = list(LAYOUTS)
    lay = Image.new("RGB", (4 * W + 3 * gap, 2 * H + gap), "#444")
    for i, name in enumerate(names):
        lay.paste(screen(f, "Wed 14 Oct", "19.5°C", "23:47", "5.8", "+0.2", "Flat", GREEN, age="2 min ago",
                         layout=name), (i * (W + gap), 0))
        lay.paste(screen(f, "Wed 28 Oct", "19.5°C", "20:08", "22.4", "-1.8", "DoubleDown", RED,
                         age="14 min ago", layout=name), (i * (W + gap), H + gap))
    lay.save(os.path.join(ROOT, "docs", "layouts.png"))
    print(os.path.join(ROOT, "docs", "layouts.png"))
    # Trio dynamic colours (include/triocolor.h) for a target of 5.6.
    trio = Image.new("RGB", (4 * W + 3 * gap, 2 * H + gap), "#444")
    for i, (bg, tr, dlt) in enumerate([("3.1", "SingleDown", "-0.4"), ("4.2", "FortyFiveDown", "-0.2"),
                                       ("4.9", "Flat", "-0.1"), ("5.6", "Flat", "0.0"), ("7.4", "Flat", "+0.1"),
                                       ("9.0", "FortyFiveUp", "+0.3"), ("10.6", "FortyFiveUp", "+0.4"),
                                       ("13.5", "SingleUp", "+0.6")]):
        trio.paste(screen(f, "Wed 14 Oct", "19.5°C", "23:47", bg, dlt, tr, trio_color(float(bg) * 18, 5.6 * 18),
                          age="2 min ago", layout="glucose_first"), ((i % 4) * (W + gap), (i // 4) * (H + gap)))
    trio.save(os.path.join(ROOT, "docs", "trio-colours.png"))
    print(os.path.join(ROOT, "docs", "trio-colours.png"))
    boot = [
        splash(f, [("ok", "Settings", "M5NS.INI"), ("ok", "Wi-Fi", "MyHomeWiFi"),
                   ("wait", "Time", ""), ("todo", "Nightscout", "")], "Starting up\u2026"),
        splash(f, [("ok", "Settings", "M5NS.INI"), ("ok", "Wi-Fi", "MyHomeWiFi"),
                   ("ok", "Time", "23:47"), ("ok", "Nightscout", "5.8 mmol/L")],
               "Settings: m5clock.local \u00b7 192.168.1.50"),
        splash(f, [("ok", "Settings", "M5NS.INI"), ("fail", "Wi-Fi", "wrong password?"),
                   ("todo", "Time", ""), ("todo", "Nightscout", "")],
               "Check the Wi-Fi password in M5NS.INI", alert=True),
    ]
    sp = Image.new("RGB", (3 * W + 2 * gap, H), "#444")
    for i, s in enumerate(boot):
        sp.paste(s, (i * (W + gap), 0))
    sp.save(os.path.join(ROOT, "docs", "splash.png"))
    print(os.path.join(ROOT, "docs", "splash.png"))
    # Single screen at 2x (nearest-neighbour keeps the real pixels crisp).
    hero = os.path.join(ROOT, "docs", "clock.png")
    shots[0].resize((W * 2, H * 2), Image.NEAREST).save(hero)
    print(hero)


if __name__ == "__main__":
    main()
