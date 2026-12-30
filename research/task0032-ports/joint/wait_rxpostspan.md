# X44 · Gemeinsame RX-Fristen über B28152 bis N70

**N66 benötigt bei vollständig offener Temperaturverwaltung höchstens
1.212 der 1.279 Takte bis zur ersten Lesung.** Unter den fünf Paketen
ist N67 mit 29 Takten Reserve am engsten. Die Rechnung gilt für
Arduino #2995, die vier geprüften Pausenfolgen, die einzelnen
[Eintrittszustände](wait_rxpostcut.md) und die Bedingungen der
[Vorgängerrechnung](wait_rxrasterspan.md). C ist 120.474.342.

| RX | Mögliche X-Schritte | E-Grundbuchung | Erste Lesung | Zweite | Dritte | Größtes gemessenes Bytealter |
|---|---|---|---:|---:|---:|---:|
| N66 | 1540–1542 | 1540 | 1212 | 1424 | 1563 | 393 |
| N67 | 1573–1576 | 1576 | 1250 | 1508 | 1647 | 447 |
| N68 | 1609–1613 | 1609 | 1159 | 1417 | 1556 | 354 |
| N69 | 1639–1642 | keine | 1025 | 1283 | 1422 | 366 |
| N70 | 1667–1671 | 1670 | 1248 | 1506 | 1645 | 665 |

Die drei Grenzen zählen ab dem ersten Byteende einer durchgehend
wartenden Folge. Die zweite Lesung muss bis Takt 1.919 erfolgen,
die dritte ebenfalls. Damit ist vor dem vierten Byteende keine
weitere Lesung dieser Folge offen. Die letzte Spalte zählt dagegen
ab dem jeweiligen Byteende. N70 enthält in jeder Referenzfahrt
eine Folgelesung, die anderen vier Pakete keine.

## Gemeinsame Rechnung

Der [Prüfer](wait_rxpostspan.py) setzt an jedem der 22 Byteenden
eine neue Folge an. Bis zur Auswahl bleiben je nach Rang 1.246
oder 1.886 Takte. Für COMPB und Überlauf zählt jeder
[Termin](wait_rxpostgrid.md), der bis dahin erreicht werden kann
und dessen späteste Rückkehr am Anfang der Folge noch aussteht.
Gleichheit an beiden Rändern bleibt enthalten. Die Dienstschranken
werden zunächst mit altem und frischem Timer1 zusammen berechnet.
Je Vektor bleibt höchstens ein Termin. Ein aktivierter COMPA
ist am Schnitt ausgeschlossen. Jede Strecke hat höchstens eine
positive Buchung, ein Wechsel des Vorhalts ist ausgeschlossen.
Die 2.470 Takte zwischen Puls und Abschaltung sind länger als die
Auswahlfrist plus ein angeschnittener Puls.

Für k bereits gelesene Bytes werden 84 + 82 × k + 33 Takte
angesetzt. Dazu kommen die ausgewählten Timer0-Dienste und die
Öffnungskosten für k plus die Anzahl dieser Dienste. Ohne Puls
gelten beide Timer1, bis zum frühesten zweiten Flag genügt einer.
Beim [Grundpuls](wait_rxpostpulse.md) genügt der laufende Timer1.
Die Abschaltung wird schon ab dem frühesten Buchungsflag plus
2.470 angesetzt. Die [Wechselrechnung](wait_rxpostjoin.md) über
die [neuen Schrittpfade](wait_rxpostx.md) bleibt separat.
Die Grenzen der einzelnen Pakete werden aus ihren eigenen
Schnitten und jeweils allen erlaubten Zielpfaden berechnet.

## N66 und die Temperaturverwaltung

O7667 liegt bei +5.178.010 und B28152 bei +5.178.074.
Das erste Byte endet bei +5.178.333. Einschließlich einer
[offenen Temperaturverwaltung](wait_rxpostfg.md) reichen ab dem
maskierten Anker 756 eigene Takte, 402 im Vordergrund, 1.660 für
je zehn RX und TX, 678 für zwei B, 85 für einen Überlauf und
376 für Puls und Abschaltung. Die [Anzahlrechnung](wait_rxn16span.md)
ergibt 3.957 gegen 4.069 − 4 = 4.065. Auch bei wartendem RX am
alten RETI scheidet der frische Timer1 daher aus. O7667 endet
spätestens bei +5.179.530 und erreicht keine Auswahl mehr, in der
die Abschaltung ab +5.182.834 möglich ist. Ein einzelner B und
diese Abschaltung ergeben 84 + 33 + 611 + 339 + 145 = 1.212.

## N67 bis N70 nach der Rückkehr

Ab dem Dispatcher bei +5.319.418 gilt die enge Vordergrundkurve.
N67 und N70 enthalten die ADC-Paare B28192 und B28288.
Die erste Lesung mit diesen Paaren kann keinen Sperrdienst aus
X1576 oder X1670 enthalten. Ohne COMPA genügen 84 + 33 + 558
und der jeweilige Paarpreis von 575 oder 573. In N70 wird B28289
mit vollen 379 Takten berechnet. In N68 reicht bei einer ersten
Lesung mit dem Paar B28228/O7686 ein einziger Timer1, denn
X1610 wird frühestens bei +5.492.060 fällig.

Mit vier identisch überprüften Präfixen sind je 1.232 V2-Bytes
ab N15 erfasst. Der Nachweis setzt die beobachteten Zustände
nach den Paketpausen voraus. Er deckt keine beliebigen Hostzeiten
oder veränderten Eintritte ab und erteilt keine Hardwarefreigabe.

Eingaben sind das Verzeichnis der vier Pausenläufe und die
markierten Ergebniszeilen in der Reihenfolge von `PINS`.
SHA-256 von `WAIT_RXPOSTSPAN` mit LF
`a066690cf47f0ff94b4bbc418e985134df2d16640cd76278fdfc585ae7ecceaa`.
Die [Gegenproben](wait_rxpostspan_test.py) prüfen auch Gleichheit
an den Terminen und das Scheitern nach Wegfall der Eingrenzungen.
