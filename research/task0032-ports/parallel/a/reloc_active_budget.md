# H2 · Gemeinsame RX-Grenzen für N58 und N88

RF2000-X44 Solo, 02.01.2027, 64cd6eef. **Bei laufender Bewegung
reichen in 96.691 der 97.001 Gruppen die vollen Kosten für
einen E-Dienst unabhängig von seiner Lage.** In den übrigen
310 liegt zwischen der bedingten RX-Grenze und dem nächsten
COMPA-Flag ein Abstand von mindestens 273 CPU-Takten.

## Wann gilt die Übertragung?

Wie in der [gemeinsamen Rechnung](reloc_stream.md#gemeinsamer-nachweis)
beginnt die Gruppe mit dem ersten Byteende x bei zuvor freiem
Empfang. Zum Empfang zählen alle unmittelbar folgenden Byteenden
bis einschließlich der jeweiligen Rückkehr. Bei mindestens
640 Takten je Byte kann das dritte frühestens bei x + 1.280 enden.
Die Rechnung verlangt die Rückkehr strikt davor. Es gelten
die dort genannten IRQ- und Hardwarebedingungen.

* Höchstens je ein Dienst COMPA, COMPB und Überlauf mit Flag
  vor x + 1.280 und Rückkehr nach x. Eingangs laufende und
  bereits fällige Dienste zählen. Die [Timerkosten](reloc_stream.md)
  gelten unter den dort geprüften Voraussetzungen zur Timer3-Phase,
  zu PWM, WDI und ADC. Der [volle E-Dienst](reloc_timer.md#compa-für-laufende-e-bedienung)
  erhält hier bis zu 262 Takte. Für angefangene Dienste wird
  keine bereits geleistete Arbeit gutgeschrieben.
* U umfasst die gesamte restliche Arbeit bis zum Freiwerden
  des Empfangs, längstens bis x + 1.280. Dazu gehören die
  Eigenzeit von Timer1, ein laufender TX-Dienst, weitere
  Sperren, Rückkehrlücken und Vordergrund. Für eine geänderte
  Ausführung ist ein eigener Grenzwert für U nötig. Die folgenden
  Maxima sind aus den geprüften Abläufen gemessen.
* Zwei RX-Dienste mit je 82 und ein Überlauf mit 85 werden
  immer vollständig berechnet. Mit den Spalten A und B muss
  U + 164 + 85 + A + B höchstens 1.279 ergeben. Solange diese
  Voraussetzungen gelten, ist die Reihenfolge der berechneten
  Dienste unerheblich. Eine Zeile mit A = 0 verlangt den
  Ausschluss von COMPA bis zur errechneten Rückkehr.

## N88 während der Bewegung

[2.560 Starts](reloc_active.md), 97.280 Bytes. Die Gruppierung
erlaubt bei kurzen B-Wegen auch dann ein A, wenn keines
aufgezeichnet wurde. Fehlende B werden mit 322 angesetzt.

| B bis | A bis | Gruppen | U gemessen höchstens | U zulässig bis | Summe höchstens |
|---:|---:|---:|---:|---:|---:|
| 322 | 262 | 62.822 | 378 | 446 | 1.211 |
| 536 | 262 | 30.134 | 229 | 232 | 1.276 |
| 708 | 262 | 2.096 | 36 | 60 | 1.255 |
| 708 | 0 | 1.949 | 220 | 322 | 1.177 |

In der letzten Zeile erfüllen 1.639 Gruppen auch U ≤ 60.
Für die übrigen 310 prüft der [Auswerter](reloc_active_budget.py)
beide benachbarten E-Dienste. Die letzte Rückkehr liegt mindestens
838 Takte vor x. Das nächste Flag folgt frühestens bei x + 1.356.
Beide Nachbarn sind in der Spur vollständig vorhanden.

Für eine veränderte Ausführung dieser 310 Gruppen genügen daher
folgende Bedingungen bei unveränderten übrigen Voraussetzungen.

* Die frühere Rückkehr bleibt bei oder vor x.
* Bei U ≤ 220 darf das folgende Flag bis auf x + 1.177
  vorrücken. Gegenüber der frühesten beobachteten Lage ergibt
  das 179 Takte. Für U ≤ 322 genügt x + 1.279.
* Verwendet man die Zeitlage und das U **derselben Gruppe**,
  bleiben bis zum nächsten Flag mindestens 273 Takte. Das ist
  die gemeinsame Reserve für zusätzliches U und ein früheres
  Flag relativ zu x. Die separate Grenze U ≤ 322 bleibt bestehen.

Die engste Summe von 1.276 gehört zu einer vorsorglich mit A
und Überlauf belasteten Gruppe bei Start 148.115.046. Tatsächlich
war dort nur B unter den drei Timer0-Diensten im Horizont.
Die [gemessene längste Gruppe](reloc_active.md#engste-folge-bei-start-148070422)
dauert 974 Takte und liegt bei einem anderen Start.

## N58 bei ruhendem E

[871 Starts](reloc_thermal.md), 85.852 Bytes. Keine E-Buchung,
keine Flanke, keine COMPA-Auswahl. Die sieben Kontrollpunkte
und der Endzustand haben jeweils TIMSK0 = 5. Für eine
Übertragung ist die Abwesenheit des A-Dienstes Voraussetzung.

| B bis | A bis | Gruppen | U gemessen höchstens | U zulässig bis | Summe höchstens |
|---:|---:|---:|---:|---:|---:|
| 322 | 0 | 57.823 | 474 | 708 | 1.045 |
| 536 | 0 | 25.411 | 398 | 494 | 1.183 |
| 708 | 0 | 2.270 | 303 | 322 | 1.260 |

Bei 241 Gruppen endet die Aufzeichnung vor oder genau auf
x + 1.280. Es handelt sich jeweils um einen bereits vor x + 640
abgeschlossenen Einzelempfang. Für diese Gruppen prüft der
Auswerter die beiden nächsten Hardwaretermine für COMPB und
Überlauf gegen die vorigen Flags. Beide liegen frühestens bei
x + 1.280. Kein entsprechender Dienst reicht von vorher herein.
Die reale Rückkehr liegt vor dem Schnitt oder genau darauf.
Es wird keine spätere Bedienung aus der Spur abgeleitet.

Ein pauschal zusätzlicher A-Dienst mit 262 Takten überschreitet
bei 543 Gruppen der ersten beiden Zeilen und bei 495 der letzten
Zeile die zulässige Summe. Das sind 1.038 zu weite Schätzungen
für einen hypothetischen Zusatzdienst. Die Rechnung liefert
dort keine Aussage über einen Druck mit neu aktivierter E-Achse.

## Wiederholung

Zuerst die beiden [N58-](reloc_thermal.md#wiederholung) und
[vier N88-Verzeichnisse](reloc_active.md#wiederholung) prüfen.
Der Auswerter vergleicht beide Bilder und die SHA-256-Werte der
Spuren, bildet die Gruppen neu und prüft die ganzzahligen
Grenzfälle mit zwölf Gegenproben.

    python3 -B parallel/a/reloc_active_budget.py "$PA" "$PN" "$HA" "$HN" "$TA" "$TN"

Gemeinsam 182.505 Gruppen je Bild in den beiden Versuchsreihen.
Die Aussagen zur zeitlichen RX-Bedienung ersetzen weder die
Prüfung des Softwarerings noch die Fortsetzung der Bewegung
nach dem Schnitt.
