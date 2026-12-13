"""File lists in clipboard_mac over an injected fake AppKit and pasteboard: never touches the real
pasteboard, runs without AppKit."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import clipboard_mac


class FakeURL:
    def __init__(self, path, is_file=True):
        self._path, self._is_file = path, is_file

    @classmethod
    def fileURLWithPath_(cls, path):
        return cls(path)

    def isFileURL(self):
        return self._is_file

    def path(self):
        return self._path


class FakeNSArray(list):
    @classmethod
    def arrayWithArray_(cls, items):
        return cls(items)


class Board:
    def __init__(self, urls=(), accept=True, filenames=None, file_url=None):
        self.urls, self.accept, self.cleared, self.calls = list(urls), accept, 0, []
        self.filenames = filenames
        self.file_url = file_url
        self.written = None
        self.fileURLWithPath_args = []

    def changeCount(self):
        return 7 + self.cleared

    def clearContents(self):
        self.cleared += 1
        return 7 + self.cleared

    def readObjectsForClasses_options_(self, classes, options):
        self.calls.append((classes, options))
        return self.urls or None

    def propertyListForType_(self, typ):
        if typ in ("NSFilenamesPboardType", getattr(type("X", (), {}), "unused", "NSFilenamesPboardType")):
            return self.filenames
        if typ == "public.file-url" and not isinstance(self.file_url, str):
            return self.file_url
        return None

    def stringForType_(self, typ):
        if typ in ("public.file-url", "NSPasteboardTypeFileURL") and isinstance(self.file_url, str):
            return self.file_url
        return None

    def writeObjects_(self, objects):
        self.written = objects
        if self.accept:
            self.urls = list(objects)
        return self.accept


def fake_appkit(board, nsarray=False):
    kit = type("FakeAppKit", (), {})()
    # Record the path strings passed to fileURLWithPath_ on this board.
    class TrackingURL(FakeURL):
        @classmethod
        def fileURLWithPath_(cls, path):
            board.fileURLWithPath_args.append(path)
            return cls(path)

    kit.NSURL = TrackingURL
    kit.NSFilenamesPboardType = "NSFilenamesPboardType"
    kit.NSPasteboardTypeFileURL = "public.file-url"
    kit.NSPasteboardURLReadingFileURLsOnlyKey = "NSPasteboardURLReadingFileURLsOnlyKey"
    if nsarray:
        kit.NSArray = FakeNSArray
    kit.NSPasteboard = type("NSPasteboard", (), {"generalPasteboard": staticmethod(lambda: board)})
    return kit


class FileListTests(unittest.TestCase):
    def test_read_file_urls(self):
        board = Board([FakeURL("/Users/p/a b.txt"), FakeURL("/Users/p/Relatório ção.pdf")])
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board)):
            self.assertEqual(clipboard_mac.get_file_list(),
                             ["/Users/p/a b.txt", "/Users/p/Relatório ção.pdf"])
        classes, options = board.calls[0]
        self.assertTrue(issubclass(classes[0], FakeURL))
        self.assertTrue(list(options.values()) == [True])

    def test_read_skips_non_file_urls_and_empty(self):
        board = Board([FakeURL("/x", is_file=False), FakeURL("/ok")])
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board)):
            self.assertEqual(clipboard_mac.get_file_list(), ["/ok"])
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(Board())):
            self.assertEqual(clipboard_mac.get_file_list(), [])

    def test_publish_roundtrip(self):
        board = Board()
        paths = ["/tmp/a b.txt", "/tmp/日本語.txt", "/tmp/ção é.bin"]
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board)):
            self.assertTrue(clipboard_mac.set_file_list(paths))
            self.assertEqual(board.cleared, 1)
            self.assertEqual(clipboard_mac.get_file_list(), paths)
            self.assertEqual(clipboard_mac.write_stamp(), 8)

    def test_publish_empty_does_not_clear(self):
        board = Board()
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board)):
            self.assertFalse(clipboard_mac.set_file_list([]))
        self.assertEqual(board.cleared, 0)

    def test_publish_refused_by_pasteboard(self):
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(Board(accept=False))):
            self.assertFalse(clipboard_mac.set_file_list(["/tmp/a"]))

    def test_read_failure_never_raises_unless_strict(self):
        board = Board()
        board.readObjectsForClasses_options_ = mock.Mock(side_effect=RuntimeError("boom"))
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board)):
            self.assertEqual(clipboard_mac.get_file_list(), [])
            with self.assertRaises(OSError):
                clipboard_mac.get_file_list(strict=True)

    def test_without_appkit(self):
        with mock.patch.object(clipboard_mac, "AppKit", None):
            self.assertEqual(clipboard_mac.get_file_list(), [])
            self.assertFalse(clipboard_mac.set_file_list(["/tmp/a"]))
            with self.assertRaises(OSError):
                clipboard_mac.get_file_list(strict=True)

    def test_publish_converts_pathlib_and_wraps_nsarray(self):
        """Path objects must be turned into str before fileURLWithPath_, and
        writeObjects_ must receive an NSArray, not a raw Python list (OC_PythonURL)."""
        from pathlib import PurePosixPath
        board = Board()
        paths = [PurePosixPath("/tmp/a b.txt"), PurePosixPath("/tmp/ção.bin")]
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board, nsarray=True)):
            self.assertTrue(clipboard_mac.set_file_list(paths))
        self.assertEqual(board.fileURLWithPath_args, ["/tmp/a b.txt", "/tmp/ção.bin"])
        self.assertTrue(all(isinstance(a, str) for a in board.fileURLWithPath_args))
        self.assertIsInstance(board.written, FakeNSArray)
        self.assertEqual([u.path() for u in board.written], ["/tmp/a b.txt", "/tmp/ção.bin"])

    def test_read_nsfilenames_when_readobjects_empty(self):
        """Finder and AppleScript often publish NSFilenamesPboardType without NSURL objects."""
        board = Board(urls=(), filenames=["/Users/p/a b.txt", "/Users/p/Relatório.pdf"])
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board)):
            self.assertEqual(clipboard_mac.get_file_list(),
                             ["/Users/p/a b.txt", "/Users/p/Relatório.pdf"])

    def test_read_public_file_url_when_others_empty(self):
        """osascript `set the clipboard to POSIX file` typically sets public.file-url."""
        board = Board(urls=(), file_url="file:///tmp/a%20b.txt")
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board)):
            self.assertEqual(clipboard_mac.get_file_list(), ["/tmp/a b.txt"])

    def test_read_public_file_url_list(self):
        board = Board(urls=(), file_url=["file:///tmp/one.txt", "file:///tmp/two.txt"])
        # stringForType_ is only used for a single string; list comes from propertyListForType_.
        board.file_url = ["file:///tmp/one.txt", "file:///tmp/two.txt"]
        with mock.patch.object(clipboard_mac, "AppKit", fake_appkit(board)):
            self.assertEqual(clipboard_mac.get_file_list(), ["/tmp/one.txt", "/tmp/two.txt"])


if __name__ == "__main__":
    unittest.main()
