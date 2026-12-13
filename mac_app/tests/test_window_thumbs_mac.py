"""Fase 2 piece 6: window thumbnails (ScreenCaptureKit) behind cfg.window_switcher_thumbnails.

Fake SCK and fake Quartz; runs on any machine. The render test at the end needs AppKit (Mac).
"""

import dataclasses
import logging
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import window_switcher_mac as wsm
import window_thumbs_mac as wtm
from core.window_switcher import Window


class FakeSCK:
    """The four SCK classes the module uses. `answer=False` keeps the handlers instead of calling them."""

    def __init__(self, frames, answer=True, content_error=None, image_error=None, raise_on_content=False):
        self.frames = frames                # wid -> (width, height)
        self.answer = answer
        self.content_error = content_error
        self.image_error = image_error
        self.raise_on_content = raise_on_content
        self.content_asks = 0
        self.captures = []                  # (wid, width, height, shows_cursor)
        self.pending = []                   # handlers kept while answer is False
        sck = self

        class SCWindow:
            def __init__(self, wid, size):
                self._wid, self._size = wid, size

            def windowID(self):
                return self._wid

            def frame(self):
                return SimpleNamespace(size=SimpleNamespace(width=self._size[0], height=self._size[1]))

        class Content:
            def windows(self):
                return [SCWindow(wid, size) for wid, size in sck.frames.items()]

        class SCShareableContent:
            @staticmethod
            def getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(exclude, on_screen, handler):
                sck.content_asks += 1
                sck.on_screen_only = on_screen
                if sck.raise_on_content:
                    raise RuntimeError("SCK said no")
                call = lambda: handler(None if sck.content_error else Content(), sck.content_error)
                sck.pending.append(call) if not sck.answer else call()

        class Filter:
            def initWithDesktopIndependentWindow_(self, scw):
                self.window = scw
                return self

        class SCContentFilter:
            @staticmethod
            def alloc():
                return Filter()

        class Configuration:
            def init(self):
                self.cursor = True
                return self

            def setWidth_(self, value):
                self.width = value

            def setHeight_(self, value):
                self.height = value

            def setShowsCursor_(self, value):
                self.cursor = value

        class SCStreamConfiguration:
            @staticmethod
            def alloc():
                return Configuration()

        class SCScreenshotManager:
            @staticmethod
            def captureImageWithFilter_configuration_completionHandler_(content_filter, configuration, handler):
                wid = content_filter.window.windowID()
                sck.captures.append((wid, configuration.width, configuration.height, configuration.cursor))
                call = lambda: handler(None if sck.image_error else "cg-%d" % wid, sck.image_error)
                sck.pending.append(call) if not sck.answer else call()

        self.SCShareableContent = SCShareableContent
        self.SCContentFilter = SCContentFilter
        self.SCStreamConfiguration = SCStreamConfiguration
        self.SCScreenshotManager = SCScreenshotManager

    def release(self):
        pending, self.pending = self.pending, []
        for call in pending:
            call()


def windows():
    return [Window(11, 1, "Safari", "Docs"), Window(12, 2, "Mail", "Inbox"),
            Window(13, 3, "Notes", "x", minimized=True)]


def thumbs(sck=None, granted=True, enabled=True, scheduled=None):
    scheduled = scheduled if scheduled is not None else []
    return wtm.WindowThumbnails(
        logging.getLogger("test"), enabled=lambda: enabled, preflight=lambda: granted, sck=sck,
        to_image=lambda cg: "img:" + cg, schedule=lambda f, *a: (scheduled.append(a), f(*a)))


class FitTests(unittest.TestCase):
    def test_fit_keeps_the_aspect(self):
        self.assertEqual(wtm.fit((1600, 900), (320, 180)), (320, 180))
        self.assertEqual(wtm.fit((800, 1600), (320, 180)), (90, 180))
        self.assertEqual(wtm.fit((100, 50), (320, 180)), (320, 160))   # small windows scale up to the box
        self.assertEqual(wtm.fit((0, 50), (320, 180)), (0, 0))
        self.assertEqual(wtm.fit((100, 50), (0, 180)), (0, 0))

    def test_thumb_rect_sits_above_the_label_inside_the_tile(self):
        tile = wsm.tile_rect(4, 3)
        x, y, w, h = wsm.thumb_rect(tile, (1600, 900))
        left, top, width, height = tile
        self.assertGreaterEqual(x, left + 8 - 1e-9)
        self.assertLessEqual(x + w, left + width - 8 + 1e-9)
        self.assertGreaterEqual(y, top + 8 - 1e-9)
        self.assertLessEqual(y + h, top + height - wsm.LABEL_HEIGHT - 12 + 1e-9)
        self.assertAlmostEqual(w / h, 16 / 9)
        self.assertAlmostEqual(x + w / 2, left + width / 2)


class DegradeTests(unittest.TestCase):
    """No thumbnail, never a prompt: key off, SCK missing, permission missing, SCK failing."""

    def test_key_off_asks_nothing(self):
        sck = FakeSCK({11: (800, 600)})
        t = thumbs(sck, enabled=False)
        self.assertFalse(t.available())
        t.request(windows(), lambda *a: self.fail("no thumbnail with the key off"))
        self.assertEqual(sck.content_asks, 0)

    def test_sck_missing_means_icons(self):
        with mock.patch.object(wtm, "_load_sck", return_value=None):
            t = wtm.WindowThumbnails(enabled=lambda: True, preflight=lambda: True)
            self.assertFalse(t.available())
            t.request(windows(), lambda *a: self.fail("no SCK, no thumbnail"))

    def test_sck_import_error_is_none(self):
        with mock.patch.dict(sys.modules, {"ScreenCaptureKit": None}):
            self.assertIsNone(wtm._load_sck())

    def test_incomplete_sck_means_icons(self):
        sck = FakeSCK({11: (800, 600)})
        del sck.SCScreenshotManager          # an older macOS: no screenshot manager
        self.assertFalse(thumbs(sck).available())

    def test_permission_missing_is_only_checked_never_requested(self):
        quartz = types.ModuleType("Quartz")
        quartz.preflights = 0

        def preflight():
            quartz.preflights += 1
            return False
        quartz.CGPreflightScreenCaptureAccess = preflight
        quartz.CGRequestScreenCaptureAccess = mock.Mock(side_effect=AssertionError("must never ask"))
        sck = FakeSCK({11: (800, 600)})
        logger = mock.Mock()
        t = wtm.WindowThumbnails(logger, enabled=lambda: True, sck=sck)   # the real _preflight
        with mock.patch.dict(sys.modules, {"Quartz": quartz}):
            for _ in range(10):                # ten Alt+Tabs in a row
                t.request(windows(), lambda *a: self.fail("no permission, no thumbnail"))
        self.assertEqual(quartz.preflights, 10)
        quartz.CGRequestScreenCaptureAccess.assert_not_called()
        self.assertEqual(sck.content_asks, 0)
        self.assertEqual(logger.info.call_count, 1)    # said once, not once per Alt+Tab

    def test_preflight_raising_reads_as_not_granted(self):
        t = wtm.WindowThumbnails(enabled=lambda: True, preflight=mock.Mock(side_effect=OSError), sck=FakeSCK({}))
        self.assertFalse(t.available())
        quartz = types.ModuleType("Quartz")          # no CGPreflightScreenCaptureAccess at all
        with mock.patch.dict(sys.modules, {"Quartz": quartz}):
            self.assertFalse(wtm._preflight())

    def test_sck_refusing_or_failing_gives_no_thumbnail_and_no_exception(self):
        for sck in (FakeSCK({11: (800, 600)}, raise_on_content=True),
                    FakeSCK({11: (800, 600)}, content_error="denied"),
                    FakeSCK({11: (800, 600)}, image_error="no frame")):
            t = thumbs(sck)
            t.request(windows(), lambda *a: self.fail("a failure gives no thumbnail"))
            self.assertIsNone(t.cached(11))

    def test_sck_that_never_answers_does_not_block(self):
        sck = FakeSCK({11: (800, 600)}, answer=False)
        t = thumbs(sck)
        t.request(windows(), lambda *a: self.fail("nothing arrived"))
        self.assertEqual(len(sck.pending), 1)        # returned at once, the answer still pending


class GrantedTests(unittest.TestCase):
    def test_thumbnails_arrive_cached_through_the_schedule(self):
        sck = FakeSCK({11: (1600, 900), 12: (800, 1600), 13: (500, 500), 99: (400, 400)})
        scheduled, ready = [], []
        t = thumbs(sck, scheduled=scheduled)
        t.request(windows(), lambda wid, image: ready.append((wid, image)))
        self.assertFalse(sck.on_screen_only)            # other Spaces too
        self.assertEqual(sorted(ready), [(11, "img:cg-11"), (12, "img:cg-12")])   # not the minimized, not 99
        self.assertEqual(len(scheduled), 2)
        self.assertEqual(sorted(c[:3] for c in sck.captures), [(11, 320, 180), (12, 90, 180)])
        self.assertTrue(all(c[3] is False for c in sck.captures))   # no cursor in the picture
        self.assertEqual(t.cached(11), "img:cg-11")
        t.request([Window(12, 2, "Mail", "Inbox")], lambda *a: None)
        self.assertIsNone(t.cached(11))                  # windows gone from the list leave the cache

    def test_answers_after_cancel_or_a_new_request_are_dropped(self):
        sck = FakeSCK({11: (800, 600)}, answer=False)
        t = thumbs(sck)
        t.request(windows(), lambda *a: self.fail("stale content"))
        t.cancel()
        sck.release()                                    # content arrives after the panel closed
        self.assertEqual(sck.captures, [])
        sck2 = FakeSCK({11: (800, 600)}, answer=True)
        t2 = thumbs(sck2)
        sck2.answer = False
        t2.request(windows(), lambda *a: self.fail("stale image"))
        sck2.release()                                   # content -> capture asked, image pending
        t2.request([], lambda *a: None)                  # the next Alt+Tab
        sck2.release()
        self.assertIsNone(t2.cached(11))

    def test_key_off_or_permission_gone_hides_the_old_pictures(self):
        state = {"on": True, "granted": True}
        t = wtm.WindowThumbnails(logging.getLogger("test"), enabled=lambda: state["on"],
                                 preflight=lambda: state["granted"], sck=FakeSCK({11: (800, 600)}),
                                 to_image=lambda cg: "img:" + cg)
        t.request(windows(), lambda *a: None)
        self.assertEqual(t.cached(11), "img:cg-11")
        state["on"] = False
        self.assertIsNone(t.cached(11))                  # key off: icons, even before the next request
        state["on"] = True
        state["granted"] = False                         # Screen Recording taken back
        t.request(windows(), lambda *a: self.fail("no permission, no thumbnail"))
        self.assertIsNone(t.cached(11))

    def test_one_bad_window_does_not_cost_the_others(self):
        sck = FakeSCK({11: (800, 600), 12: (800, 600)})
        real = sck.SCContentFilter.alloc

        def alloc():
            f = real()
            init = f.initWithDesktopIndependentWindow_

            def picky(scw):
                if scw.windowID() == 11:
                    raise RuntimeError("SCK cannot filter this one")
                return init(scw)
            f.initWithDesktopIndependentWindow_ = picky
            return f
        sck.SCContentFilter.alloc = staticmethod(alloc)
        ready = []
        thumbs(sck).request(windows(), lambda wid, image: ready.append(wid))
        self.assertEqual(ready, [12])

    def test_a_delivery_queued_before_the_next_show_is_dropped_on_the_main_thread(self):
        queued, ready = [], []
        t = wtm.WindowThumbnails(logging.getLogger("test"), enabled=lambda: True, preflight=lambda: True,
                                 sck=FakeSCK({11: (800, 600)}), to_image=lambda cg: "img:" + cg,
                                 schedule=lambda f, *a: queued.append((f, a)))
        t.request(windows(), lambda wid, image: ready.append(wid))
        self.assertEqual(len(queued), 1)                 # waiting for the main thread
        t.cancel()                                       # the panel closed meanwhile
        for f, a in queued:
            f(*a)
        self.assertEqual(ready, [])

    def test_a_delivery_queued_before_the_key_or_permission_went_away_is_dropped(self):
        for lose in ("on", "granted"):
            state = {"on": True, "granted": True}
            queued, ready = [], []
            t = wtm.WindowThumbnails(logging.getLogger("test"), enabled=lambda: state["on"],
                                     preflight=lambda: state["granted"], sck=FakeSCK({11: (800, 600)}),
                                     to_image=lambda cg: "img:" + cg, schedule=lambda f, *a: queued.append((f, a)))
            t.request(windows(), lambda wid, image: ready.append(wid))
            self.assertEqual(len(queued), 1)
            state[lose] = False                          # switched off / taken back while SCK was busy
            for f, a in queued:
                f(*a)
            self.assertEqual(ready, [], lose)

    def test_a_queued_delivery_still_lands_when_nothing_changed(self):
        queued, ready = [], []
        t = wtm.WindowThumbnails(logging.getLogger("test"), enabled=lambda: True, preflight=lambda: True,
                                 sck=FakeSCK({11: (800, 600)}), to_image=lambda cg: "img:" + cg,
                                 schedule=lambda f, *a: queued.append((f, a)))
        t.request(windows(), lambda wid, image: ready.append(wid))
        for f, a in queued:
            f(*a)
        self.assertEqual(ready, [11])

    def test_capped_per_request(self):
        many = [Window(i, 1, "A", str(i)) for i in range(100)]
        sck = FakeSCK({i: (800, 600) for i in range(100)})
        thumbs(sck).request(many, lambda *a: None)
        self.assertEqual(len(sck.captures), wtm.MAX_WINDOWS)


class FakeView:
    def __init__(self):
        self.items, self.redraws = [], 0

    def setNeedsDisplay_(self, value):
        self.redraws += 1


class PanelTests(unittest.TestCase):
    """WindowSwitcherUI's thumbnail paths, without AppKit."""

    def ui(self, thumbnails):
        ui = wsm.WindowSwitcherUI(logger=mock.Mock(), schedule=lambda f, *a: None, thumbnails=thumbnails)
        ui._view = FakeView()
        ui._windows, ui._start, ui._capacity = windows(), 0, 9
        ui._view.items = [("icon", w.label(), None) for w in ui._windows]
        return ui

    def test_a_thumbnail_lands_on_its_tile(self):
        ui = self.ui(None)
        ui._thumb_ready(12, "pic")
        self.assertEqual(ui._view.items[1], ("icon", "Mail — Inbox", "pic"))
        self.assertEqual([i[2] for i in ui._view.items], [None, "pic", None])
        self.assertEqual(ui._view.redraws, 1)
        ui._thumb_ready(77, "other")                     # not on the page: nothing changes
        self.assertEqual(ui._view.redraws, 1)

    def test_no_thumbnails_object_means_icons(self):
        ui = self.ui(None)
        self.assertIsNone(ui._thumb(windows()[0]))
        ui._ask_thumbs(windows())                        # nothing to ask

    def test_hide_cancels_and_failures_stay_inside(self):
        fake = mock.Mock()
        fake.cached.side_effect = RuntimeError
        fake.request.side_effect = RuntimeError
        ui = self.ui(fake)
        self.assertIsNone(ui._thumb(windows()[0]))
        ui._ask_thumbs(windows())
        ui.logger.exception.assert_called_once()
        ui._hide()
        fake.cancel.assert_called_once()

    def test_after_hide_a_late_thumbnail_is_ignored(self):
        ui = self.ui(None)
        ui._windows = []
        ui._thumb_ready(11, "late")
        self.assertEqual(ui._view.redraws, 0)


try:  # settings_store imports bridge (objc): the setting test runs on the Mac only
    import config
    import settings_store
except ImportError:
    settings_store = None


def raw(**changes):
    r = settings_store.config_to_raw(settings_store.editable_default_config())
    r.update(host="192.0.2.20", port=9100, auth_token="x" * 32, **changes)
    return r


@unittest.skipIf(settings_store is None, "objc (Mac)")
class SettingTests(unittest.TestCase):
    def test_default_off_and_only_true_turns_it_on(self):
        self.assertIs(settings_store.editable_default_config().window_switcher_thumbnails, False)
        r = raw()
        del r["window_switcher_thumbnails"]
        self.assertIs(config.parse_config(r).window_switcher_thumbnails, False)
        for value in ("yes", 1, None, "true"):
            self.assertIs(config.parse_config(raw(window_switcher_thumbnails=value)).window_switcher_thumbnails, False)
        on = dataclasses.replace(config.parse_config(raw()), window_switcher_thumbnails=True)
        self.assertIs(settings_store.config_to_raw(on)["window_switcher_thumbnails"], True)
        self.assertIs(config.parse_config(settings_store.config_to_raw(on)).window_switcher_thumbnails, True)


@unittest.skipUnless(sys.platform == "darwin" and wsm.AppKit is not None, "AppKit")
class RenderTests(unittest.TestCase):
    def test_thumbnail_is_drawn_in_its_tile(self):
        AppKit = wsm.AppKit
        columns = 2
        width, height = wsm.panel_size(columns, 1)
        view = wsm.SwitcherView.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, width, height))
        thumb = AppKit.NSImage.alloc().initWithSize_((160, 90))
        thumb.lockFocus()
        AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(1.0, 0.0, 0.0, 1.0).setFill()
        AppKit.NSRectFill(AppKit.NSMakeRect(0, 0, 160, 90))
        thumb.unlockFocus()
        view.items = [(None, "Safari — Docs", thumb), (None, "Mail")]   # a 2-tuple still draws
        view.columns = columns
        view.selected = -1
        rep = view.bitmapImageRepForCachingDisplayInRect_(view.bounds())
        view.cacheDisplayInRect_toBitmapImageRep_(view.bounds(), rep)
        scale = rep.pixelsWide() / width

        def red(slot):
            x, y, w, h = wsm.thumb_rect(wsm.tile_rect(slot, columns), (160, 90))
            if slot == 1:   # where a thumbnail would be
                x, y, w, h = wsm.thumb_rect(wsm.tile_rect(slot, columns), (160, 90))
            return sum(1 for py in range(int(y * scale) + 2, int((y + h) * scale) - 2, 3)
                       for px in range(int(x * scale) + 2, int((x + w) * scale) - 2, 3)
                       if (lambda c: c.redComponent() > .8 and c.greenComponent() < .3)(rep.colorAtX_y_(px, py)))

        self.assertGreater(red(0), 100)
        self.assertEqual(red(1), 0)


if __name__ == "__main__":
    unittest.main()
