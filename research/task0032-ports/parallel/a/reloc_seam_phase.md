# H2 · Der letzte Ringzugriff für N58

RF2000-X44 Solo, 02.01.2027, 64cd6eef. Für die beiden
[benachbarten Starts mit Bauteillüfter](reloc_seam.md) fällt die
erste unterschiedliche Entscheidung im Parser schon beim letzten
Byte der Temperaturabfrage. Beide Ausführungen lesen dieses Byte
fehlerfrei. Der spätere Aufruf von G1 lässt dem Planer weniger
Zeit.

## Was ein Takt an diesem Punkt ändert

Alle Zahlen in CPU-Takten ab Reset. Am Anfang der Messung
stehen Lese- und Schreibzeiger des Empfangsrings auf 93.
Sechs Bytes von N58 sind schon entnommen, wenn der Parser
beim siebten Byte die beiden Zeiger vergleicht.

| Vorgang | S = 144056820 | S = 144056821 |
|---|---:|---:|
| Lesezeiger aus 0x062F nach r24 laden | 144061298 | 144061298 |
| Letztes Byteende N58 | 144061300 | 144061301 |
| Eintritt RX | 144061300 | 144061302 |
| Schreibzeiger aus 0x062E nach r25 laden | 144061382 | 144061300 |
| RX schreibt 100 nach 0x062E | 144061355 | 144061357 |
| Rückkehr RX | 144061382 | 144061384 |
| Vergleich bei 0x2cec4 | 144061384 | 144061384 |
| Register r24 und r25 | 99 und 100 | 99 und 99 |
| Pfad nach BRNE | 0x2ceca | 0x2cec8 |
| Lesezeiger erreicht 100 | 144061396 | 144072051 |

Im ersten Fall tritt RX zwischen den beiden Ladebefehlen ein.
Im zweiten läuft der zweite Ladebefehl bereits, als das Byte
endet. Beim Vergleich enthält der Speicher bereits den neuen
Schreibzeiger. Das Register behält den vor dem Interrupt
gelesenen Wert. Der Parser kehrt zurück und liest das Byte
beim nächsten Besuch. Die Entnahme verschiebt sich um
10.655 Takte oder knapp 0,666 ms. N59 liegt in beiden Fällen
zum selben Zeitpunkt vollständig im Ring. Bei der zweiten
Belegungsprüfung sieht der Planer drei bzw. zwei Einträge.

## Alle 640 Startlagen in diesem Fenster

Je Programm ein neuer Start ab Reset, dann am Takt 144056501
ein gemeinsamer Zustand vor N58. Die [Aufnahme](reloc_seam_phase.py)
verschiebt jeweils nur die zukünftige Sendung. Der
[Beobachter](reloc_seam_body.py) protokolliert die Register vor
dem Befehl, die Schreibvorgänge nach dem Befehl. Bis frühestens
144175000 laufen jeweils Empfänger, Sender, Timer und Planer
weiter. Das ergibt je Bauweg 77.440 Lesungen des UART-Datenregisters,
höchstens 626 Takte nach Byteende.

| Inklusive Startzeiten S | Fälle | Beim ersten Vergleich | Planer für N59 |
|---|---:|---|---|
| 144056502 bis 144056820 | 319 | r25 und Speicher 100 | Anschluss |
| 144056821 bis 144056822 | 2 | r25 noch 99, Speicher 100 | Zweite Prüfung zu spät |
| 144056823 bis 144057141 | 319 | r25 und Speicher 99 | Zweite Prüfung zu spät |

Alle 321 späteren Starts erreichen den nächsten Leseversuch.
Der Lesezeiger erreicht 100 bei 144070901 (81), 144072025 (150)
oder 144072051 (90). In allen 640 Fällen sieht die erste
Belegungsprüfung drei Plätze und die Berechnung bis zur zweiten
Prüfung kostet 8.989 eigene Takte. Das Ergebnis gilt für diese
640 aufeinanderfolgenden Zeitpunkte und diese Vorgeschichte.
Es beschreibt weder eine allgemeine Grenze noch die Häufigkeit
im normalen Druck. Die zwei längeren Verläufe reichen bis N59,
die übrigen hier nur bis nach der Veröffentlichung des Slots.

## Wiederholung

Wie bei den [46 Eingaben](reloc_seam.md#wiederholung) mit
denselben A und N. Für PA und PN neue Ausgabepfade wählen.

    pypy3 -B parallel/a/reloc_seam_phase.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$PA"
    pypy3 -B parallel/a/reloc_seam_phase.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$PN"
    python3 -B parallel/a/reloc_seam_phase_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N" "$PA" "$PN"

[Der Prüfer](reloc_seam_phase_check.py) gleicht die Befehle und
Sprungziele auf beiden Bildern ab, prüft die Ringzugriffe gegen
die Schreibvorgänge, die Sendekredite, die Bitzeiten und die
Entscheidungen gegen Timer1. Die beiden Nachbarläufe sind zusätzlich
mit vollständigen Beobachterlisten und mit gekürzter Historie
identisch. Die gemeinsamen Ereignisse stimmen mit den längeren
Aufnahmen vom früheren Verzweigungspunkt überein. Zehn veränderte
Eingaben verworfen. SHA-256 der bytegleichen phase.jsonl je Bauweg
`8c3983dd2bf9fbbdae7df359763af41ccb0742729629a08b7a7634f5701a2618`.
