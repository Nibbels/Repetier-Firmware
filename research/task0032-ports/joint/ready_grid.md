# X44 · Welche Timerphase beim ersten wartenden TX noch eine Frist braucht

**Bei fortgesetzter Fahrt mit TX bis 84 und einem Flagalter bis 1.024
Takte genügen auf allen 10.196 gemeinsamen Phasen 1.185 Takte bis
zur nächsten COMPA-Auswahl.** Auf 2.505 Phasen ist keine zusätzliche
Frist nötig. Bei 560 weiteren reichen 260 Takte. Das gilt für den
[ersten schon wartenden TX](ready_age.md) in Arduino #2995, unter
den dortigen Bedingungen bis zur ersten Empfangslücke. Für die
tatsächliche Ankunft und den ersten COMPA bleibt ein Nachweis nötig.

Die [Rechnung](ready_grid.py) verwendet die beiden Alternativen für
den Empfangsrückstand. Das Flagalter begrenzt sowohl COMPB (B) als
auch den Überlauf (O) bei der ersten Öffnung. Maßgeblich ist die
Zeile mit hinreichend großem Alter. Nach einem COMPA (A) zwischen
dieser Öffnung und dem TX ist die Fahrt bereits abgedeckt.
Alle zusätzlichen Fristen in der Tabelle gelten nur ohne diesen A.
Die beiden letzten Spalten nennen den Ausgang ohne weitere Frist.

| Flagalter bis | Ab 1 | Ab 260 | Ab 1.185 | Ab 1.319 | Ab 1.320 | Paare offen | Paar-Phasen offen |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 6.601 | 560 | 3.035 | 0 | 0 | 16 | 42.944 |
| 128 | 6.089 | 560 | 3.547 | 0 | 0 | 16 | 51.136 |
| 256 | 5.577 | 560 | 4.059 | 0 | 0 | 16 | 59.328 |
| 512 | 4.553 | 560 | 5.083 | 0 | 0 | 16 | 75.712 |
| 1.024 | 2.505 | 560 | 7.131 | 0 | 0 | 16 | 108.480 |
| 1.206 | 1.777 | 560 | 7.757 | 102 | 0 | 16 | 120.128 |
| 1.385 | 1.084 | 560 | 7.828 | 685 | 39 | 18 | 131.654 |
| 1.523 | 932 | 560 | 7.828 | 796 | 80 | 20 | 139.247 |

Die fünf Spalten „Ab“ zählen disjunkte Phasen. Der Zeitpunkt ist der
Mindestabstand **ab TX**, einschließlich einer schon wartenden COMPA.
Der Punkt 1 lässt jede Auswahl ab dem ersten Takt zu. Für den nächsten
Timer1 gilt keine zusätzliche Frist. Die hohen Alter 1.385 und 1.523
gelten nur bis 691 Takte RX-Alter. Bis einschließlich 1.206 sind bis
zu 968 Takte RX-Alter erlaubt.

## Den vorigen PWM-Dienst eingrenzen

Ohne früheren A muss ein B-Flag im betrachteten Intervall liegen.
Bei `0xe7a8` kann B zuletzt unmittelbar vor dem zweiten NOP
der betrachteten Folge ausgewählt werden, bei `0x2d216` zuletzt
bei `0xe7a8`. Eine Öffnung bei `0xe7ba` würde A selbst benötigen.
Der verknüpfte Graph hat bis `0x2d216` mindestens 143 eigene Takte,
davon zwei bis `0xe7a8`. Mit der Untergrenze von 232 Takten für B
bleiben die angegebenen Obergrenzen für das nächste B-Flag.

Die Tabellenzeile q bezeichnet den **vorherigen** B-Dienst im
[PWM-Raster](../solo_tx_grid.md). Der nächste B gehört zur Folgezeile
modulo vier. h ist das maximale Flagalter. Beide Intervallenden sind
eingeschlossen.

| TX-Stelle | q = 0 frühestens | q = 1 frühestens | q = 2 oder 3 frühestens | Spätestens |
|---|---:|---:|---:|---:|
| `0xe7a8` | 3.284 − h | 3.175 − h | 3.215 − h | 3.863 |
| `0x2d216` | 3.027 − h | 2.918 − h | 2.958 − h | 3.723 |

Die Untergrenzen ziehen von 4.096 den eigenen Weg, die vorherige
B-Zeit und die übrigen Auswahlen mit je 82 Takten ab. Ein O statt
eines RX kostet drei zusätzliche Takte. Dann liegt B aber mindestens
64 Takte später als das früheste erlaubte O-Flag. War B bereits vor
der ersten Öffnung erledigt, ist die verbleibende Zeit noch kürzer.

Die Prüfung stellt die Phasen für beide Stellen wieder her, gleicht
die Kurven mit dem geprüften Ergebnis ab und ordnet jeder Phase die
größte noch scheiternde A-Frist plus eins zu. Die [Tests](ready_grid_test.py)
vergleichen für beide Stellen und acht Altersgrenzen die Bitmasken
mit allen 16.384 Positionen. Im breiten Modell bedeutet `null` im
Bericht, dass die A-Frist allein nicht genügt. Die verbleibende
Ausnahme mit früherem A wird getrennt ausgewiesen.

Im Verzeichnis `research/task0032-ports` mit den [Eingaben](../solo_auto.md#wiederholen)
wiederholen. Der Prüfer verwendet den lokal bestätigten Hauptbericht
oder berechnet ihn bei Bedarf. Ein und vier Prozesse ergeben
`a08455ec2f016344ac0aa5542d9e97a63ada9f5ae8cacba39354d5fa25899ea7`.

```sh
python3 -B joint/ready_grid.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/erstes-angebot.json"
```

Dieser Zusatzbericht gilt für die Referenz. `releaseProof=False`.
