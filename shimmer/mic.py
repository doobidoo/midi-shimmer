"""Wet Dragonfly Hall reverb for the Focusrite microphone."""

import subprocess
from time import monotonic, sleep

from .engine import HALL_URI, _graph, _outputs

NAME = 'mic-hall'
INPUT = 'Input 1 Mic'
LEVELS = {'dry': 60, 'early': 10, 'late': 30}
CONTROLS = {'dry': 'dry_level', 'early': 'early_level', 'late': 'late_level'}


class Reverb:
    def __init__(self, input_hint=INPUT):
        self.input_hint = input_hint
        self.levels = {}
        self._host = None
        self._routes = []

    @property
    def active(self):
        return self._host is not None and self._host.poll() is None

    def start(self, output, levels):
        ports = _graph()
        sources = [port for port in ports
                   if port.endswith(':capture_MONO') and self.input_hint in port]
        pairs = _outputs(ports)
        if len(sources) != 1 or output not in pairs:
            raise RuntimeError('Mikrofon oder Audioausgang nicht verfügbar')
        source = sources[0]
        pair = pairs[output]
        host = subprocess.Popen(
            ['pw-jack', 'jalv', '-n', NAME, HALL_URI],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
        self._host = host
        required = {source, pair[0], pair[1],
                    f'{NAME}:lv2_audio_in_1', f'{NAME}:lv2_audio_in_2',
                    f'{NAME}:lv2_audio_out_1', f'{NAME}:lv2_audio_out_2'}
        deadline = monotonic() + 3
        while True:
            if host.poll() is not None:
                raise RuntimeError('Dragonfly Hall konnte nicht starten')
            ports = _graph()
            if required.issubset(ports):
                break
            if monotonic() >= deadline:
                raise RuntimeError('Fehlende JACK-Ports: ' + ', '.join(sorted(required - set(ports))))
            sleep(.03)
        routes = [(source, f'{NAME}:lv2_audio_in_1'),
                  (source, f'{NAME}:lv2_audio_in_2'),
                  (f'{NAME}:lv2_audio_out_1', pair[0]),
                  (f'{NAME}:lv2_audio_out_2', pair[1])]
        for src, dst in routes:
            subprocess.check_call(['pw-jack', 'jack_connect', src, dst], timeout=2)
        self._routes = routes
        if not self.healthy():
            raise RuntimeError('JACK-Verbindung zum Mikrofon-Hall unterbrochen')
        self.apply(levels)

    def apply(self, levels):
        host = self._host
        if not host or host.poll() is not None or dict(levels) == self.levels:
            return
        for key, value in levels.items():
            host.stdin.write(f'set {CONTROLS[key]} {value}\n')
        host.stdin.flush()
        self.levels = dict(levels)

    def healthy(self):
        if not self.active or not self._routes:
            return False
        ports = _graph()
        return all(dst in ports.get(src, ()) for src, dst in self._routes)

    def close(self):
        host, self._host = self._host, None
        self._routes = []
        self.levels = {}
        if host:
            if host.poll() is None:
                host.terminate()
                try:
                    host.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    host.kill()
                    host.wait()
            host.stdin.close()
