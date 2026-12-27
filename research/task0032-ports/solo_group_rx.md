# Solo · Empfangsfenster lokaler Gruppenbilder

[Der Beobachter](solo_group_rx.py) ersetzt für eine Messung den normalen Gruppenlauf und erzeugt zusätzlich je Fall eine Datei mit der Endung `-rx.json`. Eingaben, Build und Gruppenauswertung wie beim zugehörigen lokalen Versuch. Die Verzeichnisse `image` und `trial` bezeichnen das lokale Bild und ein noch nicht vorhandenes Ergebnisverzeichnis. Die Eingaben FW, NEW, BOOT und OBJDUMP entsprechen [der Rampenprüfung](solo_ramp.md#reproduktion).

```sh
set -eu
pypy3 -B "$R/solo_group_rx.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$image" "$trial"
python3 -B "$R/solo_group_rx_check.py" "$image" "$trial"
```

Als optionales drittes Argument nimmt [der Prüfer](solo_group_rx_check.py) die unveränderten drei Ausgangsspuren desselben Bildes in einem Verzeichnis entgegen. Dann müssen sie bytegleich bleiben. Er kontrolliert die Bild- und Spurprüfsummen, die beiden Leseadressen im verknüpften RX-Einstieg, den Hostkredit und die Beobachtungen zu den ursprünglichen RX-Diensten. Die Fälle dry, split und wet werden getrennt ausgegeben.

Wie beim [N20-Versuch auf #2995](solo_ramp_guard.md) reicht das geschlossene Zeitintervall vom ersten bis zum letzten X-Anstieg. `points` zählt alle möglichen ersten Byteabschlüsse. `long` zählt in den aufgezeichneten Fenstern alle Abschlüsse, die mindestens 558 Takte auf die RX-Auswahl warten. In jeder solchen Lage kann der nächste Abschluss noch vor oder auf der Rückkehr liegen. Der Prüfer rekonstruiert die Anzahl aus den Fenstergrenzen, vergleicht sie mit den ausgespielten Fortsetzungen in `followed` und prüft die Folge bis zum ersten freien Empfang. `sizes` zählt die Ketten nach Länge und `maxima` nennt das größte UDR-Lesealter je Stelle. Am ersten Maximum muss auch eine Folge dreier freigegebener M105 mit 30 dicht eintreffenden Bytes vollständig bis zur letzten RX-Rückkehr vorliegen. Eine offene Stelle erscheint unter `unresolved` und lässt den Prüfer fehlschlagen. Eine Überschreitung der strikten Zweiplatzgrenze belegt für sich keine DOR-Meldung.

[Die zusätzliche Untergrenze](solo_group_rx_floor.py) lässt sich auch auf gewöhnliche Gruppenspuren anwenden. Dazu die drei JSON-Dateien als Argumente übergeben. Unter der Annahme durchgehend aktivierter, vorrangiger COMPB- und Überlaufdienste scheidet RX ab dem Flag bis einschließlich RETI aus. Bei COMPA zählt erst die Auswahl. Überlappende und unmittelbar aneinandergrenzende Intervalle werden vereinigt. Damit lassen sich Mindestwerte für das größte erste und zweite Lesealter sowie die Zahl der notwendigen Folgedienste vergleichen. Die gewöhnlichen Spuren enthalten keine vollständige Aufzeichnung der Interruptfreigaben. Der genaue Wert erfordert die Beobachtung im Lauf.

Die Prüfung gilt für den unveränderten Eingang bis zum Schnitt, den gesunden RX-Pfad mit 33 Takten bis zum Lesen und 82 bis zur Rückkehr sowie die engste Fortsetzung bei 640 Takten pro Byte. Sie umfasst weder jede Folge freiwilliger Pausen noch die spätere Verarbeitung und Beantwortung der zusätzlichen Befehle. Nur lokale Modellbilder. `releaseProof=False`.

## Vergleich auf 20 mm

Beide Varianten verwenden den [geprüften Vorlauf](solo_group_prefix.md). Werte in Takten ab dem jeweiligen Byteabschluss, bei 16 MHz und 250.000 Baud. Eine Lage zählt genau dann als Überlappung, wenn der erste Empfangsdienst bis zur nächsten möglichen Byteankunft noch nicht zurückgekehrt ist. Der zweite und gegebenenfalls dritte Dienst folgen jeweils im dichtesten Raster.

| Bild | Fall | Erste Ankunftslagen | Größtes Lesealter | Überlappungen | Davon drei Dienste | Größtes Alter zweites / drittes Byte |
|---|---|---:|---:|---:|---:|---:|
| 1b | dry | 5.378.319 | 861 | 11.956 | 0 | 416 / – |
| 1b | wet | 5.913.108 | 1.051 | 17.029 | 0 | 550 / – |
| 1b | split | 5.913.363 | 1.065 | 16.557 | 28 | 618 / 117 |
| 2b | dry | 5.485.727 | 903 | 23.320 | 0 | 417 / – |
| 2b | wet | 5.969.311 | 1.119 | 19.014 | 36 | 626 / 70 |
| 2b | split | 5.973.030 | 904 | 18.291 | 0 | 420 / – |

In jeder Zeile ist die Zahl offener Zeitlagen null. An der ersten Stelle mit maximalem Lesealter wurden die 30 Bytes für N20 bis N22 vollständig gelesen und im Ring überprüft. Bei 2b sind alle drei Stammläufe bytegleich mit den [Gruppenfahrten ohne zusätzlichen Empfang](solo_group_run.md) desselben Vorlaufbildes. Die Maxima für die 20-mm-Fahrt sind keine Übertragungsgrenze für längere Bewegungen oder beliebige Paketfolgen. Die [Pausen vor N238](solo_rx_windows.md) und die Vergleichswerte für die [Originalrampe](solo_ramp_guard.md) bleiben an ihre eigenen Abbilder und Vorgeschichten gebunden.
