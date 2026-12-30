# X44 · Gemeinsame Lesefristen von N188 bis N202

**4.136 V2-Bytes je Referenzfahrt.** Auf den
[vorigen Abschnitt](wait_rxfullspan.md) folgen 15 Pakete mit
[77 Schritten](wait_rxrisex.md), [zwei Temperaturterminen](wait_rxrisegrid.md)
und [einem zusätzlichen Zustand](wait_rxrisecut.md) nach X5579.

Die Grenzen im [Prüfer](wait_rxrisespan.py) gelten auf Arduino #2995
für die gebundenen Zustände und Zeitlagen. Die drei Ränge zählen
ab dem ersten Byteende einer Wartezeit. Die Messwerte zählen ab
dem jeweils eigenen Byteende. Einheit ist ein CPU-Takt.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N188 | 1.258 | 1.615 | 1.754 | 237 |
| N189 | 1.090 | 1.348 | 1.487 | 340 |
| N190 | 1.025 | 1.283 | 1.422 | 226 |
| N191 | 1.031 | 1.289 | 1.428 | 329 |
| N192 | 1.025 | 1.283 | 1.422 | 495 |
| N193 | 1.025 | 1.283 | 1.422 | 573 |
| N194 | 1.165 | 1.423 | 1.562 | 445 |
| N195 | 1.025 | 1.283 | 1.422 | 288 |
| N196 | 1.251 | 1.509 | 1.648 | 598 |
| N197 | 1.250 | 1.710 | 1.794 | 366 |
| N198 | 1.025 | 1.283 | 1.422 | 251 |
| N199 | 1.025 | 1.283 | 1.422 | 358 |
| N200 | 1.025 | 1.283 | 1.422 | 525 |
| N201 | 1.025 | 1.283 | 1.422 | 492 |
| N202 | 1.272 | 1.508 | 1.647 | 257 |

* Bei N188 erlaubt der [Vordergrund](wait_rxrisefg.md) auch
  eine dritte Druckprobe. Vom ersten Byteende bis zum Termin
  B31280 sind es 4.110 Takte. Der [Lastvergleich](wait_rxrisehot.md)
  lässt mindestens 21 Takte bis zur Frist der ersten Lesung.
* N194 beginnt mit ausstehendem Abschalten nach X5479. Der
  Vergleich liegt 1.426 Takte nach dem ersten Byteende. Spätestens
  nach 1.426 + 900 + 145 = 2.471 Takten ist OFF beendet.
  Bis einschließlich Byte vier kann eine Wartezeit davon betroffen
  sein. Die Rechnung mit OFF reicht deshalb bis Byte sechs und
  deckt alle drei Ränge ab. Die Prüfung ohne OFF umfasst das
  ganze Paket. Es gibt keine neue E-Buchung in diesem Fenster.
* Die [fünfte Korrektur](wait_rxfullz.md) liegt nach N196.
  Bei N197 ist am zusätzlichen Schnitt das dritte Byte bereits
  42 Takte alt. Der Prüfer belastet dafür noch den ersten Teil
  und weist vor dem vierten Byte das Ende des RX-Dienstes nach.
  Damit wird auch das ADC-Paar B31520 und O8509 berücksichtigt.
* Die knappste erste Lesung ist N202 mit sieben Takten Reserve.
  Nach dem letzten Byteende bei +19.500.787 beginnt N203 bei
  +19.587.755 kurz vor B31671.

## Wiederholung

Die Dateien sind lokale Ergebniszeilen mit LF. An die Stelle des
Abbildverzeichnisses können die sechs Boot-Eingaben treten.

```sh
python3 -B -m unittest joint.wait_rxrisespan_test joint.wait_rxrisehot_test
python3 -B -m joint.wait_rxrisespan observe4 fullspan27.out fg27-risecut.out mot27-risex.out cal25-risegrid.out fg27-risefg.out clk21-braketx.out snap27
```

SHA-256 von `WAIT_RXRISESPAN` samt LF
`95d828cb9190707f2ce93475f265a47411553c8c8af92c73ca5e1c2ea72ea138`.
