import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from shimmer.app import Studio, create_app, load_presets


class StudioTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'settings.json'
        self.engine = Mock()
        self.engine.outputs.return_value = ['Built-in', 'Scarlett']
        self.engine.healthy.return_value = True
        self.midi = Mock()
        self.midi.ports.return_value = []
        self.mic = Mock()
        self.mic.active = False
        self.mic.healthy.return_value = False
        self.init()

    def init(self):
        self.studio = Studio(self.engine, self.path, lambda feed: self.midi,
                             lambda: self.mic)
        self.studio.refresh()
        self.mic.reset_mock()
        self.mic.healthy.return_value = False
        self.mic.active = False
        self.client = create_app(self.studio).test_client()

    def control(self, action, value=None, code=200):
        response = self.client.post('/api/control', json=dict(action=action, value=value),
                                    headers={'Origin': 'http://localhost'})
        self.assertEqual(response.status_code, code, response.data)
        return response.json

    def test_idle_stops_audio_without_changing_settings_or_history(self):
        self.control('volume', 31)
        saved = self.path.read_bytes()
        self.studio.idle_file = self.path.parent / 'idle'
        self.studio.idle_file.touch()
        self.studio.refresh()
        self.engine.stop.assert_called_once()
        self.engine.outputs.reset_mock()
        self.studio.refresh()
        self.engine.outputs.assert_not_called()
        state = self.client.get('/api/state').json
        self.assertTrue(state['idle'] and state['audio'])
        self.assertFalse(state['ready'])
        self.studio.performance.feed([144, 60, 84])
        self.studio.performance.feed([144, 64, 100])
        self.studio.performance.feed([128, 64, 0])
        self.engine.send.reset_mock()
        self.studio.idle_file.unlink()
        self.studio.refresh()
        self.assertTrue(self.studio.state()['ready'])
        self.engine.send.assert_called_once_with([144, 60, 84])
        self.assertEqual(self.studio.state()['held'], [60])
        self.assertEqual(self.engine.apply.call_args.args[1], 31)
        self.assertEqual(saved, self.path.read_bytes())

    def test_starting_while_idle_listens_for_first_note_without_opening_audio(self):
        self.midi.ports.return_value = ['Yamaha']
        self.control('refresh')
        self.control('input', 'Yamaha')
        self.studio.close()
        self.midi.reset_mock()
        self.engine.reset_mock()
        studio = Studio(self.engine, self.path, lambda feed: self.midi)
        studio.idle_file = self.path.parent / 'idle'
        studio.idle_file.touch()
        studio.refresh()
        self.midi.select.assert_called_once_with('Yamaha')
        self.engine.start.assert_not_called()

    def test_idle_never_turns_on_disabled_audio(self):
        self.control('audio', False)
        self.engine.start.reset_mock()
        self.studio.idle_file = self.path.parent / 'idle'
        self.studio.idle_file.touch()
        self.studio.refresh()
        self.studio.idle_file.unlink()
        self.studio.refresh()
        self.engine.start.assert_not_called()
        self.assertFalse(self.studio.state()['audio'])

    def test_mic_reverb_follows_power_idle_and_levels(self):
        self.assertFalse(self.control('mic', True)['mic_ready'])
        self.mic.start.assert_called_once_with(
            'Built-in', {'dry': 60, 'early': 10, 'late': 30})
        self.mic.healthy.return_value = True
        self.mic.active = True
        state = self.control('mic_dry', 40)
        self.assertEqual((state['mic'], state['mic_ready'], state['mic_dry']),
                         (True, True, 40))
        self.mic.apply.assert_called_once_with({'dry': 40, 'early': 10, 'late': 30})
        self.mic.start.assert_called_once()
        self.control('mic_late', 55)
        self.control('mic_early', 20)
        self.assertEqual(self.mic.apply.call_args.args[0],
                         {'dry': 40, 'early': 20, 'late': 55})
        self.control('audio', False)
        self.mic.close.assert_called_once()
        self.mic.healthy.return_value = False
        self.mic.active = False
        self.control('audio', True)
        self.assertEqual(self.mic.start.call_count, 2)
        self.init()
        state = self.client.get('/api/state').json
        self.assertEqual((state['mic'], state['mic_dry'], state['mic_early'], state['mic_late']),
                         (True, 40, 20, 55))

    def test_mic_reverb_stops_in_idle_and_on_shutdown(self):
        self.control('mic', True)
        self.mic.healthy.return_value = True
        self.studio.idle_file = self.path.parent / 'idle'
        self.studio.idle_file.touch()
        self.studio.refresh()
        self.assertTrue(self.studio.state()['idle'])
        self.mic.close.assert_called_once()
        self.studio.idle_file.unlink()
        self.mic.healthy.return_value = False
        self.studio.refresh()
        self.assertEqual(self.mic.start.call_count, 2)
        self.studio.close()
        self.assertEqual(self.mic.close.call_count, 2)

    def test_mic_start_failure_is_reported_without_stopping_audio(self):
        self.mic.start.side_effect = RuntimeError('Mikrofon fehlt')
        state = self.control('mic', True)
        self.assertEqual(state['error'], 'Mikrofon fehlt')
        self.assertTrue(state['ready'])
        self.mic.close.assert_called_once()
        self.assertEqual(self.control('mic', 'yes', 400)['error'],
                         'Unbekannte Einstellung oder ungültiger Wert')
        self.assertEqual(self.control('mic_dry', 101, 400)['error'],
                         'Unbekannte Einstellung oder ungültiger Wert')

    def test_views_share_one_studio(self):
        self.assertEqual(self.client.get('/api/chord').json['held'], [])
        for _ in range(2):
            state = self.client.get('/api/state').json
            self.assertEqual(len(state['presets']), 6)
            self.assertEqual(state['input'], '')
            self.assertTrue(state['ready'])
        self.engine.start.assert_called_once_with('Built-in')

    def test_settings(self):
        self.control('volume', 30)
        self.control('preset', 'Rhodes EP')
        self.assertEqual(self.engine.apply.call_args.args[0]['GM_PROGRAM'], 4)
        self.assertEqual(self.control('hall', 85)['volume'], 70)
        self.assertEqual(self.control('preset', 'Warm Shimmer')['volume'], 30)
        self.init()
        self.assertEqual(self.control('preset', 'Rhodes EP')['hall'], 85)
        self.assertEqual(self.control('reset')['hall'], 50)

    def test_midi_replug_and_port_failure(self):
        self.midi.ports.return_value = ['Yamaha']
        self.control('refresh')
        self.control('input', 'Yamaha')
        self.midi.connected.return_value = False
        self.control('refresh')
        self.assertEqual(self.midi.select.call_count, 2)
        self.studio.performance.feed([144, 72, 88])
        self.midi.ports.side_effect = RuntimeError('lost MIDI')
        self.assertEqual(self.control('refresh')['held'], [])

    def test_bad_preset_application_does_not_commit(self):
        self.engine.apply.side_effect = RuntimeError('bad parameter')
        with self.assertLogs(level='ERROR'):
            self.control('preset', 'Rhodes EP', 503)
        state = self.client.get('/api/state').json
        self.assertFalse(state['ready'])
        self.assertEqual(state['preset'], 'Warm Shimmer')
        self.assertIn('bad parameter', state['error'])

    def test_preset_after_pedal(self):
        for msg in [[144,60,90],[176,64,127],[128,60,0]]:
            self.studio.performance.feed(msg)
        self.assertEqual(self.control('preset','Halo Pad')['sustained'], [])
        self.engine.send.assert_called_with([176,64,127])

    def test_missing_device_no_fallback(self):
        self.midi.ports.return_value = ['Yamaha']
        self.control('refresh')
        self.control('input', 'Yamaha')
        self.control('output', 'Scarlett')
        self.engine.outputs.return_value = ['Built-in']
        self.midi.ports.return_value = []
        state = self.control('refresh')
        self.assertFalse(state['ready'])
        self.assertEqual(state['output'], 'Scarlett')
        self.engine.outputs.return_value.append('Scarlett')
        self.midi.ports.return_value = ['Yamaha']
        self.assertTrue(self.control('refresh')['ready'])
        self.midi.select.assert_called_with('Yamaha')

    def test_reject(self):
        for action, value in [('audio', 1), ('volume', -1), ('hall', 101),
                              ('input','unknown'), ('preset', []), ('bogus', None)]:
            self.control(action, value, 400)
        for headers in [{'Origin':'http://other'}, {'Host':'other'}]:
            self.assertEqual(self.client.post('/api/control', json={'action':'panic'},
                                              headers=headers).status_code, 403)

    def test_panic_and_stop(self):
        for msg in [[144,60,90],[176,64,127],[128,60,0]]:
            self.studio.performance.feed(msg)
        self.assertEqual(self.control('panic')['sustained'], [])
        self.engine.panic.assert_called_once()
        self.assertFalse(self.control('audio',False)['ready'])
        self.control('test',code=400)
        self.engine.stop.assert_called()

    def test_audio_failure_does_not_break_view(self):
        self.engine.healthy.return_value = False
        self.engine.start.side_effect = RuntimeError('missing')
        state = self.control('refresh')
        self.assertFalse(state['ready'])
        self.assertIn('missing', state['error'])
        self.assertEqual(self.client.get('/api/chord').status_code, 200)

    def test_preset_file_is_data(self):
        marker = self.path.parent / 'unexpected'
        (self.path.parent / 'warm-shimmer.conf').write_text('GAIN=$(touch ' + str(marker) + ')')
        self.assertEqual(load_presets(self.path.parent)['Warm Shimmer']['GAIN'], .6)
        self.assertFalse(marker.exists())
