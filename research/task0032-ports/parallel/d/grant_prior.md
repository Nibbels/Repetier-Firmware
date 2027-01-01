# Zwei frühere Timer1 vor der ersten Heizfreigabe

**Der Regler braucht in der betrachteten Klasse so viel eigene
Rechenzeit, dass zwei frühere Timer1 beendet sein müssen.**
Das schließt bei 16 Restenden ohne zusätzliche Drahtpause alle 640
ersten Phasen für den [vorbereiteten frühen B](early_current.md)
aus. Die Aussage braucht weder einen bestimmten TX-Zustand noch
eine obere Grenze für die gesamte Timer1-Laufzeit mit Verschachtelung.

## Zeitpunkt und Voraussetzungen

RF2000-X44 auf 1f6acee1 bzw. [137bd167](recheck.md).
Zeitnull und Schnitt s wie in [der Drahtrechnung](grant_min.md).
A muss für **denselben** Regleraufruf bis zur ersten Heiz-CLI
mindestens 6.698 reine Vordergrundtakte zeigen. Das ist der Wert
im [Pilot von A auf 4d246f50](https://github.com/Nibbels/Repetier-Firmware/blob/4d246f50831f7c1d623325a18ee8e262fc15ed16/research/task0032-ports/parallel/a/grant_bound.md).
Er ist keine Untergrenze aller Temperaturpfade.

* Im Vordergrund zu Zeitnull läuft Timer1 in CTC mit einem
  Zählerschritt pro CPU-Takt. Kein offenes altes Flag, TCNT1 ≤ TOP,
  TOP + 1 ≤ 3.001. OCIE1A bleibt außerhalb von Timer1 an.
  Keine fremden Eingriffe, kein Reset, kein verpasster TOP oder
  Zählerüberlauf. Ein Flag bleibt bis zur Vektorquittung erhalten.
  Für jeden zeitlichen Vergleich werden vier Takte Unsicherheit
  zugelassen. Bei einem kürzeren Eingangstakt muss der erste Treffer
  getrennt quittiert werden, bevor der nächste den Zähler zurücksetzt.
* Die [regulären Interruptbedingungen](wrap_current.md) gelten.
  Timer1 hat Vorrang. Der erste reguläre Aufruf erreicht den
  Leerlaufweg über 0xec26 mit mindestens 397 eigenen Takten.
  Er setzt einen wirksamen TOP aus einem Sollwert bis 3.000 oder
  der Anhebung auf die aktuelle Probe plus 128 bzw. 160. Der
  zweite braucht nur die reguläre Öffnung mit Durchlauf über
  0xe7a8. Eine bloße Fortsetzung mit stepperWait ist eingeschlossen.
* [HAL.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/Repetier/HAL.cpp#L688-L864)
  setzt im echten Leerlauf ohne Queue-Übernahme delay = 3.000.
  [CompareDeadline](https://github.com/Nibbels/Repetier-Firmware/blob/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3/Repetier/CompareDeadline.h)
  kann den Sollwert kürzen. Beim schnellen Pfad unter 3.000 sind
  zusätzlich 32 Takte für serviceTicks möglich. Es gilt die
  gewöhnliche Flagsemantik beim Wechsel des TOP auf 61.000
  und beim abschließenden Schreiben. Ein dazwischen eingetretener
  Vergleich nach der ersten Vektorquittung fällt in den Fall mit
  wartendem Flag.

## Rechnung in reinen Vordergrundtakten

Mit höchstens 994 geschlossenen Vordergrundtakten inklusive EEPROM
und je sechs für einen angeschnittenen und einen fortgesetzten
Befehl genügen M = 1.006 ab sichtbarem, freigegebenem Flag bis
zur Auswahl. Der schon laufende niedrigere Interrupt kostet keine
Vordergrundzeit. Kein niedrigerer kann danach bei wartendem Timer1
neu eintreten. In echter Zeit genügen bis zur ersten Quittung
1.567 für einen solchen Dienst, M und zehn für den Eintritt,
insgesamt 2.583. Somit ist eine Zusammenfassung des ersten mit
dem nächsten Treffer bei einer unveränderten Anfangsperiode ab
2.588 ausgeschlossen. Bei kürzeren Perioden ist dieser Teil
gesondert zu zeigen.

Zum ersten Eintritt genügen 3.005 + M = 4.011 Vordergrundtakte.
Bis zur zweiten Auswahl ergeben sich drei Fälle.

| Zweiter Termin | Obere Grenze der Vordergrundtakte seit Null |
|---|---:|
| Bereits im ersten Aufruf fällig | 4.011 + M = 5.017 |
| TOP durch die letzte Probe angehoben | 4.011 + 160 + 4 + M = 5.181 |
| Unangehobener TOP, nach dem ersten RETI fällig | 3.005 + 3.005 − 397 + M = 6.619 |

In der letzten Zeile läuft der Zähler ab dem ersten Treffer weiter.
Bis zum zweiten sind höchstens 6.010 Takte echter Zeit vergangen.
Der erste Aufruf liegt vollständig darin. Seine 397 Takte fehlen
dem Vordergrund. Im zweiten Fall beginnt das 164-Takte-Fenster
schon an der Probe innerhalb des Aufrufs. Die Obergrenze bleibt
daher auch bei später Rückkehr gültig.

**6.619 < 6.698.** Auch die zweite Auswahl erfolgt vor der
Unterbrechung an der Heiz-CLI. Nur der Vordergrund kann die
fehlenden 79 Takte ausführen. Beide früheren Timer1 sind dann
abgeschlossen. Bei nur 285 für den ersten würde die letzte Zeile
6.731 ergeben, bei einer Anfangsperiode von 3.080 schon mit 397
genau 6.698. Der Schluss wäre jeweils offen.

## Folge für die restlichen Byteenden

Es gelten weiterhin die Bedingungen von [grant_min](grant_min.md)
an den Empfänger und das B-Raster. Mit einem früheren Leerlauf-
und einem regulären Dienst genügen bei freiem B an s für 16 Enden
erste Phase plus Drahtpausen bis 809. Auch bei noch offenem B
an s gilt das mit einer zusätzlichen Schranke von 65 Takten Pause
zwischen dem 13. und 14. Byteende.

* Bei höchstens zwölf bisherigen Enden reicht die einfache
  Rechnung bis 1.135. Für 13 bisherige genügen mindestens 8.897
  Takte bis s einschließlich eines bereits bezahlten B.
* Liegt Ende 13 bis einschließlich 8.192, liegt Ende 14 spätestens
  bei 8.192 + 640 + 65 = 8.897. Sonst muss der zweite B bereits
  vor der Auswahl für Ende 13 gewonnen haben. Dann gilt
  s ≥ 8.897 + 232 = 9.129 ≥ 809 + 13 × 640.
* In beiden Fällen widerspricht ein erst nach s eintreffendes
  Ende 14 der Rechnung. Ohne Grenze für die letzte Pause genügen
  bei offenem B erste Phase plus Pausen bis 577. Bei 17 Restenden
  reichen unter denselben Annahmen bis 251.

Die Rechnung schließt die notwendige Restmenge für diese
Verdrängung aus. Ein einzelnes zu spät gelesenes Byte, ein bereits
offener RX an s oder ein neues ACK-Fenster bleiben getrennt.

## Reproduktion

[Prüfer](grant_prior.py) und [Grenztests](grant_prior_test.py)
ab `research/task0032-ports`, Python 3.12, Assertions aktiv.
Die Eingangsgrenzen stammen aus [grant_min](grant_min.py) und
[wrap_current](wrap_current.py). Geprüft werden auch eine Rückkehr
nach dem zweiten Solltermin, die Gleichheit am zweiten B sowie
die erste ungedeckte zusätzliche Drahtpause.

```sh
python3 -B -m parallel.d.grant_prior
python3 -B -m unittest parallel.d.grant_prior_test
```
