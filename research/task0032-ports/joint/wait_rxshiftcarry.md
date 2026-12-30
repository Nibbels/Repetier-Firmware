# X44 · Restarbeit eines älteren COMPB in N136

**Die erste Lesung benötigt unter den unten genannten Eingaben
höchstens 1.275 von 1.279 Takten.** Die zweite und dritte Lesung
liegen bei höchstens 1.713 und 1.797 von je 1.919 Takten. Der
[Prüfer](wait_rxshiftcarry.py) rechnet mit dem
[Timer0-Kalender](wait_rxshiftgrid.md) des Arduino-Builds #2995.
Der Aufruf `reads(first,calendar,clock,allowed)` nimmt die
tatsächlichen Preise und Termine des aufrufenden Prüfers entgegen.

## Durchgehende Wartezeit

Sei t ein Byteende und f das Flag von COMPB. Für die erste
Lesung reicht die Betrachtung der Auswahl bis u = t + 1.246.
Wenn B bei t noch stört, war B seit f durchgehend fällig oder
bereits aktiv. Ab f bis t kann kein neuer UART-Dienst ausgewählt
werden. Ab t gilt dasselbe wegen der wartenden ersten Lesung.
Die [Rechnung ab dem B-Flag](wait_rxnextjoint.md) setzt
u − f < 2.470 voraus, damit höchstens eine neue COMPA-Auswahl
möglich ist.

Für ältere Flags beginnt die Rechnung bei **s = max(f, u − 2.469)**.
Dadurch bleibt s ≤ t und dieselbe Aussage gilt ab s. Ein bereits
laufender Dienst ist zulässig. Für den Anschnitt genügen 231 Takte
für einen Puls oder die kürzeren UART- und Überlaufdienste.
Ein laufender COMPB ist im vollen Preis für B enthalten.
Der verbliebene Weg im alten Timer1 und eine mögliche neue
Auswahl von Timer1 bleiben vollständig in der
[Öffnungskurve](wait_rxjoinrx.md). Diese Rechnung erfordert
keine Beobachtung eines leeren Empfangspuffers bei s.

Für die erste Lesung mit Abschaltung, B30048 und O8141 unterscheidet
der Prüfer zwei Fälle.

* Ist B schon vor t fertig, reichen 84 + 558 + 80 + 145 + 33 = 900 Takte.
* Andernfalls kosten Pulsrest, drei Verdrängungen, B, O,
  Abschaltung und Lesen zusammen höchstens
  231 + 734 + 498 + 80 + 145 + 33 = 1.721 Takte ab s.
  Vom Ergebnis ab t gehen t − s Takte ab.

## Bedingte Rechnung für N136

Die Termine stehen relativ zum ersten Byteende bei C + 12.936.445.
Für das Rechenbeispiel liegt der erste Timer1 bei −974. Zwei
Abstände von mindestens 572 + 2.953 − 4 und 527 weitere eigene
Takte bis zur Timerprobe ergeben frühestens +6.595 für den
einzigen positiven Puls und +9.065 für die Abschaltung. Bei den
ersten 13 Byteenden ist die Abschaltung damit für die erste
Lesung ausgeschlossen. B30048 folgt bei +7.645, O8141 bei
+7.581. Die breiten Rückkehrgrenzen sind 1.371 bzw. 1.456 Takte.

| Byteende | t | u | s | t − s | Mit Abschaltung und möglichem Paar |
|---|---:|---:|---:|---:|---:|
| 14 | +8.320 | +9.566 | +7.645 | 675 | 1.046 |
| 15 | +8.960 | +10.206 | +7.737 | 1.223 | 900 |

Die höchste erste Lesefrist ergibt sich beim
[Puls innerhalb seines Timer1](wait_rxpostpulse.md) aus
84 + 349 + 231 + 578 + 33 = 1.275. Die Bewegungswege, die Lage
des Pulses, die Rückkehrgrenzen und die enge Vordergrundkurve
sind beim Einsatz dieses Rechenbeispiels gesondert nachzuweisen.
Die Zahlen allein schließen weder N136 noch den Hardwaretest ab.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions.

```sh
python3 -B -m unittest joint.wait_rxshiftcarry_test joint.wait_rxnextjoint_test joint.wait_rxshiftgrid_test
python3 -B joint/wait_rxshiftcarry.py | sha256sum
```

Die [Tests](wait_rxshiftcarry_test.py) prüfen auch ein früheres
OFF, ein falsches Paar und einen zusätzlichen Takt über der
Lesefrist. SHA-256 von WAIT_RXSHIFTCARRY samt LF ist
`16dda89c8c62e008d75a759a5eff354b0258d0f62abe35fad2d5f461280a0c47`.
