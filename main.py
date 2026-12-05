#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast — make.fun entry (program/v1).

Renders a single appetising photograph of a legendary breakfast made from
ONE egg and plain kitchen ingredients, using only the Python standard
library, and writes it to /output/entry.png (1024x1024, <= 1 MiB).

Scene: a sunny-side-up egg with a glossy golden yolk on a white ceramic
plate, with golden toast, crispy bacon, cherry tomatoes and fresh herbs,
steam rising, warm morning light on a wooden table.
Deterministic: fixed seed, no input, no network, no time dependence.
"""

import math
import os
import random
import struct
import zlib

W = 1024
H = 1024
SEED = 20261206

OUT_PATH = "/output/entry.png"
FALLBACK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "output", "entry.png")

rng = random.Random(SEED)

# ---------------------------------------------------------------- buffer
buf = bytearray(W * H * 3)


def _idx(x, y):
    return (y * W + x) * 3


def set_px(x, y, r, g, b):
    if 0 <= x < W and 0 <= y < H:
        i = _idx(x, y)
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b


def blend_px(x, y, r, g, b, a):
    """Alpha-blend colour (r,g,b) with opacity a (0..1) over pixel (x,y)."""
    if 0 <= x < W and 0 <= y < H and a > 0.0:
        i = _idx(x, y)
        if a >= 1.0:
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b
        else:
            ia = 1.0 - a
            buf[i] = int(buf[i] * ia + r * a + 0.5)
            buf[i + 1] = int(buf[i + 1] * ia + g * a + 0.5)
            buf[i + 2] = int(buf[i + 2] * ia + b * a + 0.5)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_rgb(c1, c2, t):
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


# ---------------------------------------------------------------- helpers
def fill_vertical_gradient(top, bottom):
    for y in range(H):
        t = y / (H - 1)
        r = int(lerp(top[0], bottom[0], t))
        g = int(lerp(top[1], bottom[1], t))
        b = int(lerp(top[2], bottom[2], t))
        base = y * W * 3
        for x in range(W):
            i = base + x * 3
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b


def soft_ellipse(cx, cy, rx, ry, color, alpha, feather=1.0):
    """Filled ellipse with a soft (feathered) edge, alpha-blended."""
    x0 = max(0, int(cx - rx - 2))
    x1 = min(W - 1, int(cx + rx + 2))
    y0 = max(0, int(cy - ry - 2))
    y1 = min(H - 1, int(cy + ry + 2))
    r, g, b = color
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        dy2 = dy * dy
        if dy2 > 1.44:
            continue
        for x in range(x0, x1 + 1):
            dx = (x - cx) / rx
            d = dx * dx + dy2
            if d >= 1.44:
                continue
            if d <= 1.0:
                a = alpha
            else:
                a = alpha * max(0.0, 1.0 - (math.sqrt(d) - 1.0) / 0.2 * feather)
            blend_px(x, y, r, g, b, a)


def radial_shade_ellipse(cx, cy, rx, ry, inner, outer, alpha=1.0):
    """Ellipse filled with a radial gradient (inner colour at centre)."""
    x0 = max(0, int(cx - rx))
    x1 = min(W - 1, int(cx + rx))
    y0 = max(0, int(cy - ry))
    y1 = min(H - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        dy2 = dy * dy
        for x in range(x0, x1 + 1):
            dx = (x - cx) / rx
            d = dx * dx + dy2
            if d > 1.0:
                continue
            t = math.sqrt(d)
            r = int(lerp(inner[0], outer[0], t))
            g = int(lerp(inner[1], outer[1], t))
            b = int(lerp(inner[2], outer[2], t))
            blend_px(x, y, r, g, b, alpha)


def wobbly_blob(cx, cy, base_r, wobble, color_fn, seed_phase=0.0):
    """Filled blob whose radius varies with angle (organic fried-egg white)."""
    r_max = base_r * (1.0 + max(wobble))
    x0 = max(0, int(cx - r_max))
    x1 = min(W - 1, int(cx + r_max))
    y0 = max(0, int(cy - r_max))
    y1 = min(H - 1, int(cy + r_max))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx = x - cx
            dy = y - cy
            dist = math.hypot(dx, dy)
            if dist > r_max:
                continue
            ang = math.atan2(dy, dx)
            rr = base_r * (1.0
                           + wobble[0] * math.sin(3 * ang + seed_phase)
                           + wobble[1] * math.sin(5 * ang + 1.7 + seed_phase)
                           + wobble[2] * math.sin(8 * ang + 4.1 + seed_phase))
            if dist <= rr:
                edge = dist / rr
                col = color_fn(edge, ang, dist)
                if col is not None:
                    blend_px(x, y, col[0], col[1], col[2], col[3] if len(col) > 3 else 1.0)


def rotated_rect(cx, cy, w, h, angle_deg, color_fn, corner_r=0.0):
    """Filled rotated rectangle; color_fn(u, v) with u,v in -1..1.
    corner_r: rounded-corner radius as a fraction of the half-size (0 = square)."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    hw, hh = w / 2.0, h / 2.0
    # bounding box
    corners = []
    for sx, sy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
        corners.append((cx + sx * ca - sy * sa, cy + sx * sa + sy * ca))
    xs = [c[0] for c in corners]
    ys = [c[1] for c in corners]
    x0 = max(0, int(min(xs)) - 1)
    x1 = min(W - 1, int(max(xs)) + 1)
    y0 = max(0, int(min(ys)) - 1)
    y1 = min(H - 1, int(max(ys)) + 1)
    cr = corner_r
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx = x - cx
            dy = y - cy
            # inverse rotate
            u = (dx * ca + dy * sa) / hw
            v = (-dx * sa + dy * ca) / hh
            if -1.0 <= u <= 1.0 and -1.0 <= v <= 1.0:
                if cr > 0.0:
                    au, av = abs(u), abs(v)
                    if au > 1.0 - cr and av > 1.0 - cr:
                        if math.hypot(au - (1.0 - cr), av - (1.0 - cr)) > cr:
                            continue
                col = color_fn(u, v)
                if col is not None:
                    blend_px(x, y, col[0], col[1], col[2], col[3] if len(col) > 3 else 1.0)


# ---------------------------------------------------------------- scene
def draw_table():
    # Warm wooden table, lighter at top (window light), darker at bottom.
    fill_vertical_gradient((122, 84, 50), (74, 47, 27))
    # Wood grain: long horizontal bands with sinusoidal wobble.
    for y in range(0, H, 3):
        band = math.sin(y * 0.021 + 1.3) * 0.5 + math.sin(y * 0.008) * 0.5
        shade = int(10 * band)
        for x in range(0, W, 2):
            wob = math.sin((x * 0.004) + y * 0.05) * 6
            i = _idx(x, y)
            for c in range(3):
                v = buf[i + c] + shade + int(wob * 0.4)
                buf[i + c] = clamp(v)
    # A few darker plank seams.
    for sy in (250, 512, 780):
        for x in range(W):
            blend_px(x, sy + int(2 * math.sin(x * 0.01)), 30, 18, 10, 0.35)
    # Soft light pool from top-left.
    radial_shade_ellipse(300, 180, 700, 500, (255, 220, 160), (255, 220, 160),
                         alpha=0.0)  # no-op keep structure
    for y in range(H):
        for x in range(0, W, 2):
            d = math.hypot(x - 300, y - 160) / 900.0
            if d < 1.0:
                a = 0.10 * (1.0 - d)
                i = _idx(x, y)
                buf[i] = clamp(buf[i] + int(40 * a))
                buf[i + 1] = clamp(buf[i + 1] + int(26 * a))
                buf[i + 2] = clamp(buf[i + 2] + int(8 * a))


def draw_napkin():
    """Muted sage linen napkin under the plate, corners peeking out."""
    def napkin_color(u, v):
        base = lerp_rgb((122, 138, 122), (104, 120, 106),
                        0.5 + 0.5 * math.sin(v * 6.0))
        # woven check
        if (int((u + 1) * 14) % 2 == 0) and (int((v + 1) * 14) % 2 == 0):
            base = lerp_rgb(base, (140, 154, 138), 0.25)
        return (int(base[0]), int(base[1]), int(base[2]), 1.0)

    rotated_rect(512, 560, 900, 860, -4, napkin_color, corner_r=0.04)


def draw_plate_shadow():
    soft_ellipse(512, 560, 420, 400, (20, 10, 5), 0.45)


def draw_plate():
    # Ceramic plate: outer rim, inner well, soft shading, glossy rim light.
    radial_shade_ellipse(512, 540, 400, 392, (252, 248, 238), (226, 218, 200))
    # Rim ring (darker groove between rim and well).
    for y in range(148, 933):
        for x in range(112, 913):
            dx = (x - 512) / 400.0
            dy = (y - 540) / 392.0
            d = math.sqrt(dx * dx + dy * dy)
            if 0.78 < d < 0.815:
                blend_px(x, y, 190, 180, 158, 0.55)
            elif 0.965 < d < 1.0:
                blend_px(x, y, 200, 190, 168, 0.5)
    # Gloss highlight arc top-left of rim.
    for t in range(0, 120):
        ang = math.radians(195 + t * 0.9)
        x = int(512 + 385 * math.cos(ang))
        y = int(540 + 377 * math.sin(ang))
        soft_ellipse(x, y, 26, 10, (255, 255, 250), 0.25)


def draw_toast(cx, cy, angle):
    """A golden toast slice with crisp crust and a melting butter pat."""
    def toast_color(u, v):
        # crust border
        if abs(u) > 0.92 or abs(v) > 0.92:
            return (158, 96, 38, 1.0)
        # toasted patches: darker toward the middle, golden at edges
        patch = 0.5 + 0.5 * math.sin(u * 7.0 + v * 5.0) * math.sin(v * 9.0 - u * 3.0)
        base = lerp_rgb((242, 208, 148), (206, 148, 72), patch * 0.5)
        # light from top-left
        light = max(0.0, -u * 0.5 - v * 0.5) * 16
        # a few darker toast speckles
        if math.sin(u * 23.0) * math.sin(v * 29.0) > 0.93:
            base = lerp_rgb(base, (150, 96, 40), 0.5)
        return (clamp(base[0] + light), clamp(base[1] + light),
                clamp(base[2] + light * 0.6), 1.0)

    rotated_rect(cx, cy, 250, 190, angle, toast_color, corner_r=0.10)
    # Butter pat: small rounded square, melting, with a highlight.
    def butter_color(u, v):
        base = lerp_rgb((255, 214, 70), (255, 232, 140), max(0.0, -u - v) * 0.5)
        return (int(base[0]), int(base[1]), int(base[2]), 1.0)

    rotated_rect(cx + 14, cy - 6, 52, 36, angle + 8, butter_color, corner_r=0.25)
    soft_ellipse(cx + 40, cy + 20, 8, 18, (255, 216, 77), 0.85)


def draw_bacon(cx, cy, angle, length=300):
    """One wavy crispy bacon strip: dark meat with pale fat ribbons."""
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    # strip runs along local x axis, wavy in local y
    hw = length / 2.0
    x0 = max(0, int(cx - hw - 30))
    x1 = min(W - 1, int(cx + hw + 30))
    y0 = max(0, int(cy - 55))
    y1 = min(H - 1, int(cy + 55))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx = x - cx
            dy = y - cy
            lx = dx * ca + dy * sa
            ly = -dx * sa + dy * ca
            if abs(lx) > hw:
                continue
            wave = 8 * math.sin(lx * 0.024) + 4 * math.sin(lx * 0.06 + 2.0)
            half = 26 + 5 * math.sin(lx * 0.045 + 0.8)
            if abs(ly - wave) > half:
                continue
            # crisped edge
            edge = abs(ly - wave) / half
            if edge > 0.86:
                col = (88, 28, 16)
            else:
                # fat ribbons along the strip
                ribbon = math.sin((ly - wave) * 0.34 + math.sin(lx * 0.02) * 2.0)
                if ribbon > 0.6:
                    col = (228, 164, 118)
                elif ribbon > 0.25:
                    col = (176, 82, 50)
                else:
                    col = (142, 46, 26)
            # charred spots
            if math.sin(lx * 0.3) * math.sin(ly * 0.8) > 0.88:
                col = (66, 20, 12)
            blend_px(x, y, col[0], col[1], col[2], 1.0)
    # Glossy fat highlight.
    for lx in range(-int(hw) + 20, int(hw) - 20, 7):
        wave = 8 * math.sin(lx * 0.024) + 4 * math.sin(lx * 0.06 + 2.0)
        x = int(cx + lx * ca - (wave - 8) * sa)
        y = int(cy + lx * sa + (wave - 8) * ca)
        soft_ellipse(x, y, 10, 4, (255, 205, 160), 0.35)


def draw_egg(cx, cy):
    """Sunny-side-up egg: irregular glossy white, proud golden yolk."""

    def white_color(edge, ang, dist):
        # Brighter near the yolk, slightly grey-blue at the thin edge;
        # glossy highlights upper-left.
        t = edge
        base = lerp_rgb((255, 253, 244), (238, 232, 216), t * 0.85)
        # highlight blobs
        hx, hy = -70, -60
        hd = math.hypot(math.cos(ang) * dist - hx, math.sin(ang) * dist - hy)
        if hd < 90:
            f = (1 - hd / 90) * 22
            base = (clamp(base[0] + f), clamp(base[1] + f), clamp(base[2] + f))
        # thin crispy browned rim right at the edge
        if edge > 0.965:
            base = lerp_rgb(base, (196, 150, 96), (edge - 0.965) / 0.035 * 0.7)
        return (int(base[0]), int(base[1]), int(base[2]), 1.0)

    wobbly_blob(cx, cy, 205, (0.07, 0.05, 0.035), white_color, seed_phase=0.6)

    # Soft shadow the yolk dome casts on the white, down-right.
    soft_ellipse(cx + 16, cy + 26, 92, 66, (190, 150, 100), 0.16)
    # Glossy sheen band across the white, upper area.
    soft_ellipse(cx - 60, cy - 95, 130, 34, (255, 255, 255), 0.16)

    # Yolk: proud dome, radial gradient, specular highlight.
    radial_shade_ellipse(cx + 6, cy - 4, 96, 90, (255, 198, 44), (224, 106, 0))
    # Deeper orange crescent at the bottom of the yolk (dome shading).
    for y in range(cy - 100, cy + 100):
        for x in range(cx - 100, cx + 100):
            dx = (x - cx - 6) / 96.0
            dy = (y - cy + 4) / 90.0
            d = math.sqrt(dx * dx + dy * dy)
            if 0.90 < d <= 1.0:
                blend_px(x, y, 214, 104, 0, 0.5)
            elif d <= 1.0 and dy > 0.45:
                blend_px(x, y, 200, 92, 0, 0.18 * (dy - 0.45))
    # Specular highlight on the yolk.
    soft_ellipse(cx - 30, cy - 38, 34, 20, (255, 236, 170), 0.9)
    soft_ellipse(cx - 34, cy - 42, 13, 8, (255, 248, 220), 0.95)
    # Second small gloss dot.
    soft_ellipse(cx + 34, cy + 26, 12, 7, (255, 220, 130), 0.5)


def draw_tomato(cx, cy, r=52):
    """Cherry tomato half: red skin, juicy inner segments, seeds."""
    radial_shade_ellipse(cx, cy, r, r, (226, 74, 52), (178, 28, 20))
    # Inner flesh.
    radial_shade_ellipse(cx, cy, int(r * 0.78), int(r * 0.78),
                         (240, 96, 66), (214, 62, 40))
    # Seed pockets (small, subtle).
    for ang_deg, rr in ((40, 0.42), (150, 0.45), (265, 0.40)):
        a = math.radians(ang_deg)
        sx = cx + int(rr * r * math.cos(a))
        sy = cy + int(rr * r * math.sin(a))
        soft_ellipse(sx, sy, 8, 5, (246, 196, 110), 0.85)
        soft_ellipse(sx, sy, 4, 3, (250, 226, 160), 0.9)
    # Gloss.
    soft_ellipse(cx - int(r * 0.35), cy - int(r * 0.4), 14, 8, (255, 200, 180), 0.7)


def draw_herbs():
    """Scattered chopped parsley / chives over the plate and egg."""
    pts = []
    for _ in range(90):
        # concentrated near the egg and toast
        cx = rng.gauss(512, 190)
        cy = rng.gauss(560, 170)
        pts.append((cx, cy))
    for (x, y) in pts:
        if not (120 < x < 905 and 160 < y < 925):
            continue
        dx = (x - 512) / 400.0
        dy = (y - 540) / 392.0
        if dx * dx + dy * dy > 0.95:
            continue
        ln = rng.uniform(5, 11)
        an = rng.uniform(0, math.pi)
        col = rng.choice([(46, 110, 34), (74, 148, 52), (32, 88, 28)])
        x2 = x + ln * math.cos(an)
        y2 = y + ln * math.sin(an)
        steps = max(2, int(ln))
        for s in range(steps + 1):
            t = s / steps
            blend_px(int(x + (x2 - x) * t), int(y + (y2 - y) * t),
                     col[0], col[1], col[2], 0.95)


def draw_seasoning():
    """Cracked black pepper + flaky salt over the egg."""
    for _ in range(160):
        x = rng.gauss(518, 150)
        y = rng.gauss(536, 140)
        if not (300 < x < 730 and 330 < y < 740):
            continue
        if rng.random() < 0.6:
            blend_px(int(x), int(y), 30, 22, 16, 0.9)
            blend_px(int(x) + 1, int(y), 30, 22, 16, 0.6)
        else:
            blend_px(int(x), int(y), 255, 255, 250, 0.95)


def draw_steam():
    """Thin rising steam wisps above the hot egg."""
    for base_x, phase, height in ((470, 0.0, 260), (540, 1.9, 290), (610, 3.7, 240)):
        for y in range(180, 180 + height):
            t = (y - 180) / height  # 0 bottom, 1 top
            x = base_x + 26 * math.sin(t * 5.2 + phase) * (0.4 + t)
            width = 18 + 28 * t
            alpha = 0.30 * (1.0 - t) * (0.75 + 0.25 * math.sin(t * 9 + phase))
            for dx in range(-int(width), int(width) + 1):
                fall = 1.0 - abs(dx) / width
                blend_px(int(x) + dx, y, 255, 255, 255, alpha * fall * fall)


def draw_vignette():
    for y in range(H):
        for x in range(0, W, 2):
            dx = (x - 512) / 512.0
            dy = (y - 512) / 512.0
            d = dx * dx + dy * dy
            if d > 0.55:
                f = 1.0 - 0.16 * min(1.0, (d - 0.55) / 0.45)
                i = _idx(x, y)
                buf[i] = int(buf[i] * f)
                buf[i + 1] = int(buf[i + 1] * f)
                buf[i + 2] = int(buf[i + 2] * f)


def add_grain():
    """Very light film grain (kept tiny so the PNG stays small)."""
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            n = rng.randint(-3, 3)
            if n:
                i = _idx(x, y)
                buf[i] = clamp(buf[i] + n)
                buf[i + 1] = clamp(buf[i + 1] + n)
                buf[i + 2] = clamp(buf[i + 2] + n)


# ---------------------------------------------------------------- PNG out
def write_png(path, width, height, data):
    def chunk(ctype, payload):
        c = struct.pack(">I", len(payload)) + ctype + payload
        c += struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter: None
        raw += data[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_table()
    draw_napkin()
    draw_plate_shadow()
    draw_plate()
    # Back of plate: toast and bacon first, egg front and centre.
    draw_toast(700, 330, -18)
    draw_toast(742, 430, 24)
    draw_bacon(330, 330, -14)
    draw_bacon(318, 392, 8)
    # Tomato halves lower right.
    draw_tomato(742, 700, 54)
    draw_tomato(668, 748, 46)
    # The star: one egg, front and centre.
    draw_egg(512, 540)
    draw_seasoning()
    draw_herbs()
    draw_steam()
    draw_vignette()
    add_grain()

    try:
        os.makedirs("/output", exist_ok=True)
        out = OUT_PATH
    except OSError:
        out = FALLBACK_PATH
        os.makedirs(os.path.dirname(out), exist_ok=True)
    size = write_png(out, W, H, buf)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
