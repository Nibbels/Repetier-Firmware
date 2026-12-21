# Task0032 · Schwankungen der Schrittzeiten bei gut gefüllter Queue

Die [offene Frage nach #307](Task0032-shared-scan-text.md#was-hinter-dem-mittelwert-steckt) betrifft den Mittelabschnitt eines gleichgerichteten Druckwegs. Der [Vergleich bei wenig Nachschub](Task0032-horizon.md) behandelt die andere Lastsituation. Die Firmware blieb bei allen Versuchen unverändert.

## Was schwankt

Zwölf beheizte Simulationen auf den archivierten kanonischen Bildern [#2974](Task0032-shared-scan-text.md) mit 250.000 Baud und 127 Byte Hostkredit. Der Simulationshost sendet nummerierte V2-G1 mit voller Leitungsgeschwindigkeit, solange Kredit vorhanden ist. Die alte Bezeichnung `v2-20k` dient nur zur Wahl der Geometrie 0,11 mm. Die zweite zulässige TX-Reihenfolge auf X44 bei 0,20 mm ist zusätzlich geprüft und erhält kein doppeltes Gewicht. Alle 13 Abläufe reproduzieren die Flanken-, CPU-, E- und Protokollkennzahlen des Testmerges. Die neue Auswertung erfolgt erst nach dem Ablauf der simulierten Zeit.

| Weg und Soll | Kleinste Belegung bei Ausführung von N79–206 | X im Mittel | Streuung über acht G1 | Anteil der geplanten Obergrenze an der Zeitvarianz | Zeit nach dem programmierten Intervall |
|---|---:|---:|---:|---:|---:|
| 0,0625 mm bei 75 mm/s | 37/40 | 14,025 mm/s | 1,561 % | 83,77 % | 10,69 % |
| 0,11 mm bei 100 mm/s | 36/40 | 22,039 mm/s | 0,942 % | 92,03 % | 15,38 % |
| 0,20 mm bei 100 mm/s | 32/40 | 32,050 mm/s | 0,194 % | 0,00 % | 24,22 % |

In der ersten Tabelle wird die X-Geschwindigkeit je Board aus Gesamtweg und Gesamtzeit des Abschnitts berechnet. Die Modellrechnung weiter unten mittelt die Geschwindigkeiten der einzelnen Fenster aus je acht G1. Die vier Boards haben in der ersten Tabelle gleiches Gewicht. Die Mindestbelegung ist das Minimum über alle Boards. Der Zeitanteil in der letzten Spalte enthält die zusätzlichen Takte zwischen den beobachteten Flanken. Diese Zeit enthält auch erforderliche Arbeit der Firmware und darf nicht als frei verfügbares Beschleunigungspotenzial angesetzt werden.

Die Streuung enthält auch ein allmähliches Beschleunigen. Bei 0,0625 mm steigt die Geschwindigkeit vom ersten zum letzten Acht-Befehls-Fenster im Mittel um 0,677 mm/s. Die größte Änderung zwischen zwei aufeinanderfolgenden, um einen G1 verschobenen Fenstern beträgt im Mittel nur 0,054 mm/s. Bei 0,20 mm sind es −0,059 mm/s und 0,115 mm/s. Eine kleinere Streuung allein beweist daher keinen ruhigeren Druck.

| Board | 0,0625 mm, Bereich der Obergrenze in X-Schritten/s | Anteil an der Zeitvarianz | 0,11 mm, Bereich | Anteil | 0,20 mm, konstant |
|---|---:|---:|---:|---:|---:|
| RF1000 | 2.444–2.550 | 92,27 % | 3.922–4.069 | 99,60 % | 6.597 |
| RF2000 | 2.350–2.500 | 92,87 % | 3.863–4.053 | 92,03 % | 6.264 |
| RF2000v2 | 2.207–2.272 | 56,22 % | 3.808–3.870 | 86,39 % | 6.433 |
| RF2000-X44 | 2.377–2.508 | 93,72 % | 3.939–4.081 | 90,12 % | 6.494 |

Auf RF2000v2 bei 0,0625 mm liegt ein zweiter relevanter Beitrag innerhalb der G1. Der über die programmierte Wartezeit hinausgehende Flankenabstand im Inneren der Segmente trägt dort 41,68 % zur Varianz bei. Bei 0,20 mm ist der geplante Anteil auf allen Boards konstant. Hier auf den Verlauf der realisierten Schrittzeiten innerhalb und am Übergang zwischen G1 achten.

## Vergleich derselben G1 beim Einplanen und bei der Ausführung

Auf RF2000 wurden die drei Lastfälle nochmals durchgespielt. Für jeden der 255 G1 nach der Anfahrt wird der Zyklus der Veröffentlichung erfasst. Die Messung ordnet Veröffentlichungen und ausgeführte Bewegungen anhand ihrer laufenden Nummer zu. Sie zählt wiederholte G1 und belegte Plätze getrennt. Beide Läufe je Lastfall stimmen in allen gemeinsamen Ausgaben des Prüfers überein, einschließlich Bildidentität, E-Bilanz und Kennzahlen der Hostkommunikation.

| Weg | Plätze unmittelbar vor Veröffentlichung N79–206 | G1 im selben Platz wie der Vorgänger | Änderungen von vMax | Größter Sprung in Schritten/s |
|---|---:|---:|---:|---:|
| 0,0625 mm | 38–39 | 6 | 9 | 42 |
| 0,11 mm | 37–39 | 34 | 5 | 126 |
| 0,20 mm | 37–39 | 1 | 0 | 0 |

Bei 0,11 mm nutzt N79 denselben Platz wie N78. Ein G1 mit gemeinsamer Speicherung bleibt ein eigener Messpunkt für den Nachschub. Vor der Veröffentlichung kann der Verbraucher weitere Einträge abarbeiten. Die gezählte Belegung ist deshalb eine Untergrenze für die frühere Abfrage beim Planen desselben G1.

Bei **allen 384 Bewegungen** ist `vMax` genau die Schätzung der Schrittrate nach dem vorausgegangenen Befehl zuzüglich eines abgerundeten Achtels. Veröffentlichung und Aktivierung haben denselben Wert. Die Belegungsbremse für weniger als zehn Einträge greift hier nie. Bei 0,11 mm steigt die Schätzung beispielsweise nach N104 von 3.455 auf 3.567. Der nächste Befehl bekommt damit 4.012 statt 3.886 Schritte/s. Das ist der größte Sprung in diesem Abschnitt. Wegen der bereits vorhandenen Befehle erfolgt er am Motor deutlich später als die Schätzung.

### Ein langsamerer Anstieg kann die Wiederholung kosten

Die [Nachrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/529ed016182347e52df053c5eade6e7b438710fd/tools/task0032-rise-limit.py) prüft vier Grenzen für die Zunahme bei hoher Belegung. Der Anstieg ist auf `max(1, bisherige Grenze // Divisor)` Schritte/s begrenzt. Die ganzzahlige Division verwendet 128, 256, 512 oder 1.024 als Divisor. Sie korrigiert nur den Anteil `16000000/vMax` und lässt alle beobachteten Zusatzzeiten unverändert. Bedingungen für Wiederholung, neue Ankünfte, Interruptphasen und Abbremsen würden sich in einem echten Gegenlauf ändern. Das Ergebnis dient zur Vorauswahl. Acht zusätzliche Gegenproben mit veränderten Zeitstempeln, Herkunft, Zuordnung, Geometrie, Belegung und Geschwindigkeiten wurden abgelehnt.

Wendet man die Grenzen pro G1 an, entstehen bei 0,11 mm für 1, 8, 22 bzw. 34 der 34 Wiederholungen verschiedene Obergrenzen innerhalb desselben Platzes. Der zweite Rechengang übernimmt für beide Teile eines vorhandenen Paars die zuerst berechnete Grenze. Er setzt die heutige Gruppierung fest voraus. Er sagt nicht voraus, ob der Planer dieselben Paare bilden würde.

| RF2000 bei 0,11 mm | Mittel der acht G1 umfassenden Fenster in mm/s | Streuung | 95. Perzentil der lokalen Änderung in mm/s | Maximum in mm/s |
|---|---:|---:|---:|---:|
| Gemessen | 22,162 | 1,288 % | 0,0699 | 0,1102 |
| Anstieg pro Platz bis 1/128 | 22,152 | 1,320 % | 0,0534 | 0,1085 |
| Anstieg pro Platz bis 1/256 | 21,978 | 2,630 % | 0,0662 | 0,1297 |
| Anstieg pro Platz bis 1/512 | 21,072 | 4,157 % | 0,0537 | 0,0868 |
| Anstieg pro Platz bis 1/1.024 | 20,005 | 2,010 % | 0,0374 | 0,0676 |

Bei 0,0625 mm verändert 1/128 das Maximum von 0,0484 mm/s nicht, bei 0,20 mm bleiben alle Werte gleich. Ein fester Grenzwert verbessert die drei Fälle nicht durchgängig. Für einen nächsten Gegenlauf zuerst die Wirkung einer gemeinsamen Obergrenze auf tatsächlich gebildete Paare messen und den Aufwand im Vordergrund sowie die Zustellung der E-Schritte mitprüfen. Die schwach gefüllte Queue gesondert bewerten.

## Messverfahren

Der [Prüfer für Schrittzeiten](https://github.com/Nibbels/Repetier-Firmware/blob/75b381b6059fa2efb18ee17f718ad1ae3871fd5a/tools/task0032-periods.py) ordnet jeder steigenden X-Flanke das für sie programmierte Intervall und die Obergrenze ihrer aktivierten Bewegung zu. Die 128 Befehle N79 bis N206 ergeben 121 überlappende Fenster zu je acht G1. Das erste Intervall eines Fensters beginnt vor der ersten enthaltenen Flanke und bleibt draußen. Die resultierenden X-Geschwindigkeiten müssen dieselben Minima, Maxima und Variationskoeffizienten wie die unabhängige Flankenauswertung ergeben.

Für jedes Intervall gilt in CPU-Takten bei 16 MHz mit Obergrenze `vMax`, programmiertem Intervall `P` und gemessenem Flankenabstand `T` die Zerlegung

```text
T = 16000000/vMax + (P − 16000000/vMax) + (T − P)
```

Der letzte Summand wird für die erste Flanke einer Bewegung und für die übrigen Flanken getrennt erfasst. Pro Fenster werden alle Beiträge über dieselben Schritte gemittelt. Der ausgewiesene Anteil eines Beitrags C ist `Cov(C,T) / Var(T)` über diese Fenstermittel. Die Anteile summieren sich auf eins. Gegenläufige Beiträge können negative Werte annehmen. Das beschreibt einen statistischen Zusammenhang und lässt keinen direkten Schluss auf die Wirkung einer Firmwareänderung zu. Die Geschwindigkeitsstreuung bezieht sich auf die Kehrwerte der Zeiten. Ein separater synthetischer Test isolierte die Übergänge mit 100 % Varianzanteil und wies acht Veränderungen an Zeiten, Zuordnung und Vergleichswerten zurück.

## Wiederholung

`D` bezeichnet den [Diagnosebaum](https://github.com/Nibbels/Repetier-Firmware/tree/529ed016182347e52df053c5eade6e7b438710fd) und `A` das [archivierte kanonische ZIP #2974](Task0032-shared-scan-text.md). `OUT` bezeichnet dessen entpackten Inhalt. Alle Pfade sind absolut. Die Bilder sind für diesen Versuch exakt identisch mit dem Testmerge #2973. Die [Quellbereinigung danach](Task0032.md#queue-duration-reference) wurde separat geprüft.

```sh
export TARGET_SHA=01e2a5490fc7a046dbe399edbfd8e7cf39e33793
export ZIP_SHA=c38da63bb9717aba214872cd30b24a264cab1c087e91cf205e5f5644744fbd79
export PYTHONPATH="$D/tools/task0032-planner:$D/tools/task0032:$D/tools/task0032-point5"
for mode in v2-75 v2-20k v2-100
do
    for board in RF1000 RF2000 RF2000v2 RF2000-X44
    do
        python3 -B "$D/tools/task0032-periods.py" "$OUT" "$A" "$board" "$mode" > "$board-$mode.log"
    done
    python3 -B "$D/tools/task0032-supply-history.py" "$OUT" "$A" RF2000 "$mode" > "history-$mode.log"
    python3 -B "$D/tools/task0032-rise-limit.py" "RF2000-$mode.log" "history-$mode.log"
done
```
