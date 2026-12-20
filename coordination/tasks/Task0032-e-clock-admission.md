# Task0032 · E-Kalibrierung und Timer0

## Fehler und Akzeptanz

Schritte/mm und maximaler Vorschub stehen in verschiedenen EEPROM-Blöcken. Beide können für sich gültig sein, obwohl der gemeinsame Wert für den E-Timer nicht mehr in 32 Bit passt. Das war in [08dd38d3](https://github.com/Nibbels/Repetier-Firmware/commit/08dd38d3a4961f1d1f7c2832b0c26f689d36438e) möglich. Die Plausibilitätsprüfung für die Beschleunigung deckt diesen Fehler nicht ab.

Bei 4 Schritten/mm, 0,00002 mm/s und 250.000 Timertakten/s ist der nominelle Abstand 3.125.000.000 Takte. Ein Wechsel von 32 auf 16 Mikroschritte halbiert die Kalibrierung. Für 6.250.000.000 Takte gibt es keinen darstellbaren Abstand. In der RF2000-Hostprobe mit betroffenem inaktivem E1 traten vor der Korrektur 19 EEPROM-Schreiboperationen und zwei Treiberänderungen auf. Das Problem fiel erst bei der Werkzeugwahl auf. Mit aktivem E0 stoppte der alte Pfad nach dem Speichern.

1. Änderungen über Bedienfeld, Mikroschrittgruppe und M206 müssen die resultierende Kombination für den laufenden Betrieb und für den nächsten Start vor dem ersten Schreiben prüfen. Bei ungültigem Vorschlag bleiben EEPROM, Treiber, Freigaben, aktiver Takt und Livewerte unverändert. Auch das zweite Werkzeug ist einzubeziehen.
2. M206 publiziert bei einem geänderten Bewegungsblock alle darin enthaltenen Werte. Deshalb muss auch eine reine Advance-Änderung den daraus übernommenen Vorschub gegen die aktuellen Schritte/mm prüfen. Eine unveränderte Rückmeldung publiziert nichts.
3. Ist der zweite Block beschädigt oder bricht die Bedienung beim Lesen ab, dürfen keine Schreiboperationen oder Treiberänderungen folgen. Die Fehlersperre bleibt wirksam. Beim Laden einer alten, formal intakten, aber unvereinbaren Kombination führt der Weg über den Einstellungsfehler vor der Ausgangsfreigabe. Die Daten bleiben erhalten. Keine Änderung des EEPROM-Formats.
4. Ein einziger Grenzentscheid durch `PhysicalEClock::prepareInterval`. Bei 2 Schritten/mm scheitert der Vorschub mit binary32-Bitmuster `0x37f42402`, der nächste Nachbar `0x37f42403` besteht. Der unabhängige terminale Schutz beim direkten Anwenden ungültiger Livewerte bleibt im Test.

## Reproduktion

`python3 tests/task0032-tool-motion.py`, `python3 tests/eeprom-storage.py` und `python3 tests/eeprom-protocol.py`. Der erste Test extrahiert die tatsächlichen Einstellungs-, Initialisierungs- und Werkzeugpfade und modelliert die Peripherie. Bei der Startprobe endet die Aussage am Ende von `loadFull`. Die spätere Anzeige im Startablauf wird nicht erfasst. Der Fall mit dem thermischen Abbruch während der Veröffentlichung bleibt eigenständig.

Vorprüfung auf dem Host mit vier Boardvarianten, je 146 Aufrufe einschließlich expliziter Einwerkzeug-Ausschlüsse. Die neue Grenzprobe einschließlich des alten Ladefalls zeigte zuvor 102 Fehlschläge bei 560 Aufrufen. Nach der Korrektur bestanden diese Aufrufe und 24 weitere Gegenproben beim Lesen des zweiten Blocks. Beide EEPROM-Tests bestanden. Der Stand ist bis zur AVR-Prüfung ein Entwurf. Die Kosten des zusätzlichen Lesens gehören zum Einstellungsweg. Zeit- und Platzreserven müssen am gelinkten Programm neu geprüft werden.

### Erster Build und Prüfung des Ladezeitpunkts

[Head e02ee6c2](https://github.com/Nibbels/Repetier-Firmware/commit/e02ee6c207031a0f06998e0a6e50f692a7d56c60), [Testmerge 57c9fb6f](https://github.com/Nibbels/Repetier-Firmware/commit/57c9fb6f71657d03484031495a4aad39d7a1149c). [#2948](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50575411992) meldete sechs Kompilierfehler in den Hosttests. [Native #1384](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50575411979) baute beide Varianten und stoppte beim Vergleich wegen des fehlerhaften kanonischen Berichts. [Simulation #1904](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50575411995) bestand. Der erste Entwurf belegt 246.540 / 253.550 / 253.510 / 248.342 Byte Flash bei unverändertem statischem SRAM. Die 402 Byte bis 0x3e000 auf dem RF2000 sind eine Messung am verworfenen Entwurf.

Vier Tests übernehmen den Körper von `loadFull` ohne Extruder-Modell. Die nachgeschaltete Prüfung hätte zwar die Ausgänge gesperrt, aber ein Treiber hätte bereits während des Ladens den geänderten Mikroschrittmodus erhalten können. Deshalb prüft jetzt die vorhandene exklusive Sitzung die vollständigen E-Paare vor dem ersten Aufruf des Blockverbrauchers. Dieser Schritt erfolgt nach der Prüfung aller Einzelblöcke und löst keine automatische Reparatur des Altbestands aus. Die Gegenprobe verlangt für eine ungültige Kombination null übernommene Blöcke und null Treiberschreibvorgänge. Der positive Nachbar muss alle Blöcke übernehmen. Die vier vorhandenen Tests bleiben unverändert.

Der Jerk-Test übernimmt den zusätzlichen Vorschlagswert bei der Zulassung. Das Mesh-Modell prüft die live gültige und die gespeicherte Gegenhälfte getrennt. Auch ein Fehler am inaktiven Werkzeug muss die gesamte Gruppe vor dem Schreiben abweisen. Im lokalen Hostlauf meldet der reguläre Werkzeugtest 490 ausgeführte Fälle und 94 ausdrücklich ausgelassene Fälle für nicht vorhandene Werkzeuge. Die gemeinsamen EEPROM-Prüfungen bestehen.
