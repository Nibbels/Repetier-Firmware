# X44 · Timer1 bei Rückgabe eines Queue-Eintrags und Widerruf beider Heizkanäle

Der [Nachlauf](timer_retire.py) schließt `0x2ca4e × 0xf08c` und
`0x2ca4e × 0x2b4f8` für je 10.196 Timerphasen. Betroffen ist nur die
breite Prüfung bei TX bis 84 ohne zusätzliche Frist vor COMPA. In den
anderen elf Modellen waren beide Paare bereits abgedeckt.

| Breites Modell | Paare vorher | Danach | Paar-Phasen-Kombinationen vorher | Danach |
|---|---:|---:|---:|---:|
| Regulär | 317 | 315 | 2.446.458 | 2.426.066 |
| Mit gesondert nachgewiesener Z-Schwelle ≥ 15 | 313 | 311 | 2.415.302 | 2.394.910 |

Die beiden Zeilen überschneiden sich. Die Rechnung betrifft die erste
RX-Lücke im Arduino-Build #2995 unter den bisherigen Voraussetzungen.
Sie bestätigt weder den tatsächlichen Betriebszustand noch die
späteren Empfangsfolgen. `releaseProof=False`.

## Welche Aufrufe von `retireFront` bleiben?

Der Prüfer wiederholt die [beiden Bewegungsprüfungen](../solo_tx_null.md)
bei `0x31490` und `0x2d218` im vollständigen Bewegungsgraphen. Der erste
Test hat eine Bewegung bestätigt. Bis zum zweiten Test ändern sich
weder die relevanten Daten noch der übergebene Zeiger. Die Rückkehr
nach `0x2d23a` würde ein anderes Ergebnis verlangen. Der Weg über
`0x2d194` erreicht vor RETI mindestens sieben weitere Öffnungen und
behält seine bereits geprüfte Zeitgrenze.

Der verbleibende Aufruf kehrt nach `0x2d0ae` zurück und liefert 1.000.
Alle Alternativen der Queue-Prüfung bei `0x2ca28` bleiben erhalten.
Der CALL bei `0x2ca4e` kostet fünf Takte und bietet vor der CLI noch
eine Auswahl. Einschließlich CALL ergeben sich die folgenden Zeiten.

| Flag bei `0xe916` | Flag bei `0xe920` | Eigene Takte bis einschließlich RETI | Nächster Timer1 bis zur ersten Öffnung mit bisherigem Eintrittsansatz |
|---|---|---:|---:|
| frei | frei | 268 | höchstens 204 |
| gesetzt | frei | 270 | vorsorglich 204 |
| frei | gesetzt | 280 | höchstens 202 |
| gesetzt | gesetzt | 282 | höchstens 162 |

## Wann acht Takte entfallen

Die Verfeinerung betrifft nur den nächsten Timer1 mit positiver
Restzeit, wenn zwischen altem RETI und neuem Timer1 kein anderer Dienst
gewählt wurde. In beiden Vordergrundabschnitten liegt CLI am Anfang.
Die [Zeit bis zur ersten Öffnung](../solo_auto_revoke.md) beträgt
höchstens 447 beziehungsweise 451 Takte.

Bei gesetztem ersten Flag schreibt `0xe91c` eine Eins nach `0x020c`.
Die Prüfung verfolgt beide Vordergrundwege mit ihren Unteraufrufen
bis zur ersten Öffnung. Sie erhalten diese Markierung. Der nächste
Timer1 überspringt damit die längere Aktualisierung der Z-Uhr.

Bei erst im zweiten Test gesetztem Flag hat der Vergleich gerade
stattgefunden. Der neue TOP ist mindestens 1.000. Selbst wenn man
nochmals die gesamte alte Rückkehr, den längeren Vordergrund und die
erste Öffnung im neuen Timer1 sowie vier Takte Unsicherheit zählt,
ergeben sich nur 4 + 282 + 451 + 204 = 941 Takte. Das Flag eines
weiteren Vergleichs kann bei `0xe796` noch nicht sichtbar sein.
Damit entfallen zwei Takte.

Für den gemeinsamen Anteil gilt damit
`max(270 + 204, 280 + 202, 282 + 162) = 482`.
Zuvor waren es 286 + 204 = 490. Die bisherige
[Korrektur des Vektoreintritts](timer.md) bleibt einmalig enthalten.
Die erste Lesung kostet im längeren der beiden Fälle höchstens
84 + 231 + 451 + 482 − 2 + 33 = **1.279 Takte**. Beide ursprünglichen
Auswahlfristen vor der Gutschrift bleiben unverändert.

## Wiederholung

Der Nachlauf liest den unveränderten RX-Zwischenstand und prüft das
Ergebnis des gemeinsamen Laufs mit [recheck.verify](recheck.py).
Er rekonstruiert aus den ursprünglichen 457 Takten beide Grenzen des
Vordergrunds. Die alten Masken müssen jeweils die vollständige Menge
der 10.196 Phasen ergeben. Auch die gespeicherten Eckpunkte beider
Paare müssen übereinstimmen. Erst dann prüft er die kürzeren Zeiten
mit der Präfixsuche und allen 210 Reihenfolgen. Die [Tests](timer_retire_test.py)
verändern eine Phase, eine Frist und die längere Lesezeit um einen Takt.

In der [Prüfumgebung](../solo_auto.md) mit dem gemeinsamen JSON-Bericht
als letztem Argument ausführen.

```sh
python3 -B joint/timer_retire.py "$W/source" "$W/observer" "$W/2995.zip" "$W/cache" "$W/joint.json"
python3 -B -m unittest joint.timer_retire_test
```
