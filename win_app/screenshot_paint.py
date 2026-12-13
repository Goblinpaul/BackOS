"""WindowsOS 1.1: painting a capture's drawing with Qt, and cutting the finished image.

No widget here, only QPainter on images, so it is tested on synthetic QImages offscreen. The shapes
come from core/annotation.py (view points, origin at the top left); the frozen frame is in device
pixels, `ratio` pixels a point (1.5 on a 150 % display). The geometry is the Mac's
(mac_app/annotate_mac.py): round caps and joins, filled arrow head, the pixelated area averaged down
to one pixel a block and drawn back up without smoothing, text drawn from its top left.
"""

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPolygonF

from core.annotation import PALETTE, PIXEL_BLOCKS, STROKES, TEXT_SIZES, arrow_head, hex_colour, pixel_grid, \
    shape_rect, view_to_pixel

# The system's own text face (Windows 11: Segoe UI Variable), older Windows and offscreen fallbacks
# after it; nothing is downloaded and no brand face is asked for (direction t73u, 22/11).
TEXT_FAMILIES = ("Segoe UI Variable Text", "Segoe UI", "Arial")


def colour(index):
    return QColor(*PALETTE[int(index) % len(PALETTE)])


def text_font(width):
    font = QFont()
    font.setFamilies(list(TEXT_FAMILIES))
    font.setPixelSize(round(TEXT_SIZES[width]))
    font.setWeight(QFont.Weight.DemiBold)
    return font


def pixel_rect(rect, ratio, bounds):
    """A view rectangle (x, y, w, h in points) as whole device pixels inside `bounds` (w, h); None when
    nothing of it is left."""
    x, y, width, height = rect
    left, top = max(int(x * ratio), 0), max(int(y * ratio), 0)
    right = min(int(round((x + width) * ratio)), bounds[0])
    bottom = min(int(round((y + height) * ratio)), bounds[1])
    if right - left < 1 or bottom - top < 1:
        return None
    return left, top, right - left, bottom - top


def pixelated(frame, rect, width, ratio=1.0):
    """The part of `frame` under the view rectangle `rect`, averaged down to one pixel a block of
    PIXEL_BLOCKS[width] points. Drawn back over `rect` without smoothing it is the blocks."""
    crop = pixel_rect(rect, ratio, (frame.width(), frame.height()))
    if crop is None:
        return None
    columns, rows = pixel_grid(crop[2], crop[3], PIXEL_BLOCKS[width] * ratio)
    return frame.copy(QRect(*crop)).scaled(columns, rows, Qt.AspectRatioMode.IgnoreAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation)


def pick_colour(frame, point, view_size):
    """`#RRGGBB` of the frame's pixel under a view point; None for an empty frame."""
    pixel = view_to_pixel(point, view_size, (frame.width(), frame.height()))
    if pixel is None:
        return None
    found = frame.pixelColor(*pixel)
    return hex_colour((found.red(), found.green(), found.blue()))


def _pen(index, stroke):
    pen = QPen(colour(index), stroke)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def paint_shapes(painter, shapes, frame=None, ratio=1.0):
    """Every shape, in order, with `painter` in view points. `frame` (device pixels) feeds the pixelated
    areas; without it, or while one is still being dragged (`live`), only its dashed outline is drawn."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    for shape in shapes:
        kind, points, width = shape["kind"], shape["points"], shape["width"]
        stroke = STROKES[width]
        if kind == "pixelate":
            x, y, w, h = shape_rect(shape)
            small = None if frame is None or shape.get("live") else pixelated(frame, (x, y, w, h), width, ratio)
            if small is None:
                outline = QPen(QColor(255, 255, 255), 1.0, Qt.PenStyle.DashLine)
                painter.setPen(outline)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(QRectF(x, y, w, h))
                continue
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            painter.drawImage(QRectF(x, y, w, h), small)
            painter.restore()
            continue
        if kind == "text":
            font = text_font(width)
            painter.setFont(font)
            painter.setPen(colour(shape["colour"]))
            ascent = QFontMetricsF(font).ascent()
            painter.drawText(QPointF(points[0][0], points[0][1] + ascent), shape.get("text", ""))
            continue
        painter.setPen(_pen(shape["colour"], stroke))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "rect":
            painter.drawRect(QRectF(*shape_rect(shape)))
        elif kind == "ellipse":
            painter.drawEllipse(QRectF(*shape_rect(shape)))
        elif kind == "line":
            painter.drawLine(QPointF(*points[0]), QPointF(*points[-1]))
        elif kind == "arrow":
            head = arrow_head(points[0], points[-1], stroke)
            if head is None:
                continue
            shaft_end, triangle = head
            painter.drawLine(QPointF(*points[0]), QPointF(*shaft_end))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(colour(shape["colour"])))
            painter.drawPolygon(QPolygonF([QPointF(*corner) for corner in triangle]))
        elif kind == "pen":
            if len(points) == 1:  # a click is a dot
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(colour(shape["colour"])))
                painter.drawEllipse(QPointF(*points[0]), stroke / 2, stroke / 2)
                continue
            path = QPainterPath(QPointF(*points[0]))
            for point in points[1:]:
                path.lineTo(QPointF(*point))
            painter.drawPath(path)
    painter.restore()


def render(frame, selection, shapes, ratio=1.0):
    """The finished capture: the selection (view points) cut out of `frame` (device pixels) at full
    resolution, with the shapes painted on it. None when the selection holds no pixel."""
    crop = pixel_rect(selection, ratio, (frame.width(), frame.height()))
    if crop is None:
        return None
    image = frame.copy(QRect(*crop)).convertToFormat(QImage.Format.Format_ARGB32)
    if shapes:
        painter = QPainter(image)
        painter.scale(ratio, ratio)
        # From the crop's real (whole-pixel) origin, so a shape lands on the frame pixel it was drawn
        # over even when selection*ratio is fractional.
        painter.translate(-crop[0] / ratio, -crop[1] / ratio)
        paint_shapes(painter, shapes, frame, ratio)
        painter.end()
    return image


def thumbnail(image, longest=320):
    """The history's thumbnail: at most `longest` pixels on its longer side, never enlarged."""
    if max(image.width(), image.height()) <= longest:
        return image.copy()
    return image.scaled(longest, longest, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)


def png_bytes(image):
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice

    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    buffer.close()
    return bytes(data)
