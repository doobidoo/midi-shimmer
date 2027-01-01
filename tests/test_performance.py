"""Live MIDI analysis and routing without a connected keyboard."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from shimmer.performance import MidiInput, Performance


class PerformanceTest(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.player = Performance(self.sent.append)

    def play(self, *notes, velocity=96):
        for note in notes:
            self.player.feed([0x93, note, velocity])

    def test_high_and_low_notes_contribute_to_analysis(self):
        self.play(16, 96, 103)
        self.assertEqual(self.player.snapshot(), {
            'chord': 'C/E', 'held': [16, 96, 103], 'sustained': [], 'history': [],
        })
        self.assertEqual(self.sent, [[144, 16, 96], [144, 96, 96], [144, 103, 96]])

    def test_pedal_threshold_retrigger_and_velocity_zero(self):
        self.play(60, 64, 67)
        self.player.feed([0xB3, 64, 64])
        self.play(60, velocity=0)
        self.player.feed([0x83, 64, 27])
        self.player.feed([0x83, 75, 0])
        self.assertEqual(self.player.snapshot(), {
            'chord': 'C', 'held': [67], 'sustained': [60, 64], 'history': ['C'],
        })
        self.play(64)
        self.assertEqual(self.player.snapshot()['sustained'], [60])
        self.player.feed([0xB3, 64, 63])
        self.assertEqual(self.player.snapshot()['held'], [64, 67])
        self.assertEqual(self.player.snapshot()['sustained'], [])
        self.assertEqual(self.sent[-1], [176, 64, 63])

    def test_resume_replays_held_and_sustained_at_original_velocity(self):
        self.play(60, velocity=61)
        self.player.feed([0xb0, 64, 127])
        self.play(60, velocity=0)
        self.play(64, velocity=87)
        self.sent.clear()
        self.player.revoice(lambda: self.sent.append('change'), resume=True)
        self.assertEqual(self.sent, ['change', [176, 64, 127], [144, 60, 61],
                                     [128, 60, 0], [144, 64, 87]])
        self.player.feed([0xb0, 64, 0])
        self.assertEqual(self.player.snapshot()['sustained'], [])

    def test_revoice_discards_previous_notes_and_restores_current_pedal(self):
        self.play(60, 64, 67)
        self.player.feed([0xB3, 64, 80])
        self.player.feed([0xB3, 64, 90])
        self.play(60, velocity=0)
        self.sent.clear()
        self.player.revoice(lambda: self.sent.append('change'))
        self.assertEqual(self.sent, ['change', [0xB0, 64, 90]])
        self.assertEqual(self.player.snapshot(), {
            'held': [], 'sustained': [], 'history': ['C'], 'chord': '',
        })
        self.play(61)
        self.play(61, velocity=0)
        self.assertEqual(self.player.snapshot()['sustained'], [61])
        self.player.feed([0xB0, 64, 0])
        self.player.revoice(lambda: self.sent.append('change'))
        self.assertEqual(self.sent[-1], 'change')

    def test_panic_clears_pending_chord_and_resets_pedal(self):
        self.play(60, 64, 67)
        self.player.feed([0xB0, 64, 127])
        self.play(60, velocity=0)
        self.play(71)
        self.player.clear()
        self.assertEqual(self.player.snapshot(), {
            'chord': '', 'held': [], 'sustained': [], 'history': ['C'],
        })
        self.play(127)
        self.play(127, velocity=0)
        self.assertEqual(self.player.snapshot()['sustained'], [])

    def test_engine_panic_is_dispatched_and_clears_held_notes_even_on_error(self):
        def panic():
            raise RuntimeError('audio disconnected')

        self.play(66)
        with self.assertRaisesRegex(RuntimeError, 'audio disconnected'):
            self.player.clear(panic)
        self.assertEqual(self.player.snapshot()['held'], [])

    def test_channel_reset_messages_release_notes(self):
        self.play(60)
        self.player.feed([0xB0, 64, 127])
        self.player.feed([0xB0, 123, 0])  # all notes off, sustain still active
        self.assertEqual(self.player.snapshot()['held'], [])
        self.assertEqual(self.player.snapshot()['sustained'], [60])
        self.play(64)
        self.player.feed([0xB0, 121, 0])  # reset all controllers
        self.assertEqual(self.player.snapshot()['sustained'], [])
        self.assertEqual(self.player.snapshot()['held'], [64])
        self.player.feed([0xB0, 120, 0])  # all sound off
        self.assertEqual(self.player.snapshot()['held'], [])

    def test_peak_voicing_settles_even_without_browser_polling(self):
        with patch('shimmer.performance.monotonic', return_value=10) as clock:
            self.play(60, 64, 67)
            clock.return_value = 10.39
            self.assertEqual(self.player.snapshot()['history'], [])
            clock.return_value = 10.41
            self.play(71)
            self.assertEqual(self.player.snapshot()['history'], ['C'])
            self.play(60, 64, 67, 71, velocity=0)
            self.assertEqual(self.player.snapshot()['history'], ['C', 'Cmaj7'])

    def test_history_settles_while_holding_and_deduplicates_on_release(self):
        with patch('shimmer.performance.monotonic', return_value=1) as clock:
            self.play(60, 64, 67)
            clock.return_value = 2
            self.assertEqual(self.player.snapshot()['history'], ['C'])
            self.play(60, 64, 67, velocity=0)
            self.assertEqual(self.player.snapshot()['history'], ['C'])

    def test_history_only_includes_last_hundred_voicings(self):
        for index in range(101):
            notes = (60, 64, 67) if index % 2 == 0 else (62, 65, 69)
            self.play(*notes)
            self.play(*notes, velocity=0)
        self.assertEqual(self.player.snapshot()['history'], ['Dm', 'C'] * 50)

    def test_malformed_and_system_messages_cannot_change_sound(self):
        for message in (None, [], [0xF8], [0xF0, 1, 2], [0x90, 60], [0x90, 60, -1],
                        [0x90, 128, 10], [0x90, '60', 10], [0x9F, 60, 80, 1]):
            self.player.feed(message)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.player.snapshot()['held'], [])

    def test_preset_controls_are_reserved_for_browser(self):
        for message in ([0xC5, 16], [0xB5, 0, 16], [0xB5, 32, 7], [0xB5, 7, 127],
                        [0xB5, 1, 15], [0xE5, 0, 63]):
            self.player.feed(message)
        self.assertEqual(self.sent, [[0xB0, 1, 15], [0xE0, 0, 63]])


class VirtualKeyboard:
    def __init__(self, ports):
        self.deleted = False
        self.get_ports = ports.copy
        self.callback = self.opened = None

    def open_port(self, index):
        self.opened = self.get_ports()[index]

    def set_callback(self, callback):
        self.callback = callback

    def cancel_callback(self):
        self.callback = None

    def close_port(self):
        self.opened = None

    def delete(self):
        self.opened = None
        self.deleted = True


class MidiInputTest(unittest.TestCase):
    def setUp(self):
        self.names = ['System:Announce 0:1', 'Midi Through:Midi Through Port-0 14:0',
                      'nanoKONTROL2 16:0', 'Yamaha:S90 ES 20:1', 'PipeWire 30:0']
        self.devices = []

        def create():
            device = VirtualKeyboard(self.names)
            self.devices.append(device)
            return device

        module = patch.dict(sys.modules, rtmidi=SimpleNamespace(MidiIn=create))
        module.start()
        self.addCleanup(module.stop)
        self.seq = SimpleNamespace(read_text=lambda **_: '\n'.join(
            f'Client 130 : "RtMidiIn Client" [User Legacy]\n'
            f'  Port   0 : "RtMidi input" (-We-)\n'
            f'    Connected From: {d.opened.rsplit(" ", 1)[1]}\n'
            for d in self.devices if d.opened))
        seq = patch('shimmer.performance.SEQ_CLIENTS', self.seq)
        seq.start()
        self.addCleanup(seq.stop)
        self.received = []
        self.midi = MidiInput(self.received.append)
        self.addCleanup(self.midi.close)

    def test_filters_clients_and_reselects_after_id_change(self):
        self.assertEqual(self.midi.ports(), ['Yamaha:S90 ES'])
        self.names[:] = ['Yamaha:S90 ES 80:1']
        self.midi.select('Yamaha:S90 ES')
        port = self.devices[-1]
        self.assertEqual(port.opened, 'Yamaha:S90 ES 80:1')
        callback = port.callback
        callback(([144, 60, 70], 0.01), None)
        self.midi.select('')
        self.assertIsNone(port.opened)
        callback(([144, 61, 70], 0.01), None)
        self.assertEqual(self.received, [[144, 60, 70]])

    def test_scans_and_closed_ports_release_native_clients(self):
        for _ in range(8):
            self.midi.ports()
        with self.assertRaises(ValueError):
            self.midi.select('missing')
        self.midi.select('Yamaha:S90 ES')
        self.midi.close()
        self.assertTrue(all(d.deleted for d in self.devices))

    def test_connection_tracks_raw_identity_across_reorder_and_replug(self):
        self.assertFalse(self.midi.connected())
        self.midi.select('Yamaha:S90 ES')
        self.names.insert(0, 'New device 17:0')
        self.assertTrue(self.midi.connected())
        self.names[4] = 'Yamaha:S90 ES 99:1'
        self.assertFalse(self.midi.connected())
        self.midi.select('Yamaha:S90 ES')
        self.assertTrue(self.midi.connected())
        self.names.clear()
        self.assertEqual(self.midi.ports(), [])
        self.names.append('Yamaha:S90 ES 99:1')
        self.assertFalse(self.midi.connected())
        self.midi.close()
        self.assertFalse(self.midi.connected())

    def test_dropped_alsa_subscription_is_detected_and_restored(self):
        seq_text = '''Client  20 : "Yamaha" [Kernel Legacy]
  Port   1 : "S90 ES" (RWeX) [In/Out]
    Connecting To: 130:0
Client 130 : "RtMidiIn Client" [User Legacy]
  Port   0 : "RtMidi input" (-We-) [Out]
    Connected From: 20:1
'''
        live = self.seq.read_text
        self.seq.read_text = lambda **_: seq_text
        self.midi.select('Yamaha:S90 ES')
        self.assertTrue(self.midi.connected())
        seq_text = seq_text.replace('    Connected From: 20:1\n', '')
        self.assertFalse(self.midi.connected())
        self.seq.read_text = live
        self.midi.select('Yamaha:S90 ES')
        self.assertTrue(self.midi.connected())
        self.assertEqual(self.devices[-1].opened, 'Yamaha:S90 ES 20:1')

    def test_port_change_during_open_cannot_subscribe_to_wrong_device(self):
        def unplug(device, index):
            self.names.pop(index)
            device.opened = self.names[index]

        with patch.object(VirtualKeyboard, 'open_port', unplug):
            with self.assertRaises(ValueError):
                self.midi.select('Yamaha:S90 ES')
        self.assertIsNone(self.devices[-1].opened)

    def test_missing_and_ambiguous_names_are_never_guessed(self):
        self.names.append('Yamaha:S90 ES 21:1')
        self.assertEqual(self.midi.ports(), [])
        for name in ('Yamaha:S90 ES', 'Unknown', 'nanoKONTROL2'):
            with self.assertRaises(ValueError):
                self.midi.select(name)
