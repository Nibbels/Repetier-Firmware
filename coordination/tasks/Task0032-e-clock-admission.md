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
