# X44 · Vier Empfangsfenster während der Beschleunigung bei 275 ms

**Die 88 Bytes von N251, N252, N258 und N259 halten die
bedingten gemeinsamen Grenzen ein.** Bei N259 verbleiben 56 Takte
bis zur ersten Lesefrist von 1.279. Die beiden weiteren Fristen
betragen je 1.919 Takte ab Beginn des Warteabschnitts. Der
[Prüfer](wait_rxforkriserx.py) betrachtet alle 252 Kombinationen
von Anfang und Rang. Der Vergleich mit den aufgezeichneten
Lesungen erfolgt anschließend. Zeiten in CPU-Takten auf
Arduino #2995, C = 120.474.342.

| Paket | Erste Lesung | Zweite | Dritte | Größtes gemessenes Bytealter |
|---|---:|---:|---:|---:|
| N251 | 1.081 | 1.290 | 1.429 | 208 |
| N252 | 861 | 1.074 | 1.213 | 297 |
| N258 | 1.081 | 1.294 | 1.433 | 358 |
| N259 | 1.223 | 1.362 | 1.433 | 256 |

## Ausstehender Dienst bei N259

B33864 ist bei +28.574.426 fällig. Beim [Eintritt](wait_rxforkfgspan.md)
+28.574.590 ist dieses Flag noch gesetzt. Der vorige A-Dienst ist
beendet. Mit 84 Takten für einen UART-Rest, 176 bis zur
Vordergrundöffnung und 270 für B endet der Dienst bis +28.575.120.
Das sind höchstens 694 Takte ab Flag und noch 1.314 Takte bis zum
ersten Byteende. Auch der nächste Timer1, Überlauf und B liegen
später. Erst nach dieser Rechnung kann das alte B aus dem
Kalender für die anschließenden Wartezeiten entfallen.

## Trennung von Timer1 und COMPA

Die [Maschinenpfade für sieben Schritte](wait_rxforkrise.md)
und die enge Vordergrundkurve mit sechs zusätzlichen Takten
liefern bei zugelassenem altem und frischem Timer1 höchstens
900 Takte bis zur A-Auswahl, 1.218 bis zum Ende von B und 1.303
bis zum Ende des Überlaufs. In jedem Paket ist höchstens eine
neue E-Folge möglich. Zwischen Pulsauswahl und erneutem A-Flag
liegen mindestens 2.553 Takte. Für alle Ranggrenzen gilt auch
bei einem angeschnittenen Puls 1.919 − 33 + 231 < 2.470.
Daher genügt ein A-Dienst pro Wartezeit.

Bei N251 und N258 bucht jeweils der letzte betrachtete Timer1 den
höheren Vorhalt. Bei N259 endet die TCNT0-Probe des Grundpulses
vor dem TCNT1-Anker. Für Puls und Abschaltung ab Probe genügen
[4.693 Takte](wait_rxforkmovetime.md). Bis zum nächsten Flag
bleiben mindestens 8.122 − 4 − 4.693 = 3.425 Takte. Bei N252
bleibt COMPA ausgeschaltet.

| Paket | Timer1 ab Auswahl bis RETI | Kleinster Flagabstand | Reserve für höchstens einen Timer1 pro Wartezeit | Reserve bis zum ausgeschlossenen Schritt |
|---|---:|---:|---:|---:|
| N251 | 5.808 | 11.746 | 3.531 | 6.109 |
| N252 | 5.348 | 7.874 | 119 | 5.939 |
| N258 | 5.781 | 11.746 | 3.558 | 9.054 |
| N259 | 5.831 | 8.250 | 12 | 5.175 |

Für den Timer1-Anlauf sind 521 Takte angesetzt. Die Rechnung
über 6.000 Takte berücksichtigt den gesamten Eigenaufwand, die
[UART- und Timer0-Dienste](wait_rxsettle.py) und gegebenenfalls
sowohl Puls als auch OFF. Selbst bei N259 gilt noch
521 + 5.831 + 1.886 = 8.238 < 8.250. Die zwölf Takte sind die
Reserve der Trennungsbedingung. Die letzte Spalte misst den
Abstand zwischen dem Ende samt 1.919 Takten Nachlauf und dem
ersten ausgeschlossenen Timer1-Flag.

Die Rechnung bleibt an das [Timer0-Raster](wait_rxforkgrid.md),
die [Z-Zuordnung](wait_rxforkz.md), die Zeitlage der Eingänge,
die TX-Grenze und das reguläre Bewegungsprofil gebunden. Die
Hardwareabnahme bleibt offen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkriserx_test
python3 -B -m joint.wait_rxforkriserx "$W/observe4" "$FORKRISE" "$FORKFGSPAN" "$FORKMODES" "$FORKGRID" "$BRAKETX"
```

SHA-256 von `WAIT_RXFORKRISERX` einschließlich LF
`d3991bd1c38137250e34782d65c11d692b89401003151cf2d9d586040fa691b3`.
