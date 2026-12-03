# Task0032: vollständiger PWM-Graph mit kohärenten Sample-Zuständen

## Ergebnis und Geltungsbereich

Read-only Research auf den vier exakt gepinnten Bildern aus `canonical-1821.zip`,
Source-SHA `95e6c4f1a02da82ba81db09f2ee23fb4552f8d30`. Es wurde keine Firmware,
kein Produktionsanalysator und keine CI-Assertion geändert. Die folgenden Werte
sind bedingte Grenzen des vollständigen PWM-Funktionsgraphen einschließlich RETI;
Hardwareeintritt und das Verhalten nach RETI sind darin nicht enthalten.

| Board | Bestehender kombinierter Graph, alte Kosten | Nur kantenabhängige Kosten | Sample-kohärent, alte Kosten | Sample-kohärent und kantenabhängig |
|---|---:|---:|---:|---:|
| RF1000 | 1221 | 1114 | 1213 | **1098** |
| RF2000 | 1391 | 1253 | 1375 | **1221** |
| RF2000v2 | 1391 | 1253 | 1375 | **1221** |
| RF2000-X44 | 1300 | 1179 | 1288 | **1155** |

Alle Zahlen sind CPU-Zyklen. „Bestehender kombinierter Graph“ bedeutet die bereits
vorhandene gemeinsame Anwendung von ConstantTracker, Timer3-Wrap-Prämisse und
`pwm_owned_memory`. Die Ergebnisse ersetzen weder bestehende P0-Grenzen noch eine
globale UART-, OVF- oder Foreground-Zulassung. Insbesondere sind
1221 + 10 Eintrittszyklen + 33 RX-Präfixzyklen = 1264 gegenüber der 1279-Grenze nur
die isolierte Kombination eines PWM-Carry-in mit dem RX-Präfix. Weitere höhere
Interrupts, eine bereits begonnene Instruktion, RETI-Fortsetzung, weitere RX-Arbeit
und Foreground-Arbeit müssen in einer gemeinsamen Antwortzeitanalyse enthalten
sein.

## Belegter Widerspruch im bisherigen RF2000-Maximalpfad

Der bisherige 1391-Zyklen-Pfad ruft innerhalb desselben
`heaterClockSnapshot(unsigned int&)` zweimal `synchronizeHeaterSamples()` auf.
Die beiden CALL-Stellen sind `0x2e52e` und `0x2e54c`; der äußere Snapshot-Aufruf
kommt von `0x2f74e`. Zwischen den beiden Synchronisationen liegen TCNT3-Lesezugriffe,
Stores auf das lokale `now` und TIFR3-Prüfungen. ADC-Publikation beginnt erst nach
dem äußeren Return, ab `0x2f752`.

Für jedes der vier Samplebytes `0x06b0` bis `0x06b3` wählt der alte Maximalpfad
bei beiden Synchronisationen zugleich:

| Bit | Voraussetzung des gewählten Pfades | Ergebnis der ersten Synchronisation |
|---|---:|---:|
| SampleValid, Bit 0 | 1 | 1 |
| SampleReserved, Bit 3 | 1 | 1 |
| SamplePrevious, Bit 5 | 0 | 1 |
| ReservationPrevious, Bit 6 | 0 | 1 |

Für Sample 0 setzen ORI bei `0x2e448` und `0x2e450` die beiden Previous-Bits;
STS bei `0x2e3ee` publiziert sie zurück in dasselbe Arraybyte. Die zweite
Synchronisation kann diese Bits ohne einen dazwischenliegenden Writer nicht
wieder als null lesen. Ein einfaches konkretes Beispiel ist
`0x09 -> 0x69 -> 0x00` bei zwei kontinuierlichen Synchronisationen.

Ein schon gesetztes TOV3 und ein zusätzlicher neuer Timer3-Überlauf bleiben
ausdrücklich zulässig. Der Widerspruch betrifft die SRAM-Zustände zwischen den
beiden echten Aufrufen, nicht das Auftreten zweier Synchronisationen.

## Vollständige Neuberechnung

Der Treiber erfasst den vorhandenen PWM-DAG aus `irq-mask-cfg.py` und bildet das
Produkt mit einem kleinen Zustand pro Samplebyte. Es werden nur die Bits
0, 3, 5 und 6 geführt. Jeder Byteanfangswert ist zulässig; die übrigen Bits sind
für diese Verfeinerung unbekannt. LDS lädt die aktuellen Bytefakten, SBRS/SBRC
prüft den tatsächlich gewählten Zweig, ANDI/ORI transformieren die Fakten und
STS schreibt sie zurück. Die Fakten werden nur innerhalb desselben äußeren
Snapshot-Aufrufs gehalten und beim Return vollständig verworfen.

Der Zustandsschlüssel enthält weiterhin den kompletten Basisgraphzustand mit
PC, Aufrufkontext, vorhandenen Konstanten-/Flaginformationen, Stack- und
Timer3-Zustand. Nur Pfade mit identischem Basiszustand und identischen neuen
Sample-Fakten werden zusammengeführt. Die beiden Kostenmaße werden separat
maximiert; sie werden nie miteinander addiert oder aus voneinander unabhängigen
Maxima subtrahiert.

| Board | Basiszustände | Produktzustände | Widersprüchliche Produktkanten verworfen | Max. Schattenzustände pro Basisknoten |
|---|---:|---:|---:|---:|
| RF1000 | 10639 | 14280 | 138 | 20 |
| RF2000 | 13276 | 84581 | 2418 | 260 |
| RF2000v2 | 13276 | 84581 | 2418 | 260 |
| RF2000-X44 | 13055 | 28380 | 594 | 68 |

Kein ADC-Zustand wird aufgrund eines idealen Kaltstarts ausgeschlossen. Es wird
keine neue gemeinsame Prescaler-Phase vorausgesetzt. Batch-Flags, Fan-Zustände
und zeitliche TCNT-/OCR-/Compare-Flag-Korrelationen werden nicht zusätzlich
eingeschränkt.

## Kosten und Schutzprüfungen

Jede tatsächlich erreichte BR- oder Skip-Kante wird gegen ihre legalen Ziele
geprüft. Bedingte Sprünge kosten 1 oder 2 Zyklen; Skips kosten 1, 2 oder 3 Zyklen,
abhängig vom tatsächlich übersprungenen 2- oder 4-Byte-Befehl. Fallen Branchziel
und Fallthrough zusammen, bleibt wegen der zusammengeführten DiGraph-Kante der
größere Wert von 2 erhalten. Nicht aufgelöste Schleifen oder zusätzliche
SCC-Zuschläge werden durch diesen Treiber nicht stillschweigend neu bewertet;
der PWM-Graph muss hierfür vollständig azyklisch sein.

Der neue Treiber prüft vor jeder Wrap-Verfeinerung selbst eine unabhängige
Eingangsgrenze: ConstantTracker ist erlaubt, Timer3-Wrap-Tracking und private
SRAM-Verfeinerung sind ausgeschaltet. Diese unbeschränkten Werte sind
1518 / 1799 / 1799 / 1608 Zyklen, jeweils ohne Interruptöffnung. Sie liegen strikt
unter 65536, sodass auch bei einem hypothetischen Timer3-/1-Takt höchstens ein
neuer Überlauf innerhalb des gesamten Körpers möglich wäre. Die Ein-Wrap-Prämisse
wird damit nicht aus der bereits verfeinerten Rechnung begründet.

Die Writer-/Alias-Grenze ist ausdrücklich dieselbe Art von Voraussetzung wie
beim bestehenden privaten SRAM-Tracking: gültige C++-Objektzugriffe und intakte
ABI-/Stackbereiche. Der Zeiger auf `now` wird am echten Aufruf aus dem lokalen
Y-Frame gebildet. Im Scope sind nur die vier geprüften lokalen Y-/Y+1-Stores,
direkte SRAM-STS sowie ABI-Push/Pop/Call-Speicherung erlaubt. Direkte Stores in
Register-/MMIO-Bereiche, neue SBI/CBI-Writer oder andere OUT-Ziele werden
abgewiesen; aktuell ist nur der bereits modellierte TIFR3-OUT vorhanden.
Alle Call-Ziele im Scope sind die geprüfte Synchronisationsfunktion. Der
I-Zustand bleibt im ganzen PWM-Graphen null. Unbekannte R24-Schreiboperationen,
auch MOV/MOVW/POP und LPM/ELPM, verwerfen die Registerfakten. Ein anschließender
Sample-Store ohne neuen nachvollziehbaren Load scheitert geschlossen.

## Prüfung und unabhängiger Review

Jeder Boardlauf prüft 23 isolierte Branch-/Skip-Fälle und 5120 arithmetische
Samplefälle. Zusätzlich werden alle tatsächlich gelinkten Ein-Byte-Transforme
für alle 256 Eingangsbytes sowohl mit bekannten als auch mit zunächst unbekannten
Abstraktionsfakten ausgeführt und gegen die vollständige C++-Transformation
verglichen: 2048 / 4096 / 4096 / 3072 Fälle. Diese Fragmentmaxima werden nur als
Konsistenzprüfung protokolliert und nicht zur Zusammensetzung der Gesamtgrenze
verwendet.

Ein unabhängiger Review des finalen Treibers hat auf RF2000 alle 98494 versuchten
Produktkanten gegen einen separaten Transfer über Mengen zulässiger Bitmuster
geprüft. Eine unabhängige Rückwärts-DP bestätigt die 84581 Produktzustände,
2418 ausgeschlossenen Kanten und beide Gesamtmaxima 1375 / 1221. Zusätzlich
wurden 42120 abstrakte AND/OR-/Bit-Constraint-Fälle geprüft. Im gepinnten Bild
wurde kein verbleibender Soundnessfehler gefunden. Der Review führte dazu,
die oben beschriebene unverfeinerte Ein-Wrap-Eingangsprüfung ausdrücklich in
den Treiber aufzunehmen.

## Reproduzierbare Evidenz

Der eigenständige Treiber heißt `pwm-sample-coherence-1821.py` und hat SHA256
`cef5db80a238e979415ed52f9dca09d4f18de070fcf188e9ec24864f9676223f`.
Er benötigt den unveränderten Repo-Analysator, das CI-Archiv, den Boardnamen,
den JSON-Ausgabepfad und NetworkX. Der verwendete NetworkX-Stand ist 3.7 unter
`/tmp/rfx000-readonly-audit-py`. Die Argumente `--repo`, `--archive`, `--board`,
`--output` und gegebenenfalls `--networkx-path` machen diese Abhängigkeiten
explizit. Alle vier JSON-Berichte stehen unter den zugehörigen Namen
`pwm-sample-coherence-1821-<Board>.json`.

Jeder Bericht enthält SHA256 für Archiv, ELF, HAL.cpp, Disassembly, Treiber und
alle beteiligten Analysatormodule. Änderungen an Treiber oder Analysatormodulen
während der Rechnung werden abgewiesen. Die Berichte beziehen sich auf #1821;
eine Identität mit anderen CI-Bildern muss separat über deren Artefakte belegt
werden.

Der nächste sinnvolle Qualifikationsschritt ist ein eigener, klar benannter
Diagnoseausgang für diese gemeinsame Sample- und Kantenverfeinerung, mit den
genannten Eingangsprüfungen. Die bestehenden konservativen Felder und die
globale Zulassungsentscheidung bleiben davon unabhängig, bis die gemeinsame
Antwortzeitanalyse diese Grenze mit allen übrigen Kosten und Ankünften verbindet.
