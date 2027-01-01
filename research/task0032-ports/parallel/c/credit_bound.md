# N58 nach einer freiwilligen Pause · Was kostet der Weg bis zur ersten TX-Auswahl?

**Bei g = 67 bleiben nach Reglereintritt höchstens 18 Byteenden.**
Für höchstens 17 genügen weitere 372 Takte vor der ersten
TX-Auswahl für ACK58, für höchstens 16 genügen 930. Diese Werte
gelten auf dem [gebundenen Antwortweg](current_floor.md) von X44
f37aed6b, einschließlich erfolgreicher erster ACK-Veröffentlichung.
Sie verlangen keine Vorgabe für die Länge der Pause vor N58.

## Welche Zeit vor der Quittung anrechenbar ist

Es gelten [Fünferfenster und Statusbedingungen](credit_reg.md).
Ab Startbit S von N58 folgen bis N63 ausschließlich die regulären
Kreditfreigaben, keine zusätzlichen Hostpausen. g gibt an, wie viele
Zeichendauern f = 640 zwischen LF58 und Reglereintritt R mindestens
vergangen sind. 84 dahinter veröffentlichte Bytes mit höchstens
15 Restbytes im TX-Ring und zwei in der Hardware liefern g = 67.
n zählt die Byteenden von N59 bis N63 strikt nach R. Bei einem
bindenden Kredit ab N58 sind für g ≥ 65 ohnehin höchstens drei
übrig. Nur die durchgehende Folge braucht die folgende Rechnung.

Zeitnull ist das Ende von N58 bei S + 4.480. t ist die Auswahl
des UDRE-Dienstes, der das erste o von ACK58 schreibt. RX bleibt
aktiv und geht TX vor. Alle vor t fälligen Abschlüsse sind regulär
aufgenommen und ihre Interrupts beendet. Die 1.900 Takte bis zum
TX-Kopf enthalten bereits den letzten RX von N58, danach 19 für
die Entnahme, 1.070 für den Parser und 729 bis zur Veröffentlichung.
d ist eine gesicherte zusätzliche Zeit vor t, etwa eigene Takte
eines dazwischenliegenden Timer1. RX der Folgebytes zählt separat.
Verschachtelte Dienste nur einmal anrechnen. Zeiten vor Null und
nach t geben für d keinen Kredit.

> t ≥ 1.900 + d + 82 × ⌊(t−1)/640⌋

Ein Gleichstand bei t bleibt frei. Schon bei d = 0 erhöhen zwei RX
die Untergrenze auf 2.064, damit ist der dritte bei 1.920 ebenfalls
zu bezahlen. Es folgen t ≥ 2.146, UDR frühestens 42 Takte danach
und LF58 frühestens bei S + 11.148 auf der durchgehenden Folge.

| g | n höchstens ohne d | d für n ≤ 18 | d für n ≤ 17 | d für n ≤ 16 |
|---:|---:|---:|---:|---:|
| 65 | 20 | 930 | 1.488 | 2.046 |
| 66 | 19 | 372 | 930 | 1.488 |
| 67 | 18 | 0 | 372 | 930 |
| 68 | 17 | 0 | 0 | 372 |
| 69 | 16 | 0 | 0 | 0 |
| 70 | 15 | 0 | 0 | 0 |

## Strikte Grenze und Drahtpausen

Bei n > k müsste R vor dem (95−k)-ten Folgeende liegen. Nach der
Auswahl vergehen mindestens 42 + (7+g)f bis R. Damit müsste
t < (88−g−k)f − 42 gelten. Für h = 88−g−k wird das Maximum von
t − 82 × ⌊(t−1)/640⌋ am letzten erlaubten Takt hf − 43 erreicht.
Daraus folgt d ≥ max(0, 558h − 1.860) als hinreichende Bedingung
für n ≤ k. Bei g = 67 lassen 929 Takte in der Ungleichung noch
t = 3.157 und n = 17 zu. Bei 930 folgt bereits n ≤ 16.

Eine belegte Sendelücke **nach** dem ersten UDR bis einschließlich
des g-ten Statusbytes verkürzt die obere Grenze für t. Dann kann
das Maximum am vorherigen Vielfachen von 640 liegen. Bei g = 67
und d = 0 genügen insgesamt 1.012 Takte zusätzliche Drahtzeit.
1.011 lassen noch 17 Enden zu. Dazu muss g aus tatsächlich gesendeten
Bytes folgen, damit die Lücke zusätzlich zählt. Während des Sendens
laufende Interrupts können sich zeitlich mit den Bytes überdecken.

## Alternative über den ganzen Abschnitt bis R

Für 84 zusätzliche Bytes und höchstens 15 im TX-Ring sind bis R
mindestens 7 + 84 − 15 = 76 **vollständige** TX-Schreibdienste
erforderlich, wenn R im Vordergrund liegt und keine Daten verworfen
werden. Sei u die Zeit von Ende N58 bis R. Alle Folge-RX vor R seien
bezahlt, ebenso alle seit Zeitnull fälligen COMPB im durchgehenden
4.096-Takt-Raster. Mit [Ds Preisen](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/x_prior.md#frühere-timer1-aufrufe-auf-f37aed6b)
bleiben für übrige Arbeit höchstens

> u − 82 × ⌊(u−1)/640⌋ − 232 × ⌊(u−1)/4.096⌋ − 76 × 74.

Für n ≤ 16 reichen also 35.756 separat belegte Takte etwa aus
Vordergrund, letztem RX von N58 und Timer1. Das größte Ergebnis
vor 50.560 liegt bei 50.559. Bei einem unbezahlten B erhöht sich
die Anforderung um 232. Diese Alternative wird getrennt gerechnet.
Die Abschätzungen liefern keine allgemeine Mindestzeit des M105
und keinen Beleg der Grenzlagen ab Reset. Für N64 und spätere
Befehle gilt weiter die [gesonderte Kreditprüfung](credit_reg.md).

[Prüfer](credit_bound.py) ab research/task0032-ports mit CPython
und aktiven Assertions. Ohne Parameter prüft er die Rechnungen
einschließlich 0 bis 5.120 Takten Sendelücke vorwärts und rückwärts.
Mit den zwei [Archiven](current.md) prüft er zusätzlich den
Antwortweg auf beiden Bildern. Dafür wird NetworkX 3.4.2 benötigt.

```sh
python3 -B -m parallel.c.credit_bound
python3 -B -m parallel.c.credit_bound /pfad/18417850806.zip /pfad/18417686577.zip
```
