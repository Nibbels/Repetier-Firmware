# X44 · Vordergrund für N203 bis N218

B31671 liegt in N203, 4.143 Takte nach dem ersten Byteende.
Für das ganze Paket ist bei Bettanforderung null die
[breitere Kurve](wait_rxpostfg.md) mit 368 eigenen Takten
bis zur ersten Öffnung anzusetzen. Danach sind zwei Druckproben
gespeichert. Weil B31867 die dritte auslösen kann, endet das
erste enge Intervall unmittelbar vor dieser Meldung. Das zweite
beginnt erst nach Rückkehr mit leerem Tick-Wort und Zähler null.

## Enge Intervalle

| Ab C einschließlich | Bis C einschließlich |
|---:|---:|
| 19.714.126 | 20.394.713 |
| 20.417.055 | 21.193.433 |

C ist 120.474.342 auf #2995. Die [geprüften Schleifenköpfe](wait_rxruncut.md)
binden PC 0x36304, SP 8687, das leere Tick-Wort und E0 bei
190 °C Ist und 210 °C Soll. In den angegebenen Intervallen ist
eine dritte Druckprobe ausgeschlossen. Damit reichen nach
[der gemeinsamen Rechnung](wait_rxfullfg.md) 170, 171, 173,
175, 177, 179 und 203 eigene Takte für eine bis sieben
Öffnungen ab RETI. Ein beliebiger Anschnitt kostet bis zu sechs
Takte zusätzlich. Interruptdienste werden separat berechnet.

## Timer3 und Timer5

Die [bisherigen Grenzen](wait_rxrungrid.md) reichen über
den COMPB-Nachlauf bis 21.195.961 hinaus.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 21.195.961 |
|---|---:|---:|---:|---:|
| Timer3 | 21.275.418 | 60.611 | 22.812.954 | 6.321 |
| Timer5 | 21.285.914 | 60.618 | 22.822.426 | 6.358 |

## Wiederholung

Der [Prüfer](wait_rxrunfg.py) liest RISEFG, RUNGRID und
RUNCUT jeweils mit abschließendem LF. Die [Tests](wait_rxrunfg_test.py)
verwerfen Abweichungen der Zustände und Intervallgrenzen.

SHA-256 von `WAIT_RXRUNFG` samt LF
`662cd8a58c2d3781782d328b6a6cc2361712051e4951d5289a359ee1e3992be6`.
