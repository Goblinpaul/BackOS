import os
import sys
from pathlib import Path

from setuptools import setup


# py2app 0.28.10 probes even excluded Tk; block its optional import to keep builds headless.
sys.modules["_tkinter"] = None

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


VERSION = (Path(__file__).resolve().parent.parent / "VERSION").read_text().strip()
# Launch Services accepts only three integers in CFBundleShortVersionString, so a beta such as
# 1.5.0-beta.1 carries its release number there; the bundled VERSION file says beta to the user.
PLIST_VERSION = VERSION.split("-")[0]
BUILD = os.environ.get("BEAMER_BUILD", "1")


setup(
    name="BackOS",
    version=PLIST_VERSION,
    app=["kvm_bridge_app.py"],
    py_modules=[
        "bridge",
        "clipboard_mac",
        "config",
        "crossing",
        "desktop_mac",
        "dock_visibility",
        "diagram",
        "effects_overlay",
        "gestures",
        "hardware_mac",
        "ignored_titles",
        "identify_overlay",
        "input_injector_mac",
        "key_codes",
        "keyboard_layout",
        "link_state",
        "login_item",
        "machines",
        "machines_panel",
        "media_keys",
        "motion",
        "notices",
        "notch_beam",
        "notch_island",
        "pages",
        "pilha_mac",
        "pointer_hide",
        "previews",
        "no_unlock",
        "glass_tokens_mac",
        "nativo_layout",
        "nativo_mac",
        "qr",
        "screen_lock_mac",
        "screen_watch",
        "settings_store",
        "theme",
        "tokens",
        "wake",
        "widgets",
        "windows_input",
    ],
    # Native look (SPEC-NATIVO, 22/11): the system font (SF) and SF Symbols come from macOS, so
    # the bundle ships no font of its own (no Hanken Grotesk, no B612 Mono). The Fonts folder
    # stays, empty, for ATSApplicationFontsPath.
    data_files=[("Fonts", []), ("", ["../VERSION"]), ("backos", ["assets/backos/icon-1024.png"]), ("locales", [str(path) for path in Path(__file__).resolve().parent.parent.glob("locales/*.po")])],
    options={
        "py2app": {
            "argv_emulation": False,
            # AppKit owns every Mac view; py2app's unused Tk recipe creates a Tk interpreter.
            "excludes": ["tkinter", "_tkinter"],
            # PyNaCl (nacl) ships a compiled _sodium extension reached through cffi; naming both
            # packages keeps their data files and submodules in the bundle.
            "packages": ["rumps", "cffi", "nacl"],
            # python.org 3.14 ships Tcl/Tk 9.0 frameworks with static stub .a files that codesign
            # rejects; nothing in the app uses tkinter, so keep it (and the frameworks) out.
            "excludes": ["tkinter", "_tkinter"],
            # core/effects.py imports its fx_* modules by name at first use, which py2app's import
            # scan cannot see, so they are named here or the bundle ships without a single effect.
            # Other explicit imports supplement the dependency scan; naming core whole would ship
            # its tests and Qt-only capture/portable modules too.
            "includes": [
                "objc", "AppKit", "ApplicationServices", "Quartz", "UserNotifications", "Vision", "ScreenCaptureKit",
                "core.crash_log", "core.effects", "core.i18n", "core.timeline_model", "core.capture_history", "core.remote_windows", "core.locale", "core.idle_pointer", "core.ignored", "core.keytable", "core.link", "core.owner", "core.pairing",
                "core.peerlist", "core.protocol", "core.receiver", "core.return_edge", "core.settings_sync",
                "core.updates", "core.wol", "core.identify_screens", "core.home_key", "core.lock_all",
                "core.fx_ink", "core.fx_instrument", "core.fx_membrane", "core.fx_sparks", "core.fx_warp",
                "core.fx_light", "core.fx_material", "core.fx_folio", "core.fx_selvedge",
            ],
            "iconfile": "assets/backos/BackOS.icns",
            "plist": {
                "CFBundleDisplayName": "BackOS",
                "CFBundleIdentifier": "io.github.goblinpaul.backos",
                "CFBundleName": "BackOS",
                "CFBundleShortVersionString": PLIST_VERSION,
                "CFBundleVersion": BUILD,
                "LSMinimumSystemVersion": "13.0",
                "LSUIElement": False,
                "NSHighResolutionCapable": True,
                "NSPrincipalClass": "NSApplication",
                "ATSApplicationFontsPath": "Fonts",
                "NSHumanReadableCopyright": "Copyright 2026 Toby Kalkman",
                "NSLocalNetworkUsageDescription": "BackOS needs to reach your other computers on your local network to share keyboard and mouse input.",
                "CFBundleLocalizations": ["en", "it", "pt-BR"],
                "CFBundleDevelopmentRegion": "en_GB",
            },
        }
    },
)
