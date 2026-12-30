# X44 · Welche Timer0-Dienste durch den vorigen Empfang entfallen

**Unter den [lokalen Kostengrenzen](wait_rxforkrank.md) und den
unten genannten Prioritätsbedingungen sinkt die Zahl der ersten
Lesungen mit zusätzlichem Prüfbedarf für COMPA von 558 auf 225.**
Der [Prüfer](wait_rxforkearly.py) betrachtet alle vier Fahrten
von Arduino #2995. Keine Entscheidung verwendet die gemessene
Lage einer A-Auswahl oder den gemessenen Ausgang einer Lesung.

| Pause | Zuvor | Über Vorgänger abgedeckt | Über Wartezeit abgedeckt | Offen | Davon mit beobachtetem A im Suchfenster |
|---:|---:|---:|---:|---:|---:|
| 0 ms | 148 | 67 | 23 | 58 | 6 |
| 200 ms | 127 | 55 | 20 | 52 | 10 |
| 275 ms | 131 | 59 | 20 | 52 | 4 |
| 500 ms | 152 | 65 | 24 | 63 | 3 |

## Der Vorgänger muss bereits an der Reihe gewesen sein

Sei t ein Byteende **innerhalb** einer ununterbrochenen Folge.
Für das erste Byte jeder der 128 Folgen bleibt die bisherige
Rechnung bestehen. Ist das vorangehende Byte bei t noch ungelesen
oder erfolgt seine Lesung genau bei t, greifen die späteren
Ränge der bisherigen Rechnung. Nur für einen neuen Rang null
muss der Vorgänger bereits vor t gelesen worden sein.

Im betrachteten regulären Betrieb liest jede RX-Auswahl genau
ein Byte in FIFO-Reihenfolge. Die Auswahl des Vorgängers kann
frühestens bei t − 640 liegen. B und O müssen durchgehend
freigeschaltet sein, bei gleichzeitiger Auswahl Vorrang vor RX
haben und dürfen selbst keinen RX einschachteln. Dann kann kein
Flag **vor** t − 640 noch bei t ausstehen oder in Arbeit sein.
Sonst wäre die RX-Auswahl des Vorgängers unmöglich gewesen. Ein
Flag genau bei t − 640 bleibt im Budget. Nach dem Ausschluss
wird die Frist einschließlich künftiger Flags neu berechnet.

Bei **275 ms, N243, Byte 13** ist t = 27.625.717 ab C. O9037
und B33632 liegen 1.627 und 1.563 Takte davor. Beide liegen
somit vor dem vorigen Byteende. Bis t + 1.246 folgt kein
weiterer dieser Dienste. Unabhängig von der Art des einen A
bleiben 84 + 231 + 557 + 33 = **905 Takte**. Auch für den langen
Timer1 in dieser Folge müssen die Öffnungskosten noch gelten.

## Wenn noch ein neueres Flag übrig ist

Diese zweite Regel erfordert, dass alle verbliebenen Flagtermine
bis t + 1.246 strikt vor t liegen. Sind alle Dienste bei t schon
beendet, gilt wieder 905. Andernfalls ist mindestens ein Dienst
seit dem jüngsten berücksichtigten Termin f ununterbrochen
anhängig oder aktiv. Die vorangehende RX-Auswahl lag spätestens
bei f. Damit sind die älteren ausgeschlossenen Dienste auch
ab f erledigt. Von f bis t kann kein neuer UART-Dienst beginnen.
Ab t wartet RX bis zur Auswahl. Ein Restdienst bei f kostet
höchstens 84 Takte.

Die Öffnungskosten müssen jetzt für die gesamte Wartezeit ab f
gelten. Zwischen f − 231 und t + 1.246 liegen höchstens
640 + 231 + 1.246 = 2.117 Takte, weniger als der vorausgesetzte
A-Abstand von 2.470. Es genügt ein A einschließlich Übertrag.
Für m verbleibende B/O-Dienste mit Gesamtpreis p folgt als
zweite Grenze ab t

`84 + 231 + 33 + wide[m+1] + p − (t−f)`.

Es gilt die größere der beiden Grenzen. Bei 0 ms, N245,
Byte 12 sind das 84 + 231 + 33 + 734 + 350 − 154 = **1.278**
Takte. Ein Takt bleibt bis zur Grenze. Die Rechnung ist bedingt.
Sie erweitert den [Nachweis bis N237](wait_rxlastspan.md) erst
nach Bindung der Pfade und der Eingangsvoraussetzungen.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkearly_test
python3 -B -m joint.wait_rxforkearly forkrank28.out cal28-forkgrid.out
```

SHA-256 von `WAIT_RXFORKEARLY` samt LF
`4530e1babfaceecf353d6dbc15474daca0a062a6bdfe3c722082e902e74945b4`.
