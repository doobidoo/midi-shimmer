"""Audio routing and MIDI checks without JACK or a sound card."""

import unittest
from unittest.mock import Mock, patch

from shimmer.engine import Engine


class OutputTest(unittest.TestCase):
    def setUp(self):
        self.engine = Engine('test.sf2')
        listing = patch('subprocess.check_output', return_value="""HDMI:playback_FL
HDMI:playback_FR
Scarlett:playback_1
Scarlett:playback_2
Incomplete:playback_FL
   Unrelated:playback_FR
Built-in Audio Analog Stereo:playback_FL
Built-in Audio Analog Stereo:playback_FR
""")
        self.listing = listing.start()
        self.addCleanup(listing.stop)

    def test_complete_pairs_only_internal_first(self):
        outputs = self.engine.outputs()
        self.assertEqual(outputs[0], 'Built-in Audio Analog Stereo')
        self.assertCountEqual(outputs, ['Built-in Audio Analog Stereo', 'HDMI', 'Scarlett'])

    def test_removed_port_does_not_fall_back_to_internal(self):
        self.listing.return_value = "Internal:playback_FL\nInternal:playback_FR\n"
        with self.assertRaisesRegex(RuntimeError, 'Scarlett'):
            self.engine.start('Scarlett')
        self.assertFalse(self.engine.healthy())

    def test_no_device_is_valid(self):
        self.listing.return_value = ""
        self.assertEqual(self.engine.outputs(), [])
        self.engine.send([0x90, 60, 80])
        self.engine.panic()
        self.engine.stop()


class AudioTest(unittest.TestCase):
    def setUp(self):
        self.engine = Engine('test.sf2')
        self.hosts = []
        self.links = {}
        self.lib = Mock()
        for name in ['fluid_settings_setstr', 'fluid_settings_setint',
                     'fluid_settings_setnum', 'fluid_synth_program_select',
                     'fluid_synth_set_reverb_group_roomsize', 'fluid_synth_set_reverb_group_damp',
                     'fluid_synth_set_reverb_group_width', 'fluid_synth_set_reverb_group_level',
                     'fluid_synth_set_chorus_group_nr', 'fluid_synth_set_chorus_group_level',
                     'fluid_synth_set_chorus_group_speed', 'fluid_synth_set_chorus_group_depth']:
            getattr(self.lib, name).return_value = 0
        self.lib.fluid_synth_sfload.return_value = 7
        self.synth = self.lib.new_fluid_synth.return_value
        self.enterContext(patch('ctypes.CDLL', return_value=self.lib))
        self.enterContext(patch('subprocess.check_output', side_effect=self.listing))
        self.enterContext(patch('subprocess.check_call', side_effect=self.connect))
        self.enterContext(patch('subprocess.Popen', side_effect=self.launch))
        self.addCleanup(self.engine.stop)

    def launch(self, command, **kwargs):
        host = Mock()
        host.poll.return_value = None
        def terminate():
            host.poll.return_value = 0
            self.links.clear()
        host.terminate.side_effect = terminate
        self.hosts.append(host)
        self.hall = command[command.index('-n') + 1]
        return host

    def connect(self, command, **kwargs):
        self.links.setdefault(command[-2], set()).add(command[-1])

    def listing(self, command, **kwargs):
        ports = ['Internal:playback_FL', 'Internal:playback_FR',
                 'Scarlett:playback_FL', 'Scarlett:playback_FR']
        if self.hosts and self.hosts[-1].poll() is None:
            settings = self.lib.fluid_settings_setstr.call_args_list
            self.fluid = next(c.args[2].decode() for c in settings if c.args[1] == b'audio.jack.id')
            ports += [self.fluid + ':left', self.fluid + ':right']
            ports += [f'{self.hall}:lv2_audio_{direction}_{i}'
                      for direction in ('in', 'out') for i in (1, 2)]
        return ''.join(port + '\n' + ''.join('   ' + dest + '\n' for dest in self.links.get(port, ()))
                       for port in ports)

    def test_output_change_stops_old_host_and_connects_new_pair(self):
        self.engine.start('Internal')
        self.assertTrue(self.engine.healthy())
        self.engine.start('Scarlett')
        self.hosts[0].terminate.assert_called_once()
        self.assertEqual(self.links, {
            self.fluid + ':left': {self.hall + ':lv2_audio_in_1'},
            self.fluid + ':right': {self.hall + ':lv2_audio_in_2'},
            self.hall + ':lv2_audio_out_1': {'Scarlett:playback_FL'},
            self.hall + ':lv2_audio_out_2': {'Scarlett:playback_FR'},
        })
        self.links[self.fluid + ':left'].add('Internal:playback_FL')
        self.assertFalse(self.engine.healthy())

    def test_disconnected_chain_or_dead_plugin_is_unhealthy(self):
        self.engine.start('Internal')
        target = self.links.pop(self.fluid + ':left')
        self.assertFalse(self.engine.healthy())
        self.links[self.fluid + ':left'] = target
        self.hosts[0].poll.return_value = 1
        self.assertFalse(self.engine.healthy())

    def test_panic_clears_all_channels_discards_tail_and_allows_retrigger(self):
        self.engine.start('Internal')
        self.engine.send([0xBF, 64, 127])
        self.engine.send([0x9F, 100, 92])
        self.engine.send([0x9F, 100, 0])
        self.lib.fluid_synth_noteoff.assert_called_once_with(self.synth, 15, 100)
        self.engine.panic()
        for channel in range(16):
            self.lib.fluid_synth_cc.assert_any_call(self.synth, channel, 64, 0)
            self.lib.fluid_synth_all_sounds_off.assert_any_call(self.synth, channel)
        self.hosts[0].terminate.assert_called_once()
        self.assertEqual(len(self.hosts), 2)
        self.assertTrue(self.engine.healthy())
        self.engine.send([0x90, 65, 85])
        self.lib.fluid_synth_noteon.assert_called_with(self.synth, 0, 65, 85)

    def test_bad_soundfont_releases_synth_before_starting_plugin(self):
        self.lib.fluid_synth_sfload.return_value = -1
        with self.assertRaisesRegex(RuntimeError, 'test.sf2'):
            self.engine.start('Internal')
        self.assertFalse(self.hosts)
        self.lib.delete_fluid_synth.assert_called_once_with(self.synth)

    def test_preset_program_effects_and_continuous_controls(self):
        self.engine.start('Internal')
        preset = dict(GM_PROGRAM=4, REVERB_ROOM=.5, REVERB_DAMP=.4, REVERB_WIDTH=.8,
                      REVERB_LEVEL=.3, CHORUS_NR=3, CHORUS_DEPTH=8, CHORUS_SPEED=.3,
                      CHORUS_LEVEL=.5, GAIN=.7)
        self.engine.apply(preset, 70, 50)
        for channel in range(16):
            self.lib.fluid_synth_program_select.assert_any_call(self.synth, channel, 7, 0, 4)
        self.lib.fluid_synth_set_reverb_group_width.assert_called_with(self.synth, -1, .8)
        self.lib.fluid_synth_set_chorus_group_depth.assert_called_with(self.synth, -1, 8)
        self.engine.apply(preset, 23, 75)
        self.lib.fluid_synth_set_gain.assert_called_with(self.synth, .23)
        self.assertEqual(self.lib.fluid_synth_program_select.call_count, 16)
        controls = ''.join(c.args[0] for c in self.hosts[-1].stdin.write.call_args_list)
        self.assertIn('early_level', controls)
        self.assertIn('late_level', controls)
        self.assertIn('15', controls)
        self.assertIn('30', controls)

    def test_graph_inspection_does_not_block_midi(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        self.engine.start('Internal')
        entered, resume = Event(), Event()

        def slow_listing(*args, **kwargs):
            entered.set()
            resume.wait(timeout=2)
            return self.listing(*args, **kwargs)

        with patch('subprocess.check_output', side_effect=slow_listing), ThreadPoolExecutor(2) as pool:
            check = pool.submit(self.engine.healthy)
            try:
                self.assertTrue(entered.wait(timeout=1))
                pool.submit(self.engine.send, [0x90, 70, 90]).result(timeout=.3)
                self.lib.fluid_synth_noteon.assert_called_with(self.synth, 0, 70, 90)
            finally:
                resume.set()
            self.assertTrue(check.result())

    def test_failed_connection_cleans_up_driver_and_host(self):
        with patch('subprocess.check_call', side_effect=OSError('unavailable')):
            with self.assertRaisesRegex(OSError, 'unavailable'):
                self.engine.start('Internal')
        self.assertFalse(self.engine.healthy())
        self.hosts[0].terminate.assert_called_once()
        self.lib.delete_fluid_audio_driver.assert_called_once_with(
            self.lib.new_fluid_audio_driver.return_value)
