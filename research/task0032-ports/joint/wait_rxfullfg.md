# X44 · Vordergrund für N176 bis N187

Die [enge Kurve](wait_rxfirstrevoke.md) gilt von 16.482.514 bis
17.990.361 einschließlich. Alle Zeiten zählen CPU-Takte ab
C = 120.474.342 auf #2995. Ab RETI sind höchstens 170, 171,
173, 175, 177, 179 und 203 eigene Takte für eine bis sieben
Öffnungen anzusetzen. Ein beliebiger Anschnitt kostet bis zu
sechs Takte zusätzlich.

Der erste [Schleifenkopf](wait_rxfullcut.md) nach B30889 hat
den Druckzähler eins und ein leeres Tick-Wort. Bis B31280
bleibt nur B31085 bei 17.191.642. Somit ist eine dritte Probe
ausgeschlossen. Am zweiten Schleifenkopf bei 17.230.557 steht
der Zähler auf zwei. Beide Beobachtungen binden PC 0x36304,
SP 8687, E0 bei 190 °C Ist und 210 °C Soll sowie ein leeres
Empfangsregister. Die bisherigen G1- und Schreiberbedingungen
bleiben vorausgesetzt.

## Heiz- und Fortschrittsfristen

Der [Prüfer](wait_rxfullfg.py) vergleicht die absoluten
Schutzgrenzen anhand der letzten Umläufe. Ein künftiger
Vergleichswert darf als 16-Bit-Wort bereits umgelaufen sein.
Der Zähler selbst bleibt im geprüften Intervall vor dem
nächsten Umlauf. Die [alten Fristen](wait_rxfullgrid.md)
überdecken den COMPB-Nachlauf bis einschließlich 17.992.889.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 17.992.889 |
|---|---:|---:|---:|---:|
| Timer3 | 18.005.018 | 48.087 | 19.606.810 | 6.309 |
| Timer5 | 18.013.210 | 48.106 | 19.619.354 | 6.358 |

## Wiederholung

`joint.wait_rxfullfg` liest NEXTTAILFG, FULLGRID und FULLCUT
jeweils mit abschließendem LF. Die [Tests](wait_rxfullfg_test.py)
verwerfen verkürzte Fristen, abweichende Tick-Wörter und
Übertritte an den Intervallgrenzen. Interruptkosten und eine
Freigabe am Gerät bleiben gesonderte Aufgaben.

SHA-256 von `WAIT_RXFULLFG` samt LF
`cdb260c911821c7f02ce4688c878855d3fd14250defba0d5191935bd0696eaa5`.
