# RF2000 Solo · Ein Takt am Sendestart entscheidet über zwei Halte

In der Simulation des unveränderten RF2000-X44 aus #2995 fahren N237, N238 und N239 bei 4.350.900 Takten Sendepause ohne Zwischenhalt durch. Bei **4.350.901 Takten** halten beide Übergänge an. Die Pause wächst bei 16 MHz um 62,5 ns. Die Bewegungswarteschlange bleibt in beiden Fällen bis zum ersten Schritt von N239 belegt. Beide Pakete sind vollständig gelesen. Beim nächsten untersuchten Wechsel verbessert eine um einen Takt spätere Ankunft wieder den ersten Übergang.

## Eingrenzung

Das [bisherige Raster](solo_dual_join.md) umfasst 151 Startlagen im Abstand eines UART-Bytes, also 640 Takten. Die [neue Simulation](solo_join_clock.py) betrachtet alle Nachbarpunkte, bei denen sich mindestens eine der beiden Verbindungen ändert. Das gibt acht Wechsel in sieben Bereichen. Die Halbierung behält immer ein Paar mit verschiedenem Ausgang, bis genau ein Takt dazwischenliegt. Es können weitere Wechsel innerhalb eines Bereichs liegen. Auch Bereiche mit gleichen Randwerten können im Inneren abweichen.

Der Sender verschiebt die ersten fünf freigegebenen Pakete ab N238 gemeinsam. Der Abstand auf der Leitung bleibt 640 Takte je Byte. Die Bestätigungen steuern den weiteren Versand. Alle Zeitangaben der Tabelle sind CPU-Takte. Die erste Spalte ist die Pause des früheren Starts. Die beiden Werte jeder weiteren Spalte gelten jeweils für diesen Start und den einen Takt späteren. Die Bytezahl zählt seit Beginn von N238 abgeschlossene RX-Interrupts beim Lesen des Schreibzeigers. Sie ist kein Füllstand.

| Pause | Empfangene Bytes beim Vergleich | X-Abstand vor N238 | X-Abstand vor N239 |
|---:|---:|---:|---:|
| 4.343.001 | 21 / 20 | 7.223 / 7.223 | 7.267 / 49.099 |
| 4.346.584 | 9 / 8 | 7.222 / 7.222 | 49.128 / 7.267 |
| 4.348.004 | 2 / 1 | 7.224 / 7.222 | 7.267 / 49.090 |
| 4.348.425 | 1 / 0 | 7.223 / 7.228 | 49.045 / 7.267 |
| 4.350.900 | 22 / 21 | 7.222 / 48.881 | 7.498 / 48.881 |
| 4.351.527 | 22 / 21 | 48.884 / 7.222 | 48.881 / 49.048 |
| 4.360.440 | 16 / 8 | 7.225 / 48.881 | 49.048 / 48.881 |

Die Einordnung als Halt verwendet die verknüpften Belegungsprüfungen, die Übergangsraten und die X- und E-Flanken. Die Lücken dienen zusätzlich als unabhängige Kontrolle der Auswahl im Suchlauf.

## Wo die Pfade auseinanderlaufen

In sechs Paaren steht der Lesebefehl für den Schreibzeiger bei der früheren Ankunft hinter dem 82 Takte langen RX-Dienst. Bei der späteren Ankunft beginnt der zwei Takte lange Lesebefehl unmittelbar vor diesem Dienst. Sein Ergebnis bleibt für die anschließende Entscheidung erhalten. Viermal entscheidet zuerst das direkte Lesen eines Bytes bei `0xf64e`, einmal die Verfügbarkeitsprüfung bei `0xf5ee`, einmal der Vergleich der noch ausstehenden Paketlänge mit dem zuvor erfassten Empfangsstand bei `0xd604`. Das sind die jeweils ersten verschiedenen Verzweigungen des Hauptprogramms nach dem gemeinsamen Startzustand.

Beim Doppelhalt hängt die Reihenfolge am letzten Byte von N238. Im früheren Lauf empfängt der RX-Dienst von Takt 147.986.319 bis 147.986.401 das Byte. Im späteren Lauf beginnt die Abfrage des Schreibzeigers bei 147.986.319, der Byteabschluss liegt bei 147.986.320 und der Dienst beginnt bei 147.986.321. Der Aufruf von N238 verschiebt sich um 32.095 Takte, der von N239 um 9.933. Beide ersten Prüfungen gelingen noch. Bei den zweiten fehlen 1.867 und 3.971 eigene Takte bis zum Gleichstand. Die [gemeinsame Zeitrechnung](solo_join_budget.md) erfordert in dieser späteren Spur für beide Verbindungen zusammen mindestens 4.134 eingesparte eigene Takte bei unveränderten Diensten und Freigabezeitpunkten.

Im siebten Paar liegt ein ganzer Timer1-Aufruf zwischen den Zeitpunkten des Lesens. Er beginnt bei 147.987.463 bzw. 147.987.465 und dauert in beiden Verläufen 5.240 Takte einschließlich acht RX-Diensten und zwei Timer0-COMPB-Diensten. Beim früheren Sendestart liest der Vordergrund nach Timer1, beim späteren unmittelbar davor. Deshalb liegen beim Vergleich bereits 16 bzw. erst acht empfangene Bytes vor. Der erste Übergang scheitert im späteren Fall an der zweiten Belegungsprüfung.

## Reichweite und Wiederholung

Der [Prüfer](solo_join_clock_check.py) gleicht 78 Teilfahrten samt gemeinsamen Randpunkten und der Kontrolle bei 275 ms ab. Je Teilfahrt prüft er die ersten 110 RX-Dienste, die 44 Bytes von N238 und N239 samt Lesungen, die eigenen Takte des Hauptprogramms bis zur Veröffentlichung beider Zeilen sowie die Bewegungen bis zum ersten X-Schritt von N239. Alle 936 gezielten Verfälschungen werden erkannt. Die ungeteilte 500-ms-Kontrolle bleibt an die ursprüngliche Prüfsumme gebunden. Die Aufzeichnungen sind keine allgemeine Zeitgarantie.

Die [beiden Raster und die vorbereiteten Eingaben](solo_dual_cost.md#wiederholung) verwenden. Für den Kostennachweis muss `$g/reference` wie dort binär mit #2995 übereinstimmen. Das neue Zielverzeichnis einschließlich der Befehlsadressen bleibt lokal.

```sh
set -eu
pypy3 -B "$R/solo_join_clock.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$rx/stop275.json" "$rx/dual/grid.jsonl" "$rx/clock"
python3 -B "$R/solo_join_clock_check.py" "$OBJDUMP" "$g/reference" "$rx/stop275.json" "$rx/dual" "$rx/join" "$rx/clock"
```
