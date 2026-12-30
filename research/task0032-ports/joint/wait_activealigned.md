# X44 · Wann COMPB vor dem wiederholten TX zwingend ist

**Bei gleicher RX- und TX-Phase muss vor dem kritischen TX ein COMPB
unter den letzten sechs Öffnungen gewonnen haben.** Hat seit der
vorigen TX-Auswahl auch ein COMPA stattgefunden, kann das nächste
COMPA frühestens 1.224 Takte nach dem kritischen TX gewählt werden.
Die frühere Bedingung, COMPA unter den letzten 24 Öffnungen zu finden,
entfällt für diese Klasse.

## Voraussetzungen

Arduino #2995, langer innerer X-Schritt und [Vorgängerrechnung](wait_activetail.md)
für TX an `0xe802`. P ist der unmittelbar vorige TX im selben Timer1,
T der betrachtete TX. S ist P selbst oder die letzte freie Öffnung ab
P vor T, an der kein vorrangiger Dienst gewinnt. Kein Timer3-Dienst.
Die autonomen E-Fristen mit I = 36 gelten ohne Verkürzung, Reset oder
Neufreigabe bis zur nächsten beanspruchten Auswahl. Die [Angebotsfrist
für UDRE0](later.md#betriebsbedingungen) und die [Sichtbarkeit bei der
Auswahl](wait_activephase.md) werden benötigt.

Der Schreibzugriff bei P ist nach 42 Takten abgeschlossen. Das Byte
wechselt bei c ins Schieberegister, P + 42 ≤ c ≤ P + 682. Bei freiem S
gilt zusätzlich S < c. Das Zielbyte endet bei T + x mit 1 ≤ x ≤ 84
und ohne älteren RX-Rückstand bei P und T. Die Phase r ist der Rest
von T + x − c bei Division durch 640. Gleiche Phase bedeutet r = 0.
Aus der eingestellten Baudrate folgt diese Bedingung nicht.

## Warum der späte COMPB nötig ist

Ohne COMPB nach S vergehen bis T bei S = P höchstens 320 Takte.
Bei freiem S sind es höchstens 236. Somit ist T + x − c positiv und
höchstens 320 + 84 − 42 = 362 bzw. 236 + 84 − 1 = 319. Kein positives
Vielfaches von 640 passt hinein. Der Schluss gilt unabhängig davon,
ob COMPA seit P eingetreten ist.

Wenn COMPA seit P stattgefunden hat, gibt es zwei Möglichkeiten.

* **Nach S.** Bis T vergehen nach COMPA-RETI höchstens sieben eigene
  Takte, 850 für COMPB einschließlich möglichem Überlauf und zweimal
  82 für RX. Die [Frist nach RETI](../advance/spacing.md) lässt den
  nächsten COMPA frühestens bei T + 2.321 − 1.021 = T + 1.300 zu.
* **Vor S.** Dann ist S frei. Nach S gibt es keinen weiteren COMPA,
  da T − P höchstens 2.129 ist. Die Folgen ohne COMPA kosten ab S
  höchstens 936 Takte. Für r = 0 gilt somit 0 < T + x − c ≤ 1.019
  und daher genau 640. Es folgt T − P ≤ 682 + 640 − 1 = 1.321.
  Vor dem ersten COMPA muss der schreibende TX mit mindestens 74
  Takten zurückkehren und ein Befehl ausgeführt werden. Mit mindestens
  2.470 Takten zwischen COMPA-Auswahlen liegt die nächste frühestens
  bei T + 75 + 2.470 − 1.321 = **T + 1.224**.

## Weitere Phasen und nächste Auswahl

Für beliebiges r betrachtet der [Prüfer](wait_activealigned.py) im
zweiten Fall die größte positive Zahl y mit diesem Rest unter der
Schranke 935 + TX. Dann ist T − P ≤ min(681 + 936, 682 + y − 1).
Die beiden Phasenspalten der Tabelle gelten unabhängig voneinander.
Nur die zweite setzt COMPA seit P voraus.

| TX bis | COMPB nach S zwingend | Für die angegebene COMPA-Frist genügt r | Nächster COMPA frühestens |
|---:|---|---|---:|
| 84 | 0 oder 363–639 | 0–42 oder 380–639 | 1.182 |
| 74 | 0 oder 353–639 | 0–52 oder 370–639 | 1.172 |

Für die [neun Sensor- und Heizpaare](wait_activegap.md) unter den
regulären Folge- und Timer3-Bedingungen gilt damit im jeweils
ausgewiesenen COMPA-Bereich Folgendes.

* Bei synchronisierendem COMPB seit P und den belegten Öffnungszeiten
  392, 394, 396, 398 reicht selbst ein sofortiger regulärer Timer1.
  Die erste RX-Auswahl liegt spätestens bei 84 + 501 + 392 + 204 =
  1.181 bzw. 1.171. Der nächste COMPB oder Überlauf folgt frühestens
  bei 1.904.
* Ohne diese Synchronisierung reicht sofortiger Timer1 bei acht
  Paaren. Bei `0xe802 × 0xe438` genügt Timer1 ab 1.102 bzw. 1.092 bei
  fortgesetzter Fahrt oder ab 1.123 bzw. 1.113 im breiten Modell.
  Ohne COMPB seit P gilt die [gesonderte Rechnung](wait_activetail.md)
  mit der früheren Grenze von 1.532 für COMPB und Überlauf.

Diese Aussage endet mit der ersten abgebauten Empfangslücke. Kein
Nachweis für einen ersten TX im Timer1, ein fehlendes COMPA seit P,
einen anderen Folgedienst oder die allgemeine Erreichbarkeit ab Start.

## Wiederholung

Nach [wait_activetail](wait_activetail.md#nachprüfung) und
[wait_activephase](wait_activephase.md#nachprüfung) mit aktiven Assertions.
Die [Gegenrechnung](wait_activealigned_test.py) zählt die absoluten
Zeiten bis zum RX-Ende und alle Dienstreihenfolgen für den Folgedienst.

```sh
python3 -B -m unittest joint.wait_activealigned_test
python3 -B joint/wait_activealigned.py | sha256sum
```

SHA-256 der sortierten JSON-Zeile mit LF
`12a678979e08eee36ffac0814d3c94f377c114f2c40ce44f9dbce4e8bfee338d`.
Keine bedingungslose Kürzung der Paarlisten und keine Hardwarefreigabe.
