# X44 · Timer0 von B30498 bis vor B30889

**Bei B30849 fällt der Beginn des PWM-Rahmens auf den
39er-Zähler. Dafür sind 385 eigene Takte anzusetzen.** Im
verknüpften Graphen des Arduino-Builds #2995 kostet der Weg
zunächst 387 Takte. Für die früheren Rahmenanfänge B30593 und
B30721 ergeben sich 381. Der [Prüfer](wait_rxnexttailgrid.py)
übernimmt die vier [Kombinationen der PWM-Zweige](wait_rxcruisegrid.md)
und berechnet das Maximum der verbleibenden Wege je Kombination
neu. Die sechs weiteren Takte bei B30849 bleiben erhalten.
In allen vier Referenzfahrten dauerte der Dienst 370 Takte.

## Anschluss und Fristen

O8253 bei +14.779.034 und B30496 bis B30497 gehören auch zum
[vorigen Kalender](wait_rxtailgrid.md). Alle Zeiten beziehen sich
auf C = 120.474.342 CPU-Takte. Nach dem früheren Kalenderende
fallen 391 zusätzliche COMPB mit höchstens 122.667 Takten und
98 zusätzliche Überläufe mit höchstens 7.850 Takten an.

Der [Schleifenkopf nach B30107](wait_rxtailfg.md) bei +13.277.923
liefert die Ziele 35.775 und 35.800. Die bisherigen Heiz- und
Fortschrittsfristen reichen bis +16.391.353, also 2.528 Takte
über das Kalenderende hinaus. Dafür ist keine erfolgreiche
Verlängerung nach B30498 erforderlich.

| Timer | Schutzgrenze | Verbleibende Zählerschritte |
|---|---:|---:|
| Timer3 | +16.454.938 | 253 |
| Timer5 | +16.469.018 | 308 |

B30498 benötigt bei +14.787.290 höchstens 355 Takte. B30694
setzt das Feature-Bit bei +15.590.106, nur 5.353 Takte vor
dem ersten Byteende von N168. Die Bearbeitung im Vordergrund
ist getrennt zu prüfen. Nach dem letzten Byteende von N175
samt 1.919 Takten Nachlauf bleiben noch 778 Takte bis B30889.

## Paketfenster

| Paket | Teurer Termin | Einzeldienst höchstens | COMPB mit Überlauf höchstens |
|---|---|---:|---:|
| N162 | B30576 mit O8273 | 339 | 356 |
| N164 | B30615 allein, Paar bei B30616 | 345 | 350 |
| N166 | B30656 mit O8293 | 495 | 575 |
| N175 | B30888 mit O8351 | 339 | 356 |
| Übrige | | 339 | 350 |

Die Tabelle umfasst 2.109 Takte vor dem ersten Byteende bis
1.246 Takte nach dem letzten. N166 enthält das einzige ADC-Paar
innerhalb dieser Paketfenster. B30849 bei +16.224.986 liegt
zwischen den Fenstern von N173 und N174.

Der Graph bestätigt 24 Kombinationen ausgeschlossener Wege
und mindestens 65 eigene Takte je vollständigem COMPB-Dienst.
Alle vier Referenzfahrten bestätigen die Termine, 13 ADC-
Veröffentlichungen, die Eigenzeiten und 22 Byteenden im Abstand
640 je Paket. Die höchsten beobachteten Abstände von Flag bis
RETI betragen 621 Takte für COMPB und 771 für den Überlauf.
Vorausgesetzt sind das [ruhige Profil](wait_rxpoll.md), reguläre
Timer, eine warme ADC-Probe und gültige Freigaben. Der Kalender
allein belegt weder die Lesefristen noch eine Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und den beiden
Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxnexttailgrid_test joint.wait_rxtailgrid_test joint.wait_rxshiftgrid_test
python3 -B joint/wait_rxnexttailgrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$TAILGRID" "$TAILFG" | sha256sum
```

Die [Tests](wait_rxnexttailgrid_test.py) prüfen alle vier
PWM-Kombinationen und verwerfen die unveränderte frühere Grenze
von 381 für B30849. SHA-256 von WAIT_RXNEXTTAILGRID samt LF ist
`89f9b47d7baeae009bbf99707d9f1352263cf8f5e75e8aea6f265e2dbfe23d01`.
