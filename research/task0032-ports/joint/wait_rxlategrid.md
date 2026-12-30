# X44 · Timer0 von B28543 bis vor B28934

**Die erste ADC-Veröffentlichung nach dem Timer3-Umlauf kann
140 zusätzliche Takte erfordern.** Für B28672 reichen damit 633,
mit O7797 zusammen 713 Takte. Das Paar liegt zwischen N80 und
N81. Auf Arduino #2995 ist C gleich 120.474.342 CPU-Takten.

## Wo TOV3 den COMPB-Preis ändert

Der [Prüfer](wait_rxlategrid.py) bindet die
[Heiz- und Fortschrittsfristen](wait_rxlatelease.md) über beide
Timerumläufe. Er überprüft auf dem verknüpften Graphen mit 17.013
Zuständen die Wege von der Auswahl bis einschließlich RETI.

| Ereignis | Zeit ab C | Höchstens eigene Takte |
|---|---:|---:|
| B28543 setzt Temperatur- und Feature-Bit | +6.779.610 | 349 |
| B28640 veröffentlicht vor dem Umlauf | +7.176.922 | 495 |
| Timer3 läuft um | +7.297.562 | |
| Timer5 läuft um | +7.305.242 | |
| O7797 | +7.307.930 | 80 |
| B28672 veröffentlicht nach dem Umlauf | +7.307.994 | 633 |
| B28704 veröffentlicht mit 39er-Zähler | +7.439.066 | 504 |
| B28739 setzt das Feature-Bit | +7.582.426 | 336 |

B28640 ist mit der vorausgesetzten Antwortzeit von 2.528 Takten
bereits vor dem Umlauf zurückgekehrt. Jeder vollständige
Veröffentlichungsweg prüft TOV3 bei `0xde54`. Ohne Veröffentlichung
gibt es keine solche Prüfung in COMPB. Bei gesetztem Flag führt
`0xde56` über `0xd1fa` zur Quittierung vor dem zweiten Test
bei `0xde66`. Dann bleibt das Flag frei. Falls der Vordergrund
bereits quittiert hat, entfällt der Aufruf. Während dieser
Veröffentlichung kann Timer3 kein weiteres Mal umlaufen.

Für B28672 werden beide Fälle im Graphen zugelassen. Ohne
Synchronisierung genügen 493 Takte. Mit der ersten Prüfung kann
der längste Weg 633 Takte kosten. Bis spätestens +7.310.522
ist das Flag frei. Eine bereits laufende Synchronisierung im
Vordergrund erfordert weiterhin die [eigene Prüfung](wait_rxlatefg.md).
Die vier Spuren zeigen je 592 Takte für B28672.

## Fenster für die RX-Fortsetzung

Der Kalender beginnt bei O7764 bei +6.767.258. Der Überlapp mit
dem [Vorgänger](wait_rxpostgrid.md) enthält diesen Überlauf und
B28540 bis B28542. Die 391 hinzugekommenen COMPB kosten zusammen
höchstens 122.996 Takte, die 98 zusätzlichen Überläufe 7.850.
B28934 wird bei +8.381.146 fällig. Die Funktion `calendar(begin,end)`
schließt beide Randzeiten ein. Frühere Reste sind gesondert anzusetzen.

Für die folgenden Werte gelten höchstens 1.917 Takte ab COMPB-Flag
und 2.109 ab Überlauf bis zur Rückkehr. Ab dem ersten wartenden
Byte kann die letzte RX-Auswahl höchstens 1.886 Takte später
benötigt werden. Damit bleiben 3.995 Takte mögliche Flagdifferenz,
weniger als die 4.032 bis zur nächsten anderen Paarung.
Die vier Spuren bestätigen je 22 Byteenden im Abstand 640.

| Empfang | Einzeldienst höchstens | COMPB mit Überlauf höchstens |
|---|---:|---:|
| N77 bis N82 | 339 | 350 |
| N83 | 345 | 350 |
| N85 bei B28800 | 496 | 576 |
| N89 bei B28896 | 498 | 578 |
| N84, N86 bis N88, N90 | 339 | 350 |

Die Tabelle setzt das [reguläre Raster](wait_rxthermal20.md),
die warme ADC-Probe und das ruhige Profil ohne Eingriff,
Heizfehler oder Stopp voraus. Sie enthält keine eigenständige
Lesefristprüfung und keine Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und den
beiden markierten Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxlategrid_test joint.wait_rxlatelease_test
python3 -B joint/wait_rxlategrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$POSTGRID" "$LATELEASE" | sha256sum
```

Die [Tests](wait_rxlategrid_test.py) verwerfen unter anderem
Gleichstand am Umlauf und prüfen die beiden schwersten Paare.
SHA-256 von WAIT_RXLATEGRID mit LF
`9c5162a3756bcded2e51dbeabf2ddf43309f8914e1a7ee22eb078b4f2850435b`.
