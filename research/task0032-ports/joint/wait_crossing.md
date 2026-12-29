# X44 · Der Wechsel von 322 auf 321 offene Z-Schritte

**Bei leerer Queue und 321 offenen Schritten bleibt das vierte
N21-Byte in allen 80 Zeitlagen je Zählerstand erhalten.** Bei 322
gehen wie im [ursprünglichen Reglerausschnitt](wait_prior.md) 22
von 80 verloren. Geändert werden der anfängliche Rückstand, die
Belegung und der Zähler für das Entspannen von Advance. Zwischen
den beiden Timer1-Aufrufen gibt es keinen Eingriff.

## Warum ein Schritt zählt

Eingeschaltete Kompensation, Schwellwert 320, leere Queue und
kein aktiver Platz. Der Vorhalt ist null. E hat zwei offene
Rückschritte bei I = 36. Die übrigen [Vorgaben des Originals](wait_prior.md)
bleiben erhalten, einschließlich der frühen Sendephase, des zeitlichen
Abstands der zehn Eingabebytes und der vorgegebenen Z-Stufe 15.
Der [Prüfer](wait_crossing.py) führt ab −3.090 den Regler und alle
Dienste auf derselben CPU aus.

Der erste Timer1 gibt keine Flanke aus. Bei 321 und 322 bleibt
er auf dem [Warteweg ohne Belegungstest](wait_owners.md).
Der zweite unterbricht bei +40 vor der CLI `0xe438` und gibt
einen negativen Z-Puls aus. Bei 321 Schritten **vor** dem Puls
erreicht er jetzt den [Leerlauf](wait_vacant.md).
Der Weg über die Belegungsprüfung ist hier kürzer als der Weg
über die Prüfung der Bewegungsgrenze. In beiden Fällen erreicht
er wieder `0xecda` und fordert TOP 3.000 an.

| Z-Rückstand vorher | Danach | Zähler vorher | Zeitgewinn | Späteste Lesung von Byte zwei | Kleinste Reserve vor Start fünf |
|---|---|---|---:|---:|---:|
| 322 | 321 | 0, 1 oder 70 | 0 | +2.113 | −6 |
| 321 | 320 | 0 | 25 | +2.088 | 19 |
| 321 | 320 | 1 oder 70 | 26 | +2.087 | 20 |

Die Spalten für Lesen und Reserve gelten für die bereits negative
Richtung. Bei vorher positiver Richtung wird Byte zwei bereits im
zweiten Timer1 gelesen. Diese Kontrolle bleibt in allen Gruppen
erhalten. Ohne Richtungswechsel gewinnt TX bei +794 an `0xec26`.
Selbst bei 321 offenen Schritten ist Byte vier bei der Lesung von
Byte zwei bereits fertig. Sein Platz im Schieberegister genügt bis
zum [erkannten Start von Byte fünf](wait_suffix.md). Die strengere
Grenze vor Abschluss von Byte vier wird dabei verfehlt.

Bei 322 ist das Ergebnis unabhängig vom Entspannungszähler.
Der Prüfer wiederholt dafür zusätzlich alle Assertions des Originals.
Die 480 Ausführungen je Bild enden vor Abschluss des fünften N21-Bytes.
Das sind Modellkontrollen. Die [Zeitbedingungen am X-Ende](wait_closure.md)
schließen die vorbereitete Vorgeschichte bei entsprechendem Betrieb
weiter aus. Eine andere Sendephase oder ein anderer E-Auftrag kann
den Vergleich ändern.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions und den
[gebundenen Eingaben](../solo_auto.md#wiederholen) ausführen.

```sh
python3 -B -m unittest joint.wait_crossing_test
python3 -B joint/wait_crossing.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die [Tests](wait_crossing_test.py) prüfen beide Gleichstände und
alle 71 Zählerwerte in der Zeitrechnung. Die vier Programme stimmen
an 3.213 abgerufenen Befehlsadressen und in den Berichten überein.
SHA-256 der sortierten JSON-Zeile mit LF ist
`2883d5b98a8f46091cda0bd260476dfc8446d19d7877841b03cfcb114c0be713`.

`conditional=True`, `prepared=True`, `fifthStartObserved=True`,
`fifthComplete=False`, `runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
