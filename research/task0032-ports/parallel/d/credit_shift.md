# Vorzeitiges ok 59 verschiebt das Fenster auf N60 bis N64

**Bei der vorgezogenen Quittung genügen 6.638 Reglertakte und
zwei reguläre Timer1-Aufrufe für höchstens zwei verbleibende Enden
bis N64.** Bei 84 Zwischenbytes vor ok 60 und einem oder zwei
alten Enden nach der TX-Auswahl liegt das erste Ende von N65
frühestens bei +5.558. Die beiden Aussagen verlangen dieselbe
Reihenfolge wie in [Cs vorgezogenem Fall](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/credit_pre.md).
In der dortigen Fahrt selbst wird der Regler in dieser Lage
nicht betreten.

## Getrennte Nachweise für den gleichen Reglerweg

RF2000-X44 Solo, f37aed6b, Arduino #3006 und Native #1442.
CPU-Takte bei 16 MHz. Im gesunden V1-Fünfermodell liegt die
letzte vollständige Quittung für N59 vor. N60 bis N64 umfassen
wieder fünfmal 19 Byte. Für die ersten beiden Rechnungen keine
zusätzlichen Hostpausen nach Beginn von N59. Erfolgreicher
erster ACK-Versuch auf dem geprüften Pfad von C. Für frühere
Kreditbindungen gelten die Zeitbedingungen aus Cs Rechnung.

* R liegt mindestens 67 Zeichenzeiten nach dem vollständigen LF59.
  Mit der [geprüften Antwortzeit](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/current_floor.md)
  von 2.069 bis zum TX-Kopf ergeben sich mindestens 2.315 bis
  zur Auswahl und 2.357 bis zum Schreiben von o. Das letzte Ende
  von N64 liegt höchstens 88 × 640 − 2.357 = 53.963 hinter LF59.
  Auch die Kreditglieder bis 80 × 640 passen darunter.
* Ab R bleiben höchstens 11.083. Bei 18 Enden kommt das erste
  spätestens nach 203. Die [Umkehrung](credit_x.md) liefert
  für höchstens zwei Enden nach der produktiven TX-Auswahl s
  **F + W ≥ 7.208**. Die Bedingungen des X-Schnitts einschließlich
  freier Empfangshardware und der B- und RX-Arbeit gelten weiter.
* Die [Timer1-Rechnung](credit_tx.md#zwei-frühere-timer1) benötigt
  für zwei frühere reguläre Aufrufe bei P0 und P1 bis 3.001
  höchstens 6.403 Vordergrundtakte in der Gegenannahme. Bei
  F ≥ 6.638 sind wegen F > 6.529 mindestens 17 Restenden für
  diese Gegenannahme nötig. Damit ist der Abzug der vier RX
  wieder zulässig. Zweimal 285 genügt hier bereits für W.
  Eine bestimmte Bedienzahl des TX-Rings wird nicht gebraucht.
* Für N65 wird das LF60 benötigt. Bei m Bytes zwischen LF59
  und dem Anfang von ok 60 gilt die [Abstandsrechnung](credit_next.md)
  mit 53.963 anstelle von 54.132. Bei m = 84 sind es mindestens
  5.557 vom letzten Ende N64 bis zum ersten Ende N65. Auch hier
  genügen 81 für den Ausschluss eines dritten Endes bis +4.084.
  Das setzt ein oder zwei alte Enden ab s + 1 voraus.

## Zusatzpause vor N64 als eigene Klasse

Für die veröffentlichten Zeitpunkte bei S = 144.024.319 werden
LF59 = S + 30.519 und Ende N63 = S + 65.280 festgehalten.
Ab dem frühesten angenommenen R = S + 73.399 liegt das Ende von
N64 spätestens bei +4.041 + p, wenn dessen Start um p Takte
verschoben wird. Bis einschließlich p = 8.119 startet N64 noch
spätestens am frühesten R. Alle positiven Restenden gehören nur
zu diesem Paket. Die folgende Tabelle gilt bis N64. Die spätere
N65-Freigabe ist bei einer solchen Pause erneut zu prüfen.

| Mindestens F + W ab R | p höchstens für zwei verbleibende Enden bei s |
|---:|---:|
| 6.529 | 6.281 |
| 6.585 | 6.337 |
| 6.638 | 6.390 |
| 6.704 | 6.456 |
| 7.208 | 7.042 |

Bei 6.200 sind 17 Enden möglich. In diesem Fall hat das erste
höchstens einen Takt Abstand. Bis 6.281 bleiben es höchstens 82.
So deckt die Arbeit für 16 Enden mit beliebiger Phase auch diese
17er-Gruppe ab. Die Verschiebung ist eine Rechnung mit festgehaltenen
Bezugspunkten. Eine Änderung von p kann die reale Ausführung ändern.

## Welche Kombinationen C ab Reset beobachtet hat

[Vier Reglerlagen auf #3006 bei offenem Z](https://github.com/Nibbels/Repetier-Firmware/blob/264901115f1be948b1ebb990144fc832ab2a9346/research/task0032-ports/parallel/c/current_reg.md).
Bei S = 144.798.601, 144.806.601 und 144.812.601 liegen bereits
alle 95 Folgebytes im Ring. Die eigenen Takte bis zur ersten
Heiz-CLI betragen jeweils 6.714. Ab der zweiten Heizstelle kommt
das erste Ende von N64 nach 20.560, 22.436 bzw. 22.775 Takten.

Bei S = R = 144.860.601 laufen bis zur ersten Heizstelle nur
6.702 Vordergrundtakte. Die Quittung reicht erst bis N57.
Der erste TX beginnt nach beiden Heizstellen. Das Ende von N60
liegt einen Takt hinter der zweiten Heiz-CLI. RX liest bei +423,
endet bei +472 und lässt 169 Takte bis zum nächsten Ende.
COMPA ist gesperrt und der E-Saldo ist null. Weder 6.704 als
allgemeines Minimum noch die Kombination mit neuem E lässt sich
hieraus ableiten.

## Wiederholung

C_DIR ist research/task0032-ports auf
`264901115f1be948b1ebb990144fc832ab2a9346`.
[Weitere Eingaben](credit_x.md#wiederholung). D hat die
bedingte Rechnung von C ohne Rohaufnahme ausgeführt. Die obigen
Messwerte sind auf die veröffentlichten Berichte und Prüfer von C
bezogen. [Tests](credit_shift_test.py) prüfen alle Nachbargrenzen
der Zusatzpausen in Vorwärtsrichtung. [Ergebnis](credit_shift.py)
mit LF, SHA-256
`16079ae847209af96f97aa5ec8055a3e4f68abfbb81a82c05e9effc19d882fa1`.

```sh
set -e
(cd "$C_DIR" && python3 -B -m parallel.c.credit_pre)
python3 -B -m parallel.d.credit_shift "$C_DIR/parallel/c" "$OUT/prior.json" "$OUT/3006.json"
python3 -B -m unittest parallel.d.credit_shift_test
```
