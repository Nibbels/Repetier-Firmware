# X44 · Timer0 von N238 bis N273 in vier Pausenspuren

**Ein gemeinsamer Timer0-Kalender reicht für alle vier
Eingabefolgen.** Der [Prüfer](wait_rxforkgrid.py) ordnet die
760 verbleibenden Bytes je Spur den eigenen Zeitfenstern zu.
Die Preise gelten unter dem [ruhigen Profil](wait_rxpoll.md),
regulären Timern, warmer ADC-Probe und den jeweils geprüften
Verlängerungsfolgen. Alle Zeiten sind CPU-Takte relativ zu
C = 120.474.342 im Arduino-Bau #2995.

| Pause | Erste ununterbrochene Folge | Bytes | Folgen insgesamt | Ende samt Nachlauf |
|---:|---|---:|---:|---:|
| 0 ms | N238 | 22 | 36 | +26.926.239 |
| 200 ms | N238 bis N243 | 132 | 31 | +28.998.005 |
| 275 ms | N238 bis N243 | 132 | 31 | +29.544.195 |
| 500 ms | N238 bis N244 | 154 | 30 | +33.040.164 |

Nach dem [gemeinsamen Eingang](wait_rxlastgrid.md) beträgt der
Abstand der Byteenden innerhalb jeder Folge 640 Takte. Das nächste
Startbit darf mit dem vorherigen Byteende zusammenfallen. In diesem
Fall bleibt die Folge offen. An diesen Paketgrenzen setzt der
Prüfer keinen leeren FIFO voraus. N238 bis N270 enthalten je 22
Bytes, N271 und N272 je zehn und N273 vierzehn.

## Timer0 und TOV3

Der Kalender beginnt bei O8763 um +23.134.874 und übernimmt auch
B32536 bis B32538 aus LASTGRID. Die folgende Tabelle zählt nur
neue Dienste nach +23.146.996.

| Pause | Letzter COMPB | Letzter Überlauf | Eigene Takte COMPB höchstens | Eigene Takte Überlauf |
|---:|---|---|---:|---:|
| 0 ms | B33461 | O8994 | 289.608 | 18.505 |
| 200 ms | B33967 | O9120 | 448.414 | 28.600 |
| 275 ms | B34100 | O9154 | 490.058 | 31.325 |
| 500 ms | B34954 | O9367 | 758.029 | 48.390 |

B32736 ist mit der bedingten Obergrenze von 2.528 Takten vor
dem Timer3-Umlauf bei +24.074.778 erledigt. B32768 folgt bei
+24.085.210. Die [bereits geprüfte TOV3-Behandlung](wait_rxlategrid.md)
kostet für die erste ADC-Veröffentlichung nach diesem Umlauf
höchstens 140 zusätzliche Takte. Für B32768 ergeben sich 633 und
mit O8821 zusammen 713. Alle vier Spuren zeigen 592 eigene Takte
für B32768. Der verknüpfte Graph mit 17.013 Zuständen deckt 27
Kombinationen ausgeschlossener Wege ab. Die Prüfung kontrolliert
jede der 2.419 COMPB-Positionen gegen die zugehörigen Graphwege.

Für die Fensterpreise gelten höchstens 1.917 Takte vom COMPB-Flag
und 2.109 vom Überlauf bis zur Rückkehr. Bei höchstens 1.886 Takten
bis zur letzten benötigten RX-Auswahl können nur B und O mit
64 Takten Abstand gemeinsam belasten. B32768 liegt außerhalb aller
dieser Fenster. Die höchsten Einzel- und Paarpreise betragen 498
und 578 Takte. Bei kurzen Folgen kann ein passendes Paar ganz
fehlen. Dann enthält der Eintrag für das Paar `null`.
Für N238 ohne Pause verlangt die Anwendung dieser Preise eine
eigene Schranke für O8763 oder einen späteren überprüften Zustand.

## Timer3 und Timer5

Der Prüfer übernimmt die [Zielwerte aus LASTFG](wait_rxlastfg.md)
bei +22.859.835. Für jede Spur prüft er die Masken und Schreibzeiten
von Timer3 und die unabhängigen Timer5-Aufzeichnungen. Die
[Modulo-Rechnung](wait_rxlatelease.md) setzt jede Gleichheit auf
die fortlaufende Prescaler-Zeitachse. Von jeder letzten
Verlängerung bis zur nächsten oder zum Ende einschließlich weiterer
16.383 Takte wird der Abstand zur ersten unzulässigen Zählerstellung
berechnet.

| Pause | Kleinster Timer3-Abstand | Kleinster Timer5-Abstand |
|---:|---:|---:|
| 0 ms | 1.552.641 | 1.553.059 |
| 200 ms | 1.582.773 | 1.583.022 |
| 275 ms | 1.534.630 | 1.532.502 |
| 500 ms | 1.589.023 | 1.586.784 |

Die Abstände gelten für die in den Eingaben belegten
Verlängerungszeitpunkte ab der letzten Verlängerung vor dem
Einstieg. Andere Zeitlagen, die rechtzeitige Ausführung des
Vordergrunds, Timer1, die RX-Lesefristen und die Ringbelegung
bleiben separat zu prüfen. Aus den langen Folgen allein folgt
kein Pufferüberlauf. Die Hardware bleibt gesperrt.

## Reproduktion

```sh
python3 -B -m unittest joint.wait_rxforkgrid_test joint.wait_rxlastgrid_test
python3 -B joint/wait_rxforkgrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$W/joined8" "$LASTGRID" "$LASTFG" | sha256sum
```

Die [Tests](wait_rxforkgrid_test.py) prüfen auch den letzten
zulässigen Takt vor der Timer3-Grenze, einen anderen Umlauf,
abweichende Bytezeiten und ein falsches Ende bei N272.
SHA-256 von WAIT_RXFORKGRID samt LF ist
`b4cb76969b7548b6634bcd0f35631cd9524a2a1d64f53ae70003378bad6d1521`.
