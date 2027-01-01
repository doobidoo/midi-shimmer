// Run with jsdom available to Node: node --test tests/studio_ui.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { JSDOM } = require('jsdom');

function studio() {
    const state = {
        presets: ['Warm Shimmer', 'Rhodes EP', 'Halo Pad', 'Bowed Glass', 'Atmosphere', 'French Horn Satz'],
        preset: 'Warm Shimmer', volume: 60, hall: 33,
        inputs: [], outputs: ['Speakers'], input: '', output: 'Speakers',
        audio: true, ready: true, error: '',
        mic: false, mic_ready: false, mic_dry: 60, mic_early: 10, mic_late: 30,
        chord: '', held: [], sustained: [], history: [],
    };
    async function fetch(url, options = {}) {
        if (options.method === 'POST' && url === '/api/control') {
            const { action, value } = JSON.parse(options.body);
            if (action === 'panic') Object.assign(state, { chord: '', held: [], sustained: [] });
            else if (action === 'reset') Object.assign(state, { volume: 60, hall: 33 });
            else if (action === 'test') return Response.json({error: 'Kein Testton möglich'}, { status: 409 });
            else if (Object.hasOwn(state, action)) state[action] = value;
            else throw new Error(action);
        } else if (url !== '/api/state') throw new Error(url);
        return Response.json(state);
    }
    return { state, fetch };
}

const settle = () => new Promise(resolve => setTimeout(resolve, 30));
async function open(t, backend) {
    const html = readFileSync(join(__dirname, '../studio_web/index.html'), 'utf8');
    const { window } = new JSDOM(html, {
        runScripts: 'dangerously',
        beforeParse(window) {
            window.fetch = backend.fetch;
            window.AbortSignal = AbortSignal;
        },
    });
    const script = window.document.querySelector('script[src^="/assets/"]');
    window.eval(readFileSync(join(__dirname, '../studio_web', script.src.slice('/assets/'.length)), 'utf8'));
    t.after(() => window.close());
    await settle();
    return selector => window.document.querySelector(selector);
}

test('Live works without MIDI and follows pedal, high notes and panic', async t => {
    const backend = studio();
    const get = await open(t, backend);
    assert.match(get('#devicesLine').textContent, /Kein MIDI/);
    assert.equal(get('#keyboard').children.length, 72);
    Object.assign(backend.state, {
        inputs: ['Piano'], input: 'Piano', chord: 'Fmaj7/A', held: [45, 96], sustained: [64],
        history: Array(100).fill('Fmaj7/A'),
    });
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.equal(get('#chord .bass').textContent, '/A');
    assert.equal(get('#history').children.length, 100);
    assert.equal(get('.key.held').dataset.midi, '45');
    assert.equal(get('.key.sustained').dataset.midi, '64');
    assert.match(get('#keyboard-offrange').textContent, /C7/);
    get('#panic').click();
    await settle();
    assert.equal(get('.key.held, .key.sustained'), null);
    assert.equal(get('#chord').textContent, '···');
});

test('Live wraps history and follows the newest row after updates and tab changes', async t => {
    const backend = studio();
    const get = await open(t, backend);
    const history = get('#history');
    const win = history.ownerDocument.defaultView;
    Object.defineProperty(history, 'scrollHeight', {value: 480});
    backend.state.history = [...Array(99).fill('Cmaj7'), 'Dm7/G'];
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.equal(win.getComputedStyle(history).flexWrap, 'wrap');
    assert.equal(win.getComputedStyle(history).overflowY, 'auto');
    assert.equal(history.scrollTop, 480);
    assert.equal(get('#history [aria-current=true]').textContent, 'Dm7/G');
    get('[data-page="tone"]').click();
    history.scrollTop = 0;
    get('[data-page="top"]').click();
    assert.equal(history.scrollTop, 480);
});

test('Idle audio reduces polling and resumes without stale status', async t => {
    const backend = studio();
    Object.assign(backend.state, {idle: true, ready: false});
    let calls = 0;
    const get = await open(t, {fetch: (...args) => {
        calls++;
        return backend.fetch(...args);
    }});
    assert.match(get('#devicesLine').textContent, /Ruhemodus/);
    await new Promise(resolve => setTimeout(resolve, 300));
    assert.equal(calls, 1);
    Object.assign(backend.state, {idle: false, ready: true});
    await new Promise(resolve => setTimeout(resolve, 900));
    assert.doesNotMatch(get('#devicesLine').textContent, /Ruhemodus/);
    assert.ok(calls >= 3);
});

test('Klang controls and reset propagate to a second tab without a reload', async t => {
    const backend = studio();
    const first = await open(t, backend);
    const second = await open(t, backend);
    first('#summary').click();
    assert.equal(first('#tone').hidden, false);
    assert.equal(first('#presets').children.length, 6);
    first('#presets button:nth-child(2)').click();
    await settle();
    for (const [id, value] of [['volume', 12], ['wet', 90]]) {
        const slider = first('#' + id);
        slider.value = value;
        slider.dispatchEvent(new slider.ownerDocument.defaultView.Event('input'));
    }
    await new Promise(resolve => setTimeout(resolve, 220));
    assert.match(second('#summary').textContent, /Rhodes EP.*12 %/);
    assert.equal(second('#wet').value, '90');
    second('[data-page="tone"]').click();
    second('#reset').click();
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.equal(first('#volume').value, '60');
    assert.equal(first('#wet').value, '33');
});

test('Geräte displays errors, disconnected outputs and audio state', async t => {
    const backend = studio();
    const get = await open(t, backend);
    get('[data-page="devices"]').click();
    assert.equal(get('#devices').hidden, false);
    get('#test').click();
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.match(get('#feedback').textContent, /Kein Testton möglich/);
    backend.state.outputs = [];
    backend.state.ready = false;
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.match(get('#devicesLine').textContent, /Speakers.*getrennt/);
    assert.equal(get('#test').disabled, true);
    get('#power').click();
    await settle();
    assert.match(get('#devicesLine').textContent, /Audio aus/);
});

test('Device names stay plain text and switching ports updates status in both tabs', async t => {
    const backend = studio();
    Object.assign(backend.state, {inputs: ['<Piano>'], outputs: ['Speakers', 'USB 1/2']});
    const first = await open(t, backend);
    const second = await open(t, backend);
    first('[data-page="devices"]').click();
    for (const [id, name] of [['midi', '<Piano>'], ['audio', 'USB 1/2']]) {
        const select = first('#' + id);
        select.value = name;
        select.dispatchEvent(new select.ownerDocument.defaultView.Event('change'));
        await settle();
    }
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.equal(second('#devicesLine').textContent, '<Piano> → USB 1/2');
});

test('A lost server cannot leave a stale connected status or active notes', async t => {
    const backend = studio();
    Object.assign(backend.state, {chord: 'C', held: [60], inputs: ['Piano'], input: 'Piano'});
    let online = true;
    const get = await open(t, {fetch: (...args) => {
        if (!online) throw new Error('offline');
        return backend.fetch(...args);
    }});
    assert.equal(get('.key.held').dataset.midi, '60');
    online = false;
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.match(get('#devicesLine').textContent, /unterbrochen/);
    assert.equal(get('.key.held'), null);
    assert.equal(get('#test').disabled, true);
    assert.equal(get('#micPower').disabled, true);
    online = true;
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.equal(get('.key.held').dataset.midi, '60');
    assert.equal(get('#devicesLine').textContent, 'Piano → Speakers');
});

test('Live keeps 6/9 intact and colors only the terminal bass note', async t => {
    const backend = studio();
    backend.state.chord = 'C6/9/E';
    const get = await open(t, backend);
    assert.equal(get('#chord').textContent, 'C6/9/E');
    assert.equal(get('#chord .bass').textContent, '/E');
    backend.state.chord = 'C6/9';
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.equal(get('#chord').textContent, 'C6/9');
    assert.equal(get('#chord .bass'), null);
});

test('Geräte toggles microphone hall and shares its levels across tabs', async t => {
    const backend = studio();
    const first = await open(t, backend);
    const second = await open(t, backend);
    first('[data-page="devices"]').click();
    assert.equal(first('#micPower').textContent, 'Mikrofon-Hall an');
    assert.equal(first('#micDry').value, '60');
    first('#micPower').click();
    await settle();
    assert.equal(backend.state.mic, true);
    assert.equal(first('#micPower').getAttribute('aria-pressed'), 'true');
    assert.match(first('#devicesLine').textContent, /Mikrofon-Hall startet/);
    backend.state.mic_ready = true;
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.match(first('#devicesLine').textContent, /Mikrofon-Hall an/);
    for (const [id, value] of [['micDry', 45], ['micEarly', 15], ['micLate', 40]]) {
        const slider = first('#' + id);
        slider.value = value;
        slider.dispatchEvent(new slider.ownerDocument.defaultView.Event('input'));
    }
    await new Promise(resolve => setTimeout(resolve, 220));
    assert.deepEqual(
        [backend.state.mic_dry, backend.state.mic_early, backend.state.mic_late],
        [45, 15, 40]);
    assert.equal(second('#micPower').getAttribute('aria-pressed'), 'true');
    assert.equal(second('#micDryOut').value, '45 %');
    assert.equal(second('#micEarly').value, '15');
    assert.equal(second('#micLate').value, '40');
    first('#micPower').click();
    await settle();
    assert.equal(backend.state.mic, false);
    await new Promise(resolve => setTimeout(resolve, 180));
    assert.equal(second('#micPower').textContent, 'Mikrofon-Hall an');
});

test('Geräte lets the player disconnect a selected MIDI port without losing audio', async t => {
    const backend = studio();
    Object.assign(backend.state, {inputs: ['Piano'], input: 'Piano'});
    const first = await open(t, backend);
    first('[data-page="devices"]').click();
    const midi = first('#midi');
    assert.ok(first('#midi option[value=""]:enabled'));
    midi.value = '';
    midi.dispatchEvent(new midi.ownerDocument.defaultView.Event('change'));
    await settle();
    const second = await open(t, backend);
    assert.equal(second('#devicesLine').textContent, 'Kein MIDI-Eingang → Speakers');
    assert.equal(second('#audio option[value=""]'), null);
});
