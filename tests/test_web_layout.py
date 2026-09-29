#!/usr/bin/env python3
"""Tests for the Live View layout (web/index.html)."""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def read_index():
    with open(os.path.join(ROOT, 'web', 'index.html')) as f:
        return f.read()


def css_rule(css, selector):
    match = re.search(re.escape(selector) + r'\s*\{([^}]*)\}', css)
    return match.group(1) if match else None


class ChordBoxLayoutTest(unittest.TestCase):

    def setUp(self):
        self.css = read_index()

    def test_chord_box_hugs_the_chord_instead_of_a_fixed_height(self):
        rule = css_rule(self.css, '#container')
        self.assertIsNotNone(rule)
        self.assertNotIn('min-height', rule)

    def test_chord_box_keeps_breathing_room_around_the_chord(self):
        rule = css_rule(self.css, '#container')
        padding = re.search(r'padding:\s*([^;]+);', rule).group(1)
        top, _, bottom = [p.strip() for p in padding.split()]
        self.assertTrue(top.endswith('px') and bottom.endswith('px'))
        self.assertGreaterEqual(int(bottom[:-2]), 20)

    def test_short_viewports_shrink_the_chord(self):
        media = re.search(r'@media \(max-height: 720px\) \{(.*?)\n        \}', self.css, re.S)
        self.assertIsNotNone(media)
        self.assertIn('#chord', media.group(1))


if __name__ == '__main__':
    unittest.main()
