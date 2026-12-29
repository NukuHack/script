"""init.sh: the no-python bootstrap that writes the shell stubs.

Bash is always written; zsh/fish get stubs when installed/configured
(or forced with --shell). The zsh/fish classes skip when the shell is
not on this machine -- CI installs both so they really run there.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, home, cwd=ROOT, stdin="", shell="/bin/bash"):
    env = dict(os.environ, HOME=str(home), SHELL=shell, TERM="xterm",
               XDG_CONFIG_HOME=str(Path(home) / ".config"))
    return subprocess.run(cmd, cwd=cwd, env=env, input=stdin,
                          capture_output=True, text=True, timeout=60)


class InitCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()

    def tearDown(self):
        self.tmp.cleanup()


class TestInit(InitCase):
    def test_executed_writes_both_stubs_and_is_idempotent(self):
        r = run(["sh", "init.sh", "--run"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        bashrc = (self.home / ".bashrc").read_text()
        profile = (self.home / ".bash_profile").read_text()
        self.assertEqual(bashrc, profile)
        self.assertIn(str(ROOT / "term-profile" / ".bashrc"), bashrc)
        self.assertIn("exec bash -l", r.stdout)

        r = run(["sh", "init.sh", "--run"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("unchanged", r.stdout)
        self.assertFalse((self.home / ".bashrc.bak").exists())

    def test_existing_files_are_backed_up_not_clobbered(self):
        (self.home / ".bashrc").write_text("# my old bashrc\n")
        (self.home / ".bashrc.bak").write_text("# older backup\n")
        r = run(["sh", "init.sh", "--run"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / ".bashrc.bak").read_text(),
                         "# older backup\n")
        self.assertEqual((self.home / ".bashrc.bak.1").read_text(),
                         "# my old bashrc\n")

    def test_sourced_replaces_shell_and_drops_old_aliases(self):
        # The exec'd login bash reads the rest of stdin; the alias defined
        # before sourcing must not survive into it.
        r = run(["bash", "-c", "alias foo=bar; . ./init.sh --run"], self.home,
                stdin="alias foo\necho MARKER\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("MARKER", r.stdout)
        self.assertNotIn("alias foo=", r.stdout)
        self.assertTrue((self.home / ".bashrc").exists())

    def test_profile_is_quiet_non_interactively(self):
        # sshd-invoked shells read .bashrc too; stdout must stay clean.
        run(["sh", "init.sh", "--run"], self.home)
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
        r = run(["sh", "init.sh", "--shell", "all"], self.home, cwd=clone)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run(["bash", "-c", '. "$HOME/.bashrc"; alias ll'], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ll=", r.stdout)

    def test_shell_option_limits_what_is_written(self):
        r = run(["sh", "init.sh", "--shell", "bash"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.home / ".bashrc").exists())
        self.assertFalse((self.home / ".zshrc").exists())
        self.assertFalse(
            (self.home / ".config/fish/conf.d").exists())

    def test_unknown_shell_is_refused_before_writing(self):
        r = run(["sh", "init.sh", "--shell", "tcsh"], self.home)
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.home / ".bashrc").exists())

    def test_no_args_is_help_and_writes_nothing(self):
        # The gate: usage first, file changes only with an argument.
        r = run(["sh", "init.sh"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--run", r.stdout)
        self.assertFalse((self.home / ".bashrc").exists())
        # Sourced with no args: help, no exec, shell survives.
        r = run(["bash", "-c", ". ./init.sh; echo SURVIVED"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("SURVIVED", r.stdout)
        self.assertFalse((self.home / ".bashrc").exists())

    def test_help_writes_nothing(self):
        for flag in ("-h", "--help"):
            r = run(["sh", "init.sh", flag], self.home)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("--force", r.stdout)
            self.assertIn("--shell", r.stdout)
            self.assertFalse((self.home / ".bashrc").exists())

    def test_unknown_option_is_refused_before_writing(self):
        r = run(["sh", "init.sh", "--bogus"], self.home)
        self.assertEqual(r.returncode, 2)
        self.assertIn("-h", r.stderr)
        self.assertFalse((self.home / ".bashrc").exists())

    def test_force_overwrites_without_backups(self):
        (self.home / ".bashrc").write_text("# my old bashrc\n")
        (self.home / ".bashrc.bak").write_text("# older backup\n")
        r = run(["sh", "init.sh", "--force", "--shell", "bash"],
                self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("term-profile", (self.home / ".bashrc").read_text())
        # No new backup; the pre-existing one is untouched.
        self.assertEqual((self.home / ".bashrc.bak").read_text(),
                         "# older backup\n")
        self.assertFalse((self.home / ".bashrc.bak.1").exists())
        self.assertFalse((self.home / ".bash_profile.bak").exists())

    def test_revert_restores_backup_and_removes_new_stubs(self):
        (self.home / ".bashrc").write_text("# my old bashrc\n")
        run(["sh", "init.sh", "--run", "--shell", "bash"], self.home)
        self.assertTrue((self.home / ".bashrc.bak").exists())
        r = run(["sh", "init.sh", "--revert", "--shell", "bash"],
                self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / ".bashrc").read_text(),
                         "# my old bashrc\n")
        self.assertFalse((self.home / ".bashrc.bak").exists())
        # .bash_profile had nothing before init: stub removed.
        self.assertFalse((self.home / ".bash_profile").exists())
        self.assertIn("exec bash -l", r.stdout)

    def test_revert_after_force_only_removes_stub(self):
        (self.home / ".bashrc").write_text("# my old bashrc\n")
        run(["sh", "init.sh", "-f", "--shell", "bash"], self.home)
        r = run(["sh", "init.sh", "--revert", "--shell", "bash"],
                self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.home / ".bashrc").exists())
        self.assertIn("no backup to restore", r.stdout)

    def test_revert_skips_foreign_file_unless_force(self):
        (self.home / ".bashrc").write_text("# not ours\n")
        r = run(["sh", "init.sh", "--revert", "--shell", "bash"],
                self.home)
        self.assertEqual(r.returncode, 1)
        self.assertEqual((self.home / ".bashrc").read_text(),
                         "# not ours\n")
        r = run(["sh", "init.sh", "--revert", "-f", "--shell", "bash"],
                self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.home / ".bashrc").exists())

    def test_force_short_flag_and_idempotent_rerun(self):
        (self.home / ".bashrc").write_text("# my old bashrc\n")
        r = run(["sh", "init.sh", "-f", "--shell", "bash"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.home / ".bashrc.bak").exists())
        r = run(["sh", "init.sh", "-f", "--shell", "bash"], self.home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("unchanged", r.stdout)
        self.assertFalse((self.home / ".bashrc.bak").exists())


@unittest.skipUnless(shutil.which("zsh"), "zsh not installed")
class TestInitZsh(InitCase):
    def test_existing_zshrc_is_kept_and_block_appended(self):
        (self.home / ".zshrc").write_text("# my zshrc\nexport KEEP_ME=1\n")
        r = run(["sh", "init.sh", "--shell", "zsh"], self.home,
                shell="/bin/zsh")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("exec zsh -l", r.stdout)
        zshrc = (self.home / ".zshrc").read_text()
        self.assertIn("# my zshrc", zshrc)
        self.assertIn("script term-profile", zshrc)
        self.assertIn(str(ROOT / "term-profile" / ".zshrc"), zshrc)

        # Rerun is byte-identical: no growing blank lines, no new backup.
        r = run(["sh", "init.sh", "--shell", "zsh"], self.home,
                shell="/bin/zsh")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("unchanged", r.stdout)
        self.assertEqual((self.home / ".zshrc").read_text(), zshrc)
        self.assertFalse((self.home / ".zshrc.bak.1").exists())

    def test_zsh_login_loads_profile_once(self):
        (self.home / ".zshrc").write_text("export KEEP_ME=1\n")
        run(["sh", "init.sh", "--shell", "zsh"], self.home, shell="/bin/zsh")
        # Login+interactive reads .zprofile and .zshrc; welcome once.
        r = run(["zsh", "-l", "-i", "-c",
                 "echo KEEP_ME=$KEEP_ME; alias ll; command -v combine"],
                self.home, shell="/bin/zsh")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.count("Welcome back"), 1)
        self.assertIn("KEEP_ME=1", r.stdout)
        self.assertIn("ll='ls -la'", r.stdout)
        self.assertIn("tools/shell/combine", r.stdout)

    def test_revert_zsh_block_exact_and_with_edits(self):
        (self.home / ".zshrc").write_text("# my zshrc\nexport KEEP_ME=1\n")
        run(["sh", "init.sh", "--shell", "zsh"], self.home,
            shell="/bin/zsh")
        r = run(["sh", "init.sh", "--revert", "--shell", "zsh"],
                self.home, shell="/bin/zsh")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / ".zshrc").read_text(),
                         "# my zshrc\nexport KEEP_ME=1\n")
        self.assertFalse((self.home / ".zshrc.bak").exists())
        self.assertFalse((self.home / ".zprofile").exists())

        # Edited after init: block stripped, edits and backup kept.
        run(["sh", "init.sh", "--shell", "zsh"], self.home,
            shell="/bin/zsh")
        with open(self.home / ".zshrc", "a") as f:
            f.write("export LATER=1\n")
        r = run(["sh", "init.sh", "--revert", "--shell", "zsh"],
                self.home, shell="/bin/zsh")
        self.assertEqual(r.returncode, 0, r.stderr)
        zshrc = (self.home / ".zshrc").read_text()
        self.assertIn("export LATER=1", zshrc)
        self.assertNotIn("script term-profile", zshrc)
        self.assertTrue((self.home / ".zshrc.bak").exists())

    def test_sourced_from_zsh_execs_zsh(self):
        r = run(["zsh", "-c", "alias foo=bar; . ./init.sh --shell zsh"],
                self.home, stdin="alias ll\necho MARKER\n",
                shell="/bin/zsh")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("MARKER", r.stdout)
        self.assertIn("ll='ls -la'", r.stdout)


@unittest.skipUnless(shutil.which("fish"), "fish not installed")
class TestInitFish(InitCase):
    def test_config_fish_is_never_touched(self):
        fish_dir = self.home / ".config" / "fish"
        fish_dir.mkdir(parents=True)
        config = fish_dir / "config.fish"
        config.write_text('# distro config\nset -g fish_greeting "hi"\n')
        r = run(["sh", "init.sh", "--shell", "fish"], self.home,
                shell="/usr/bin/fish")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("exec fish -l", r.stdout)
        self.assertEqual(config.read_text(),
                         '# distro config\nset -g fish_greeting "hi"\n')
        stub = fish_dir / "conf.d" / "script-term-profile.fish"
        self.assertIn(str(ROOT / "term-profile" / "profile.fish"),
                      stub.read_text())

        r = run(["sh", "init.sh", "--shell", "fish"], self.home,
                shell="/usr/bin/fish")
        self.assertIn("unchanged", r.stdout)

    def test_fish_login_loads_profile_and_stays_quiet_otherwise(self):
        run(["sh", "init.sh", "--shell", "fish"], self.home,
            shell="/usr/bin/fish")
        r = run(["fish", "-l", "-i", "-c",
                 "type ll >/dev/null; and echo ll-ok; "
                 "type combine; functions -q mid extract; and echo fn-ok"],
                self.home, shell="/usr/bin/fish")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ll-ok", r.stdout)
        self.assertIn("tools/shell/combine", r.stdout)
        self.assertIn("fn-ok", r.stdout)

        # conf.d loads for non-interactive fish too; stdout stays clean.
        r = run(["fish", "-c", "echo ok"], self.home, shell="/usr/bin/fish")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "ok")


if __name__ == "__main__":
    unittest.main()
