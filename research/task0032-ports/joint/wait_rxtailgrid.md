# X44 · Timer0 von B30107 bis vor B30498

**In N139 fällt der Temperaturtermin B30107 zwischen das fünfte
und sechste Byteende.** Der [Prüfer](wait_rxtailgrid.py) ordnet
ihm 349 eigene Takte zu. 4.096 Takte später kostet das Paar
aus B30108 und O8156 höchstens 356 Takte. Für die spätere
gemeinsame Rechnung ist die Temperaturverwaltung einzubeziehen.
Die Zeitangaben beziehen sich auf C = 120.474.342 CPU-Takte im
Arduino-Build #2995.

## Anschluss und Fristen

O8155 bei +13.173.402 und B30104 bis B30106 stimmen mit dem
[vorigen Kalender](wait_rxshiftgrid.md) überein. Nach dessen
Ende fallen 391 zusätzliche COMPB mit höchstens 122.749 Takten
und 98 zusätzliche Überläufe mit höchstens 7.855 Takten an.
Die Funktion `calendar(begin,end)` schließt beide Grenzen ein.
Davor begonnene und noch laufende Dienste erfordern eine eigene
Rechnung.

Der [Schleifenkopf nach B29716](wait_rxslowfg.md) bei +11.676.019
liefert die Ziele 29.537 und 29.546. Der Prüfer berechnet die
Reichweite bis +14.789.817 erneut, also 2.528 Takte über das
Kalenderende hinaus. Dafür ist keine erfolgreiche Verlängerung
nach B30107 erforderlich.

| Timer | Schutzgrenze | Verbleibende Zählerschritte |
|---|---:|---:|
| Timer3 | +14.858.010 | 271 |
| Timer5 | +14.867.994 | 310 |

B30303 setzt das Feature-Bit bei +13.988.570 zwischen N148 und
N149 und benötigt einschließlich des 39er-Zählers höchstens
342 Takte. B30498 folgt bei +14.787.290.

## Paketfenster

| Paket | Teurer Termin | Einzeldienst höchstens | COMPB mit Überlauf höchstens |
|---|---|---:|---:|
| N139 | B30107 allein, Paar bei B30108 | 349 | 356 |
| N142 | B30176 mit O8173 | 495 | 575 |
| N145 | B30240 mit O8189 | 498 | 578 |
| N150 | B30336 mit O8213 | 496 | 576 |
| N155 | B30432 mit O8237 | 498 | 578 |
| Übrige | | 339 | 350 |

Die Tabelle umfasst 2.109 Takte vor dem ersten Byteende bis
1.246 Takte nach dem letzten. In N150 beginnt bei B30337 nach
der ADC-Veröffentlichung ein PWM-Rahmen. In N155 liegt O8236
1.917 Takte vor dem ersten Byteende. Für die Preisobergrenze
entscheidend ist das zweite Paar mit O8237 bei +14.467 und
B30432 bei +14.531 relativ zum selben Byteende.

Der verknüpfte Graph bestätigt 19 Kombinationen ausgeschlossener
Wege und mindestens 65 eigene Takte je vollständigem COMPB.
Alle vier Referenzfahrten bestätigen die Termine, 13 ADC-
Veröffentlichungen, die Eigenzeiten und 22 Byteenden im Abstand
640 je Paket. Die höchsten beobachteten Abstände von Flag bis
RETI betragen 621 Takte für COMPB und 762 für den Überlauf. Es
gelten das [ruhige Profil](wait_rxpoll.md), reguläre Timer, eine
warme ADC-Probe und gültige Freigaben. Die eigenständige Prüfung
der Lesefristen und eine Freigabe am Gerät bleiben offen.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und den beiden
Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxtailgrid_test joint.wait_rxshiftgrid_test joint.wait_rxturngrid_test
python3 -B joint/wait_rxtailgrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$SHIFTGRID" "$SLOWFG" | sha256sum
```

Die [Tests](wait_rxtailgrid_test.py) prüfen auch ein fehlendes
B-Ereignis, die Fristgrenze und beide Überläufe in N155.
SHA-256 von WAIT_RXTAILGRID samt LF ist
`6a53e99606c63600503ec34a989660aaba2e14832739e9bd26163d43510f6fbb`.
