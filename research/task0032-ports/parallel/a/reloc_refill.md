# RF2000-X44 Solo, N58 im lokalen Pilotlauf

Zwei Modellfahrten von Reset bis zur Entnahme von N61 aus der Befehls-FIFO,
jeweils 16 MHz, V1 mit fünf offenen Befehlen. Keine Hardwaremessung und
keine Freigabe. Die Zeitpunkte beziehen sich nur auf das lokale ELF
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`.
Der unveränderte Ablauf `aligned` erreicht die leere Bewegungsqueue bei
145.990.040. Gegenüber dieser Marke beginnen die beiden N58-Pakete
wie bei C 2.025.721 und 24.000 Takte früher. Ab Takt 143.800.001 zweigt
jeweils nur der Sender für N58–N62 ab. N63–N66 hängen von den im jeweiligen
Zweig tatsächlich gesendeten Quittungen ab. Beide Varianten laufen mit
dem Zustand aus dem gemeinsam durchlaufenen Vorlauf weiter.

| Ereignis in Takten ab Reset | Früh | Spät |
|---|---:|---:|
| Start N58 M105 | 143.964.319 | 145.966.040 |
| Letztes Byte N59 am Draht | 143.980.959 | 145.982.680 |
| Im RX-Ring | 143.981.022 | 145.982.736 |
| N59 in der Befehls-FIFO | 144.035.720 | 146.037.496 |
| Aufruf von N59 | 144.038.086 | 146.041.097 |
| Erster Test und Belegung | 144.063.972 bei 3 | 146.072.390 bei 0 |
| Zweiter Test und Belegung | 144.075.930 bei 3 | entfällt |
| Veröffentlichung N59 und neue Belegung | 144.076.659 bei 4 | 146.072.647 bei 1 |
| Entnahme N61 aus der Befehls-FIFO | 144.184.544 | 146.148.484 |

In beiden Varianten sieht der erste Test von N59 einen Befehl in
der FIFO und 95 Bytes im RX-Ring. Beide UARTs und der TX-Ring sind leer.
TIMSK0 ist 5. Die beiden frühen Tests passieren mit gesperrten Interrupts.
Der zweite liest 3 und der Annahmepfad erhält die Rate 6.009.
Bis zur Timer1-Auswahl für die Entnahme von N55 verbleiben zu diesem
Zeitpunkt 40.410 Takte. N60 liest zunächst 4, nach der Entnahme von
N55 bei 144.117.881 noch 3 und nimmt den Übergang ebenfalls an.
N61 liest zweimal 4. In der späten Fahrt lesen N60 und N61 zuerst 1
und 2. Wie N59 überspringen sie den zweiten Test.

## Gemeinsamer Zustand von E, Planung und Empfang

Die frühe Fahrt erreicht die Tests von N59 mit E-Netto, offenem Saldo
und Vorhalt 161/0/2 und 160/0/1. Die negative E-Flanke dazwischen liegt
bei 144.069.619. Beide Male sind 159 Schritte gebucht. Zwischen den
Tests von N60 erreicht N55 bei seiner Entnahme 160/−1/0. COMPA fährt
die negative Flanke bei 144.118.154. Beim zweiten Test von N60 gilt
159/0/0. In sämtlichen Messpunkten beider Fahrten ist Netto plus
offener Saldo weniger Vorhalt gleich den Grund- und ECMP-Buchungen.

Im späten Lauf leert sich die Bewegungsqueue bei **T = 145.990.375**,
335 Takte später als ohne Nachschub. N59 liegt bereits seit 7.639
Takten vollständig im RX-Ring. N58 belegt noch die Befehls-FIFO.
Bei T stehen X/Y/Z auf 5.134/194/717, TIMSK0 auf 7 und E auf **164/−1/0**.
Der Timer1-Dienst endet bei T + 235. COMPA wird bei T + 237 gewählt
und die negative E-Flanke folgt bei T + 352. Beim ersten Test von
N59 gilt 163/0/0. Die frühere Beobachtung von C mit ausgeglichenem
E schon beim Leerstand des alten Bildes gilt hier nicht.

Bei T warten 30 ungelesene Bytes im RX-Ring, eines in der UART, 15
im TX-Ring und zwei in der Sendehardware. N60 Byte 12 endet bei
T − 15, Byte 13 bei T + 625. Die beiden UDR-Lesungen folgen bei
T + 667 und T + 750. Die Kopfspeicherungen folgen bei T + 689 und
T + 772. Beide Bytes gelangen in der richtigen Reihenfolge in den Ring.
Die längste beobachtete Differenz zwischen Byteende und UDR-Lesung
beträgt früh 542 und spät 682 Takte. Das gilt für die 944 nummerierten
Bytes N15–N66 bis zum Messende mit 849 konsumierten Bytes. Die beiden
Punkte liefern keine Schranke für weitere Phasen oder einen Druckablauf.

## Wiederholung

Die Modulpfade umfassen die A-Hilfen in `parallel/a`, deren Stamm
`task0032-ports` und die C-Dateien aus `parallel/c` von
[0aaa5d15](https://github.com/Nibbels/Repetier-Firmware/tree/0aaa5d15ac05b2a8bbeaebefc5b02f2e609b5c9a/research/task0032-ports/parallel/c). Beide Programme erfordern aktive Assertions.
[reloc_refill.py](reloc_refill.py) verwendet unter Linux mit PyPy das originale `Refill` von C,
den Bootloader aus #1436 und die A-Hilfen für Booten, SRAM- und
Codezuordnung. Parameter in Reihenfolge sind der Quellbaum 35798809,
#2992, #1436, avr-objdump, #3000, das lokale X44-Verzeichnis,
ein neuer Ausgabeordner und die Kontrollspur `aligned` samt benachbarter
`aligned.capture.json`. #3000 und #1436 dienen der historischen Kontrolle.

[reloc_refill_check.py](reloc_refill_check.py) erhält unter CPython das lokale X44-Verzeichnis, avr-objdump,
`aligned` und den Ausgabeordner. Es prüft die Anschlussverzweigungen bei
0x15232 und 0x15728, die Speicherinstruktionen der Bewegungsqueue
(0x1697), der Befehls-FIFO (0x16f4), des RX-Kopfs und -Endindex
(0x62e/0x62f) sowie die TX-Zuordnung (0x672/0x673). Die Zustandsprüfung
verwendet `transport.storage`, `output`, `credits`, `snapshot` und
`planner.decision` von C sowie `bookings` von A. Die fünf vorgepufferten
Folgebefehle bleiben beim Ende im Ring. Der Prüfer gleicht deren
Empfang separat ab. 9 frühe und 11 späte Gegenproben verändern
einzelne Wächter-, Ring-, E-, Interrupt- und Buchungsdaten und wurden
alle verworfen. Die Rohspuren bleiben außerhalb von Git.

| Datei | SHA-256 |
|---|---|
| 143964319 | `febdb3ab1b6af4ca65dce162357d0b843f289724ae750267ca759178c6c6b431` |
| 145966040 | `745e00f0fd417f45f55c4eed41c32dbf7500721ae5e69990ec889b603a0c39ac` |
| Zwei Prüferzeilen mit LF | `b74338bb17aa1ef89046de2221acc937e2def36bc922ba6d48696023f75ea225` |
