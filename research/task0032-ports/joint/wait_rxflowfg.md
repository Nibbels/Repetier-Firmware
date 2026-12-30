# X44 · Vordergrund für N219 bis N234

Die neuen Vergleichsregister liegen zahlenmäßig unter den alten
Werten. Der nächste Vergleich gehört nach dem Überlauf zur
folgenden Zählerperiode. Der Prüfer hebt beide Ziele auf diese
Periode an und vergleicht die absoluten Schutzgrenzen. Die Zähler
selbst laufen erst nach dem hier betrachteten Abschnitt um.

## Enge Intervalle

| Ab C einschließlich | Bis C einschließlich |
|---:|---:|
| 21.297.959 | 22.794.969 |

C ist 120.474.342 auf #2995. Die [geprüften Schleifenköpfe](wait_rxflowcut.md)
binden PC 0x36304, SP 8687, das leere Tick-Wort und E0 bei
190 °C Ist und 210 °C Soll. In den angegebenen Intervallen ist
eine dritte Druckprobe ausgeschlossen. Damit reichen nach
[der gemeinsamen Rechnung](wait_rxfullfg.md) 170, 171, 173,
175, 177, 179 und 203 eigene Takte für eine bis sieben
Öffnungen ab RETI. Ein beliebiger Anschnitt kostet bis zu sechs
Takte zusätzlich. Interruptdienste werden separat berechnet.

## Timer3 und Timer5

Die [bisherigen Grenzen](wait_rxflowgrid.md) reichen über
den COMPB-Nachlauf bis 22.797.497 hinaus.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 22.797.497 |
|---|---:|---:|---:|---:|
| Timer3 | 22.812.954 | 1.571 | 24.475.930 | 6.561 |
| Timer5 | 22.822.426 | 1.597 | 24.490.266 | 6.617 |

## Wiederholung

Der [Prüfer](wait_rxflowfg.py) liest RUNFG, FLOWGRID und
FLOWCUT jeweils mit abschließendem LF. Die [Tests](wait_rxflowfg_test.py)
verwerfen Abweichungen der Zustände und Intervallgrenzen.

SHA-256 von `WAIT_RXFLOWFG` samt LF
`9478ad242a383ae646a6dbfa9d6f369df08a8cedbf7101c703e73cb1736153d2`.
