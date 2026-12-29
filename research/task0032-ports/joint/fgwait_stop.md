# X44 · Drei Stopp-Paare nach zwei Auswahlen

Der [Prüfer](fgwait_stop.py) schließt im breiten Modell bei TX bis 84
drei Paare mit zusammen 1.000 noch offenen Paar-Phasen. Bei TX bis 74
sind es dieselben drei Paare mit 880 Paar-Phasen. Die Gegenrechnung
öffnet je Paar wieder alle 10.196 gemeinsamen Phasen.

| Timer1 | Vordergrund | Vorher bei TX 84 | Vorher bei TX 74 | Danach |
|---|---|---:|---:|---:|
| 0xe7f4 | 0x27458 | 340 | 300 | 0 |
| 0xe7f4 | 0x2745a | 336 | 296 | 0 |
| 0xe7f6 | 0x27452 | 324 | 284 | 0 |

## Was bis zum Stopp feststeht

Bis einschließlich der Auswahl unmittelbar vor der CLI bei 0x2745c
liegen nach TX mindestens zwei Auswahlmöglichkeiten. Bei 0xe7f4 liegt
die erste noch im alten Timer1. Bei 0xe7f6 folgen beide im Vordergrund.
Nach dem OUT bei 0x27456 ist auch eine zusätzliche sofortige Auswahl
möglich. Bei der Rückkehr zur SPL-Schreibung 0x27458 lassen wir
ebenfalls beide Auswahlen vor IN und vor CLI zu. Für den neuen Timer1
vor der CLI bleibt die alte Queue zulässig. Bei der dritten Auswahl
reichen fünf bzw. zwei Vordergrundtakte. Tritt Timer1 früher ein und
kehrt zurück, bleiben die bisherigen 431 bzw. 428 Takte erhalten.

## Ablehnung

Die [zweite Stoppprüfung](../solo_tx_fg_stop.md) liest unter derselben
Sperre dieselben beiden Bytes. Wer 0x27486 erreicht, kann bei 0x2748a
nur über 0x2748c fortsetzen. Die Ablehnung liegt also vor 0x2747e.
Der Prüfer lässt einen anfangs ausgeschalteten E-Timer zu. Wenn der erste
Aufruf in `drain()` bei 0x2ee72 OCIE0A setzt, überspringt der zweite Test
bei 0x2eed8 den erneuten Start. Bleibt die Freigabe aus, sind beide
Aufrufe weiter möglich. Der längste Rückweg ab CLI benötigt 319 Takte bis
einschließlich OUT. Mit dem folgenden Befehl sind es 320. Die sieben
Grenzen lauten 320, 321, 322, 326, 328, 330 und 332. Alle bisherigen
COMPA-Möglichkeiten und neuen Timer1-Wege bleiben zugelassen.

## Erfolg

Die bisherige Obergrenze von 426 Takten ab CLI bleibt stehen.
Vor der Öffnung bei 0x27520 löscht der Vordergrund OCIE0A, den
Queue-Zähler, beide Bytes des aktiven Zeigers und alle vier Bytes von
`stepperWait`. Die Direktfahrt ist inaktiv. Die nächsten acht Befehle
speichern nur Koordinaten. Die anderen Interrupts können diese
Ausgangslage bis zum neuen Timer1 nicht ändern. Er hat daher die
[kurze Folge](rx_tail.md) bis zur siebten Öffnung, ohne frühzeitiges
RETI oder erneute E-Freigabe.

Für die ersten drei RX-Bytes werden Präfixsuche und alle 210
Reihenfolgen verglichen. Auch ein COMPA vor dem Stopp bleibt enthalten.
Vor der CLI liegen höchstens drei Auswahlen. Für ein zweites autonomes
COMPA reicht die Zeit bis zur Sperre nicht. Danach ist COMPA aus.
Der Nachlauf belastet trotzdem einmal COMPA, den längsten COMPB und
den Überlauf gemeinsam. Bis zum Ende des vierten, fünften und sechsten
RX-Dienstes vergehen bei maximal 945 eigenen Takten bis zum neuen
Timer1 höchstens 2.761, 3.464 und 3.547 Takte ab TX. So werden alle
drei Lesegrenzen eingehalten und die Empfangslücke vor Takt 3.840
erreicht. Es gelten die [Bedingungen für den Nachlauf](rx_tail.md)
bis zu dieser Lücke, einschließlich I = 36 und der geprüften E-Uhr.

Bei nur einer garantierten Auswahl vor der Sperre gelten diese Zahlen
nicht. Dazu gehören 0xe7f4 mit 0x2745c sowie 0xe7f6 mit 0x27458 oder
0x2745a. Dort kann nach einem COMPA vor der CLI der neue Timer1 noch
vor der ersten RX-Auswahl anfallen. Diese Fälle bleiben offen.
`releaseProof=False`.

## Gegenproben

Der verknüpfte Lauf prüft auch absichtlich geänderte Operanden.
Die [Tests](fgwait_stop_test.py) prüfen den kürzeren Vorlauf, die
Nachlaufgrenze und einen zu hohen Preis für die Ablehnung. Mit der
ursprünglichen Kurve auch für die Ablehnung kehren exakt die alten
Masken zurück. Im Verzeichnis der Portierungen ausführen.

```sh
python3 -B joint/fgwait_stop.py "$SOURCE" "$ARDUINO"
python3 -B joint/rx_tail.py "$SOURCE" "$ARDUINO"
python3 -B -m unittest joint.fgwait_stop_test
```
