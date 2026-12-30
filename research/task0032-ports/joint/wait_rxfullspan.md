# X44 · Gemeinsame Lesefristen von N176 bis N187

**3.806 V2-Bytes je Referenzfahrt** einschließlich der
[3.542 vor N176](wait_rxnexttailspan.md). Die Queue hat an den
[zwölf Eingängen](wait_rxfullcut.md) jeweils 40 belegte Plätze.
[Timer1](wait_rxfullx.md), [Timer0](wait_rxfullgrid.md) und
[Vordergrund](wait_rxfullfg.md) sind über Prüfsummen gebunden.

Die Grenzen im [Prüfer](wait_rxfullspan.py) gelten auf Arduino #2995
für die gebundenen Zustände und Zeitlagen. Die drei Ränge zählen
ab dem ersten Byteende einer Wartezeit. Die Messwerte zählen ab
dem jeweils eigenen Byteende. Einheit ist ein CPU-Takt.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N176 | 1.159 | 1.417 | 1.556 | 424 |
| N177 | 1.159 | 1.417 | 1.487 | 404 |
| N178 | 1.248 | 1.506 | 1.645 | 516 |
| N179 | 1.253 | 1.511 | 1.650 | 590 |
| N180 | 1.031 | 1.289 | 1.428 | 411 |
| N181 | 1.159 | 1.417 | 1.487 | 504 |
| N182 | 1.025 | 1.283 | 1.422 | 457 |
| N183 | 1.025 | 1.417 | 1.556 | 479 |
| N184 | 1.025 | 1.283 | 1.422 | 362 |
| N185 | 1.166 | 1.554 | 1.638 | 509 |
| N186 | 1.025 | 1.283 | 1.422 | 394 |
| N187 | 1.227 | 1.485 | 1.624 | 410 |

**N185.** Nach B31187 ist die [Korrektur](wait_rxfullz.md) offen.
Nach X5202 bei +17.623.682 stehen beide Z-Werte noch auf −3.
Nach X5203 bei +17.628.506 stehen beide auf −4. Der Impuls
beginnt bei +17.627.674 und dauert 84 Takte. Für dieses Fenster
sind die beiden buchenden Pfade mit Z-Schritt und die übrigen
Schritte ohne Korrektur anzusetzen. Die spätere Beobachtung
enthält noch ein ungelesenes Byte. Der Prüfer trennt dort keine
Wartezeit auf.

Vor Byte 22 ist der letzte frühere B-Dienst beendet. Mit dem
Z-Pfad liegt die Auswahl der ersten Lesung höchstens
84 + 231 + 477 = 792 Takte nach dem Byteende. O8427 folgt nach
808, B31192 nach 872 Takten. Damit entfallen beide nur für die
erste Lesung. Für die höheren Ränge gehen vorsichtshalber
339 + 80 Takte ein. Die engste erste Lesung des Abschnitts ist
N179 mit 26 Takten Reserve.

N187 endet bei +17.873.620. Das erste Byte von N188 endet
bei +17.986.252, nur 14 Takte vor B31279.

## Wiederholung

Die Dateien sind lokale Ergebniszeilen mit LF. An die Stelle des
Abbildverzeichnisses können die sechs Boot-Eingaben treten.

```sh
python3 -B -m unittest joint.wait_rxfullspan_test joint.wait_rxfullz_test joint.wait_rxtailspan_test
python3 -B -m joint.wait_rxfullspan observe4 nexttailspan26.out fg27-fullcut.out mot27-fullx.out cal25-fullgrid.out fg27-fullfg.out clk21-braketx.out snap27
```

SHA-256 von `WAIT_RXFULLSPAN` samt LF
`5800793290910add8b029fb25c761ceed4ce1eb8317640abd104000437016048`.
