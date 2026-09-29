#!/usr/bin/env python3
"""Tests for install.sh (midi-shimmer)."""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def read_install_script():
    with open(os.path.join(ROOT, 'install.sh')) as f:
        return f.read()


class InstallScriptTest(unittest.TestCase):

    def setUp(self):
        self.script = read_install_script()

    def test_installs_the_tui_script(self):
        self.assertRegex(self.script, r'cp .*\bmidi-shimmer-tui\b.*~/bin/')

    def test_installs_the_web_ui(self):
        self.assertIn('web/index.html', self.script)
        self.assertRegex(self.script, r'~/bin/web')

    def test_web_ui_assets_are_present_in_the_repo(self):
        self.assertTrue(os.path.isfile(os.path.join(ROOT, 'web', 'index.html')))
        self.assertTrue(os.path.isdir(os.path.join(ROOT, 'web', 'static')))


if __name__ == '__main__':
    unittest.main()
