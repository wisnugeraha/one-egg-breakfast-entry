#!/usr/bin/env python3
"""make.fun entry: 'One Egg, One Legendary Breakfast'
(u-mfnakmal-one-egg-one-legendary-breakfast-92906f22).

Draws one legendary breakfast made from a single egg and plain
kitchen ingredients — a sunny-side-up egg on a plate with toast,
tomato and avocado — as a 1024x1024 PNG, using only the Python
standard library (zlib for PNG encoding, no Pillow: the grader
runs bare python3.13-slim). The picture is a flat illustration,
drawn from scanline spans, so it renders identically every run.

The house gate checks that /output/entry.png is a whole PNG or
JPEG of at most 1 MiB and 1024 by 1024 pixels; this program
applies the same gate after writing, so an invalid artifact is
caught here first.
"""

import os
import struct
import sys
import zlib

# The house gate on the entry picture.
SIZE = 1024
MAX_BYTES = 1_048_576

# Where the house scorer reads the entry from.
OUTPUT_PATH = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")

# Palette (R, G, B, A).
TABLE_TOP = (231, 199, 155, 255)
TABLE_BOTTOM = (221, 181, 126, 255)
BOARD = (122, 74, 38, 255)
BOARD_RIM = (94, 55, 25, 255)
PLATE = (251, 247, 239, 255)
PLATE_RIM = (227, 217, 198, 255)
SHADOW = (0, 0, 0, 70)
EGG_WHITE = (255, 253, 246, 255)
EGG_EDGE = (241, 234, 216, 255)
YOLK = (245, 158, 11, 255)
YOLK_DEEP = (217, 119, 6, 255)
YOLK_LIGHT = (253, 230, 138, 255)
TOAST = (232, 169, 61, 255)
CRUST = (185, 122, 31, 255)
TOMATO = (217, 43, 31, 255)
TOMATO_LIGHT = (248, 113, 113, 255)
AVOCADO = (122, 154, 59, 255)
AVOCADO_LIGHT = (181, 201, 120, 255)
HERB = (63, 98, 18, 255)
BANNER = (59, 42, 26, 255)
BANNER_TEXT = (245, 230, 200, 255)
STEAM = (255, 255, 255, 60)

# The caption inside the banner, drawn with the tiny bitmap font below.
CAPTION = "ONE EGG. LEGENDARY."

# 5x7 bitmap glyphs, one row per string, "#" = on.
GLYPHS = {
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    ".": ("00000", "00000", "00000", "00000", "00000", "00000", "00100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


class Canvas:
    """A 1024x1024 RGBA canvas built from horizontal spans."""

    def __init__(self, size: int = SIZE):
        self.size = size
        self.rows = [bytearray(size * 4) for _ in range(size)]

    def _span(self, y: int, x0: int, x1: int, color):
        if y < 0 or y >= self.size:
            return
        x0 = max(0, x0)
        x1 = min(self.size - 1, x1)
        if x1 < x0:
            return
        row = self.rows[y]
        r, g, b, a = color
        if a == 255:
            row[x0 * 4:(x1 + 1) * 4] = bytes((r, g, b, a)) * (x1 - x0 + 1)
        else:
            for x in range(x0, x1 + 1):
                i = x * 4
                row[i] = (r * a + row[i] * (255 - a)) // 255
                row[i + 1] = (g * a + row[i + 1] * (255 - a)) // 255
                row[i + 2] = (b * a + row[i + 2] * (255 - a)) // 255

    def fill_circle(self, cx: int, cy: int, radius: int, color):
        r2 = radius * radius
        for y in range(cy - radius, cy + radius + 1):
            dy = y - cy
            dx = int((r2 - dy * dy) ** 0.5) if r2 - dy * dy >= 0 else -1
            if dx >= 0:
                self._span(y, cx - dx, cx + dx, color)

    def fill_ellipse(self, cx: int, cy: int, rx: int, ry: int, color):
        for y in range(cy - ry, cy + ry + 1):
            dy = y - cy
            inside = 1.0 - (dy * dy) / float(ry * ry)
            if inside < 0:
                continue
            dx = int(rx * inside ** 0.5)
            self._span(y, cx - dx, cx + dx, color)

    def fill_polygon(self, points, color):
        """Scanline fill of a simple polygon given as (x, y) points."""
        ys = [p[1] for p in points]
        for y in range(max(0, min(ys)), min(self.size - 1, max(ys)) + 1):
            xs = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, int(xs[i]), int(xs[i + 1]), color)

    def rounded_rect(self, x0: int, y0: int, x1: int, y1: int, rad: int, color):
        for y in range(y0, y1 + 1):
            inset = 0
            if y - y0 < rad:
                dy = rad - (y - y0)
                inset = int(rad - (rad * rad - dy * dy) ** 0.5)
            elif y1 - y < rad:
                dy = rad - (y1 - y)
                inset = int(rad - (rad * rad - dy * dy) ** 0.5)
            self._span(y, x0 + inset, x1 - inset, color)

    def draw_text(self, text: str, x: int, y: int, scale: int, color):
        """Draw text with the 5x7 bitmap font, top-left at (x, y)."""
        cx = x
        for ch in text:
            glyph = GLYPHS.get(ch, GLYPHS[" "])
            for gy, grow in enumerate(glyph):
                for gx, bit in enumerate(grow):
                    if bit == "1":
                        for sy in range(scale):
                            self._span(
                                y + gy * scale + sy,
                                cx + gx * scale,
                                cx + gx * scale + scale - 1,
                                color,
                            )
            cx += 6 * scale


def build() -> Canvas:
    """Paint the breakfast: board, plate, egg, toast, tomato, avocado."""
    c = Canvas()
    # Warm table, a soft vertical gradient built one row at a time.
    for y in range(SIZE):
        t = y / (SIZE - 1)
        r = int(TABLE_TOP[0] + (TABLE_BOTTOM[0] - TABLE_TOP[0]) * t)
        g = int(TABLE_TOP[1] + (TABLE_BOTTOM[1] - TABLE_TOP[1]) * t)
        b = int(TABLE_TOP[2] + (TABLE_BOTTOM[2] - TABLE_TOP[2]) * t)
        c.rows[y] = bytearray(bytes((r, g, b, 255)) * SIZE)
    # Wooden board under the plate, then the plate with its shadow.
    c.fill_circle(512, 492, 440, BOARD_RIM)
    c.fill_circle(512, 488, 432, BOARD)
    c.fill_circle(516, 478, 332, SHADOW)
    c.fill_circle(512, 470, 330, PLATE_RIM)
    c.fill_circle(512, 470, 316, PLATE)
    # Avocado slices, top-left of the plate.
    c.fill_ellipse(318, 318, 78, 36, AVOCADO)
    c.fill_ellipse(318, 318, 58, 24, AVOCADO_LIGHT)
    c.fill_ellipse(352, 372, 66, 30, AVOCADO)
    c.fill_ellipse(352, 372, 48, 20, AVOCADO_LIGHT)
    # Cherry tomatoes, top-right of the plate.
    c.fill_circle(688, 300, 36, TOMATO)
    c.fill_circle(678, 290, 14, TOMATO_LIGHT)
    c.fill_circle(748, 358, 28, TOMATO)
    c.fill_circle(740, 350, 10, TOMATO_LIGHT)
    # Toast: crust triangle behind, golden triangle in front, twice.
    for pts in (
        [(262, 612), (404, 636), (288, 772)],
        [(336, 662), (468, 672), (396, 766)],
    ):
        # A slightly larger triangle behind, in crust colour, frames
        # the golden triangle so the toast reads as toasted, not flat.
        crust = [(pts[0][0] - 10, pts[0][1] - 8), (pts[1][0] + 10, pts[1][1] - 8), (pts[2][0], pts[2][1] + 10)]
        c.fill_polygon(crust, CRUST)
        c.fill_polygon(pts, TOAST)
    # The egg white: one fried egg, built from overlapping lobes so
    # its edge wobbles like a real fried egg instead of a disc.
    for cx, cy, r in (
        (512, 460, 148),
        (420, 500, 92),
        (604, 500, 92),
        (470, 380, 84),
        (556, 382, 84),
    ):
        c.fill_circle(cx, cy, r, EGG_EDGE)
    for cx, cy, r in (
        (512, 460, 140),
        (420, 500, 84),
        (604, 500, 84),
        (470, 380, 76),
        (556, 382, 76),
    ):
        c.fill_circle(cx, cy, r, EGG_WHITE)
    # The yolk: deep edge, bright core, glossy highlight.
    c.fill_circle(512, 455, 64, YOLK_DEEP)
    c.fill_circle(512, 455, 56, YOLK)
    c.fill_ellipse(492, 436, 22, 13, YOLK_LIGHT)
    # Herb leaves scattered over the white and the plate.
    for cx, cy, rx, ry in (
        (430, 420, 12, 5), (600, 410, 12, 5), (560, 540, 12, 5),
        (452, 548, 10, 4), (640, 470, 10, 4), (700, 470, 9, 4),
    ):
        c.fill_ellipse(cx, cy, rx, ry, HERB)
    # Steam rising off the hot egg, three soft translucent wisps.
    for base_x in (468, 512, 556):
        for y in range(200, 330):
            wobble = int(10 * ((y / 28.0) % 2 - 1))
            c._span(y, base_x + wobble - 7, base_x + wobble + 7, STEAM)
    # Caption banner along the bottom of the picture.
    c.rounded_rect(232, 888, 792, 962, 18, BANNER)
    scale = 4
    text_w = len(CAPTION) * 6 * scale - scale
    c.draw_text(CAPTION, 512 - text_w // 2, 911, scale, BANNER_TEXT)
    return c


def png_bytes(canvas: Canvas) -> bytes:
    """Encode the canvas as a 1024x1024 RGBA PNG (stdlib only)."""
    raw = b"".join(b"\x00" + bytes(row) for row in canvas.rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )


def validate(data: bytes) -> bytes:
    """Gate the PNG the same way the house scorer does."""
    if len(data) > MAX_BYTES:
        raise SystemExit(f"entry.png is {len(data)} bytes, over the {MAX_BYTES} cap")
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise SystemExit("entry.png is not a PNG file")
    width, height = struct.unpack(">II", data[16:24])
    if (width, height) != (SIZE, SIZE):
        raise SystemExit(f"entry.png is {width}x{height}, must be {SIZE}x{SIZE}")
    return data


def emit(data: bytes) -> None:
    """Write the validated picture to the scorer's path."""
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "wb") as handle:
        handle.write(data)


def confirm(data: bytes) -> None:
    """Re-read the file from disk and confirm it byte for byte."""
    with open(OUTPUT_PATH, "rb") as handle:
        on_disk = handle.read()
    if on_disk != data:
        raise SystemExit("output on disk does not match the entry")


def main() -> int:
    data = validate(png_bytes(build()))
    emit(data)
    confirm(data)
    print(f"wrote and confirmed {len(data)} bytes to {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
