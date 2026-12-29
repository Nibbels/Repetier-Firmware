# X44 · Wenn COMPA schon vor dem vorigen TX lief

**Bei fortgesetzter Fahrt genügt ein hinreichend junger COMPA vor der
vorigen TX-Auswahl.** Ein weiterer COMPA zwischen den beiden TX ist
zulässig. Auf 2.668 der 10.196 gemeinsamen Phasen lässt sich die dafür
benötigte COMPB-Bedingung direkt am Ziel-TX prüfen. Auf den übrigen
Phasen genügt die entsprechende Prüfung der Vorgeschichte.

A bezeichnet COMPA, B bezeichnet COMPB und O den Überlauf von Timer0.
P ist die unmittelbar vorherige TX-Auswahl, T der untersuchte TX im
alten Timer1. P hat UDR0 beschrieben. Das Alter wird **bei P** gemessen.
Je eine der beiden Altersgrenzen pro TX-Preis genügt.

| Fahrt | TX 84 ab A-Auswahl | TX 84 ab A-RETI | TX 74 ab A-Auswahl | TX 74 ab A-RETI |
|---|---:|---:|---:|---:|
| Erster TX, UDR0 am ersten NOP voll | 298 | 141 | 308 | 151 |
| P und T im selben Timer1 | 423 | 266 | 433 | 276 |
| Wie zuvor, Z schon vor T bei `0xec26` ausgeglichen | 700 | 543 | 710 | 553 |

Der [Prüfer](txolder.py) verwendet die Bedingungen für den
[ersten TX](txforward.md) oder einen [weiteren TX](later.md) auf
Arduino #2995. UDRE0 wird spätestens 640 CPU-Takte nach Ende der
Schreibung wieder sichtbar. Die autonome E-Uhr mit I = 36 muss ab dem
älteren A durchgehend gelten. Dazu gehören die volle Wartezeit und das
Ausbleiben einer fremden Neufreigabe. Für die erreichten [Z-Vergleiche
nach T](later_again.md) gilt die ausgeglichene Korrektur. Nur die
letzte Zeile braucht auch die [Gleichheit vor T](later_quiet.py)
auf dem Weg nach `0xec26`.

Auf dem Stand mit 214 offenen Paaren bei TX bis 84 deckt die erste
Zeile die 169 nach der Prüfung des vollen UDR0 verbleibenden Paare
ab. Die beiden Folgezeilen decken jeweils alle 214 ab. Bei TX bis 74
sind es 164 bzw. 209. Breit bleiben bei 84 die drei Paare
`0xec26 × 0xe438`, `0xec26 × 0x27812` und `0x2d216 × 0x27812` für
die gesonderten Grenzen im Bericht. Bei 74 bleibt breit allein
`0xec26 × 0x27812`. Die Tabelle ist auf Fahrt beschränkt.

## Wann die COMPB-Bedingung gilt

Es genügt, wenn das nächste B-Flag spätestens 2.214 Takte nach T
sichtbar wird. Der Grund liegt im festen Raster von 4.096 Takten.
Ein B in einem höchstens 1.882 Takte langen Abschnitt mit anfangs
freiem B-Flag könnte seinen Nachfolger frühestens
`4.097 − 1.882 = 2.215` Takte nach T haben. Die Gleichheit bei
2.215 genügt daher nicht. Für die einzelnen Stellen nennt
`sufficientNextBAtMost` auch größere zulässige Werte.

Alternativ genügt auf **allen** gemeinsamen Phasen, dass zwischen P und
T kein B ausgewählt wurde. Bei den längeren Wegen genügt häufig ein
späterer Ausgangspunkt X. Das kennzeichnet der Bericht je Stelle mit
`noBFrom`. X ist die letzte garantierte Öffnung vor T ohne A, B, O
oder RX, oder eine noch spätere Timer3-Auswahl. Bei einem wiederholten
TX ohne solche Öffnung gilt X = P. Die Ausnahmen mit Prüfung direkt
ab P gelten für die kurzen Zugänge und den verkürzten Z-Weg.

An X war O frei, sonst hätte O Vorrang gehabt. Ein neuer O müsste vor
T bedient werden. Sein B-Flag folgt nach 64 Takten. Schon der kürzeste
geprüfte O braucht vor RETI 67 eigene Takte. Das zugehörige B wäre bis
dahin entweder bereits bedient oder noch vor TX an der Reihe. Deshalb
schließt ein fehlendes B nach X auch O nach X aus.

## Zwei Fälle für die Uhr

Aus dem früheren A folgen [2.478 Takte ab Auswahl](../solo_auto_cooldown.md)
einschließlich der acht Eintrittstakte oder [2.321 Takte ab
RETI](booking.py) bis zum frühesten weiteren A. Die beiden Altersgrenzen
unterscheiden sich daher um 157. Mit h als Alter ab RETI und D als
Zeit von P bis T gelten folgende Rechnungen.

1. Ohne weiteren A bis T bleibt für den folgenden A mindestens
   `2.321 − h − D`. Ohne B nach X sind nur noch RX und bis zu 111
   Takte für einen Timer3 zu bezahlen. Die [Rückwärtsrechnung](txforward.md)
   prüft die Zahl der RX ab X erneut. Am ersten TX bei `0x2d216` sind
   es ohne Timer3 höchstens `681 + 179 = 860` Takte bis T. Die dort
   benötigten 1.320 Takte bei TX bis 84 lassen `h ≤ 141` zu. Beim
   wiederholten TX in `0xec26` sind es 682 Takte und eine benötigte
   Grenze von 1.373. Das ergibt `h ≤ 266`. Beim früheren Z-Ausgleich
   genügen dort 258 Takte von P bis T. Dann begrenzt `0x28454` mit
   `2.321 − 686 − 1.092 = 543` das gemeinsame Alter. Mit Timer3
   prüft der Lauf getrennt den [gesetzten Heizfehler](later_lease.py).
2. Lief zwischen P und T ein A, ist der folgende A frühestens bei
   `2.321 − h + 2.478 − D` möglich. Dafür wird D erneut mit A und
   beliebigem B berechnet. Die unabhängige Rückwegprüfung behält den
   vollen Preis ohne Verkürzung durch einen Heizfehler.

Die erste Schätzung mit möglichem A verwendet eine früheste Auswahl
bei 201 ab P. Das ist mit sämtlichen Altersgrenzen der Tabelle gesichert. Beginnt
der Rückblick vor P, ist der gesamte frühere TX bereits nach höchstens
84 Takten beendet. Das bleibt innerhalb der angesetzten 681 Takte.
Bei erzwungener freier Öffnung kann jede spätere Pflichtöffnung
höchstens einen vorrangigen Dienst aufnehmen. Traten sowohl O als
auch B auf, fällt B dabei in die Gruppe mit höchstens 739 Takten.
Ohne O fällt auch dessen Öffnung weg. Der längste benötigte Abstand
zum früheren B folgt bei `0xe7f4` aus
`111 + 675 + 850 + 3 × 82 = 1.882`.

## Wann ein weiterer A sogar ausscheidet

Bei einem nächsten B bis Takt 1.796 für den ersten TX oder 1.965 für
einen weiteren TX ist die B-Bedingung sogar unter Einbezug eines
möglichen A gesichert. Das betrifft 996 bzw. 1.672 gemeinsame Phasen.
Selbst mit einer zusätzlichen Öffnung für A wäre dessen Auswahl
spätestens bei 1.729 ab P nötig. Ein vierter vorheriger RX würde
bereits ein Byteende bei 1.921 oder später erfordern. Aus dem
größten erlaubten Alter für Fahrt folgt für A aber frühestens
`2.321 − 553 = 1.768`. Auf diesem Teilraster scheidet der zweite
Fall damit aus.

Die [Tests](txolder_test.py) prüfen die Altersgrenze auf einen Takt
genau, die Reihenfolgen an den drei kurzen Öffnungen und die
Phasengrenze unabhängig von den vorberechneten Bitmasken.

```sh
python3 -B -m unittest joint.txolder_test
```

Die Altersgrenzen liefern hinreichende Bedingungen. Der Lauf belegt
keine Häufigkeiten im realen Druck und endet an der ersten
Empfangslücke. `releaseProof=False`.
