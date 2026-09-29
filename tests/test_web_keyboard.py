#!/usr/bin/env python3
"""Tests for the Live View keyboard range (web/index.html)."""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


def read_index():
    with open(os.path.join(ROOT, 'web', 'index.html')) as f:
        return f.read()


def keyboard_range(css):
    first = int(re.search(r'const FIRST_NOTE = (\d+);', css).group(1))
    octaves = int(re.search(r'const OCTAVES = (\d+);', css).group(1))
    last = first + octaves * 12 - 1
    name = lambda n: NOTE_NAMES[n % 12] + str(n // 12 - 1)
    return name(first), name(last), first, last


class KeyboardRangeTest(unittest.TestCase):

    def setUp(self):
        self.css = read_index()

    def test_keyboard_spans_c1_to_h6(self):
        low, high, first, last = keyboard_range(self.css)
        self.assertEqual(low, 'C1')
        self.assertEqual(high, 'B6')  # H in German notation
        self.assertEqual((first, last), (24, 95))

    def test_range_legend_shows_the_keyboard_extent(self):
        self.assertRegex(self.css, r"id=\"keyboard-range\"")
        self.assertRegex(self.css, r'noteName\(FIRST_NOTE\) \+ .+ noteName\(last - 1\)')

    def test_out_of_range_notes_are_reported(self):
        self.assertRegex(self.css, r'keyboard-offrange')


if __name__ == '__main__':
    unittest.main()
