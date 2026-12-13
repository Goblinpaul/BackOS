"""Fonts, theme and accent for the nativo UI. Fonts come from the Windows install (never bundled)."""

from __future__ import annotations

import os
import re
import sys

from . import tokens

_loaded: dict = {}

# Fonts already on Windows 11. Loaded by path only when Qt does not list them (offscreen Qt sees
# no system fonts), so the build never ships them.
_SYSTEM_FONTS = ("SegUIVar.ttf", "SegoeIcons.ttf", "segmdl2.ttf", "segoeui.ttf")


def fonts_dir() -> str:
    return os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")


def init_fonts() -> dict:
    """Make the system text and icon fonts available. Returns {"text": family, "icons": family}."""
    if _loaded:
        return _loaded
    from PySide6.QtGui import QFontDatabase

    families = set(QFontDatabase.families())
    for name in _SYSTEM_FONTS:
        path = os.path.join(fonts_dir(), name)
        if os.path.exists(path):
            fid = QFontDatabase.addApplicationFont(path)
            if fid >= 0:
                families.update(QFontDatabase.applicationFontFamilies(fid))
    text = next((f for f in (tokens.FONT_TEXT, "Segoe UI Variable", tokens.FONT_FALLBACK) if f in families),
                tokens.FONT_FALLBACK)
    icons = next((f for f in (tokens.FONT_ICONS, tokens.FONT_ICONS_FALLBACK) if f in families), tokens.FONT_ICONS)
    _loaded.update(text=text, icons=icons, have_icons=icons in families)
    return _loaded


def font(size: int = tokens.FONT_SIZE, weight: str = "normal", display: bool = False):
    from PySide6.QtGui import QFont

    fam = init_fonts()["text"]
    if display and fam.startswith("Segoe UI Variable"):
        fam = tokens.FONT_DISPLAY if tokens.FONT_DISPLAY in _families() else fam
    f = QFont(fam)
    f.setPixelSize(size)
    f.setWeight({"normal": QFont.Weight.Normal, "medium": QFont.Weight.Medium, "semibold": QFont.Weight.DemiBold,
                 "bold": QFont.Weight.Bold}[weight])
    return f


def icon_font(size: int = 13):
    from PySide6.QtGui import QFont

    f = QFont(init_fonts()["icons"])
    f.setPixelSize(size)
    return f


def _families():
    from PySide6.QtGui import QFontDatabase

    return set(QFontDatabase.families())


_RGBA = re.compile(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([\d.]+)\s*\)")


def qcolor(value: str):
    from PySide6.QtGui import QColor

    m = _RGBA.fullmatch(value.strip())
    if m:
        r, g, b, a = m.groups()
        return QColor(int(r), int(g), int(b), round(float(a) * 255))
    return QColor(value)


def system_dark() -> bool:
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
        except OSError:
            pass
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication

        app = QGuiApplication.instance()
        if app is not None:
            return app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except Exception:
        pass
    return False


def system_accent() -> str | None:
    """The user's Windows accent (Personalization > Colors) as #rrggbb, or None."""
    if sys.platform != "win32":
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as key:
            abgr = winreg.QueryValueEx(key, "AccentColor")[0]
        return "#%02x%02x%02x" % (abgr & 0xFF, (abgr >> 8) & 0xFF, (abgr >> 16) & 0xFF)
    except (OSError, TypeError):
        return None


def accent_palette() -> list | None:
    """Windows' AccentPalette (Explorer\\Accent, 8 x RGBA: Light3, Light2, Light1, Accent, Dark1,
    Dark2, Dark3, -) as "#rrggbb", or None. The tones Settings itself paints with."""
    if sys.platform != "win32":
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent") as key:
            raw = winreg.QueryValueEx(key, "AccentPalette")[0]
        if not isinstance(raw, (bytes, bytearray)) or len(raw) < 32:
            return None
        return ["#%02x%02x%02x" % (raw[i], raw[i + 1], raw[i + 2]) for i in range(0, 32, 4)]
    except (OSError, TypeError, ValueError):
        return None


def transparency_enabled() -> bool:
    """Settings > Personalization > Colors > Transparency effects (EnableTransparency)."""
    if sys.platform != "win32":
        return True
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "EnableTransparency")[0] != 0
    except OSError:
        return True


def high_contrast() -> bool:
    """SystemParametersInfo(SPI_GETHIGHCONTRAST) & HCF_HIGHCONTRASTON. Read only."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class HIGHCONTRASTW(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwFlags", wintypes.DWORD),
                        ("lpszDefaultScheme", wintypes.LPWSTR)]

        hc = HIGHCONTRASTW()
        hc.cbSize = ctypes.sizeof(HIGHCONTRASTW)
        if ctypes.windll.user32.SystemParametersInfoW(0x0042, hc.cbSize, ctypes.byref(hc), 0):
            return bool(hc.dwFlags & 1)
    except Exception:
        pass
    return False


def system_hc_colors() -> dict:
    """ButtonFace/ButtonText/Highlight/HighlightText/HotTrack from GetSysColor ({} off Windows)."""
    if sys.platform != "win32":
        return {}
    try:
        import ctypes

        def c(i):
            v = ctypes.windll.user32.GetSysColor(i)
            return "#%02x%02x%02x" % (v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF)
        face, text = c(15), c(18)
        return dict(face=face, text=text, border=text, hi=c(13), hi_text=c(14), hot=c(26))
    except Exception:
        return {}


def material_mode() -> str:
    """"hc" (high contrast) > "solid" (transparency effects off) > "glass"."""
    if high_contrast():
        return "hc"
    return "glass" if transparency_enabled() else "solid"


def wants_dark(choice: str, system_is_dark: bool) -> bool:
    if choice == "dark":
        return True
    if choice == "light":
        return False
    return system_is_dark


def watch_system(callback) -> None:
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance()
    if app is not None and hasattr(app.styleHints(), "colorSchemeChanged"):
        app.styleHints().colorSchemeChanged.connect(lambda _s: callback())


def apply_caption(widget, p: dict) -> None:
    """Native Windows caption (min/max/close) follows the theme via DWM. Best effort."""
    try:
        import titlebar

        titlebar.apply_caption(int(widget.winId()), {"ground": p["win"], "ink_2": "#808080", "rule": "#808080"},
                               p["dark"])
    except Exception:
        pass
