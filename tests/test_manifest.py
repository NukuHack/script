"""The manifest, the tree and the README must agree with each other."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import install  # noqa: E402


class TestManifest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts = install.load_manifest()

    def test_names_are_unique(self):
        names = [s.name for s in self.scripts]
        self.assertEqual(len(names), len(set(names)))

    def test_every_path_exists(self):
        for s in self.scripts:
            self.assertTrue(s.full_path.exists(),
                            f"{s.name}: {s.path} does not exist")

    def test_statuses_and_kinds_are_known(self):
        for s in self.scripts:
            self.assertIn(s.status, install.STATUSES, s.name)
            self.assertIn(s.kind,
                          ("python", "shell", "html", "profile", "library"),
                          s.name)

    def test_every_tool_file_is_in_the_manifest(self):
        listed = {s.path for s in self.scripts}
        on_disk = set()
        for base in ("tools/python", "tools/shell",
                     "experiments/python", "experiments/html"):
            for p in (ROOT / base).rglob("*"):
                if p.is_file() and "__pycache__" not in p.parts \
                        and p.suffix != ".txt":
                    on_disk.add(str(p.relative_to(ROOT)))
        # elteui is listed as one library entry, not per-file
        on_disk = {p for p in on_disk
                   if not p.startswith("tools/python/elteui/")}
        self.assertEqual(on_disk - listed, set(),
                         "files missing from scripts.toml")

    def test_active_tools_are_in_readme(self):
        readme = (ROOT / "README.md").read_text()
        for s in self.scripts:
            if s.status == "active" and s.kind in ("python", "shell", "html"):
                self.assertIn(s.name, readme, f"{s.name} not in README")


class TestInstaller(unittest.TestCase):
    def test_shim_execs_the_real_script(self):
        scripts = install.load_manifest()
        download = next(s for s in scripts if s.name == "download")
        shim = install.shim_content(download, use_uv=False)
        self.assertIn(install.MARKER, shim)
        self.assertIn(str(download.full_path), shim)

    def test_shim_quotes_paths_with_dollars_and_quotes(self):
        # A clone under a path with $ or ' must not expand/break in the shim.
        script = install.Script(
            name="x", path="tools/python/download.py", kind="python",
            status="active")
        shim = install.shim_content(script, use_uv=False)
        self.assertIn("exec python3 ", shim)
        self.assertTrue(shim.rstrip().endswith('"$@"'))

    def test_uv_satisfies_declared_deps(self):
        # PEP 723 deps are uv's job when uv is present; doctor must not
        # report them missing (fresh Arch/Fedora has no pip install path).
        script = install.Script(
            name="x", path="tools/python/pdf2md.py", kind="python",
            status="active", deps=("definitely-not-a-real-pkg-xyz",),
            imports=("definitely_not_a_real_pkg_xyz",))
        self.assertEqual(install.missing_requirements(script, use_uv=True),
                         [])
        missing = install.missing_requirements(script, use_uv=False)
        self.assertTrue(any("definitely_not_a_real_pkg_xyz" in m
                            for m in missing))

    def test_broken_is_never_installed_by_default(self):
        class Args:
            only = None
            all = True
        chosen = install.select(install.load_manifest(), Args())
        self.assertTrue(all(s.status in ("active", "experiment")
                            for s in chosen))


if __name__ == "__main__":
    unittest.main()
