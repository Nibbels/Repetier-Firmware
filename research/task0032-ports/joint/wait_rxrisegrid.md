# X44 · Timer0 von B31280 bis vor B31671

**B31280 fällt in den Empfang von N188.** Der [Prüfer](wait_rxrisegrid.py)
übernimmt O8449 aus [FULLGRID](wait_rxfullgrid.md). Der Überlauf
liegt 64 Takte vor B31280 und damit auf der anderen Seite der
Kalendergrenze. Beide Ereignisse gehören zum selben Paketfenster.

Der Überlapp beginnt bei O8448 um +17.973.914 relativ zu
C = 120.474.342. Nach +17.990.361 kommen 391 COMPB mit höchstens
122.524 eigenen Takten und 97 Überläufe mit 7.775 eigenen Takten hinzu.
B31280 bei +17.990.362 setzt Temperatur- und Feature-Bit in 280
eigenen Takten oder weniger. B31476 bei +18.793.178 setzt das
Feature-Bit zwischen N195 und N196 in höchstens 267 Takten.

| Paket | Teurer Termin | Größter COMPB | Größtes Paar mit Überlauf |
|---|---|---:|---:|
| N188 | B31280 und O8449 | 339 | 360 |
| N189 | B31312 | 339 | 415 |
| N191 | B31356 | 339 | 356 |
| N194 | B31434 allein | 345 | 350 |
| N196 | B31488 | 496 | 576 |
| N197 | B31520 | 495 | 575 |
| N202 | B31648 | 495 | 575 |
| Übrige | | 339 | 350 |

Die [älteren Timer3/5-Ziele](wait_rxfullfg.md) bei +16.482.514
reichen ohne weitere Verlängerung bis +19.594.425. Das schließt
2.528 Takte nach Kalenderende ein. Bis zur Gleichheit verbleiben
mindestens 53 bzw. 102 Zählerschritte.

Der [gemeinsame Prüfkern](wait_rxfullgrid.py) kontrolliert den
verknüpften Graphen von Arduino #2995 für 19 Kombinationen
ausgeschlossener Wege mit mindestens 65 eigenen Takten pro COMPB.
Alle vier Referenzfahrten bestätigen die 395 COMPB, 99 Überläufe,
zwölf ADC-Veröffentlichungen und alle 330 Byteenden. Die längsten
beobachteten Abstände vom Flag bis RETI waren 671 und 738 Takte.
Es gelten [ruhiges Profil](wait_rxpoll.md), reguläre Timer und
warme ADC-Probe. Die [Empfangsrechnung](wait_rxrisehot.md) nutzt
diese Termine. Eine Hardwarefreigabe folgt daraus nicht.

## Reproduktion

```sh
python3 -B -m unittest joint.wait_rxrisegrid_test joint.wait_rxfullgrid_test
python3 -B joint/wait_rxrisegrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$FULLGRID" "$FULLFG" | sha256sum
```

[Tests](wait_rxrisegrid_test.py) und SHA-256 von WAIT_RXRISEGRID samt LF
`2e49020ea7a6be79a71736b1326d03a21b354c9c9485cda27b6ed8bacf80d13d`.
