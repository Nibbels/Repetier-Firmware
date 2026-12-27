# RF2000 Solo · Zwei aufeinanderfolgende Übergänge bei knappem Nachschub

**17 von 151 Sendezeitpunkten ermöglichen beide Übergänge ohne Halt.** Die [bisherige Beobachtung bis zum ersten Schritt von N238](solo_join_sweep.md) ergab 38 erfolgreiche Verbindungen von N237 auf N238. In 21 dieser 38 Fälle fehlt die Verbindung von N238 auf N239. Eine Prüfung nur der ersten Lücke übersieht den folgenden Halt.

## Was an beiden Stellen passiert

Der [verlängerte AVR-Lauf](solo_dual_join.py) verschiebt den Sendestart der fünf bereits zulässigen Pakete beginnend mit N238 in Schritten von 640 Takten. Die Pause reicht von 271 bis 277 ms. Je Teilfahrt bleiben Programm, Vorgeschichte, Byteabstand und Temperaturmodell unverändert. Die Zeitpunkte sind ein Raster und keine Stichprobe für eine statistische Erfolgswahrscheinlichkeit.

Die Zeilen nennen das Ergebnis vor N238. Die Spalten nennen das Ergebnis vor N239. Beide Prüfungen beziehen sich auf die Belegung der Warteschlange bei der Wahl des vorherigen Eintrags und bei der gemeinsamen Übernahme der Endgeschwindigkeiten. Die beiden vorderen Einträge bleiben geschützt.

| Vor N238 | N239 verbunden | N239 bei Wahl abgewiesen | N239 bei Übernahme verworfen |
|---|---:|---:|---:|
| Verbunden | 17 | 1 | 20 |
| Bei Wahl abgewiesen | 0 | 76 | 8 |
| Bei Übernahme verworfen | 0 | 28 | 1 |

In 113 Teilfahrten kommen beide Bewegungen zum Halt. 21 weitere halten nur beim zweiten Übergang. Keine Teilfahrt leert bis zum ersten Schritt von N239 die Queue. Bei Verbindung beträgt der Abstand der X-Flanken vor N239 7.267 bis 7.498 Takte. Ohne Verbindung sind es 48.881 bis 49.691 Takte.

Als Kontrolle für das Zeitfenster eignet sich der Start bei **271,72 ms**. Die zweite Belegungsprüfung für N239 liest drei Einträge. 1.681 Takte später wird N236 freigegeben. Bei der Veröffentlichung von N239 sind seit dieser Freigabe weitere 6.158 Takte vergangen. Jetzt sind nur noch zwei Einträge vorhanden. Die Verbindung mit 2.455 Schritten/s war zuvor gültig übernommen worden. Eine Messung der Belegung nur beim Einreihen würde diesen Fall falsch zuordnen.

## Extruderschritte zwischen den X-Flanken

Bei allen 151 ersten Übergängen treten genau zwei Rückpulse auf. Bei einer Verbindung sinkt der Vorhalt von sieben auf sechs. Ein Rückschritt steht bereits aus. Beim Halt fällt der Vorhalt dagegen von zwei auf null und der vorherige Saldo ist null. Beide Wege führen zum Saldo −2 und danach zu zwei Rückpulsen. Die Rückpulse allein zeigen hier keinen Halt an.

Vor N239 liegt bei durchgehender Bewegung der Vorhalt bei fünf und bleibt bestehen. Zwischen den X-Flanken treten keine Rückpulse auf. Beim Halt sinkt der Vorhalt von zwei auf null. Es folgen zwei Rückpulse. Der [Prüfer](solo_dual_join_check.py) gleicht Belegungswechsel, Verzweigungen und Register, die Aktivierung der Bewegung, Vorhalt und Saldo sowie die beiden Flanken jedes Rückpulses ab. Er bestimmt die Verbindung aus den Entscheidungen des Planers und prüft das Ergebnis beim Executor. Eine Zeitschwelle wird dafür nicht benötigt.

## Umfang und Wiederholung

Alle Teilfahrten erreichen den ersten X-Schritt von N239. Die bisherigen 151 Aufzeichnungen bis N238 müssen in allen Feldern übereinstimmen. Der unveränderte Kontrolllauf über 500 ms bleibt vollständig gebunden. Bei 275 ms stimmen auch alle X- und E-Flanken, Belegungen, Lesungen und bisherigen Befehlszeitpunkte bis zum erweiterten Ende mit der vollständigen Referenz überein. Für die 22 weiteren Bytes je Fahrt beträgt das maximale Lesealter 654 Takte. Je acht Verfälschungen an Empfang, Puffer, Zweig, Register, Vorhalt und Puls werden abgewiesen. Das ergibt 1.208 zusätzliche Gegenproben.

Die Eingaben und das erste Raster aus der [bisherigen Messung](solo_join_sweep.md#wiederholen) vorbereiten. `rx/dual` muss ein neues Ziel sein.

```sh
set -eu
pypy3 -B "$R/solo_dual_join.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$rx/stop275.json" "$rx/dual"
python3 -B "$R/solo_dual_join_check.py" "$rx/dual" "$rx/join"
```

Die Ergebnisse gelten für das geprüfte Solo-Programm #2995, die feste Vorgeschichte und genau diese Startlagen. Zwischenwerte, abweichende Last und die Fortsetzung nach dem ersten Schritt von N239 sind durch das Raster nicht erfasst. `releaseProof=False`.
