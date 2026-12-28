# Solo X44 · E-Restmenge und Rückgabe an den Vordergrund

**Im breiten Fall mit TX bis 84 bleiben [von 494 Paaren](solo_tx_fg_disarm.md) noch 481 offen.** Bei TX bis 74 sind es 441 statt 455. Der [Prüfer](solo_tx_fg_drain.py) koppelt die Rückgabe des gesperrten Aufrufs bei 0x2eeb0 an den anschließenden Zweig. Er übernimmt die bisherige Bedingung, dass der Vordergrund den Extrudervergleich bis zur ersten Empfangslücke nicht erneut freigibt.

## Zwei mögliche Aufrufe von startTimer

Bei 0x2eeb8 wird der zuvor angesetzte Vorlauf auf null gestellt. Eine geänderte Restmenge schreibt der Code an 0x2ee9c und 0x2eea0 nach 0x0a36 und 0x0a35. Der erste mögliche Sprung nach [startTimer](solo_tx_fg_start.md) bei 0x2eeaa übergibt diesen Wert in r24 und r25. Nach der Rückkehr laden 0x2eebc und 0x2eec0 dieselbe Menge in r28 und r29. Kein Zwischenzugriff ändert diese Bytes.

- **Restmenge null.** Der Aufruf liefert 1 zurück. Der erste Aufruf von startTimer kann nur mit der Menge null eintreten und kehrt über 0x2edb2 sofort zurück. Der zweite Aufruf bei 0x2eede entfällt.
- **Restmenge ungleich null.** Der Aufruf liefert 0 zurück. Bei 0x2eecc schreibt er 1 nach 0x0a43. Damit kann der zweite Aufruf von startTimer ab 0x2ede6 den Weg über 0x2ee0c zum frühen Ende nicht nehmen. Er müsste den Vergleich bei 0x2ee72 erneut freigeben. Innerhalb der untersuchten Klasse muss er daher früher zurückkehren. Falls bereits der erste Aufruf stattfindet, ist OCIE0A frei und bleibt frei. Die zweite Prüfung führt dann zwingend zum zweiten Aufruf. Beide sehen dieselben Eingaben bis 0x2ede6, einschließlich der unveränderten Restmenge. Damit gilt die frühe Rückkehr auch für den ersten Aufruf.

| Rückgabe ab 0x2eeb0 | Bisherige Takte | Mit gekoppelten Tests | Bei bereits gesetztem OCIE0A |
|---|---:|---:|---:|
| 1 | 192 | 78 | 71 |
| 0 | 192 | 148 | 75 |

Bei gesetztem OCIE0A entfallen beide Aufrufe von startTimer. Für die letzte Spalte muss das Bit bis zum Test gesetzt bleiben. Der Prüfer kontrolliert im verknüpften Bild aus #2995 die Befehle der drei gesperrten Funktionen sowie die Schreibziele und berechnet die [Kosten je Verzweigung](solo_tx_fg_start.md) erneut.

## Vier Aufrufer und der erste gesperrte Abschnitt

Die Aufrufe an 0x13af8, 0x282cc, 0x1d58e und 0x274b8 führen noch vor der nächsten Öffnung zum Test der Rückgabe. Der Prüfer rechnet den Preis jeweils am passenden Ausgang dieses Tests ein. Insbesondere kostet der weitere Weg nach 0x2747e nur die Zeit des erfolgreichen Abbaus. Mit einer verbleibenden Restmenge führt der Aufruf über 0x274c0 zur frühen Wiederfreigabe der Interrupts.

| Fortsetzung auf CLI | Bisher bis zur ersten Auswahl | Beide Rückgaben | COMPA bleibt bis zur ersten Öffnung freigegeben |
|---|---:|---:|---:|
| 0x13ace | 212 | 168 | 95 |
| 0x28262 | 209 | 164 | 91 |
| 0x2745c | 540 | 426 | 201 |

Die letzte Spalte gilt nur bei Rückkehr unmittelbar auf CLI ohne weitere Auswahl im alten Timer1. Ist OCIE0A schon frei oder schaltet der gesperrte Weg über 0x274e8 den Dienst vor der ersten Öffnung ab, greift die [Rechnung ohne vorgezogenen COMPA](solo_tx_fg_disarm.md). Sonst bleiben die bisherigen COMPA-Zeitpunkte zulässig und der Weg über 0x274e8 entfällt. Ab der nächsten Öffnung gelten wieder beide Rückgaben mit der jeweils allgemeinen Obergrenze. Frühere Auswahlen, insbesondere bei 0x13acc, 0x28260 oder im alten Timer1, behalten die allgemeine Rechnung. Die [bereits erledigten Pausenpaare](solo_tx_cmp_repeat.md) bleiben abgedeckt.

## Verbleibende Adresspaare

| Vordergrund | TX bis | Ohne weitere COMPA-Grenze | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 481 | 41 | 31 |
| Breit | 74 | 441 | 39 | 27 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 354 | 16 | 9 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 322 | 14 | 9 |

Die beiden Alternativen werden je Paar vereinigt und mit seiner vorherigen Restmaske geschnitten. In der ersten Zeile ohne weitere COMPA-Grenze bleiben 3.443.350 Kombinationen aus Paar und Phase. 74 der 481 Paare betreffen die Kraftmessung. In den 6.200 Phasen mit spätem COMPB und spätem Überlauf sind 330 Paare offen, davon 58 in der Kraftmessung. Die Klasse mit erneuter E-Freigabe bleibt getrennt. `releaseProof=False`.

Den Prüfer mit aktiven Assertions und denselben drei Eingaben wie den Vorgänger ausführen.

```sh
python3 -B solo_tx_fg_drain.py /pfad/zum/quellstand /pfad/zum/beobachter /pfad/zu/2995.zip
```
