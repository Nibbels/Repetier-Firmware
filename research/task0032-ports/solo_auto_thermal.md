# Solo X44 · Temperaturmessung und Regler

[Der Prüfer](solo_auto_thermal.py) ordnet auf Arduino #2997 und Native
#1433 je **45 Schreibstellen und 118 Lesestellen** zu. Vom
[vorherigen Stand](solo_auto_writes.md) mit 151 offenen Schreibstellen
und 975 offenen Lesestellen bleiben **106 und 857**. Pro Befehlsadresse
wird die Menge der möglichen Zielbytes verglichen. Ein Schleifenbefehl
zählt einmal, auch wenn er mehrere Bytes erreicht.

| Funktion | Schreiben | Lesen |
|---|---:|---:|
| `sampleForControl` | 13 | 26 |
| `autotunePIDPrepared` | 9 | 38 |
| `checkAdcAge` | 5 | 4 |
| Lambda in `waitForTemperatures` | 4 | 1 |
| `setHeaterDuty` | 3 | 11 |
| `revokeHeaterLocked` | 3 | 3 |
| `manageTemperatures` | 2 | 15 |
| `cachedReadingFresh` | 2 | 7 |
| `HeaterSample::release` | 2 | 2 |
| `Ledger::record` | 2 | 2 |
| `temperatureAdcSample` | 0 | 7 |
| `liveTemperatureValid` | 0 | 2 |

## Regler und Kanäle

Die ELF-Daten enthalten die Regleradressen `0x02be` und `0x0358`
sowie die Kennungen 0 und 1 am Anfang der beiden Regler. Der Prüfer
verbindet die [Startprüfung](solo_qual_startup.md) mit der
[Reglerauswahl](solo_qual_temperature.md). Er prüft auch die Zugriffe
über `Extruder::current` und alle 15 Übergänge zu `cachedReadingFresh`.
Vor der Initialisierung von `current` verhindert die geprüfte
Startbedingung den Eintritt in die betreffenden Pfade.

Die beiden Regler haben je fünf Bytes für die letzte Messung.
Die ADC-Felder umfassen drei Kanäle mit einem, zwei oder vier Bytes
je Eintrag. Der zusätzliche Aufrufer aus `printTemperatures` übergibt
Kanal 2 und einen Nullzeiger für den Zeitstempel. Der Sprung von
`temperatureAdcSample` zu `checkAdcAge` erhält dieses Argument.
Die vier Schreibbefehle für den Zeitstempel erreicht nur der Pfad
mit einem gültigen Zeiger auf die acht Bytes der Beobachtung.

## Lokale Puffer und Schleifen

Die Frames von `manageTemperatures` und `autotunePIDPrepared` umfassen
139 und 260 Bytes. Der Prüfer verfolgt vorübergehende Verschiebungen von
Y über beide Seiten der Verzweigungen. Zusammenlaufende Wege müssen
dieselbe Verschiebung ergeben. Damit lassen sich auch die drei lokalen
`HeaterSample`-Objekte ab Y+103, Y+150 und Y+147 prüfen. Alle drei
beginnen mit Kanal `0xff`. Der Messpfad trägt nach der Kanalprüfung
eine Kennung ein. Die Freigabe setzt das erste Byte auf `0xff` zurück.
Die Heizungsansteuerung prüft die Zeiger und vergleicht den gespeicherten
Kanal mit dem gewählten Ausgang, bevor sie dessen Zustand adressiert.

Für die zwei Aktualisierungen im PID-Abgleich reduziert der Code
das geladene Byte zunächst auf 0 oder 2. Die zweite Aktualisierung
verwendet 1 oder 3. Die Vierergruppen liegen innerhalb der sechs
Einträge ab Y+1. Nur ein Zeiger ungleich null erreicht die Ausgabe,
die in sechs Schritten je vier Bytes weitergeht. Im Bewegungs- und
Temperaturbetrieb werden außerdem die beiden Zeiger der Wartefunktion
bis zu den einzelnen Bytes Y+43 und Y+51 des Aufrufers verfolgt.

Bei der Ausgabe der Temperaturmeldungen bleiben in
`manageTemperatures` die zwei Leseadressen `0x2c482` und `0x2c484`
offen. Ihr Maskenindex entsteht über eine gesonderte Division.
Die bereits geprüften Schreibzugriffe des Ereignisspeichers reichen
für diesen Lesepfad nicht aus.

## Wiederholung und Geltung

`python3 -IB solo_auto_thermal.py 2997.zip 1433.zip` erwartet die
beiden Originalarchive und aktive Assertions. Der Lauf berechnet alle
vorherigen Zuordnungen neu. Er prüft für die zwölf Funktionskörper
die Bytes und eingehenden Kanten, verfolgt die Argumente und vergleicht
jedes Ziel mit den Grenzen seines Eintrags und des umgebenden Objekts.
Die verbleibenden Befehlsadressen und die neuen Zielmengen müssen auf
beiden Builds gleich sein.

20 Gegenproben je Bild ändern unter anderem Schleifenzähler,
Kanalgrenzen, Aufrufargumente, Reglerdaten, die Verzweigung vor der
Ausgabe und einzelne Objektgrenzen. Es gelten weiterhin die Bedingungen
für Stack, Registererhalt, Interrupts und Objektlebensdauer. Insbesondere
dürfen fremde indirekte Schreibzugriffe keine Kennungen, Zeiger oder
gespeicherten Indizes überschreiben. Diese Prüfung erfasst Adressen.
Das Zeitverhalten der Regelung und die Abnahme bleiben gesonderte
Aufgaben. `releaseProof=False`.
