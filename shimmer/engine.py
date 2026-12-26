"""Stereo FluidSynth -> Dragonfly Hall -> PipeWire-JACK playback."""

import os
import subprocess
import threading
import time

from .fluid import Synth


HALL_URI = 'https://github.com/michaelwillis/dragonfly-reverb'


def _graph():
    listing = subprocess.check_output(
        ['pw-jack', 'jack_lsp', '-c'], text=True, timeout=2)
    ports = {}
    current = None
    for line in listing.splitlines():
        if line.startswith((' ', '\t')):
            if current is not None:
                ports[current].add(line.strip())
        elif line:
            current = line
            ports[current] = set()
    return ports


def _outputs(ports):
    pairs = {}
    for port in ports:
        client, _, name = port.rpartition(':')
        right = {'playback_FL': 'playback_FR', 'playback_1': 'playback_2'}.get(name)
        if right and f'{client}:{right}' in ports:
            pairs[client] = (port, f'{client}:{right}') if client not in pairs else None
    return {name: pair for name, pair in pairs.items() if pair}


class Engine:
    def __init__(self, soundfont):
        self.soundfont = soundfont
        self._lock = threading.RLock()
        self._synth = None
        self._host = None
        self._client = f'shimmer-synth-{os.getpid()}'
        self._hall = f'shimmer-hall-{os.getpid()}'
        self._amount = 50

    def outputs(self):
        def preference(name):
            lower = name.lower()
            return ('analog' not in lower, 'built-in' not in lower and 'intern' not in lower)
        return sorted(_outputs(_graph()), key=preference)

    def start(self, output):
        with self._lock:
            self.stop()
            ports = _graph()
            pairs = _outputs(ports)
            if output not in pairs:
                raise RuntimeError(f'Audioausgang nicht verfügbar: {output}')
            if any(p.startswith((self._client + ':', self._hall + ':')) for p in ports):
                raise RuntimeError('JACK-Name bereits belegt')
            self._pair = pairs[output]
            self._synth = Synth(self.soundfont, self._client)
            self._start_hall()

    def _routes(self):
        return {
            self._client + ':left': self._hall + ':lv2_audio_in_1',
            self._client + ':right': self._hall + ':lv2_audio_in_2',
            self._hall + ':lv2_audio_out_1': self._pair[0],
            self._hall + ':lv2_audio_out_2': self._pair[1],
        }

    def _start_hall(self):
        try:
            self._host = subprocess.Popen(
                ['pw-jack', 'jalv', '-n', self._hall, HALL_URI],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
            routes = self._routes()
            required = set(routes) | set(routes.values())
            deadline = time.monotonic() + 3
            while True:
                if self._host.poll() is not None:
                    raise RuntimeError('Dragonfly Hall konnte nicht starten')
                ports = _graph()
                missing = required.difference(ports)
                if not missing:
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError('Fehlende JACK-Ports: ' + ', '.join(sorted(missing)))
                time.sleep(.03)
            self._set_hall(self._amount)
            for source, target in routes.items():
                if ports[source]:
                    raise RuntimeError(f'Unerwartete Verbindung an {source}')
                subprocess.check_call(
                    ['pw-jack', 'jack_connect', source, target], timeout=2)
            if not self.healthy():
                raise RuntimeError('JACK-Verbindung zum Hall unterbrochen')
        except Exception:
            self.stop()
            raise

    def _set_hall(self, amount):
        # Leave the direct signal alone. 50% is Dragonfly's 10/20 reference mix.
        self._host.stdin.write(
            f'set early_level {amount / 5:g}\nset late_level {amount * 2 / 5:g}\n')
        self._host.stdin.flush()
        self._amount = amount

    def apply(self, preset, volume, hall):
        with self._lock:
            if self._synth:
                self._synth.apply(preset, volume)
                if hall != self._amount:
                    self._set_hall(hall)

    def healthy(self):
        with self._lock:
            host = self._host
            if not host or host.poll() is not None:
                return False
        # Periodic discovery can take longer than a note. Keep MIDI responsive.
        ports = _graph()
        with self._lock:
            if self._host is not host or host.poll() is not None:
                return False
            return all(ports.get(src) == {dst} and dst in ports
                       for src, dst in self._routes().items())

    def send(self, message):
        with self._lock:
            if self._synth:
                self._synth.send(message)

    def panic(self):
        with self._lock:
            if self._synth:
                self._stop_hall()
                self._synth.panic()
                self._start_hall()

    def _stop_hall(self):
        host, self._host = self._host, None
        if host:
            if host.poll() is None:
                host.terminate()
                try:
                    host.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    host.kill()
                    host.wait()
            host.stdin.close()

    def stop(self):
        with self._lock:
            self._stop_hall()
            if self._synth:
                self._synth.close()
                self._synth = None
