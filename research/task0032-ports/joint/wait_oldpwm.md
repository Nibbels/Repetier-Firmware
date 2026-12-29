# X44 · Der alte COMPB vor dem Sendezeitfenster

**Bei der Prüfung der Bettfreigabe endet der Dienst zum Flag
−17.664 spätestens bei −15.306.** Bis zum Schnitt bei −15.174
bleiben 132 Takte. Für die [Sendeabstände](wait_stall.md) entfällt
damit dieser COMPB samt seiner Auswahl. Bei fünf COMPA und den drei
Timer1 mit 1.716, 1.570 und 1.405 eigenen Takten unterschreitet die
Obergrenze bis zum Beginn von LF16 die verfügbaren 11.974 Takte
ebenfalls um 132. Diese beiden Abstände sind getrennte Ergebnisse.

## Regler und Zeitfenster

Die [Bedingungen für den Paketbeginn](wait_supply.md), die Wahl
von Vergleich 16 und die nötigen Zeichen nach −3.200 bleiben
vorausgesetzt. Auf dem gesamten Weg ab −17.664, einschließlich
angeschnittener Aufrufe, gelten die nachstehenden Einschränkungen
an die Dienste. Ihre Zahl im späteren Fenster bleibt eine eigene
Bedingung der Sendezeitrechnung.

Beginnt der Zweikanalregler erst ab −17.664, kann er bis −15.174
höchstens 2.490 eigene Takte durchlaufen. Wir verwerfen diese
Takte und vorsichtshalber 2.491 mögliche Auswahlstellen inklusive
Rand. **Erst danach** verwenden wir die sieben Intervalle für
ACK16. Vor Abschluss von LF15 darf weitere ältere Ausgabe laufen.

Beim kürzesten Bettverlauf kosten die nötigen 11.912 eigenen Takte
abzüglich 2.490 noch 9.422. Von den mindestens 4.056 unbedeckten
Stellen bleiben mindestens 1.565. Jede kostet mindestens 66 Takte.
Denn dieselben sieben Intervalle, die den Rest verdecken, könnten
auch auf der ganzen Folge verwendet werden. Durch Weglassen des
Anfangs sinkt die Mindestzahl freier Stellen höchstens um dessen
Stellenzahl. Gegenüber 11.974 verfügbaren Takten sind daher
mindestens **112.712** nötig. Die beiden anderen Verläufe brauchen
noch mehr. Für den verbleibenden Fall läuft der Regler beim Flag
schon. Seine Befehlsfolge und Auswahlstellen müssen erhalten bleiben.

## Vom Flag bis RETI

Im [warmen Betrieb](wait_counts.md) sind beide B zu −21.760 und
−17.664 mit je 423 Takten angesetzt. Es gelten insbesondere die
dortigen Heiz-, ADC-, Tasten- und Betriebsbedingungen. Die alte
OCR0B-Fortschaltung ist vor 4.032 Takten erfolgt. Beim Zielflag
kann der vorige B daher höchstens noch laufen. Nur Timer1 lässt
andere Dienste ein und sperrt sich selbst. Zulässig sind die
Vektoren 17, 21, 22, 23, 25 und 26. Während B durchgehend ansteht,
dürfen nur Timer1 und A neu vor ihm gewinnen.

Bis zur spätesten zulässigen Auswahl von B bleiben 2.490 − 423 =
2.067 Takte. In diesem Abschnitt genügt ein autonomes A, selbst
mit angeschnittenem Dienst. 2.067 + 231 liegt unter dem Abstand
2.470 bei I = 36. Kein kurzer Rest, keine erneute Freigabe außer
der einen in den [16 produktiven Folgen](wait_overlap_rx.md).
Für sie kommt ein weiteres A hinzu.

| Angeschnittener Timer1 | A | Eigene Takte im alten Timer1 | Regler | Auswahl B bis | Ende B bis |
|---|---:|---:|---:|---:|---:|
| Leerlauf oder reguläres Z-Warten | 1 | 684 | 387 | 1.935 | 2.358 |
| Reiner Zwischenaufruf | 1 | 672 | 387 | 1.923 | 2.346 |
| Produktiver 1:1-Aufruf | 2 | 340 | 389 | 1.824 | 2.247 |

* Zusätzlich zählen immer 423 für einen alten B oder einen anderen
  angeschnittenen Dienst, sechs für einen begonnenen Befehl und
  204 für einen frischen Timer1. Ein frischer Eintritt erreicht
  drei aufeinanderfolgende Stellen ab `0xe7a4`. Dort ist keine
  neue Freigabe möglich. B muss spätestens dort gewinnen.
* Wie bei der [allgemeinen Rechnung](../solo_timer_carry.md)
  genügt im alten Timer1 ein offener Befehl für den Anschnitt bzw.
  die Fortsetzung und je einer pro A. Im Regler kommt höchstens
  die Rückkehr aus dem alten Timer1 hinzu. Die Tabelle zählt den
  Regler und den frischen Eintritt sogar bei einem alten Timer1,
  in dem B schon zum Zug kommen muss.
* Der [Prüfer](wait_oldpwm.py) verwendet dieselben
  [Timer1-Filter](wait_outlay.md) abzüglich des Terminalausgangs bei
  `0xe610`. Der Leerlaufgraph enthält sowohl `0xecd6 → 0xecda`
  als auch den Zugriff auf die leere Queue. Bei aufgeteiltem
  Sollwert bleibt der Zweig über `0xe7c8` separat. Die längsten
  Teilwege für null bis drei offene Befehle reichen bis zur nächsten
  Auswahl oder einschließlich RETI. Der Zwischenaufruf erreicht mit
  drei offenen Befehlen schon 1.179 Takte. Eine zusätzliche Freigabe
  auf diesem Weg würde deshalb eine neue Rechnung verlangen.

Die Zeitgrenze für den alten COMPB reicht bis zum Schnitt.
Der [warme Timer0-Nachweis](../solo_timer_chunks.md) wird auf #2995
wiederholt. Bei den anderen drei Bildern bleibt das eingehaltene
Raster Voraussetzung. Die Prüfung umfasst keine Druckvorgeschichte.

## Wiederholen

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen), NumPy,
NetworkX 3.4.2 und aktiven Assertions ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_oldpwm_test joint.wait_stall_test joint.wait_counts_test
python3 -B joint/wait_oldpwm.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die vier Bilder stimmen an 8.679 Graphadressen und 7.504
geprüften Adressen der übrigen Läufe einschließlich 809 aus
dem PWM-Graphen überein. SHA-256 der sortierten JSON-Zeile mit LF
`6c201db8fae7785e9eefc43f57d9691d9191df67cd98cfc9e27cdd78223391c7`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
