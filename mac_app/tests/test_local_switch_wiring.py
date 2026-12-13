"""Fase 2, peça 7: the Option+Tab wiring in kvm_bridge_app, read from the source (runs without AppKit).

Guards two slips found in review: a new method inserted under an existing `@objc.python_method`
(the old method lost it, and PyObjC would turn it into a selector), and the tray's hook calling a
method that lives on the ControlWindow, not on the TrayApp.
"""

import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "kvm_bridge_app.py"


def _classes():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    return {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}


def _methods(cls):
    return {node.name: node for node in cls.body if isinstance(node, ast.FunctionDef)}


def _is_python_method(func):
    return any(ast.unparse(d) == "objc.python_method" for d in func.decorator_list)


class LocalSwitchWiringTest(unittest.TestCase):
    def setUp(self):
        self.classes = _classes()

    def test_control_window_methods_keep_python_method(self):
        methods = _methods(self.classes["ControlWindow"])
        for name in ("_local_window_switch", "_set_capture_hotkey"):
            self.assertIn(name, methods)
            self.assertTrue(_is_python_method(methods[name]), name)

    def test_tray_hook_calls_the_control_window(self):
        source = ast.unparse(self.classes["TrayApp"])
        self.assertIn("self.control_window._local_window_switch", source)
        self.assertNotIn("_local_window_switch", _methods(self.classes["TrayApp"]))
        self.assertNotIn("callAfter(self._local_window_switch", source.replace("\n", "").replace(" ", ""))


if __name__ == "__main__":
    unittest.main()
