# X44 Solo · Timer0 auf Arduino #3000 und Native #1436

[timer_pair.py](timer_pair.py) verwendet Python ab 3.11 mit aktiven
Assertions und NetworkX 3.4.2. Die Eingaben sind der saubere Checkout
[c48c392c](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c)
und die beiden unveränderten Originalarchive #3000 und #1436 in dieser
Reihenfolge. Die [Aufrufe der beiden Uhren](clock_pair.py) sind eine
eigene Prüfung der Rechenwege bei höchstens einem ausstehenden Überlauf.

## Zugehörigkeit und Start

Der Prüfer bindet die Archive, die ELF-, HEX- und Listing-Daten sowie die
beiden Werkzeuge für Bauvergleich und Überlauf an ihre Prüfsummen. Der
Bauvergleich erklärt die 530 geänderten Bytes. Beide Listings liefern
dieselben 23 direkten Timer0-Schreibstellen mit den erwarteten Werten,
sechs Aufrufstellen zur erneuten E-Freigabe und vier Vergleichspfade.
Die Quelltexte zu 196 lokalen Abhängigkeiten sind im nativen ZIP nur
über ihre Prüfsummen belegt. Für die Textprüfungen müssen Quellbaum,
native Eingabeliste und Sketch nach Abzug der geprüften ersten Zeile
übereinstimmen. Maschinencode und Tabellen kommen jeweils aus dem
untersuchten Bau. Die nativ neu berechneten Interruptgraphen und Preise
werden mit dem Arduino-Bericht abgeglichen.

Timer0 beginnt im Normalmodus bei null mit OCR0B gleich 64 und
gelöschten Flags. Der Schreibzugriff bei `0x35aa6` startet den Teiler 64.
Der nächste Befehl schaltet den Überlauf frei. Bei der späteren
PWM-Freigabe löscht `0x36146` gezielt OCF0B. Bis zur Wiederherstellung
von SREG bei `0x36152` bleiben die Interrupts gesperrt. Die Beauftragung
von B beginnt mit dem ersten nach dem Löschen wirksamen Flag. Je Bild
greifen die zwei Gegenproben des Freigabepfads und vier zur Rücksetzung
der E-Uhr.

## Bedingte Fristen

Einheit ist ein CPU-Takt bei 16 MHz. A bezeichnet COMPA und B COMPB.
Zeit null ist für die beiden B-Spalten das sichtbare B-Flag, für die
letzte Spalte der Zählerumschlag. Bei laufendem B beginnt die Rechnung
ein Raster früher. Die Tabelle zieht 4.096 Takte bereits ab.

| Wirksames E-Intervall in Timer0-Ticks | B bis OCR0B ohne laufenden B | Mit laufendem B | Überlauf bis Quittung |
|---|---:|---:|---:|
| 36, B-Phase beliebig | 3.838 | 3.436 | 15.301 |
| 31 bis 254, B-Phase beliebig | 3.838 | 3.436 | 15.539 |
| Ab 30, reguläres Raster, auch geteilte Wartezeiten | 3.946 | 3.817 | 14.779 |
| Strikte Frist | 4.032 | 4.032 | 16.384 |

Der Prüfer rechnet die [Graphen](../../solo_timer_carry.md),
[frühen Timer1-Rückwege](../../solo_timer_bypass.md),
[Sperren](../../solo_timer_fences.md) und
[Teilwartezeiten](../../solo_timer_chunks.md) auf beiden Bildern neu.
Je Bild sind es 107.545 Vordergrundzustände und 38.254 Timer1-Zustände.
Ein Eintritt einschließlich Sprung wird mit höchstens zehn Takten
berechnet. Das ist eine obere Grenze für diese Rechnung. Die Rechnung
unterstellt diese zehn Takte an keiner Stelle als Mindestabstand.

Die jeweiligen Voraussetzungen bleiben erforderlich. Dazu gehören die
reguläre Initialisierung oder ein gleichwertiger gültiger Zustand,
intakte Objekte, Register und Stack, die geprüften Zugriffe einschließlich
der Eigentümer für Timer0, Timer1, ADC, PWM und die Heizüberwachung sowie
die Vektoren 17, 21, 22, 23, 25, 26 und 32. Nur Timer1 erlaubt
Verschachtelung und sperrt sich selbst. Gezielte Stilllegung vor dem
Reset und ein Neustart sind ausgenommen. Die ersten beiden Zeilen
erlauben keinen positiven Altbestand unter der jeweiligen unteren
Grenze. Die dritte enthält auch einen einzelnen verbleibenden Tick
nach langem Warten. Bei 29 Ticks reicht die Gegenrechnung für das alte
Timer1-Endstück in dieser letzten Methode nicht mehr.

Unter diesen Bedingungen erreicht die Überlaufquittung die Frist,
die [clock_pair.py](clock_pair.py) für die Mikrosekundenrechnung benötigt.
Damit ist weder die gemeinsame Vorgeschichte an einer RX-Ankunft noch
eine Gerätefreigabe nachgewiesen. Der allgemeine CI-Befund
`conditionalNoCoalescence` bleibt offen. `releaseProof=False`.
