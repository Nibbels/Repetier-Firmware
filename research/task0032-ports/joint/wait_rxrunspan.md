# X44 · Gemeinsame Lesefristen von N203 bis N218

**4.488 V2-Bytes je Referenzfahrt** einschließlich der
[4.136 vor N203](wait_rxrisespan.md). Der Nachweis verbindet
[die Eingänge](wait_rxruncut.md), [Timer0](wait_rxrungrid.md),
[Timer1](wait_rxrunx.md) und [den Vordergrund](wait_rxrunfg.md).

Die Grenzen im [Prüfer](wait_rxrunspan.py) gelten auf Arduino #2995
für die gebundenen Zustände und Zeitlagen. Die drei Ränge zählen
ab dem ersten Byteende einer Wartezeit. Die Messwerte zählen ab
dem jeweils eigenen Byteende. Einheit ist ein CPU-Takt.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N203 | 1.224 | 1.481 | 1.620 | 406 |
| N204 | 1.047 | 1.283 | 1.422 | 373 |
| N205 | 1.238 | 1.485 | 1.569 | 260 |
| N206 | 1.025 | 1.283 | 1.422 | 355 |
| N207 | 1.253 | 1.511 | 1.650 | 769 |
| N208 | 1.025 | 1.283 | 1.422 | 149 |
| N209 | 1.090 | 1.348 | 1.487 | 352 |
| N210 | 1.025 | 1.283 | 1.422 | 303 |
| N211 | 1.013 | 1.554 | 1.638 | 393 |
| N212 | 1.250 | 1.508 | 1.647 | 689 |
| N213 | 1.025 | 1.283 | 1.422 | 491 |
| N214 | 1.159 | 1.417 | 1.556 | 215 |
| N215 | 1.031 | 1.289 | 1.428 | 220 |
| N216 | 1.025 | 1.283 | 1.422 | 350 |
| N217 | 1.025 | 1.283 | 1.422 | 191 |
| N218 | 1.025 | 1.283 | 1.422 | 473 |

* Bei N203 fällt B31671 in das Fenster. Auch mit der längeren
  Schleife für das abgeschaltete Bett bleiben mindestens 55 Takte.
  Bei N205 wird die [dreifache Verdrängung](wait_rxleveltail.md)
  durch OFF, B31728 und O8561 berücksichtigt.
* X5913 wechselt innerhalb N208 in die Beschleunigung. Die
  Buchungen X5914 und X5915 liegen zwischen den geprüften Fenstern.
  Die Rechnung setzt ihren Abschluss beim Eintritt in N209 voraus.
* Der [Z-Auftrag von B31875](wait_rxfullz.md) ist bei N211 offen.
  Nach X6003 bei +20.440.752 ist das alte Ziel −5 noch erreicht.
  Nach X6004 bei +20.447.089 sind Soll und Ist −6. Damit trägt
  der Linienwechsel den Z-Schritt. Ein bei der Prüfung schon
  fälliger Timer1 hätte den Schritt verschoben und widerspräche
  diesem zweiten Zustand. Erst X6005 bucht den E-Puls.
* Das frühe O8598 liegt 1.795 Takte vor dem ersten Byteende.
  Selbst mit allen Pfaden endet es spätestens nach 1.297 Takten.
  O8599 liegt 1.149 Takte nach dem letzten Byteende. Für die
  Auswahl der ersten Lesung dieses Bytes reichen 786 Takte.
  Die höheren Ränge enthalten den späten Überlauf und B31880.

Nach N218 bei +21.173.875 beginnt N219 bei +21.314.495.

## Wiederholung

Die Dateien sind lokale Ergebniszeilen mit LF. An die Stelle des
Abbildverzeichnisses können die sechs Boot-Eingaben treten.

```sh
python3 -B -m unittest joint.wait_rxrunspan_test
python3 -B -m joint.wait_rxrunspan observe4 risespan27.out fg27-runcut.out mot27-runx.out cal25-rungrid.out fg27-runfg.out clk21-braketx.out snap27
```

SHA-256 von `WAIT_RXRUNSPAN` samt LF
`6fddd338313ab66f2ba5b526fcdbfec1d88ff5dda43854b4996a8943bf50e668`.
