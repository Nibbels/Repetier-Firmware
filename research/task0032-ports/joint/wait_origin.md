# X44 · Alle 22 Startpositionen im V2-G1

[Die Rechnung](wait_origin.py) erweitert den [Ausschluss der normalen
Sendephase](wait_series.md) auf alle Positionen des ersten betrachteten
Bytes im 22-Byte-G1. Es gelten weiterhin die Bedingungen des kurzen,
ungestörten Vordergrundabschnitts ab −2.000, des warmen PWM-Dienstes,
der normalen Antworten und des vorigen E-Pulses bei OCR0A = 185.
Insbesondere dauern die erfolgreichen RX genau 82 Takte. Das gilt
für die geprüften Programmpfade ohne Fehler oder Resend-Sperre.
Der Befund betrifft eine bestimmte Folge zweier TX und eines RX im
alten Timer1. Andere Auswahlen am selben Adresspaar bleiben offen.

## Welches Byte beginnt das Fenster?

j zählt von 0 bis 21 im aktuellen G1. Der [Empfangsversuch](wait_packet.md)
setzt j = 0 in N21. Das erste betrachtete Byte endet bei s + x + 640,
das zweite bei s + x + 1.280. Für die spätere Verlustprobe folgen
drei weitere Bytes. Bei j = 18 bis 21 überschreitet das Fünferfenster
die Paketgrenze. Dort setzt dieselbe Probe voraus, dass die folgenden
Bytes tatsächlich lückenlos eintreffen. Der Ausschluss verwendet
die Zeiten vor der Heizfunktion.

* Bei j ≥ 3 stammen die drei vorangegangenen Bytes aus dem gleichen
  G1. Damit greift unabhängig vom Start dieses Pakets der Fall mit
  [lückenlosen Vorgängern](wait_series.md#zwei-auslöser-des-paketstarts).
  Er gilt auch an den ersten drei Positionen, wenn N21 direkt auf N20
  folgt und die nötigen Vorgänger lückenlos sind.
* Wartet der Host auf ACK16, ist bei j = 0 nur das erste Zeichen der
  nächsten Antwort möglich. Dies behandelt der [Kreditnachweis](wait_credit.md).
  Bei j = 1 und 2 verschiebt sich der Zeitpunkt des LF. Diese beiden
  Fälle benötigen die folgende Rechnung.

## Zweite und dritte Position bei Freigabe durch ACK16

Das LF endet bei D = s + x − (j + 1) × 640. Das nächste Zeichen
ist das „o“ von ACK17. Solange es noch auf die Übergabe an UDR
wartet, ist UDR spätestens bei D − 640 ≤ −2.374 frei. War das „o“
noch nicht bei −2.000 geladen, muss es bis −1.734 ausgewählt sein.
Bis dahin können höchstens drei ältere RX gewinnen. Bei einem
vierten wäre dessen Start spätestens bei −2.342 erkannt und schon
vor −2.000 ein Byte verloren. Drei erfolgreiche RX und der TX
brauchen aber selbst ohne Vordergrund 3 × 82 + 74 = 320 Takte.
Das Ende bei frühestens −1.680 wäre zu spät für COMPA bei spätestens
−1.720. Damit verbleiben höchstens zwei RX, Auswahl bis −1.821,
Schreiben bis −1.779. Das „o“ beginnt zwischen D und max(D, −1.779).

**j = 1.** Hier beginnt das „o“ genau bei D. Nach COMPA können
höchstens zwei ältere RX vor dem nächsten TX gewinnen. Der erste
von drei wäre bereits vor −2.000 fertig gewesen und dort mit
Vorrang bedient worden. Die Auswahl liegt bis −1.310, das
Schreiben bis −1.268. Das „k“ beginnt bei D + 640 = s + x − 640
und hält den Sender bei s belegt.

**j = 2.** Das vorletzte Byte von N20 endet bis −2.374 und ist
vor COMPA bedient. Das erste N21-Byte endet erst nach dem
COMPB-Termin. Zwischen COMPA und COMPB bleibt somit höchstens
ein RX. Die Auswahl für „k“ liegt bis −1.397, sein Start bis
max(−1.779 + 640, −1.397 + 42) = −1.139. Der nächste TX gewinnt
noch vor COMPB oder anschließend bis −532. Das dritte Zeichen
beginnt zwischen D + 1.280 = s + x − 640 und −490. Damit belegt
es bei s die Leitung.

## Gegenprüfung

Die 256 [G1-Eingaben](../solo_endpoint_binary.py) werden auf Länge,
Nummer und V2-Kopf geprüft. Die 22 Positionen, vier möglichen s
und 32 Werte von x ergeben 2.816 Zuordnungen bei lückenlosen
Vorgängern. Dazu kommen 384 Zuordnungen für den zweiten Startgrund.
Die Bereiche überlappen sich. Das sind keine 3.200 Druckfahrten.
Die [Tests](wait_origin_test.py) prüfen auch Zwischenzeiten der
Schiebevorgänge und die Grenze der RX-Dauer.

Ab `research/task0032-ports` mit aktiven Assertions. Der Standalone-Lauf
prüft die Arithmetik. Die verknüpften Voraussetzungen prüft zusätzlich
der [gemeinsame Lauf](wait_history.md).

```sh
python3 -B joint/wait_origin.py
python3 -B -m unittest joint.wait_origin_test
```

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
