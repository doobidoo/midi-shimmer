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
        self.init()

    def init(self):
        self.studio = Studio(self.engine, self.path, lambda feed: self.midi)
        self.studio.refresh()
        self.client = create_app(self.studio).test_client()

    def control(self, action, value=None, code=200):
        response = self.client.post('/api/control', json=dict(action=action, value=value),
                                    headers={'Origin': 'http://localhost'})
        self.assertEqual(response.status_code, code, response.data)
        return response.json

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
