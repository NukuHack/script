"""make-system-backup: restore must refuse non-Fedora distros.

Applying a Fedora archive (repos, dnf lists, /etc) on Arch/CachyOS is
a bricking path. The guard reads os-release before any prompt; the
path is overridable so this test can fake both sides.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "shell" / "make-system-backup.sh"


def run_restore(os_release_text):
    with tempfile.TemporaryDirectory() as tmp:
        fake = Path(tmp) / "os-release"
        fake.write_text(os_release_text)
        env = dict(os.environ, SYSTEM_BACKUP_OS_RELEASE=str(fake))
        return subprocess.run(
            ["bash", str(SCRIPT), "restore"], env=env,
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            timeout=60)


class TestRestoreDistroGuard(unittest.TestCase):
    def test_cachyos_restore_is_refused(self):
        r = run_restore('ID=cachyos\nID_LIKE=arch\nPRETTY_NAME="CachyOS"\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("refusing to restore", r.stderr)
        self.assertNotIn("RESTORE ===", r.stderr)

    def test_fedora_restore_proceeds_to_prompt(self):
        # No tty in the test, so it dies at the first prompt -- but it
        # gets there, which is the point: the guard let it through.
        r = run_restore('ID=fedora\nPRETTY_NAME="Fedora Linux"\n')
        self.assertIn("RESTORE ===", r.stderr)
        self.assertNotIn("refusing to restore", r.stderr)


if __name__ == "__main__":
    unittest.main()
