# X44 · Timer0 von B29325 bis vor B29716

**In N112 braucht die breite Rechnung zwei mögliche Überläufe.
In N116 ist ein einzelner COMPB mit 410 Takten teurer als das
Paar aus COMPB und Überlauf mit 350 Takten.**
Der [Prüfer](wait_rxturngrid.py) unterscheidet die beiden
Obergrenzen. Zeitangaben beziehen sich auf C = 120.474.342
CPU-Takte im Arduino-Build #2995.

## Fristen und Anschluss

Die [Zielwerte aus HIGHFG](wait_rxhighfg.md) bei +8.421.651
reichen auch dann aus, wenn B29325 keine neue Heizfreigabe
nach sich zieht. Der Prüfer übernimmt aus
[HIGHGRID](wait_rxhighgrid.md) den letzten Umlauf jedes Zählers
und prüft beide Abstände erneut. Bis +11.586.745 einschließlich,
also 2.528 Takte über das Kalenderende hinaus, bleiben für Timer3
noch 49 und für Timer5 noch 107 Zählerschritte zur Gleichheit.
Die erste Grenze mit vier verbleibenden Schritten liegt bei
+11.598.106. Der früheste nächste Umlauf folgt bei +24.074.778.
Für alle Zählerstände dazwischen liegt eine Verlängerung um
12.500 Schritte mindestens so spät wie der alte Zielwert und
noch vor dem nächsten Umlauf.

O7960 bei +9.978.522 und B29324 bei +9.978.586 stimmen mit dem
Vorgänger überein. Die 391 zusätzlichen COMPB kosten zusammen
höchstens 122.593 Takte, die 98 zusätzlichen Überläufe 7.850.
**O8058 bei +11.584.154 gehört bereits dazu.** B29716 bei
+11.584.218 liegt im nächsten Kalender. Für Pakete über diese
Grenze muss O8058 zusammen mit B29716 berücksichtigt werden.
`calendar(begin,end)` enthält beide Randzeiten. Restarbeit vor
`begin` muss der aufrufende Prüfer zusätzlich berücksichtigen.

| Termin | Zeit ab C | Höchstens eigene Takte |
|---|---:|---:|
| B29325 setzt Temperatur- und Feature-Bit | +9.982.682 | 280 |
| B29521 setzt das Feature-Bit | +10.785.498 | 267 |
| B29562 mit Tasten, 39er-Zähler und Rest 62 beim 125er-Zähler | +10.953.434 | 410 |

B29521 liegt 441 Takte nach dem letzten Byteende von N114 samt
1.919 Takten Nachlauf. Seine Verarbeitung im Vordergrund bleibt
gesondert zu prüfen.

## Paketfenster

| Paket | Teurer Termin | Einzeldienst höchstens | COMPB mit Überlauf höchstens |
|---|---|---:|---:|
| N107 | B29344 mit O7965 | 495 | 575 |
| N108 | B29376 mit O7973 | 498 | 578 |
| N112 | B29472 mit O7997 | 498 | 578 |
| N116 | B29562 allein, Paar bei B29560 | 410 | 350 |
| N119 | B29632 mit O8037 | 495 | 575 |
| N122 | B29696 mit O8053 | 493 | 573 |
| Übrige | | 339 | 350 |

Die Tabelle umfasst 2.109 Takte vor dem ersten Byteende bis
1.246 Takte nach dem letzten. In N112 fallen O7997 und B29472
1.784 und 1.720 Takte vor das erste Byteende. Am anderen
Fensterrand liegt das Paar O7998 und B29476. Für die
[gemeinsame Zeitrechnung](wait_rxcruisespan.md) ist jeweils das
teurere Paar maßgeblich. Eine einzelne Betrachtung über maximal
3.995 Takte bleibt kürzer als der Abstand von 4.032 Takten
zwischen nicht zusammengehörenden Terminen.

Der Prüfer kontrolliert im verknüpften Graphen 20 Kombinationen
ausgeschlossener Wege und erneut die Untergrenze von 65 eigenen
Takten für vollständige COMPB-Dienste. Alle vier Spuren bestätigen
die Termine, die zwölf ADC-Veröffentlichungen, die Eigenzeiten und
22 Byteenden im Abstand 640 je Paket. Von der Flagsetzung bis
zum Ende wurden höchstens 731 Takte für COMPB und 740 für den
Überlauf beobachtet. Die Rechnung setzt wie bisher das
[ruhige Profil](wait_rxpoll.md), reguläre Timer, eine warme
ADC-Probe und gültige Freigaben voraus. Sie liefert keine
eigenständige Lesefrist oder Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und den beiden
Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxturngrid_test joint.wait_rxhighgrid_test joint.wait_rxhighfg_test
python3 -B joint/wait_rxturngrid.py "$W/source" "$W/2995.zip" "$W/observe4" "$HIGHGRID" "$HIGHFG" | sha256sum
```

Die [Tests](wait_rxturngrid_test.py) prüfen auch den abgeschnittenen
Überlauf, die Fristgrenze und beide Sonderfälle. SHA-256 von
WAIT_RXTURNGRID samt LF ist
`df332c223fb8521a5e2b7b0625996b6897c2fb2aabe0c631b4918296eced4f21`.
