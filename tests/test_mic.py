"""Microphone reverb routing without JACK or a sound card."""

import signal
import subprocess
import unittest
from unittest.mock import Mock, patch

from shimmer.mic import HALL_URI, NAME, Reverb, main


MIC = 'Scarlett 2i4 Input 1 Mic/Inst/Line:capture_MONO'
LEFT = 'Scarlett 2i4 Line 1-2:playback_FL'
RIGHT = 'Scarlett 2i4 Line 1-2:playback_FR'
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
        self.addCleanup(patch.stopall)
        self.launch = patch('subprocess.Popen', side_effect=self._launch).start()
        self.connect = patch('subprocess.check_call', side_effect=self._connect).start()
        self.reverb = Reverb()
        self.addCleanup(self.reverb.stop)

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
        self.reverb._start()
        host = self.hosts[0]
        self.assertEqual(host.stdin.write.call_args_list, [
            (('set dry_level 60\n',),), (('set early_level 10\n',),), (('set late_level 30\n',),),
        ])
        host.stdin.flush.assert_called_once_with()
        self.assertEqual(self.links, ROUTES)
        self.assertTrue(self.reverb.healthy())

    def test_missing_microphone_or_output_is_reported(self):
        self.listing.side_effect = lambda: {name: targets for name, targets in graph().items()
                                           if name != MIC}
        with self.assertRaisesRegex(RuntimeError, 'Mikrofon'):
            self.reverb._start()
        self.listing.side_effect = lambda: {name: targets for name, targets in graph().items()
                                           if name not in (LEFT, RIGHT)}
        with self.assertRaisesRegex(RuntimeError, 'Mikrofon'):
            self.reverb._start()
        self.assertFalse(self.reverb.healthy())

    def test_dead_host_and_missing_hall_ports_are_reported(self):
        dead = Mock()
        dead.poll.return_value = 0
        self.launch.side_effect = None
        self.launch.return_value = dead
        with self.assertRaisesRegex(RuntimeError, 'starten'):
            self.reverb._start()
        self.assertFalse(self.reverb.healthy())
        self.launch.side_effect = self._launch
        self.listing.side_effect = lambda: {name: targets for name, targets in graph().items()
                                           if name != f'{NAME}:lv2_audio_in_2'}
        with patch('shimmer.mic.monotonic', side_effect=[0, 1, 4]):
            with self.assertRaisesRegex(RuntimeError, 'Fehlende JACK-Ports'):
                self.reverb._start()
        self.listing.side_effect = lambda: graph(ROUTES[:-1])
        with self.assertRaisesRegex(RuntimeError, 'unterbrochen'):
            self.reverb._start()

    def test_run_waits_and_retries_when_microphone_is_absent(self):
        self.listing.side_effect = lambda: {name: targets for name, targets in graph().items()
                                           if name != MIC}
        self.reverb.stop_event.wait = Mock(side_effect=lambda _: self.reverb.stop_event.set())
        with self.assertLogs(level='WARNING') as logs:
            self.reverb.run()
        self.assertEqual(len(logs.output), 1)
        self.assertIn('Mikrofon', logs.output[0])
        self.assertFalse(self.hosts)
        self.reverb.stop_event.wait.assert_called_once_with(2)

    def test_run_reconnects_when_a_link_drops_and_stops_on_signal(self):
        self.reverb._start()

        def wait(_timeout):
            if len(self.hosts) == 1:
                self.links.pop()
            else:
                self.reverb.stop_event.set()

        self.reverb.stop_event.wait = Mock(side_effect=wait)
        with patch('signal.signal') as handler:
            self.reverb.run()
        self.assertEqual(len(self.hosts), 2)
        self.assertEqual(self.links, ROUTES)
        self.assertEqual([call.args[0] for call in handler.call_args_list],
                         [signal.SIGINT, signal.SIGTERM])
        self.assertFalse(self.reverb.healthy())

    def test_stop_kills_a_host_that_ignores_termination(self):
        self.reverb._start()
        host = self.hosts[0]
        host.poll.return_value = None
        with patch.object(host, 'wait', side_effect=[subprocess.TimeoutExpired('jalv', 1), None]):
            self.reverb.stop()
        host.kill.assert_called_once_with()
        host.stdin.close.assert_called_once_with()
        self.assertFalse(self.reverb.healthy())

    def test_main_creates_and_runs_reverb(self):
        instance = Mock()
        with patch('shimmer.mic.Reverb', return_value=instance):
            main()
        instance.run.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
