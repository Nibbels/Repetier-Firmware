# X44 · Wann die Reihenfolge der Timer0-Dienste offenbleiben darf

**Bei fortgesetzter Fahrt und ausgeglichener Z-Korrektur sind unter den
folgenden Bedingungen alle Paare bis zur ersten Empfangslücke abgedeckt.
COMPB darf auch nach COMPA laufen.** Die beiden Fälle für Arduino #2995
haben unterschiedliche Startpunkte.

* Beim [erneuten TX](later.md) liegen die beiden unmittelbar aufeinander
  folgenden TX-Auswahlen im selben alten Timer1. Zwischen ihnen lief
  mindestens ein COMPA (A).
* Beim [ersten TX](txforward.md) ist UDR0 an der ersten Öffnung
  `0xe7a4` noch belegt. **Mindestens ein A lief ab dieser Öffnung**
  vor der betrachteten TX-Auswahl. Ein A davor allein genügt hier nicht.

Es gelten die [Betriebsbedingungen](later.md#betriebsbedingungen)
einschließlich der wachen CPU, der autonomen E-Uhr mit I = 36 ohne
Neufreigabe oder Verkürzung, des warmen PWM-Rasters und der 10.196
gemeinsamen Phasen. RX ist an beiden TX-Auswahlen ohne Rückstand,
die Byteenden liegen mindestens 640 Takte auseinander. Das Zielbyte
endet während des betrachteten TX. UDRE0 wird spätestens 640 CPU-Takte
nach Ende der vorigen Schreibung wieder sichtbar. Die zeitlichen und
funktionalen Voraussetzungen müssen über das jeweils untersuchte
Intervall gelten.

Die [Z-Bedingung](later_again.md) schließt hier auch die erreichten
Vergleiche **vor** TX im aktuellen Timer1 ein. An diesen Stellen
müssen Z-Ziel und ausgeführte Korrektur gleich sein. Eine Pause bleibt
zulässig. Der [Prüfer](later_quiet.py) verfolgt beide 32-Bit-Differenzen
ab `0x310c8` und `0x1fe8a` einschließlich des Rückgabewerts null,
des Sprungs bei `0x31108` und des Zweigs bei `0xec84`.
Keine dieser Voraussetzungen wird für alle Druckzustände angenommen.

## Letzter COMPA vor einem COMPB

Die [bisherige Reihenfolge](later_order.md) und die entsprechende
[Prüfung für den ersten TX](txforward.md) erfassen bereits den Fall
ohne COMPB (B) nach dem letzten A. Für die andere Reihenfolge
prüfen [later_lease](later_lease.py) und [first_lease](first_lease.py)
drei Fälle. Das Flag des früheren B kann frühestens einen Takt
nach der vorigen TX-Auswahl bzw. nach der letzten freien Öffnung X
gesetzt werden. Das nächste Flag folgt mindestens 4.096 Takte später.
Von den 4.097 Takten ab dem jeweiligen Ausgangspunkt wird die bereits
bis TX verbrauchte Zeit abgezogen.

1. Ohne Synchronisierung im früheren B und ohne Timer3 kosten B und
   Überlauf zusammen höchstens 695 Takte. Für beide zusammen genügen
   auch 584 + 87. Die volle Heizprobe bleibt möglich.
2. Mit Synchronisierung kostet die Gruppe höchstens 850 Takte. Die
   [gleiche Heizfreigabe](booking.md) kann im untersuchten Abschnitt
   nur einmal verwendet werden. Selbst die Obergrenze
   `2.897 + 2.560 + 1.567 + 691` bleibt unter 8.192. Für die Sperre
   bei `0xe438` genügen dann 392 Takte.
3. Bei einem im betrachteten Timer1 nach der vorigen TX-Auswahl
   und frühestens ab dem ersten NOP tatsächlich
   bedienten Timer3-Vergleich bleiben 111 Takte dafür und die vollen
   850 Takte für die Gruppe erlaubt. Das gesetzte Byte bei `0x0809`
   bleibt bis zur Prüfung erhalten. Der Aufruf bei `0xe43a` liefert
   null. Beide frühen Rückwege kosten zusammen mit den überzähligen
   Zweigen höchstens 109 Takte, angesetzt werden 120. Spätere Sperren
   behalten die Grenze für die abgelehnte Freigabe. Der nachfolgende A
   kann bei `0xd934` den Impulsweg nicht erreichen und kostet höchstens
   162 Takte. Vorausgesetzt bleiben die geprüften Schreiber und gültige
   Objekte sowie das AVR-Nullregister an den geprüften Stellen.

## Wie die knappe Grenze entsteht

Vom Ende eines A bis zum nächsten A bleiben mindestens 2.321 Takte.
Ab seiner Auswahl sind es mindestens 2.478 einschließlich acht Takten
Eintritt. Bei `0xec26` und `0xe7f6` liegen ab dem ersten NOP höchstens
174 bzw. 177 eigene Timer1-Takte. Bei `0x28454` sind es 326 im Aufruf
über `0x31468`. Diese drei Teilgraphen sind azyklisch. Für die übrigen
Aufrufe und `0xe802` begrenzt der Prüfer die letzten sieben
Pflichtöffnungen auch bei Schleifen.

Beim erneuten TX sind bis zu vier frühere RX möglich. Für `0x28454`
ohne Synchronisierung und Timer3 gibt es zwei Möglichkeiten.

* Nach dem letzten A sind alle Pflichtöffnungen belegt. Dann kosten die
  letzten sieben Öffnungen höchstens `162 + 695 + 4 × 82 = 1.185` Takte.
  Ab TX bleiben mindestens 1.136 Takte bis zum nächsten A.
* Sonst liegt die letzte freie Pflichtöffnung X spätestens bei
  `42 + 640 − 1 = 681`, gerechnet ab der vorigen TX-Auswahl. Dort war
  kein RX anhängig. Da `1.185 + 84 < 1 + 2 × 640`, kann vor dem
  Zielbyte noch höchstens ein RX hinzukommen. Ab X genügen
  `max(8 + 693 + 82, 10 + 582 + 87 + 82) = 783` Takte.
  Die erste A-Auswahl lag frühestens bei 75. So bleiben mindestens
  `75 + 2.478 − 681 − 783 = 1.089` Takte.

Die Tabelle zeigt **verfügbar / erforderlich** ab erneutem TX bis A
bei fortgesetzter Fahrt, TX bis 84 und Vordergrund `0xe438`. Die
Anforderung 1 lässt A bereits im ersten Takt zu. Für diese Zusatzprüfung
bleiben die älteren, längeren Dienstzeiten angesetzt.

| Stelle | Ohne Synchronisierung | Mit Synchronisierung | Mit Timer3 |
|---|---:|---:|---:|
| `0xec26` | 1.288 / 1.238 | 1.133 / 1.110 | 1.022 / 636 |
| `0xe7f6` | 1.285 / 1.037 | 1.130 / 1 | 1.019 / 1 |
| `0xe802` | 1.093 / 1.031 | 622 / 1 | 622 / 1 |
| `0x28454` über `0x31468` | 1.136 / 1.092 | 981 / 1 | 788 / 1 |
| `0x28454` übrige Aufrufe | 1.089 / 1.088 | 385 / 1 | 385 / 1 |

Beim ersten TX beginnt A frühestens bei 201. Nach der letzten freien
Öffnung ohne weiteres B greift bereits der frühere Nachweis. Folgt B
sowohl auf X als auch auf A, genügt bei `0x28454` ohne Synchronisierung und Timer3 ein Abstand von mindestens 1.215 Takten. Bei den zwei kurzen
Einstiegen ohne Timer3 passen nach X einschließlich A höchstens zwei
frühere RX. Liegt A vor X, kann bis X nur ein RX zurückkehren, weil
`641 + 66 > 681`. Nach X ohne A bleibt höchstens einer übrig,
denn `177 + 850 + 2 × 82 + 84 = 1.275 < 1.281`. Mit Timer3 dürfen es
vier sein. Bei `0x2d216` passen nach A höchstens zwei weitere Dienste.
Ohne Synchronisierung und Timer3 genügen dafür zusammen 695 + 87 Takte.

Die Berichte `laterQuiet` und `firstQuiet` vereinigen jeweils die
offenen Paare beider Reihenfolgen. Die [Tests](lease_test.py) prüfen
unter anderem die RX-Zahlen unabhängig. Die allgemeine Paarliste
bleibt für andere Vorgeschichten bestehen. Die Untersuchung umfasst
weder eine beliebig lange Empfangsfolge noch die gesamte Timerverteilung.
`releaseProof=False`.
