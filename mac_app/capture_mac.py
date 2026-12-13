"""WindowsOS, Fase 1c: a menu bar item of its own for screen captures.

A click freezes the displays at once, dimmed, with a bar of modes on top (area, window, whole
screen, read text). The moment a selection is made its PNG is on this Mac's clipboard; the selection
stands, can be moved or resized by its sides, and a bar under it draws on it (annotate_mac.py: every
finished shape puts the drawn PNG on the clipboard again), undoes, reads its text, pins it on the
screen, saves it to the Desktop or closes (Enter/Esc). Every display is
grabbed by one `screencapture -x` run on a worker thread, so the frozen frames are of one instant
and the main thread never waits on the window server. Sending the image to the PC is step 3.

AppKit work stays on the main thread; the pure geometry at the top is tested without it.
"""

import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from core.i18n import N_, tr
import annotate_mac
import glass_tokens_mac
import nativo_layout

SCREENCAPTURE = "/usr/sbin/screencapture"
SCREEN_RECORDING_PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"
# A selection smaller than this many points either way is a click, not a drag: nothing is selected.
MIN_SELECTION = 3.0
# How near a side of the selection a press must land to grab it, and the bar's gap below it, in points.
HANDLE_REACH = 6.0
BAR_GAP = 8.0
CAPTURE_TIMEOUT_SECONDS = 15
# Window mode ignores windows smaller than this; the mode bar sits this far below the top of the display.
MIN_WINDOW = 40.0
MODE_BAR_MARGIN = 44.0
# Vision reads the text detecting which of these it is in.
OCR_LANGUAGES = ["pt-BR", "en-US", "es-ES"]
# The OCR window's "Translate to" menu: a language code for windowsos-traduz and its label; "" keeps
# the text as read. Portuguese first picked: the text arrives in the language this Mac's user reads.
TRANSLATE_CHOICES = (("", N_("Don't translate")), ("pt", N_("Portuguese")), ("en", N_("English")),
                     ("es", N_("Spanish")))
TRANSLATE_DEFAULT = "pt"
TRANSLATOR = "windowsos-traduz"  # built from translate_helper.swift into Contents/MacOS
TRANSLATE_TIMEOUT_SECONDS = 60
_TRANSLATE_STATUSES = {"ok", "same", "unknown-source", "not-installed", "unsupported", "error"}
# The OCR window, in points: the largest the capture is drawn, the text column, the bottom row.
OCR_IMAGE_BOX = (520.0, 520.0)
OCR_IMAGE_MIN = (200.0, 240.0)
OCR_TEXT_WIDTH = 360.0
OCR_ROW = 48.0
OCR_MARGIN = 14.0
# The word read offscreen at launch to warm Vision up; never shown.
OCR_WARM_WORD = "WindowsOS"
_ESCAPE = 53
_RETURN_KEYS = (36, 76)  # Return and the keypad's Enter


def selection_rect(start, end):
    """The rectangle two corners span, as (x, y, width, height) with a positive size."""
    (x1, y1), (x2, y2) = start, end
    return min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)


def hit_test(selection, point, reach=HANDLE_REACH):
    """Which part of a standing selection a press lands on: a side or corner ("n", "se", ...; north
    is up, AppKit's origin is bottom left), "inside", or None when it is outside. Sides count along
    their whole length, `reach` points either way; on a thin selection the nearer side wins."""
    x, y, width, height = selection
    px, py = point
    if not (x - reach <= px <= x + width + reach and y - reach <= py <= y + height + reach):
        return None
    left, right = abs(px - x), abs(px - (x + width))
    bottom, top = abs(py - y), abs(py - (y + height))
    vertical = ""
    if top <= reach or bottom <= reach:
        vertical = "n" if top <= bottom else "s"
    horizontal = ""
    if left <= reach or right <= reach:
        horizontal = "w" if left <= right else "e"
    return (vertical + horizontal) or "inside"


def adjust_selection(before, part, origin, point, bounds):
    """The selection as it was when the drag began (`before`), moved ("inside") or with the grabbed
    sides following the pointer from `origin` to `point`, kept inside `bounds` (width, height).
    Dragging a side past the opposite one flips the rectangle rather than making it negative."""
    x, y, width, height = before
    bound_w, bound_h = bounds
    dx, dy = point[0] - origin[0], point[1] - origin[1]
    if part == "inside":
        return (min(max(x + dx, 0), bound_w - width), min(max(y + dy, 0), bound_h - height), width, height)
    left, right, bottom, top = x, x + width, y, y + height
    if "w" in part:
        left = min(max(left + dx, 0), bound_w)
    if "e" in part:
        right = min(max(right + dx, 0), bound_w)
    if "s" in part:
        bottom = min(max(bottom + dy, 0), bound_h)
    if "n" in part:
        top = min(max(top + dy, 0), bound_h)
    return selection_rect((left, bottom), (right, top))


def toolbar_origin(selection, bar_size, bounds, gap=BAR_GAP):
    """Where the bar goes: under the selection, its right edge on the selection's; above it when
    there is no room below; inside its bottom when there is room neither way. Always on screen."""
    x, y, width, height = selection
    bar_w, bar_h = bar_size
    bound_w, bound_h = bounds
    left = min(max(x + width - bar_w, 0), max(bound_w - bar_w, 0))
    if y - gap - bar_h >= 0:
        bottom = y - gap - bar_h
    elif y + height + gap + bar_h <= bound_h:
        bottom = y + height + gap
    else:
        bottom = max(y + gap, 0)
    return left, bottom


def pixel_crop(selection, view_size, image_size):
    """The selection, in view points with the origin at the bottom left (AppKit), as an integer
    (x, y, width, height) in image pixels with the origin at the top left (CGImage), clamped to the
    image. None when the selection is too small to be meant."""
    x, y, width, height = selection
    view_w, view_h = view_size
    image_w, image_h = image_size
    if width < MIN_SELECTION or height < MIN_SELECTION or view_w <= 0 or view_h <= 0:
        return None
    sx, sy = image_w / view_w, image_h / view_h
    left = max(0, int(round(x * sx)))
    top = max(0, int(round((view_h - (y + height)) * sy)))
    right = min(image_w, int(round((x + width) * sx)))
    bottom = min(image_h, int(round((view_h - y) * sy)))
    if right - left < 1 or bottom - top < 1:
        return None
    return left, top, right - left, bottom - top


def capture_command(paths):
    """One run for every display, silent, without the pointer: one file per display, the main
    display first, in the order the window server lists them."""
    return [SCREENCAPTURE, "-x", *paths]


def match_screens(screens, images):
    """Pairs each screen with its frozen frame. `screens` are (key, pixel_size) in the order the
    window server lists displays, `images` (path, pixel_size) in screencapture's order, which is the
    same. When sizes disagree the order was wrong, so frames are matched by size instead, first
    free one first. Returns {key: path}; a screen with no frame of its size is left out."""
    if len(screens) == len(images) and all(s[1] == i[1] for s, i in zip(screens, images)):
        return {key: path for (key, _size), (path, _isize) in zip(screens, images)}
    free = list(images)
    matched = {}
    for key, size in screens:
        for index, (path, image_size) in enumerate(free):
            if image_size == size:
                matched[key] = path
                del free[index]
                break
    return matched


def run_capture(directory, count, run=subprocess.run):
    """Grabs `count` displays into `directory`. Returns the paths written, or None when
    screencapture failed (without Screen Recording it exits 1 and writes nothing)."""
    paths = [os.path.join(directory, f"tela-{index + 1}.png") for index in range(count)]
    try:
        result = run(capture_command(paths), capture_output=True, timeout=CAPTURE_TIMEOUT_SECONDS)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0 or not all(os.path.exists(path) and os.path.getsize(path) for path in paths):
        return None
    return paths


def window_rects(windows, screen_frame, main_height, min_size=MIN_WINDOW):
    """The windows the window server lists (front to back, `bounds` in global points with the origin
    at the top left of the main display) as rectangles in one display's view (origin bottom left),
    clipped to it. Only normal windows (layer 0), visible and not tiny. Front to back still."""
    sx, sy, sw, sh = screen_frame
    rects = []
    for info in windows:
        if info.get("layer", 0) != 0 or info.get("alpha", 1.0) <= 0:
            continue
        bx, by, bw, bh = info["bounds"]
        x, y = bx - sx, (main_height - by - bh) - sy
        left, bottom = max(x, 0), max(y, 0)
        right, top = min(x + bw, sw), min(y + bh, sh)
        if right - left < min_size or top - bottom < min_size:
            continue
        rects.append((left, bottom, right - left, top - bottom))
    return rects


def window_at(rects, point):
    """The frontmost window rectangle under `point`, or None."""
    px, py = point
    for x, y, width, height in rects:
        if x <= px <= x + width and y <= py <= y + height:
            return x, y, width, height
    return None


def mode_bar_origin(bar_size, bounds, margin=MODE_BAR_MARGIN):
    """The mode bar sits centred near the top of the display the pointer was on."""
    bar_w, bar_h = bar_size
    bound_w, bound_h = bounds
    return max((bound_w - bar_w) / 2, 0), max(bound_h - margin - bar_h, 0)


# An entry of a capture bar: an icon over a caption, at least this wide, the caption plus this.
BAR_ENTRY_MIN, BAR_ENTRY_PAD = 58.0, 18.0
# Nativo (SPEC-NATIVO 22/11 06:25): the Markup bar's "OK" is the primary GlassButton, a 28 pt
# capsule centred on the bar's row with 4 pt before it (mockup gen/mac.py:231).
GLASS_ACTIONS = ("barOk:",)
GLASS_LEAD = 4.0


def bar_entry(x, base, row_height, text_width, glass=False):
    """Frame (x, y, width, height) of a bar entry whose slot starts at `x` on the row from `base`,
    and the step to the next slot. `glass`: the GlassButton, sized by its text (never fixed)."""
    if not glass:
        width = max(BAR_ENTRY_MIN, float(text_width) + BAR_ENTRY_PAD)
        return (float(x), float(base), width, float(row_height)), width
    width, height = float(glass_tokens_mac.button_width(text_width)), float(glass_tokens_mac.HEIGHT)
    return (x + GLASS_LEAD, base + (row_height - height) / 2, width, height), GLASS_LEAD + width


# Nativo: the Markup bar is the mockup's capsule (gen/mac.py:225-232): 40 high, radius 20, padding
# 0 6, 2 between entries; tools and actions are icon-only 30x28 slots (radius 8, the tool in use on
# the accent), a rule is 0.5 of line with 4 each side (1 pt here, whole points), OK the GlassButton.
GLASS_BAR_H, GLASS_BAR_RADIUS, GLASS_BAR_PAD, GLASS_BAR_GAP = 40, 20, 6, 2
GLASS_SLOT_W, GLASS_SLOT_H, GLASS_SLOT_RADIUS = 30, 28, 8
GLASS_TOOL_ICON, GLASS_ACTION_ICON = 16, 15
GLASS_RULE_MARGIN, GLASS_RULE_H = 4, 20
GLASS_STYLE_PAD = 6   # the colour/width row keeps 6 under it, as in the legacy bar
GLASS_SLOT_ID = "beamer.glass-slot"   # marks the Nativo bar's buttons: their colours follow the appearance


# Rodada 13:45, item 7: in the Nativo bar the colours and widths are folded away, as in the mockup
# (gen/mac.py:227): one 20 pt dot of the colour in use, 6 each side, between two rules; clicking it
# opens the colour/width row as its own glass strip 8 under the capsule (above it if no room), and
# picking a colour folds it again.
GLASS_COLOUR_ACTION = "barColour:"
GLASS_SWATCH, GLASS_SWATCH_MARGIN = 20, 6
STYLE_POP_GAP = 8


def glass_bar_kind(action):
    """'glass' (OK), 'swatch' (the folded colour dot), 'tool' (a drawing tool: shows which is in
    use) or 'action'."""
    if action in GLASS_ACTIONS:
        return "glass"
    if action == GLASS_COLOUR_ACTION:
        return "swatch"
    return "tool" if action.startswith("tool") else "action"


def style_pop_origin(bar, pop_size, bounds):
    """Bottom-left origin (y up, as the overlay) of the colour/width strip: centred under the bar,
    STYLE_POP_GAP below it, above the bar when it would leave the screen; x kept on screen."""
    bx, by, bw, bh = bar
    pw, ph = pop_size
    x = min(max(0.0, bx + (bw - pw) / 2), max(0.0, bounds[0] - pw))
    y = by - STYLE_POP_GAP - ph
    if y < 0:
        y = by + bh + STYLE_POP_GAP
    return (round(x), round(y))


def glass_bar_layout(entries, footer=0):
    """Frames of the Nativo Markup bar. `entries`: 'tool', 'action', 'rule' or ('glass', text width).
    `footer`: points kept free under the capsule row for the colour/width row (0 = none). Returns
    (frames, width, height): a rule's frame is its line, every value is a whole point (the legacy
    bar summed fractional caption widths, 874.8)."""
    base = footer + GLASS_STYLE_PAD if footer else 0
    slot_y = base + (GLASS_BAR_H - GLASS_SLOT_H) // 2
    frames, x = [], GLASS_BAR_PAD
    for index, entry in enumerate(entries):
        if index:
            x += GLASS_BAR_GAP
        if entry == "rule":
            frames.append((x + GLASS_RULE_MARGIN, base + (GLASS_BAR_H - GLASS_RULE_H) // 2, 1, GLASS_RULE_H))
            x += 2 * GLASS_RULE_MARGIN + 1
        elif entry == "swatch":
            frames.append((x + GLASS_SWATCH_MARGIN, base + (GLASS_BAR_H - GLASS_SWATCH) // 2,
                           GLASS_SWATCH, GLASS_SWATCH))
            x += GLASS_SWATCH + 2 * GLASS_SWATCH_MARGIN
        elif entry in ("tool", "action"):
            frames.append((x, slot_y, GLASS_SLOT_W, GLASS_SLOT_H))
            x += GLASS_SLOT_W
        else:
            width = glass_tokens_mac.button_width(entry[1])
            frames.append((x + int(GLASS_LEAD), base + (GLASS_BAR_H - glass_tokens_mac.HEIGHT) // 2,
                           width, glass_tokens_mac.HEIGHT))
            x += int(GLASS_LEAD) + width
    return frames, x + GLASS_BAR_PAD, base + GLASS_BAR_H


# Nativo: the ⇧⌘5 HUD of the mockup (gen/mac.py:233-243): 54 high, radius 16, padding 0 10, 4
# between entries; close is a 34x34 slot (icon 13), the four modes 42x38 slots (radius 9, icon 22,
# the mode in use on a faint fill), a rule 28 high with 4 each side, then "Options" (text-only
# GlassButton) and "Capture" (primary GlassButton, 4 more before it). Mode order as the mockup:
# whole screen, window, area, read text.
HUD_H, HUD_RADIUS, HUD_PAD, HUD_GAP = 54, 16, 10, 4
HUD_CLOSE, HUD_CLOSE_ICON = 34, 13
HUD_MODE_W, HUD_MODE_H, HUD_MODE_RADIUS, HUD_MODE_ICON = 42, 38, 9, 22
HUD_RULE_MARGIN, HUD_RULE_H = 4, 28
HUD_PRIMARY_LEAD = 4
HUD_ACTIONS = ("barClose:", "modeScreen:", "modeWindow:", "modeArea:", "modeText:", "hudOptions:", "hudCapture:")
HUD_MODE_FILL = {"light": (0.0, 0.0, 0.0, 0.08), "dark": (1.0, 1.0, 1.0, 0.16)}   # mockup: .08 / .16


def hud_kind(action):
    """'close', 'mode', 'text' (Options) or 'primary' (Capture)."""
    if action == "barClose:":
        return "close"
    if action == "hudOptions:":
        return "text"
    if action == "hudCapture:":
        return "primary"
    return "mode"


def hud_bar_layout(entries):
    """Frames of the Nativo HUD. `entries`: 'close', 'mode', 'rule', ('text', text width) or
    ('primary', text width). Returns (frames, width, height), whole points; a rule's frame is its line."""
    frames, x = [], HUD_PAD
    for index, entry in enumerate(entries):
        if index:
            x += HUD_GAP
        if entry == "rule":
            frames.append((x + HUD_RULE_MARGIN, (HUD_H - HUD_RULE_H) // 2, 1, HUD_RULE_H))
            x += 2 * HUD_RULE_MARGIN + 1
        elif entry == "close":
            frames.append((x, (HUD_H - HUD_CLOSE) // 2, HUD_CLOSE, HUD_CLOSE))
            x += HUD_CLOSE
        elif entry == "mode":
            frames.append((x, (HUD_H - HUD_MODE_H) // 2, HUD_MODE_W, HUD_MODE_H))
            x += HUD_MODE_W
        else:
            kind, text_width = entry
            if kind == "primary":
                x += HUD_PRIMARY_LEAD
            width = glass_tokens_mac.button_width(text_width)
            frames.append((x, (HUD_H - glass_tokens_mac.HEIGHT) // 2, width, glass_tokens_mac.HEIGHT))
            x += width
    return frames, x + HUD_PAD, HUD_H


HUD_BOTTOM = 34   # mockup: bottom:34px, centred (translateX(-50%), 0 px)
HUD_CHEVRON = 9       # mockup gen/mac.py:241: "Opções {chevron.up.chevron.down 9}"
HUD_CHEVRON_GAP = 4   # o espaço entre o texto e o símbolo (13 px: ~3,6, arredondado a 4)


def hud_options_text_width(title_width):
    """Width of the Options button's content: its text, the gap and the 9 pt chevron after it."""
    return float(title_width) + HUD_CHEVRON_GAP + HUD_CHEVRON


def hud_origin(bar_size, bounds, bottom=HUD_BOTTOM):
    """The Nativo HUD sits centred (0 pt: a half point when the widths differ by an odd number,
    a whole pixel at 2x), `bottom` points above the foot of the display."""
    bar_w, bar_h = bar_size
    bound_w, bound_h = bounds
    return max(round(bound_w - bar_w) / 2, 0), min(bottom, max(bound_h - bar_h, 0))


def hud_capture_target(selection, whole):
    """What "Capture" on the HUD does: with a selection it is already on the clipboard, so it closes
    like OK ('done'); without one it takes the whole display ('whole', `whole` is its rect)."""
    return ("done", selection) if selection is not None else ("whole", whole)


def hud_options_items(has_selection):
    """The HUD "Options" menu: (title, action, enabled). The selection's actions of the Markup bar
    (save to the Desktop, pin, read text), greyed out without a selection."""
    return [(tr(title), action, bool(has_selection))
            for title, action in (("Save", "barSave:"), ("Pin", "barPin:"), ("Read text", "barText:"))]


def save_name(prefix, now, exists=os.path.exists, directory=""):
    """'<prefix> 2026-11-15 09.20.31.png', with ' 2', ' 3'... when that name is taken."""
    stem = f"{prefix} {now:%Y-%m-%d %H.%M.%S}"
    name, count = f"{stem}.png", 1
    while exists(os.path.join(directory, name)):
        count += 1
        name = f"{stem} {count}.png"
    return name


def ocr_languages(choice):
    """(languages, detect) for Vision: one known language alone, else all of OCR_LANGUAGES with
    Vision told to detect which; "auto" and an unknown choice both detect."""
    if choice in OCR_LANGUAGES:
        return [choice], False
    return list(OCR_LANGUAGES), True


def translator_path(executable, exists=os.path.exists):
    """The translation helper beside the bundle's python, or None (a run from source, or a build
    without it)."""
    if not executable:
        return None
    path = os.path.join(os.path.dirname(executable), TRANSLATOR)
    return path if exists(path) else None


def translation_reply(stdout):
    """The helper's one JSON object as a dict with a known "status" ("error" for anything else) and,
    for "ok" and "same", the "text"."""
    try:
        answer = json.loads(stdout)
    except ValueError:
        return {"status": "error", "detail": (stdout or "no answer")[-300:]}
    if not isinstance(answer, dict) or answer.get("status") not in _TRANSLATE_STATUSES:
        return {"status": "error", "detail": str(answer)[-300:]}
    if answer["status"] in ("ok", "same") and not isinstance(answer.get("text"), str):
        return {"status": "error", "detail": "no text in the answer"}
    return answer


def fit_size(size, box):
    """`size` scaled down, never up, to fit `box`, keeping its proportions; (0, 0) for an empty size."""
    width, height = size
    if width <= 0 or height <= 0:
        return 0.0, 0.0
    scale = min(box[0] / width, box[1] / height, 1.0)
    return width * scale, height * scale


def ocr_layout(image_size, box=OCR_IMAGE_BOX, minimum=OCR_IMAGE_MIN, text_width=OCR_TEXT_WIDTH,
               row=OCR_ROW, margin=OCR_MARGIN):
    """The OCR window, bottom-left origin: content size, the image column and the text column as
    (x, y, w, h). The image column is the capture fitted to `box`, but never under `minimum`, so a thin
    strip still leaves the text room; the bottom `row` holds the language menu and the buttons."""
    fitted = fit_size(image_size, box)
    column_w, column_h = max(fitted[0], minimum[0]), max(fitted[1], minimum[1])
    content = (margin * 3 + column_w + text_width, row + column_h + margin)
    image = (margin, row, column_w, column_h)
    text = (margin * 2 + column_w, row, text_width, column_h)
    return content, image, text


try:
    import AppKit
    import objc
    import Quartz
    from PyObjCTools import AppHelper
except ImportError:  # the geometry above is tested off the Mac
    AppKit = None



def schedule_on_main(callback, schedule=None):
    """Run `callback` on the AppKit main thread without tying its life to this thread.

    AppHelper.callAfter from a short-lived worker can drop the follow-up: the
    thread returns, its autorelease pool drains, and the posted runner never
    executes. Capture then stayed busy after a successful screencapture, with
    no frozen UI and no log. A main-queue operation is retained until it
    runs. `schedule` is for tests.
    """
    if schedule is not None:
        schedule(callback)
        return
    if AppKit is not None:
        if AppKit.NSThread.isMainThread():
            callback()
            return
        AppKit.NSOperationQueue.mainQueue().addOperationWithBlock_(callback)
        return
    callback()


if AppKit is not None:

    def _word_png(word, size=(320, 80)):
        """A PNG of black `word` on white, drawn off screen: what the OCR warm-up reads."""
        rep = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
            None, size[0], size[1], 8, 4, True, False, AppKit.NSDeviceRGBColorSpace, 0, 0)
        AppKit.NSGraphicsContext.saveGraphicsState()
        try:
            AppKit.NSGraphicsContext.setCurrentContext_(
                AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep))
            AppKit.NSColor.whiteColor().set()
            AppKit.NSBezierPath.fillRect_(((0, 0), size))
            attributes = {AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_(32),
                          AppKit.NSForegroundColorAttributeName: AppKit.NSColor.blackColor()}
            AppKit.NSString.stringWithString_(word).drawAtPoint_withAttributes_((16, 20), attributes)
        finally:
            AppKit.NSGraphicsContext.restoreGraphicsState()
        return bytes(rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None))

    def _cg_image(path):
        url = AppKit.NSURL.fileURLWithPath_(path)
        source = Quartz.CGImageSourceCreateWithURL(url, None)
        if source is None:
            return None
        return Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)

    def _png(cg_image):
        rep = AppKit.NSBitmapImageRep.alloc().initWithCGImage_(cg_image)
        data = rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None)
        return bytes(data) if data is not None and len(data) else None

    def _screen_number(screen):
        return int(screen.deviceDescription()["NSScreenNumber"])

    def _pixel_size(screen):
        frame, scale = screen.frame(), screen.backingScaleFactor()
        return int(round(frame.size.width * scale)), int(round(frame.size.height * scale))

    def _window_list():
        """Every on-screen window, front to back, as plain dicts for `window_rects`. Bounds need no
        Screen Recording; only titles do, and they are not read."""
        options = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
        listed = Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or []
        windows = []
        for info in listed:
            bounds = info.get(Quartz.kCGWindowBounds) or {}
            windows.append({
                "layer": int(info.get(Quartz.kCGWindowLayer, 0)),
                "alpha": float(info.get(Quartz.kCGWindowAlpha, 1.0)),
                "bounds": (float(bounds.get("X", 0)), float(bounds.get("Y", 0)),
                           float(bounds.get("Width", 0)), float(bounds.get("Height", 0))),
            })
        return windows

    def _glyph():
        """A viewfinder: four corner brackets and a dot, drawn black and marked as a template so
        macOS tints it for the bar. The SF Symbol when there is one."""
        symbol = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(
            "camera.viewfinder", tr("Capture the screen"))
        if symbol is not None:
            symbol.setTemplate_(True)
            return symbol

        def draw(_rect):
            AppKit.NSColor.blackColor().set()
            path = AppKit.NSBezierPath.bezierPath()
            # Each corner: from the side, round the corner, along the edge.
            for x, y, dx, dy in ((2, 2, 1, 1), (16, 2, -1, 1), (2, 14, 1, -1), (16, 14, -1, -1)):
                path.moveToPoint_((x, y + 4 * dy))
                path.lineToPoint_((x, y))
                path.lineToPoint_((x + 4 * dx, y))
            path.setLineWidth_(1.5)
            path.stroke()
            AppKit.NSBezierPath.bezierPathWithOvalInRect_(((7.5, 6.5), (3, 3))).fill()
            return True

        image = AppKit.NSImage.imageWithSize_flipped_drawingHandler_((18, 16), False, draw)
        image.setTemplate_(True)
        return image

    _RESIZE_POSITIONS = {"n": "Top", "s": "Bottom", "e": "Right", "w": "Left",
                         "nw": "TopLeft", "ne": "TopRight", "sw": "BottomLeft", "se": "BottomRight"}

    def _cursor_for(part):
        """Crosshair outside, an open hand inside, the system's frame-resize cursors on the sides."""
        if part is None:
            return AppKit.NSCursor.crosshairCursor()
        if part == "inside":
            return AppKit.NSCursor.openHandCursor()
        try:  # macOS 15 and later
            position = getattr(AppKit, "NSCursorFrameResizePosition" + _RESIZE_POSITIONS[part])
            return AppKit.NSCursor.frameResizeCursorFromPosition_inDirections_(
                position, AppKit.NSCursorFrameResizeDirectionsAll)
        except Exception:
            if part in ("e", "w"):
                return AppKit.NSCursor.resizeLeftRightCursor()
            if part in ("n", "s"):
                return AppKit.NSCursor.resizeUpDownCursor()
            return AppKit.NSCursor.crosshairCursor()

    _BAR_ICON, _BAR_FONT = 21.0, 11.0

    def _tint(button, color):
        """White (or the given colour) icon and caption on the dark plate."""
        button.setContentTintColor_(color)
        title = AppKit.NSAttributedString.alloc().initWithString_attributes_(
            button.title(), {AppKit.NSForegroundColorAttributeName: color,
                             AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_weight_(_BAR_FONT, 0.3)})
        button.setAttributedTitle_(title)

    def mark_button(button, on):
        """The current mode sits on an accent-coloured pill."""
        button.setWantsLayer_(True)
        if button.identifier() == HUD_SLOT_ID:  # Nativo HUD: a faint fill under the mode in use (mockup)
            button.layer().setBackgroundColor_((_hud_fill(button) if on else AppKit.NSColor.clearColor()).CGColor())
            button.layer().setCornerRadius_(float(HUD_MODE_RADIUS))
            return
        colour = AppKit.NSColor.controlAccentColor().colorWithAlphaComponent_(0.9) if on else AppKit.NSColor.clearColor()
        button.layer().setBackgroundColor_(colour.CGColor())
        button.layer().setCornerRadius_(8.0)
        if button.identifier() == GLASS_SLOT_ID:  # Nativo: white on the accent, else the label colour
            button.setContentTintColor_(AppKit.NSColor.whiteColor() if on else AppKit.NSColor.labelColor())

    def _make_bar(target, specs, footer=0.0, glass=False):
        """A row of buttons on a dark, blurred plate: a white SF Symbol over a short caption, and a
        longer tooltip on hover. A spec is (symbol, action, caption, tooltip); None is a thin rule.
        `footer` points are left free under the row for the caller. `glass` (Nativo): the actions
        in GLASS_ACTIONS are the primary GlassButton instead. Returns the bar and its buttons by
        action."""
        if glass:
            return _make_glass_bar(target, specs, footer)
        height, gap, pad, rule = 54.0, 2.0, 6.0, 11.0
        font = AppKit.NSFont.systemFontOfSize_weight_(_BAR_FONT, 0.3)
        glass_font = AppKit.NSFont.systemFontOfSize_weight_(glass_tokens_mac.FONT_SIZE, AppKit.NSFontWeightMedium)
        widths, frames = [], []
        x = pad
        for spec in specs:
            if spec is None:
                widths.append(rule)
                frames.append(None)
                x += rule + gap
                continue
            is_glass = glass and spec[1] in GLASS_ACTIONS
            text = AppKit.NSString.stringWithString_(spec[2]).sizeWithAttributes_(
                {AppKit.NSFontAttributeName: glass_font if is_glass else font})
            frame, step = bar_entry(x, footer + pad, height, text.width, glass=is_glass)
            widths.append(step)
            frames.append((frame, is_glass))
            x += step + gap
        width = pad * 2 + sum(widths) + gap * (len(specs) - 1)
        bar = AppKit.NSVisualEffectView.alloc().initWithFrame_(((0, 0), (width, height + pad * 2 + footer)))
        bar.setAppearance_(AppKit.NSAppearance.appearanceNamed_(AppKit.NSAppearanceNameDarkAqua))
        bar.setMaterial_(AppKit.NSVisualEffectMaterialHUDWindow)
        bar.setBlendingMode_(AppKit.NSVisualEffectBlendingModeWithinWindow)
        bar.setState_(AppKit.NSVisualEffectStateActive)
        bar.setWantsLayer_(True)
        bar.layer().setCornerRadius_(12.0)
        bar.layer().setMasksToBounds_(True)
        size = AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(_BAR_ICON, 0.0)
        white = AppKit.NSColor.whiteColor()
        buttons = {}
        x = pad
        for spec, step, placed in zip(specs, widths, frames):
            if spec is None:
                line = AppKit.NSBox.alloc().initWithFrame_(((x + rule / 2, footer + pad + 10), (1, height - 20)))
                line.setBoxType_(AppKit.NSBoxSeparator)
                bar.addSubview_(line)
                x += step + gap
                continue
            symbol, action, caption, tip = spec
            (fx, fy, fw, fh), is_glass = placed
            if is_glass:
                import nativo_mac  # only with the Nativo look; its AppKit block needs the Mac
                entry = nativo_mac.glass_button(caption, target, (fw, fh), "primary")
                entry.button.setAction_(action)
                entry.setFrame_(((fx, fy), (fw, fh)))
                entry.setToolTip_(tip)
                bar.addSubview_(entry)
                buttons[action] = entry
                x += step + gap
                continue
            image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, tip)
            if image is not None:
                image = image.imageWithSymbolConfiguration_(size)
            entry = AppKit.NSButton.buttonWithTitle_image_target_action_(caption, image, target, action)
            entry.setBordered_(False)
            entry.setImagePosition_(AppKit.NSImageAbove)
            entry.setImageHugsTitle_(True)
            _tint(entry, white)
            entry.setToolTip_(tip)
            entry.setFrame_(((x, footer + pad), (step, height)))
            bar.addSubview_(entry)
            buttons[action] = entry
            x += step + gap
        return bar, buttons

    def _make_glass_bar(target, specs, footer):
        """Nativo Markup bar (glass_bar_layout): the capsule of the mockup, icon-only slots with the
        caption as tooltip and accessibility label, OK the primary GlassButton. Same specs, actions
        and buttons-by-action as the legacy bar, so the rest of the overlay does not change."""
        glass_font = AppKit.NSFont.systemFontOfSize_weight_(glass_tokens_mac.FONT_SIZE, AppKit.NSFontWeightMedium)
        entries = []
        for spec in specs:
            if spec is None:
                entries.append("rule")
            elif glass_bar_kind(spec[1]) == "glass":
                text = AppKit.NSString.stringWithString_(spec[2]).sizeWithAttributes_(
                    {AppKit.NSFontAttributeName: glass_font})
                entries.append(("glass", text.width))
            else:
                entries.append(glass_bar_kind(spec[1]))
        frames, width, height = glass_bar_layout(entries, footer)
        bar = AppKit.NSVisualEffectView.alloc().initWithFrame_(((0, 0), (width, height)))
        # Light and Dark like the mockup (glass 248/250 at .70, 34/36 at .62): the app's appearance,
        # not the legacy bar's forced DarkAqua; the icons take the label colour.
        bar.setMaterial_(AppKit.NSVisualEffectMaterialPopover)
        bar.setBlendingMode_(AppKit.NSVisualEffectBlendingModeWithinWindow)
        bar.setState_(AppKit.NSVisualEffectStateActive)
        bar.setWantsLayer_(True)
        bar.layer().setCornerRadius_(float(GLASS_BAR_RADIUS))
        bar.layer().setMasksToBounds_(True)
        buttons = {}
        for spec, entry_kind, (fx, fy, fw, fh) in zip(specs, entries, frames):
            if spec is None:
                line = AppKit.NSBox.alloc().initWithFrame_(((fx, fy), (fw, fh)))
                line.setBoxType_(AppKit.NSBoxSeparator)
                bar.addSubview_(line)
                continue
            symbol, action, caption, tip = spec
            if entry_kind == "swatch":
                dot = AppKit.NSButton.alloc().initWithFrame_(((fx, fy), (fw, fh)))
                dot.setBordered_(False)
                dot.setTitle_("")
                dot.setWantsLayer_(True)
                dot.layer().setCornerRadius_(fw / 2)
                dot.setTarget_(target)
                dot.setAction_(action)
                dot.setIdentifier_(GLASS_SLOT_ID)
                dot.setToolTip_(tip)
                dot.setAccessibilityLabel_(caption)
                bar.addSubview_(dot)
                buttons[action] = dot
                continue
            if entry_kind not in ("tool", "action"):
                import nativo_mac  # only with the Nativo look; its AppKit block needs the Mac
                entry = nativo_mac.glass_button(caption, target, (fw, fh), "primary")
                entry.button.setAction_(action)
                entry.setFrame_(((fx, fy), (fw, fh)))
                entry.setToolTip_(tip)
                bar.addSubview_(entry)
                buttons[action] = entry
                continue
            points = GLASS_TOOL_ICON if entry_kind == "tool" else GLASS_ACTION_ICON
            image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, caption)
            if image is not None:
                image = image.imageWithSymbolConfiguration_(
                    AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(float(points), 0.0))
            entry = AppKit.NSButton.alloc().initWithFrame_(((fx, fy), (fw, fh)))
            entry.setBordered_(False)
            entry.setTitle_("")
            entry.setImage_(image)
            entry.setImagePosition_(AppKit.NSImageOnly)
            entry.setTarget_(target)
            entry.setAction_(action)
            entry.setIdentifier_(GLASS_SLOT_ID)
            entry.setContentTintColor_(AppKit.NSColor.labelColor())
            entry.setToolTip_(tip)
            entry.setAccessibilityLabel_(caption)
            bar.addSubview_(entry)
            buttons[action] = entry
        return bar, buttons

    HUD_SLOT_ID = "beamer.hud-slot"   # a mode slot of the Nativo HUD: the mode in use on a faint fill

    def _hud_specs():
        """The Nativo HUD (hud_bar_layout): close, the four modes, Options, Capture."""
        return (("xmark", "barClose:", tr("Close"), tr("Close without capturing (Esc)")),
                None,
                ("display", "modeScreen:", tr("Whole screen"), tr("Click to capture the whole screen")),
                ("macwindow", "modeWindow:", tr("Window"), tr("Click a window to capture it")),
                ("rectangle.dashed", "modeArea:", tr("Area"), tr("Drag to select an area")),
                ("text.viewfinder", "modeText:", tr("Read text"), tr("Select an area to copy its text")),
                None,
                (None, "hudOptions:", tr("Options"), tr("Save, pin or read the selection")),
                (None, "hudCapture:", tr("Capture"), tr("Capture the selection, or the whole screen")))

    def _make_hud_bar(target, specs):
        """Nativo HUD on the glass of the Markup bar, in the app's appearance. Returns the bar and
        its buttons by action, like _make_bar, so the overlay keeps marking modes the same way."""
        glass_font = AppKit.NSFont.systemFontOfSize_weight_(glass_tokens_mac.FONT_SIZE, AppKit.NSFontWeightMedium)
        entries = []
        for spec in specs:
            if spec is None:
                entries.append("rule")
                continue
            kind = hud_kind(spec[1])
            if kind in ("text", "primary"):
                text = AppKit.NSString.stringWithString_(spec[2]).sizeWithAttributes_(
                    {AppKit.NSFontAttributeName: glass_font})
                entries.append((kind, hud_options_text_width(text.width) if kind == "text" else text.width))
            else:
                entries.append(kind)
        frames, width, height = hud_bar_layout(entries)
        bar = AppKit.NSVisualEffectView.alloc().initWithFrame_(((0, 0), (width, height)))
        bar.setMaterial_(AppKit.NSVisualEffectMaterialPopover)
        bar.setBlendingMode_(AppKit.NSVisualEffectBlendingModeWithinWindow)
        bar.setState_(AppKit.NSVisualEffectStateActive)
        bar.setWantsLayer_(True)
        bar.layer().setCornerRadius_(float(HUD_RADIUS))
        bar.layer().setMasksToBounds_(True)
        buttons = {}
        for spec, entry, (fx, fy, fw, fh) in zip(specs, entries, frames):
            if spec is None:
                line = AppKit.NSBox.alloc().initWithFrame_(((fx, fy), (fw, fh)))
                line.setBoxType_(AppKit.NSBoxSeparator)
                bar.addSubview_(line)
                continue
            symbol, action, caption, tip = spec
            if isinstance(entry, tuple):
                import nativo_mac  # only with the Nativo look; its AppKit block needs the Mac
                button = nativo_mac.glass_button(caption, target, (fw, fh), entry[0])
                button.button.setAction_(action)
                if entry[0] == "text":   # Opções ⌃⌄: o símbolo depois do texto, na cor do texto
                    chevron = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(
                        "chevron.up.chevron.down", None)
                    if chevron is not None:
                        chevron = chevron.imageWithSymbolConfiguration_(
                            AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(
                                float(HUD_CHEVRON), AppKit.NSFontWeightMedium))
                        button.button.setImage_(chevron)
                        button.button.setImagePosition_(AppKit.NSImageTrailing)
                        button.button.setImageHugsTitle_(True)
                        button.restyle()
                button.setFrame_(((fx, fy), (fw, fh)))
                button.setToolTip_(tip)
                bar.addSubview_(button)
                buttons[action] = button
                continue
            points = HUD_CLOSE_ICON if entry == "close" else HUD_MODE_ICON
            image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, caption)
            if image is not None:
                image = image.imageWithSymbolConfiguration_(
                    AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(float(points), 0.0))
            button = AppKit.NSButton.alloc().initWithFrame_(((fx, fy), (fw, fh)))
            button.setBordered_(False)
            button.setTitle_("")
            button.setImage_(image)
            button.setImagePosition_(AppKit.NSImageOnly)
            button.setTarget_(target)
            button.setAction_(action)
            button.setIdentifier_(HUD_SLOT_ID)
            button.setContentTintColor_(AppKit.NSColor.secondaryLabelColor() if entry == "close"
                                        else AppKit.NSColor.labelColor())
            button.setToolTip_(tip)
            button.setAccessibilityLabel_(caption)
            bar.addSubview_(button)
            buttons[action] = button
        return bar, buttons

    def _hud_fill(view):
        """The faint fill of the mode in use, for the view's appearance (a layer colour is fixed)."""
        name = view.effectiveAppearance().bestMatchFromAppearancesWithNames_(
            [AppKit.NSAppearanceNameAqua, AppKit.NSAppearanceNameDarkAqua])
        r, g, b, a = HUD_MODE_FILL["dark" if name == AppKit.NSAppearanceNameDarkAqua else "light"]
        return AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, a)

    def _mode_specs():
        return (("rectangle.dashed", "modeArea:", tr("Area"), tr("Drag to select an area")),
                ("macwindow", "modeWindow:", tr("Window"), tr("Click a window to capture it")),
                ("display", "modeScreen:", tr("Whole screen"), tr("Click to capture the whole screen")),
                ("text.viewfinder", "modeText:", tr("Read text"), tr("Select an area to copy its text")),
                None,
                ("xmark", "barClose:", tr("Close"), tr("Close without capturing (Esc)")))

    def _result_specs(glass=False):
        """The bar under a selection: the drawing tools, undo, then what to do with the capture.
        `glass` (Nativo): the folded colour dot between two rules after the tools (item 7)."""
        specs = _legacy_result_specs()
        if not glass:
            return specs
        cut = specs.index(None) + 1
        return specs[:cut] + (("", GLASS_COLOUR_ACTION, tr("Colour"), tr("Colour")), None) + specs[cut:]

    def _legacy_result_specs():
        return (("rectangle", "toolRect:", tr("Rectangle"), tr("Draw a rectangle (Shift: a square)")),
                ("circle", "toolEllipse:", tr("Ellipse"), tr("Draw an ellipse (Shift: a circle)")),
                ("line.diagonal", "toolLine:", tr("Line"), tr("Draw a line (Shift: at 45°)")),
                ("arrow.up.right", "toolArrow:", tr("Arrow"), tr("Draw an arrow (Shift: at 45°)")),
                ("pencil.tip", "toolPen:", tr("Pen"), tr("Draw freehand")),
                ("checkerboard.rectangle", "toolPixelate:", tr("Pixelate"), tr("Hide an area behind blocks")),
                ("textformat", "toolText:", tr("Text"), tr("Click where the text goes, type, then Enter")),
                ("eyedropper", "toolDropper:", tr("Eyedropper"), tr("Click a pixel to copy its colour as #RRGGBB")),
                None,
                ("arrow.uturn.backward", "barUndo:", tr("Undo"), tr("Undo the last drawing (Cmd+Z)")),
                None,
                ("text.viewfinder", "barText:", tr("Read text"), tr("Copy the text in the selection")),
                ("pin", "barPin:", tr("Pin"), tr("Keep the capture floating on the screen")),
                ("square.and.arrow.down", "barSave:", tr("Save"), tr("Save to the Desktop (Cmd+S)")),
                None,
                ("checkmark", "barOk:", tr("OK"), tr("Already on the clipboard: close (Enter)")))

    _TOOL_ACTIONS = {"rect": "toolRect:", "ellipse": "toolEllipse:", "line": "toolLine:", "arrow": "toolArrow:",
                     "pen": "toolPen:", "pixelate": "toolPixelate:", "text": "toolText:",
                     "dropper": "toolDropper:"}
    _STYLE_ROW = 30.0
    _SWATCH, _SWATCH_GAP, _WIDTH_BUTTON = 18.0, 8.0, 30.0

    def _dot(diameter, template=False):
        """A white dot on a clear square: a width button's picture. `template` (Nativo): the
        button tints it, so it shows on the light glass too."""
        def draw(_rect):
            AppKit.NSColor.whiteColor().set()
            offset = (16.0 - diameter) / 2
            AppKit.NSBezierPath.bezierPathWithOvalInRect_(((offset, offset), (diameter, diameter))).fill()
            return True
        image = AppKit.NSImage.imageWithSize_flipped_drawingHandler_((16, 16), False, draw)
        image.setTemplate_(bool(template))
        return image

    def _style_row(bar, target, pad, glass=False):
        """The ten colours and the three widths along the bottom of the bar. Returns their buttons,
        in palette and width order. `glass` (Nativo): colours that follow the appearance."""
        y = pad + (_STYLE_ROW - _SWATCH) / 2
        x = pad + 8.0
        swatches = []
        for index, name in enumerate(annotate_mac.PALETTE_NAMES):
            swatch = AppKit.NSButton.alloc().initWithFrame_(((x, y), (_SWATCH, _SWATCH)))
            swatch.setBordered_(False)
            swatch.setTitle_("")
            swatch.setTag_(index)
            swatch.setTarget_(target)
            swatch.setAction_("pickColour:")
            swatch.setToolTip_(tr(name))
            swatch.setWantsLayer_(True)
            swatch.layer().setBackgroundColor_(annotate_mac.colour(index).CGColor())
            swatch.layer().setCornerRadius_(_SWATCH / 2)
            if glass:
                swatch.setIdentifier_(GLASS_SLOT_ID)
            bar.addSubview_(swatch)
            swatches.append(swatch)
            x += _SWATCH + _SWATCH_GAP
        line = AppKit.NSBox.alloc().initWithFrame_(((x + 2, pad + 6), (1, _STYLE_ROW - 12)))
        line.setBoxType_(AppKit.NSBoxSeparator)
        bar.addSubview_(line)
        x += 12.0
        widths = []
        for index, (name, stroke) in enumerate(zip(annotate_mac.WIDTH_NAMES, annotate_mac.STROKES)):
            button = AppKit.NSButton.alloc().initWithFrame_(((x, pad + 3), (_WIDTH_BUTTON, _STYLE_ROW - 6)))
            button.setBordered_(False)
            button.setTitle_("")
            button.setImage_(_dot(min(4.0 + stroke * 1.2, 14.0), template=glass))
            button.setImagePosition_(AppKit.NSImageOnly)
            if glass:
                button.setIdentifier_(GLASS_SLOT_ID)
                button.setContentTintColor_(AppKit.NSColor.labelColor())
            button.setTag_(index)
            button.setTarget_(target)
            button.setAction_("pickWidth:")
            button.setToolTip_(tr(name))
            bar.addSubview_(button)
            widths.append(button)
            x += _WIDTH_BUTTON + 4.0
        return swatches, widths

    def _make_style_strip(target):
        """Nativo (item 7): the colour/width row on its own glass strip, the capsule's material and
        radius, hidden until the colour dot opens it. Returns (strip, swatches, widths)."""
        pad = float(GLASS_STYLE_PAD)
        strip = AppKit.NSVisualEffectView.alloc().initWithFrame_(((0, 0), (10, _STYLE_ROW + 2 * pad)))
        strip.setMaterial_(AppKit.NSVisualEffectMaterialPopover)
        strip.setBlendingMode_(AppKit.NSVisualEffectBlendingModeWithinWindow)
        strip.setState_(AppKit.NSVisualEffectStateActive)
        strip.setWantsLayer_(True)
        strip.layer().setCornerRadius_(float(GLASS_BAR_RADIUS))
        strip.layer().setMasksToBounds_(True)
        strip.setIdentifier_("beamer.capture.style-strip")
        swatches, widths = _style_row(strip, target, pad, glass=True)
        last = widths[-1].frame()
        # the same 8 + pad at the right as the row keeps at its left
        strip.setFrameSize_((last.origin.x + last.size.width + pad + 8.0, _STYLE_ROW + 2 * pad))
        strip.setHidden_(True)
        return strip, swatches, widths

    def mark_swatch(swatch, on):
        """The colour in use has a white ring (Nativo: the label colour, seen on the light glass
        too); the others a faint grey one."""
        layer = swatch.layer()
        layer.setBorderWidth_(2.5 if on else 1.0)
        if not on:
            layer.setBorderColor_(AppKit.NSColor.colorWithCalibratedWhite_alpha_(0.6, 0.6).CGColor())
        elif swatch.identifier() == GLASS_SLOT_ID:
            # a layer colour is fixed: resolve the dynamic label colour in the swatch's appearance
            resolved = []
            swatch.effectiveAppearance().performAsCurrentDrawingAppearance_(
                lambda: resolved.append(AppKit.NSColor.labelColor().CGColor()))
            layer.setBorderColor_(resolved[0] if resolved else AppKit.NSColor.labelColor().CGColor())
        else:
            layer.setBorderColor_(AppKit.NSColor.whiteColor().CGColor())

    _MODE_ACTIONS = {"area": "modeArea:", "window": "modeWindow:", "screen": "modeScreen:", "text": "modeText:"}

    class CaptureWindow(AppKit.NSWindow):
        """Borderless and above everything, but still able to take Escape."""

        def canBecomeKeyWindow(self):
            return True

        def canBecomeMainWindow(self):
            return False

    class FreezeView(AppKit.NSView):
        """One display's frozen frame, dimmed, with the selection (or the window under the pointer)
        cut out of the dim. The display the pointer was on also carries the mode bar on top."""

        def initWithFrame_image_owner_(self, frame, image, owner):
            self = objc.super(FreezeView, self).initWithFrame_(frame)
            if self is None:
                return None
            self.image = image
            self.owner = owner
            self.selection = None
            self.hover = None  # the window under the pointer, in window mode
            self.windows = []
            self.drag = None  # (part, point where the drag began, selection then)
            self.result_bar = None
            self.style_bar = None   # Nativo: the folded colour/width strip (item 7)
            self.result_buttons = {}
            self.swatches = []
            self.width_buttons = []
            self.mode_bar = None
            self.mode_buttons = {}
            self.shapes = []  # what is drawn on this display, in view points (annotate_mac)
            self.drawing = None  # the shape under the pointer while it is being drawn
            self.entry = None  # (text field, shape) while a text is being typed
            self.frame_cg = None  # the frozen frame as a CGImage, read once
            self.addTrackingArea_(AppKit.NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
                AppKit.NSZeroRect,
                AppKit.NSTrackingMouseMoved | AppKit.NSTrackingMouseEnteredAndExited | AppKit.NSTrackingActiveAlways | AppKit.NSTrackingInVisibleRect,
                self, None))
            return self

        def acceptsFirstResponder(self):
            return True

        def acceptsFirstMouse_(self, _event):
            return True

        @objc.python_method
        def _point(self, event):
            """The pointer in view points, kept on this display."""
            point = self.convertPoint_fromView_(event.locationInWindow(), None)
            size = self.bounds().size
            return min(max(point.x, 0), size.width), min(max(point.y, 0), size.height)

        @objc.python_method
        def _whole(self):
            size = self.bounds().size
            return 0.0, 0.0, size.width, size.height

        @objc.python_method
        def _over_bar(self, point):
            return any(bar is not None and not bar.isHidden() and AppKit.NSPointInRect(point, bar.frame())
                       for bar in (self.mode_bar, self.result_bar, self.style_bar))

        # -- the mouse ---------------------------------------------------------------------------

        @objc.python_method
        def _action(self, point):
            """(what a press at `point` does, the selection's part there): annotate_mac.press_action."""
            if self.selection is None:
                return "new", None
            part = hit_test(self.selection, point)
            return annotate_mac.press_action(self.owner.tool, part, annotate_mac.inside(self.selection, point)), part

        def mouseMoved_(self, event):
            if self.drag is not None or self.drawing is not None:
                return
            point = self._point(event)
            if self._over_bar(point):
                AppKit.NSCursor.arrowCursor().set()
                return
            action, part = self._action(point)
            if action == "draw":
                (AppKit.NSCursor.IBeamCursor() if self.owner.tool == "text" else AppKit.NSCursor.crosshairCursor()).set()
                return
            if action == "ignore":
                AppKit.NSCursor.arrowCursor().set()
                return
            if part is None and self.owner.mode == "window":
                hover = window_at(self.windows, point)
                if hover != self.hover:
                    self.hover = hover
                    self.setNeedsDisplay_(True)
                AppKit.NSCursor.pointingHandCursor().set() if hover else AppKit.NSCursor.arrowCursor().set()
                return
            _cursor_for(part).set()

        def mouseExited_(self, _event):
            if self.hover is not None:
                self.hover = None
                self.setNeedsDisplay_(True)

        def mouseDown_(self, event):
            self.commit_text()
            point = self._point(event)
            action, part = self._action(point)
            if action == "ignore":
                return
            if action == "draw":
                if self.owner.tool == "dropper":
                    self.owner.pick_colour(self, point)
                elif self.owner.tool == "text":
                    self._begin_text(point)
                else:
                    self.drawing = annotate_mac.new_shape(self.owner.tool, point, self.owner.colour, self.owner.width)
                return
            if action == "move" and event.clickCount() == 2:
                self.owner.close()
                return
            if action in ("move", "resize"):
                self.drag = (part, point, self.selection)
                self._hide_result_bar()
                return
            self.owner.started(self)
            self.selection = None
            self.shapes = []  # a new selection starts a new drawing
            mode = self.owner.mode
            if mode == "screen":
                self.select(self._whole())
            elif mode == "window":
                picked = window_at(self.windows, point)
                if picked is not None:
                    self.select(picked)
            else:
                self.drag = ("new", point, None)
            self.setNeedsDisplay_(True)

        def mouseDragged_(self, event):
            if self.drawing is not None:
                shift = bool(event.modifierFlags() & AppKit.NSEventModifierFlagShift)
                annotate_mac.drag_shape(self.drawing, annotate_mac.clamp(self._point(event), self.selection), shift)
                self.setNeedsDisplay_(True)
                return
            if self.drag is None:
                return
            part, origin, before = self.drag
            point = self._point(event)
            if part == "new":
                self.selection = selection_rect(origin, point)
            else:
                size = self.bounds().size
                self.selection = adjust_selection(before, part, origin, point, (size.width, size.height))
            self.setNeedsDisplay_(True)

        def mouseUp_(self, event):
            if self.drawing is not None:
                self.mouseDragged_(event)
                shape, self.drawing = self.drawing, None
                if annotate_mac.shape_valid(shape):
                    if shape["kind"] != "pixelate" or self.owner.pixelate(self, shape):
                        self.shapes.append(shape)
                        self.owner.annotated(self)
                self.setNeedsDisplay_(True)
                return
            if self.drag is None:
                return
            self.mouseDragged_(event)
            self.drag = None
            selection, self.selection = self.selection, None
            if selection is not None and min(selection[2], selection[3]) >= MIN_SELECTION:
                self.select(selection)
            self.setNeedsDisplay_(True)
            if self.window() is not None:
                self.mouseMoved_(event)

        def rightMouseDown_(self, _event):
            self.owner.close()

        def keyDown_(self, event):
            code = event.keyCode()
            command = event.modifierFlags() & AppKit.NSEventModifierFlagCommand
            if code == _ESCAPE:
                self.owner.close()
            elif self.selection is not None and code in _RETURN_KEYS:
                self.owner.copy_again()
            elif self.selection is not None and command and event.charactersIgnoringModifiers() == "c":
                self.owner.selected(self)
                self.owner.close()
            elif not self.performKeyEquivalent_(event):
                objc.super(FreezeView, self).keyDown_(event)

        def performKeyEquivalent_(self, event):
            """Cmd+Z undoes a drawing and Cmd+S saves, before the app's menu sees them; not while a
            text is being typed (Cmd+Z there is the field's)."""
            if self.selection is None or self.entry is not None:
                return False
            if not event.modifierFlags() & AppKit.NSEventModifierFlagCommand:
                return False
            key = event.charactersIgnoringModifiers()
            if key == "z":
                self.owner.undo(self)
                return True
            if key == "s":
                self.owner.save(self)
                return True
            return False

        def cancelOperation_(self, _sender):
            self.owner.close()

        # -- the text tool -----------------------------------------------------------------------

        @objc.python_method
        def _begin_text(self, point):
            shape = annotate_mac.new_shape("text", point, self.owner.colour, self.owner.width)
            field = annotate_mac.text_field(point, self.selection, self.owner.width, self.owner.colour, self)
            self.addSubview_(field)
            self.entry = (field, shape)
            self.window().makeFirstResponder_(field)

        @objc.python_method
        def commit_text(self, keep=True):
            """The line being typed becomes a text shape (dropped when empty or `keep` is False)."""
            if self.entry is None:
                return
            (field, shape), self.entry = self.entry, None
            text = field.stringValue() or ""
            frame = field.frame()
            box = (frame.origin.x, frame.origin.y, frame.size.width, frame.size.height)
            field.setDelegate_(None)
            field.removeFromSuperview()
            if self.window() is not None:
                self.window().makeFirstResponder_(self)
            if keep and text.strip():
                shape["text"] = text
                shape["points"] = [annotate_mac.text_origin(box, annotate_mac.line_height(shape["width"]))]
                self.shapes.append(shape)
                self.owner.annotated(self)
            self.setNeedsDisplay_(True)

        def control_textView_doCommandBySelector_(self, _control, _text_view, selector):
            if selector == "insertNewline:":
                self.commit_text()
                return True
            if selector == "cancelOperation:":
                self.commit_text(keep=False)
                return True
            return False

        def controlTextDidEndEditing_(self, _notification):
            self.commit_text()

        # -- the bars ----------------------------------------------------------------------------

        def modeArea_(self, _sender):
            self.owner.set_mode("area", self)

        def modeWindow_(self, _sender):
            self.owner.set_mode("window", self)

        def modeScreen_(self, _sender):
            self.owner.set_mode("screen", self)

        def modeText_(self, _sender):
            self.owner.set_mode("text", self)

        def toolRect_(self, _sender):
            self._tool("rect")

        def toolEllipse_(self, _sender):
            self._tool("ellipse")

        def toolLine_(self, _sender):
            self._tool("line")

        def toolArrow_(self, _sender):
            self._tool("arrow")

        def toolPen_(self, _sender):
            self._tool("pen")

        def toolPixelate_(self, _sender):
            self._tool("pixelate")

        def toolText_(self, _sender):
            self._tool("text")

        def toolDropper_(self, _sender):
            self._tool("dropper")

        @objc.python_method
        def _tool(self, name):
            self.commit_text()
            self.owner.set_tool(name)
            self.mark_style()

        def pickColour_(self, sender):
            self.owner.colour = int(sender.tag())
            self._restyle_entry()
            self.mark_style()
            self._fold_style()   # Nativo: picking a colour folds the strip again (mockup)

        def pickWidth_(self, sender):
            self.owner.width = int(sender.tag())
            self._restyle_entry()
            self.mark_style()

        @objc.python_method
        def _restyle_entry(self):
            """A colour or width picked while typing applies to the text being typed."""
            if self.entry is None:
                return
            field, shape = self.entry
            shape["colour"], shape["width"] = self.owner.colour, self.owner.width
            attributes = annotate_mac.text_attributes(shape["width"], shape["colour"])
            field.setFont_(attributes[AppKit.NSFontAttributeName])
            field.setTextColor_(attributes[AppKit.NSForegroundColorAttributeName])
            # A bigger size grows the field about its middle, or the line is cut.
            frame = field.frame()
            middle = (frame.origin.x, frame.origin.y + frame.size.height / 2)
            x, y, width, height = annotate_mac.field_frame(
                middle, self.selection, annotate_mac.line_height(shape["width"]))
            field.setFrame_(((x, y), (width, height)))
            self.window().makeFirstResponder_(field)

        def barUndo_(self, _sender):
            if self.entry is not None:  # undo while typing drops the line being typed, nothing more
                self.commit_text(keep=False)
                return
            self.owner.undo(self)

        def barText_(self, _sender):
            self.commit_text()
            self.owner.read_text(self)

        def barPin_(self, _sender):
            self.commit_text()
            self.owner.pin(self)

        def barSave_(self, _sender):
            self.commit_text()
            self.owner.save(self)

        def barOk_(self, _sender):
            self.commit_text()
            self.owner.copy_again()

        def barClose_(self, _sender):
            self.owner.close()

        def hudCapture_(self, _sender):
            """Nativo HUD "Capture": closes like OK with a selection, else takes the whole display."""
            kind, rect = hud_capture_target(self.selection, self._whole())
            if kind == "done":
                self.barOk_(None)
            else:
                self.owner.started(self)
                self.select(rect)

        def hudOptions_(self, sender):
            """Nativo HUD "Options": the selection's actions of the Markup bar (save to the Desktop,
            pin, read text), greyed out without a selection."""
            menu = self.options_menu()
            holder = sender.superview() if sender is not None and sender.superview() is not None else self
            menu.popUpMenuPositioningItem_atLocation_inView_(None, (0, holder.bounds().size.height + 4), holder)

        @objc.python_method
        def options_menu(self):
            """The Options menu (`hud_options_items`), targeting this view; built apart so a test can
            read it without the modal pop-up."""
            menu = AppKit.NSMenu.alloc().initWithTitle_("")
            menu.setAutoenablesItems_(False)
            for title, action, enabled in hud_options_items(self.selection is not None):
                item = menu.addItemWithTitle_action_keyEquivalent_(title, action, "")
                item.setTarget_(self)
                item.setEnabled_(enabled)
            return menu

        @objc.python_method
        def mark_style(self):
            """The tool, colour and width in use are marked; undo is greyed out with nothing to undo."""
            for name, action in _TOOL_ACTIONS.items():
                if action in self.result_buttons:
                    mark_button(self.result_buttons[action], name == self.owner.tool)
            for index, swatch in enumerate(self.swatches):
                mark_swatch(swatch, index == self.owner.colour)
            for index, button in enumerate(self.width_buttons):
                mark_button(button, index == self.owner.width)
            dot = self.result_buttons.get(GLASS_COLOUR_ACTION)
            if dot is not None:   # Nativo: the folded dot shows the colour in use
                dot.layer().setBackgroundColor_(annotate_mac.colour(self.owner.colour).CGColor())
            undo =self.result_buttons.get("barUndo:")
            if undo is not None:
                undo.setEnabled_(bool(self.shapes))
                undo.setAlphaValue_(1.0 if self.shapes else 0.4)

        @objc.python_method
        def show_mode_bar(self, mode):
            if self.mode_bar is None:
                import nativo_mac
                # Nativo: o HUD ⇧⌘5 do mockup (fecha, 4 modos, Opcoes, Capturar), embaixo e centrado;
                # sem a flag, a barra de sempre no topo.
                hud = nativo_mac.enabled()
                if hud:
                    self.mode_bar, self.mode_buttons = _make_hud_bar(self, _hud_specs())
                else:
                    self.mode_bar, self.mode_buttons = _make_bar(self, _mode_specs())
                self.addSubview_(self.mode_bar)
                bar, bounds = self.mode_bar.frame().size, self.bounds().size
                self.mode_bar.setFrameOrigin_(hud_origin((bar.width, bar.height), (bounds.width, bounds.height))
                                              if hud else
                                              mode_bar_origin((bar.width, bar.height), (bounds.width, bounds.height)))
            for name, action in _MODE_ACTIONS.items():
                mark_button(self.mode_buttons[action], name == mode)

        @objc.python_method
        def select(self, selection):
            """A finished selection: the owner copies it (or reads it); the result bar comes up."""
            self.selection = selection
            self.hover = None
            self.setNeedsDisplay_(True)
            if self.owner.selected(self):
                self._show_result_bar()

        @objc.python_method
        def _show_result_bar(self):
            if self.result_bar is None:
                import nativo_mac
                if nativo_mac.enabled():
                    # Item 7: the capsule alone (40 high, the colour folded into its dot); the
                    # colour/width row is its own glass strip, hidden until the dot is clicked.
                    self.result_bar, self.result_buttons = _make_bar(self, _result_specs(True), glass=True)
                    self.style_bar, self.swatches, self.width_buttons = _make_style_strip(self)
                    self.addSubview_(self.result_bar)
                    self.addSubview_(self.style_bar)
                else:
                    self.result_bar, self.result_buttons = _make_bar(self, _result_specs(), footer=_STYLE_ROW)
                    self.swatches, self.width_buttons = _style_row(self.result_bar, self, 6.0)
                    self.addSubview_(self.result_bar)
            self.mark_style()
            bar, bounds = self.result_bar.frame().size, self.bounds().size
            # Alinhamento 22/11: Marcação centrada na seleção, 16 pt acima (nativo_layout), sem cobrir
            # a barra de modos (fica sempre visível a 44 pt do topo).
            avoid = None
            if self.mode_bar is not None and not self.mode_bar.isHidden():
                f = self.mode_bar.frame()
                avoid = (f.origin.x, f.origin.y, f.size.width, f.size.height)
            self.result_bar.setFrameOrigin_(nativo_layout.markup_bar_origin(
                self.selection, (bar.width, bar.height), (bounds.width, bounds.height), avoid=avoid))
            self.result_bar.setHidden_(False)
            self._fold_style()

        @objc.python_method
        def _hide_result_bar(self):
            if self.result_bar is not None:
                self.result_bar.setHidden_(True)
            self._fold_style()

        @objc.python_method
        def _fold_style(self):
            if self.style_bar is not None:
                self.style_bar.setHidden_(True)

        def barColour_(self, _sender):
            """Nativo: the colour dot opens (or folds) the colour/width strip, under the capsule."""
            if self.style_bar is None or self.result_bar is None:
                return
            if not self.style_bar.isHidden():
                self._fold_style()
                return
            f, size, bounds = self.result_bar.frame(), self.style_bar.frame().size, self.bounds().size
            self.style_bar.setFrameOrigin_(style_pop_origin(
                (f.origin.x, f.origin.y, f.size.width, f.size.height), (size.width, size.height),
                (bounds.width, bounds.height)))
            self.style_bar.setHidden_(False)

        @objc.python_method
        def clear(self):
            self.commit_text(keep=False)
            self.selection = None
            self.hover = None
            self.drag = None
            self.shapes = []
            self.drawing = None
            self._hide_result_bar()
            self.setNeedsDisplay_(True)

        # -- drawing -----------------------------------------------------------------------------

        def drawRect_(self, _rect):
            bounds = self.bounds()
            self.image.drawInRect_fromRect_operation_fraction_(
                bounds, AppKit.NSZeroRect, AppKit.NSCompositingOperationCopy, 1.0)
            shown = self.selection or self.hover
            dim = AppKit.NSBezierPath.bezierPathWithRect_(bounds)
            if shown is not None:
                dim.appendBezierPathWithRect_((shown[:2], shown[2:]))
                dim.setWindingRule_(AppKit.NSWindingRuleEvenOdd)
            AppKit.NSColor.colorWithCalibratedWhite_alpha_(0.0, 0.4).set()
            dim.fill()
            if shown is None:
                return
            x, y, width, height = shown
            accent = AppKit.NSColor.controlAccentColor()
            accent.set()
            edge = AppKit.NSBezierPath.bezierPathWithRect_(((x, y), (width, height)))
            edge.setLineWidth_(2.0 if self.selection is None else 1.5)
            edge.stroke()
            if self.selection is None:
                return
            drawn = self.shapes + ([self.drawing] if self.drawing is not None else [])
            if drawn:
                AppKit.NSGraphicsContext.saveGraphicsState()
                AppKit.NSBezierPath.clipRect_(((x, y), (width, height)))
                annotate_mac.draw_shapes(drawn)
                AppKit.NSGraphicsContext.restoreGraphicsState()
                accent.set()
            if self.drag is None or self.drag[0] != "new":
                for hx in (x, x + width / 2, x + width):
                    for hy in (y, y + height / 2, y + height):
                        if hx == x + width / 2 and hy == y + height / 2:
                            continue
                        dot = AppKit.NSBezierPath.bezierPathWithOvalInRect_(((hx - 3.5, hy - 3.5), (7, 7)))
                        AppKit.NSColor.whiteColor().set()
                        dot.fill()
                        accent.set()
                        dot.setLineWidth_(1.5)
                        dot.stroke()
            self._draw_size(x, y, width, height)

        @objc.python_method
        def _draw_size(self, x, y, width, height):
            """The selection's size in pixels, in a pill flush with its right edge, 8 pt below
            (inside when there is no room below): alinhamento 22/11, `nativo_layout.size_label_origin`."""
            scale = self.window().backingScaleFactor() if self.window() is not None else 1.0
            label = AppKit.NSString.stringWithString_(
                f"{int(round(width * scale))} × {int(round(height * scale))}")
            attributes = {AppKit.NSFontAttributeName: AppKit.NSFont.monospacedDigitSystemFontOfSize_weight_(11, 0.0),
                          AppKit.NSForegroundColorAttributeName: AppKit.NSColor.whiteColor()}
            text = label.sizeWithAttributes_(attributes)
            pill_w, pill_h = text.width + 12, text.height + 4
            bounds = self.bounds().size
            avoid = None
            if self.result_bar is not None and not self.result_bar.isHidden():
                f = self.result_bar.frame()
                avoid = (f.origin.x, f.origin.y, f.size.width, f.size.height)
            left, bottom = nativo_layout.size_label_origin((x, y, width, height), (pill_w, pill_h),
                                                           (bounds.width, bounds.height), avoid=avoid)
            AppKit.NSColor.colorWithCalibratedWhite_alpha_(0.0, 0.7).set()
            AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((left, bottom), (pill_w, pill_h)), 5, 5).fill()
            label.drawAtPoint_withAttributes_((left + 6, bottom + 2), attributes)

    class CaptureTarget(AppKit.NSObject):
        def initWithCapture_(self, capture):
            self = objc.super(CaptureTarget, self).init()
            if self is None:
                return None
            self.capture = capture
            return self

        def clicked_(self, _sender):
            """Either click freezes the screens at once; the mode is picked on the bar at the top."""
            self.capture.start()

    def _button(title, action, target, frame, key="", modifiers=0):
        button = AppKit.NSButton.alloc().initWithFrame_(frame)
        button.setTitle_(title)
        button.setBezelStyle_(AppKit.NSBezelStyleRounded)
        button.setTarget_(target)
        button.setAction_(action)
        button.setKeyEquivalent_(key)
        button.setKeyEquivalentModifierMask_(modifiers)
        return button

    class OcrPanel(AppKit.NSObject):
        """The read-text window: the capture on the left, its text on the right (editable), the
        language below. The text is on the clipboard as soon as it is read; Copy (Cmd-Return) puts
        the edited text there and closes, Close (Esc) just closes."""

        def initWithCapture_png_choice_(self, capture, png, choice):
            self = objc.super(OcrPanel, self).init()
            if self is None:
                return None
            self.capture = capture
            self.png = png
            self.choice = choice
            self.generation = 0
            self.closed = False
            self.versions = {}
            self.previous_app = None
            data = AppKit.NSData.dataWithBytes_length_(png, len(png))
            image = AppKit.NSImage.alloc().initWithData_(data)
            rep = image.representations()[0] if image is not None and image.representations() else None
            scale = AppKit.NSScreen.mainScreen().backingScaleFactor() if AppKit.NSScreen.mainScreen() else 1.0
            pixels = (rep.pixelsWide(), rep.pixelsHigh()) if rep is not None else (0, 0)
            points = (pixels[0] / scale, pixels[1] / scale)
            if image is not None and points[0] > 0:
                image.setSize_(points)
            content, image_rect, text_rect = ocr_layout(points)

            window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                ((0, 0), content),
                AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable,
                AppKit.NSBackingStoreBuffered, False)
            window.setReleasedWhenClosed_(False)
            window.setTitle_(tr("Text in the capture"))
            window.setDelegate_(self)
            window.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorMoveToActiveSpace)
            view = window.contentView()

            picture = AppKit.NSImageView.alloc().initWithFrame_((image_rect[:2], image_rect[2:]))
            picture.setImageScaling_(AppKit.NSImageScaleProportionallyDown)
            picture.setImageFrameStyle_(AppKit.NSImageFrameGrayBezel)
            if image is not None:
                picture.setImage_(image)
            view.addSubview_(picture)

            scroll = AppKit.NSScrollView.alloc().initWithFrame_((text_rect[:2], text_rect[2:]))
            scroll.setHasVerticalScroller_(True)
            scroll.setBorderType_(AppKit.NSBezelBorder)
            size = scroll.contentSize()
            text = AppKit.NSTextView.alloc().initWithFrame_(((0, 0), size))
            text.setMinSize_((0, size.height))
            text.setMaxSize_((1.0e7, 1.0e7))
            text.setVerticallyResizable_(True)
            text.setHorizontallyResizable_(False)
            text.setAutoresizingMask_(AppKit.NSViewWidthSizable)
            text.textContainer().setContainerSize_((size.width, 1.0e7))
            text.textContainer().setWidthTracksTextView_(True)
            text.setRichText_(False)
            text.setAllowsUndo_(True)
            text.setFont_(AppKit.NSFont.systemFontOfSize_(13))
            for off in ("setAutomaticQuoteSubstitutionEnabled_", "setAutomaticDashSubstitutionEnabled_",
                        "setAutomaticTextReplacementEnabled_", "setAutomaticSpellingCorrectionEnabled_"):
                getattr(text, off)(False)
            scroll.setDocumentView_(text)
            view.addSubview_(scroll)
            self.text = text

            margin, row = OCR_MARGIN, OCR_ROW
            y = (row - 28) / 2
            label = AppKit.NSTextField.labelWithString_(tr("Translate to"))
            label.sizeToFit()
            label_w = label.frame().size.width
            label.setFrameOrigin_((margin, y + 6))
            view.addSubview_(label)
            popup = AppKit.NSPopUpButton.alloc().initWithFrame_pullsDown_(
                ((margin + label_w + 6, y + 1), (150, 26)), False)
            for code, name in TRANSLATE_CHOICES:
                popup.addItemWithTitle_(tr(name))
                popup.lastItem().setRepresentedObject_(code)
            codes = [code for code, _name in TRANSLATE_CHOICES]
            popup.selectItemAtIndex_(codes.index(choice) if choice in codes else 0)
            popup.setTarget_(self)
            popup.setAction_("translateChanged:")
            view.addSubview_(popup)
            self.popup = popup

            button_w = 96
            copy = _button(tr("Copy"), "copyText:", self,
                           ((content[0] - margin - button_w, y), (button_w, 28)),
                           "\r", AppKit.NSEventModifierFlagCommand)
            copy.setToolTip_(tr("Copy the text and close (⌘↩)"))
            close = _button(tr("Close"), "closePanel:", self,
                            ((content[0] - margin - button_w * 2 - 8, y), (button_w, 28)), "\x1b")
            view.addSubview_(copy)
            view.addSubview_(close)
            status_x = margin + label_w + 6 + 150 + 12
            status = AppKit.NSTextField.labelWithString_("")
            status.setTextColor_(AppKit.NSColor.secondaryLabelColor())
            status.setLineBreakMode_(AppKit.NSLineBreakByTruncatingTail)
            status.setFrame_(((status_x, y + 6), (max(content[0] - margin - button_w * 2 - 16 - status_x, 40), 17)))
            view.addSubview_(status)
            self.status = status

            self.window = window
            window.center()
            AppKit.NSApp.activateIgnoringOtherApps_(True)
            window.makeKeyAndOrderFront_(None)
            window.makeFirstResponder_(text)
            return self

        @objc.python_method
        def reading(self):
            """A new read starts; its number lets a late answer from an older read be dropped."""
            self.generation += 1
            self.versions = {}
            self.say(tr("Reading the text…"))
            return self.generation

        @objc.python_method
        def say(self, message):
            self.status.setStringValue_(message)
            self.status.setToolTip_(message)

        @objc.python_method
        def show(self, generation, lines):
            """The read text, as read; translated next when a language is picked."""
            if self.closed or generation != self.generation:
                return
            if lines is None:
                self.say(tr("Could not read text from the selection."))
                return
            text = "\n".join(lines).strip()
            self.versions = {"": text}
            if not text:
                self.text.setString_("")
                self.say(tr("No text found in the selection."))
                return
            self.pick(self.choice)

        @objc.python_method
        def pick(self, code):
            """Show the text in `code` ("" for as read): at once if it is known, else translated."""
            if "" not in self.versions:
                return
            if code in self.versions:
                self.text.setString_(self.versions[code])
                copied = self.capture.put_text(self.versions[code])
                self.say(tr("Copied to the clipboard.") if copied else "")
                return
            self.text.setString_(self.versions[""])
            self.capture.translate(self, code)

        def translateChanged_(self, sender):
            code = sender.selectedItem().representedObject() if sender.selectedItem() else ""
            self.choice = str(code)
            self.capture.translate_choice = self.choice
            self.pick(self.choice)

        def copyText_(self, _sender):
            self.capture.copy_text(str(self.text.string()))
            self.window.performClose_(None)

        def closePanel_(self, _sender):
            self.window.performClose_(None)

        def windowWillClose_(self, _notification):
            if not self.closed:
                self.closed = True
                self.capture.ocr_closed(self)

    class Capture:
        """The capture item and the frozen-screen selection. On the main thread throughout,
        except the screencapture run and the OCR."""

        def __init__(self, logger, notify):
            self.logger = logger
            self.notify = notify
            self.busy = False
            self.windows = []
            self.views = {}
            self.directory = None
            self.previous_app = None
            self.mode = "area"
            self.last_png = None
            self.ocr_panel = None
            self.translate_choice = TRANSLATE_DEFAULT
            self.tool = None  # the drawing tool picked on the bar; none for each new capture
            self.colour = annotate_mac.DEFAULT_COLOUR  # colour and width carry over between captures
            self.width = annotate_mac.DEFAULT_WIDTH
            self.pins = []
            self.target = CaptureTarget.alloc().initWithCapture_(self)
            self.status_item = AppKit.NSStatusBar.systemStatusBar().statusItemWithLength_(
                AppKit.NSSquareStatusItemLength)
            self.status_item.setAutosaveName_("windowsos-capture")
            button = self.status_item.button()
            button.setImage_(_glyph())
            button.setToolTip_(tr("Capture the screen"))
            button.setTarget_(self.target)
            button.setAction_("clicked:")
            button.sendActionOn_(AppKit.NSEventMaskLeftMouseUp | AppKit.NSEventMaskRightMouseUp)
            self._warm_up()

        # -- capture ---------------------------------------------------------------------------

        def start(self):
            if self.busy:
                return
            self.busy = True
            self.mode = "area"
            self.last_png = None
            self.tool = None
            screens = list(AppKit.NSScreen.screens())
            active = Quartz.CGGetActiveDisplayList(32, None, None)
            order = list(active[1] or ()) if active and active[0] == 0 else []
            by_number = {_screen_number(screen): screen for screen in screens}
            ordered = [by_number[number] for number in order if number in by_number] or screens
            pointer = AppKit.NSEvent.mouseLocation()
            try:
                windows = _window_list()
            except Exception:
                self.logger.exception("capture: no window list; window mode will find nothing")
                windows = []
            directory = tempfile.mkdtemp(prefix="windowsos-captura-")
            os.chmod(directory, 0o700)
            self.directory = directory
            self.logger.info("capture: grabbing %d display(s)", len(ordered))
            threading.Thread(target=self._grab, args=(ordered, pointer, windows, directory),
                             name="WindowsOS capture", daemon=True).start()

        def _grab(self, screens, pointer, windows, directory):
            paths = run_capture(directory, len(screens))
            schedule_on_main(lambda: self._grabbed(screens, pointer, windows, paths))

        def _grabbed(self, screens, pointer, windows, paths):
            if paths is None:
                self._done()
                if Quartz.CGPreflightScreenCaptureAccess():
                    self.logger.warning("capture: screencapture failed with Screen Recording allowed")
                else:
                    self._no_permission()
                return
            try:
                images = []
                for path in paths:
                    cg = _cg_image(path)
                    images.append((path, (Quartz.CGImageGetWidth(cg), Quartz.CGImageGetHeight(cg)) if cg else (0, 0)))
                keys = [(_screen_number(screen), _pixel_size(screen)) for screen in screens]
                matched = match_screens(keys, images)
                if len(matched) != len(screens):
                    self.logger.warning("capture: %d of %d displays matched a frame (%s vs %s)",
                                        len(matched), len(screens), keys, images)
                self.logger.info("capture: showing %d frozen display(s)", len(matched))
                self._freeze(screens, matched, pointer, windows)
            except Exception:
                self.logger.exception("capture failed")
                self.close()

        def _no_permission(self):
            self.logger.warning("capture: screencapture failed; asking for Screen Recording")
            try:
                Quartz.CGRequestScreenCaptureAccess()
            except Exception:
                self.logger.exception("CGRequestScreenCaptureAccess failed")
            self.notify(tr("Screen capture"),
                        tr("Allow BackOS in Screen & System Audio Recording, then capture again."))
            AppKit.NSWorkspace.sharedWorkspace().openURL_(AppKit.NSURL.URLWithString_(SCREEN_RECORDING_PANE))

        # -- frozen screens ----------------------------------------------------------------------

        def _freeze(self, screens, matched, pointer, windows):
            self.previous_app = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
            main_height = AppKit.NSScreen.screens()[0].frame().size.height
            home = None
            for screen in screens:
                path = matched.get(_screen_number(screen))
                if path is None:
                    continue
                image = AppKit.NSImage.alloc().initWithContentsOfFile_(path)
                frame = screen.frame()
                window = CaptureWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                    frame, AppKit.NSWindowStyleMaskBorderless, AppKit.NSBackingStoreBuffered, False)
                window.setReleasedWhenClosed_(False)
                window.setLevel_(AppKit.NSScreenSaverWindowLevel)
                window.setOpaque_(True)
                window.setHasShadow_(False)
                window.setHidesOnDeactivate_(False)
                window.setCollectionBehavior_(
                    AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
                    | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
                    | AppKit.NSWindowCollectionBehaviorIgnoresCycle
                    | AppKit.NSWindowCollectionBehaviorStationary)
                window.setFrame_display_(frame, False)
                view = FreezeView.alloc().initWithFrame_image_owner_(((0, 0), frame.size), image, self)
                view.windows = window_rects(
                    windows, (frame.origin.x, frame.origin.y, frame.size.width, frame.size.height), main_height)
                window.setContentView_(view)
                self.views[id(view)] = (view, path)
                self.windows.append(window)
                if home is None or AppKit.NSPointInRect(pointer, frame):
                    home = view
            if not self.windows:
                self._done()
                return
            home.show_mode_bar(self.mode)
            AppKit.NSApp.activateIgnoringOtherApps_(True)
            for window in self.windows:
                window.orderFrontRegardless()
            home.window().makeKeyAndOrderFront_(None)
            home.window().makeFirstResponder_(home)
            AppKit.NSCursor.crosshairCursor().set()

        def set_mode(self, mode, view):
            """A mode button on the top bar. Whole screen takes the display the bar is on at once."""
            self.mode = mode
            for other, _path in self.views.values():
                other.clear()
                if other.mode_bar is not None:
                    other.show_mode_bar(mode)
            view.window().makeFirstResponder_(view)
            if mode == "screen":
                view.select(view._whole())
            AppKit.NSCursor.arrowCursor().set() if mode == "window" else AppKit.NSCursor.crosshairCursor().set()

        def started(self, view):
            """A press on one display: the others drop their selection."""
            for other, _path in self.views.values():
                if other is not view:
                    other.clear()
            view.window().makeKeyWindow()
            view.window().makeFirstResponder_(view)

        def _frame(self, view):
            """The view's frozen frame as a CGImage, read from disk once per capture."""
            if view.frame_cg is None:
                path = self.views.get(id(view), (None, None))[1]
                if path:
                    view.frame_cg = _cg_image(path)
            return view.frame_cg

        def _crop(self, view, rect):
            """`rect` (view points) as (x, y, w, h) pixels of the frozen frame, or None."""
            cg = self._frame(view)
            if cg is None or rect is None:
                return None
            bounds = view.bounds().size
            return pixel_crop(rect, (bounds.width, bounds.height),
                              (Quartz.CGImageGetWidth(cg), Quartz.CGImageGetHeight(cg)))

        def _cut(self, view):
            """The view's selection as PNG bytes, as on the screen, without the drawings; or None."""
            crop = self._crop(view, view.selection)
            if crop is None:
                return None
            piece = Quartz.CGImageCreateWithImageInRect(self._frame(view), Quartz.CGRectMake(*crop))
            return _png(piece) if piece is not None else None

        def _composed(self, view):
            """The selection with the drawings on it, as PNG bytes; the plain cut when nothing is drawn."""
            if not view.shapes:
                return self._cut(view)
            crop = self._crop(view, view.selection)
            if crop is None:
                return None
            picture = annotate_mac.compose(self._frame(view), crop, view.selection, view.shapes)
            return _png(picture) if picture is not None else None

        def set_tool(self, name):
            """A tool button: picks the tool, or puts it down when it is the one in use."""
            self.tool = None if self.tool == name else name

        def annotated(self, view):
            """A drawing was added or taken away: the clipboard gets the capture as it now looks."""
            began = time.monotonic()
            try:
                png = self._composed(view)
            except Exception:
                self.logger.exception("capture: could not draw on the selection")
                png = None
            if png is not None:
                self.last_png = png
                self._deliver(png)
                self.logger.info("capture: %d drawings composed in %.0f ms", len(view.shapes),
                                 (time.monotonic() - began) * 1000)
            view.mark_style()

        def pick_colour(self, view, point):
            """The eyedropper: the colour of the frozen frame under `point` goes to the clipboard as
            `#RRGGBB` text and is named in a notice. The capture's PNG is back on OK or Enter."""
            cg = self._frame(view)
            size = view.bounds().size
            colour = annotate_mac.pick_colour(cg, point, (size.width, size.height)) if cg is not None else None
            if colour is None:
                return
            if self.put_text(colour):
                self.notify(tr("Colour copied"), colour)

        def undo(self, view):
            if view.shapes:
                view.shapes.pop()
                view.setNeedsDisplay_(True)
                self.annotated(view)

        def pixelate(self, view, shape):
            """Fills in a pixelate shape's blocks from the frozen frame. False if there is nothing there."""
            cg = self._frame(view)
            crop = self._crop(view, annotate_mac.shape_rect(shape))
            if cg is None or crop is None:
                return False
            block = annotate_mac.PIXEL_BLOCKS[shape["width"]] * Quartz.CGImageGetWidth(cg) / view.bounds().size.width
            shape["small"] = annotate_mac.pixelated(cg, crop, block)
            return shape["small"] is not None

        def pin(self, view):
            """The capture, drawings and all, floats over the screen where it was taken."""
            png = self._composed(view)
            if png is None or view.selection is None:
                return
            origin = view.window().frame().origin
            x, y, width, height = view.selection
            frame = ((origin.x + x, origin.y + y), (width, height))
            self.last_png = png
            self._deliver(png)
            self.close()
            try:
                panel = annotate_mac.pin(png, frame)
            except Exception:
                self.logger.exception("capture: could not pin the capture")
                return
            self.pins = [kept for kept in self.pins if kept.isVisible()] + ([panel] if panel is not None else [])

        def selected(self, view):
            """A selection was made or changed: it goes to the clipboard now. In read-text mode the text
            is read instead and the screens close. True while the screens stay up."""
            try:
                png = self._cut(view) if self.mode == "text" else self._composed(view)
            except Exception:
                self.logger.exception("capture: could not cut the selection")
                png = None
            if png is None:
                return False
            if self.mode == "text":
                self._start_ocr(png, self.close(reactivate=False))
                return False
            self.last_png = png
            self._deliver(png)
            return True

        def read_text(self, view):
            """The text under the selection, read from the frame itself: the drawings would only get in
            the way of the OCR."""
            png = self._cut(view)
            previous = self.close(reactivate=False)
            if png:
                self._start_ocr(png, previous)
            elif previous is not None:
                previous.activateWithOptions_(0)

        def save(self, view):
            png = self.last_png or self._composed(view)
            self.close()
            if not png:
                return
            desktop = os.path.expanduser("~/Desktop")
            try:
                name = save_name(tr("Capture"), datetime.datetime.now(), directory=desktop)
                with open(os.path.join(desktop, name), "wb") as handle:
                    handle.write(png)
                self.logger.info("capture: saved %d bytes to the Desktop", len(png))
                self.notify(tr("Screen capture"), tr("Saved to the Desktop."))
            except OSError:
                self.logger.exception("capture: could not save to the Desktop")

        def close(self, reactivate=True):
            """Esc, Done, Enter, a right click or a double click: the screens go; the clipboard keeps
            what was copied. The app that was in front comes back, unless the OCR window takes its
            place: then it is returned, for the OCR window to bring back when it closes."""
            for view, _path in list(self.views.values()):
                view.commit_text(keep=False)
            for window in self.windows:
                window.orderOut_(None)
                window.close()
            self.windows = []
            self.views = {}
            AppKit.NSCursor.arrowCursor().set()
            previous, self.previous_app = self.previous_app, None
            if previous is not None and reactivate:
                previous.activateWithOptions_(0)
            self._done()
            return previous

        def _done(self):
            directory, self.directory = self.directory, None
            if directory:
                shutil.rmtree(directory, ignore_errors=True)
            self.busy = False

        # -- results -----------------------------------------------------------------------------

        def _start_ocr(self, png, previous=None):
            """The OCR window opens at once with the capture, and the text is read into it."""
            old = self.ocr_panel
            if old is not None:
                previous = previous or old.previous_app
                old.previous_app = None
                old.window.performClose_(None)
            try:
                panel = OcrPanel.alloc().initWithCapture_png_choice_(self, png, self.translate_choice)
            except Exception:
                self.logger.exception("capture: could not open the OCR window")
                panel = None
            if panel is None:
                if previous is not None:
                    previous.activateWithOptions_(0)
                return
            panel.previous_app = previous
            self.ocr_panel = panel
            generation = panel.reading()
            threading.Thread(target=self._read_text, args=(panel, generation, png),
                             name="WindowsOS OCR", daemon=True).start()

        def _recognise(self, png):
            """Vision's accurate OCR of `png`, language detected; the lines, or None on failure."""
            import Vision
            languages, detect = ocr_languages("auto")
            request = Vision.VNRecognizeTextRequest.alloc().init()
            request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
            request.setUsesLanguageCorrection_(True)
            request.setRecognitionLanguages_(languages)
            if detect and request.respondsToSelector_("setAutomaticallyDetectsLanguage:"):
                request.setAutomaticallyDetectsLanguage_(True)
            # A Python dict reaches Vision as OC_PythonDictionary and is refused; an empty NSDictionary passes.
            handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(png, AppKit.NSDictionary.dictionary())
            ok, error = handler.performRequests_error_([request], None)
            if not ok:
                self.logger.warning("capture: OCR failed: %s", error)
                return None
            return [o.topCandidates_(1)[0].string() for o in (request.results() or [])]

        def _warm_up(self):
            """The first OCR after a new build compiles Vision's model for the Neural Engine, about
            30 s; doing it now, on a word drawn here, keeps that wait out of the first capture."""
            try:
                png = _word_png(OCR_WARM_WORD)
            except Exception:
                self.logger.exception("capture: no OCR warm-up")
                return

            def run():
                started = time.monotonic()
                try:
                    lines = self._recognise(png)
                    self.logger.info("capture: OCR warm-up took %.1f s (%s)", time.monotonic() - started, lines)
                except Exception:
                    self.logger.exception("capture: OCR warm-up failed")

            threading.Thread(target=run, name="WindowsOS OCR warm-up", daemon=True).start()

        def _read_text(self, panel, generation, png):
            """Vision OCR off the main thread; the text reaches the window from the main one."""
            started, lines = time.monotonic(), None
            try:
                lines = self._recognise(png)
            except Exception:
                self.logger.exception("capture: OCR failed")
            elapsed = time.monotonic() - started
            schedule_on_main(lambda: self._text_read(panel, generation, lines, elapsed))

        def _text_read(self, panel, generation, lines, took):
            if lines is None:
                self.logger.warning("capture: OCR read nothing (%.1f s)", took)
            else:
                self.logger.info("capture: OCR read %d lines (%d chars) in %.1f s",
                                 len(lines), sum(len(line) for line in lines), took)
            panel.show(generation, lines)

        # -- translation -------------------------------------------------------------------------

        def translate(self, panel, code):
            """The read text into `code`, by the windowsos-traduz helper on a worker thread."""
            path = translator_path(sys.executable)
            if path is None:
                panel.say(tr("Translation needs macOS 26 or later."))
                return
            panel.say(tr("Translating…"))
            generation, text = panel.generation, panel.versions[""]
            threading.Thread(target=self._run_translator, args=(panel, generation, code, text, path),
                             name="WindowsOS translate", daemon=True).start()

        def _run_translator(self, panel, generation, code, text, path):
            started = time.monotonic()
            try:
                done = subprocess.run([path, code], input=text.encode("utf-8"), capture_output=True,
                                      timeout=TRANSLATE_TIMEOUT_SECONDS)
                answer = translation_reply(done.stdout.decode("utf-8", "replace"))
                if done.returncode != 0:
                    answer = {"status": "error", "detail": done.stderr.decode("utf-8", "replace")[-300:]}
            except subprocess.TimeoutExpired:
                answer = {"status": "error", "detail": "timed out"}
            except OSError as error:
                answer = {"status": "error", "detail": str(error)}
            elapsed = time.monotonic() - started
            schedule_on_main(lambda: self._translated(panel, generation, code, answer, elapsed))

        def _translated(self, panel, generation, code, answer, took):
            status = answer["status"]
            self.logger.info("capture: translation to %s: %s from %s in %.1f s%s", code, status,
                             answer.get("source"), took,
                             f" ({answer['detail']})" if answer.get("detail") else "")
            if panel.closed or generation != panel.generation or panel.choice != code:
                return
            if status in ("ok", "same"):
                panel.versions[code] = answer["text"] if status == "ok" else panel.versions[""]
                panel.pick(code)
                if status == "ok":
                    language = AppKit.NSLocale.currentLocale().localizedStringForLanguageCode_(
                        answer.get("source") or "") or answer.get("source") or "?"
                    panel.say(tr("Translated from {language} and copied.").format(language=language))
                else:
                    panel.say(tr("The text is already in this language; copied."))
                return
            self.put_text(panel.versions[""])  # untranslated, the text as read is what gets copied
            panel.say({
                "not-installed": tr("This pair is not downloaded: System Settings > General > "
                                    "Language & Region > Translation Languages."),
                "unsupported": tr("Apple does not translate between these languages."),
                "unknown-source": tr("Could not tell which language the text is in."),
            }.get(status, tr("Could not translate the text.")))

        def copy_text(self, text):
            """Copy on the OCR window: the text as edited there."""
            if text.strip():
                self.put_text(text)

        def put_text(self, text):
            import clipboard_mac
            if clipboard_mac.set_contents(text, None):
                return True
            self.logger.warning("capture: the clipboard refused the OCR text")
            return False

        def ocr_closed(self, panel):
            if self.ocr_panel is panel:
                self.ocr_panel = None
            previous, panel.previous_app = getattr(panel, "previous_app", None), None
            if previous is not None:
                previous.activateWithOptions_(0)

        def copy_again(self):
            """The copy button: the selection is on the clipboard already; this puts it back if
            something else took its place, then closes."""
            if self.last_png is not None:
                self._deliver(self.last_png)
            self.close()

        def _deliver(self, png):
            import clipboard_mac
            if clipboard_mac.set_contents(None, png):
                self.logger.info("capture: %d bytes of PNG on the clipboard", len(png))
            else:
                self.logger.warning("capture: the clipboard refused the PNG")
