from pathlib import Path
import subprocess
import unittest


class LauncherTests(unittest.TestCase):
    def test_launchers(self):
        base = Path(__file__).resolve().parents[1] / "linux"
        for name in ("serve", "open-studio", "install-web"):
            subprocess.run(["bash", "-n", str(base / name)], check=True)
        self.assertIn("systemctl --user start midi-shimmer-web.service",
                      (base / "open-studio").read_text())
        self.assertIn("pw-jack", (base / "serve").read_text())
        self.assertIn("PartOf=graphical-session.target", (base / "midi-shimmer-web.service").read_text())
