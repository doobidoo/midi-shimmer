"""Single-keyboard MIDI routing and Live view state."""

from collections import Counter, deque
from pathlib import Path
import re
from threading import Lock
from time import monotonic

from .chords import ChordAnalyzer

SEQ_CLIENTS = Path('/proc/asound/seq/clients')


class Performance:
    """Serialize MIDI state and delivery. send(list_of_bytes), change and panic
    run under the same lock and must not call back into Performance.
    """

    def __init__(self, send):
        self._send = send
        self._lock = Lock()
        self._history = deque(maxlen=100)
        self.clear()

    def clear(self, panic=None):
        """Clear notes and pedal, optionally silencing audio before the next event."""
        with self._lock:
            self._clear_notes()
            self._pedal = 0
            if panic is not None:
                panic()

    def revoice(self, change, *, resume=False):
        """Only restore keys still down when waking the idle engine."""
        with self._lock:
            if not resume:
                self._clear_notes()
            change()
            if self._pedal:
                self._send([0xB0, 64, self._pedal])
            if resume:
                for key in sorted(self._held | self._sustained):
                    self._send([0x90, key, self._velocities[key]])
                    if key in self._sustained:
                        self._send([0x80, key, 0])

    def _clear_notes(self):
        self._held = set()
        self._velocities = {}
        self._sustained = set()
        self._chord = ''
        self._reset_peak()

    def _reset_peak(self):
        self._peak = ''
        self._peak_count = 0
        self._settle_at = None

    def _commit(self):
        if self._peak and (not self._history or self._history[-1] != self._peak):
            self._history.append(self._peak)
        self._settle_at = None

    def _settle(self, now):
        if self._settle_at is not None and now >= self._settle_at:
            self._commit()

    def _update_chord(self, now):
        sounding = self._held | self._sustained
        self._chord = ChordAnalyzer.analyze(sounding)
        if not sounding:
            self._commit()
            self._reset_peak()
        elif len(sounding) >= max(3, self._peak_count):
            self._peak_count = len(sounding)
            if self._chord != self._peak:
                self._peak = self._chord
                self._settle_at = now + 0.4

    def _control_change(self, control, value, now):
        if control == 64 and value >= 64:
            if not self._pedal:
                self._commit()
                self._reset_peak()
            self._pedal = value
        elif control in (64, 121):  # pedal up or reset all controllers
            if self._pedal:
                self._pedal = 0
                self._reset_peak()
                self._sustained.clear()
                self._update_chord(now)
        elif control in (120, 123):  # all sound off or all notes off
            if control == 120:
                self._sustained.clear()
            elif self._pedal:
                self._sustained.update(self._held)
            self._held.clear()
            self._update_chord(now)

    def feed(self, message):
        """Accept one raw channel message. All keys play the selected preset."""
        if not isinstance(message, (list, tuple, bytes, bytearray)) or not message:
            return
        status = message[0]
        if type(status) is not int or not 0x80 <= status < 0xF0:
            return
        kind = status & 0xF0
        if kind == 0xC0 or len(message) != (2 if kind == 0xD0 else 3):
            return
        data = message[1:]
        if any(type(n) is not int or not 0 <= n < 128 for n in data):
            return
        key = data[0]
        if kind == 0xB0 and key in (0, 7, 32):
            return

        with self._lock:
            now = monotonic()
            self._settle(now)
            if kind in (0x80, 0x90):
                if kind == 0x90 and data[1]:
                    self._held.add(key)
                    self._velocities[key] = data[1]
                    self._sustained.discard(key)
                elif key in self._held:
                    self._held.remove(key)
                    if self._pedal:
                        self._sustained.add(key)
                self._update_chord(now)
            elif kind == 0xB0:
                self._control_change(key, data[1], now)
            self._send([kind, *data])

    def snapshot(self):
        with self._lock:
            self._settle(monotonic())
            return {
                'chord': self._chord,
                'history': list(self._history),
                'held': sorted(self._held),
                'sustained': sorted(self._sustained),
            }


_SKIP = ('system:', 'midi through', 'timer', 'shimmer-fluid', 'fluid synth',
         'aseqdump', 'pipewire', 'nanokontrol')


def _inputs(device):
    # ALSA appends transient client:port numbers. Never pick the first of
    # two keyboards that would restore under the same saved name.
    ports = device.get_ports()
    names = [re.sub(r'\s+\d+:\d+$', '', raw).strip() for raw in ports]
    counts = Counter(names)
    return {name: (index, ports[index]) for index, name in enumerate(names)
            if name and counts[name] == 1 and not any(s in name.lower() for s in _SKIP)}


def _subscribed(source):
    """Check that ALSA still routes the active source to an RtMidi input port."""
    try:
        text = SEQ_CLIENTS.read_text(errors='replace')
    except OSError:
        return True
    address = re.search(r' (\d+:\d+)$', source)
    if address is None:
        return True
    for block in text.split('\nClient '):
        if '"RtMidiIn Client"' not in block or '"RtMidi input"' not in block:
            continue
        for line in block.splitlines():
            if 'Connected From:' in line:
                ports = [part.strip() for part in line.split('Connected From:', 1)[1].split(',')]
                if address.group(1) in ports:
                    return True
    return False


class MidiInput:
    """Manage one RtMidi subscription. feed(message) runs on the RtMidi
    thread and must not acquire the caller's device-management lock.
    """

    def __init__(self, feed):
        self._feed = feed
        self._control = Lock()
        self._delivery = Lock()
        self._device = None
        self._source = None

    def _scan(self):
        inputs = _inputs(self._device)
        # A vanished subscription stays dead, even if ALSA reuses the address.
        if self._source and not any(raw == self._source for _, raw in inputs.values()):
            self._source = None
        return inputs

    def connected(self):
        """Check the active ALSA address and its live subscription."""
        with self._control:
            if self._device is None:
                return False
            self._scan()
            return self._source is not None and _subscribed(self._source)

    def ports(self):
        import rtmidi
        with self._control:
            if self._device is not None:
                return list(self._scan())
            # RtMidi holds a native ALSA client even when no port is open.
            probe = rtmidi.MidiIn()
            try:
                return list(_inputs(probe))
            finally:
                probe.delete()

    def select(self, name):
        if not name:
            self.close()
            return
        import rtmidi
        with self._control:
            device = rtmidi.MidiIn()

            def receive(event, data=None):
                message, _delta = event
                with self._delivery:
                    if self._device is device:
                        self._feed(message)

            try:
                inputs = _inputs(device)
                if name not in inputs:
                    raise ValueError('MIDI input unavailable or ambiguous')
                self._disconnect()
                index, source = inputs[name]
                device.open_port(index)
                if _inputs(device).get(name) != inputs[name]:
                    raise ValueError('MIDI input changed while opening')
                device.set_callback(receive)
            except Exception:
                device.delete()
                raise
            with self._delivery:
                self._device = device
                self._source = source

    def _disconnect(self):
        # Drain callbacks first. Closing the native port may join its worker.
        with self._delivery:
            device, self._device = self._device, None
            self._source = None
        if device is not None:
            try:
                device.cancel_callback()
            finally:
                try:
                    device.close_port()
                finally:
                    device.delete()

    def close(self):
        with self._control:
            self._disconnect()
