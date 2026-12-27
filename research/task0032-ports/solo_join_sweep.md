# Solo · Die beiden Prüfungen am Übergang von N237 auf N238

**38 von 151 Versuchen verbinden die Bewegungen.** Bei 84 Versuchen sind bereits bei der Auswahl des Vorgängers weniger als drei Plätze belegt. Weitere 29 Versuche erreichen die erste Prüfung mit drei Plätzen und verlieren vor der zweiten einen davon. Dann darf der Planer die vorbereitete Endrate von 2.532 Schritten/s nicht mehr übernehmen. Die beiden geschützten Plätze bleiben unangetastet.

## Verfahren

Der [Versuch](solo_join_sweep.py) verzweigt die verifizierte [500-ms-Fahrt](solo_queue_reserve.md) mit #2995 kurz vor Takt 147.957.339. Der Sender hat bereits die Bestätigungen bis N237 erhalten. Der Empfang ist leer. Für die fünf freigegebenen Pakete ab N238 wird der Sendestart gemeinsam vorgezogen. Das erste Paket beginnt 271 bis 277 ms nach dem frühesten Sendetermin. Die Schrittweite von 640 Takten entspricht einer Bytezeit bei 250.000 Baud. Alle weiteren Pakete folgen wieder den tatsächlichen Bestätigungen.

Die Messung umfasst die 22 Bytes von N238, die Wahl des Vorgängers, die Übernahme der Endgeschwindigkeit und den nächsten steigenden X-Schritt. Alle 151 Teilfahrten erreichen X = 6.797 Schritte nach insgesamt 8.169 steigenden X-Flanken seit N15. Die RX-Spalte gibt das größte gemessene Alter eines Bytes von N238 beim Lesen an. Der X-Abstand reicht von der letzten steigenden Flanke von N237 bis zur ersten von N238. Je Zeile sind die Zeitwerte in CPU-Takten angegeben.

| Ergebnis | Anzahl | Größtes RX-Alter | Sendestart bis Veröffentlichung | X-Abstand |
|---|---:|---:|---:|---:|
| Verbunden | 38 | 592 | 112.094–131.901 | 7.222–7.557 |
| Abbruch bei zweiter Prüfung | 29 | 678 | 112.165–135.477 | 48.881–49.445 |
| Ablehnung bei erster Prüfung | 84 | 606 | 96.469–138.288 | 48.881–49.793 |

Die Queue läuft bis zum ersten Schritt von N238 in keinem Versuch leer. Bei Beginn der Befehlsverarbeitung liegen in 147 Fällen drei Plätze vor, dreimal vier und einmal zwei. Auch der Veröffentlichungszeitpunkt allein unterscheidet die drei Ergebnisse nicht zuverlässig.

## Ein Byte früher oder später

Die Tabelle zeigt bei drei unmittelbar benachbarten Sendestarts die absoluten Zeitpunkte der ersten und zweiten Prüfung und der Freigabe von N235. Negative Reserve bedeutet, dass N235 bei der zweiten Prüfung schon ausgeschieden ist.

| Pause | Erste Prüfung | Zweite Prüfung | Freigabe N235 | Reserve | X-Abstand |
|---|---:|---:|---:|---:|---:|
| 271,92 ms | 148.076.726 | 148.085.572 | 148.098.123 | 12.551 | 7.225 |
| 271,96 ms | 148.088.729 | 148.105.480 | 148.099.178 | −6.302 | 49.445 |
| 272,00 ms | 148.088.137 | 148.096.982 | 148.099.184 | 2.202 | 7.223 |

Der spätere der letzten beiden Aufträge erreicht die Befehlsverarbeitung 3.162 Takte früher. Seine zweite Prüfung findet 8.498 Takte früher statt. Eine Suche nach einem einzigen Grenzwert über die Sendepause würde die Unterbrechung zwischen zwei erfolgreichen Übergängen übersehen. Das Raster deckt eine feste Vorgeschichte ab. Andere Startphasen, die Zeit zwischen den Rasterpunkten und der Verlauf nach dem ersten Schritt von N238 bleiben offen.

## Wiederholen

[Die RX-Eingänge](solo_rx_windows.md) und die vollständige 275-ms-Kontrolle bereitstellen. Die unveränderte 500-ms-Fahrt wird bis zum Ende fortgesetzt und muss ihren ursprünglichen SHA-256-Wert erreichen. Der Versuch mit 275 ms gleicht unter anderem die X- und E-Flanken, Belegungen und Lesungen bis zur ersten neuen X-Flanke mit der vollständigen Kontrolle ab. Der [Prüfer](solo_join_check.py) bindet das gesamte Raster an SHA-256 `5f636aad084c0a10abc35aa6f6dec98551b00fb7fe598cdbc1432b30b2193b77` und fordert 604 Ablehnungen einzelner Änderungen an Byte, Pufferstand, Register und Sprungziel.

```sh
set -eu
pypy3 -B "$R/solo_join_sweep.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$rx/stop275.json" "$rx/join"
python3 -B "$R/solo_join_check.py" "$rx/join"
```
