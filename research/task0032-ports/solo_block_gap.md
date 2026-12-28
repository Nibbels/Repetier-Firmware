# RF2000 Solo · Grundschritt, Halt und leere Warteschlange

**Bei 285 ms Zusatzpause verbindet die Referenz die beiden Bewegungen. Bei 290 ms hält sie trotz zweier belegter Plätze. Bei 320 ms ist die Queue leer.** Diese Werte gehören zu einzelnen gemessenen Sendestarts vor N176, entsprechend G1 162. Aus dem Raster folgen keine allgemeinen Schwellen.

Die [Zeitsteuerung](solo_block_gap.py) übernimmt die [Blockfahrt bei F5880](solo_block_serial.md) mit 150 ms zusätzlicher Pause vor G1 34, 98 und 226. Nur die Pause vor G1 162 ändert sich. Der Abstand von Start zu Start beträgt zusätzlich zur Pause 2,5 ms. Die Referenz #2995 und die Variante mit halbiertem Zuschlag liefern für jede der 22 Teilfahrten und für die lange Kontrolle bei 400 ms identische Aufzeichnungen.

## Was aus der 564. Grundbuchung wird

| Pause in ms | Rate bei X 4.899 | Vorhalt | E-Ereignis in Takten | Belegte Plätze vor N176 | X-Abstand 4.937 → 4.938 in Takten |
|---:|---:|---:|---:|---:|---:|
| 150 | 4.752 | 11 → 11 | +374 | 18 | 4.175 |
| 250 | 4.363 | 11 → 11 | +318 | 7 | 13.127 |
| 260 | 4.321 | 11 → 11 | +494 | 6 | 14.744 |
| 265 | 4.283 | 11 → 10 | +316 | 5 | 16.970 |
| 270 | 4.283 | 11 → 10 | +494 | 5 | 16.896 |
| 275 | 4.250 | 10 → 10 | −3.963 | 4 | 19.918 |
| 285 | 4.167 | 10 → 10 | −8.552 | 3 | 24.927 |
| 290 | 4.167 | 10 → 10 | −8.701 | 2 | 64.459 |
| 315 | 4.167 | 10 → 10 | −8.423 | 1 | 94.379 |
| 320 | 4.167 | 10 → 10 | −8.423 | 0 | 275.744 |
| 330 | 4.167 | 10 → 10 | −8.423 | 0 | 695.389 |
| 350 | 4.167 | 10 → 10 | −8.423 | 0 | 1.022.154 |

Positive Zeiten kennzeichnen einen E-Puls nach der Grundbuchung. Negative Zeiten kennzeichnen den vorangegangenen Wechsel des Saldos auf −1. Bei 265 ms entsteht zuerst ein Puls, dann sinkt der Vorhalt von elf auf zehn. Bei 275 ms gleicht die Grundbuchung die seit 3.963 Takten offene Gegenforderung aus. Ein eigener Puls entfällt. Bei allen 22 Zeitpunkten je Bild ist der Saldo am gesperrten Zugriff null. Der offene Schritt bei Vorhalt zehn aus der [lokalen Gegenprobe](solo_block_linked.md) liegt hier nie vor.

## Übergang nach G1 161

Im untersuchten Ausschnitt bis X 4.938 liegt ab der Probe mit 290 ms an X 4.937 zweimal Rate null vor. Bei den Proben von 290 bis 315 ms bleiben trotzdem ein oder zwei Plätze belegt. Bei 320, 330 und 350 ms sinkt die Belegung vorübergehend auf null. Bei 330 und 350 ms rechnet der Planer vier Anlaufplätze ein. Die vier anschließenden Einträge von null auf vier belegen den Unterschied zwischen Planung und tatsächlicher Queue.

Der [Prüfer](solo_block_gap_check.py) gleicht die Teilfahrt bei 150 ms mit der vollständigen Fahrt ab und verfolgt die nächsten fünf Pakete nur bis zum Schnitt. Bei 315 ms sind bis dahin 88 der 110 Bytes gelesen. Das letzte Paket beginnt erst später. Pro Teilfahrt werden acht Verfälschungen verworfen, insgesamt 352.

Bei 400 ms reichen beide Kontrollen bis zum Abschalten des Extruderziels. Der längste Abstand beträgt 1.817.752 Takte. Je Auftrag gibt es einen vorzeitigen Leerlauf, einen Halt vor N176 und 19 E-Rückpulse. Alle 5.737 Bytes, 6.392 X-Schritte und 734 Netto-E-Schritte stimmen. Die Kontrollen belegen weder ein universelles Zeitbudget noch die Eignung eines anderen Programmstands.

## Wiederholung

Die [beiden vollständigen Blockserien](solo_block_serial.md#wiederholung) einschließlich der dort genannten Umgebung bereitstellen. Die Ausgabeordner müssen neu sein.

```sh
set -eu
for mode in reference half
do
    pypy3 -B "$R/solo_block_gap.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/$mode" "$g/$mode-gap"
done
python3 -B "$R/solo_block_gap_check.py" "$OBJDUMP" "$g/reference" "$g/half" "$g/reference-block" "$g/half-block" "$g/reference-gap" "$g/half-gap" "$out/booking.json"
```
