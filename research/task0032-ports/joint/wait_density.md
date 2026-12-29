# X44 · Die drei Z-Einstiege bei höherer E-Dichte

**Die [drei Einstiege am Heizpaar](wait_closure.md) scheiden bei
stehendem X-Ende auch ab drei X-Schritten je E-Grundbuchung aus.**
Für diesen Fall darf ECMP höchstens 1.684.808 von 2²³ erreichen.
Ab fünf X je E ist das volle Verhältnis erlaubt. Beide Grenzen
gelten pro Linie nach Quantisierung. Der E-Dienst behält I = 36.

| Fall | Erste benötigte E-Auswahl | Späteste mögliche Auswahl bzw. engster Abstand |
|---|---:|---:|
| Vor der Freigabe des Vorhalts | −1.785 bis −1.720 | −1.833, also 48 Takte zu früh |
| Nach der Freigabe | −1.785 bis −1.720 | Mindestens 37 Takte fehlen |

## Warum der Rückweg keine sieben X je E braucht

Der [Prüfer](wait_density.py) ersetzt die alte Vorwärtsfrist
26.251 aus [wait_limit](wait_limit.md) durch die
[letzten 16 X-Abstände](wait_lastbook.md). Der [Test](wait_density_test.py)
sperrt den alten Aufruf mit dem Buchungsabstand 7.307 ausdrücklich.
Sei q die gebuchte Grundmenge einschließlich ECMP minus Nettoflanken,
h der Vorhalt und P = q + h der offene Saldo.

* Die [Arbeitsrechnung](step_capacity_clip.md) begrenzt q über
  den ganzen Vorlauf auf höchstens 11 bzw. 12. Vom letzten
  Nominalvergleich T aus zurückgerechnet gilt spätestens bei
  T − 7.491 schon q ≤ 1. Bis T − 824 ist auch der letzte
  ausführbare Vorwärtsschritt erledigt. Ein gehaltener
  Gegenschritt ist ohne neue Freigabe unschädlich.
* Ein negatives q setzt wegen der nichtnegativen Buchungen
  mindestens einen früheren Vorwärtspuls voraus. Nach diesem Puls
  bleiben an vollständigen Übergaben die Richtung bekannt und
  das [Restwort](../solo_auto_cooldown.md) W = 0. Die 36 oder 40
  Ticks einer neuen Wartezeit werden bei der Planung des Vergleichs
  vollständig abgezogen. Ein Reset würde die Folgerung aufheben.
* Der [ausführbare Rückbedarf](wait_settle.md) kann nur beim
  Absenken des Vorhalts beginnen. Positive Buchungen, Puls und
  Richtungswechsel können ihn nie aus einem zuvor nicht
  ausführbaren Zustand erzeugen. Das prüft die Induktion über
  6.475 Zustände für Vorhaltfaktor bis 152. Ein negatives E
  bricht diesen Schluss bereits aus P = 0 bei DIR rückwärts.
* Für jeden Beginn mit noch d = 2 bis 512 X-Schritten rechnet
  der Prüfer den kürzesten Abschnitt neu. Er führt zwei Zeiten
  für einen letzten Abstand innerhalb einer Linie und für einen
  Linienwechsel mit. Der erste Abstand ab Ende ist voll, zwei
  Wechsel hintereinander sind ausgeschlossen. Positive
  Buchungen gehen mit null in die Obergrenze für −q ein.

Am [früheren Schnitt](wait_settle.md) T − 6.923 mit höchstens
262 Takten Rückverlegung folgt für solche durchgehenden Folgen
−q ≤ 1. Bei d = 512 decken schon 530.523 Takte mindestens 77
Pulse ab. Für einen Beginn erst bei der letzten inneren
Vorhaltänderung U bleiben 91 Takte Reserve bis zum zweiten
vollständigen Puls. Die vier möglichen Zustände bei der Freigabe
und die [spätesten Rückpulse](wait_anchor.md) bleiben erhalten.

## Voraussetzungen

Es gelten die [Betriebsbedingungen](wait_lastbook.md) mit
ausgeglichener Anfangsbilanz, h = 0, ausschließlich vorwärts
gebuchter E-Grundmenge und fortlaufend normalisiertem ECMP-Rest.
X ist die einzige nominelle Raumachse. Jede Linie, auch ohne
E-Grundbuchung, hat mindestens zwei X-Schritte. Der
[primäre Zeitanker](../solo_booking_scope.md) bleibt intakt.
Die [gekoppelte Energie](../solo_block_service.md) ändert sich
je X-Schritt einschließlich Übergabe um höchstens 480.000,
zuletzt um höchstens 457.140 bis zum Stillstand. Die Rate beträgt
höchstens 14.939 Schritte/s. Jede Vorhaltänderung nutzt die
zugehörige Rate, vor einer Änderung darf der alte Wert höchstens
einen X-Schritt zurückliegen. Am stationären Übergang ist eine
zusätzliche Veröffentlichung mit Rate null zulässig. Keine
Mindestverstärkung ist nötig, weil die Rechnung die Energie am
stehenden Ende direkt mit null ansetzt.

Erforderlich bleiben Advance mit einem Besitzer, gültige Timer
und Objekte, die [IRQ- und UART-Last](../solo_block_terminal.md)
sowie die [Heiz- und Wartebedingungen](wait_junction.md) für
das konkrete Paar auf derselben Uhrphase. Keine Pause, Sperre,
Störung, Direktfahrt oder Rücksetzung. Von U bis zum zweiten
Puls ist nur die Freigabe des Vorhalts auf null zulässig.
[Ein neuer Auftrag](wait_writers.md) oder eine Entleerung
verlangt eine gesonderte Prüfung. Für die Übertragung gelten die
Dienstpreise von Arduino #2995 als Voraussetzung.

## Getrennte Erweiterung auf Vorhaltfaktor 189

Der Grundlauf verwendet unverändert höchstens 152. Mit
`--extended` prüft das Programm zusätzlich jeden der folgenden
Grenzwerte für einen Faktor von null bis 189. Gemeint ist der
ganzzahlige Wert im ausgeführten Slot.

| Größe | Bis 152 | Bis 189 |
|---|---:|---:|
| Globaler Vorhaltdeckel | 34 | 43 |
| Vorhalt vor U bei höchstens 979 Schritten/s | 3 | 3 |
| Produkt bei U mit höchstens 692 Schritten/s | 105.184 | 130.788 |
| Vorhalt bei U | 2 | 2 |
| Zustände der Induktion | 6.475 | 8.932 |

Beim Anstieg rundet `trackLead` ab. Beim Abstieg kann es nur
bis zum alten Wert aufrunden. Daher gilt ab h = 0 stets
h ≤ floor(14.939 × 189 / 65.536) = 43. Auch nach zwei neuen
Buchungen passt der Saldo −43 bis höchstens 12 + 43 + 2 in
16 Bit mit Vorzeichen. Wegen 130.788 < 2 × 65.536 erfordert
h = 2 bei U weiterhin einen nichtpositiven Saldo vor der
Rundung. Bei Faktor 190 reicht diese obere Produktgrenze nicht
mehr. Auch die Rechnung für den früheren Schnitt liefert dann
−q ≤ 2. Das ist eine Grenze dieses Nachweises.

Die Erweiterung prüft die Arbeitsgrenzen von #2995 erneut und
bestimmt aus dem verlinkten Programm den ersten Puls mit
19.585 und die Folge mit 6.666 Takten. Vom vorletzten X bis
U ergeben sich höchstens 1.284 eigene und mit der angegebenen
Last 19.551 Takte. Diese Preise brauchen die zulässigen
IRQ-Quellen und die Ankunftsgrenzen. Die vorbereiteten Prüfungen
verwenden je Bild 1.760 Vorhaltaufrufe und 16 Folgen mit
30 X, sechs oder zehn E, einem oder zwei Queue-Einträgen und
vier ECMP-Resten. Die Aufrufe prüfen Funktionen ohne gemeinsame
Peripheriezeit.

## Welche Referenzlinien die Geometrie erfüllen

| [Profil bei neutralem Fluss](../solo_e_inputs.md) | Linien | X insgesamt | Kleinste X-Zahl | E-Grundbuchungen | Größter Faktor |
|---|---:|---:|---:|---:|---:|
| V2 N15 bis N270 | 256 | 9.174 | 30 | 896 | 152 |
| Mischprofil | 256 | 6.392 | 7 | 734 | 152 |
| Lange Linie | 1 | 12.191 | 12.191 | 896 | 96 |

Alle erfüllen bereits mindestens sieben X je E. Keine Linie hat
nur einen X-Schritt. Im Mischprofil haben 16 Linien trotz
null E-Grundbuchungen einen positiven Vorhaltfaktor. Die
[Z-Grenze der V2-Referenz](wait_live.md) von −8 bis +38 gilt
weiterhin nur mit den dortigen Gitter- und Freigabeannahmen.

Für V2 vergleicht `--host` 68.608 Zeilen des Rechenmodells
mit der Hostprobe des Produktionsquantisierers. Es gelten
280 E-Schritte/mm, DigitFlow = 1, Advance 20 ms, Anfangsrest
null und jeweils ein fester ganzzahliger Fluss von 33 bis 300 %.
Bei F5880 bleibt die Geschwindigkeitsgrenze für 25 bis 100 %
Geschwindigkeitsfaktor bei 14.939.

* Mindestens sieben, fünf bzw. drei X je E gelten über die
  gesamte Folge bis 114, 171 bzw. 285 % Fluss. Der Faktor 152
  reicht bei 20 ms nur bis 100 %, der Faktor 189 bis 124 %.
  Bei 124 % unterschreiten 87 Linien die Siebenergrenze.
  Bei 125 % steigt der Faktor auf 191.
* Als reine Rechenproben erfüllen 200 % mit 10 ms und 285 %
  mit 7 ms zugleich Faktor 152 und mindestens drei X je E.
  Jeweils 255 Linien unterschreiten fünf X je E. Bei 286 %
  mit 6 ms scheitern drei Linien schon an der Dreiergrenze,
  die erste bei N65.

Das sind Geometrieproben. Sie belegen weder ein tatsächliches
stationäres Ende noch die Energiekopplung, die vollständige
Gerätekonfiguration oder die Ankunftszeiten einer Druckfahrt.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions und den
[gebundenen Eingaben](../solo_auto.md#wiederholen) ausführen.
Die [Abschlussprüfung](wait_closure.md) als `finish.json` und
die [letzte Buchung](wait_lastbook.md) mit `--graph` als
`lastbook.json` speichern. Beide JSON-Zeilen werden bytegenau
geprüft. Für `--host` wird ein C++-Compiler benötigt.

```sh
python3 -B -m unittest joint.wait_density_test
set -- "$W/source" "$W/lastbook.json" "$W/finish.json"
python3 -B joint/wait_density.py "$@"
python3 -B joint/wait_density.py "$@" --host
python3 -B joint/wait_density.py "$@" --host --extended "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

| Sortierte JSON-Zeile mit LF | SHA-256 |
|---|---|
| Grundlauf | `ed622400b33be0cd81190c4dc14dcc2e36b11f393b204bc639db6d80b0ce3e53` |
| Mit Hostprobe | `e18faef79ea5260b2c8c74d266833e7556ea85a6bd9e4fb0c239b83bd580d752` |
| Mit Hostprobe und Erweiterung | `7d04cd06645cdffdbdd36b4001dffb3e792fe9430965ca809d5eb584b63dacf5` |

`conditional=True`, `unconditionalPairReduction=0`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
