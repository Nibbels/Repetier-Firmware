# X44 · Lesefristen nach B28934 bis Ende N97

**Alle sieben Pakete halten unter den geprüften Voraussetzungen auf
Arduino #2995 die UDR0-Frist. Die engste erste Lesung liegt bei N94
mit 1.272 von 1.279 Takten.** In den vier Referenzfahrten haben die
Pakete noch dieselbe Vorgeschichte. Der [Prüfer](wait_rxrepeatspan.py)
verknüpft den [vorigen Abschnitt](wait_rxhighspan.md), die
[Eintrittszustände](wait_rxhighcut.md), die [zwei Läufe von N56](wait_rxrepeatx.md),
den [Vordergrund nach dem Temperaturdienst](wait_rxhighfg.md)
und den [Timer0-Kalender](wait_rxhighgrid.md).

| Paket | Erste Lesung | Zweite | Dritte | Größtes gemessenes Bytealter | Erster ausgeschlossener X-Schritt |
|---|---:|---:|---:|---:|---:|
| N91 | 1159 | 1417 | 1556 | 200 | 2642 |
| N92 | 1238 | 1485 | 1569 | 342 | 2680 |
| N93 | 1093 | 1351 | 1490 | 318 | 2712 |
| N94 | 1272 | 1710 | 1794 | 304 | 2749 |
| N95 | 1238 | 1485 | 1569 | 466 | 2781 |
| N96 | 1238 | 1485 | 1569 | 277 | 2819 |
| N97 | 1025 | 1283 | 1422 | 313 | 2851 |

Die drei Grenzen zählen ab dem ersten Byteende einer Wartefolge.
Für die beiden Folgezugriffe stehen 1.919 Takte zur Verfügung.
Die [Dreifachverdrängung](wait_rxleveltail.md) ist für N92,
N95 und N96 mit je 339 Takten für den vorherigen COMPB geprüft.
N93 und N97 haben im Fenster keinen Grundschritt. Die Zeit bis
zum ersten ausgeschlossenen Timer1-Flag übersteigt den Nachlauf
von 1.919 Takten nach Paketende um mindestens 431 Takte.

## N94 und die Lage der E-Abschaltung

Hier zählt die Zeit ab dem ersten Byteende bei C + 8.743.833 mit
C = 120.474.342. Der Überlauf O7885 bei +5.889 kostet 80 Takte,
der ADC-Termin B29024 bei +5.953 höchstens 495. Beim
[positiven Puls innerhalb von Timer1](wait_rxpostpulse.md)
reichen 84 + 349 + 231 + 575 + 33 = **1.272** Takte. Für die
Abschaltung ist der Ort innerhalb von Timer1 zunächst unbekannt.

1. X2743 ist frühestens bei +301 fällig und benötigt mindestens
   3.275 eigene Takte. Bis zur TCNT0-Probe des folgenden X2744
   sind weitere 527 nötig. Vor +4.103 ist der Puls ausgeschlossen.
2. B29023 bei +1.857 hat bis +3.225 zurückgegeben. Die vier
   Empfangsdienste ab +640, +1.280, +1.920 und +2.560 sind bis
   +3.888 beendet. Das folgt bis zum ersten denkbaren Fehler aus
   1.279 Takten bis zum Lesen und 49 bis RETI. Alle fünf Dienste
   beginnen frühestens nach dem Flag von X2743. Die [kürzesten
   vollständigen Wege](wait_rxenqueue.md) für COMPB und erfolgreiches
   RX kosten 232 und 82 Takte. Die 65 Takte des COMPB-Präfixes
   sind in den 232 bereits enthalten.
3. Damit folgt der Puls frühestens bei +4.103 + 232 + 4 × 82 =
   +4.663. Das [Abschaltflag](wait_rxleveltail.md) folgt frühestens
   2.553 Takte später bei +7.216. Die Auswahlfrist des zehnten
   Bytes liegt bei +5.760 + 1.246 = +7.006. Auch das kürzeste
   RX einschließlich der Fehlerausgänge mit 66 Takten ergäbe
   noch +7.152.

## Vom früheren B-Flag bis RX

Für den ersten Zugriff bleiben die Byteenden +6.400 und +7.040.
Bei +7.680 sind beide Timerdienste bereits beendet. Die
[Fallteilung](wait_rxnextjoint.py) prüft Folgendes.

* Ist B vor dem Byteende fertig, reichen auch mit Überlauf
  84 + 558 + 80 + 145 + 33 = 900 Takte.
* Wartet B noch oder läuft er, konnte seit seinem Flag bei
  +5.953 kein neuer UART-Dienst ausgewählt werden. Ab dem
  Byteende wartet RX. Vom B-Flag bis zur letzten Auswahlfrist
  vergehen höchstens 7.040 + 1.246 − 5.953 = 2.333 Takte.
  Das ist kürzer als der Mindestabstand 2.470 zwischen zwei
  A-Diensten. Ein am B-Flag laufender Puls ist mit 231 Takten
  erfasst. In der betrachteten Klasse kann danach nur noch die
  Abschaltung hinzukommen. Einschließlich Rückkehr, Vordergrund
  und neuem Timer1 reichen ab dem B-Flag höchstens
  231 + 734 + 575 + 145 + 33 = 1.718 Takte. Beim ersten der
  beiden Byteenden sind davon bereits 447, beim zweiten 1.087
  verstrichen. Über beide Fälle bleiben höchstens 1.271 Takte.

Die 154 weiteren Bytes ergeben 1.826 V2-Bytes je Referenzfahrt.
Das letzte Ende liegt bei C + 9.048.830, das nächste bei
C + 9.136.425. Die Fristen gelten unter den jeweiligen Annahmen
an Schnitt, Übertragung und Betrieb. Keine Freigabe am Gerät.

## Wiederholung

Mit aktiven Assertions und den Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxrepeatspan_test joint.wait_rxnextjoint_test
python3 -B joint/wait_rxrepeatspan.py "$TRACES" "$HIGHSPAN" "$HIGHCUT" \
  "$REPEATX" "$HIGHFG" "$HIGHGRID" "$ENQUEUE" | sha256sum
```

SHA-256 von `WAIT_RXREPEATSPAN` mit LF
`91e7622e9f32aebe420fa244e97ef2da73a370e25314aaf520082ff209ca7395`.
