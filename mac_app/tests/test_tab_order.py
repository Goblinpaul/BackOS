"""Tab walks the controls of every settings page in the window people open.

The window is shown far outside the screen: AppKit only builds the Tab order of a window that was shown.
Keyboard navigation must be on: `defaults write -g AppleKeyboardUIMode -int 2`.
"""

import os
import unittest
from unittest import mock

from mac_app.tests.design_offscreen import AppKit, kvm_bridge_app, offscreen_control_window

ENOUGH = 200  # the longest page, Design, has about 80 stops


def run(seconds=0.1):
    from Foundation import NSDate, NSRunLoop
    NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(seconds))


def walk(view):
    yield view
    for child in view.subviews():
        yield from walk(child)


class TabOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.dict(os.environ):
            os.environ.pop("BEAMER_NATIVO", None)
            AppKit.NSApplication.sharedApplication()
            if not AppKit.NSApp().isFullKeyboardAccessEnabled():
                raise unittest.SkipTest("Keyboard navigation is off")
            kvm_bridge_app.theme.init_fonts()
            cls.control = offscreen_control_window()
        cls.window = cls.control.window
        cls.window.setFrame_display_(((100000, 100000), (1100, 760)), False)
        cls.window.orderFront_(None)
        run(0.5)

    @classmethod
    def tearDownClass(cls):
        cls.window.orderOut_(None)

    def press(self, backwards):
        """What AppKit calls for Tab: a window without the keyboard never gets that far by itself."""
        view = self.window.firstResponder()
        if isinstance(view, AppKit.NSTextView) and view.isFieldEditor():
            (self.window.selectKeyViewPrecedingView_ if backwards
             else self.window.selectKeyViewFollowingView_)(view.delegate())
        else:
            (self.window.selectPreviousKeyView_ if backwards else self.window.selectNextKeyView_)(None)

    def focused(self):
        """The control with the keyboard. A field being edited lends it to the window's editor."""
        view = self.window.firstResponder()
        if isinstance(view, AppKit.NSTextView) and view.isFieldEditor():
            view = view.delegate()
        return view

    def stops(self, page, backwards):
        """The page's controls Tab reaches, from its first one until the keyboard leaves the page."""
        found = []
        for _ in range(ENOUGH):
            self.press(backwards)
            view = self.focused()
            inside = isinstance(view, AppKit.NSView) and view.isDescendantOf_(page)
            if found and not inside:
                return found
            if inside:
                self.assertNotIn(view, found, "Tab went round inside the page")
                found.append(view)
        self.fail(f"the keyboard never left the page: {len(found)} stops")

    def test_tab_reaches_the_controls_and_leaves_the_page(self):
        for name, page in self.control.pages.items():
            for backwards in (False, True):
                with self.subTest(page=name, backwards=backwards):
                    self.control._select_page(name)
                    run()
                    if name == "permissions" and not any(view.canBecomeKeyView() for view in walk(page)):
                        continue  # everything is granted: the page only has text
                    self.window.makeFirstResponder_(None)
                    found = self.stops(page, backwards)
                    print(f"Tab order: {name} backwards={backwards} {len(found)} stops", flush=True)
                    if name in ("crossing", "keyboard", "design", "connection"):
                        self.assertGreater(len(found), 3)

    def test_the_control_tab_reaches_is_in_view(self):
        for name in ("crossing", "design"):
            with self.subTest(page=name):
                page = self.control.pages[name]
                self.control._select_page(name)
                run()
                self.window.makeFirstResponder_(None)
                hidden = []
                for _ in range(ENOUGH):
                    self.press(False)
                    view = self.focused()
                    inside = isinstance(view, AppKit.NSView) and view.isDescendantOf_(page)
                    if hidden and not inside:
                        break
                    if inside:
                        hidden.append(AppKit.NSIsEmptyRect(view.visibleRect()))
                print(f"Tab in view: {name} {hidden.count(False)} of {len(hidden)}", flush=True)
                self.assertGreater(len(hidden), 3)
                self.assertNotIn(True, hidden)

    def test_a_page_without_a_sidebar_row_takes_tab(self):
        rowless = [name for name in self.control.pages if name not in self.control.sidebar.rows]
        self.assertIn("design", rowless)
        for name in rowless:
            with self.subTest(page=name):
                self.control._select_page(name)
                run()
                self.window.makeFirstResponder_(None)
                self.window.selectNextKeyView_(None)
                self.assertNotIn(self.focused(), [values[1] for values in self.control.sidebar.rows.values()])


if __name__ == "__main__":
    unittest.main()
