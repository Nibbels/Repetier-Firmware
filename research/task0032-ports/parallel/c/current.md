# Nachschub mit Heizfreigabe auf f37aed6b

Auftrag aus [D, benötigte gemeinsame Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/STATUS.md#noch-benötigte-gemeinsame-eingaben).
[A](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/STATUS.md)
übernimmt die Standardkonturen. Hier geht es um die Übergänge
an N55 und N57 und den gleichzeitigen Regleraufruf. RF2000-X44,
ein Hotend, beide Heizkanäle, fest vorgegebene ADC-Eingänge.
Alle Zeitpunkte ab Reset im Modell bei 16 MHz. Die Befehlsfolge
ist vom [Serverversuch](../../joint/solo_host_pty.md) abgeleitet.
Ergänztes N232, N58 M105 an fester Stelle, fünf offene Befehle,
640 Takte pro Byte in beiden Richtungen. Reaktionszeit 640 Takte
nach vollständigem nummeriertem ok. Diese Zeit und die zusätzliche
Pause vor N58 sind Vorgaben. Kein Nachweis einer USB-Latenz.

## Gebundene Eingaben

[Programm f37aed6b](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a).
Die drei Push-Läufe sind erfolgreich. Alle vier ZIPs wurden abgerufen,
gegen die gemeldeten SHA-256 verglichen und auf ZIP-Integrität geprüft.
Die Simulation ist eine getrennte Eingabe. Sie liefert keine der hier
gemessenen UART-Zeiten.

| Lauf | Artefakt | SHA-256 |
|---|---:|---|
| [Arduino #3006](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335433) | 18417850806 | `5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb` |
| [Native #1442](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335457) | 18417686577 | `ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73` |
| [Simulation #1962, Uhren](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335484) | 18414598240 | `e52d22dc40b6e79e38b7ebb13485d0c1e8d6bb7bdb24c812f78af572f31d5774` |
| [Simulation #1962, Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53174335484) | 18414524627 | `7a5608e1f0ee5d54768f15c3ccdd98ff3f114b0ddcd883db6dac019ca9192578` |

## Nachprüfung

[Aufnahme](current_capture.py) als Modul `parallel.c.current_capture`
unter Linux mit PyPy 3.11 v7.3.20, NetworkX 3.4.2, Assertions aktiv.
Getrennte Arbeitsverzeichnisse für C und
[A auf fd2a440b](https://github.com/Nibbels/Repetier-Firmware/tree/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a).
Ab `research/task0032-ports` von C die Verzeichnisse dieses Stamms,
`parallel/c`, dann bei A `parallel/a` und dessen Stamm im Suchpfad.
Die gemeinsamen Hilfen stammen aus der Forschungsbasis da1be986.
Parameter in dieser Reihenfolge wie bei As
[Aufnahme](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/contour_capture.py).

1. Quellbaum 357988099d0d52480b8ea785bb44b8549069eb46 und ZIP #2992
   für das vorbereitete EEPROM.
2. ZIP #1436 für Bootloader und Werkzeuge, avr-objdump mit avr-nm
   und avr-objcopy daneben.
3. ZIP #3006 mit dem aktuellen IRQ-Bericht für beide Bauwege.
4. Einmal ZIP #3006, separat ZIP #1442 als zu untersuchendes Programm.
5. Je ein neuer Ausgabeordner außerhalb von Git.

Das Programm läuft je Bauweg ab Reset. SRAM, Maschinenbefehle der
Beobachter und Startpfad werden mit den Prüfern von A gebunden.
Die erste Verzweigung bei 143.800.000 oder der unmittelbar folgenden
Befehlsgrenze liegt vor dem ersten Byte der neuen Sendung. Nur der
Zeitpunkt der vorgemerkten N58–62 wird verändert. Aus dem späten
Zweig wird die absolute Zeit R des Regleraufrufs im Vorlauf vor
N58 gelesen. Im weiterlaufenden Elternprozess werden weitere
Startzeiten relativ zu R gewählt. Kein CPU-Zustand wird zurückgeladen.
Der tatsächliche Reglereintritt kann sich im jeweiligen Zweig
verschieben. Die dritte Gruppe liegt nach dem ursprünglichen
Leerstand im Bereich des früheren aligned. Jedes ok nach der
Verzweigung wird im jeweiligen Zweig am tatsächlichen TX verfolgt.

Die Fahrt endet nach der Entnahme der ersten X-Fortsetzung N59 und
mindestens 340.000 Takten nach S. Eine zusätzliche Zeitgrenze bei
S + 3.400.000 hält unerwartete Abweichungen zur Diagnose fest.
Eine so beendete unvollständige Fahrt darf nicht als Nachweis zählen.
Die Fahrten reichen nicht bis M400. Die bisherigen
[kompletten Aufträge](refill.md) gehören zu c48c392c.
