# X44 · Timer0 und die Lesefristen von N62 bis N65

**Im festen Sendekalender liegen noch 88 Byteenden vor dem
Temperaturtick B28152.** Mit den unten genannten Pfadgrenzen und
dem Ausschluss einer bestimmten Verteilung von drei Interrupts
reichen 1.258 Takte bis zur ersten Lesung. Das lässt 21 Takte
Reserve auf Arduino #2995. C ist 120.474.342.

## Reichweite des Vordergrunds

Ab dem [Schleifenkopf vor N58](wait_rxjoincut.md) bei C + 4.398.221
gilt im regulären Profil mit belegtem Ring die Vordergrundkurve
170, 171, 173, 175, 177 und 179 bis zur sechsten Öffnung. Ihre
letzte zulässige Zeit ist +5.178.073. Die [Vorgängerrechnung](wait_rxn16span.md)
erfasst N58 bis N61. Der [Prüfer](wait_rxrastergrid.py) bindet die
nächsten vier Pakete mit jeweils 22 Bytes an dieselben vier Spuren.

| Paket | Erstes und letztes Ende ab C | Höchster Einzelpreis | Paar | COMPB-Flag ab C |
|---|---:|---:|---|---:|
| N62 | 4.706.306 bis 4.719.746 | 339 | O7639 und B28040 | 4.719.322 |
| N63 | 4.864.305 bis 4.877.745 | 339 | O7648 und B28076 | 4.866.778 |
| N64 | 4.928.094 bis 4.941.534 | 339 | O7652 und B28092 | 4.932.314 |
| N65 | 5.033.308 bis 5.046.748 | 345 | O7659 und B28120 | 5.047.002 |

Ein Paar kostet hier stets 350 Takte. Für N65 ist auch B28119
mit 345 Takten enthalten. Das geschützte Fenster bis 1.919 Takte
nach dem letzten Ende reicht bis +5.048.667. B28152 folgt 129.407
Takte später. Das erste Ende von N66 bei +5.178.333 liegt bereits
259 Takte nach diesem Tick.

## Was die Zeitrechnung voraussetzt

Die [N16-Wege](wait_rxn16.md) liefern Vergleichswerte für die
Prüfung. Bei Verwendung für einen späteren Abschnitt müssen dessen
eigene Wege, der Übergang und die gültigen Betriebsbedingungen
separat belegt sein. Erforderlich sind insbesondere folgende Grenzen.

* Alle konkurrierenden Timer1-Wege bieten mehr als fünf garantierte
  Öffnungen. Ein neuer Aufruf kann vor der wartenden Lesung nicht
  wieder zurückkehren. Die Vordergrundgrenzen umfassen auch den
  Pflichtbefehl nach RETI.
* COMPA kostet höchstens 231 Takte. Zwischen zwei Auswahlen liegen
  mindestens 2.470 Takte, auch über eine Neufreigabe. Mit einem
  angeschnittenen Dienst sind 1.919 − 33 + 231 = 2.117 Takte
  zu berücksichtigen. Es passt also höchstens ein COMPA.
* Für COMPB und Überlauf genügen ab Flag bis RETI die breiten
  Grenzen 1.917 und 2.109. Mit 2.109 + 1.886 = 3.995 Takten
  möglicher Flagspanne gilt der [Paarabstand](wait_rxbrakegrid.md)
  von 64 Takten. Die Prüfung umfasst auch ältere Flags und reicht
  bis 1.246 Takte nach dem letzten Byteende. Die engeren Grenzen
  1.436 und 1.521 liefern dieselben Höchstpreise und Paare.
* Bei der ersten Lesung ist ein Fall auszuschließen. Ein alter
  Timer1 kehrt bei wartendem RX zurück. Ein frischer Timer1 kommt
  RX zuvor. Erst dort verdrängen COMPA, COMPB und Überlauf alle
  drei ersten Öffnungen. Die [gesonderte Zeitrechnung](wait_rxrastertail.md)
  gibt dafür hinreichende Bedingungen. Alle vier Paare stehen auf
  ihrer Liste. Die Rechnung hier verlangt den Ausschluss als
  Voraussetzung.

## Verteilung der Interrupts

`costs(paths,curve)` nimmt eine Liste oder ein Wörterbuch mit den
Timer1-Kurven. Die [Auswahlrechnung](wait_rxjoinrx.md) erlaubt hier
alten und frischen Timer1 gemeinsam. Für die erste Lesung mit
genau drei Verdrängungen erfasst der Prüfer die Auswahl im alten
Aufruf, die Wege ohne einen der beiden Aufrufe und alle Aufteilungen
mit mindestens einer Verdrängung vor dem frischen Aufruf.

| Verdrängte Öffnungen | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| Ohne Einschränkung | 555 | 557 | 558 | 734 | 791 | 793 |
| Mit dem Ausschluss bei der ersten Lesung | 555 | 557 | 558 | 560 | | |

Für die zweite und dritte Lesung gelten auch bei drei Verdrängungen
die vollen 734 Takte. Da die Preise mit der Anzahl steigen und
die Summe für beide Timer0-Dienste den Einzelpreis abdeckt,
entsteht der Höchstwert jeweils bei vier bzw. fünf Verdrängungen.
Der Prüfer rechnet beide Zeilen zusätzlich mit allen Kombinationen
der ungekürzten Preise nach.

| Lesung | Rechnung ab dem ersten Ende einer Folge | Takte | Grenze |
|---|---|---:|---:|
| Erste | 84 + 560 + 231 + 350 + 33 | 1.258 | 1.279 |
| Zweite | 84 + 791 + 231 + 350 + 82 + 33 | 1.571 | 1.919 |
| Dritte | 84 + 793 + 231 + 350 + 164 + 33 | 1.655 | 1.919 |

Ohne den Ausschluss ergäben sich für die erste Lesung 1.432 Takte.
Die vier Spuren zeigen für die Pakete jeweils höchstens 344, 229,
295 und 378 Takte ab dem zugehörigen Byteende. Kein Ende trifft
auf ein noch ungelesenes Byte. Das ist eine Gegenprobe.

## Weitere Eingrenzung nach Flagzeiten

`packet(first,until,prices,service)` erwartet den ersten
ausgeschlossenen Zeitpunkt in `until`. Neben dem teuersten Paar
liefert `candidates` die möglichen ersten Bytes der Ausnahme.
Für einen Ausschluss über die vollständige Paarliste ist diese
Eingrenzung entbehrlich.

Bei den engeren Antwortgrenzen sei s das erste wartende Byteende
und f das zugehörige COMPB-Flag. Die frühere der beiden Auswahlen
von COMPB und Überlauf benötigt höchstens 84 + 557 + 231 Takte.
Vor ihr kann höchstens COMPA liegen. Das Überlaufflag liegt bei
f − 64. Somit gilt f − s ≤ 936.

Der spätere der beiden Rücksprünge liegt spätestens bei
f + max(1.436, 1.521 − 64) = f + 1.457. Danach bleiben von der
Eigenzeit des frischen Timer1 höchstens 560 − 170 = 390 Takte,
denn der Weg ohne alten Timer1 enthält bereits die 170 Takte des
Vordergrunds und den vollständigen frischen Anteil. Selbst mit
COMPA und RX-Präfix sind das höchstens weitere 654 Takte. Um
1.258 zu überschreiten, ist also f − s ≥ −852 erforderlich.
Beide Grenzen zusammen lassen als mögliche erste Bytepositionen
ab eins nur N62 Nr. 20–22, N63 Nr. 4–6, N64 Nr. 7–8 und N65
Nr. 21–22 übrig. Bei breiteren Antwortgrenzen wird diese Liste
neu berechnet.

## Sonderfälle im gesamten Kalender

Bis vor B28152 liegen nach dem Schnitt 190 COMPB und 47 vollständige
Paare. O7667 liegt vor der Grenze, das zugehörige B28152 außerhalb.
Unter dem jeweiligen Ausschluss der Dreifachverdrängung trägt
die erste Lesung einen Einzeldienst bis 373 und ein Paar bis 371.
Für die beiden Folgelesungen genügen die ungekürzten Preise bis
755 und 698 bzw. 616 und 614.

* 39 Paare kosten höchstens 350. B27984 und B28080 kosten mit
  Überlauf 355 und 356 Takte. Sie passen zur RX-Rechnung, liegen
  aber außerhalb der auf 350 begrenzten Rückrechnung.
* Die ADC-Paare bei B27968, B28000, B28032, B28064, B28096 und
  B28128 überschreiten 371. B28000 mit 643 Takten überschreitet
  auch die Grenze der dritten Lesung.
* Zusätzlich kosten die unpaarigen B28033 und B28062 einzeln
  379 und 404 Takte. Diese beiden und die sechs ADC-Paare
  verfehlen die untersuchten Fenster.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und allen
vier Ergebniszeilen einschließlich LF.

```sh
python3 -B -m unittest joint.wait_rxrastergrid_test joint.wait_rxjoinrx_test joint.wait_rxn16review_test
python3 -B joint/wait_rxrastergrid.py "$TRACES" "$N16SPAN" "$JOINCUT" "$BRAKEGRID" "$N16" | sha256sum
```

SHA-256 von `WAIT_RXRASTERGRID` samt LF
`be56f9cfbb311082e058849b0eb899638e771544aa433d6bd11c60f4579f6379`.
Die Zuordnung der folgenden Bewegungssegmente bleibt gesondert
zu prüfen. Keine Hardwarefreigabe.
