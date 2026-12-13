"""WindowsOS 1.1: the drawing on a capture, as data, the same on the PC and the Mac.

The tools, the palette (the system's standard colours, as on the Mac), the three widths and an undo/redo history of
shapes. Points are in the editor's view coordinates with the origin at the top left (Qt); the
geometry (Shift constraints, arrow head, pixelate grid, what counts as a click) follows
mac_app/annotate_mac.py so a shape drawn on either machine comes out the same. No toolkit here:
the PC's Qt editor (win_app/screenshot_win.py) paints what this module holds.
"""

import copy
import math

from core.i18n import N_

TOOLS = ("rect", "ellipse", "line", "arrow", "pen", "pixelate", "text", "dropper")
TOOL_NAMES = {"rect": N_("Rectangle"), "ellipse": N_("Ellipse"), "line": N_("Line"), "arrow": N_("Arrow"),
              "pen": N_("Pen"), "pixelate": N_("Pixelate"), "text": N_("Text"), "dropper": N_("Eyedropper")}
# The system's standard colours, the same ten swatches as mac_app/annotate_mac.py (red first: the
# usual colour of a mark on a screenshot). Fixed sRGB, so a mark is the same colour in the PNG
# whatever display or theme it was drawn on; no brand accent here (direction t73u, 22/11). A UI
# may show the swatch with its own system colour by PALETTE_KEYS, the PNG keeps these values.
PALETTE = ((0xFF, 0x3B, 0x30), (0xFF, 0x95, 0x00), (0xFF, 0xCC, 0x00), (0x34, 0xC7, 0x59),
           (0x32, 0xAD, 0xE6), (0x00, 0x7A, 0xFF), (0xAF, 0x52, 0xDE), (0xFF, 0x2D, 0x55),
           (0x00, 0x00, 0x00), (0xFF, 0xFF, 0xFF))
PALETTE_KEYS = ("red", "orange", "yellow", "green", "cyan", "blue", "purple", "pink", "black", "white")
PALETTE_NAMES = (N_("Red"), N_("Orange"), N_("Yellow"), N_("Green"), N_("Cyan"), N_("Blue"),
                 N_("Purple"), N_("Pink"), N_("Black"), N_("White"))
WIDTH_NAMES = (N_("Thin"), N_("Medium"), N_("Thick"))
STROKES = (2.0, 4.0, 8.0)
TEXT_SIZES = (16.0, 24.0, 36.0)
PIXEL_BLOCKS = (6.0, 10.0, 16.0)
DEFAULT_COLOUR, DEFAULT_WIDTH = 0, 1
MIN_SHAPE = 3.0
PEN_STEP = 1.0
ARROW_ANGLE = math.radians(28.0)
DRAGGED = ("rect", "ellipse", "line", "arrow", "pixelate")


def inside(selection, point):
    x, y, width, height = selection
    return x < point[0] < x + width and y < point[1] < y + height


def clamp(point, selection):
    x, y, width, height = selection
    return min(max(point[0], x), x + width), min(max(point[1], y), y + height)


def constrain(start, end, kind):
    """Shift: boxes become squares/circles, lines and arrows snap to 45 degrees."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    if kind in ("rect", "ellipse", "pixelate"):
        side = max(abs(dx), abs(dy))
        return start[0] + math.copysign(side, dx or 1.0), start[1] + math.copysign(side, dy or 1.0)
    if kind in ("line", "arrow"):
        length = math.hypot(dx, dy)
        step = math.pi / 4
        angle = round(math.atan2(dy, dx) / step) * step
        return start[0] + length * math.cos(angle), start[1] + length * math.sin(angle)
    return tuple(end)


def new_shape(kind, point, colour=DEFAULT_COLOUR, width=DEFAULT_WIDTH):
    if kind not in TOOLS or kind == "dropper":
        raise ValueError("not a drawing tool: %r" % (kind,))
    points = [tuple(point)] if kind in ("pen", "text") else [tuple(point), tuple(point)]
    return {"kind": kind, "points": points, "colour": int(colour) % len(PALETTE),
            "width": min(max(int(width), 0), len(STROKES) - 1), "text": ""}


def drag_shape(shape, point, shift=False):
    points = shape["points"]
    if shape["kind"] == "pen":
        last = points[-1]
        if math.hypot(point[0] - last[0], point[1] - last[1]) >= PEN_STEP:
            points.append(tuple(point))
    elif shape["kind"] != "text":
        points[-1] = tuple(constrain(points[0], point, shape["kind"]) if shift else point)
    return shape


def shape_rect(shape):
    (x1, y1), (x2, y2) = shape["points"][0], shape["points"][-1]
    return min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)


def shape_valid(shape):
    kind, points = shape["kind"], shape["points"]
    if kind == "text":
        return bool(shape.get("text", "").strip())
    if kind == "pen":
        return bool(points)
    if kind in ("line", "arrow"):
        (x1, y1), (x2, y2) = points[0], points[-1]
        return math.hypot(x2 - x1, y2 - y1) >= MIN_SHAPE
    _x, _y, width, height = shape_rect(shape)
    return width >= MIN_SHAPE and height >= MIN_SHAPE


def arrow_head(start, end, stroke):
    """(shaft end, (tip, wing, wing)); None for an arrow of no length."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length <= 0:
        return None
    size = min(max(10.0, stroke * 4.0), length * 0.5)
    angle = math.atan2(dy, dx)
    wings = tuple((end[0] - size * math.cos(angle + turn), end[1] - size * math.sin(angle + turn))
                  for turn in (ARROW_ANGLE, -ARROW_ANGLE))
    back = size * math.cos(ARROW_ANGLE)
    shaft_end = (end[0] - back * math.cos(angle), end[1] - back * math.sin(angle))
    return shaft_end, (tuple(end), wings[0], wings[1])


def pixel_grid(width, height, block):
    block = max(block, 1.0)
    return max(1, math.ceil(width / block)), max(1, math.ceil(height / block))


def hex_colour(rgb):
    return "#%02X%02X%02X" % tuple(rgb)


def view_to_pixel(point, view_size, image_size):
    """The pixel (column, row) under a view point (top-left origin) of a frame `image_size` pixels
    drawn on `view_size` (a 150 % display has 1.5 pixels a point). Clamped; None for an empty frame."""
    view_w, view_h = view_size
    image_w, image_h = image_size
    if view_w <= 0 or view_h <= 0 or image_w < 1 or image_h < 1:
        return None
    column = int(math.floor(point[0] * image_w / view_w))
    row = int(math.floor(point[1] * image_h / view_h))
    return min(max(column, 0), image_w - 1), min(max(row, 0), image_h - 1)


class Drawing:
    """The shapes on one capture, with undo and redo. A new shape forgets what was undone."""

    def __init__(self):
        self.shapes = []
        self._redo = []
        self.current = None
        self.tool = None
        self.colour = DEFAULT_COLOUR
        self.width = DEFAULT_WIDTH

    def begin(self, point):
        if self.tool in (None, "dropper"):
            return None
        self.current = new_shape(self.tool, point, self.colour, self.width)
        return self.current

    def drag(self, point, shift=False):
        if self.current is not None:
            drag_shape(self.current, point, shift)

    def finish(self, text=None):
        """Ends the shape being drawn: kept (and returned) when worth keeping, else dropped."""
        shape, self.current = self.current, None
        if shape is None:
            return None
        if text is not None:
            shape["text"] = str(text)
        if not shape_valid(shape):
            return None
        self.shapes.append(shape)
        self._redo.clear()
        return shape

    def cancel(self):
        self.current = None

    def can_undo(self):
        return bool(self.shapes)

    def can_redo(self):
        return bool(self._redo)

    def undo(self):
        if self.current is not None:
            self.current = None
            return True
        if not self.shapes:
            return False
        self._redo.append(self.shapes.pop())
        return True

    def redo(self):
        if not self._redo:
            return False
        self.shapes.append(self._redo.pop())
        return True

    def visible(self):
        """What to paint, in order: the kept shapes, then the one being drawn."""
        return list(self.shapes) + ([self.current] if self.current is not None else [])

    def translated(self, dx, dy):
        """The shapes moved by (dx, dy): into the cropped image's coordinates when saving."""
        moved = copy.deepcopy(self.shapes)
        for shape in moved:
            shape["points"] = [(x + dx, y + dy) for x, y in shape["points"]]
        return moved
