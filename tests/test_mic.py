"""Microphone reverb routing without JACK or a sound card."""

import subprocess
import unittest
from unittest.mock import Mock, patch

from shimmer.mic import CONTROLS, HALL_URI, LEVELS, NAME, Reverb

OUTPUT = 'Scarlett 2i4 Line 1-2'
MIC = 'Scarlett 2i4 Input 1 Mic/Inst/Line:capture_MONO'
LEFT = OUTPUT + ':playback_FL'
RIGHT = OUTPUT + ':playback_FR'
ROUTES = [
    (MIC, f'{NAME}:lv2_audio_in_1'),
    (MIC, f'{NAME}:lv2_audio_in_2'),
    (f'{NAME}:lv2_audio_out_1', LEFT),
    (f'{NAME}:lv2_audio_out_2', RIGHT),
]


def graph(links=()):
    ports = {port: set() for port in (
        MIC, 'Scarlett 2i4 Input 2 Mic/Inst/Line:capture_MONO', LEFT, RIGHT,
        f'{NAME}:lv2_audio_in_1', f'{NAME}:lv2_audio_in_2',
        f'{NAME}:lv2_audio_out_1', f'{NAME}:lv2_audio_out_2')}
    for source, target in links:
        ports[source].add(target)
    return ports


class ReverbTest(unittest.TestCase):
    def setUp(self):
        self.links = []
        self.hosts = []
        self.listing = patch('shimmer.mic._graph',
                             side_effect=lambda: graph(self.links)).start()
        self.outputs = patch('shimmer.mic._outputs',
                             side_effect=lambda _: {OUTPUT: (LEFT, RIGHT)}).start()
        self.launch = patch('subprocess.Popen', side_effect=self._launch).start()
        self.connect = patch('subprocess.check_call', side_effect=self._connect).start()
        self.addCleanup(patch.stopall)
        self.reverb = Reverb()
        self.addCleanup(self.reverb.close)

    def _launch(self, command, **kwargs):
        host = Mock()
        host.poll.return_value = None
        host.terminate.side_effect = lambda: setattr(host.poll, 'return_value', 0)
        self.hosts.append(host)
        self.assertEqual(command, ['pw-jack', 'jalv', '-n', NAME, HALL_URI])
        self.assertEqual(kwargs, {'stdin': subprocess.PIPE, 'stdout': subprocess.DEVNULL,
                                  'text': True})
        return host

    def _connect(self, command, **kwargs):
        self.assertEqual(command[:2], ['pw-jack', 'jack_connect'])
        self.links = [(src, dst) for src, dst in self.links
                      if (src, dst) != (command[-2], command[-1])]
        self.links.append((command[-2], command[-1]))

    def test_starts_dragonfly_and_routes_microphone_wet_to_headphones(self):
        self.reverb.start(OUTPUT, LEVELS)
        host = self.hosts[0]
        self.assertEqual(host.stdin.write.call_args_list, [
            (('set ' + CONTROLS[key] + ' ' + str(LEVELS[key]) + '\n',),)
            for key in ('dry', 'early', 'late')
        ])
        host.stdin.flush.assert_called_once_with()
        self.assertEqual(self.links, ROUTES)
        self.assertTrue(self.reverb.active)
        self.assertTrue(self.reverb.healthy())

    def test_missing_microphone_or_output_is_reported(self):
        self.listing.side_effect = lambda: {name: targets for name, targets in graph().items()
                                           if name != MIC}
        with self.assertRaisesRegex(RuntimeError, 'Mikrofon'):
            self.reverb.start(OUTPUT, LEVELS)
        self.listing.side_effect = lambda: graph()
        with self.assertRaisesRegex(RuntimeError, 'Mikrofon'):
            self.reverb.start('Other', LEVELS)
        self.assertFalse(self.reverb.active)
        self.assertFalse(self.reverb.healthy())

    def test_dead_host_and_missing_hall_ports_are_reported(self):
        dead = Mock()
        dead.poll.return_value = 0
        self.launch.side_effect = None
        self.launch.return_value = dead
        with self.assertRaisesRegex(RuntimeError, 'starten'):
            self.reverb.start(OUTPUT, LEVELS)
        self.assertFalse(self.reverb.active)
        self.launch.side_effect = self._launch
        self.listing.side_effect = lambda: {name: targets for name, targets in graph().items()
                                           if name != f'{NAME}:lv2_audio_in_2'}
        with patch('shimmer.mic.monotonic', side_effect=[0, 1, 4]):
            with self.assertRaisesRegex(RuntimeError, 'Fehlende JACK-Ports'):
                self.reverb.start(OUTPUT, LEVELS)
        self.listing.side_effect = lambda: graph(ROUTES[:-1])
        with self.assertRaisesRegex(RuntimeError, 'unterbrochen'):
            self.reverb.start(OUTPUT, LEVELS)

    def test_apply_updates_only_changed_levels_and_ignores_dead_host(self):
        self.reverb.start(OUTPUT, LEVELS)
        host = self.hosts[0]
        host.stdin.write.reset_mock()
        self.reverb.apply(LEVELS)
        host.stdin.write.assert_not_called()
        changed = {'dry': 40, 'early': 20, 'late': 50}
        self.reverb.apply(changed)
        self.assertEqual(host.stdin.write.call_args_list, [
            (('set ' + CONTROLS[key] + ' ' + str(changed[key]) + '\n',),)
            for key in ('dry', 'early', 'late')
        ])
        host.terminate()
        host.stdin.write.reset_mock()
        self.reverb.apply(LEVELS)
        host.stdin.write.assert_not_called()
        self.assertEqual(self.reverb.levels, changed)

    def test_close_kills_a_host_that_ignores_termination(self):
        self.reverb.start(OUTPUT, LEVELS)
        host = self.hosts[0]
        host.poll.return_value = None
        with patch.object(host, 'wait', side_effect=[subprocess.TimeoutExpired('jalv', 1), None]):
            self.reverb.close()
        host.kill.assert_called_once_with()
        host.stdin.close.assert_called_once_with()
        self.assertFalse(self.reverb.active)
        self.assertFalse(self.reverb.healthy())
        self.reverb.close()


if __name__ == '__main__':
    unittest.main()
