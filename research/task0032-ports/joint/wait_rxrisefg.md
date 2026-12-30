# X44 · Vordergrund für N188 bis N202

In N188 ist B31280 bereits 4.110 Takte nach dem ersten Byteende
fällig. Der vorherige Druckzähler beträgt zwei. Für das ganze
Paket gilt die [breitere Kurve](wait_rxcruisefg.md) bei
Bettanforderung null einschließlich einer möglichen dritten Probe.
Die erste Öffnung kostet dabei bis zu 368 eigene Takte. Erst nach
der Rückkehr zum Schleifenkopf ist der Zähler wieder null.

## Enge Intervalle

| Ab C einschließlich | Bis C einschließlich |
|---:|---:|
| 18.093.780 | 19.591.897 |

C ist 120.474.342 auf #2995. Die [geprüften Schleifenköpfe](wait_rxrisecut.md)
binden PC 0x36304, SP 8687, das leere Tick-Wort und E0 bei
190 °C Ist und 210 °C Soll. In den angegebenen Intervallen ist
eine dritte Druckprobe ausgeschlossen. Damit reichen nach
[der gemeinsamen Rechnung](wait_rxfullfg.md) 170, 171, 173,
175, 177, 179 und 203 eigene Takte für eine bis sieben
Öffnungen ab RETI. Ein beliebiger Anschnitt kostet bis zu sechs
Takte zusätzlich. Interruptdienste werden separat berechnet.

## Timer3 und Timer5

Die [bisherigen Grenzen](wait_rxrisegrid.md) reichen über
den COMPB-Nachlauf bis 19.594.425 hinaus.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 19.594.425 |
|---|---:|---:|---:|---:|
| Timer3 | 19.606.810 | 54.605 | 21.275.418 | 6.571 |
| Timer5 | 19.619.354 | 54.616 | 21.285.914 | 6.612 |

## Wiederholung

Der [Prüfer](wait_rxrisefg.py) liest FULLFG, RISEGRID und
RISECUT jeweils mit abschließendem LF. Die [Tests](wait_rxrisefg_test.py)
verwerfen Abweichungen der Zustände und Intervallgrenzen.

SHA-256 von `WAIT_RXRISEFG` samt LF
`8801621a694451ecd26998c59ac92e0f49157853a91e6d19f6e6483d69658997`.
