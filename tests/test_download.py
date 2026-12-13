"""Unit tests for tools/python/download.py (the pure helpers)."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "download", ROOT / "tools/python/download.py")
download = importlib.util.module_from_spec(spec)
spec.loader.exec_module(download)


class TestHelpers(unittest.TestCase):
    def test_human_size(self):
        self.assertEqual(download.human_size(0), "0 B")
        self.assertEqual(download.human_size(512), "512 B")
        self.assertEqual(download.human_size(2048), "2.0 KiB")
        self.assertEqual(download.human_size(5 * 1024 ** 3), "5.0 GiB")

    def test_is_valid_url(self):
        self.assertTrue(download.is_valid_url("https://example.com/f.zip"))
        self.assertTrue(download.is_valid_url("ftp://example.com/f"))
        self.assertFalse(download.is_valid_url("example.com/f.zip"))
        self.assertFalse(download.is_valid_url("https://example.com:bad/f"))
        self.assertFalse(download.is_valid_url("file:///etc/passwd"))

    def test_extract_filename(self):
        self.assertEqual(
            download.extract_filename("https://x.test/a/b.zip?x=1"), "b.zip")
        self.assertEqual(
            download.extract_filename(
                "https://x.test/dl?filename=movie%20one.mp4"),
            "movie one.mp4")
        self.assertEqual(
            download.extract_filename("https://x.test/"), "downloaded_file")
        # a filename param must not escape the target directory
        self.assertEqual(
            download.extract_filename(
                "https://x.test/dl?filename=../../etc/passwd"),
            "passwd")


class TestFindPartial(unittest.TestCase):
    def test_picks_largest_candidate(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "file.zip")
            Path(out).write_bytes(b"x" * 10)
            Path(out + ".part").write_bytes(b"x" * 50)
            Path(out + ".crdownload").write_bytes(b"x" * 30)
            self.assertEqual(download.find_partial(out), out + ".part")

    def test_none_when_nothing_there(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(
                download.find_partial(os.path.join(d, "nope.zip")))


class TestWgetCommand(unittest.TestCase):
    def test_resume_and_output(self):
        cmd = download.build_wget_cmd("https://x.test/f.zip", "f.zip")
        self.assertEqual(cmd[0], "wget")
        self.assertIn("--continue", cmd)
        self.assertEqual(cmd[cmd.index("-O") + 1], "f.zip")
        self.assertEqual(cmd[-1], "https://x.test/f.zip")


if __name__ == "__main__":
    unittest.main()
