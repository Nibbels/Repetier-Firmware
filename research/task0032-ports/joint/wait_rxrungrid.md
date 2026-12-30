# X44 · Timer0 von B31671 bis vor B32062

**Das 641-Takt-Paar B32000/O8629 liegt zwischen N215 und N216.**
Der [Prüfer](wait_rxrungrid.py) begrenzt B32000 selbst auf
561 Takte. Das Paar bei +20.939.482 relativ zu C = 120.474.342
liegt 78.348 Takte nach dem Nachlauf von N215 und 14.596
Takte vor dem ersten Byteende von N216. Die übrigen elf ADC-Paare
kosten jeweils höchstens 578 Takte.

Der Kalender übernimmt ab O8546 bei +19.579.546 den Überlapp
mit [RISEGRID](wait_rxrisegrid.md). Nach +19.591.897 fallen 391
weitere COMPB mit höchstens 122.524 eigenen Takten und 98 Überläufe
mit 7.850 Takten an. B31671 setzt bei +19.591.898 Temperatur-
und Feature-Bit im Empfang von N203. B31867 setzt bei +20.394.714
das Feature-Bit zwischen N210 und N211 in höchstens 336 Takten.

| Paket | Größter COMPB | Größtes Paar mit Überlauf |
|---|---:|---:|
| N203 | 349 bei B31671 | 350 bei B31672 |
| N204, N206 | 345 | 350 |
| N207 | 498 | 578 bei B31776 |
| N212 | 495 | 575 bei B31904 |
| N215 | 339 | 356 bei B31980 |
| Übrige | 339 | 350 |

Die [Timer3/5-Ziele](wait_rxrisefg.md) bei +18.093.780 reichen
bis +21.195.961 mit 315 bzw. 356 Schritten Abstand zur Gleichheit.
Das schließt 2.528 Takte nach Kalenderende ein.

Der [gemeinsame Prüfkern](wait_rxfullgrid.md) prüft 19 Kombinationen
ausgeschlossener Wege im verknüpften Graphen von Arduino #2995.
Alle vier Referenzfahrten bestätigen die 394 COMPB mit mindestens
65 eigenen Takten, 99 Überläufe, ADC-Veröffentlichungen und alle
352 Byteenden. Vom Flag bis RETI lagen die beobachteten Höchstwerte
bei 718 und 771 Takten. Die Rechnung setzt das [ruhige Profil](wait_rxpoll.md),
reguläre Timer und eine warme ADC-Probe voraus. Sie gibt keinen
Hardwareversuch frei.

## Reproduktion

```sh
python3 -B -m unittest joint.wait_rxrungrid_test joint.wait_rxrisegrid_test
python3 -B joint/wait_rxrungrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$RISEGRID" "$RISEFG" | sha256sum
```

[Tests](wait_rxrungrid_test.py) und SHA-256 von WAIT_RXRUNGRID samt LF
`08a993a33adaa385e1a8cfa611c661a3d25ea7a608a8419e0aab733cadde1d76`.
