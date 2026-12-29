# X44 · PWM vor dem letzten Extruderdienst

**Bei fortgesetzter Fahrt reicht ein ausgeglichener Z-Korrekturwert
an den erreichten Vergleichen auch dann, wenn vor dem letzten COMPA
noch ein COMPB lief.** Das Ergebnis gilt für den [erneuten TX](later.md)
bis zur ersten Empfangslücke. Die Grenze für das nächste Sendeangebot
bleibt 640 CPU-Takte ab Ende der vorherigen UDR0-Schreibung.

Zwischen den beiden unmittelbar aufeinanderfolgenden TX-Auswahlen
im selben alten Timer1 muss ein COMPA (A) liegen. Mindestens ein A
muss nach dem letzten etwaigen COMPB (B) in diesem Abschnitt liegen.
Ein älterer, später abgearbeiteter Überlauf (O) bleibt erlaubt.
Die [Z-Bedingung](later_again.md) gilt nur für die dort bezeichneten
Tests. Alle übrigen Bedingungen zur E-Uhr, zum PWM-Raster, zu den
Diensten und zum RX-Eingang bleiben bestehen. Die Aussage belegt
keine dieser Vorgeschichten für einen konkreten Druck.

| Bei TX bis 84 | Breit offen | Fortgesetzt offen |
|---|---:|---:|
| A zwischen den TX, beliebige Reihenfolge mit B, Sendeangebot fristgerecht | 142 | 114 |
| Dazu kein B nach dem letzten A | 39 | 25 |
| Außerdem Z ausgeglichen, vor Berücksichtigung der nächsten B-Phase | 3 | 1 |
| Mit dem Phasennachweis bei fortgesetzter Fahrt | 3 | 0 |
| Z ausgeglichen und QueueTaskId null | 1 | 0 |

Jede Angabe ist eine Obergrenze für die Zahl offener Paare unter den
genannten Bedingungen. Bei TX bis 74 liefert die gleiche Rechnung
für die zweite Zeile 35 und 20 Paare. Das letzte breite Paar in der
letzten Zeile bei TX bis 84 ist weiterhin
[`0x2d216 × 0x27812`](heatwait_marker.md).

## Höchstalter des letzten A

[Die Rückwärtsrechnung](later_order.py) unterscheidet zwei Fälle.
Ohne B gilt die [vorherige Prüfung](later_again.md). Mit B benötigt
ein sendender TX samt Folgebefehl mindestens 75 Takte, B mindestens
232 und A mindestens 121. Der letzte A kann daher frühestens bei 428
abgeschlossen sein. Die 232 sind am verknüpften Interruptgraphen
einschließlich seiner Schleifen geprüft. Die Kostensumme eines Pfads
erreicht die Grenze. Rückwärts berechnete Abstände beweisen sie an
jeder Kante auch nach unten.

Bei spätestens 682 Takten ist das nächste Sendeangebot sichtbar.
Endete der letzte A vor der früheren Öffnung des
[Rückblicks](later.md#von-der-letzten-udr0-schreibung-rückwärts),
zählen ab dem letzten RETI höchstens 681 − 428 Takte bis dorthin.
Sonst genügt schon die Zeit ab dieser Öffnung. Danach kommen noch
die Eigenzeit des restlichen Weges, höchstens ein O, die bisherigen
RX und höchstens ein Timer3 infrage. Die Obergrenze für den ganzen
eigenen Weg begrenzt zugleich die eigenen Takte nach A. Wir ziehen
das Höchstalter von den geprüften 2.321 Takten ab RETI ab und nehmen
die schwächere der beiden garantierten Fristen mit und ohne B.

## Das letzte Heizpaar bei fortgesetzter Fahrt

Für `0xec26 × 0xe438` prüft der [Zusatzlauf](later_pwm.py) die
vier aufeinanderfolgenden Öffnungen an den NOPs bei `0xec1e`,
`0xec20`, `0xec22` und `0xec24`. Der gesamte Zugang zum zweiten
TX dauert hier höchstens 2.217 Takte. Daher können höchstens drei
frühere RX auftreten. Ein vierter und das Zielbyte bräuchten
mindestens 2.561 Takte. Zwei Fälle genügen.

1. Liegt die erste der vier Öffnungen spätestens bei 681 oder endet
   der letzte A erst ab dieser Öffnung, genügen ab seinem RETI
   681 − 428 + 4 + 87 + 3 × 82 + 111 = **701** Takte.
2. Andernfalls wartet TX an allen vier Öffnungen. Nur O und drei RX
   können ihn dort noch verdrängen. Ein Timer3 nach dem letzten A
   müsste vor der ersten dieser Öffnungen beginnen. An seiner Auswahl
   wäre wegen des RX-Vorrangs kein Rückstand möglich. Die drei RX
   und das Zielbyte bräuchten dann mindestens 1.921 Takte. Bis zum
   Ende des Ziel-TX bleiben aber höchstens 111 + 693 + 87 + 3 × 82 + 84
   = 1.221 Takte. Ohne Timer3 beträgt das Höchstalter nach A
   693 + 87 + 3 × 82 = **1.026** Takte.

Somit bleiben ab TX mindestens **2.321 − 1.026 = 1.295** Takte bis A.
Der frühere B kann sein Flag frühestens einen Takt nach dem vorigen TX
bekommen haben. Bis zum nächsten B bleiben mindestens
4.096 + 1 − 2.217 = **1.880** Takte. Damit sind noch 8.868 der 10.196
gemeinsamen Phasen möglich. Die [Gegenprobe](later_pwm_test.py)
vergleicht den Filter mit allen 16.384 Positionen. Bei ausgeglichener
Z-Korrektur und höchstens 431 Takten bis zum alten RETI genügen nun
1.238 Takte bis A bei TX bis 84 und 1.228 bei TX bis 74. Bei jeweils
einem Takt weniger bleibt mindestens eine Phase offen. Ohne B gelten
die bisherigen 1.641 Takte und alle 10.196 gemeinsamen Phasen.

Die Prüfung läuft in der [gemeinsamen Rechnung](extend.py).
`laterOrder.settled` enthält den Stand vor der Phasenprüfung,
`settledAfterPhase` und `phaseCheck` deren Ergebnis bei fortgesetzter
Fahrt. Die [Grenztests](later_order_test.py) prüfen auch den Wechsel
der RX-Anzahl bei einer Verschiebung um einen Takt. `releaseProof=False`.
