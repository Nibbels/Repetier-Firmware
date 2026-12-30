# X44 · Timer0 bis zum ersten unterschiedlichen Startbit

**Die vier Hostspuren stimmen bis einschließlich N237 überein.**
Der [Prüfer](wait_rxlastgrid.py) vergleicht 223 Paketintervalle ab
N15 und 4.974 empfangene Bytes einschließlich der 68 früheren
Bytes mit Zeiten und Werten. Bei N237 endet das letzte Byte
bei +23.071.175 relativ zu C = 120.474.342. Der früheste Start
von N238 begrenzt den gemeinsamen Kalender auf +23.146.996.

| Pause | Startbit von N238 | Erstes Byteende |
|---:|---:|---:|
| 0 ms | +23.146.997 | +23.147.637 |
| 200 ms | +26.346.997 | +26.347.637 |
| 275 ms | +27.546.997 | +27.547.637 |
| 500 ms | +31.146.997 | +31.147.637 |

Die Übereinstimmung betrifft die Eingabe. Lesefristen, spätere
Zustände und Abweichungen zwischen den Pausendauern erfordern
zusätzliche Prüfungen.

## Ende des Kalenders

Ab O8742 bei +22.790.810 wird die Überlappung mit
[FLOWGRID](wait_rxflowgrid.md) geprüft. Nach +22.794.969 kommen
86 COMPB mit höchstens 26.834 eigenen Takten und 21 Überläufe mit
1.685 eigenen Takten hinzu. B32453 setzt Temperatur- und
Feature-Bit bei +22.794.970 in höchstens 280 Takten. Die beiden
ADC-Paare B32480/O8749 und B32512/O8757 liegen zwischen den
Paketfenstern und kosten höchstens 575 und 573 Takte. Für N235,
N236 und N237 gelten jeweils 339 Takte für einen COMPB und 350
für ein Paar mit Überlauf.

B32538 bei +23.143.130 ist mit der bedingten Obergrenze von 2.528
Takten noch vor dem ersten Startbit abgeschlossen. Bei O8763
reicht die allgemeine Obergrenze von 16.383 Takten bis
+23.151.257. Für eine Fortsetzung ist dieser mögliche Übertrag
zu berücksichtigen oder durch einen späteren Zustand auszuschließen.

Die [Timer3/5-Ziele](wait_rxflowfg.md) bei +21.297.959 liegen mit
1.571 und 1.597 bereits im nächsten Umlauf. Bis +23.149.524
bleiben noch mindestens 5.186 bzw. 5.242 Schritte zur Gleichheit.
Der frühere Zählerüberlauf ist erst bei +24.074.778 fällig.

Der [gemeinsame Prüfkern](wait_rxfullgrid.md) kontrolliert zwölf
Kombinationen ausgeschlossener Wege im verknüpften Graphen von
Arduino #2995 und mindestens 65 eigene Takte pro COMPB. Alle
vier Referenzfahrten bestätigen die 87 COMPB, 22 Überläufe, beide
ADC-Veröffentlichungen und alle 66 Byteenden. Vom Flag bis RETI
wurden höchstens 779 und 931 Takte beobachtet. Die Rechnung
bleibt an das [ruhige Profil](wait_rxpoll.md), reguläre Timer
und eine warme ADC-Probe gebunden. Keine Hardwarefreigabe.

## Reproduktion

```sh
python3 -B -m unittest joint.wait_rxlastgrid_test joint.wait_rxflowgrid_test
python3 -B joint/wait_rxlastgrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$FLOWGRID" "$FLOWFG" | sha256sum
```

[Tests](wait_rxlastgrid_test.py) und SHA-256 von WAIT_RXLASTGRID samt LF
`b5c155b53d54c863c0613d61a56c897a6713356626ad201e015dbbeff758a7fb`.
