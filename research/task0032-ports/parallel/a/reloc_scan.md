# X44 · Auswahl der Messpunkte nach der Schichtänderung

Der [Prüfer](reloc_scan.py) verwendet dieselben 16 Geometrien und
dieselbe unabhängige Berechnung wie der [Vergleich von Arduino #3000
mit Native #1436](../../solo_pair_audit_scan.md). Er vergleicht jeden
Rückgabewert und die zugehörigen Takte direkt mit einer neuen Rechnung
auf #3000. Die Implementierung, das Modell und der Interpreter sind
über die bisherigen SHA-256 gebunden. Die Messung endet unmittelbar
vor der Fahrt bzw. vor dem Speichern oder nach der Abbruchanforderung.

## Lokales Ergebnis

Im Pilot-ELF 9c95d83b stimmen alle Ergebnisse und Taktzahlen mit
#3000 überein. Alle 16 Änderungen an Operanden wurden verworfen.

| Eingang | Anzahl | Ergebnis |
|---|---:|---|
| Uhreingabe und Randwerte | 65.540 | je 105 Takte |
| Einstellungen | 1.481 | 19 ungültig, 126 ohne passenden Punkt, 1.336 Speicheraufträge |
| Positionsentscheidungen | 6.400 | 1.792 Abbrüche und 4.608 Fahrziele |

Die elf beobachteten Codebereiche haben neue Anfänge und gleiche
Längen. Der Vergleich fordert denselben Eigentümer, abgesehen von
den Nummern der LTO-Klone. Die neun RAM-Adressen liegen acht Byte
höher. Die Feldnummer 0xa03 im EEPROM bleibt gleich. Der Prüfer
ordnet nur die drei Rückgabeadressen für ungültige, fehlende und
speicherbare Einstellungen zu. Inhalt der angeforderten Änderungen,
Achsen, Positionen, Abbruchcode und Zyklen werden unverändert verglichen.

## Wiederholung

PyPy 3.11 mit aktiven Assertions. In Reihenfolge die Archive #2992
und #1436, avr-objdump mit den benachbarten Werkzeugen und #3000
übergeben. Für den lokalen Lauf folgt `--pilot` mit dem Verzeichnis
RF2000-X44. Für den Paarlauf folgen `--pair`, getesteter Commit,
beide ZIP-Prüfsummen und beide ZIPs, jeweils Arduino vor Native.
Der Paarmodus prüft die Archive und die ELF-Segmente mit den neuen
Größen vor der Ausführung. Im Vergleich mit #3000 liefern #3006 und #1442 zu
[f37aed6b](reloc_native_pair.md) dieselben Antworten und Taktzahlen.
65.540 Uhreingaben, 1.481 Einstellungen, 6.400 Positionsentscheidungen
einschließlich 1.792 Abbrüchen und 16 Gegenproben je Bild.
Keine Messung am Gerät.
