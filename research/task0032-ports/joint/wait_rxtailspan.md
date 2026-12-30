# X44 · Gemeinsame Lesefristen von N139 bis N158

**440 weitere V2-Bytes je Referenzfahrt sind bedingt abgedeckt.**
Mit [N15 bis N138](wait_rxslowspan.md) sind es 3.168. Die
vier Fahrten unterscheiden sich in diesem Präfix nicht.
Der [Prüfer](wait_rxtailspan.py) bindet das X44-Programm #2995
über die [Paketgrenzen](wait_rxtailcut.md), [Bewegungspfade](wait_rxtailx.md),
[Timer0-Termine](wait_rxtailgrid.md) und [Vordergrundkosten](wait_rxtailfg.md).
Die drei Lesefristen zählen ab dem ersten Byteende der Wartezeit.
Die Beobachtung zählt ab jedem eigenen Byteende. Einheit ist ein CPU-Takt.

| Paket | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---|---:|---:|---:|---:|
| N139 | 1.230 | 1.487 | 1.626 | 219 |
| N140 | 1.159 | 1.417 | 1.556 | 328 |
| N141 | 1.238 | 1.485 | 1.569 | 794 |
| N142 | 1.250 | 1.508 | 1.647 | 632 |
| N143 | 1.025 | 1.283 | 1.422 | 448 |
| N144 | 1.025 | 1.283 | 1.422 | 280 |
| N145 | 1.253 | 1.511 | 1.650 | 475 |
| N146 | 1.025 | 1.283 | 1.422 | 352 |
| N147 | 1.025 | 1.283 | 1.422 | 346 |
| N148 | 1.025 | 1.283 | 1.422 | 212 |
| N149 | 1.025 | 1.283 | 1.422 | 285 |
| N150 | 1.251 | 1.509 | 1.648 | 658 |
| N151 | 1.159 | 1.417 | 1.556 | 565 |
| N152 | 1.090 | 1.348 | 1.487 | 505 |
| N153 | 1.090 | 1.348 | 1.487 | 628 |
| N154 | 1.025 | 1.283 | 1.422 | 287 |
| N155 | 1.159 | 1.713 | 1.797 | 411 |
| N156 | 1.025 | 1.283 | 1.354 | 279 |
| N157 | 1.025 | 1.283 | 1.422 | 284 |
| N158 | 1.025 | 1.283 | 1.422 | 342 |

* Bei B30107 in N139 darf die Temperaturverwaltung bereits ab
  Fensterbeginn laufen. Die Bettanforderung bleibt null. Da es
  keine E-Buchung gibt, genügt die volle Timer1-Kombination.
* Der [frühe Puls](wait_rxturnearly.md) von X4123 begrenzt OFF
  in N140. In N141 liegt der Linienwechsel vor der Buchung.
  Für die [Dreifachverdrängung](wait_rxleveltail.md) mit
  B30156 und O8168 gilt die Schranke von 1.238 Takten.
* Bei N154 liegt das alte OFF-Flag 702 Takte vor dem ersten Byte.
  Bis zum Byte kann außer TX kein anderer Dienst stören.
  84 + 176 + 145 = 405 Takte reichen bis zur Rückkehr. Damit
  bleiben 297 Takte bis zum ersten Byteende.
* In N155 folgt O8237 dem letzten Byteende nach 1.027 Takten.
  B30432 kommt weitere 64 Takte später. B30431 ist schon
  erledigt. Ohne das neue Paar ist die erste Auswahl nach
  höchstens 786 Takten möglich. Das Paar kann die erste Lesung
  somit nicht verzögern. Für Folgezugriffe bleiben beide Dienste
  vollständig enthalten.
* [B30437 und die zweite Z-Korrektur](wait_rxtailz.md) liegen
  zwischen N155 und N156. X4450 nutzt die zusätzlichen Zweige
  für den Umlauf der Queue. Die neue Eintrittsannahme ist ein
  ausgeglichener Stand von −2.

N158 endet bei C + 14.752.500. B30498 folgt bei +14.787.290,
N159 bei +14.836.617. Die Aussagen setzen die geprüften Eingänge
und das ruhige Profil voraus. Andere Zeitlagen und Hardware bleiben offen.

```sh
python3 -B -m unittest joint.wait_rxtailspan_test joint.wait_rxtailz_test
python3 -B joint/wait_rxtailspan.py "$W/observe4" "$W/slowspan25.out" "$W/fg26-tailcut.out" "$W/mot25-tailx.out" "$W/cal25-tailgrid.out" "$W/fg26-tailfg.out" "$W/clk21-braketx.out" "$W/snap26"
```

Die sechs Boot-Eingaben können das letzte Verzeichnis ersetzen.
SHA-256 von `WAIT_RXTAILSPAN` einschließlich LF
`48e1f929ef5ad2f2984931c9cda3ff158afe8bac6d542ecf77cd42fed6eb17ba`.
