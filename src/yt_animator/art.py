"""Simple original illustrations, drawn in code, for scenes with an ``art`` block."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

WIDTH, HEIGHT = 1920, 1080
FPS = 12
LOOP_FRAMES = 24  # A two-second loop that ends where it starts.
_SS = 2  # Supersampling factor for smooth edges.

BACKGROUNDS = ("garden",)
# Hand positions (front, back) for a character facing right, relative to its feet.
POSES = {
    "rest": ((82, -88), (-82, -88)),
    "reach": ((140, -165), (-82, -88)),
    "hold": ((112, -125), (40, -110)),
    "pour": ((130, -175), (60, -140)),
    "count": ((112, -215), (50, -120)),
    "wave": ((128, -275), (-82, -88)),
    "cheer": ((122, -290), (-122, -290)),
}
OUTLINE = "#3b2a20"


class _Pen:
    """Draws shapes in local coordinates with a position, scale, flip and rotation."""

    def __init__(self, draw: Any, x: float, y: float, scale: float = 1, flip: bool = False, angle: float = 0):
        self.draw, self.x, self.y, self.scale, self.flip = draw, x, y, scale, flip
        self.cos, self.sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def at(self, px: float, py: float) -> tuple[float, float]:
        rx, ry = px * self.cos - py * self.sin, px * self.sin + py * self.cos
        if self.flip:
            rx = -rx
        return (self.x + rx * self.scale) * _SS, (self.y + ry * self.scale) * _SS

    def poly(self, points: list[tuple[float, float]], fill: str) -> None:
        self.draw.polygon([self.at(*point) for point in points], fill=fill)

    def oval(self, cx: float, cy: float, rx: float, ry: float, fill: str, tilt: float = 0) -> None:
        c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        points = []
        for step in range(48):
            a = math.tau * step / 48
            ox, oy = rx * math.cos(a), ry * math.sin(a)
            points.append((cx + ox * c - oy * s, cy + ox * s + oy * c))
        self.poly(points, fill)

    def line(self, points: list[tuple[float, float]], width: float, fill: str) -> None:
        placed = [self.at(*point) for point in points]
        size = width * self.scale * _SS
        self.draw.line(placed, fill=fill, width=max(1, round(size)), joint="curve")
        for px, py in (placed[0], placed[-1]):
            self.draw.ellipse((px - size / 2, py - size / 2, px + size / 2, py + size / 2), fill=fill)

    def smile(self, cx: float, cy: float, rx: float, ry: float, width: float = 5) -> None:
        self.line(
            [(cx + rx * math.cos(a), cy + ry * math.sin(a))
             for a in (math.radians(d) for d in range(20, 161, 10))],
            width, OUTLINE,
        )


def _eyes(pen: _Pen, y: float, gap: float, t: float) -> None:
    for x in (8 - gap, 8 + gap):
        if 0.88 <= t < 0.96:
            pen.line([(x - 9, y), (x + 9, y)], 5, OUTLINE)
        else:
            pen.oval(x, y, 11, 14, OUTLINE)
            pen.oval(x + 4, y - 5, 4, 5, "#ffffff")


def _hands(pose: str, t: float) -> tuple[tuple[float, float], tuple[float, float]]:
    (fx, fy), (bx, by) = POSES[pose]
    swing = math.sin(math.tau * t * 2)
    if pose == "wave":
        fx += 16 * swing
    elif pose == "cheer":
        fy, by = fy + 10 * swing, by + 10 * swing
    elif pose == "count":
        fy += 8 * swing
    return (fx, fy), (bx, by)


def _squirrel(pen: _Pen, item: dict[str, Any], t: float) -> None:
    fur, light, dark = "#d9783a", "#fbe3c4", "#b85c26"
    sway = 6 * math.sin(math.tau * t)
    tail = [(-45, -40, 34), (-88, -62, 44), (-122, -112, 52), (-132, -172, 56),
            (-118 + sway / 2, -228, 52), (-92 + sway, -262, 40)]
    for (x1, y1, r1), (x2, y2, r2) in zip(tail, tail[1:]):
        for step in range(9):
            k = step / 8
            pen.oval(x1 + (x2 - x1) * k, y1 + (y2 - y1) * k, r1 + (r2 - r1) * k, r1 + (r2 - r1) * k, dark)
    for x, y, r in tail[1:]:
        pen.oval(x + 6, y, r * 0.5, r * 0.55, "#e8935a")
    front, back = _hands(item["pose"], t)
    pen.line([(-48, -158), back], 26, dark)
    for x in (-32, 36):
        pen.oval(x, -10, 34, 15, dark)
    pen.oval(0, -100, 70, 92, fur)
    pen.oval(8, -92, 44, 68, light)
    for x, tilt in ((-42, -18), (48, 18)):
        pen.oval(x, -318, 19, 36, fur, tilt)
        pen.oval(x, -314, 9, 22, light, tilt)
    pen.oval(0, -242, 80, 72, fur)
    pen.oval(10, -218, 50, 36, light)
    for x in (-42, 60):
        pen.oval(x, -220, 13, 9, "#f4a08a")
    _eyes(pen, -252, 30, t)
    pen.oval(10, -230, 10, 7, OUTLINE)
    pen.poly([(3, -207), (17, -207), (16, -193), (4, -193)], "#ffffff")
    pen.smile(10, -222, 22, 16)
    pen.line([(48, -158), front], 26, dark)
    pen.oval(*front, 17, 17, fur)
    pen.oval(*back, 16, 16, fur)


def _turtle(pen: _Pen, item: dict[str, Any], t: float) -> None:
    skin, dark, shell, rim, belly = "#7cc36a", "#5da651", "#3f7f5f", "#2f634a", "#f6e2a0"
    pen.oval(-18, -112, 104, 108, rim)
    pen.oval(-18, -112, 92, 96, shell)
    for x, y in ((-86, -112), (-66, -164), (-66, -60)):
        pen.oval(x, y, 15, 17, "#63a583")
    front, back = _hands(item["pose"], t)
    pen.line([(-46, -158), back], 30, dark)
    for x in (-34, 38):
        pen.oval(x, -14, 36, 20, dark)
    pen.oval(4, -104, 66, 86, belly)
    for y in (-136, -104, -72):
        half = 50 if y == -104 else 44
        pen.line([(4 - half, y), (4 + half, y)], 4, "#dfc277")
    pen.oval(0, -190, 34, 30, skin)
    pen.oval(0, -252, 76, 66, skin)
    for x in (-42, 60):
        pen.oval(x, -234, 13, 9, "#f2a48f")
    _eyes(pen, -266, 30, t)
    pen.smile(9, -242, 28, 20)
    pen.line([(48, -158), front], 30, dark)
    pen.oval(*front, 19, 19, skin)
    pen.oval(*back, 18, 18, skin)


def _can(pen: _Pen, item: dict[str, Any], t: float) -> None:
    pen.line([(-44, -20), (-86, -34), (-84, -78), (-40, -84)], 11, "#d99a10")
    pen.line([(36, -28), (98, -92)], 17, "#e6a817")
    pen.poly([(84, -106), (112, -78), (122, -92), (98, -118)], "#d99a10")
    pen.poly([(-48, 0), (48, 0), (42, -92), (-42, -92)], "#ffc933")
    pen.oval(0, 0, 48, 10, "#ffc933")
    pen.oval(0, -92, 42, 11, "#d99a10")
    pen.poly([(-34, -12), (-22, -10), (-20, -78), (-30, -78)], "#ffe08a")


def _mound(pen: _Pen, item: dict[str, Any], t: float) -> None:
    pen.oval(0, 0, 135, 42, "#6b4327")
    pen.oval(0, -8, 118, 32, "#8a5a36")
    for x, y in ((-62, -6), (-20, 8), (40, 4), (74, -8)):
        pen.oval(x, y, 9, 5, "#6b4327")
    if item.get("seed"):
        pen.oval(0, -30, 13, 19, "#33302e", 20)
        pen.line([(-3, -42), (3, -20)], 4, "#f4efe6")


def _sprout(pen: _Pen, item: dict[str, Any], t: float) -> None:
    sway = 5 * math.sin(math.tau * t)
    top = (sway, -105)
    pen.line([(0, -14), (sway / 3, -60), top], 13, "#4fa045")
    pen.oval(top[0] - 38, top[1] - 14, 42, 20, "#6cc25c", 24)
    pen.oval(top[0] + 38, top[1] - 14, 42, 20, "#7ed36c", -24)


def _heart(pen: _Pen, item: dict[str, Any], t: float) -> None:
    size = 1 + 0.08 * math.sin(math.tau * t * 2)
    points = []
    for step in range(60):
        a = math.tau * step / 60
        points.append((
            size * 3 * 16 * math.sin(a) ** 3,
            -size * 3 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)),
        ))
    pen.poly(points, "#f0647c")


def _numbers(pen: _Pen, item: dict[str, Any], t: float) -> None:
    from yt_animator.pipeline import _font

    colors = ("#f0647c", "#f59e2e", "#3fae5a", "#2f8fd8", "#8b63d0")
    for index, color in enumerate(colors):
        cx = (index - 2) * 125
        pen.oval(cx, 0, 52, 52, "#ffffff")
        pen.oval(cx, 0, 45, 45, color)
        pen.draw.text(
            pen.at(cx, 0), str(index + 1), font=_font(round(60 * pen.scale * _SS)),
            fill="#ffffff", anchor="mm",
        )


_ITEMS: dict[str, Callable[[_Pen, dict[str, Any], float], None]] = {
    "squirrel": _squirrel, "turtle": _turtle, "watering_can": _can, "soil": _mound,
    "sprout": _sprout, "heart": _heart, "numbers": _numbers,
}
CHARACTERS = ("squirrel", "turtle")


def validate_art(art: Any, scene_number: int) -> None:
    """Raise ValueError with a readable message if an ``art`` block cannot be drawn."""
    where = f"Scene {scene_number} art"
    if not isinstance(art, dict) or not isinstance(art.get("items"), list):
        raise ValueError(f"{where} must be an object with an items array.")
    if art.get("background", "garden") not in BACKGROUNDS:
        raise ValueError(f"{where} background must be one of: {', '.join(BACKGROUNDS)}.")
    for item in art["items"]:
        if not isinstance(item, dict) or item.get("type") not in _ITEMS:
            raise ValueError(f"{where} item type must be one of: {', '.join(_ITEMS)}.")
        for key in ("x", "y", "scale"):
            value = item.get(key, 1)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{where} {item['type']} {key} must be a number.")
        if item.get("scale", 1) <= 0:
            raise ValueError(f"{where} {item['type']} scale must be above zero.")
        if item.get("pose", "rest") not in POSES:
            raise ValueError(f"{where} pose must be one of: {', '.join(POSES)}.")
        if item.get("holding") not in (None, "watering_can"):
            raise ValueError(f"{where} holding must be watering_can.")


def _garden(draw: Any) -> None:
    pen = _Pen(draw, 0, 0)
    for y in range(HEIGHT * _SS):
        k = min(1.0, y / (700 * _SS))
        draw.line((0, y, WIDTH * _SS, y), fill=(round(135 + 85 * k), round(206 + 34 * k), round(245 + 5 * k)))
    pen.oval(1700, 170, 118, 118, "#ffe9a3")
    pen.oval(1700, 170, 88, 88, "#ffd54a")
    for cx, cy, size in ((250, 300, 1.0), (1330, 270, 0.8)):
        for ox, oy, r in ((-70, 10, 42), (-20, -16, 56), (42, -6, 48), (88, 14, 34)):
            pen.oval(cx + ox * size, cy + oy * size, r * size * 1.2, r * size, "#ffffff")
    pen.oval(380, 860, 780, 300, "#a9dc8b")
    pen.oval(1540, 880, 840, 320, "#98d27c")
    pen.poly([(0, 690), (WIDTH, 690), (WIDTH, HEIGHT), (0, HEIGHT)], "#7cc466")
    pen.oval(960, 700, 1150, 46, "#7cc466")
    for x in range(30, WIDTH, 110):
        pen.poly([(x, 640), (x + 24, 612), (x + 48, 640), (x + 48, 735), (x, 735)], "#fff6e6")
    pen.poly([(0, 662), (WIDTH, 662), (WIDTH, 680), (0, 680)], "#f1e2c8")
    for index, (x, y) in enumerate(((90, 790), (300, 835), (1640, 835), (1830, 785), (180, 850), (1760, 850))):
        color = ("#f0647c", "#ffffff", "#b98af0")[index % 3]
        pen.line([(x, y), (x, y + 34)], 6, "#4b9a3f")
        for petal in range(5):
            a = math.tau * petal / 5
            pen.oval(x + 12 * math.cos(a), y + 12 * math.sin(a), 9, 9, color)
        pen.oval(x, y, 7, 7, "#ffcf3f")


def _wrap(draw: Any, text: str, font: Any, limit: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=font) > limit:
            lines.append(current)
            current = word
        else:
            current = candidate
    return lines + [current] if current else lines


def _text(draw: Any, scene: dict[str, Any]) -> None:
    from yt_animator.pipeline import _font

    title = scene["on_screen"].strip()
    size = 92
    while size > 48 and draw.textlength(title, font=_font(size * _SS)) > 1480 * _SS:
        size -= 4
    draw.text((960 * _SS, 105 * _SS), title, font=_font(size * _SS), anchor="mm",
              fill="#23405e", stroke_width=7 * _SS, stroke_fill="#ffffff")

    draw.rounded_rectangle((90 * _SS, 880 * _SS, 1830 * _SS, 1055 * _SS), radius=36 * _SS, fill="#fffdf5")
    for size in (36, 32, 28, 24):
        font = _font(size * _SS)
        lines = _wrap(draw, scene["narration"].strip(), font, 1640 * _SS)
        if len(lines) <= 2:
            break
    top = 922 if len(lines) == 1 else 910
    for index, line in enumerate(lines[:3]):
        draw.text((960 * _SS, (top + index * (size + 8)) * _SS), line, font=font, fill="#2d3748", anchor="mm")
    prompt = f"TRY IT: {scene['interaction'].strip()}"
    size = 34
    while size > 20 and draw.textlength(prompt, font=_font(size * _SS)) > 1640 * _SS:
        size -= 2
    draw.text((960 * _SS, 1018 * _SS), prompt, font=_font(size * _SS), fill="#b4470e", anchor="mm")


def _draw_item(draw: Any, item: dict[str, Any], index: int, t: float) -> None:
    item = {"pose": "rest", **item}
    x, y = item.get("x", 960), item.get("y", 830)
    scale, flip = item.get("scale", 1), item.get("facing", "right") == "left"
    kind = item["type"]
    if kind in CHARACTERS:
        _Pen(draw, x, y).oval(0, 2, 105 * scale, 16 * scale, "#69af55")
        y -= abs(math.sin(math.tau * t + index)) * (14 if item["pose"] == "cheer" else 5)
    if item.get("holding"):
        front, _ = _hands(item["pose"], t)
        body = _Pen(draw, x, y, scale, flip)
        hx, hy = body.at(*front)
        pouring = item["pose"] == "pour"
        angle = 38 if pouring else 0
        can = _Pen(draw, hx / _SS, hy / _SS, scale, flip, angle)
        # Shift the can so that its handle, not its base, sits in the hand.
        ox, oy = can.at(80, 52)
        can = _Pen(draw, ox / _SS, oy / _SS, scale, flip, angle)
        _can(can, item, t)
        if pouring:
            sx, sy = (value / _SS for value in can.at(112, -98))
            ground = item.get("y", 830) - 20
            for drop in range(10):
                k = (drop / 10 + t * 2) % 1
                side = -1 if flip else 1
                dx = side * (k * 34 + (drop % 3 - 1) * 12)
                _Pen(draw, sx + dx, sy + (ground - sy) * k * k).oval(0, 0, 6, 10, "#3aa3e3")
    _ITEMS[kind](_Pen(draw, x, y, scale, flip), item, t)


def draw_frames(scene: dict[str, Any], folder: Path, frames: int = LOOP_FRAMES) -> None:
    """Write one seamless loop of numbered PNG frames for an illustrated scene."""
    from PIL import Image, ImageDraw

    base = Image.new("RGB", (WIDTH * _SS, HEIGHT * _SS))
    canvas = ImageDraw.Draw(base)
    _garden(canvas)
    _text(canvas, scene)
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(frames):
        image = base.copy()
        draw = ImageDraw.Draw(image)
        for index, item in enumerate(scene["art"]["items"]):
            _draw_item(draw, item, index, number / frames)
        image.reduce(_SS).save(folder / f"frame-{number:03}.png", compress_level=1)
