# X44 · Gemeinsame Lesefristen von N159 bis N175

**Die 374 zusätzlichen V2-Bytes bringen die bedingte Abdeckung
auf 3.542 je Referenzfahrt.** Alle vier Fahrten haben hier noch
denselben Präfix. Es gelten die Annahmen des [Vorgängers](wait_rxtailspan.md)
auf Arduino #2995. Im [Prüfer](wait_rxnexttailspan.py) sind die
[17 Eingänge](wait_rxnexttailcut.md), [81 Schritte](wait_rxnexttailx.md),
[Timer0-Termine](wait_rxnexttailgrid.md) und
[Vordergrundkosten](wait_rxnexttailfg.md) über Prüfsummen gebunden.

Die Schranken zählen ab dem ersten Byteende der Wartezeit, die
Messwerte ab dem jeweils eigenen Byteende. Einheit ist ein CPU-Takt.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N159 | 1.090 | 1.348 | 1.487 | 591 |
| N160 | 1.238 | 1.485 | 1.569 | 446 |
| N161 | 1.159 | 1.417 | 1.556 | 424 |
| N162 | 1.013 | 1.096 | 1.354 | 323 |
| N163 | 1.025 | 1.283 | 1.422 | 217 |
| N164 | 1.025 | 1.283 | 1.422 | 280 |
| N165 | 1.159 | 1.417 | 1.556 | 722 |
| N166 | 1.250 | 1.508 | 1.647 | 490 |
| N167 | 1.025 | 1.283 | 1.422 | 361 |
| N168 | 1.159 | 1.485 | 1.569 | 193 |
| N169 | 1.025 | 1.283 | 1.422 | 214 |
| N170 | 1.090 | 1.348 | 1.487 | 364 |
| N171 | 1.238 | 1.485 | 1.569 | 287 |
| N172 | 1.159 | 1.417 | 1.556 | 464 |
| N173 | 1.238 | 1.485 | 1.569 | 432 |
| N174 | 1.159 | 1.417 | 1.556 | 285 |
| N175 | 1.244 | 1.491 | 1.575 | 217 |

* Bei N168 ist das von B30694 gesetzte Feature-Bit am Eingang
  offen. Am bestätigten Schleifenkopf war der Probenzähler null
  und nur ein Termin kann hinzugekommen sein. Auch ein
  erfolgreicher Abruf löst keine dritte Probe aus.
* Bei N160, N171, N173 und N175 sind [drei Verdrängungen](wait_rxleveltail.md)
  zu berücksichtigen. In N173 sind Bremsung und Wechsel X4846
  vor dem Puls erledigt. Für N175 werden 276 statt 270 Takte für
  B30888 angesetzt. Zusammen mit 80 für O8351, 145 für OFF,
  626 für die Öffnungen, 84 Rest und 33 für das Lesen ergeben
  sich 1.244 Takte.
* Der [dritte negative Z-Schritt](wait_rxtailz.md) liegt nach
  N172 und vor N173. Der Vergleich B30812 liegt 49.965 Takte
  hinter dem N172-Fenster. Bis zum nächsten Eintritt verbleiben
  nach Timer1-RETI 19.626 Takte. Die Queue erreicht 40 Plätze.

Das letzte Byteende liegt bei C + 16.386.129. Nach dem Nachlauf
von 1.919 Takten bleiben 778 Takte bis B30889. N176 beginnt bei
+16.497.559. Andere Phasen und Hardware bleiben offen.

```sh
python3 -B -m unittest joint.wait_rxnexttailspan_test joint.wait_rxtailz_test
python3 -B joint/wait_rxnexttailspan.py "$W/observe4" "$W/tailspan26.out" "$W/fg26-nexttailcut.out" "$W/mot26-nexttailx.out" "$W/cal25-nexttailgrid.out" "$W/fg26-nexttailfg.out" "$W/clk21-braketx.out" "$W/snap26"
```

Die sechs Boot-Eingaben können das letzte Verzeichnis ersetzen.
SHA-256 von `WAIT_RXNEXTTAILSPAN` einschließlich LF
`ce3077cf11e67c2b951e8933c9fa9b63c4be03b225821494564ef06fb8f80be3`.
