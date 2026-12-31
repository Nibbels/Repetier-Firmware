# X44 · Erste Folgen ohne Pause und nach 200 ms

**Die gemeinsame Rechnung braucht in keiner der beiden Folgen
einen weiteren beobachteten leeren FIFO.** Der [Prüfer](wait_rxforklevel.py)
berechnet die bedingten Lesefristen auf Arduino #2995 vom
[jeweiligen Anfang](wait_rxforkcut.md) bis einschließlich
1.919 Takte nach dem letzten Byte. Er verwendet die
[Timer1-Pfade](wait_rxforkmove.md), die enge Vordergrundkurve
und die reguläre Timerfolge. Die Abstände der A-Dienste,
Timer1-Programmierung und Anwendbarkeit der Vordergrundkurve
sind getrennt nachzuweisen. Die Zeiten sind CPU-Takte.

| Pause | Pakete | Bytes | Erste | Zweite | Dritte | Größtes gemessenes Bytealter |
|---:|---|---:|---:|---:|---:|---:|
| 0 ms | N238 | 22 | 1.025 | 1.283 | 1.422 | 192 |
| 200 ms | N238–243 | 132 | 1.238 | 1.485 | 1.569 | 545 |

In der ersten Fahrt fällt die Übergabe X6797 noch in den
möglichen Nachlauf. Es gibt keine E-Buchung. X6798 ist erst
ab +23.164.778 möglich. Das Ende samt Nachlauf ist +23.162.996.
Alle absoluten Zeiten zählen ab C = 120.474.342.

## Drei getrennte Buchungen

Nach 200 ms liegt das erste Timer1-Flag 584 Takte vor dem
ersten Byteende. Die zweite Verwendung von Eintrag 221 endet
bei X7741. Bis zum Ende der Folge gibt es keine weitere Übergabe.
Für die TCNT0-Proben in X7742, X7749 und X7757 ergeben sich
+26.373.180, +26.395.692 und +26.421.404 als Untergrenzen.
X7761 ist frühestens bei +26.433.789 möglich, 393 Takte
nach dem Ende des Nachlaufs.

Der [durchgehende Empfang](wait_rxforktrain.md) umfasst 15
mögliche Warteanfänge mit Abschaltung und gleichzeitig beiden
Timer0-Diensten. Die Paare B33328/O8961, B33332/O8962,
B33336/O8963 und B33340/O8964 kosten jeweils 350 Takte.
Der vorherige B-Dienst kostet höchstens 339. Für die
[Dreifachverdrängung](wait_rxleveltail.md) verbleiben höchstens
833 eigene Takte nach der ersten Öffnung des buchenden Timer1.
Die Rechnung über 1.480 mögliche Abstände schließt seine
kritische Rückkehr mit mindestens 72 Takten Reserve aus.
Damit reichen für die erste Lesung 84 + 626 + 350 + 145 + 33 =
1.238 Takte. Für Folgelesungen bleiben die uneingeschränkten
Öffnungskosten erhalten.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforklevel_test joint.wait_rxforktrain_test
python3 -B -m joint.wait_rxforklevel observe4 mot30-forkmove.out forkcut28.out cal28-forkgrid.out fg30-quiet.out clk21-braketx.out
```

SHA-256 von `WAIT_RXFORKLEVEL` mit LF
`60b87be299cde9cdece0d831402cd9e9c400bdb5ac69b20ba49c566760f0e5ca`.
