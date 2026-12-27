# Solo · Wie viel Bewegung steckt vor N238 im Puffer?

Bei **275 ms Sendepause** steht N238 bereits **390.925 Takte vor der Freigabe von N237** als Bewegung bereit. Trotzdem liegen zwischen den beiden X-Flanken am Übergang 49.214 Takte. Das entspricht 3,076 ms bei 16 MHz. Die Queue läuft erst im Versuch mit 500 ms Pause leer.

## Bewegungsreserve ab dem frühesten Sendebeginn

Bei Takt 143.621.339 sind in allen sechs [Fahrten](solo_endpoint_print.md) 6.792 X-Flanken des Druckabschnitts erfolgt. Die 40 veröffentlichten Plätze reichen von N192 bis N232. N223 nutzt den Platz von N222 mit. Von N192 bleiben fünf X-Schritte, bis einschließlich N232 insgesamt 1.224. N233 bis N237 sind bereits empfangen, ihre weiteren 152 Schritte stehen noch außerhalb der Bewegungsqueue. Das letzte eingetroffene Paket und das Ende der veröffentlichten Bewegung sind also getrennt zu zählen.

Die X-Spalten zählen alle verbleibenden steigenden Flanken bis einschließlich N237. Der Vorlauf misst den Abstand von der Veröffentlichung des Bewegungsplatzes N238 bis zur Freigabe von N237. Bei negativem Vorlauf ist N237 bereits abgeschlossen. Die letzte Spalte reicht von der letzten X-Flanke von N237 bis zur ersten von N238. Alle Zeiten in Takten.

| Sendepause | Plätze beim Sendestart | X beim Start | X bei Veröffentlichung | Start bis Veröffentlichung | Vorlauf | X-Abstand |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 40 | 1.376 | 1.204 | 592.366 | 4.113.801 | 4.170 |
| 1.986.084 | 25 | 792 | 764 | 98.552 | 2.619.217 | 4.118 |
| 3.200.000 | 15 | 435 | 408 | 95.166 | 1.400.882 | 4.093 |
| 3.690.019 | 10 | 291 | 259 | 110.476 | 899.392 | 4.645 |
| 4.400.000 | 3 | 82 | 55 | 104.698 | 390.925 | 49.214 |
| 8.000.000 | 0 | 0 | 0 | 58.429 | −3.169.365 | 3.618.019 |

## Das Zeitfenster für den Übergang

Die beiden vorderen Plätze sind für Timer1 geschützt. Für eine Verbindung mit N237 benötigt `MotionPlanner::updateLookahead` mindestens drei veröffentlichte Plätze bei der Auswahl des Vorgängers und erneut bei der Übernahme der Endgeschwindigkeit.

Bei 275 ms, jeweils ab Sendebeginn von N238, liest die Firmware das letzte Byte nach 14.114 Takten und beginnt den Befehl nach 36.728 Takten bei drei Plätzen. Nach 78.835 Takten gibt Timer1 N235 frei. Damit bleiben nur N236 und N237. Zwischen Befehlsbeginn und dieser Freigabe liegen 42.107 Takte, davon 13.873 im Hauptprogramm, 18.900 in Timer1 selbst und 9.334 in weiteren Interrupts. Bis zur Veröffentlichung folgen noch 25.863 Takte, davon 6.788 im Hauptprogramm.

Die erste Prüfung bei `0x170ee` erfolgt nach **104.340 Takten**. Der Registervergleich und der Sprung zu `0x171f4` bestätigen unmittelbar die Ablehnung bei zwei Plätzen. N235 ist schon seit 25.505 Takten ausgeschieden. Für den Weg vom Befehlsbeginn bis zu dieser ersten Prüfung benötigt der Hauptablauf 20.303 eigene Takte, davon 6.430 erst nach der Freigabe. Die zweite Prüfung bei `0x175e4` entfällt. Bei Veröffentlichung 358 Takte später steigt die Belegung auf drei. `MoveQueue::extendLookahead` verlangt mindestens vier und einen bereits offenen Übergang. Der Auslauf von N237 und der Anlauf von N238 bleiben bei null.

In den vier kürzeren Pausen durchläuft die Firmware beide Prüfungen und setzt die Endrate von N237 auf 3.703 Schritte/s. Beide Prüfungen sehen jeweils 39, 25, 14 und 9 Plätze in der Reihenfolge der Tabelle. Bis zur zweiten Prüfung vergehen ab Befehlsbeginn jeweils 30.766, 25.771, 25.771 und 27.158 Takte des Hauptprogramms. Bei 500 ms liegen vor N238 vier Warteplätze für den Wiederanlauf. Die Belegung allein genügt dort nicht, weil der vorangehende Platz keine Bewegung ist.

Für die Diagnose der Hostversorgung zählt daher auch, ob der Hauptablauf den Übergang rechtzeitig festlegen kann. Der Zeitvorrat bis zum letzten Schritt enthält bereits die Wirkung des Abbremsens. Aus diesen sechs Verläufen lässt sich keine allgemein zulässige Sendepause ableiten.

## Wiederholung

[Die Eingänge für #2995 und die sechs RX-Verläufe](solo_rx_windows.md) einschließlich `rx/peaks` vorbereiten. Der [Beobachter](solo_queue_probe.py) verlangt für jede Abzweigung eine bytegleiche vollständige Ursprungsspur gemäß SHA-256 und schreibt die zusätzlichen Beobachtungen getrennt. Die [Auswertung](solo_queue_reserve.py) verknüpft Veröffentlichungen und Freigaben in FIFO-Reihenfolge, prüft die tatsächliche X-Position bei jeder Freigabe einschließlich Wiederholungen und Warteplätzen und ordnet die Unterbrechungen ohne Doppelzählung zu. Vier Veränderungen je Lauf an Belegung, Registerwert, Takt und Sprungziel müssen erkannt werden. Aktive Assertions verwenden.

```sh
set -eu
pypy3 -B "$R/solo_queue_probe.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$rx/queue"
python3 -B "$R/solo_queue_reserve.py" "$rx" "$rx/queue"
```
