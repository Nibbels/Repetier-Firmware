# X44 · Die Kopierschleife zwischen Byte 11 und 12 in N107

**O7965 ist bei Ende des zwölften Bytes bereits ausgewählt.** Es
verbleiben höchstens 13 Takte Überlaufdienst. Für diese Aussage
wird ein zusätzlicher Zustand nach X3202 vorausgesetzt. Er ist
an den vier Referenzfahrten für Arduino #2995 zu prüfen. Aus den
allgemeinen oberen Antwortzeiten allein folgt dieser Zustand nicht.

Alle Zeiten in der Tabelle sind Takte ab dem ersten Byteende von N107
bei C + 10.053.470. C ist 120.474.342.

| Ereignis | Zeit |
|---|---:|
| Letztes RX-RETI vor dem Schnitt | 6.482 |
| X3202 kehrt zurück | 6.692 |
| Offener Vordergrund bei `0x34560`, FIFO leer | 6.694 |
| Flag von O7965 | 6.972 |
| Späteste Auswahl von O7965 | 6.973 |
| COMPB B29344 | 7.036 |
| Ende von Byte 12 | 7.040 |
| Spätestes Ende von O7965 | 7.053 |
| Timer1 X3203 | 7.080 |
| COMPA zum Abschalten | 7.740 |

Der [Prüfer](wait_rxturncopy.py) bindet das Textsegment und die
neun Befehle ab `0x34560`. Drei LDI, MOVW und ADIW kosten sechs
Takte. 48 Durchläufe mit LD, ST, DEC und BRNE brauchen weitere
47 × 7 + 6 Takte. Y ist im gebundenen Speicherabbild 0x21a4.
Der Zielbereich Y+1 bis Y+48 liegt im SRAM, getrennt von der
Quelle 0x06ce bis 0x06fd. Kein Befehl sperrt Interrupts oder
aktiviert den bei Eintritt ausgeschalteten TX-Dienst.

Nach 278 Takten steht das Überlaufflag an. Die nächste Grenze
liegt bei 279, noch vor jeder anderen möglichen Auswahl im
[Kalender](wait_rxturngrid.md). Der Prüfer berechnet diese Grenze
aus den Befehlen und vergleicht sie anschließend mit den vier
Spuren. Ein bereits laufender Überlauf kann an Byte 12 als
Restdienst in die 84 Takte Anfangslast eingehen. B29344 und das
Abschalten bleiben separat zu berechnen.

Vorausgesetzt sind der festgehaltene Register- und Speicherzustand,
keine ältere offene Anforderung, ungestörter Druckbetrieb und die
bisherigen Timer- und Vordergrundbedingungen. Die Verbindung mit
Bewegung und Paketgrenzen erfolgt im gemeinsamen Prüfer.
Kein eigenständiger Nachweis für andere Phasen oder für Hardware.

```sh
python3 -B -m unittest joint.wait_rxturncopy_test
python3 -B joint/wait_rxturncopy.py "$W/2995.zip" "$W/observe4" "$W/cal25-turngrid.out" "$W/snap25/10060164"
```

SHA-256 von `WAIT_RXTURNCOPY` einschließlich LF
`b748fd71a8cc0bedbd0e2db96887d76d2dbd860c771c4fee283dfb281ed8853e`.
