const FIRST_NOTE = 24;   // C1
const OCTAVES = 6;       // C1 .. H6
const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const BLACK_PCS = new Set([1, 3, 6, 8, 10]);

const keyboardEl = document.getElementById('keyboard');
const keyEls = new Map();
let prevHeld = new Set();
let prevSustained = new Set();

function noteName(midi) {
    return NOTE_NAMES[midi % 12] + (Math.floor(midi / 12) - 1);
}

function buildKeyboard() {
    const last = FIRST_NOTE + OCTAVES * 12;
    let whitesBefore = 0;
    for (let midi = FIRST_NOTE; midi < last; midi++) {
        const isBlack = BLACK_PCS.has(midi % 12);
        const key = document.createElement('div');
        key.className = 'key ' + (isBlack ? 'key-black' : 'key-white');
        key.dataset.midi = midi;
        key.title = noteName(midi);
        key.setAttribute('aria-label', noteName(midi));

        const lbl = document.createElement('span');
        lbl.className = 'lbl';
        if (!isBlack) {
            lbl.textContent = midi % 12 === 0 ? noteName(midi) : '';
        } else {
            key.style.left = `calc(var(--w) * ${whitesBefore} - var(--bw) / 2)`;
            lbl.textContent = noteName(midi);
        }
        key.appendChild(lbl);

        if (!isBlack) whitesBefore++;
        keyboardEl.appendChild(key);
        keyEls.set(midi, key);
    }
    document.getElementById('keyboard-range').textContent =
        noteName(FIRST_NOTE) + ' – ' + noteName(last - 1);
}

function updateKeyboard(held, sustained) {
    const nextHeld = new Set(held);
    const nextSustained = new Set(sustained);
    const touched = new Set([...prevHeld, ...prevSustained, ...nextHeld, ...nextSustained]);

    for (const midi of touched) {
        const el = keyEls.get(midi);
        if (!el) continue;
        el.classList.toggle('held', nextHeld.has(midi));
        el.classList.toggle('sustained', nextSustained.has(midi));
    }

    const last = FIRST_NOTE + OCTAVES * 12;
    const outside = [...nextHeld, ...nextSustained].filter(n => n < FIRST_NOTE || n >= last);
    document.getElementById('keyboard-offrange').textContent =
        outside.length ? 'außerhalb: ' + [...new Set(outside)].sort((a, b) => a - b).map(noteName).join(' ') : '';

    prevHeld = nextHeld;
    prevSustained = nextSustained;
}

buildKeyboard();

const el = id => document.getElementById(id);
const pages = document.querySelectorAll('[data-page]');
function showLatestChord() {
    const history = el('history');
    history.scrollTop = history.scrollHeight;
}
window.addEventListener('resize', showLatestChord);
document.fonts?.ready.then(showLatestChord);

function show(page) {
    for (const button of pages) {
        const active = button.dataset.page === page;
        button.setAttribute('aria-pressed', String(active));
        el(button.dataset.page).hidden = !active;
    }
    if (page === 'top') showLatestChord();
}
for (const button of pages) button.onclick = () => show(button.dataset.page);
el('summary').onclick = () => show('tone');

function same(a, b) {
    return b && a.length === b.length && a.every((item, i) => item === b[i]);
}

function renderLive(state, previous) {
    if (state.chord !== previous.chord) {
        const [name, bass] = state.chord.split(/\/(?=[A-G][#b]?$)/);
        const chord = el('chord');
        chord.textContent = name || '···';
        if (bass) {
            const span = document.createElement('span');
            span.className = 'bass';
            span.textContent = '/' + bass;
            chord.append(span);
        }
        // Reserve room for long chord names on narrow screens.
        chord.style.fontSize = state.chord.length > 6
            ? 'min(' + 145 / state.chord.length + 'cqw, 20vh, 176px)' : '';
    }
    if (!same(state.held, previous.held) || !same(state.sustained, previous.sustained)) {
        updateKeyboard(state.held, state.sustained);
    }
    if (!same(state.history, previous.history)) {
        const history = el('history');
        history.replaceChildren(...state.history.map((label, i) => {
            const item = document.createElement('span');
            item.className = 'history-item';
            item.textContent = label;
            if (i === state.history.length - 1) item.setAttribute('aria-current', 'true');
            return item;
        }));
        showLatestChord();
    }
}

function renderPort(select, names, selected, empty, allowDisconnect = false) {
    const options = names.map(name => new Option(name, name));
    const disconnected = selected && !names.includes(selected);
    if (allowDisconnect) options.unshift(new Option(empty, ''));
    if ((!selected && !allowDisconnect) || disconnected) {
        const placeholder = new Option(disconnected ? selected + ' (getrennt)' : empty, selected);
        placeholder.disabled = true;
        options.unshift(placeholder);
    }
    select.replaceChildren(...options);
    select.value = selected;
    select.disabled = !names.length && !(allowDisconnect && selected);
}

const sliders = [
    ['volume', el('volume'), el('vol')],
    ['hall', el('wet'), el('mix')],
    ['mic_dry', el('micDry'), el('micDryOut')],
    ['mic_early', el('micEarly'), el('micEarlyOut')],
    ['mic_late', el('micLate'), el('micLateOut')],
];
let previous = {};
let message = '';
function render(state) {
    renderLive(state, previous);
    if (!same(state.presets, previous.presets)) {
        el('presets').replaceChildren(...state.presets.map(name => {
            const button = document.createElement('button');
            button.textContent = name;
            button.onclick = () => control('preset', name);
            return button;
        }));
    }
    for (const button of el('presets').children) {
        const selected = button.textContent === state.preset;
        button.classList.toggle('selected', selected);
        button.setAttribute('aria-pressed', String(selected));
    }
    for (const [name, slider, output] of sliders) {
        if (queue.some(item => item.action === name)) continue;
        slider.disabled = false;
        slider.value = state[name];
        output.value = state[name] + ' %';
    }
    if (!same(state.inputs, previous.inputs) || state.input !== previous.input) {
        renderPort(el('midi'), state.inputs, state.input, 'Kein MIDI-Eingang', true);
    }
    if (!same(state.outputs, previous.outputs) || state.output !== previous.output) {
        renderPort(el('audio'), state.outputs, state.output, 'Kein Audioausgang');
    }
    const input = el('midi').selectedOptions[0].text;
    const output = el('audio').selectedOptions[0].text;
    const status = !state.audio ? 'Audio aus' : state.idle ? 'Ruhemodus'
        : state.ready ? output : output + ' · stumm';
    const micStatus = state.mic ? (state.mic_ready ? ' · Mikrofon-Hall an' : ' · Mikrofon-Hall startet') : '';
    el('devicesLine').textContent = input + ' → ' + status + micStatus;
    el('summary').textContent = state.preset + ' · ' + state.volume + ' %';
    el('power').disabled = false;
    el('power').textContent = state.audio ? 'Audio aus' : 'Audio an';
    el('test').disabled = !state.audio || !state.ready;
    const mic = el('micPower');
    mic.disabled = false;
    mic.textContent = state.mic ? 'Mikrofon-Hall aus' : 'Mikrofon-Hall an';
    mic.setAttribute('aria-pressed', String(state.mic));
    mic.classList.toggle('selected', state.mic);
    const feedback = message || state.error;
    if (el('feedback').textContent !== feedback) el('feedback').textContent = feedback;
    previous = state;
}

// Keep a single control request in flight. Collapse successive slider events
// without reordering changes across a preset switch.
const queue = [];
let sending = false;
let revision = 0;
async function control(action, value) {
    const item = {action, value};
    if (action === 'panic') queue.unshift(item);
    else if (['volume', 'hall', 'mic_dry', 'mic_early', 'mic_late'].includes(action)
             && queue.at(-1)?.action === action) {
        queue[queue.length - 1] = item;
    } else queue.push(item);
    if (sending) return;
    sending = true;
    revision++;
    while (queue.length) {
        const next = queue.shift();
        try {
            const response = await fetch('/api/control', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(next),
                signal: AbortSignal.timeout(10000),
            });
            const state = await response.json();
            if (!response.ok) {
                message = state.error;
                el('feedback').textContent = message;
                previous.inputs = previous.outputs = null;
                continue;
            }
            message = '';
            render(state);
        } catch {
            disconnected();
        }
    }
    sending = false;
}

for (const [name, slider, output] of sliders) {
    slider.oninput = () => {
        output.value = slider.value + ' %';
        control(name, slider.valueAsNumber);
    };
}
el('midi').onchange = event => control('input', event.target.value);
el('audio').onchange = event => control('output', event.target.value);
el('power').onclick = () => control('audio', !previous.audio);
el('micPower').onclick = () => control('mic', !previous.mic);
for (const action of ['panic', 'reset', 'refresh', 'test']) {
    el(action).onclick = () => control(action);
}

function disconnected() {
    el('devicesLine').textContent = 'Verbindung zu MIDI Shimmer unterbrochen.';
    el('test').disabled = true;
    el('power').disabled = true;
    el('micPower').disabled = true;
    if (previous.held) {
        renderLive({chord: '', held: [], sustained: [], history: previous.history}, previous);
        previous = {};
    }
}

let polling = false;
async function poll() {
    if (polling || sending) return;
    polling = true;
    const atStart = revision;
    try {
        const response = await fetch('/api/state', {cache: 'no-store', signal: AbortSignal.timeout(3000)});
        if (!response.ok) throw new Error();
        const state = await response.json();
        if (atStart === revision && JSON.stringify(state) !== JSON.stringify(previous)) render(state);
    } catch {
        if (atStart === revision) disconnected();
    } finally {
        polling = false;
    }
}
async function schedulePoll() {
    await poll();
    setTimeout(schedulePoll, previous.idle ? 1000 : 100);
}
schedulePoll();
