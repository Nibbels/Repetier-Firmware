# X44 · Vordergrund für N235 bis N237

Die Wiederaufnahme nach B32453 beginnt mit leerem Tick-Wort und
Druckzähler null. Bis zum Ende des gemeinsamen Abschnitts ist
keine weitere Probe fällig. Die Verlängerung der Heiz- und
Fortschrittsfristen berücksichtigt die nächste Zählerperiode.

## Enge Intervalle

| Ab C einschließlich | Bis C einschließlich |
|---:|---:|
| 22.859.835 | 23.146.996 |

C ist 120.474.342 auf #2995. Die [geprüften Schleifenköpfe](wait_rxlastcut.md)
binden PC 0x36304, SP 8687, das leere Tick-Wort und E0 bei
190 °C Ist und 210 °C Soll. In den angegebenen Intervallen ist
eine dritte Druckprobe ausgeschlossen. Damit reichen nach
[der gemeinsamen Rechnung](wait_rxfullfg.md) 170, 171, 173,
175, 177, 179 und 203 eigene Takte für eine bis sieben
Öffnungen ab RETI. Ein beliebiger Anschnitt kostet bis zu sechs
Takte zusätzlich. Interruptdienste werden separat berechnet.

## Timer3 und Timer5

Die [bisherigen Grenzen](wait_rxlastgrid.md) reichen über
den COMPB-Nachlauf bis 23.149.524 hinaus.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 23.149.524 |
|---|---:|---:|---:|---:|
| Timer3 | 24.475.930 | 7.659 | 26.034.458 | 11.274 |
| Timer5 | 24.490.266 | 7.667 | 26.044.186 | 11.312 |

## Wiederholung

Der [Prüfer](wait_rxlastfg.py) liest FLOWFG, LASTGRID und
LASTCUT jeweils mit abschließendem LF. Die [Tests](wait_rxlastfg_test.py)
verwerfen Abweichungen der Zustände und Intervallgrenzen.

SHA-256 von `WAIT_RXLASTFG` samt LF
`581376c0daa320836853ec1865bf8224afead9cce2d8fd8ce0a143ffc03a9644`.
