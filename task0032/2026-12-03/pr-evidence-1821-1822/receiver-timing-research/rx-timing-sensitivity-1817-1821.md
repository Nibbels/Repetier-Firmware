# Task0032: UART-Zeitpunktsensitivität auf RF2000

## Ergebnis

**Der bisherige RF2000-Verlust hängt in diesen Fällen nicht an Completion +616,
wohl aber am ungesicherten Zeitpunkt der DOR-Startdetektion.** Der Kandidat liest
früher und behält in allen 16 für ihn gerechneten Fällen die 96 angebotenen Bytes.
Die Referenz verliert bei der bisherigen Startsemantik in allen 12 Fällen ein
Byte. Mit einer um 36 Zyklen verschobenen Startdetektion verschwinden beide
Verluste der Referenz; bei einer Verschiebung um 32 Zyklen bleibt einer bestehen.
Das ist eine Aussage über deklarierte Ereignismodelle und keine Feststellung
eines tatsächlichen Silizium-DOR-Zeitpunkts.

Insgesamt wurden genau 32 Fälle gerechnet:

| Variation | Bilder | Phasen | Completion ab unveränderter Basismarke | DOR-Start ab Basismarke | Reihenfolge bei Gleichzeitigkeit | Fälle |
|---|---:|---|---|---|---|---:|
| Completion und Read-Tie | 1817 und 1821 | 0, 32 | 612, 616, 620 | 0 | Read zuerst und Peripheral zuerst | 24 |
| Späte Startdetektion | 1817 und 1821 | 0, 32 | 616 | +36 | Read zuerst | 4 |
| Validierungsnaher Zwischenpunkt | 1817 und 1821 | 0, 32 | 616 | +32 | Read zuerst | 4 |

Weitere Varianten wurden nicht gerechnet. Bei +32 und +36 bleiben die absoluten
Completion-Zeitpunkte unverändert. Nur der an `UsartRx` übergebene Startzeitpunkt
verschiebt sich. Die Perioden bleiben 640 CPU-Zyklen. Die bisherige Basismarke des
ersten Frames bleibt 49151 für Phase 0 und 49152 für Phase 32.

## Completion 612/616/620 und beide Ereignisreihenfolgen

Bei DOR-Startoffset 0 ist das Resultat unter beiden geprüften Reihenfolgen gleich:

| Bild | Phase | Completion 612: max. Completion→UDR | Completion 616 | Completion 620 | UDR-Reads / Software-Ringbytes | Verlust |
|---|---:|---:|---:|---:|---|---|
| Referenz 1817 | 0 | 1311 | 1307 | 1303 | 95 / 74 | Byte-ID 74, Lossflag 8 |
| Referenz 1817 | 32 | 1342 | 1338 | 1334 | 95 / 74 | Byte-ID 74, Lossflag 8 |
| Kandidat 1821 | 0 | 854 | 850 | 846 | 96 / 96 | keiner |
| Kandidat 1821 | 32 | 885 | 881 | 877 | 96 / 96 | keiner |

Alle Zeitangaben sind CPU-Zyklen. Die erste für das kritische FIFO freie Stelle
entsteht beim UDR-Abschluss von Byte 72: bei Phase 0 in Zyklus 97154, bei Phase 32
in Zyklus 97186. Unter der bisherigen Startsemantik liegt der auslösende Start
des Frames 75 bei 97151 beziehungsweise 97152. Byte 74 geht deshalb drei
beziehungsweise 34 Zyklen vor dieser Freigabe verloren. Die Completion-Variation
ändert dieses Verhältnis in den geprüften Fällen nicht.

Nach dem Hardwaremodellverlust verarbeitet die unveränderte Firmware noch 95
UDR-Reads, behält wegen ihres wirklichen Fehler-/Quarantänepfades jedoch nur die
74 vor dem Fehler akzeptierten Ringbytes. Der Treiber ersetzt diesen Pfad nicht
durch eine vereinfachte Verlustregel.

## Einfluss der Startdetektionshypothese

Hier bleibt Completion absolut auf der bisherigen +616-Marke. Ein positives
Delta bedeutet, dass die kritische UDR-Freigabe erst nach dem hypothetischen
DOR-Ereignis liegt; ein negatives Delta bedeutet frühere Freigabe.

| DOR-Startoffset | Referenz Phase 0: Delta / Ergebnis | Referenz Phase 32: Delta / Ergebnis | Kandidat Phase 0 und 32 |
|---:|---|---|---|
| 0 | +3 Zyklen / 95 Reads, 74 Ringbytes | +34 Zyklen / 95 Reads, 74 Ringbytes | jeweils 96 / 96 |
| +32 | −29 Zyklen / 96 Reads, 96 Ringbytes | +2 Zyklen / 95 Reads, 74 Ringbytes | jeweils 96 / 96 |
| +36 | −33 Zyklen / 96 Reads, 96 Ringbytes | −2 Zyklen / 96 Reads, 96 Ringbytes | jeweils 96 / 96 |

Die maximalen Completion→UDR-Latenzen bleiben für diese drei Startsemantiken
1307 / 1338 Zyklen in der Referenz und 850 / 881 im Kandidaten. Der Kandidat
verkürzt die hier beobachtete maximale Latenz somit um 457 Zyklen pro Phase.
Das ist eine Messung dieser endlichen Fälle, keine neue allgemeine WCET-Grenze.
Die nur zwei Zyklen Abstand des Referenzfalls bei +36 zeigen, weshalb eine
ungenau definierte interne Empfängerzeit nicht als gesicherte Hardwareaussage
behandelt werden darf.

## Korrigierte Hardwareaussage

Die Primärquelle ist das
[ATmega2560-Datenblatt DS40002211A](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf),
insbesondere §22.7.4 und DOR-Registerbeschreibung sowie §22.8.1/2,
Abbildungen 22-5 bis 22-7. Der DOR-Text bindet den Verlust an einen vollen
Zwei-Byte-Empfangspuffer, ein wartendes Zeichen im Schieberegister und die
Erkennung eines neuen Startbits. Die Clock-Recovery-Beschreibung unterscheidet
den ersten Low-Sample von der Mehrheitsentscheidung der mittleren drei Samples.
Sie legt im geprüften Text den genauen DOR-Latchzyklus relativ zu diesen beiden
Schritten nicht ausdrücklich fest.

Für die nominale Fixture mit U2X0=0 und UBRR0=3 liegen die 16 Samples je Bit
vier CPU-Zyklen auseinander. Wird Sample 1 als t=0 gesetzt, liegen die
Startbit-Samples 8/9/10 bei +28/+32/+36 und die entsprechenden Stopbit-Samples
des 8N1-Frames bei +604/+608/+612. Daraus folgt noch keine gesicherte interne
FIFO-/RXC-Transferzeit von +612, +616 oder +620. Ebenso beweist eine bereits
rechnerisch feststehende Mehrheit nach zwei gleichen Samples keinen DOR-Latch
bei +32. Die hier verwendeten Startoffsets 0, 32 und 36 sind deshalb getrennte
Hypothesen und keine vermessene oder vollständig eingegrenzte Hardwarelatenz.

Die belastbare Formulierung lautet: Die CMP-Änderung verbessert in diesen
gepinnten Firmwarebildern die simulierte RX-Bedienung. Der konkrete Verlust der
Referenz ist unter den deklarierten Startsemantiken 0 beziehungsweise teilweise
32 reproduzierbar, verschwindet aber unter der ebenfalls untersuchten
Startsemantik 36. Ein Verlust auf realem Silizium und eine allgemeine verlustfreie
UART-Zulassung sind damit nicht bewiesen.

## Unveränderte Bewegung und Modellprüfungen

Alle 32 Fälle behalten die bestehenden Assertions der tatsächlichen
`nested_e_linked.trial` bei. Je Fall werden 576 Primärslots, 812 physische
E-Flanken, 32 CMP-Flanken und null abschließende E-Schuld geprüft. Timer-,
STEP/DIR-, atomare E-Publikations-, Register-, Far-Register- und Stackbedingungen
bleiben aktiv. Die Reihenfolge und der Inhalt jedes gelesenen Bytes werden
unabhängig von seinem Payload über die Frame-ID bilanziert; jeder Frame muss
genau einmal gelesen oder als verloren erfasst sein. Die Software-Ring- und
Fehlerzustände werden vom bestehenden `receiver_result` gegen die wirklichen
Firmwarezugriffe geprüft.

Der Treiber ruft die unveränderte Trial-Funktion direkt auf. Die weiterhin
unveränderte Produktionsfunktion `replay_nested_rx` mit ihrer 96-Byte-Assertion
wird für die gezielte Baseline-Verlustmessung nicht umgeschrieben. Auf dem
Kandidaten fordert der externe Treiber zusätzlich in jedem Fall 96 UDR-Reads,
96 neue Ringbytes, keinen DOR und keine Firmware-Lossflags. Es wird keine
Assertion im CPU-, Receiver- oder Bewegungsmodell abgeschaltet.

Die acht ursprünglichen Fälle mit Completion 616 und Startoffset 0 stimmen
auch in ihren vollständigen dynamischen Trial-Daten mit den zuvor gesicherten
RF2000-Replays überein. Abweichungen betreffen ausschließlich die zusätzlichen
Wrapperfelder `receiveSchedule`, im alten Baseline-Bericht
`expectedSuccessAssertionPassed` sowie dessen älteren beschreibenden Scope-Text.

## Provenienz und Reproduktion

| Bestandteil | Gepinnter Stand |
|---|---|
| Referenzbild | Canonical 1817, `f132031fb7721a3e4e367095e3a0248ebffcb981` |
| Kandidatenbild | Canonical 1821, `95e6c4f1a02da82ba81db09f2ee23fb4552f8d30` |
| Unveränderte Modellmodule | `9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22` |
| Eigenständiger Treiber | `rx-timing-sensitivity-1817-1821.py` |
| Treiber-SHA256 | `06d15e73dd53fb0a57a9e9729956ca737910cd98abeb404008f85b80547a3b7b` |

Die sechs vollständigen Ergebnisdateien heißen
`rx-timing-sensitivity-{1817,1821}-detector{0,32,36}.json`. Sie enthalten alle
Trial-Daten, Byte-Reads, Status-Reads, Shift→FIFO-Transfers, konkrete verlorene
Byte-IDs samt Auslösezeit und nachfolgender UDR-Freigabe sowie die Eingabe- und
Modulhashes. Alle Modelldateien werden vor und nach jedem Lauf bytegenau gegen
den Git-Stand 9f70 geprüft. ELF, Disassembly, Symbole, HEX, IRQ-Kosten und
Transportdaten werden direkt aus dem jeweiligen CI-Archiv gelesen und unter
demselben Firmware-SHA/ELF-Hash gebunden. Die tatsächlich verwendeten DWARF-Layouts
werden mit dem bestehenden Validator geprüft.

Während eines Laufs speichert der Treiber nach jedem abgeschlossenen Fall atomar
einen Zwischenstand mit `complete=false`. Erst die abschließende Ausgabe setzt
`complete=true`. Die sechs hier archivierten Roh-JSONs sind diese vollständigen
Endstände: zwölf Fälle je Detector0-Datei und zwei je Detector32-/Detector36-Datei.
Die Rohdaten wurden danach weder nachverarbeitet noch durch zusätzliche Läufe
ersetzt. Kleinere zuvor sichtbare Detector0-Dateien waren Zwischenstände desselben
laufenden Prozesses. Die Zusammenfassung wird ausschließlich aus den vollständigen
Rohdateien abgeleitet und separat gespeichert.

Die Treiberparameter legen Repo, Archiv, Run-Nummer und Ausgabepfad fest. Die
Defaults berechnen die 12 Startoffset-0-Fälle je Bild. Für die beiden zusätzlichen
Hypothesen wird `--detected-start-shift` auf 32 beziehungsweise 36,
`--completions` auf 616 und `--orders` auf `read-first` gesetzt. Es werden nur
aus dem Archiv entnommene temporäre Header/ELF-Dateien und die angegebenen
Evidenzdateien geschrieben; Firmware, Analysatoren und CI bleiben unverändert.

PWM, Timer0 OVF, TX, echte Foreground-Arbeit, beliebige Ankünfte,
Takt-/Baudratentoleranzen, analoge Empfängersynchronisation und die exakte
interne FIFO-/DOR-Pipeline bleiben außerhalb dieser endlichen Sensitivitätsmatrix.
Alle Ergebnisse behalten `releaseProof=false`.
