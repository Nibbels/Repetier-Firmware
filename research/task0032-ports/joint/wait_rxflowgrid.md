# X44 · Timer0 von B32062 bis vor B32453

**Die beiden teuersten ADC-Paare treffen kein Empfangsfenster.**
Der [Prüfer](wait_rxflowgrid.py) begrenzt B32320/O8709 bei
+22.250.202 auf 580 eigene Takte und B32448/O8741 bei +22.774.490
auf 584. Das erste Paar liegt zwischen N228 und N229. Das zweite
liegt nach N234. Alle Termine sind relativ zu C = 120.474.342.

Ab O8644 bei +21.185.178 stimmt der Kalender mit dem Ende von
[RUNGRID](wait_rxrungrid.md) überein. Nach +21.193.433 kommen
391 COMPB mit höchstens 122.886 eigenen Takten und 98 Überläufe
mit 7.850 Takten hinzu. B32062 setzt Temperatur- und Feature-Bit
bei +21.193.434 in höchstens 414 eigenen Takten. B32258 setzt
das Feature-Bit zwischen N225 und N226 bei +21.996.250 in
höchstens 336 Takten.

| Paket | Größter COMPB | Größtes Paar mit Überlauf |
|---|---:|---:|
| N221 | 339 | 356 bei B32136 |
| N222 | 498 | 578 bei B32160 |
| N227 | 495 | 575 bei B32288 |
| N228 | 339 | 415 bei B32312 |
| Übrige | 339 | 350 |

Die [Timer3/5-Ziele](wait_rxrunfg.md) bei +19.714.126 reichen
bis +22.797.497. Die Restabstände zur Gleichheit betragen 65 und
102 Schritte. Die [Modulo-Rechnung](wait_rxfullgrid.md) lässt
zu, dass ein später geschriebener Zielwert bereits den nächsten
Umlauf bezeichnet. Keiner der beiden Zähler läuft bis zu dieser
Grenze tatsächlich um.

Der Prüfkern kontrolliert 20 Kombinationen ausgeschlossener
Wege im Graphen des Arduino-Baus #2995 und mindestens 65 eigene
Takte pro COMPB. Die vier Referenzfahrten bestätigen alle 393
COMPB, 99 Überläufe, 13 ADC-Veröffentlichungen und 352 Byteenden.
Die beobachteten Höchstwerte vom Flag bis RETI waren 671 und
927 Takte. Das [ruhige Profil](wait_rxpoll.md), reguläre Timer
und eine warme ADC-Probe bleiben Voraussetzungen. Daraus folgt
keine Hardwarefreigabe.

## Reproduktion

```sh
python3 -B -m unittest joint.wait_rxflowgrid_test joint.wait_rxrungrid_test
python3 -B joint/wait_rxflowgrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$RUNGRID" "$RUNFG" | sha256sum
```

[Tests](wait_rxflowgrid_test.py) und SHA-256 von WAIT_RXFLOWGRID samt LF
`0718e447e6efbb2dfcc415d20b6759b5b1d3267d4407a25d90dc1545b4b2e1d2`.
