# X44 · Timer0 von B30889 bis vor B31280

**Das teuerste Paar liegt zwischen N185 und N186.** B31200
veröffentlicht einen ADC-Wert beim Ablauf des 39er-Zählers.
Mit O8429 kostet es höchstens 584 eigene Takte.
Der [Prüfer](wait_rxfullgrid.py) berechnet die Termine für
Arduino #2995 relativ zu C = 120.474.342 CPU-Takten.

## Gemeinsame Kalendergrenze

Der neue Kalender beginnt bei O8351 um +16.384.666.
O8351 und B30888 liegen im [vorigen Kalender](wait_rxnexttailgrid.md)
noch innerhalb des letzten Paketfensters. N175 endet samt
Nachlauf bei +16.388.048 und damit 778 Takte vor B30889.
Der Prüfer übernimmt die beiden identischen Kalendereinträge
und zählt die Arbeit nach der alten Kalendergrenze getrennt.

Die zusätzlichen 391 COMPB kosten zusammen höchstens 122.593
Takte und die 98 zusätzlichen Überläufe 7.850. O8449 bei
+17.990.298 ist enthalten. Sein zugehöriger B31280 folgt erst
bei +17.990.362 innerhalb von N188. Die Bearbeitung dieses
Pakets braucht beide Termine.

| Ereignis | Zeit ab C | Höchstens eigene Takte |
|---|---:|---:|
| B30889 setzt Temperatur- und Feature-Bit | +16.388.826 | 280 |
| B31085 setzt Feature-Bit zwischen N181 und N182 | +17.191.642 | 267 |
| B31200 im ADC-Paar | +17.662.682 | 504 |
| B31250 mit Tasten und 125er-Zähler | +17.867.482 | 407 |

## Timer3 und Timer5

Die [Zielwerte aus NEXTTAILFG](wait_rxnexttailfg.md) bei
+14.821.732 decken die Zeit bis +17.992.889 ab. Das schließt
2.528 Takte nach Kalenderende ein. Für Timer3 bleiben 52 und
für Timer5 84 Zählerschritte bis zur Gleichheit, selbst wenn
die Verlängerung nach B30889 ausbleibt.

`checked` trennt den möglichen Überlauf des nächsten Zielwerts
vom Überlauf des Zählers. Der Abstand zum Vergleich wird mit
der [bestehenden Modulo-Rechnung](wait_rxlatelease.md) gebildet.
Eine neue Verlängerung um 12.500 kann den aktuellen Vergleich
nur nach hinten verschieben. Der Zähler selbst darf im geprüften
Intervall keinen Umlauf erreichen.

## Paketfenster

| Paket | Teurer Termin | Einzeldienst höchstens | COMPB mit Überlauf höchstens |
|---|---|---:|---:|
| N178 | B30976 mit O8373 | 493 | 573 |
| N179 | B31008 mit O8381 | 498 | 578 |
| N180 | B31044 mit O8390 | 339 | 356 |
| N187 | B31250 allein, Paar bei B31248 | 407 | 350 |
| Übrige | | 339 | 350 |

Die Tabelle umfasst 2.109 Takte vor dem ersten Byteende bis
1.246 Takte nach dem letzten. B30976 liegt 153 Takte vor
dem ersten Byteende von N178. Eine bereits begonnene Bedienung
darf daher die spätere Lesefrist beeinflussen.

Der Prüfer kontrolliert im verknüpften Graphen 20 Kombinationen
ausgeschlossener Wege und eine Untergrenze von 65 eigenen Takten
je vollständigem COMPB-Dienst. Alle vier Referenzfahrten
bestätigen die Termine, zwölf ADC-Veröffentlichungen, die
Eigenzeiten und 22 Byteenden im Abstand 640 je Paket. Die höchsten
beobachteten Abstände von Flag bis RETI waren 676 Takte für COMPB
und 795 für den Überlauf. Es gelten das [ruhige Profil](wait_rxpoll.md),
reguläre Timer, eine warme ADC-Probe und gültige Freigaben.
Lesefristen und Freigabe am Gerät bleiben gesonderte Aufgaben.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und den beiden
Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxfullgrid_test joint.wait_rxnexttailgrid_test joint.wait_rxtailgrid_test
python3 -B joint/wait_rxfullgrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$NEXTTAILGRID" "$NEXTTAILFG" | sha256sum
```

Die [Tests](wait_rxfullgrid_test.py) prüfen auch die vollständige
Indexfolge im Graphen, den Überlapp mit N175 und die Behandlung
eines künftigen Zielwerts über die Umlaufgrenze.
SHA-256 von WAIT_RXFULLGRID samt LF ist
`0be51e6ff709bbd12bc0c6793f5aced77e5010dcc3bfd8e15f12837ab51712dd`.
