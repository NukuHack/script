"""init.sh: the no-python bootstrap that writes the ~/.bashrc stubs."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, home, cwd=ROOT, stdin=""):
    env = dict(os.environ, HOME=str(home))
    return subprocess.run(cmd, cwd=cwd, env=env, input=stdin,
                          capture_output=True, text=True, timeout=60)


class TestInit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_executed_writes_both_stubs_and_is_idempotent(self):
        r = run(["sh", "init.sh"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        bashrc = (self.home / ".bashrc").read_text()
        profile = (self.home / ".bash_profile").read_text()
        self.assertEqual(bashrc, profile)
        self.assertIn(str(ROOT / "term-profile" / ".bashrc"), bashrc)
        self.assertIn("exec bash -l", r.stdout)

        r = run(["sh", "init.sh"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("unchanged", r.stdout)
        self.assertFalse((self.home / ".bashrc.bak").exists())

    def test_existing_files_are_backed_up_not_clobbered(self):
        (self.home / ".bashrc").write_text("# my old bashrc\n")
        (self.home / ".bashrc.bak").write_text("# older backup\n")
        r = run(["sh", "init.sh"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / ".bashrc.bak").read_text(),
                         "# older backup\n")
        self.assertEqual((self.home / ".bashrc.bak.1").read_text(),
                         "# my old bashrc\n")

    def test_sourced_replaces_shell_and_drops_old_aliases(self):
        # The exec'd login bash reads the rest of stdin; the alias defined
        # before sourcing must not survive into it.
        r = run(["bash", "-c", "alias foo=bar; . ./init.sh"], self.home,
                stdin="alias foo\necho MARKER\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("MARKER", r.stdout)
        self.assertNotIn("alias foo=", r.stdout)
        self.assertTrue((self.home / ".bashrc").exists())

    def test_profile_is_quiet_non_interactively(self):
        # sshd-invoked shells read .bashrc too; stdout must stay clean.
        run(["sh", "init.sh"], self.home)
        r = run(["bash", "-c", '. "$HOME/.bashrc"; alias ll; echo ok'],
                self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ok", r.stdout)
        self.assertIn("ll=", r.stdout)
        self.assertNotIn("You are not", r.stdout)
        self.assertNotIn("Welcome back", r.stdout)

    def test_repo_path_with_spaces(self):
        clone = Path(self.tmp.name) / "my script"
        clone.mkdir()
        shutil.copy(ROOT / "init.sh", clone / "init.sh")
        shutil.copytree(ROOT / "term-profile", clone / "term-profile")
        r = run(["sh", "init.sh"], self.home, cwd=clone)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run(["bash", "-c", '. "$HOME/.bashrc"; alias ll'], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ll=", r.stdout)


if __name__ == "__main__":
    unittest.main()
