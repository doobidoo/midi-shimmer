# MIDI Shimmer im Browser auf Omarchy

Entwurf vom 26. Dezember 2026 auf Basis von `fceb47a`. Henry möchte die bisherige Live-Ansicht behalten und alle verbleibenden Funktionen im Browser bedienen. Der Klang des Ubuntu-iMac hat Vorrang. Die drei Ansichten des anklickbaren Entwurfs sind bestätigt. Die Audioanbindung und die übrigen technischen Entscheidungen sind Vorschläge für die Umsetzung.

## Beim Spielen

Ein Eintrag im Omarchy-App-Menü startet genau eine lokale Instanz und öffnet den Standardbrowser. Erneutes Öffnen, ein Seitenwechsel oder das Schließen des Fensters unterbrechen den Klang nicht. Der Schalter „Audio aus“ unter Geräte beendet die Klangerzeugung. Die Anzeige bleibt nutzbar.

- **Live** zeigt die bisherige Papieroptik, Akkordkarte mit farbigem Basston, Verlauf, Klaviatur C1 bis H6 und die Unterscheidung von gedrückten und per Pedal gehaltenen Tönen. Die bisherige Erkennung, Pedalgrenzen und maximal 100 Verlaufseinträge bleiben erhalten. Töne außerhalb des sichtbaren Bereichs zählen für die Analyse und erscheinen im Randhinweis. Auch Noten ab MIDI 96 sind wieder spielbar.
- **Klang** bietet Warm Shimmer, Rhodes EP, Halo Pad, Bowed Glass, Atmosphere und French Horn Satz. Die sechs vorhandenen Dateien liefern Programm, Gain, Chorus und internen Hall. Jeder Wechsel übernimmt alle Parameter. Lautstärke regelt nur den Synthesizer. Hallanteil regelt den externen Dragonfly-Hall. Beide Werte bleiben je Preset über Neustarts erhalten. Zurücksetzen stellt die Vorgaben für dieses Preset wieder her.
- **Geräte** bietet genau einen MIDI-Eingangsport, einen Stereoausgang, erneute Suche, einen kurzen leisen Testton und Audio an/aus. Ein abgezogenes Gerät wird als getrennt angezeigt. Die App verbindet es nach Rückkehr erneut. Ohne bekannte Auswahl ist das erste verfügbare interne Stereo-Paar der Vorschlag. Bei Verlust einer gewählten Scarlett bleibt Audio stumm, bis sie zurückkehrt oder ein anderer Ausgang gewählt wird.
- **Immer erreichbar** sind „Alle Töne aus“, aktives Preset mit Lautstärke und Gerätestatus. Der Preset-Name öffnet Klang. Die Not-Aus-Funktion hebt Sustain auf, stoppt Stimmen auf allen Kanälen und leert gedrückte und gehaltene Noten. Der nächste Anschlag funktioniert wieder. Akkordbeispiele und simulierte Geräte gibt es nur in der Vorschau.

Die erste Fassung verzichtet auf Terminalbedienung, Drone, Split, Layer, Arpeggiator, Freeze, Skalenhilfen, Systemmixer, Aufnahme, Bluetooth-Kopplung und spezielle nanoKONTROL2-Zuordnungen. Das betrifft den neuen Startweg. Bestehende Werkzeuge bleiben im bisherigen Git-Stand erhalten. Keine Änderung am Ubuntu-System, keine Fernsteuerung über das LAN und keine Abhängigkeit vom Internet beim Spielen.

## Klang und Alternativen

Der bisherige Start verwendet `MuseScore_General_Full.sf2`, der Neustart in der TUI und der Ubuntu-Installer erwarten dagegen `FluidR3_GM.sf2`. Die sechs Presets überschreiben den Pfad nicht. Ausgangspunkt für den Klangvergleich ist der normale Start mit Warm Shimmer, MuseScore General Full, FluidSynth mit seinen internen Effekten und anschließend Dragonfly Hall Reverb. Ein reiner FluidSynth-Hall wäre einfacher zu betreiben. Henry hat sich ausdrücklich für Dragonfly entschieden.

Die bisherige eigenständige Dragonfly-Anwendung hat ein eigenes Bedienfenster. Für die Browserbedienung schlage ich dieselbe Dragonfly-Version 3.2.10 als [LV2-Plugin](https://archlinux.org/packages/extra/x86_64/dragonfly-reverb-lv2/files/) im [Jalv-Host](https://man.archlinux.org/man/jalv.1.en) vor. Das ermöglicht die Steuerung ohne zusätzliches Fenster. Vor dem Ausbau mit denselben MIDI-Noten, derselben SoundFont-Datei und demselben Ausgang gegen Ubuntu hören. Gleiche Versionsnummern allein belegen keine Klanggleichheit. Bei hörbaren Abweichungen zuerst Dragonfly-Einstellungen, Routing, Pegel und FluidSynth-Versionen vergleichen.

Den Hallregler anhand der tatsächlich installierten LV2-Portnamen und Wertebereiche anbinden. Den Direktschall konstant halten und frühe und späte Reflexionen gemeinsam im Verhältnis der Referenzeinstellung skalieren. Bei 0 % bleibt der interne Preset-Hall von FluidSynth erhalten. Der Referenzwert wird beim Hörvergleich ermittelt. Die Prozentwerte in der Demo sind Platzhalter.

## Lokaler Betrieb

Ein Python-Dienst im Benutzerkonto jinju startet nach Bedarf im grafischen Benutzerkontext. Er übernimmt MIDI, Analyse, Sound und die lokale Flask-Oberfläche auf `127.0.0.1:5000`. Die Signalverarbeitung läuft unabhängig von Browseranfragen. Der bestehende Python-Analysator und die HTML/CSS-Klaviatur bleiben erhalten. Schriften für den Offline-Betrieb lokal mit passender Lizenz bereitstellen.

1. Einen Port mit python-rtmidi öffnen. Note On mit Velocity 0, Note Off, Sustain und Anschlagstärke berücksichtigen. Den ausgewählten Eingang genau einmal an Analyse und FluidSynth weiterreichen. Kein automatisches Verbinden aller Eingänge. Bei Wechsel oder Trennung alle Stimmen stoppen und den Notenzustand leeren. Die Browserauswahl hat Vorrang. Bankwechsel (CC 0/32), Programmwechsel und Kanallautstärke (CC 7) vom Keyboard ignorieren. Anschlagstärke und Sustain (CC 64) bleiben aktiv.
2. FluidSynth über seine Bibliothek mit JACK-Ausgabe unter PipeWire bei 48 kHz betreiben. Den SoundFont-Pfad für Start und Neustart aus derselben Einstellung lesen. Programm und vollständige Presetwerte über die [Synthese-API](https://www.fluidsynth.org/api/group__synthesis__params.html) anwenden. Keine auf der Platte erzeugten MIDI-Befehlsdateien. Beim Klangwechsel hängende Stimmen vermeiden.
3. Ausschließlich die eigene Stereo-Kette verbinden. FluidSynth speist Dragonfly Hall in Jalv, dessen Ausgang das gewählte Stereo-Paar speist. Direkte Parallelverbindungen verhindern. Bei fehlendem Hall oder SoundFont den konkreten Fehler anzeigen und die Live-Ansicht weiterhin anbieten. Kein stiller Wechsel auf einen anderen Klang. Nur eigene Prozesse beenden. „Alle Töne aus“ muss auch die Hallfahne sofort stummschalten. Den eigenen Effektpfad beim Zurücksetzen stummschalten und den alten Effektpuffer verwerfen. Einen neuen Anschlag unmittelbar danach im Hörtest prüfen.
4. GET /api/chord für die vorhandene Darstellung erhalten. Einen konsistenten Status für Preset, Regler, Audio, verfügbare Geräte und Fehler ergänzen. Browser sendet Änderungen über lokale POST-Endpunkte mit validierten Werten und Herkunftsprüfung. Nur bekannte Geräte-IDs und Preset-Namen akzeptieren. Presets als typisierte Daten lesen. Kein Shell-Code aus Presets oder Web-Eingaben.
5. Vorgaben aus dem Repo lesen, vorhandene persönliche Presets aus ~/.config/midi-studio/presets bevorzugen. Einstellungen getrennt unter ~/.config/midi-shimmer/ atomar speichern. Keine vorhandene Datei ungefragt ersetzen. Gerätemerkmale und Portnamen speichern, da sich numerische IDs ändern können. Bei Mehrdeutigkeit neu auswählen lassen.

## Omarchy am 26. Dezember 2026

Direkt geprüft auf jinju-apple-imac113. Python 3.14.10, Firefox, ALSA-Werkzeuge, PipeWire mit JACK-Kompatibilität und WirePlumber sind vorhanden. Die drei Audio-Dienste liefen. Die interne Analogausgabe und HDMI sind sichtbar. Kein externes MIDI-Keyboard und keine Scarlett wurden dort erkannt. Auf hkr-iMac12-2 waren Scarlett 2i4 und nanoKONTROL2 sichtbar.

Für den vorgeschlagenen Weg fehlen laut lokalem Paketbestand `python-flask`, `python-rtmidi`, `fluidsynth`, `dragonfly-reverb-lv2`, `jalv` und `jack-example-tools`. Alle sechs sind im lokalen Paketkatalog vorhanden. Die [JACK-Werkzeuge](https://archlinux.org/packages/extra/x86_64/jack-example-tools/files/) erlauben Verbindungsprüfung und Routing. Die vorhandene PipeWire-JACK-Installation bleibt bestehen.

Die Referenzdatei liegt auf Ubuntu unter `/usr/share/sounds/sf2/MuseScore_General_Full.sf2` (489519906 Byte, SHA-256 `ae6d5d7a1312359b0d77cebfbc2d4961aff810907f563aa6badfe0fc9a576a56`). Als eigene lokale Datei nach `~/.local/share/midi-shimmer/soundfonts/` auf Omarchy übernehmen, Quell- und Zielprüfsumme vergleichen und außerhalb des Git-Repos halten. Die sechs Presets liegen schon im Projekt. Die Kopien unter `~/iMac12-2-i3pj60o8/.config/midi-studio/presets/` sind inhaltsgleich. Weder das Ubuntu-Installationsskript noch der KDE-Starter passen zu diesem Startweg.

## Abnahme

- Aktueller Ausgangstest auf Omarchy mit `python3 -B -m unittest discover -s tests` ergab `Ran 17 tests in 0.003s` und `OK`. Das prüft keine klingende Audiokette.
- Automatisiert prüfen, dass alle sechs Presets vollständig übernommen werden, Tabwechsel und Neuladen die Noten nicht unterbrechen, der obere Tastaturbereich keine Drone startet und das Pedal keine Töne hängen lässt. Reglergrenzen, ungültige Geräte und Offline-Zustände testen.
- Browser bei 390, 1024 und 1350 Pixel Breite prüfen. Akkord, Verlauf und Klaviatur dürfen sich nicht überdecken. Die funktionale Anwendung mit der stummen Vorschau vergleichen.
- Am Omarchy-iMac erst Testton auf internem Ausgang, dann Yamaha S90 ES per USB und bei Bedarf Scarlett 2i4 anschließen. Anschlusswechsel, Sustain, Panikfunktion, Lautstärke, hörbaren Hall und Wiederanlauf prüfen. Mit gleichen Noten gegen Ubuntu hören und die Klangfreigabe getrennt von den Softwaretests festhalten.
