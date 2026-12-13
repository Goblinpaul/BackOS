"""WindowsOS, Fase 1c passo 5: drawing on a capture before it is pasted.

The bar under a selection picks a tool (rectangle, ellipse, line, arrow, pen, pixelate, text), one
of ten colours and one of three widths. What is drawn is kept as shapes in the frozen display's view
points, not in the selection, so the selection can still be moved or resized under it. One routine
draws the shapes on the frozen screen and into the PNG that goes to the clipboard after every
finished shape, so what is pasted is what was seen.

The geometry at the top is pure and tested off the Mac; the drawing below it needs AppKit.
"""

import math

from core.i18n import N_, tr

TOOLS = ("rect", "ellipse", "line", "arrow", "pen", "pixelate", "text", "dropper")
# sRGB, so a mark is the same colour in the PNG whatever display it was drawn on. Red first: the
# usual colour of a mark on a screenshot.
PALETTE = ((0xFF, 0x3B, 0x30), (0xFF, 0x95, 0x00), (0xFF, 0xCC, 0x00), (0x34, 0xC7, 0x59),
           (0x32, 0xAD, 0xE6), (0x00, 0x7A, 0xFF), (0xAF, 0x52, 0xDE), (0xFF, 0x2D, 0x55),
           (0x00, 0x00, 0x00), (0xFF, 0xFF, 0xFF))
PALETTE_NAMES = (N_("Red"), N_("Orange"), N_("Yellow"), N_("Green"), N_("Cyan"), N_("Blue"),
                 N_("Purple"), N_("Pink"), N_("Black"), N_("White"))
WIDTH_NAMES = (N_("Thin"), N_("Medium"), N_("Thick"))
# Per width: the stroke, the text size and the pixelate block, all in view points.
STROKES = (2.0, 4.0, 8.0)
TEXT_SIZES = (16.0, 24.0, 36.0)
PIXEL_BLOCKS = (6.0, 10.0, 16.0)
DEFAULT_COLOUR, DEFAULT_WIDTH = 0, 1
# A shape smaller than this either way (or a line shorter) was a click, not a drawing.
MIN_SHAPE = 3.0
# The pen keeps a point only this far from the last one; the arrow's wings open this much.
PEN_STEP = 1.0
ARROW_ANGLE = math.radians(28.0)
# The text field's inset: where its text starts inside it.
TEXT_INSET = (2.0, 2.0)
# Measured for the height of a typed line (a cap and a descender); never shown.
LINE_SAMPLE = "Hg"


def inside(selection, point):
    """`point` strictly inside the selection, not on its sides."""
    x, y, width, height = selection
    return x < point[0] < x + width and y < point[1] < y + height


def press_action(tool, part, within):
    """What a press on the frozen screen does, from the tool picked (None for none), the part of the
    selection it lands on (`hit_test`: a side, "inside" or None) and whether it is strictly inside:
    "draw" anywhere inside with a tool picked; "resize" on a side from outside (from inside too when
    no tool is picked); "move" inside without a tool; "new" outside without a tool; "ignore" outside
    with a tool, so a stray click does not throw a drawing away."""
    if part is None:
        return "ignore" if tool else "new"
    if tool and within:
        return "draw"
    if part == "inside":
        return "move"
    return "resize"


def clamp(point, selection):
    """`point` kept on the selection."""
    x, y, width, height = selection
    return min(max(point[0], x), x + width), min(max(point[1], y), y + height)


def constrain(start, end, kind):
    """Shift held: a rectangle, ellipse or pixelated area becomes a square or circle, a line or arrow
    snaps to the nearest 45 degrees. Returns the end point to use; other shapes keep theirs."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    if kind in ("rect", "ellipse", "pixelate"):
        side = max(abs(dx), abs(dy))
        return start[0] + math.copysign(side, dx or 1.0), start[1] + math.copysign(side, dy or 1.0)
    if kind in ("line", "arrow"):
        length = math.hypot(dx, dy)
        step = math.pi / 4
        angle = round(math.atan2(dy, dx) / step) * step
        return start[0] + length * math.cos(angle), start[1] + length * math.sin(angle)
    return end


def new_shape(kind, point, colour=DEFAULT_COLOUR, width=DEFAULT_WIDTH):
    """A shape as it starts at a press: two points (start, end) for the dragged ones, one for the
    pen (it grows) and for text (where it begins)."""
    points = [tuple(point)] if kind in ("pen", "text") else [tuple(point), tuple(point)]
    return {"kind": kind, "points": points, "colour": colour, "width": width, "text": ""}


def drag_shape(shape, point, shift=False):
    """The pointer moved to `point` while drawing `shape`."""
    points = shape["points"]
    if shape["kind"] == "pen":
        last = points[-1]
        if math.hypot(point[0] - last[0], point[1] - last[1]) >= PEN_STEP:
            points.append(tuple(point))
    elif shape["kind"] != "text":
        points[-1] = tuple(constrain(points[0], point, shape["kind"]) if shift else point)
    return shape


def shape_rect(shape):
    """The rectangle a dragged shape spans, (x, y, width, height) with a positive size."""
    (x1, y1), (x2, y2) = shape["points"][0], shape["points"][-1]
    return min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)


def shape_valid(shape):
    """A finished shape worth keeping: text with something typed, any pen stroke (a click is a dot),
    a line or arrow at least MIN_SHAPE long, a box at least MIN_SHAPE either way."""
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
    """(shaft end, (tip, wing, wing)) for an arrow from `start` to `end`: the head grows with the
    stroke but never past half the arrow, and the shaft stops at the head's base so a thick stroke
    does not show past the tip. None for an arrow of no length."""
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
    """How many blocks a pixelated area of `width` x `height` pixels has each way, at least one."""
    block = max(block, 1.0)
    return max(1, math.ceil(width / block)), max(1, math.ceil(height / block))


def srgb(colour):
    """A palette index as (red, green, blue) from 0 to 1."""
    red, green, blue = PALETTE[colour % len(PALETTE)]
    return red / 255.0, green / 255.0, blue / 255.0


def frame_pixel(point, view_size, image_size):
    """The pixel (column, row from the top) of the frozen frame under `point`: view points with the
    origin at the bottom left (AppKit) on a view of `view_size`, an image of `image_size` pixels
    (a Retina frame has twice the pixels of the points). Clamped to the image; None for an empty one."""
    view_w, view_h = view_size
    image_w, image_h = image_size
    if view_w <= 0 or view_h <= 0 or image_w < 1 or image_h < 1:
        return None
    column = int(math.floor(point[0] * image_w / view_w))
    row = int(math.floor((view_h - point[1]) * image_h / view_h))
    return min(max(column, 0), image_w - 1), min(max(row, 0), image_h - 1)


def rgb_at(data, stride, column, row):
    """(red, green, blue) 0 to 255 of a pixel in BGRA bytes with premultiplied alpha, `stride` bytes
    to a row (what a CGImage made by _bitmap holds)."""
    offset = row * stride + column * 4
    blue, green, red, alpha = data[offset:offset + 4]
    if 0 < alpha < 255:  # a colour is read without its alpha
        red, green, blue = (min(255, round(c * 255 / alpha)) for c in (red, green, blue))
    return red, green, blue


def hex_colour(rgb):
    """`#RRGGBB`, what the eyedropper copies."""
    return "#%02X%02X%02X" % tuple(rgb)


def field_frame(point, selection, line_height, inset=TEXT_INSET):
    """The text field (x, y, w, h): one line tall plus the inset, its middle on `point`, as wide as
    the selection leaves to the right."""
    height = math.ceil(line_height) + inset[1] * 2
    right = selection[0] + selection[2]
    return point[0], point[1] - height / 2, max(right - point[0], 60.0), height


def text_origin(field, line_height, inset=TEXT_INSET):
    """Where a typed line is drawn (its bottom left), from the field (x, y, w, h) it was typed in.
    The field lays its line out from its top, so the drawing does too: drawn from the bottom inset,
    the text came out 2 points under where it was typed (measured 16/11)."""
    x, y, _width, height = field
    return x + inset[0], y + height - math.ceil(line_height)


try:
    import AppKit
    import objc
    import Quartz
except ImportError:  # the geometry above is tested off the Mac
    AppKit = None


if AppKit is not None:

    def colour(index):
        return AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(*srgb(index), 1.0)

    def text_attributes(width, colour_index):
        return {AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_weight_(TEXT_SIZES[width], 0.3),
                AppKit.NSForegroundColorAttributeName: colour(colour_index)}

    def _rgb_space(cg_image):
        """The image's own colour space when it is RGB (a display's profile), so drawing it back
        changes no pixel; sRGB otherwise."""
        space = Quartz.CGImageGetColorSpace(cg_image)
        if space is not None and Quartz.CGColorSpaceGetModel(space) == Quartz.kCGColorSpaceModelRGB:
            return space
        return Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)

    def _bitmap(width, height, space):
        return Quartz.CGBitmapContextCreate(
            None, width, height, 8, 0, space,
            Quartz.kCGImageAlphaPremultipliedFirst | Quartz.kCGBitmapByteOrder32Little)

    def pixelated(cg_image, crop, block):
        """The area `crop` (x, y, width, height in pixels, top left origin) of the frozen frame
        averaged down to one pixel per `block` pixels: drawn back up without smoothing, it is the
        blocks. None when the area is empty."""
        piece = Quartz.CGImageCreateWithImageInRect(cg_image, Quartz.CGRectMake(*crop))
        if piece is None:
            return None
        columns, rows = pixel_grid(crop[2], crop[3], block)
        context = _bitmap(columns, rows, _rgb_space(cg_image))
        if context is None:
            return None
        Quartz.CGContextSetInterpolationQuality(context, Quartz.kCGInterpolationHigh)
        Quartz.CGContextDrawImage(context, Quartz.CGRectMake(0, 0, columns, rows), piece)
        return Quartz.CGBitmapContextCreateImage(context)

    def pick_colour(cg_image, point, view_size):
        """`#RRGGBB` (sRGB) of the pixel of the frozen frame under `point` (view points); None when
        there is no such pixel. One pixel is drawn into a 1 x 1 sRGB bitmap, so only it is converted."""
        size = (Quartz.CGImageGetWidth(cg_image), Quartz.CGImageGetHeight(cg_image))
        pixel = frame_pixel(point, view_size, size)
        if pixel is None:
            return None
        piece = Quartz.CGImageCreateWithImageInRect(cg_image, Quartz.CGRectMake(pixel[0], pixel[1], 1, 1))
        context = _bitmap(1, 1, Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB))
        if piece is None or context is None:
            return None
        Quartz.CGContextDrawImage(context, Quartz.CGRectMake(0, 0, 1, 1), piece)
        image = Quartz.CGBitmapContextCreateImage(context)
        data = bytes(Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(image)))
        return hex_colour(rgb_at(data, Quartz.CGImageGetBytesPerRow(image), 0, 0))

    def _stroke(path, width):
        path.setLineWidth_(width)
        path.setLineCapStyle_(AppKit.NSLineCapStyleRound)
        path.setLineJoinStyle_(AppKit.NSLineJoinStyleRound)
        path.stroke()

    def draw_shapes(shapes):
        """Every shape, in the order drawn, into the current graphics context, in view points."""
        for shape in shapes:
            kind, points, width = shape["kind"], shape["points"], shape["width"]
            stroke = STROKES[width]
            if kind == "pixelate":
                x, y, w, h = shape_rect(shape)
                small = shape.get("small")
                if small is None:  # still being dragged: just its outline
                    outline = AppKit.NSBezierPath.bezierPathWithRect_(((x, y), (w, h)))
                    outline.setLineWidth_(1.0)
                    outline.setLineDash_count_phase_([4.0, 3.0], 2, 0.0)
                    AppKit.NSColor.whiteColor().set()
                    outline.stroke()
                    continue
                context = AppKit.NSGraphicsContext.currentContext().CGContext()
                Quartz.CGContextSaveGState(context)
                Quartz.CGContextSetInterpolationQuality(context, Quartz.kCGInterpolationNone)
                Quartz.CGContextDrawImage(context, Quartz.CGRectMake(x, y, w, h), small)
                Quartz.CGContextRestoreGState(context)
                continue
            if kind == "text":
                AppKit.NSString.stringWithString_(shape["text"]).drawAtPoint_withAttributes_(
                    points[0], text_attributes(width, shape["colour"]))
                continue
            colour(shape["colour"]).set()
            if kind in ("rect", "ellipse"):
                x, y, w, h = shape_rect(shape)
                make = (AppKit.NSBezierPath.bezierPathWithRect_ if kind == "rect"
                        else AppKit.NSBezierPath.bezierPathWithOvalInRect_)
                _stroke(make(((x, y), (w, h))), stroke)
            elif kind == "line":
                path = AppKit.NSBezierPath.bezierPath()
                path.moveToPoint_(points[0])
                path.lineToPoint_(points[-1])
                _stroke(path, stroke)
            elif kind == "arrow":
                head = arrow_head(points[0], points[-1], stroke)
                if head is None:
                    continue
                shaft_end, (tip, left, right) = head
                path = AppKit.NSBezierPath.bezierPath()
                path.moveToPoint_(points[0])
                path.lineToPoint_(shaft_end)
                _stroke(path, stroke)
                triangle = AppKit.NSBezierPath.bezierPath()
                triangle.moveToPoint_(tip)
                triangle.lineToPoint_(left)
                triangle.lineToPoint_(right)
                triangle.closePath()
                triangle.setLineJoinStyle_(AppKit.NSLineJoinStyleRound)
                triangle.setLineWidth_(min(stroke, 2.0))
                triangle.fill()
                triangle.stroke()
            elif kind == "pen":
                path = AppKit.NSBezierPath.bezierPath()
                path.moveToPoint_(points[0])
                for point in points[1:] or points:  # one point: a dot
                    path.lineToPoint_(point)
                _stroke(path, stroke)

    def compose(cg_image, crop, selection, shapes):
        """The selection with what was drawn on it, as a CGImage the size of `crop` (pixels of the
        frozen frame, top left origin) and in the frame's own colour space, so the pixels nothing
        was drawn on stay as they were. `selection` is the same area in view points."""
        piece = Quartz.CGImageCreateWithImageInRect(cg_image, Quartz.CGRectMake(*crop))
        if piece is None:
            return None
        width, height = crop[2], crop[3]
        context = _bitmap(width, height, _rgb_space(cg_image))
        if context is None:
            return None
        Quartz.CGContextDrawImage(context, Quartz.CGRectMake(0, 0, width, height), piece)
        if shapes:
            graphics = AppKit.NSGraphicsContext.graphicsContextWithCGContext_flipped_(context, False)
            AppKit.NSGraphicsContext.saveGraphicsState()
            try:
                AppKit.NSGraphicsContext.setCurrentContext_(graphics)
                x, y, w, h = selection
                Quartz.CGContextScaleCTM(context, width / w, height / h)
                Quartz.CGContextTranslateCTM(context, -x, -y)
                Quartz.CGContextClipToRect(context, Quartz.CGRectMake(x, y, w, h))
                draw_shapes(shapes)
            finally:
                AppKit.NSGraphicsContext.restoreGraphicsState()
        return Quartz.CGBitmapContextCreateImage(context)

    # -- pinned captures ---------------------------------------------------------------------

    class PinPanel(AppKit.NSPanel):
        """A capture left floating over everything: dragged by itself, closed by a double click or
        Esc."""

        def canBecomeKeyWindow(self):
            return True

        def cancelOperation_(self, _sender):
            self.close()

        def keyDown_(self, event):
            if event.keyCode() == 53:
                self.close()
            else:
                objc.super(PinPanel, self).keyDown_(event)

    class PinView(AppKit.NSImageView):
        def acceptsFirstMouse_(self, _event):
            return True

        def mouseDown_(self, event):
            if event.clickCount() == 2:
                self.window().close()
                return
            self.window().makeKeyWindow()
            self.window().performWindowDragWithEvent_(event)

    def pin(png, frame):
        """A floating window with the capture at its own place on the screen (`frame` in screen
        points). The caller keeps it."""
        data = AppKit.NSData.dataWithBytes_length_(png, len(png))
        image = AppKit.NSImage.alloc().initWithData_(data)
        if image is None:
            return None
        (x, y), (width, height) = frame
        image.setSize_((width, height))
        panel = PinPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            frame, AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel,
            AppKit.NSBackingStoreBuffered, False)
        panel.setReleasedWhenClosed_(False)
        panel.setLevel_(AppKit.NSFloatingWindowLevel)
        panel.setHasShadow_(True)
        panel.setHidesOnDeactivate_(False)
        panel.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
                                     | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary)
        view = PinView.alloc().initWithFrame_(((0, 0), (width, height)))
        view.setImage_(image)
        view.setImageScaling_(AppKit.NSImageScaleAxesIndependently)
        view.setToolTip_(tr("Pinned capture: drag to move, double-click or Esc to close"))
        view.setWantsLayer_(True)
        view.layer().setBorderWidth_(1.0)
        view.layer().setBorderColor_(AppKit.NSColor.colorWithCalibratedWhite_alpha_(0.5, 0.8).CGColor())
        panel.setContentView_(view)
        panel.orderFrontRegardless()
        return panel

    # -- the text being typed ----------------------------------------------------------------

    def line_height(width):
        """The height of a typed line at stroke `width`."""
        attributes = text_attributes(width, 0)
        return AppKit.NSString.stringWithString_(LINE_SAMPLE).sizeWithAttributes_(attributes).height

    def text_field(point, selection, width, colour_index, delegate):
        """A borderless field to type one line in (see field_frame)."""
        attributes = text_attributes(width, colour_index)
        x, y, w, h = field_frame(point, selection, line_height(width))
        field = AppKit.NSTextField.alloc().initWithFrame_(((x, y), (w, h)))
        field.setBezeled_(False)
        field.setBordered_(False)
        field.setDrawsBackground_(False)
        field.setEditable_(True)
        field.setSelectable_(True)
        field.setFocusRingType_(AppKit.NSFocusRingTypeNone)
        field.setFont_(attributes[AppKit.NSFontAttributeName])
        field.setTextColor_(attributes[AppKit.NSForegroundColorAttributeName])
        field.cell().setScrollable_(True)
        field.cell().setWraps_(False)
        field.setDelegate_(delegate)
        return field
