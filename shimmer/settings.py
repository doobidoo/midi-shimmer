"""Only read parameter values from presets, never run a shell."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .mic import LEVELS as MIC_LEVELS

ROOT = Path(__file__).resolve().parent.parent
CONFIG = Path.home() / '.config'
LIMITS = {'GM_PROGRAM': (0, 127), 'GAIN': (0, 1), 'REVERB_ROOM': (0, 1),
          'REVERB_DAMP': (0, 1), 'REVERB_WIDTH': (0, 100), 'REVERB_LEVEL': (0, 1),
          'CHORUS_DEPTH': (0, 21), 'CHORUS_NR': (0, 99),
          'CHORUS_LEVEL': (0, 10), 'CHORUS_SPEED': (.1, 5)}


def parse(path):
    fields = {}
    for line in path.read_text().splitlines():
        key, _, value = line.partition('#')[0].partition('=')
        value = value.strip().strip('"')
        if key == 'PRESET_NAME' and value and len(value) <= 60:
            fields[key] = value
        if key in LIMITS:
            number = int(value) if key in ('GM_PROGRAM', 'CHORUS_NR') else float(value)
            low, high = LIMITS[key]
            if not low <= number <= high:
                raise ValueError(key)
            fields[key] = number
    if len(fields) != len(LIMITS) + 1:
        raise ValueError('Incomplete preset')
    return fields


def load_presets(directory=CONFIG / 'midi-studio/presets'):
    result = {}
    for stem in ('warm-shimmer', 'rhodes', 'halo-pad', 'bowed-glass', 'atmosphere', 'french-horn'):
        name = stem + '.conf'
        preset = parse(ROOT / 'presets' / name)
        try:
            custom = parse(directory / name)
            if custom['PRESET_NAME'] == preset['PRESET_NAME']:
                preset = custom
        except (OSError, ValueError):
            pass
        result[preset['PRESET_NAME']] = preset
    return result


def percent(value):
    return type(value) is int and 0 <= value <= 100


def defaults(preset):
    return {'volume': round(100 * preset['GAIN']), 'hall': 50}


def load(path, presets):
    data = dict(input='', output='', audio=True, mic=False,
                mic_levels=dict(MIC_LEVELS), preset='Warm Shimmer',
                levels={k: defaults(p) for k, p in presets.items()})
    try:
        saved = json.loads(path.read_text())
    except (ValueError, OSError):
        return data
    if not isinstance(saved, dict):
        return data
    for key in ('input', 'output', 'audio', 'mic', 'preset'):
        value = saved.get(key)
        if type(value) is type(data[key]) and (key != 'preset' or value in presets):
            data[key] = value
    if isinstance(saved.get('mic_levels'), dict):
        data['mic_levels'].update({k: saved['mic_levels'][k] for k in MIC_LEVELS
                                   if percent(saved['mic_levels'].get(k))})
    if isinstance(saved.get('levels'), dict):
        for name, levels in data['levels'].items():
            values = saved['levels'].get(name)
            if isinstance(values, dict):
                levels.update({k: values[k] for k in levels if percent(values.get(k))})
    return data


def save(path, settings):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile('w', dir=path.parent, delete=False) as tmp:
        json.dump(settings, tmp, ensure_ascii=False)
    os.replace(tmp.name, path)
