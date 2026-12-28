# Solo X44 · Langer Timer mit fortgesetzter Queue-Fahrt

**Beide bisher offenen Paare der [langen Übergabe](solo_tx_handoff.md) sind für alle 10.196 betrachteten Timerphasen abgedeckt, wenn die Queue die Richtung behält, das Bett zuvor aus war, nur die eigene Heizprobe reserviert ist und der TX-Marker frei ist.** Der Extruderdienst darf bereits aus der ersten Öffnung starten. Es genügen weiter 13 Takte bis zum nächsten Vergleich nach der alten Rückkehr.

Die dortigen Bedingungen gelten einschließlich der alten Timerprogrammierung ohne Aufteilung, der beiden freien Flagtests, der ausgeglichenen Z-Korrektur und der [warmen Heizfreigabe](solo_tx_heater.md). Die neue Rechnung betrifft 0xe7f6 und 0xe802 jeweils mit der unterbrochenen Heizfreigabe bei 0xe438. Der [Prüfer](solo_tx_owner.py) wiederholt die Übergabe mit denselben drei Eingaben und prüft je Zeile die 48 [Heizfälle](solo_tx_grants.md) sowie eine Gegenprobe einen Takt über der Grenze.

## Wo der nächste Timer1 die vierte Auswahl erlaubt

Die ersten drei Öffnungen benötigen höchstens 172, 173 und 174 eigene Takte einschließlich Eintritt. Für die vierte Auswahl verfolgt der Prüfer den verknüpften Graphen bis zu den fünf möglichen Zielen. Die übrigen Spalten behalten ihre frühere Obergrenze. Ein zweiter frischer Timer1 kann die vierte Spalte nicht mehr erreichen, da schon der erste vor RETI wenigstens vier der sieben Öffnungen verbraucht.

| Ziel | Pfad | Eigene Takte höchstens |
|---|---|---:|
| 0xe7ba | Zusätzliche E-Auswahl | 183 |
| 0xec12 | Kein aktiver Queue-Eintrag | 237 |
| 0x30efa | Eintrag ohne weitere Bewegung | 310 |
| 0x2d216 | Weiterfahrt im aktiven Eintrag | 349 |
| 0x31486 | Bewegungsenergie erneut aufbauen | 375 |

Für die Weiterfahrt müssen beim ersten regulären Folgeaufruf auf dem bewegten Zweig die Epoche bei 0x314bc ungleich 2 und der Richtungsbesitzer bei 0x31502 gleich 1 sein. Die Tests dürfen auch ganz entfallen, etwa bei leerem aktivem Zeiger. Wird nur die Epoche geprüft, bleiben 375 Takte möglich. Wird allein der Besitzer geprüft, sind es 369. Eine vorangegangene Pause oder Direktfahrt kann einen Wiederanlauf verlangen.

## Wie viel Zeit der Heizfreigabe bleibt

| Vierte Öffnung spätestens | TX höchstens | Erste Vordergrundöffnung spätestens |
|---:|---:|---:|
| 375 | 84 | 456 |
| 375 | 74 | 466 |
| 349 | 84 | 482 |
| 349 | 74 | 492 |
| 310 | 84 | 520 oder weniger wie bisher |

Für die ersten vier Zeilen lässt jeweils ein zusätzlicher Vordergrundtakt vier Phasen bei 0xe7f6 offen. Bei 310 genügt bereits die bisherige Heizgrenze. Diese letzte Zeile verlangt, dass beim ersten Folgeaufruf kein bewegter aktiver Eintrag an 0x314bc ankommt. Sie erlaubt beide Heizungen und den Marker.

Bei 349 und [freiem Marker](solo_tx_marker.md) ergibt sich für den kritischen Fall mit Extruderdienst und zwei empfangenen Bytes bis zur vierten Auswahl **74 + 219 + 492 + 349 + 233 + 2 × 82 = 1.531**. COMPB und Überlauf sind frühestens bei 1.532 möglich. Das ist eine Grenze für diese Reihenfolge. Die übrigen Reihenfolgen prüft das Programm ebenfalls. War das Bett aus, kosten die Erneuerung des Hotends höchstens 492 und das Einschalten des Betts höchstens 465 Takte bei alleiniger Reservierung. Ein vorher ausgeschalteter Zielkanal mit alleiniger Reservierung genügt auch bei 375 und freiem Marker.

Mit zwei aktiven Heizungen und unbekannter Synchronisierung kann die Erneuerung bis zu 516 Takte benötigen. Dafür bleiben die früheren Alternativen wie der Abstand von 521 Takten oder beide Timer0-Flags erst ab 1.596 gültig. Eine allgemeine Aussage über die Häufigkeit oder Vollständigkeit der Empfangsfenster folgt daraus nicht. `releaseProof=False`.
