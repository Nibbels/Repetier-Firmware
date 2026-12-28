# Solo X44 · Timerphasen bis zum Ende der ersten RX-Folge im laufenden Timer1

**Für 2.605 der 2.661 TX-Rückkehrstellen sind 11.008 gemeinsame Timerphasen abgedeckt.** Bei einem X-Schritt am Test nach `0x2d328` sind es 11.716. An 2.533 Stellen genügt jede der 16.384 Phasen. Für die [56 Stellen mit möglicher früher Rückkehr](solo_tx_foreground.md) ist die Fortsetzung im Hauptprogramm gesondert einzurechnen.

Es gelten die [Schrittbedingungen](solo_tx_axes.md) mit laufender Queue, der normale PWM-Start und die warme Timer3-Bedingung mit möglichem erneutem Lesen. Das erste Byte endet während TX ohne älteres wartendes Byte. Jedes weitere folgt frühestens nach 640 Takten. Die Prüfung endet an der ersten Empfangslücke. Die Zeit zählt ab Auswahl des verschachtelten TX. B und O sind die frühesten nächsten Flags von COMPB und Überlauf im [gemeinsamen Timer0-Raster](solo_tx_grid.md). A bezeichnet die Auswahl von COMPA einschließlich einer möglichen neuen Freigabe.

| Voraussetzung | TX höchstens | B frühestens | O frühestens | Gemeinsame Phasen |
|---|---:|---:|---:|---:|
| Grundfall | 84 | 1.308 | 1.392 | 11.008 |
| X-Schritt bei 0x2d328 | 84 | 1.152 | 1.152 | 11.716 |
| Erste A-Auswahl ab 87 | 84 | 1.151 | 1.151 | 11.720 |
| Erste A-Auswahl ab 2.531 | 84 | 824 | 824 | 13.028 |
| Freier Resync-Marker | 74 | 1.298 | 1.382 | 11.048 |
| Dazu X-Schritt bei 0x2d328 | 74 | 1.142 | 1.142 | 11.756 |
| Zum freien Marker erste A-Auswahl ab 77 | 74 | 1.141 | 1.141 | 11.760 |
| Zum freien Marker erste A-Auswahl ab 2.531 | 74 | 814 | 814 | 13.068 |

Jede Zeile enthält die bisherigen 10.196 Phasen. Für die zweite Zeile genügt alternativ allein an `0x2d328` eine erste A-Auswahl ab 87. Bei TX höchstens 74 gilt entsprechend 77. Genau einen Takt früher kann A dort schon vor der erneuten Freigabe stattfinden. Der erste fortgesetzte Befehl braucht zwei Takte. Das nächste A darf dann unmittelbar nach der Freigabe folgen. Eine anfängliche Sperre von OCIE0A allein schließt eine spätere Freigabe nicht aus.

## Wie lange dauert der erste von zwei Extruderdiensten?

Nach der [Prüfung der Neuaktivierung](solo_tx_rearm.md) kann bei I = 36 kein zweites autonomes A vor Takt 2.531 beginnen. Für die [strikte RX-Grenze](solo_tx_prices.md) endet die letzte zulässige Auswahlmöglichkeit bei 2.477. Für ein früheres zweites A muss daher der alte Timer1 bei `0x2ee72` OCIE0A erneut setzen.

- Die 13 Freigabewege setzen ein gelöschtes Bit voraus. Von keiner der 16 Abschaltungen im alten Timer1 führt ein Weg zu einer Freigabe. Der Vordergrund kommt vor Ende der hier zugelassenen Folgen nicht zum Zuge.
- Der erste COMPA muss das Bit also selbst löschen. Die Wege über den Fehler beim Heizvergleich verhindern eine spätere Freigabe. Ein Puls löscht das Bit nicht. Von den übrigen Wegen brauchen die mit Schreibzugriff bei `0xd9de` höchstens 154 Takte und die bei `0xdaf8` höchstens 170. Die bisher angesetzten 188 Takte treten auf einem Weg ohne Abschaltung auf.
- Für ein einzelnes A und für das zweite eines Paares bleiben 233 Takte. RX liest nach 33 und endet spätestens nach 82 Takten. B kostet je nach Rasterposition bis zu 739, 850, 808 oder 808, O bis zu 87 Takte. Die Prüfung zählt die möglichen Auswahlen und kontrolliert unabhängig davon die Reihenfolgen mit einem und zwei A. Eine achte Auswahl gilt als Fehlschlag.

Im Grundfall bestimmt `0x2d328` allein die gemeinsame Phasenmenge. Bei X kostet dort der Weg bis zur dritten Auswahl höchstens 423 eigene Takte, sonst bis zu 737. Ab einer ersten A-Auswahl bei 87 an allen Stellen begrenzt `0x2d688` die Menge. Die Bedingungen sind hinreichend. Sie beschreiben keine gemessene Ankunftsverteilung, keinen tatsächlichen Byteverlust und keine Garantie nach einer Empfangslücke.

Den [Prüfer](solo_tx_inside.py) mit den drei Eingaben von [solo_tx_grid.py](solo_tx_grid.md) und aktiven Assertions auf #2995 ausführen. `releaseProof=False`.

```sh
python3 -B "$R/solo_tx_inside.py" "$CURRENT" "$OBSERVER" "$ZIP"
```
