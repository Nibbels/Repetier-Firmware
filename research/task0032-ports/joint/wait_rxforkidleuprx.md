# X44 · N254 und N255 bei 500 ms Pause

**Die ersten beiden Pakete mit X-Flanken nach der Pause
halten alle drei Lesefristen unter den geprüften Bedingungen
ein.** Arduino #2995, Zeitbasis C = 120.474.342. Der
[Prüfer](wait_rxforkidleuprx.py) verwendet getrennte
[Eintrittszustände](wait_rxforkfgspan.md) mit leerem RX
und die [Beschleunigungsschritte](wait_rxforkidleup.md).
Die dort genannten Bedingungen für Bewegung, Druckbetrieb,
Vordergrund, E- und Z-Ausgleich bleiben erforderlich.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Größtes gemessenes Einzelalter | Ende mit Nachlauf |
|---|---:|---:|---:|---:|---:|
| N254 | 1.086 | 1.299 | 1.438 | 250 | +31.691.512 |
| N255 | 1.219 | 1.358 | 1.442 | 555 | +31.751.175 |

## Zwei aufeinanderfolgende E-Buchungen

Für die Timer0-Fristen lässt die [gemeinsame Rechnung](wait_rxforktrain.py)
noch einen alten und einen neuen Timer1 zu. Mit der engen
Vordergrundzeile zuzüglich sechs Takten für beliebigen Anschnitt
ergeben sich die folgenden Antwortzeiten. A zählt bis Auswahl,
B und Überlauf bis zur Rückkehr.

| Paket | A | B | Überlauf |
|---|---:|---:|---:|
| N254 | 1.056 | 1.374 | 1.459 |
| N255 | 900 | 1.218 | 1.303 |

* N254 beginnt mit einem ausstehenden Abschaltdienst um
  +31.676.890. Einschließlich 145 Takten für den Dienst ist
  er um +31.678.091 beendet. X8171 ist erst bei +31.688.844
  fällig. Das Paar aus B34624 und Überlauf mit insgesamt
  575 Takten kann keine Lesung gemeinsam mit A verdrängen.
* Bei N255 ist A aus. X8175 bucht einen Vorhalt nach dem
  TCNT1-Anker, X8176 einen Grundschritt vor dem nächsten
  Anker. Bis zur ersten TCNT0-Probe nach dem Anker sind
  höchstens 966 − 572 = 394 eigene Takte nötig. Innerhalb
  von 1.900 Takten kommen höchstens ein B und ein Überlauf
  hinzu. Die [UART-Kontingente](wait_activequota.md) decken
  sechs RX und sechs TX ab. Der Gesamtaufwand von 1.809
  Takten bleibt unter dem Ansatz.
* Bis zum nächsten Flag bleiben deshalb mindestens
  8.649 − 4 − 1.809 = 6.836 Takte. Für alle Zählerphasen
  und alle drei möglichen OCR0A-Abstände enden Puls und
  Abschaltung bei 900 Takten Auswahlverzug innerhalb
  von [4.693 Takten](wait_rxforkmovetime.md) nach der Probe.
  Es bleiben 2.143 Takte bis zum nächsten Flag. Mit der
  nächsten TCNT0-Probe frühestens nach 527 Takten und vier
  weiteren Takten Abzug beträgt der Abstand ab Auswahl des
  alten Abschaltdienstes wenigstens 2.143 + 145 + 527 − 4 =
  **2.811 Takte**. Die geforderten 2.470 gelten also auch
  über die beiden Buchungen hinweg.

## Warum pro Lesefolge ein Timer1 genügt

Der Nachweis gilt bis zu einem ersten möglichen Fristverstoß
oder dem jeweiligen Fensterende. Ab Timer1-Auswahl wird ein
Horizont von 6.700 Takten angesetzt. Die Kontingente umfassen
14 RX, 14 TX, drei B und zwei Überläufe. Bei N255 kommt die
volle E-Folge mit 231 + 145 Takten hinzu. Kein früheres A
reicht in den Aufruf hinein.

| Paket | Anlauf | Bis RETI ab Auswahl | Mindestperioden | Erster ausgeschlossener Timer1 |
|---|---:|---:|---|---:|
| N254 | 677 | 5.982 | 13.252 | X8172 bei +31.702.096 |
| N255 | 521 | 6.024 | 9.217 und 8.802 | X8177 bei +31.752.682 |

Beide Laufzeiten unterschreiten den angesetzten Horizont.
Selbst mit Anlauf und weiteren 1.919 − 33 Takten bis zur
letzten möglichen RX-Auswahl ist jeweils das nächste Flag
noch nicht erreicht. Die [TOP-Prüfung](wait_rxcruisetimer.md)
liefert die Mindestperioden. Für die 126 Rangrechnungen
genügt daher ein laufender oder neu beginnender Timer1.
Bei N255 darf jede betroffene Lesefolge die vollen 231 Takte
eines Pulses benötigen. Die engste erste Lesung hat 60 Takte
Reserve. Mehrere Pakete bilden hier getrennte Folgen. Ein
Nachweis aller Abläufe in den dazwischenliegenden Lücken
ist damit nicht verbunden.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidleuprx_test
python3 -B -m joint.wait_rxforkidleuprx observe4 idle30-arm.out idle30-up.out fg30-forkfgspan.out cal28-forkgrid.out
```

SHA-256 von `WAIT_RXFORKIDLEUPRX` samt LF
`1bd1ffd62718e85a6e24f8f4df5d053ec6ef42e0a24e47a2af484d4088b89197`.
