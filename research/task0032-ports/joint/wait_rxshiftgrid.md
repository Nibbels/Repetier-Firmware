# X44 · Timer0 von B29716 bis vor B30107

**Das erste Byteende von N123 liegt 357 Takte vor O8058
und 421 Takte vor dem Temperaturtermin B29716.** Das Paar
benötigt höchstens 360 eigene Takte. Für die spätere gemeinsame
Rechnung muss die Temperaturverwaltung im Vordergrund berücksichtigt
werden. Alle Termine sind relativ zu C = 120.474.342 CPU-Takten
auf Arduino #2995 angegeben.

## Anschluss und Fristen

Der [Prüfer](wait_rxshiftgrid.py) beginnt bei O8057 um
+11.567.770. Der gemeinsame Abschnitt mit dem
[Vorgänger](wait_rxturngrid.md) enthält B29712 bis B29715 und
beide Überläufe O8057 und O8058. O8058 zählt bei den Kosten nach
dem Vorgänger daher kein zweites Mal. Zusätzlich fallen 391 COMPB
mit höchstens 122.524 Takten und 97 Überläufe mit höchstens
7.770 Takten an.

Die [Zielwerte aus TURNFG](wait_rxturnfg.md) bei +10.037.538
decken auch die Zeit bis +13.188.281 ab. Der Abstand zum letzten
Kalendertakt +13.185.753 beträgt 2.528 Takte für einen eventuell
noch laufenden COMPB. Eine Verlängerung durch B29716 ist dafür
entbehrlich. Der Prüfer kontrolliert die Abstände ab dem ersten
Schleifenkopf in beiden Kalendern einschließlich der früheren
Schutzgrenzen.

| Timer | Zielwert | Schutzgrenze | Verbleibende Zählerschritte |
|---|---:|---:|---:|
| Timer3 | 23.123 | +13.216.026 | 113 |
| Timer5 | 23.131 | +13.225.754 | 151 |

B29912 setzt das Feature-Bit zwischen N131 und N132 um
+12.387.034. Sein Dienst kostet bis zu 267 Takte.
B30107 bei +13.185.754 liegt außerhalb des Kalenders.

## Paketfenster

| Paket | Teurer Termin | Einzeldienst höchstens | COMPB mit Überlauf höchstens |
|---|---|---:|---:|
| N123 | B29718 allein, Paar bei B29716 | 345 | 360 |
| N127 | B29812 mit O8082 | 339 | 415 |
| N134 | B29984 mit O8125 | 495 | 580 |
| N136 | B30048 mit O8141 | 498 | 578 |
| Übrige | | 339 | 350 |

Die Tabelle umfasst 2.109 Takte vor dem ersten Byteende bis
1.246 Takte nach dem letzten. In N130 fallen zwei Überläufe in
dieses Fenster. Beide Paare kosten höchstens 350 Takte.
O8125 benötigt wegen des zusätzlichen Zählerschritts 85 Takte.
Das teuerste Paar des gesamten Kalenders liegt zwischen den
Paketfenstern bei B29952 um +12.550.874. Mit ADC und
39er-Zähler sind es 502 Takte für B und 80 für O8117.

Der Prüfer kontrolliert im verknüpften Graphen 19 Kombinationen
ausgeschlossener Wege und eine Untergrenze von 65 eigenen Takten
für jeden vollständigen COMPB-Dienst. Alle vier Referenzfahrten
bestätigen die Termine, die zwölf ADC-Veröffentlichungen, die
Eigenzeiten und je Paket 22 Byteenden im Abstand 640. Die größten
beobachteten Abstände von Flag bis RETI waren 668 Takte für COMPB
und 982 für den Überlauf. Die Rechnung setzt wie bisher das
[ruhige Profil](wait_rxpoll.md), reguläre Timer, eine warme
ADC-Probe und gültige Freigaben voraus. Sie liefert keine
eigenständige Lesefrist oder Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und den beiden
Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxshiftgrid_test joint.wait_rxturngrid_test joint.wait_rxhighgrid_test
python3 -B joint/wait_rxshiftgrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$TURNGRID" "$TURNFG" | sha256sum
```

Die [Tests](wait_rxshiftgrid_test.py) prüfen auch ein fehlendes
O8058, die Fristgrenze und beide Überläufe in N130.
SHA-256 von WAIT_RXSHIFTGRID samt LF ist
`958a9970fccba612ad50501ee3054b6f6d710a2e5947fd040a675a1e485a609b`.
