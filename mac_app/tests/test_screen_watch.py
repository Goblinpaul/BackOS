"""Redesign 07 (auto-conexao): the Mac follows NSApplicationDidChangeScreenParametersNotification
and NSWorkspaceDidWakeNotification. Fake centres, so it runs on the PC as well as on the Mac."""

import os
import sys
import threading
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import screen_watch  # noqa: E402


class Centre:
    def __init__(self):
        self.observers = []

    def addObserver_selector_name_object_(self, observer, selector, name, obj):
        self.observers.append((observer, selector, name, obj))

    def post(self, name):
        for observer, selector, wanted, _obj in list(self.observers):
            if wanted == name:
                getattr(observer, selector.replace(":", "_"))(None)


class ScreenWatchTests(unittest.TestCase):
    def test_a_change_of_screens_runs_the_crossing_at_once(self):
        centre, calls = Centre(), []
        observer = screen_watch.watch(lambda: calls.append("screens"), centre=centre)
        self.assertIsNotNone(observer)
        self.assertEqual([name for _o, _s, name, _x in centre.observers],
                         ["NSApplicationDidChangeScreenParametersNotification"])
        centre.post(screen_watch.SCREENS_CHANGED)
        centre.post(screen_watch.SCREENS_CHANGED)
        self.assertEqual(calls, ["screens", "screens"])

    def test_a_wake_from_sleep_wakes_the_links(self):
        centre, workspace, calls = Centre(), Centre(), []
        screen_watch.watch(lambda: calls.append("screens"), lambda: calls.append("wake"),
                           centre=centre, workspace_centre=workspace)
        self.assertEqual([name for _o, _s, name, _x in workspace.observers], ["NSWorkspaceDidWakeNotification"])
        workspace.post(screen_watch.DID_WAKE)
        self.assertEqual(calls, ["wake"])

    def test_a_failing_callback_does_not_reach_appkit(self):
        centre = Centre()

        def broken():
            raise RuntimeError("no screens")

        screen_watch.watch(broken, centre=centre)
        with self.assertLogs("Beamer", level="ERROR"):
            centre.post(screen_watch.SCREENS_CHANGED)

    def test_no_wake_callback_registers_nothing_on_the_workspace(self):
        workspace = Centre()
        screen_watch.watch(lambda: None, centre=Centre(), workspace_centre=workspace)
        self.assertEqual(workspace.observers, [])


class WakeLinksTests(unittest.TestCase):
    """bridge.wake_links, without importing bridge (it needs nacl and AppKit on the PC)."""

    def test_only_links_that_are_down_are_woken(self):
        import ast
        with open(os.path.join(os.path.dirname(screen_watch.__file__), "bridge.py"), encoding="utf-8") as handle:
            source = handle.read()
        tree = ast.parse(source)
        function = next(node for node in ast.walk(tree)
                        if isinstance(node, ast.FunctionDef) and node.name == "wake_links")
        namespace = {}
        exec(compile(ast.Module(body=[function], type_ignores=[]), "bridge.py", "exec"), namespace)
        woken = []

        def link(name, live):
            return SimpleNamespace(live=lambda: live, wake_now=lambda: woken.append(name))

        controller = SimpleNamespace(_links_lock=threading.Lock(),
                                     links={"a": link("down", False), "b": link("up", True)})
        namespace["wake_links"](controller)
        self.assertEqual(woken, ["down"])


if __name__ == "__main__":
    unittest.main()
