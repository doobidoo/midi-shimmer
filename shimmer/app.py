"""Local browser control. One Studio per user, independent of browser tabs."""
from contextlib import suppress
from copy import deepcopy
import logging
import os
from pathlib import Path
import signal
import threading

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.serving import make_server

from .engine import Engine
from .mic import Reverb
from .performance import MidiInput, Performance
from .settings import CONFIG, ROOT, defaults, load, load_presets, percent, save

PORT = 5000


def soundfont():
    for folder in (Path.home() / '.local/share/midi-shimmer/soundfonts',
                   Path('/usr/share/sounds/sf2')):
        file = folder / 'MuseScore_General_Full.sf2'
        if file.is_file():
            return file
    return file


class Studio:
    def __init__(self, engine, path, midi_factory=MidiInput, mic_factory=Reverb):
        self.lock = threading.RLock()
        self.engine = engine
        self.performance = Performance(engine.send)
        self.midi = midi_factory(self.performance.feed)
        self.mic = mic_factory()
        self.presets = load_presets()
        self.path = path
        self.cfg = load(path, self.presets)
        self.inputs, self.outputs = [], []
        self.active_in = self.active_out = ''
        self.error = ''
        self.timer = None
        self.idle = False
        self.idle_file = None

    def state(self):
        with self.lock:
            values = {k: v for k, v in self.cfg.items() if k != 'levels'}
            return dict(**self.performance.snapshot(), **values, **self.levels,
                        inputs=self.inputs, outputs=self.outputs, ready=bool(self.active_out),
                        mic_ready=self.mic.active,
                        mic_dry=self.cfg['mic_levels']['dry'],
                        mic_early=self.cfg['mic_levels']['early'],
                        mic_late=self.cfg['mic_levels']['late'],
                        presets=list(self.presets), error=self.error, idle=self.idle)

    @property
    def levels(self):
        return self.cfg['levels'][self.cfg['preset']]

    def apply(self):
        if self.active_out:
            self.engine.apply(self.presets[self.cfg['preset']], self.levels['volume'],
                              self.levels['hall'])

    def _stop(self):
        self.active_out = ''
        if self.timer:
            self.timer.cancel()
            self.timer = None
        self.engine.stop()

    def close(self):
        with self.lock:
            try:
                self.midi.close()
            finally:
                self.mic.close()
                self._stop()

    def _input(self):
        self.inputs = self.midi.ports()
        name = self.cfg['input']
        if self.active_in and (self.active_in != name or name not in self.inputs
                               or not self.midi.connected()):
            self.active_in = ''
            self.midi.close()
            self.performance.clear(self.engine.panic if self.active_out else None)
        if name and name not in self.inputs:
            return 'MIDI-Eingang getrennt'
        if name and self.active_in != name:
            self.midi.select(name)
            self.active_in = name

    def _output(self):
        self.outputs = self.engine.outputs()
        name = self.cfg['output']
        if not name and self.outputs:
            name = self.cfg['output'] = self.outputs[0]
        if self.active_out and (self.active_out != name or not self.cfg['audio']
                                or name not in self.outputs or not self.engine.healthy()):
            self._stop()
        if self.cfg['audio'] and not self.active_out:
            if name not in self.outputs:
                return 'Audioausgang getrennt'
            self.engine.start(name)
            self.active_out = name
            self.performance.revoice(self.apply, resume=self.idle)

    def _mic(self):
        if not self.cfg['mic'] or (self.idle_file and self.idle_file.exists()) or not self.active_out:
            self.mic.close()
        elif not self.mic.healthy():
            self.mic.start(self.cfg['output'], self.cfg['mic_levels'])
        else:
            self.mic.apply(self.cfg['mic_levels'])

    def refresh(self):
        with self.lock:
            if self.idle_file and self.idle_file.exists():
                if not self.idle:
                    self._stop()
                    self.mic.close()
                    self.performance.clear()
                    self.idle = True
                    if not self.active_in:
                        try:
                            self.error = self._input() or ''
                        except Exception as exc:
                            self.error = str(exc)
                return
            errors = []
            for operation in (self._input, self._output, self._mic):
                try:
                    error = operation()
                    if error:
                        errors.append(error)
                except Exception as exc:
                    with suppress(Exception):
                        self.mic.close()
                    if operation == self._output:
                        self._stop()
                    elif operation == self._mic:
                        pass
                    else:
                        self.inputs = []
                        self.active_in = ''
                        with suppress(Exception):
                            self.midi.close()
                        self.performance.clear()
                        self._stop()
                    errors.append(str(exc))
            self.idle = False
            self.error = ' · '.join(errors)

    def _test(self):
        if not self.active_out:
            raise ValueError('Kein aktiver Audioausgang')
        # Reserve channel 16 so the test can never cancel a played key.
        if self.timer:
            self.timer.cancel()
            self.engine.send([0x8f, 69, 0])
        self.engine.send([0x9f, 69, 42])

        def finish():
            with self.lock:
                if self.timer is threading.current_thread():
                    self.engine.send([0x8f, 69, 0])
                    self.timer = None
        self.timer = threading.Timer(.48, finish)
        self.timer.daemon = True
        self.timer.start()

    def control(self, action, value):
        with self.lock:
            if action == 'panic':
                self.performance.clear(self.engine.panic if self.active_out else None)
            elif action == 'test':
                self._test()
            elif action == 'refresh':
                self.refresh()
            else:
                previous = deepcopy(self.cfg)
                if action in ('volume', 'hall') and percent(value):
                    self.levels[action] = value
                elif action == 'reset':
                    self.levels.update(defaults(self.presets[self.cfg['preset']]))
                elif action == 'preset' and isinstance(value, str) and value in self.presets:
                    self.cfg['preset'] = value
                elif action == 'audio' and type(value) is bool:
                    self.cfg['audio'] = value
                elif action == 'mic' and type(value) is bool:
                    self.cfg['mic'] = value
                elif action in ('mic_dry', 'mic_early', 'mic_late') and percent(value):
                    self.cfg['mic_levels'][action[4:]] = value
                elif action == 'input' and (value == '' or value in self.inputs):
                    self.cfg['input'] = value
                elif action == 'output' and value in self.outputs:
                    self.cfg['output'] = value
                else:
                    raise ValueError('Unbekannte Einstellung oder ungültiger Wert')
                try:
                    if action in ('input', 'output', 'audio', 'mic',
                                  'mic_dry', 'mic_early', 'mic_late'):
                        self.refresh()
                    elif action == 'preset' and value != previous['preset'] and self.active_out:
                        self.performance.revoice(self.apply)
                    else:
                        self.apply()
                    save(self.path, self.cfg)
                except Exception as exc:
                    self.cfg = previous
                    self.error = str(exc)
                    self._stop()
                    raise
            return self.state()


def create_app(studio):
    app = Flask(__name__, static_folder=None)
    app.config['MAX_CONTENT_LENGTH'] = 4096
    web = ROOT / 'studio_web'

    @app.before_request
    def local_only():
        if request.host not in ('localhost', '127.0.0.1', f'localhost:{PORT}', f'127.0.0.1:{PORT}'):
            return jsonify(error='Nur lokal verfügbar'), 403
        origin = request.headers.get('Origin')
        if origin and origin != 'http://' + request.host:
            return jsonify(error='Nur Anfragen aus MIDI Shimmer zulässig'), 403

    @app.after_request
    def headers(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        return response

    @app.get('/')
    def index():
        return send_from_directory(web, 'index.html')

    @app.get('/assets/<filename>')
    def asset(filename):
        return send_from_directory(web, filename)

    @app.get('/api/chord')
    def chord():
        return jsonify(studio.performance.snapshot())

    @app.get('/api/state')
    def state():
        return jsonify(studio.state())

    @app.post('/api/control')
    def control():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get('action'), str):
            return jsonify(error='Ungültige Anfrage'), 400
        try:
            return jsonify(studio.control(data['action'], data.get('value')))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        except Exception as exc:
            logging.exception('Control operation failed')
            return jsonify(error=str(exc)), 503

    return app


def main():
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    stop = threading.Event()
    studio = Studio(Engine(soundfont()), CONFIG / 'midi-shimmer/settings.json')
    if os.environ.get('SHIMMER_IDLE_FILE'):
        studio.idle_file = Path(os.environ['SHIMMER_IDLE_FILE'])
    # Reserve the port before opening MIDI or audio devices.
    server = make_server('127.0.0.1', PORT, create_app(studio), threaded=True)
    server.timeout = .4
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    def monitor():
        while not stop.is_set():
            studio.refresh()
            stop.wait(.2 if studio.idle else (5 if studio.error else 2))

    worker = threading.Thread(target=monitor, daemon=True)
    worker.start()
    try:
        while not stop.is_set():
            server.handle_request()
    finally:
        stop.set()
        server.server_close()
        worker.join()
        studio.close()


if __name__ == '__main__':
    main()
