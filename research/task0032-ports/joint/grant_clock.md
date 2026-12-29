# X44 · Dauer der Heizfreigabe nach der Reservierungsprüfung

Für die fortgesetzte Fahrt auf Arduino #2995 gilt ab `0xe438` bis zur
ersten sicheren Interruptauswahl eine Obergrenze von **516 Takten**.
Die [bisherige Rechnung](../solo_tx_heater.md) setzte 520 an.
Für die breite Klasse bleiben die [537 Takte](../solo_auto_ticket.md)
erhalten.

| Angeforderte Hotend-Leistung | Kein Überlaufdienst | Dienst bei `0xde56` | Dienst bei `0xde74` |
|---|---:|---:|---:|
| Null | 380 | 495 | 510 |
| Positiv mit gültigem Vergleich | 392 | 501 | 516 |

Der [Prüfer](grant_clock.py) verfolgt den Aufrufstapel ab der
Interruptsperre. Er endet nach Wiederherstellung von SREG und dem
Sprung bei `0xe456`. Für die ersten sieben Öffnungen ab `0xe438`
ergeben sich 516, 518, 520, 522, 524, 526 und 528 Takte. Ab dem
vorherigen IN bei `0xe436` sind es 1, 517, 519, 521, 523, 525 und 527.

## Warum vier Takte entfallen

Für die fortgesetzte Fahrt gelten die bisherigen Bedingungen zur
Heizfreigabe, dem positiven Vergleich des Hotends und zum regulären
ADC-Vorlauf. Die [Prüfung der Proben](pwmprice.md) belegt die
Lebensdauern der Reservierungen. Während der gesperrten Momentaufnahme
kann der dritte Kanal keine und höchstens einer der ersten beiden Kanäle
eine Reservierung haben. Der Prüfer lässt für jeden der beiden Fälle
die Leistung des Betts, das Bit für die vorige Periode und das Ergebnis
des späteren Freigabeversuchs offen.

Damit muss der Test auf Bit 3 bei `0xd226` sowie mindestens einer der
beiden Tests bei `0xd206` und `0xd216` zum kurzen Zweig führen,
sofern sie erreicht werden. Für jeden der beiden freien Kanäle entfallen
im Maximum zwei Takte. Die [Kanalaufteilung](../solo_tx_grants.md)
ergab dieselbe Zahl mit einer gesonderten Annahme zur Reservierung.
Hier wird allein die überprüfte Zahl der belegten Plätze verwendet.
Der freie Heizkanal muss vorab nicht bekannt sein.

Zur Gegenprobe stellt der Prüfer beide Reservierungen wieder frei
zur Wahl. Dann ergibt sich erneut 520. Lässt er die zusätzlichen
Bedingungen für den Hotend-Vergleich weg, kann die Rechnung trotz
der geprüften Reservierungen 537 ergeben. Die spätere Prüfung bei
`0xd17a` kann zum zweiten Kanal verzweigen, auch wenn der erste
Vergleich zuvor gültig war. Das ist eine Grenze des Modells.

## Wiederholung

Nach dem [PWM-Prüflauf](pwmprice.md) führt der Einzelaufruf zusätzlich
die ältere Rechnung mit 107.545 Knoten des Vordergrunds aus. Beide
Verfahren müssen für alle drei Fälle der Tabelle übereinstimmen.
Der gemeinsame Lauf verwendet den Aufrufstapel auf seinem bereits
gelesenen Programmgraphen.

```sh
python3 -B joint/grant_clock.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.grant_clock_test
```

Die [Tests](grant_clock_test.py) prüfen auch den Erhalt bereits kürzerer
Zeitgrenzen. Die Aussage endet mit der ersten Empfangslücke.
`releaseProof=False`.
