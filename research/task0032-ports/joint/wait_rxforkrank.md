# X44 · Welche Lesegrenzen nach N237 gemeinsam geprüft werden können

**Die zweite und dritte Lesung lassen sich über alle 128 Folgen
zusammenfassen, wenn die unten genannten Kosten gelten.** Für die
erste Lesung verbleiben unter derselben Voraussetzung 558 von
3.040 möglichen Anfangspositionen mit zusätzlichem Prüfbedarf.
Der [Prüfer](wait_rxforkrank.py) zählt jede Position genau einmal
je Fahrt. Die Nachrichtengrenzen innerhalb der 132 oder 154 Bytes
langen Folgen lösen keinen Neustart der Wartezeit aus.

## Welche Annahmen noch nachzuweisen sind

Der [Kalender](wait_rxforkgrid.md) liefert Zeitpunkte und Kosten der
B- und Überlaufdienste für Arduino #2995. Vorausgesetzt sind die
Obergrenzen 1.917 und 2.109 vom Flag bis zur Rückkehr, einschließlich
aller möglichen Überträge. Zwischen zwei A-Auswahlen müssen mindestens
2.470 Takte liegen. Ein A-Dienst darf höchstens 231 Takte dauern.
1.886 + 231 < 2.470 schließt einen zweiten A-Dienst im betrachteten
Intervall aus. Diese Bedingungen sind lokal zu prüfen. Insbesondere
gilt der Abstand außerhalb der Fenster nicht für die gesamte Fahrt.

Als zu prüfende Obergrenze für die eigenen Takte bis zur Auswahl
dienen die [Timer1-Pfade](wait_rxflowx.md) mit
[enger Vordergrundkurve](wait_rxflowfg.md). Die Folge der Kosten
für null bis fünf Verdrängungen ist 555, 557, 558, 734, 791, 793.
Die Rechnung lässt den Rest eines alten und den Eintritt eines
frischen Timer1 zu. Diese Obergrenzen müssen auch die tatsächlich
möglichen Pfade ab N238 abdecken. Weder der Leerlauf noch Bremsung,
Warmup oder eine längere Vordergrundsperre sind allein durch den
Vergleich mit der früheren Fahrt belegt.

## Gemeinsame Rechnung

Zu jeder möglichen ersten Ankunft gehören bis zu zwei weitere
Ränge. Jeder frühere Empfang kostet 82 Takte und eine Öffnung.
Die Rechnung berücksichtigt 84 Takte Anfangslast und 33 Takte
von der Auswahl bis UDR0. Die Obergrenzen folgen direkt aus
dem größten zulässigen Paarpreis von 578 Takten.

| Bedingung | Rechnung | Grenze |
|---|---:|---:|
| Erste Lesung ohne A | 84 + 33 + 558 + 578 | 1.253 |
| Erste mit lokalisiertem Puls | 84 + 33 + 349 + 231 + 578 | 1.275 |
| Zweite mit beliebigem A bis 231 | 84 + 33 + 82 + 791 + 231 + 578 | 1.799 |
| Dritte mit beliebigem A bis 231 | 84 + 33 + 164 + 793 + 231 + 578 | 1.883 |

Ein [lokalisierter Puls](wait_rxpostpulse.md) erfordert eine
eigene Herleitung für den buchenden Timer1. Bei OFF und beiden
Timer0-Diensten bleiben im teuersten Fall nur 439 Takte für drei
Verdrängungen. Die allgemeine Grenze von 734 genügt dafür nicht.
Ein zukünftiges Flag entfällt nur, wenn selbst mit vollem A und
allen früheren Diensten die Auswahl strikt vor dem Flag liegt.

| Pause | Erste mit Zusatzprüfung für A | Davon auch für OFF | Davon mit beobachteter A-Auswahl im Suchfenster¹ | Größter Messwert ab eigenem Byteende |
|---:|---:|---:|---:|---:|
| 0 ms | 148 | 136 | 18 | 712 |
| 200 ms | 127 | 118 | 18 | 690 |
| 275 ms | 131 | 131 | 5 | 572 |
| 500 ms | 152 | 144 | 11 | 555 |

¹ Bezogen auf alle Positionen mit Zusatzprüfung für A. Das Suchfenster
reicht von −231 bis +1.246 Takten einschließlich. Die 52 Treffer
dienen der Priorisierung. Keine Position wird wegen einer fehlenden
Beobachtung ausgeschlossen. Unter 275 ms trifft bei N243, Byte 13,
ein Dienst von 183 Takten auf einen möglichen Paarpreis von 575.
Der Fall verlangt eine eigene Zuordnung.

Die Ausgabe enthält pro Folge Beginn- und Endpaket, die kleinsten
Restbudgets je Verdrängungszahl und die Liste der offenen Positionen.
Jede Position enthält den Index ab null innerhalb der Folge, den
Takt, Anzahl und Preis der möglichen B/O-Dienste sowie das Budget
für die Öffnungen mit OFF und mit dem vollen A-Preis. Das Feld
`conditionalPeak` setzt für die erste Lesung keinen A-Dienst oder
den lokalisierten Puls voraus. Die Beobachtungen werden gesondert
ausgewertet. Der Stand des [gemeinsamen Nachweises](wait_rxlastspan.md)
bleibt bei 4.906 Bytes.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkrank_test
python3 -B -m joint.wait_rxforkrank observe4 lastspan27.out cal28-forkgrid.out mot27-flowx.out fg27-flowfg.out clk21-braketx.out
```

SHA-256 von `WAIT_RXFORKRANK` samt LF
`a33e69aec5489ce696f7cb567e3f7c5c07c0a301415a6daed33ddb12311f8e3d`.
