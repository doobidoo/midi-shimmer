"""Wet Dragonfly Hall reverb for the Focusrite microphone."""

import logging
import signal
import subprocess
from threading import Event
from time import monotonic, sleep

from .engine import HALL_URI, _graph, _outputs

NAME = 'mic-hall'
INPUT = 'Input 1 Mic'
OUTPUT = 'Scarlett 2i4 Line 1-2'
LEVELS = {'dry_level': 60, 'early_level': 10, 'late_level': 30}


class Reverb:
    def __init__(self, input_hint=INPUT, output_hint=OUTPUT, levels=None):
        self.input_hint = input_hint
        self.output_hint = output_hint
        self.levels = dict(LEVELS if levels is None else levels)
        self._host = None
        self._routes = []
        self.stop_event = Event()

    def _start(self):
        ports = _graph()
        sources = [port for port in ports
                   if port.endswith(':capture_MONO') and self.input_hint in port]
        pairs = _outputs(ports)
        pair = next((p for name, p in pairs.items() if self.output_hint in name), None)
        if len(sources) != 1 or not pair:
            raise RuntimeError('Mikrofon oder Audioausgang nicht verfügbar')
        source = sources[0]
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
        for key, value in self.levels.items():
            host.stdin.write(f'set {key} {value}\n')
        host.stdin.flush()
        routes = [(source, f'{NAME}:lv2_audio_in_1'),
                  (source, f'{NAME}:lv2_audio_in_2'),
                  (f'{NAME}:lv2_audio_out_1', pair[0]),
                  (f'{NAME}:lv2_audio_out_2', pair[1])]
        for src, dst in routes:
            subprocess.check_call(['pw-jack', 'jack_connect', src, dst], timeout=2)
        self._routes = routes
        if not self.healthy():
            raise RuntimeError('JACK-Verbindung zum Mikrofon-Hall unterbrochen')

    def healthy(self):
        host = self._host
        if not host or host.poll() is not None or not self._routes:
            return False
        ports = _graph()
        return all(dst in ports.get(src, ()) for src, dst in self._routes)

    def run(self):
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: self.stop_event.set())
        while not self.stop_event.is_set():
            if not self.healthy():
                try:
                    self._start()
                except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                    logging.warning('Mikrofon-Hall: %s', exc)
                    self.stop()
                    self.stop_event.wait(2)
            else:
                self.stop_event.wait(2)
        self.stop()

    def stop(self):
        host, self._host = self._host, None
        self._routes = []
        if host:
            if host.poll() is None:
                host.terminate()
                try:
                    host.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    host.kill()
                    host.wait()
            host.stdin.close()


def main():
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    Reverb().run()
