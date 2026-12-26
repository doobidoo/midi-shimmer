"""The FluidSynth 2.x API subset used by the browser instrument."""

import ctypes as c
import os


EFFECTS = {
    'REVERB_ROOM': 'reverb_group_roomsize',
    'REVERB_DAMP': 'reverb_group_damp',
    'REVERB_WIDTH': 'reverb_group_width',
    'REVERB_LEVEL': 'reverb_group_level',
    'CHORUS_DEPTH': 'chorus_group_depth',
    'CHORUS_NR': 'chorus_group_nr',
    'CHORUS_LEVEL': 'chorus_group_level',
    'CHORUS_SPEED': 'chorus_group_speed',
}


def _library():
    lib = c.CDLL('libfluidsynth.so.3')
    ptr, integer, string = c.c_void_p, c.c_int, c.c_char_p

    def bind(name, result, *args):
        fn = getattr(lib, name)
        fn.restype = result
        fn.argtypes = args

    bind('new_fluid_settings', ptr)
    bind('new_fluid_synth', ptr, ptr)
    bind('new_fluid_audio_driver', ptr, ptr, ptr)
    for kind in ('settings', 'synth', 'audio_driver'):
        bind('delete_fluid_' + kind, None, ptr)
    for kind, value in [('str', string), ('int', integer), ('num', c.c_double)]:
        bind('fluid_settings_set' + kind, integer, ptr, string, value)
    bind('fluid_synth_sfload', integer, ptr, string, integer)
    bind('fluid_synth_program_select', integer, ptr, integer, integer, integer, integer)
    bind('fluid_synth_set_gain', None, ptr, c.c_float)
    for key, effect in EFFECTS.items():
        bind('fluid_synth_set_' + effect, integer, ptr, integer,
             integer if key == 'CHORUS_NR' else c.c_double)
    for name, count in [('noteon', 3), ('noteoff', 2), ('cc', 3), ('pitch_bend', 2),
                        ('channel_pressure', 2), ('key_pressure', 3),
                        ('all_sounds_off', 1), ('system_reset', 0)]:
        bind('fluid_synth_' + name, integer, ptr, *([integer] * count))
    return lib


class Synth:
    def __init__(self, soundfont, client):
        lib = self.lib = _library()
        self.driver = self.synth = self.preset = None
        settings = self.settings = lib.new_fluid_settings()
        if not settings:
            raise RuntimeError('FluidSynth-Einstellungen fehlen')
        try:
            for kind, key, value in [
                    ('str', b'audio.driver', b'jack'),
                    ('str', b'audio.jack.id', client.encode()),
                    ('int', b'audio.jack.autoconnect', 0),
                    ('num', b'synth.sample-rate', 48000.0),
                    ('int', b'synth.chorus.active', 1),
                    ('int', b'synth.reverb.active', 1)]:
                if getattr(lib, 'fluid_settings_set' + kind)(settings, key, value):
                    raise RuntimeError(f'FluidSynth: {key.decode()}')
            self.synth = lib.new_fluid_synth(settings)
            if not self.synth:
                raise RuntimeError('FluidSynth konnte nicht starten')
            self.font = lib.fluid_synth_sfload(self.synth, os.fsencode(soundfont), 1)
            if self.font < 0:
                raise RuntimeError(f'SoundFont nicht geladen: {soundfont}')
            self.driver = lib.new_fluid_audio_driver(settings, self.synth)
            if not self.driver:
                raise RuntimeError('FluidSynth: JACK-Ausgabe nicht verfügbar')
        except Exception:
            self.close()
            raise

    def apply(self, preset, volume):
        if preset != self.preset:
            if self.preset is not None:
                self._silence()
            for channel in range(16):
                if self.lib.fluid_synth_program_select(
                        self.synth, channel, self.font, 0, int(preset['GM_PROGRAM'])):
                    raise RuntimeError('FluidSynth: Programm fehlt im SoundFont')
            for key, effect in EFFECTS.items():
                value = int(preset[key]) if key == 'CHORUS_NR' else preset[key]
                if getattr(self.lib, 'fluid_synth_set_' + effect)(self.synth, -1, value):
                    raise RuntimeError(f'FluidSynth: {key} ungültig')
            self.preset = preset.copy()
        self.volume = volume
        self.lib.fluid_synth_set_gain(self.synth, volume / 100)

    def send(self, message):
        if len(message) < 2:
            return
        kind, channel = message[0] & 0xf0, message[0] & 15
        key = message[1]
        if kind == 0xd0:
            self.lib.fluid_synth_channel_pressure(self.synth, channel, key)
            return
        if len(message) < 3:
            return
        value = message[2]
        if kind == 0x90 and value:
            self.lib.fluid_synth_noteon(self.synth, channel, key, value)
        elif kind in (0x80, 0x90):
            self.lib.fluid_synth_noteoff(self.synth, channel, key)
        elif kind == 0xb0 and key not in (0, 7, 32):
            self.lib.fluid_synth_cc(self.synth, channel, key, value)
        elif kind == 0xe0:
            self.lib.fluid_synth_pitch_bend(self.synth, channel, key + (value << 7))
        elif kind == 0xa0:
            self.lib.fluid_synth_key_pressure(self.synth, channel, key, value)

    def _silence(self):
        for channel in range(16):
            self.lib.fluid_synth_cc(self.synth, channel, 64, 0)
            self.lib.fluid_synth_all_sounds_off(self.synth, channel)

    def panic(self):
        self._silence()
        self.lib.fluid_synth_system_reset(self.synth)
        if self.preset is not None:
            preset, self.preset = self.preset, None
            self.apply(preset, self.volume)

    def close(self):
        if self.driver:
            self.lib.delete_fluid_audio_driver(self.driver)
        if self.synth:
            self.lib.delete_fluid_synth(self.synth)
        self.lib.delete_fluid_settings(self.settings)
