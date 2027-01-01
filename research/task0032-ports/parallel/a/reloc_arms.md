# Erneute E-Freigabe bei offener Z-Korrektur

Für RF2000-X44 Solo, [Programm f37aed6b](reloc_native_pair.md).
Absolute CPU-Takte ab dem Start desselben AVR-Modells mit 16 MHz.
Die folgenden Fälle stammen aus dem nativen Programm #1442.
Die Aussage gilt für die eigene Vorgeschichte des jeweiligen Profils.

[Aufnahme](reloc_arms.py) wie bei den [sechs Konturen](reloc_six.md),
mit #3006 und #1442 an Position fünf und sechs. Für die Verzeichnisse
part0, part1 und part2 je einen Lauf mit aligned und steady, pause
und fault bzw. ack und gap. Die Zusatzbeobachtung liest den bereits
vorhandenen Speicher direkt vor einem TIMSK0-Schreibzugriff.
Die [Prüfung](reloc_arms_check.py) erhält den gemeinsamen Ordner.
Einzelne Profile können über weitere Argumente ausgewählt werden.
Die Bildzuordnung und der vollständige Vergleich der Grunddaten
erfolgen gesondert durch [reloc_bound](reloc_bound.py) und
[reloc_six](reloc_six.py).

Für jede Freigabe und jedes Abschalten werden die Z-Motorposition ab
der simulierten Startposition, die Grund- und ECMP-Buchungen, der
vorzeichenrichtige E-Motorstand, Saldo, Vorhalt und die Zahl der noch
ungelesenen UART-Bytes rekonstruiert. Ein zurückgehaltener Gegenschritt
ist möglich. Der Prüfer fordert die dazu passende Abschlussdauer.
Der Abstand zur nächsten Z-Flanke ist keine Garantie für das Erreichen
des endgültigen Z-Ziels.

## N91 in steady

T = 140.059.643 ist der Schreibzugriff in startTimer. Die Queue
enthält 40 Zeilen. Timer1 führt seit T − 1.544 den X-Schritt aus,
die Reglerbearbeitung hat bei T − 4.323 begonnen. Bei T beträgt
der Motorstand Z 560, nominal 563, Korrekturziel −2 und Ist −3.
E hat zwei offene Schritte, Vorhalt eins und alte Richtung rückwärts.

| Zeitpunkt ab T | Ereignis |
|---:|---|
| −25 | Letztes Byte von N91 vollständig, ein Byte wartet bei T |
| +8 / +41 / +90 | RX-Auswahl, UDR-Lesung und Rückkehr |
| +133 | Erste COMPA, Richtungswechsel |
| +3.064 / +5.624 | Beide positiven E-Flanken |
| +7.267 / +7.575 | Heizabschnitt für das Hotend und erste Freigabe |
| +8.309 | E-Timer wieder aus, Saldo null |
| +17.488 / +17.802 | Heizabschnitt für das Bett und zweite Freigabe |
| +32.987 | Nächste positive Z-Flanke |

Im Fünferfenster sind N87 bis N91 unterwegs. Für N92 wird erst
die Quittung von N87 bei T + 562.414 nutzbar. Es folgt das erste
Byteende bei T + 563.694. Während der beiden Freigaben gibt es
keine TX-Auswahl. Eine durchgehende Bytefolge ab T − 25 wäre
eine andere Vorgeschichte. Das konkrete erste Lesealter ist 66.

## N107 in ack

T = 159.323.318. Bei 40 Einträgen, einem offenen Z-Schritt und
erneut zwei offenen E-Schritten wird TX bei T + 14 vor 0x1a74c
ausgewählt. Der Ring ist bereits leer. Bei T + 52 wird UDRIE
gelöscht, bei T + 75 kehrt TX zurück. Die Hardware sendet die
Quittung N102 bis T + 654. Erst damit kann N107 bei T + 1.294
beginnen. Erster vollständiger Empfang bei T + 1.934, zehn
Byteenden vor Abschalten des E-Timers bei T + 8.178. Alle 19
Bytes von N107 sind binnen jeweils 103 Takten gelesen. Der
Regler läuft hier nicht. Diese TX-Auswahl liegt außerhalb
[Ds Schnitt vor 0x2c07a](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/x_pair.md).

## Verschobener Nachschub in pause

Von den [verschobenen Ankünften](restart.md) auf dem neuen Bild
haben 3.740 mit fortlaufend mindestens zwei wartenden Bytes bei
der ersten RX-Auswahl einen aktiven E-Timer. Davon treffen 127
Positionen auf eine noch offene Z-Korrektur. Das erste Ende
liegt zwischen 134.770.142 und 134.770.268. Bei T = 134.770.299
ist die neue Freigabe bereits vor der Auswahl bei 134.770.875
erfolgt. Die ersten beiden Lesungen folgen bei 134.770.908 und
134.770.992. Die weitere Folge nach dieser Lücke braucht ihre
eigene Ausführung.

## Fehlerfall an N91

Im Profil fault kippt nur das letzte Bit des Prüfsummenbytes
bei T − 25 von 50 auf 51. Die ersten 1.482 Bytes einschließlich
ihrer Lesezeitpunkte sind gleich. Das abweichende Byte erreicht
UDR0 ebenfalls bei T + 41. Saldo, Vorhalt und beide Heizabschnitte
sind in diesem Ausschnitt gleich. Der Sender wiederholt nach
Resend 91 mit 64 Nullbytes und den fünf vollständigen Rahmen
N91 bis N95. Alle 159 Bytes sind geprüft. N91 wird bei 141.961.136
aufgerufen und bei 141.964.404 quittiert, jeweils einmal. Bis
zum geplanten Ende der 16 Schichten entsteht kein Leerstand.

## Warum der nächste Rahmen zählt

[Ds Paarprüfung auf 7bc28a60](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/x_pair.md)
und die [Zuordnung der Schreibstellen auf 9ebc2c4d](https://github.com/Nibbels/Repetier-Firmware/blob/9ebc2c4dfebe2f2253bec3f412d06c6bd5224afb/research/task0032-ports/parallel/d/solo6_sites.py)
sind auf #3006 und #1442 wiederholt. Beide Berichte zum
[nächsten ACK](https://github.com/Nibbels/Repetier-Firmware/blob/6fc48bbd5a48e13667863bb1106bd6ebbd07b89c/research/task0032-ports/parallel/d/next_ack.md) und den
[Piloteingaben](https://github.com/Nibbels/Repetier-Firmware/blob/6fc48bbd5a48e13667863bb1106bd6ebbd07b89c/research/task0032-ports/parallel/d/next_ack_pilot.md)
stimmen bei Wiederholung einschließlich SHA-256. Neun Tests bestanden.
[C auf 1177f68d](https://github.com/Nibbels/Repetier-Firmware/blob/1177f68d2464eea83f77460322321f187e30d30f/research/task0032-ports/parallel/c/current.md)
verwendet denselben 640-Takt-Abstand. Die Prüfung bezieht sich
auf das Fünferfenster mit 640 Takten Reaktion nach dem letzten
LF der nummerierten Antwort.

* Vor 0x2c07a gilt unter Ds Bedingungen bis zur ersten Lücke
  der RX-Vorrang vor einem weiteren TX. Ein erst dann in UDR0
  geschriebenes LF kann den ersten Rückstand nicht verlängern.
  Schreibt der ausgewählte TX selbst das benötigte LF, folgt ein
  neues Ende frühestens bei +1.962. Bereits erlaubte Rahmen sind
  gesondert mitzuzählen.
* Bei N107 war das LF bereits geladen. Die Zeit +1.962 ab der
  neuen TX-Auswahl ist hier **nicht anwendbar**. Ab der neuen
  TX-Auswahl vergehen tatsächlich 1.920 bis zum ersten Ende.
* Beim [Regler in aligned](reloc_grant.md) endet N63 bei
  156.068.038. Nach der beobachteten Sendefolge kann das erste
  Byte von N64 frühestens bei 156.107.227 enden. Das liegt
  19.818 Takte hinter der zweiten Heizsperre. Der reine
  Leerlaufweg reicht für diesen Fall. Eine Übertragung auf
  den produktiven X-Weg wäre unzulässig.

Die beiden Gegenstände bleiben getrennt. Das Verhalten bis zur
ersten Lücke bei veränderter Ankunft wird bedingt berechnet.
Die vollständigen festen Fahrten enthalten auch alle späteren
Ankünfte und Interrupts bis zum Ende.

## Gemeinsames Ergebnis der sechs Fahrten

Insgesamt 6.180 neue E-Freigaben. Bei 27 wartet schon ein UART-Byte,
117 liegen während der Bearbeitung eines Reglerpaars. Bei 60 wird
vor dem Ende desselben Timer1-Aufrufs noch TX gewählt. Keine
dieser Auswahlen erfolgt vor 0x2c07a. Die Gruppen können überlappen.
Von der E-Freigabe bis zur ersten A-Auswahl verstreichen höchstens
2.383, bis zum Ausschalten höchstens 11.193 Takte. Das Ausschalten
mit einem einzelnen zurückgehaltenen Rückschritt kommt 46-mal vor.

24 Freigaben treffen auf eine offene Z-Korrektur. In vier Fällen
ist RX oder TX beteiligt. Neben N91 in steady und fault sowie
N107 in ack betrifft das N106 in gap. Bei T = 160.375.870 sind
die beiden letzten UDR-Lesungen bereits beendet. Die letzten vier
Enden von N106 liegen bei +333, +973, +1.613 und +2.253. Größtes
Lesealter 397. Kein gleichzeitiger TX. Von der Abschaltung bis
zum nächsten Z-Schritt verbleiben in den 24 Fällen mindestens
9.150 Takte. Das ist eine Beobachtung ab Reset.

Für genau eine der 6.180 Freigaben war die anfängliche Annahme
„Flag erst nach Freigabe“ zu streng. In gap folgt auf den früheren
Vergleich bei 137.705.472 nach neun ganzen Timer0-Umläufen der
[beibehaltene Termin](https://github.com/Nibbels/Repetier-Firmware/blob/f37aed6bc53913fe7100cc0869e352e302e53b6a/Repetier/HAL.cpp#L1346-L1367)
bei 137.852.928. Die Freigabe erfolgt einen Takt später, die
Auswahl nach weiteren acht. Z ist ausgeglichen. Der Prüfer fordert
genau diese Vorgeschichte, den Richtungswechsel und den nächsten
Termin. Ein um 64 Takte früheres Flag und ein auf die andere Seite
der Freigabe verlegtes Flag werden abgewiesen. Die Firmware bleibt
unverändert.

Im vollständigen Lauf prüft das Programm die 21 Grunddateien
und die sechs Zusatzdateien. Über deren sortierte Dateinamen mit
Nullbyte und binärer SHA-256 ergibt sich
`a628a22337974fa55aefd0616864213a406d24849dadb1c28ee22f0ebe8a4a59`.
Die 74 Änderungen der Zeit-, Z-, E-, Puffer- und Freigabedaten
werden jeweils gesondert erkannt.
