"""Wiring of the clipboard history submenu in kvm_bridge_app.py, checked on the source (AST) so it
runs on the PC without AppKit."""

import ast
import os
import unittest

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kvm_bridge_app.py")

with open(SRC, encoding="utf-8") as handle:
    TREE = ast.parse(handle.read())


def tray_class():
    return next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "TrayApp")


def methods(cls):
    return {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}


def calls_self(fn, name):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == name
               and isinstance(n.func.value, ast.Name) and n.func.value.id == "self" for n in ast.walk(fn))


def python_method_names(cls):
    return {n.name for n in cls.body if isinstance(n, ast.FunctionDef) and any(
        isinstance(d, ast.Attribute) and d.attr == "python_method" for d in n.decorator_list)}


class WiringTests(unittest.TestCase):
    def test_methods_exist_and_timer_path_calls_them(self):
        m = methods(tray_class())
        for name in ("_clip_items", "_pick_clip", "_clear_clip"):
            self.assertIn(name, m)
        # refresh_status is the status_timer callback (main thread)
        self.assertTrue(calls_self(m["refresh_status"], "_clip_items"))
        timer_args = [ast.unparse(n) for n in ast.walk(m["__init__"]) if isinstance(n, ast.Call)
                      and ast.unparse(n.func) == "rumps.Timer"]
        self.assertTrue(any("self.refresh_status" in t for t in timer_args))

    def test_submenu_is_in_the_menu_list(self):
        init = ast.unparse(methods(tray_class())["__init__"])
        self.assertIn("self.clip_item,", init)
        self.assertIn("clipboard history", init.lower())

    def test_menu_rows_used_from_core(self):
        body = ast.unparse(methods(tray_class())["_clip_items"])
        self.assertIn("clipboard_history.menu_rows", body)

    def test_no_python_method_decorator_lost(self):
        """Inserting a method between a decorator and its def (or over it) drops @objc.python_method.
        Any def in an NSObject subclass that existed with the decorator in the base must keep it."""
        base = os.environ.get("BEAMER_WIRING_BASE_SRC")
        if not base:
            self.skipTest("set BEAMER_WIRING_BASE_SRC to a pre-change copy to compare")
        old = ast.parse(open(base, encoding="utf-8").read())
        for cls in (n for n in old.body if isinstance(n, ast.ClassDef)):
            new_cls = next((n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == cls.name), None)
            self.assertIsNotNone(new_cls, cls.name)
            self.assertLessEqual(python_method_names(cls), python_method_names(new_cls), cls.name)

    def test_every_python_method_decorator_sits_on_a_def(self):
        """A decorator line directly above a def stays attached: count them by source lines."""
        lines = open(SRC, encoding="utf-8").read().splitlines()
        for i, line in enumerate(lines):
            if line.strip() == "@objc.python_method":
                nxt = next(l.strip() for l in lines[i + 1:] if l.strip())
                self.assertTrue(nxt.startswith(("def ", "@")), "line %d: decorator not on a def" % (i + 1))


if __name__ == "__main__":
    unittest.main()
