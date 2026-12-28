# RF2000 Solo · Gemischte Blöcke von der Schnittstelle bis zum E-Motor

**In allen 16 Fahrten gibt der E-Dienst den 564. Grundschritt bereits vor dem gesperrten Zugriff der Vorhaltberechnung aus.** Bei F5880 geschieht das 374 Takte nach der Buchung. Die X-Flanke folgt nach 512 Takten. Bei fünf anderen Vorschüben erscheint die X-Flanke zuerst. Die Reihenfolge von X und E allein verrät deshalb nicht, welchen Saldo die Vorhaltrechnung sieht.

Die [V2-Folge](solo_block_serial.py) setzt die [256 absoluten Ziele](solo_block_geometry.md) mit fünf offenen Paketen als Obergrenze um. Die vier zusätzlichen Wartezeiten vor G1 34, 98, 162 und 226 betragen je 150 ms. Die ersten 16 Abstände betragen mindestens 4 ms, die folgenden bis zur letzten Bewegung mindestens 2,5 ms. Hinzu kommen bei Bedarf die Wartezeit auf die Bestätigung des fünf Nummern früheren Pakets und die Übertragungsdauer. Die Zeit entscheidet am Sender. Die Aufnahme in die Bewegungsplanung hängt vom simulierten AVR ab.

| F | Schrittrate bei X 4.899 | X nach Buchung | E nach Buchung | Gesperrter Zugriff | Vorhalt vorher und nachher | Höchste Belegung vor Planung | Rückpulse insgesamt |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 5880 | 4.752 | 512 | 374 | 792 | 11 | 31 | 12 |
| 6000 | 4.755 | 199 | 320 | 710 | 11 | 31 | 12 |
| 6060 | 4.752 | 199 | 316 | 710 | 11 | 31 | 12 |
| 6120 | 4.770 | 199 | 494 | 710 | 11 | 30 | 13 |
| 6180 | 4.800 | 199 | 322 | 710 | 11 | 30 | 13 |
| 6660 | 4.784 | 199 | 494 | 710 | 11 | 30 | 11 |
| 7200 | 4.696 | 430 | 301 | 710 | 10 | 29 | 10 |
| 7260 | 4.817 | 430 | 301 | 710 | 11 | 29 | 10 |

Alle drei Zeitspalten sind Takte ab der 564. Grundbuchung. Die Rate ist der Eingang der Vorhaltfunktion in Schritten/s. Der Faktor beträgt 152. Bei F7200 ist der alte Vorhalt zehn, der Saldo beim Zugriff aber bereits null. Keine Fahrt erreicht die [isolierte Rundungsgrenze](solo_block_linked.md) mit dem dort vorausgesetzten offenen Schritt. Zwischen den X-Schritten 4.876 und 4.937 erscheint kein Rückpuls.

Die acht vollständigen Aufzeichnungen der Referenz #2995 stimmen jeweils bytegenau mit denen der [Variante mit halbiertem Zuschlag](solo_deep_supply.md) überein. Die dafür nötige Belegung von 32 Plätzen vor der Planung wird nie erreicht. Die vier Gegenbeispiele des Hostmodells bleiben bestehen. Diese Sendefolge kann die Wirkung der Variante nicht beurteilen.

## Ausführung und Zeitfenster

Der [Prüfer](solo_block_serial_check.py) gleicht 5.737 Bytes je Fahrt einschließlich Vorbereitung, alle 259 nummerierten Bestätigungen, 6.392 steigende X-Flanken, 734 Netto-E-Schritte und die Position nach M400 ab. Die Bestätigung für N273 kann vor der Ausführung von M114 ausgegeben werden. Beide beobachteten Reihenfolgen enden mit derselben Positionsmeldung und der Bestätigung des abgeschalteten Extruderziels. Die letzte Bewegung ist stets vor Ausführung von M114 beendet. Die Queue bleibt bis zum regulären Ende belegt. Es gibt keinen inneren Übergang über Rate null. Mit sieben Änderungen je Aufzeichnung prüft der Test die Erkennung verfälschter Bytes, Paketzeiten, Bestätigungen, Faktoren, Vorhalte und Flanken.

Bei F6060 und F6120 erreicht der offene E-Saldo kurz +3, bei den anderen Vorschüben höchstens +2. Die Untergrenze ist jeweils −2. Die längste später erfüllte E-Anforderung dauert je nach Fahrt 64.560 bis 198.792 Takte. Darin ist das Warten auf eine weitere Anforderung bei Gegenrichtung enthalten.

Beide [Rechnungen über alle Fensteranfänge](solo_joint_cpu.md) ergeben für die Hauptschleife in 640 und 4.096 Takten ein Minimum von null, in 16.384 und 160.000 Takten von 236 und 5.183. Der längste zusammenhängende Abschnitt in Interrupts umfasst 5.681 Takte. Maximal vergehen 948 Takte vom Byteabschluss bis zum Lesen, 950 vom Timer0-Überlauf bis zur Bestätigung und 668 vom COMPB-Termin bis zur PWM-Aktualisierung. Das sind Beobachtungen in diesen Fahrten.

## Wiederholung

Die [lokalen Programme und den Buchungsbericht](solo_deep_supply.md#wiederholung) verwenden. `CURRENT` enthält die Quellen von `1b16d032`. `R` bezeichnet das Verzeichnis mit diesen Skripten. Beide Ausgabeordner müssen neu sein. Die langen Aufzeichnungen bleiben lokal. Python benötigt NumPy und aktive Assertions.

```sh
set -eu
export PYTHONPATH="$R:$CURRENT/research/task0044-lookahead:${PYTHONPATH:-}"
for mode in reference half
do
    pypy3 -B "$R/solo_block_serial.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/$mode" "$g/$mode-block"
done
python3 -B "$R/solo_block_serial_check.py" "$OBJDUMP" "$g/reference" "$g/half" "$g/reference-block" "$g/half-block" "$out/booking.json"
```
