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
