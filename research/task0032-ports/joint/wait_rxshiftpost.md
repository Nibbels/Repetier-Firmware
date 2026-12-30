# X44 · N123 mit Temperaturtermin zwischen den ersten beiden Byteenden

**Ab dem ersten wartenden Byteende reichen 1.258, 1.621 und
1.760 Takte bis zu den drei Lesungen.** Bei vollständig offener
Temperaturkurve ohne die Einschränkung für das Bett reichen
1.258, 1.645 und 1.784. Der [Prüfer](wait_rxshiftpost.py) setzt die
Eingaben für Arduino #2995 aus der gemeinsamen Paketprüfung voraus.
Die Zeitangaben unten beziehen sich auf das erste Byteende
von N123 bei C + 11.583.797.

## Die beiden kritischen COMPB

O8058 und B29716 liegen bei +357 und +421. Die
[Temperaturverwaltung](wait_rxpostfg.md) darf bereits für das
gesamte Fenster offen sein. X3658 wechselt bei frühestens +1.104
die Linie. X3659 kann den einzigen positiven Puls frühestens bei
+4.971 auslösen. Ab +7.441 wird die Abschaltung zugelassen.
Damit liegen weder das erste Paar noch B29717 bei +4.517 mit
der Abschaltung in einem Auswahlfenster für die erste Lesung.

| Flag | Zeit | Eigene Takte | Infrage kommende Byteenden ab eins |
|---|---:|---:|---|
| B29718 | +8.613 | 345 | 13 bis 16 |
| B29719 | +12.709 | 339 | 19 bis 22 |

Ohne gleichzeitige Abschaltung und COMPB genügt die volle
Öffnungskurve. Beim [positiven Puls](wait_rxpostpulse.md)
gilt die Kurve im buchenden Timer1. Für die beiden Zeilen mit
Abschaltung genügt auch die Kurve mit nur einem Timer1. Offen
bleibt ein alter Timer1, der bei wartendem RX zurückkehrt, mit
einer frischen Timer1-Auswahl vor RX. Die [Trennung für N66](wait_rxpostspan.md)
nutzte eine längere Schrittperiode. Hier wird der Abstand bis
zur frischen Auswahl für jeden möglichen Eintritt einzeln geprüft.

## Abstand zum frischen Timer1

Sei t das erste Byteende einer Wartefolge, H die geschützte
TCNT1-Probe des alten Timer1 und F die Auswahl des frischen
Timer1. D = F − H beträgt wegen der Periode 2.772 mindestens
2.768. Im kritischen Fall ist F spätestens bei t + 1.246.
Bis dahin genügt ohne den neuen Timer1 die zuvor geprüfte
Einzelkurve. Somit liegt H vor t und der alte Timer1 läuft
durchgehend von H bis mindestens t.

Die Abschaltung erfordert einen Puls vor t, denn die Auswahlen
liegen mindestens 2.470 Takte auseinander. Der Puls geschieht
im buchenden Timer1. Der alte Timer1 ist deshalb X3659 oder
ein späterer Schritt. Der Aufrufer prüft sämtliche Schrittpfade.
Der früheste Anker liegt bei mindestens 4.444 + 572 = 5.016.
Vom Anker bis RETI kosten die Pfade höchstens 756 eigene Takte.

Von B und Abschaltung können beide, einer oder keiner vor F
beginnen. Sei U die Summe der vollen Preise der vor F begonnenen
Dienste und b der Preis des betrachteten B. Nach F bleiben
höchstens 172 + b + 145 − U + 33 Takte bis zur Lesung. Für eine
Überschreitung der 1.258 müssen also

* F − t mindestens L = 1.259 − (172 + b + 145 − U + 33) und
* t − H höchstens D − L

betragen. Die [UART-Anzahlrechnung](wait_rxleveltail.md) darf
damit für frühere RX und für TX den Zeitraum D − L verwenden.
Von H bis t kann der laufende Timer1 keine TX-Daten nachliefern.
Ab t hat die wartende erste Lesung Vorrang vor TX.

## Arbeit von H bis F

Zu den 756 eigenen Takten und den UART-Diensten kommen die
Vordergrundkosten ab RETI bis zur dritten Öffnung, einmal 231 für
den Puls, U und eventuell ein früherer B-Dienst. Ein früherer
B ist spätestens vor dem jeweiligen ersten kritischen Byteende
fertig. Er kann daher im Vordergrund nach dem alten RETI keine
weitere Öffnung beanspruchen.

Ein früheres B-Flag kann höchstens **558 Takte vor H** liegen,
wenn sein Dienst nach H noch anfällt. Ein schon beim Timer1-Eintritt
wartendes B gewinnt selbst bei einer COMPA-Verdrängung vor H
eine der ersten beiden Öffnungen. Für ein späteres Flag genügen
85 Takte für den Anschnitt eines anderen Dienstes, 231 für
COMPA und höchstens 242 eigene Takte im alten Timer1 bis zu
zwei Öffnungen oder zur Rückkehr. Ein angeschnittener COMPA ist
in den 231 enthalten. Zwei COMPA sind wegen des Mindestabstands
ausgeschlossen. Beim geschützten Anker selbst kann kein anderer
Dienst laufen. Der Prüfer rechnet den vollen früheren B-Preis
sogar bei Gleichheit an.

Für beide Zeilen durchläuft er alle ganzzahligen D von 2.768
bis 9.670 und alle vier Möglichkeiten für U. Die verfügbare
Arbeit bleibt mindestens 194 bzw. 200 Takte unter D. Auch bei
der vollen Temperaturkurve fehlen 170 bzw. 176 Takte. Damit
kann die unterstellte Überschreitung nicht eintreten.

## Wiederholung

`reads(row,calendar,paths,front,clock,model)` übernimmt die von
`wait_rxturnspan.motion` für N123 geprüften Eingaben und das
Schrittmodell `wait_rxslowx`. Die [Tests](wait_rxshiftpost_test.py)
enthalten die beiden Vordergrundkurven, die letzte zulässige
Restzeit ab Anker und Gegenbeispiele an den Randwerten.

```sh
python3 -B -m unittest joint.wait_rxshiftpost_test joint.wait_rxshiftcarry_test joint.wait_rxshiftgrid_test
```

Der Befund setzt den geprüften Eintritt und die Betriebsbedingungen
des gemeinsamen Nachweises voraus. Er erteilt keine Hardwarefreigabe.
