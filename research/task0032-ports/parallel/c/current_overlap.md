# Ankunft während eines Sendeinterrupts

## Drahtfenster für A und D

Ausgangsdaten sind die [fünf Verläufe nach Entleerung](current_reg.md#nach-entleerung-status-und-nachkredit).
R ist der jeweilige Reglereintritt. Gesucht sind mögliche
TX-Auswahlzeiten s für ein Byteende in (s, s + 84] und höchstens
zwei Enden in (s, s + 4.084]. Die 84 sind die breite Annahme aus
[Ds Paarprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/x_pair.md).
Ein tatsächlicher TX mit 74 oder 61 Takten verkürzt das Intervall
am Anfang um zehn bzw. 23 Takte.

| S | s − R mit zwei Enden | s − R mit einem Ende |
|---:|---:|---:|
| 156.002.758 | 1.235…1.318 | 1.875…1.958 |
| 156.008.758 | 6.156…6.239 | 6.796…6.879 |
| 156.011.558 | 9.597…9.680 | 10.237…10.320 |
| 156.013.158 | 11.573…11.656 | 12.213…12.296 |
| 156.015.558 | 4.712…4.795 | 5.352…5.435 |

Beide Grenzen einschließlich, in CPU-Takten. Bis zum letzten
gezählten Zeichen gibt es keine Pause. Trifft ein früheres als
das vorletzte während TX ein, müssen die nächsten beiden binnen
1.280 weiteren Takten folgen. Ein neues Paket beginnt in allen
fünf Fällen erst deutlich nach der betrachteten Frist. Für das
letzte oder vorletzte Ende e bleibt also e − 84 bis e − 1. Der
[Prüfer](current_overlap.py) zählt zusätzlich jede mögliche
ganzzahlige Wahl vom Reglereintritt bis zum letzten Ende durch.

Die Tabelle ist eine **notwendige Drahtbedingung entlang der
gemessenen Zeitachsen**. Sie beweist weder eine mögliche
TX-Auswahl noch eine unveränderte Folge bei einem Eingriff.
Freie Hardware, frühere RX-Rückkehr, alter Ring, Timer1-Stelle
und Heizweg sind getrennt zu prüfen.

## Tatsächliche Auswahlzeiten

Von 5.012 TX-Diensten ab der ersten Verzweigung in den 16
Ausschnitten auf #3006 fällt bei 44 ein Byteende zwischen
Auswahl und Rückkehr. Bei allen 44 liegt die vollständige Frist
von 4.084 Takten vor. Bei den übrigen überprüft der Prüfer
mindestens das gesamte TX-Intervall. Gleiche Präfixe zählen je
Ausschnitt. Alle 44 starten mit leerer RX-Hardware.

| Umgebung bei TX | Vier Enden | Fünf Enden | Sieben Enden |
|---|---:|---:|---:|
| Vordergrund | 1 | 1 | 29 |
| Innerhalb Timer1 | 0 | 0 | 13 |

In allen 44 Fällen erfolgt schon die erste RX-Rückkehr vor dem
nächsten Ende. Der kleinste Abstand bis dahin beträgt 355 Takte.
Das betrifft N60 Byte 11 bei TX-Auswahl 144.822.237 vor 0x2c020,
Dauer 74 Takte, Ende +44, Lesealter 236, RX-RETI +329.

Zwischen R und H₁ liegt ein Byteende in zwei tatsächlichen
TX-Diensten. Beide unterbrechen den Vordergrund.

| TX-Auswahl | Eingabe | Ende ab Auswahl | Alter bis UDR | RX-RETI ab Auswahl | Lücke |
|---:|---|---:|---:|---:|---:|
| 156.080.413 | N64 Byte 10 | 25 | 84 | 158 | 507 |
| 156.078.217 | N63 Byte 15 | 61 | 47 | 157 | 544 |

In keinem der 44 Fälle greift die spezielle Voraussetzung von ein
bis zwei Enden. Bei der [einzigen Auswahl vor 0x2c07a](current_x.md)
kommt das nächste Byte erst danach. Das widerlegt keine allgemeine
Zeitgrenze und erlaubt keine Freigabe für weitere Phasen.

## Gegenprobe ohne TX

Über alle geprüften Empfangslesungen ab N15 beträgt das größte
Lesealter 778 Takte. Bei S = 144.024.319 endet N101 Byte 7 bei
146.246.955. Ab diesem Zeitpunkt kehrt Timer1 bei +177 zurück,
der Überlauf läuft von +178 bis +258 und COMPB von +259 bis +744.
RX1 liest bei +778, RX2 bei +861. Die zwei Rückkehren liegen bei
+827 und +910. Bei +640 ist das zweite Byte schon fertig. Das
nächste folgt bei +1.280. Hier ist kein TX beteiligt. Ein Alter
über einer Zeichendauer beweist also noch keinen Datenverlust.

[Nachprüfung](current.md) mit `parallel.c.current_check`. In der
JSON-Ausgabe stehen die tatsächlichen Überschneidungen unter
`overlaps`, die Zeitfenster unter `regulators[].lastTwo`.
