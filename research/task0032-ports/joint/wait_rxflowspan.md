# X44 · Gemeinsame Lesefristen von N219 bis N234

**4.840 V2-Bytes je Referenzfahrt.** Nach
[N218](wait_rxrunspan.md) bleiben Rate und Vorhalt in den
[91 Timer1-Schritten](wait_rxflowx.md) gleich. Die Nachweise
für [Eingänge](wait_rxflowcut.md), [Kalender](wait_rxflowgrid.md)
und [Vordergrund](wait_rxflowfg.md) sind über Prüfsummen gebunden.

Die Grenzen im [Prüfer](wait_rxflowspan.py) gelten auf Arduino #2995
für die gebundenen Zustände und Zeitlagen. Die drei Ränge zählen
ab dem ersten Byteende einer Wartezeit. Die Messwerte zählen ab
dem jeweils eigenen Byteende. Einheit ist ein CPU-Takt.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N219 | 1.025 | 1.283 | 1.422 | 381 |
| N220 | 1.025 | 1.283 | 1.422 | 298 |
| N221 | 1.244 | 1.491 | 1.575 | 420 |
| N222 | 1.275 | 1.511 | 1.650 | 731 |
| N223 | 1.013 | 1.096 | 1.354 | 172 |
| N224 | 1.238 | 1.485 | 1.569 | 470 |
| N225 | 1.238 | 1.485 | 1.569 | 483 |
| N226 | 1.025 | 1.283 | 1.422 | 245 |
| N227 | 1.272 | 1.710 | 1.647 | 470 |
| N228 | 1.090 | 1.348 | 1.487 | 258 |
| N229 | 1.025 | 1.283 | 1.422 | 256 |
| N230 | 1.159 | 1.417 | 1.556 | 431 |
| N231 | 1.025 | 1.283 | 1.422 | 214 |
| N232 | 1.025 | 1.283 | 1.354 | 432 |
| N233 | 1.159 | 1.417 | 1.556 | 536 |
| N234 | 1.238 | 1.485 | 1.569 | 463 |

* Bei N221, N224, N225 und N234 berücksichtigt der Prüfer
  [OFF zusammen mit B und Überlauf](wait_rxleveltail.md).
  In N225 und N234 wird der ältere von zwei Überläufen erst
  nach der vollständigen Laufzeitrechnung ausgeschlossen.
* Bei N222 liegt das ADC-Paar B32160 und O8669 im Bereich
  des möglichen E-Pulses bei X6341. Die erste Lesung kostet
  höchstens 84 + 33 + 231 + 349 + 578 = 1.275 Takte. **Vier Takte
  Reserve** sind hier die kleinste nachgewiesene Differenz.
* Bei N223 ist OFF vor dem ersten Byteende erledigt. Die
  [Z-Korrektur](wait_rxfullz.md) nach B32187 liegt zwischen
  N223 und N224. Bei N233 bleibt das ältere OFF bis höchstens
  1.792 Takte nach dem ersten Byteende möglich. Der Prüfer
  rechnet die ersten fünf Bytes mit diesem Zusatz und das
  vollständige Paket auch ohne ihn.

N234 endet bei +22.759.254. N235 beginnt bei +22.876.310.

## Wiederholung

Die Dateien sind lokale Ergebniszeilen mit LF. An die Stelle des
Abbildverzeichnisses können die sechs Boot-Eingaben treten.

```sh
python3 -B -m unittest joint.wait_rxflowspan_test
python3 -B -m joint.wait_rxflowspan observe4 runspan27.out fg27-flowcut.out mot27-flowx.out cal25-flowgrid.out fg27-flowfg.out clk21-braketx.out snap27
```

SHA-256 von `WAIT_RXFLOWSPAN` samt LF
`a054adb6d20b7bdae160aac9625439f3543ff088ed55d941459beedc56463521`.
