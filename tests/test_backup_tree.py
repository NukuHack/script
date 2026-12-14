import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "backup_tree", ROOT / "tools" / "python" / "backup_tree.py")
backup_tree = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup_tree)

SCRIPT_TEXT = (ROOT / "tools" / "shell" / "make-system-backup.sh").read_text()


class TestParseBashArray(unittest.TestCase):
    def test_parses_curated_lists(self):
        etc = backup_tree.parse_bash_array(SCRIPT_TEXT, "ETC_CURATED")
        dotfiles = backup_tree.parse_bash_array(SCRIPT_TEXT, "DOTFILES_LIST")
        self.assertIn("etc/fstab", etc)
        self.assertIn(".gnupg", dotfiles)
        self.assertNotIn("etc/machine-id", etc)

    def test_missing_array_raises(self):
        with self.assertRaises(ValueError):
            backup_tree.parse_bash_array(SCRIPT_TEXT, "NOPE_NOT_HERE")


class TestTree(unittest.TestCase):
    def setUp(self):
        etc = backup_tree.parse_bash_array(SCRIPT_TEXT, "ETC_CURATED")
        dotfiles = backup_tree.parse_bash_array(SCRIPT_TEXT, "DOTFILES_LIST")
        self.root = backup_tree.build_tree(etc, dotfiles, "/nonexistent-home",
                                           sizes=False)

    def find(self, path):
        node = self.root
        for part in path.split("/"):
            node = node.children[part]
        return node

    def test_statuses(self):
        self.assertEqual(self.find("etc/fstab").status, "saved")
        self.assertTrue(self.find("etc/fstab").leaf_default)
        self.assertEqual(self.find("etc/machine-id").status, "out")
        self.assertEqual(self.find("home/.gnupg").status, "optin")
        self.assertFalse(self.find("home/.gnupg").leaf_default)

    def test_default_selection_pins_dotfiles_off(self):
        lines = backup_tree.default_selection_lines(self.root)
        self.assertIn("exclude home/.gnupg", lines)
        self.assertNotIn("exclude etc/fstab", lines)
        self.assertTrue(all(l.startswith("exclude home/") for l in lines))

    def test_html_is_self_contained_and_depth_limited(self):
        page = backup_tree.render_html(self.root)
        self.assertIn("DEFAULT_OPEN_DEPTH = 2", page)
        self.assertIn("partially saved", page)
        self.assertIn("system-backup-selection.txt", page)
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)


if __name__ == "__main__":
    unittest.main()
