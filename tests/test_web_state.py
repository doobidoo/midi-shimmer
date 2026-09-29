#!/usr/bin/env python3
"""Tests for the Live View web state snapshot (midi-shimmer-tui)."""

import importlib.util
import os
import threading
import unittest
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def load_module():
    path = os.path.join(ROOT, 'midi-shimmer-tui')
    spec = importlib.util.spec_from_loader(
        'midi_shimmer_tui', importlib.machinery.SourceFileLoader('midi_shimmer_tui', path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tui = load_module()


def make_studio(held=(), sustained=(), chord="Cmaj7", history=()):
    return SimpleNamespace(
        lock=threading.Lock(),
        held_notes=set(held),
        sustained_notes=set(sustained),
        current_chord=chord,
        chord_history=list(history),
    )


class BuildWebStateTest(unittest.TestCase):

    def test_reports_chord_history_and_active_notes(self):
        studio = make_studio(held=(60, 64, 67), chord="Cmaj7", history=["Cmaj7", "Fmaj7"])
        self.assertEqual(tui.build_web_state(studio), {
            "chord": "Cmaj7",
            "history": ["Cmaj7", "Fmaj7"],
            "held": [60, 64, 67],
            "sustained": [],
        })

    def test_sustained_notes_are_kept_apart_from_held_notes(self):
        studio = make_studio(held=(60,), sustained=(64, 67))
        state = tui.build_web_state(studio)
        self.assertEqual(state["held"], [60])
        self.assertEqual(state["sustained"], [64, 67])

    def test_note_held_and_sustained_is_reported_only_as_held(self):
        studio = make_studio(held=(60, 64), sustained=(60, 64))
        state = tui.build_web_state(studio)
        self.assertEqual(state["held"], [60, 64])
        self.assertEqual(state["sustained"], [])

    def test_history_is_capped_at_last_100_entries(self):
        studio = make_studio(history=[f"C{i}" for i in range(150)])
        state = tui.build_web_state(studio)
        self.assertEqual(len(state["history"]), 100)
        self.assertEqual(state["history"][0], "C50")
        self.assertEqual(state["history"][-1], "C149")

    def test_empty_studio_reports_empty_values(self):
        studio = make_studio(chord="")
        self.assertEqual(tui.build_web_state(studio), {
            "chord": "",
            "history": [],
            "held": [],
            "sustained": [],
        })


if __name__ == '__main__':
    unittest.main()
