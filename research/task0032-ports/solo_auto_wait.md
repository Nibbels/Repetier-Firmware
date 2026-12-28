# Solo X44 · Der erste Vordergrunddienst nach dem Z-Warteweg

Der [Prüfer](solo_auto_wait.py) ergänzt die
[gemeinsame Grenze für beide Timer1-Aufrufe](solo_auto_reentry.md)
für drei gesperrte Abschnitte im Vordergrund und das jeweils unmittelbar
davorliegende IN. Er verwendet dieselben regulären Druckklassen und das
unveränderte Arduino-Bild #2995.

## Zwei Öffnungen im Vordergrund

Die vollständige Befehlsfolge von CLI über die Wiederherstellung von
SREG bis zur zweiten Öffnung liefert zunächst wieder die bisherigen
beiden oberen Grenzen. Dann schränkt der Prüfer die Verzweigungen anhand
der verwendeten Register ein. Alle späteren Spalten bleiben unverändert.

| Beginn bei CLI | Bisher in Takten | Verfeinert in Takten | Grund |
|---|---:|---:|---|
| `0x16108` | 104, 107 | 99, 104 | Zwei wiederholte Prüfungen in der Bedienfeldroutine |
| `0x2715c` | 111, 113 | 108, 110 | Vergleich mit der Konstanten null beim Übernehmen von Advance |
| `0x24788` | 111, 116 | 109, 114 | Bereitschaft des Z-Motors auf dem langen Warteweg |

Die beiden Vergleiche bei `0x16156` und `0x16168` prüfen dasselbe
Registerpaar auf null. Sind beide erreicht, kann der erste Vergleich
nicht Gleichheit und der zweite Ungleichheit ergeben. Außerdem prüfen
`0x16142` und `0x161a2` denselben unveränderten Inhalt von r24.
Bei Advance sind r18 bis r21 null. Die Vorzeichenverschiebung belässt
das oberste Byte bei null. Die ODER-Folge vor `0x3ba64` kann keine Eins
liefern.

Beim erneuten Test des Z-Motors ist Bit 2 in `0x0673` auf dem langen
Weg seit `0xec38` gesetzt. Bis zur Rückkehr und beim ersten Test im
Vordergrund gibt es keinen dazwischenliegenden Besitzer, der das Bit
löscht. Der bisherige Nachweis für die sechs anderen Vektoren wird
wiederholt. Bei noch nicht bereitem Motor oder anderer Befehlsverteilung
bleiben die alten Grenzen von 409 und 522 Takten anwendbar. Diese Fälle
prüft das Programm getrennt mit 522 Takten und den ursprünglichen
Vordergrundkosten. Beim Einstieg vor der CLI kommt jeweils das IN mit
einer eigenen Öffnung hinzu.

## Warum der erste Dienst die spätere Auswahl begrenzt

Sei L die Grenze ab `0xec26`, also 625 Takte oder unter der
[gesonderten Kalibrierungsbedingung](solo_auto_zlimit.md) 618.
Bei `0xec24` steht ein NOP mit einer eigenen Auswahl davor. Wenn der
alte Timer1 mehr als L − 7 Takte braucht, ist `0x31090` zwingend.
Der [Eintrittsprüfer](solo_auto_reentry.py) kontrolliert den Ausschluss
im verknüpften Graphen für beide Kalibrierungsfälle.

Betrachtet wird nur die Folge **CLI, eine Auswahl für einen anderen
Dienst im Vordergrund, neuer Timer1 mit positiver Restzeit**. Ein
gesetztes altes Flag gibt Timer1 schon bei der ersten Auswahl Vorrang
vor COMPA, COMPB, Überlauf und RX. Bei freien Flags verlangt eine
positive Restzeit einen TOP unter 3.000. Die Korrekturfrist ist bei
`0x31090` die erste Zählerprobe plus eins. Sie ist also kleiner als
3.000. Bis zur letzten Probe kann der Zähler weder überlaufen noch durch
einen unbemerkten Vergleich zurückgesetzt werden. Das Maximum mit der
letzten Probe plus 128 ist damit genau diese Probe plus 128.

Allein der abschließende Abschnitt ab `0xe666` benötigt 63 Takte.
OCIE1A ist bereits wieder aktiv. Selbst mit vier zusätzlichen Takten
für Probe und Sichtbarkeit steht der nächste Vergleich spätestens
128 − 63 + 4 = 69 Takte nach RETI an. Die Rechnung verwendet großzügig
80 Takte. Gewinnt ein anderer Dienst die erste Auswahl, hat der
Vordergrund bis dahin also höchstens 80 eigene Takte verbraucht.
Für die beiden untersuchten Öffnungen bleiben bis zum neuen Eintritt
höchstens zwei Befehle mit je fünf Takten. Die Dauer des fremden
Dienstes steht separat in der Empfangsrechnung.

Damit beträgt der gemeinsame Anteil aus altem Timer1 und Vordergrund
höchstens `max(L + 90, L − 7 + F2)`. Bei allen drei neuen F2-Grenzen
ist der zweite Ausdruck größer. Der Prüfer passt nur die Spalten ab
dem neuen Eintritt an. Ein Aufruf mit Restzeit null, ein Beginn beim
vorhergehenden IN und andere Dienstreihenfolgen behalten die
bisherigen Eintrittsgrenzen.

## Ergebnis gegenüber der vorigen gemeinsamen Grenze

Jeweils ohne zusätzliche COMPA-Grenze, vor weiteren unabhängigen Prüfungen.

| Fall | Breit | Fortgesetzte Fahrt | Zusätzlich abgedeckte Kombinationen je Klasse |
|---|---:|---:|---:|
| TX bis 84 | 374 → 371 | 289 → 286 | 30.588 |
| TX bis 74 | 346 → 342 | 267 → 263 | 40.784 |
| TX bis 84 und Z-Schwelle ≥ 15 | 368 → 364 | 283 → 279 | 40.784 |
| TX bis 74 und Z-Schwelle ≥ 15 | 340 → 340 | 261 → 261 | 0 |

Bei TX bis 84 entfallen `0xec24 × 0x16108` und die beiden Paare von
`0xec26` mit `0x16106` und `0x16108`. Bei TX bis 74 entfallen die
vier Paare von `0xec26` mit `0x24786`, `0x24788`, `0x2715a` und
`0x2715c`. Bei COMPA ab 1.450 oder 2.531 bleiben die Masken unverändert.
Die Fälle überlappen sich. `releaseProof=False`.

## Gegenprüfung

`python3 -B -m unittest solo_auto_wait_test` prüft die Trennung der
Dienstreihenfolgen, die Vereinigung der beiden Motorfälle und die
16-Bit-Proben. `solo_auto_wait.prepare(root, archive)` prüft am Archiv
sechs veränderte Operanden und ermittelt die drei geprüften
Vordergrundgrenzen. Auf einen bereits vom Eintrittsprüfer bestätigten
Fall wird `proof.refine(case)` oder für die gesondert berechnete
Z-Schwelle `proof.refine(case, z15=True)` angewendet.
