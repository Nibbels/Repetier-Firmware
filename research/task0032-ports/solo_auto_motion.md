# Solo X44 · Bewegungsplanung und weitere indizierte Zugriffe

[Der Prüfer](solo_auto_motion.py) ordnet auf Arduino #2997 und Native
#1433 je **18 weitere Schreibstellen und 258 weitere Lesestellen** zu.
Ausgehend von der [Temperaturprüfung](solo_auto_thermal.md) mit
106 offenen Schreibstellen und 857 offenen Lesestellen bleiben
**88 Schreibstellen und 599 Lesestellen**. Die beiden Bilder müssen
dieselben Zielmengen und dieselben offenen Befehlsadressen liefern.

| Bereich | Schreiben | Lesen |
|---|---:|---:|
| `MotionPlanner::prepareCheckedMove` | 0 | 92 |
| `MotionPlanner::updateLookahead` | 3 | 63 |
| `Printer::prepareDestinationSteps` | 0 | 40 |
| `PrintLine::setSegmentGeometry` | 0 | 20 |
| `PrintLine::prepareQueueMove` | 0 | 13 |
| Bettnetz laden, speichern, bestätigen und löschen | 13 | 10 |
| `UIDisplay::setStatusP` | 2 | 0 |
| Temperaturmeldungen mit Maskenindex | 0 | 2 |
| Aktiver Extruder und Reglerkalibrierung | 0 | 18 |

## Bewegungsplanung

Die [bisherige Warteschlangenprüfung](solo_qual_xzqueue.md) begrenzt
den Schreibindex auf 0 bis 39. In `updateLookahead` liegt die Kopie
des Index bei Y+1. Beim Rückwärtsschritt wird aus null die 39.
Die Prüfschritte unterscheiden den Zeiger auf die vorherige Zeile
in r3 und r2 vom gespeicherten Zeiger auf die aktuelle Zeile bei
Y+5 und Y+6. Nur der Zweig mit einem Zeiger ungleich null erreicht
die Zugriffe auf die vorherige Zeile. Die drei Schreibbefehle bei
`0x175f0`, `0x175f2` und `0x175fa` treffen innerhalb der 65 Bytes
die Abstände 57, 56 und 0. Der zweite Befehl verringert X vor dem
Schreiben.

Die vier Durchläufe in `prepareQueueMove` erhöhen die Zeiger jeweils
um vier Bytes. Nur die ersten drei Achsen verwenden die kartesischen
Werte. Alle drei Aufrufer haben für die Kopie des vollständigen
`MoveTarget` jeweils mindestens 48 lokale Bytes ab Y+1.
`prepareDestinationSteps` weist Indizes ab drei zurück. Für die
beiden Zugriffe auf die Wobble-Korrektur mit einem zusätzlichen
Abstand von sieben Bytes scheidet Achse zwei auf allen Zuwegen aus.

Die vier Abstände für `setSegmentGeometry` und `prepareCheckedMove`
kommen je nach Aufrufer aus Y+37 oder Y+1. Bei der Direktfahrt wird
der niederwertige Teil des Zeigers in Y+29 zwischengespeichert,
der höherwertige Teil bleibt in r17. Für die optionalen Argumente
prüft der Lauf die jeweiligen Nullzweige. Eine Beschleunigungstabelle
erreicht man auch über einen Weg, der den engeren Achsentest überspringt.
Hier gilt die Auswahl aus vier Achsen in `setSegmentGeometry`.
Die zwischenzeitlichen X/Z-Schreibbefehle in `prepareCheckedMove`
ändern ausschließlich die Abstände 0, 20 bis 39, 52 und 53.
Die Achsennummer bei Abstand 2 bleibt erhalten.

## Bettnetz, Temperatur und Anzeige

Beim Laden und Bestätigen eines Bettnetzprofils gehen elf Bytes
Kopfdaten und vier weitere Bytes an die jeweilige lokale Ausgabe
ab Y+1. Die Seitenschleifen verarbeiten maximal 64 Bytes. Ihre
Zweiergruppen beginnen an geraden Abständen von 0 bis 62.
Das Löschen des Arbeitsnetzes erfasst die ersten 288 Bytes des
299 Byte großen Objekts. Die Statuszeile kann 20 Zeichen und das
abschließende Nullbyte aufnehmen.

Die zwei Maskenleser in `manageTemperatures` verwenden den
Meldungszähler. Ein neuer Bericht beginnt bei null. Beim Erreichen
von 61 endet der aktive Bericht. Für alle Zählerstände von 25 bis
60 spielt der Prüfer die Division von Zähler minus 25 durch zwölf
mit dem Übertrag der AVR-Befehle nach. Der Quotient liefert nach
Verdopplung nur 0, 2 oder 4. Beide Bytes der ausgewählten Maske
liegen damit im Bereich `0x08ec…0x08f1`.

Die [Startprüfung](solo_qual_startup.md) schließt frühe Zugriffe
vor der Zuweisung an `Extruder::current` auf den betrachteten Wegen
aus. Mit diesen Registerquellen kann die Datenflussanalyse 16 Stellen
in `pidCalibrationValid` und zwei weitere Reglerzugriffe auflösen.

## Wiederholung und offene Arbeit

`python3 -IB solo_auto_motion.py 2997.zip 1433.zip` erwartet beide
Originalarchive und aktive Assertions. Der Lauf berechnet die
vorherigen X/Z-Zuordnungen neu. Je Bild prüfen 22 Gegenproben unter
anderem veränderte Achsen, Schleifengrenzen, Schrittweiten, Division,
Aufrufargumente, zusätzliche Vorgänger und verkürzte Objektbereiche.

Die größten offenen Gruppen nach Anzahl der Befehlsadressen sind
`EventLog::Service` mit 42, `GCodeInput::readFrame` mit 41,
`UIDisplay::parse` mit 38 und `MoveQueue::extendLookahead` mit 30.
Beim Laden und Speichern des Bettnetzes sind insbesondere die
datenabhängigen Koordinaten der Matrix offen.

Es gelten die bisherigen Bedingungen für Stack, ABI, Interrupts,
Objektlebensdauer und die Abwesenheit fremder Schreibzugriffe auf die
verfolgten Zeiger, Indizes und Reglerfelder. Die Zielmengen können
mehrere mögliche Bytes enthalten. Eine Freigabe ergibt sich aus
diesen Adresszuordnungen nicht. `releaseProof=False`.
