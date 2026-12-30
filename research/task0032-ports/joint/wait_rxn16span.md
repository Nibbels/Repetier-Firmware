# X44 · Gemeinsame Lesefrist bei laufendem Advance in N16

**Auch bei eingeschobenem COMPA reichen für die erste Lesung
1.217 von 1.279 Takten.** Die vier Referenzfolgen auf Arduino
#2995 sind damit unter den folgenden Bedingungen bis N61 erfasst.
Das sind je 1.034 V2-Bytes ab N15. C ist 120.474.342.

## Eintritt und Reichweite

Der [Prüfer](wait_rxn16span.py) bindet den
[Übergang von N15](wait_rxjoinservice.md), den
[Schleifenkopf in N16](wait_rxjoincut.md) bei +4.398.221, die
[Z- und Skalenprüfung](wait_rxjoinz.md) und die
[inneren Schritte](wait_rxn16.md) an dieselbe Rechnung.
Es gelten der belegte Ring, der unveränderte Auftrag und die
Speicher-, Uhren-, Heiz- und Transportbedingungen der verlinkten
Prüfungen. Kein Eingriff, Abbruch, Bremsbefehl oder Direktauftrag.
Die E-Dienste aus X1402 sind beendet. Bis zum ersten Flag bei
+4.404.346 liegt seit deren letztem RETI mehr als ein
Mindestabstand von 2.470 Takten. Auch für die sieben späteren
Freigaben bleibt der Abstand zwischen COMPA-Auswahlen erhalten.

Die Zeiten der späteren Timer1-Auswahlen sind frei. Selbst bei
frühester Folge wird X1433 erst bei +4.618.865 fällig. N61 endet
bei +4.611.529. Nach Reservierung von 1.919 Takten verbleiben
5.417 Takte bis zum nächsten möglichen Segmentwechsel.
N62 beginnt mit einem Byteende bei +4.706.306 außerhalb der
Rechnung.

## Timer0 ohne Einschränkung der Timer1-Folge

Die breiten Grenzen der inneren Schritte sichern Raster und
Neustartabstand. Mit dem gebundenen Vordergrund fallen für null
bis zwei Verdrängungen höchstens 555, 557 und 558 eigene Takte
an. Ein alter und ein frischer Timer1 sind dabei zugelassen.
Der [Kalender](wait_rxbrakegrid.md) enthält COMPB bis 563 Takte
und Überläufe bis 85 Takte. Das ergibt bis zur COMPA-Auswahl
563 + 555 = 1.118, für COMPB bis RETI 85 + 557 + 231 + 563
= 1.436 und für den Überlauf 84 + 558 + 231 + 563 + 85 = 1.521.
Die [Paketprüfung](wait_rxjoinrx.md) liefert selbst mit den
breiteren Grenzen dieselben Paare.

## Warum der zweite Timer1 bei wartendem RX ausscheidet

Ein frischer Timer1 bietet mehr als die fünf hier möglichen
Verdrängungen. Kritisch wäre daher nur ein bereits laufender
Timer1, dessen RETI vor einer der ausstehenden Lesungen liegt.
An diesem RETI wartet RX. Ab dem maskierten Anker des alten
Aufrufs bis zur letzten offenen RX-Auswahl oder zu einer früheren
Timer1-Auswahl gilt folgende Rechnung.

| Beitrag | Takte |
|---|---:|
| Eigene Restarbeit ab Anker | 1.448 |
| Vordergrund einschließlich Pflichtbefehl und fünf Verdrängungen | 179 |
| Zwölf RX und zwölf TX | 1.992 |
| Höchstens zwei COMPB, davon höchstens eine ADC-Veröffentlichung | 970 |
| Höchstens ein Überlauf | 85 |
| Ein E-Puls und der Sperrdienst | 376 |
| Summe | 5.050 |

Die kleinste Periode beträgt 5.269. Selbst abzüglich vier Takten
bleiben 5.265 Takte. In dieser Zeit genügen zwölf Dienste je
UART-Richtung nach der [Anzahlrechnung](wait_rxsettle.md).
Während des alten Timer1 kann der Vordergrund TX nicht nachfüllen.
Danach hat das wartende RX Vorrang. Mit offenem älterem Flag sind
5.265 + 1.917 kleiner als zwei COMPB-Perioden und 5.265 + 2.109
kleiner als eine Überlaufperiode.

Bis zur neuen Timer1-Auswahl kann die E-Arbeit nur aus einer
Freigabe stammen. Bei einem buchenden Schritt ist die vorige
Folge vor dessen Flag abgeschlossen, bei einem anderen Schritt
fehlt der Neustart. Auch bei voller Belastung endet der betrachtete
Abschnitt **mindestens 215 Takte vor dem frühesten neuen Flag**.
Deshalb genügen in der RX-Rechnung die getrennten Preise für
alten oder frischen Timer1. Die drei Lesungen ab dem ersten
Byteende brauchen höchstens 1.217, 1.356 und 1.440 Takte.

Die sechs Eingaben stehen in der Reihenfolge von `PINS`.
SHA-256 von `WAIT_RXN16SPAN` mit LF
`b1abbf741c8afad6f6f495058bf4355416508855f1b6e7175292fef0ba7bd54e`.
Die [Tests](wait_rxn16span_test.py) prüfen auch eine verbleibende
Reserve von einem Takt und das Scheitern bei Gleichheit.
Keine Freigabe am Gerät oder für andere Hostzeiten.
