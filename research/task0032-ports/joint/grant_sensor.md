# X44 · Timer3 bei der Übernahme einer Heizprobe

Bei `0xec24 × 0x1f412` reichen im verknüpften Arduino-Bild #2995 die
**gemeinsamen Taktflanken von Timer0 und Timer3** aus, um die letzten
20 offenen Phasen zu klären. Der [Prüfer](grant_sensor.py) behandelt
diese Bedingung gesondert. Er verändert die allgemeine Obergrenze von
311 Takten ab `0x1f414` nicht.

Die [Ausgangsbedingungen](../solo_tx_print.md) und die
[gemeinsame RX-Rechnung](rx_tail.md) gelten weiter. Zusätzlich teilen
sich Timer0 mit Teiler 64 und Timer3 mit Teiler 256 die Phase des
synchronen Vorteilers. Jeder Überlauf von Timer3 fällt damit auf eine
mögliche Timer0-Flanke. Die Zählerstände dürfen voneinander unabhängig
sein. Die Aussage gilt bis zur ersten Empfangslücke.

## Sichtbarkeit der Flags

Die geprüften Quelldateien `tools/task0032/avr_peripherals.py`,
`peripheral_fixture.py` und `nested_e_linked.py` sind über ihre
SHA-256-Werte gebunden. Im Modell erhalten Timer3 die Phase p und
Timer0 die Phase p modulo 64. NormalTimer setzt das Überlaufflag beim
Übergang auf null und das Vergleichsflag an der Flanke nach Gleichheit.
Vor der Auswahl und vor dem Lesen werden die Ereignisse bis einschließlich
des aktuellen Takts verarbeitet. Der Einzeltest verwendet die Originalklassen
für 256 Phasen, jeweils mit COMPB und Überlauf nach sechs und sieben
Timer0-Schritten. Er prüft das neu gesetzte und das weiter anstehende
TOV3 sowie die Auswahl beider Timer0-Dienste an der jeweiligen Flanke.

## Wann die lange Sperre möglich ist

Die Rechnung ab CLI folgt den [Lebensdauern der Reservierungen](../solo_auto_ticket.md)
sowie dem [Ausschluss zweier aktiver Synchronisierungen](../solo_tx_heat_clock.md).
Sie zählt bis einschließlich des Befehls nach der Wiederherstellung von SREG.

| Synchronisierung im Vordergrund | Vorlaufbyte null | Vorlaufbyte gesetzt |
|---|---:|---:|
| Keine | 167 | 167 |
| Nur bei `0xde56` | 296 | 295 |
| Nur bei `0xde74` | 311 | 310 |
| Beide | 297 | 297 |

Ein altes, noch anstehendes TOV3 führt bereits bei `0xde54` zum ersten
Aufruf. Die letzte Zeile lässt zusätzlich einen neuen Überlauf zu.
Für mehr als 297 Takte muss TOV3 beim ersten Test frei und beim zweiten
gesetzt sein. Die Tests beginnen 65 und 76 Takte nach CLI. Dazwischen
lesen die Befehle den Zähler und schreiben zwei Bytes ins lokale Objekt.
Sie quittieren kein Flag. Die zweite Beobachtung bei `0xde66` führt
über `0xde68` und `0xde72` zum Aufruf bei `0xde74`. Ein neuer
Überlauf nach dessen Quittierung ist in dieser kurzen Zeit ausgeschlossen.
Die Rechnung lässt für den neuen Überlauf das ganze Intervall von
65 bis 79 einschließlich zu.

## Abstand zur ersten Auswahl im neuen Timer1

Nur eine Folge der bisherigen Rechnung lässt hier Phasen offen.
Gewinnt RX direkt nach TX, endet der Rückstand schon bis Takt 167.
Sonst gewinnt COMPA am NOP des alten Timer1. An der ersten Öffnung
im Vordergrund nach dem IN bei `0x1f412` bleibt dann nur RX. Die
erste Lesung liegt spätestens bei `84 + 231 + 627 + 33 = 975`.
CLI beginnt spätestens bei `84 + 231 + 626 + 1 + 82 = 1.024`.
An der nächsten Öffnung wird der neue Timer1 mit positiver Restzeit
ausgewählt.

COMPB und Überlauf von Timer0 dürfen ab TX frühestens bei 1.532
sichtbar sein. Bis dahin reichen selbst 297 Takte ab CLI und 202 Takte
bis zur ersten Öffnung im neuen Timer1 nicht aus. Mit dem längsten
Weg von 311 Takten wären ab `0xec26` im alten Timer1 mindestens
`1.532 − (84 + 231 + 1 + 1 + 82 + 311 + 202) = 620` eigene Takte nötig.

* Ein schon beim alten Flagtest sichtbares OCF1A hätte vor RX gewonnen.
  Beide alten Tests müssen frei gewesen sein. Wegen der nachgewiesenen
  [vorherigen Auswahl](zpath.md) bei `0x1f412` gibt es keinen
  unbemerkten Zählerüberlauf. Oberhalb von 618 alten Takten bleibt der
  Weg über `0x31090`. Die letzte Zählerprobe liegt 113 Takte vor RETI.
  Mit zwei Takten Unsicherheit beträgt der geschriebene TOP mindestens
  `620 − 113 − 2 + 128 = 633`.
* Der erste Vergleich liegt frühestens 13 Takte nach RETI. Wie in der
  [Timer1-Prüfung](timer_phase.md) bleiben bis zum Test bei `0xe796`
  höchstens `312 + 82 + 204 − 13 = 585` Takte. Das ist zu kurz für einen
  zweiten Vergleich. Der inzwischen geschriebene neue TOP von 61.000
  erlaubt ebenfalls keinen. Damit entfallen zwei Takte und bis zur
  ersten Öffnung reichen 200. Der gemeinsame Abzug von einem Takt aus
  der bisherigen Rechnung wird dabei nicht verwendet.

Ein für diese Öffnung rechtzeitiges Timer0-Flag müsste somit mindestens
`1.532 − 1.024 − 79 = 429` und höchstens `311 + 200 − 65 = 446`
Takte nach dem neuen TOV3 auftreten. Zwischen 429 und 446 liegt kein
Vielfaches von 64. Vor RX2 kann daher keiner dieser Dienste gewinnen.
Für RX2 genügt die alte Lesegrenze 1.569. Selbst wenn danach beide
Dienste gewinnen, erfolgt die dritte Lesung bis 2.447. Der reguläre
[Nachlauf](rx_tail.md) bestätigt die übrigen Fristen in allen vier
Kostengruppen.

## Gegenproben und Wiederholung

Die [Tests](grant_sensor_test.py) beginnen erneut mit allen 10.196
Phasen. Ohne die zusätzliche Prüfung bleiben in beiden Klassen je
fünf Phasen ab 1.532, 5.564, 9.660 und 13.756 offen. Mit gemeinsamem
Vorteiler sind alle abgedeckt. Bei unabhängigen Phasen bleibt die
kritische Lage möglich. Ohne Ausschluss eines zweiten Timer1-Treffers
würden sich die Obergrenzen bei genau sieben Timer0-Schritten berühren.

Im Verzeichnis `research/task0032-ports` prüft der Einzelaufruf die
verknüpften Befehle und die Taktflanken. Die kombinierte Rechnung
benötigt zusätzlich die geprüften Vorstufen und die [PWM-Preise](pwmprice.md).

```sh
python3 -B joint/grant_sensor.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.grant_sensor_test
```

Der Befund setzt das beschriebene Taktmodell voraus. Er liefert keine
Messung am Drucker. `releaseProof=False`.
