"""Primary chord recognition from midi-shimmer-tui, independent of the UI."""

NOTE_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTE_NAMES_FLAT  = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

# Use flats for roots that are conventionally flat in music theory
# Sharps: C#, F# | Flats: Db, Eb, Ab, Bb
# Gb/F# depends on context - default to F# (more common as chord root)
PREFER_FLAT = {1, 3, 8, 10}  # Db, Eb, Ab, Bb
NOTE_NAMES = [NOTE_NAMES_FLAT[i] if i in PREFER_FLAT else NOTE_NAMES_SHARP[i] for i in range(12)]
# Result: C, Db, D, Eb, E, F, F#, G, Ab, A, Bb, B


class ChordAnalyzer:
    """Identifies chords from a set of MIDI note numbers.

    Based on jazz theory conventions:
    - 6 (not 13) for major/minor chords; 13 only for dominant
    - #11 (not b5) for major; b5 for half-diminished
    - add9 = no 7th; 9 = implies 7th
    """

    # Core chord types: (pitch_class_set, name, priority)
    CHORD_TYPES = [
        # === 7th chords ===
        (frozenset({0, 4, 7, 11}), "maj7", 60),
        (frozenset({0, 4, 7, 10}), "7", 59),
        (frozenset({0, 3, 7, 10}), "m7", 58),
        (frozenset({0, 3, 6, 10}), "m7b5", 57),
        (frozenset({0, 3, 6, 9}),  "dim7", 56),
        (frozenset({0, 4, 8, 10}), "aug7", 55),
        (frozenset({0, 3, 7, 11}), "mMaj7", 54),
        (frozenset({0, 4, 8, 11}), "maj7#5", 53),
        (frozenset({0, 5, 7, 10}), "7sus4", 52),
        (frozenset({0, 2, 7, 10}), "7sus2", 51),
        # === 6th chords ===
        (frozenset({0, 4, 7, 9}),  "6", 45),
        (frozenset({0, 3, 7, 9}),  "m6", 44),
        (frozenset({0, 4, 7, 9, 2}), "6/9", 46),
        (frozenset({0, 3, 7, 9, 2}), "m6/9", 45),
        # === Triads ===
        (frozenset({0, 4, 7}), "", 40),
        (frozenset({0, 3, 7}), "m", 39),
        (frozenset({0, 3, 6}), "dim", 38),
        (frozenset({0, 4, 8}), "aug", 37),
        (frozenset({0, 5, 7}), "sus4", 36),
        (frozenset({0, 2, 7}), "sus2", 35),
        # === Power/Dyad ===
        (frozenset({0, 7}), "5", 20),
    ]

    # Extensions: (interval_class, label, applicable_base_names)
    # Triads get "add" prefix via _build_name; 7th chords get standard naming
    EXTENSIONS = [
        (2,  "9",    {"maj7", "7", "m7", "m7b5", "mMaj7", "7sus4",
                      "", "m", "sus4", "sus2"}),   # add9 for triads
        (1,  "b9",   {"7", "m7b5", "dim7"}),
        (3,  "#9",   {"7"}),
        (5,  "11",   {"7", "m7", "m7b5", "mMaj7",
                      "", "m"}),                    # add11 for triads
        (6,  "#11",  {"maj7", "7"}),   # use #11 for maj/dom, not b5
        (9,  "13",   {"7"}),           # 13 ONLY for dominant; maj/min use 6
        (8,  "b13",  {"7", "m7b5"}),
    ]

    @staticmethod
    def _build_name(base_name, ext_labels):
        """Build chord name from base + extensions following jazz conventions."""
        if not ext_labels:
            return base_name

        ext_labels.sort(key=lambda x: x[0])
        highest_ext = ext_labels[-1]

        # Dominant/minor 7th family: use standard extension naming
        if base_name in ("7", "m7", "maj7", "mMaj7", "m7b5", "7sus4"):
            std_ext = {2: "9", 5: "11", 9: "13"}
            # All extensions are standard (9, 11, 13)?
            if highest_ext[0] in std_ext and all(
                e[1] in ("9", "11", "13") for e in ext_labels
            ):
                ext_name = std_ext[highest_ext[0]]
                prefixes = {
                    "7": "", "m7": "m", "maj7": "maj",
                    "mMaj7": "mMaj", "m7b5": "m",
                    "7sus4": "",
                }
                name = f"{prefixes[base_name]}{ext_name}"
                if base_name == "m7b5":
                    name += "b5"
                if base_name == "7sus4":
                    name += "sus4"
                return name
            else:
                # Altered extensions: 7(b9), 7(#9,b13), etc.
                alts = ",".join(l for _, l in ext_labels)
                return f"{base_name}({alts})"
        else:
            # Triads: use "add" for extensions without 7th
            adds = ",".join(l for _, l in ext_labels)
            return f"{base_name}(add{adds})" if len(ext_labels) == 1 else f"{base_name}(add {adds})"

    @staticmethod
    def _find_all_interpretations(notes):
        """Find all valid chord interpretations, scored."""
        sorted_notes = sorted(notes)
        pitches = sorted(set(n % 12 for n in notes))
        bass_pc = sorted_notes[0] % 12
        results = []  # (score, name, root)

        for root in pitches:
            intervals = frozenset((p - root) % 12 for p in pitches)

            for core_set, base_name, priority in ChordAnalyzer.CHORD_TYPES:
                if not core_set <= intervals:
                    continue

                remaining = intervals - core_set
                ext_labels = []
                matched_ext = set()

                for iv, label, applicable in ChordAnalyzer.EXTENSIONS:
                    if iv in remaining and base_name in applicable:
                        ext_labels.append((iv, label))
                        matched_ext.add(iv)

                unmatched = remaining - matched_ext
                name = ChordAnalyzer._build_name(base_name, ext_labels)

                # Power chord (5) with unmatched notes is misleading —
                # penalize heavily so triads/7ths are preferred
                power_penalty = 0
                if base_name == "5" and unmatched:
                    power_penalty = 500

                root_is_bass = 1 if root == bass_pc else 0
                score = (
                    -len(unmatched) * 1000
                    + len(core_set) * 100
                    + priority
                    + root_is_bass * 50
                    - len(ext_labels) * 2
                    - power_penalty
                )

                full_name = f"{NOTE_NAMES[root]}{name}"
                if root != bass_pc:
                    full_name = f"{full_name}/{NOTE_NAMES[bass_pc]}"

                results.append((score, full_name, root, base_name))

        # Deduplicate by name
        seen = set()
        unique = []
        for item in sorted(results, key=lambda x: -x[0]):
            if item[1] not in seen:
                seen.add(item[1])
                unique.append(item)

        return unique

    @staticmethod
    def analyze(notes):
        """Return best chord name."""
        if not notes:
            return ""

        sorted_notes = sorted(notes)
        pitches = sorted(set(n % 12 for n in notes))

        if len(pitches) == 1:
            return NOTE_NAMES[pitches[0]]

        if len(pitches) == 2:
            INTERVAL_NAMES = {
                1: "b2", 2: "2", 3: "m3", 4: "M3", 5: "4",
                6: "b5", 7: "5", 8: "m6", 9: "M6", 10: "m7", 11: "M7",
            }
            bass = sorted_notes[0] % 12
            iv = (pitches[1] - pitches[0]) % 12
            iv_name = INTERVAL_NAMES.get(iv, "?")
            if iv == 7:
                return f"{NOTE_NAMES[bass]}5"
            return f"{NOTE_NAMES[pitches[0]]}+{NOTE_NAMES[pitches[1]]} ({iv_name})"

        interpretations = ChordAnalyzer._find_all_interpretations(notes)
        best_score = interpretations[0][0] if interpretations else -9999

        # Upper structure slash chord: analyze notes above bass separately
        # Prefer simpler right-hand chord over complex full interpretation
        # Strip bass pitch class from upper notes (octave doublings don't change harmony)
        slash_result = None
        bass_pc = sorted_notes[0] % 12
        if len(sorted_notes) >= 3:
            upper = set(n for n in sorted_notes[1:] if n % 12 != bass_pc)
            if len(upper) >= 2:
                upper_result = ChordAnalyzer.analyze(upper)
                if (upper_result and "?" not in upper_result
                        and "+" not in upper_result and " " not in upper_result
                        and "/" not in upper_result):
                    slash_name = f"{upper_result}/{NOTE_NAMES[bass_pc]}"
                    slash_result = slash_name

        # If best full interpretation is uncertain, use slash chord
        if best_score < -500 and slash_result:
            return slash_result

        if interpretations:
            score, name, root, base_name = interpretations[0]

            # If full interpretation is a slash chord (root ≠ bass),
            # compare with upper structure: prefer the simpler one
            if slash_result and root != bass_pc:
                # Simpler = shorter chord name (fewer extensions/alterations)
                full_suffix = name.split("/")[0]  # e.g. "G7sus4"
                slash_suffix = slash_result.split("/")[0]  # e.g. "Csus4"
                if len(slash_suffix) < len(full_suffix):
                    return slash_result

            if score < -500:
                return f"{name}?"
            return name

        return " ".join(NOTE_NAMES[p] for p in pitches)
