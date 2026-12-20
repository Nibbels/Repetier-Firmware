# Task0032 H3 · Start, Sprungtabellen und Abschaltpfad

**Ergebnis für #2943 und #2946.** Alle acht gelinkten Anwendungen bestehen den ergänzenden Test. Die historischen Werte 3 Byte, 16 Tabellen und 2 Kontexte gehören zum in [Task0034](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0034.md) qualifizierten Stand #1327. Die aktuellen 5 Byte, 13 Tabellen und 3 Kontexte lassen sich am jeweiligen ELF begründen. Das bestehende P0-Gate bleibt unverändert. `releaseProof=false`.

```sh
python3 -B tools/task0032/h3_control.py base.zip candidate.zip
```

Der Prüfer bindet die äußeren ZIPs per SHA-256 an die Merge-Commits `32aaa27be99367a2d2836580fc2b2e042d80c9e8` und `bab44f808aac1b41ac08cf2ff8ed40b404997d8f`. Ein neuer Link benötigt eine eigene Bewertung. Der gesonderte ADS-Abbruch in #2946 bleibt außerhalb dieses Nachweises.

| Board | Geprüfte Instruktionen #2943 → #2946 | Aufgelöste Tabelleneinträge über Trampolin | Konstruktorschritte | Heizung / STEP / ENABLE / alle Ausgänge, Takte |
|---|---:|---:|---:|---:|
| RF1000 | 97.036 → 97.073 | 72 → 64 | 236 | 29 / 66 / 79 / 83 |
| RF2000 | 99.852 → 99.889 | 147 → 84 | 234 | 31 / 67 / 82 / 108 |
| RF2000v2 | 99.848 → 99.885 | 95 → 53 | 234 | 31 / 67 / 82 / 108 |
| RF2000-X44 | 97.641 → 97.678 | 73 → 41 | 234 | 24 / 56 / 69 / 95 |

## Was die Prüfung zusätzlich absichert

- **CRT.** `startup-stack.py` prüft Reset, ausgeschaltete Interrupts, Kopier- und Löschschleifen sowie einen Konstruktor. Der Rücksprung zum Tabellenläufer belegt 3 Byte. Der Konstruktor sichert r28 und r29, benutzt Y für eine begrenzte Nullinitialisierung und stellt Y vor dem RET wieder her. Eine zusätzliche Auswertung der Schreibadressen ordnet alle sechs Schleifendurchläufe `DiagnosticHistory::media` bei Offset 13 bis 18 zu. Dieser Spitzenbedarf von 5 Byte endet vor dem bereits verbuchten Aufruf von main. Nur RF2000v2 #2946 erreicht den Konstruktor direkt bei `0xc036`. Das dort noch vorhandene Trampolin `0x039a` hat keine eingehende Kante.
- **Sprungtabellen.** `switch-table-guards.py` prüft 12 u8- und 1 sign8-Tabelle mit 269 Einträgen je Bild. Der Ergänzungstest bindet zusätzlich alle Grenzen an den Bericht und prüft je Board Funktionssignaturen, Vergleich, Standardziel und sämtliche aufgelösten Einträge in ihrer Reihenfolge relativ zum Dispatcher. Die Fingerabdrücke bleiben trotz verschobener Adressen gleich. Die Einträge verteilen sich auf GCodeInput (81), EepromZones (20/21/20), EventLog (11/11/7/32), ThermalEmergency (11/12), UIDisplay (12) und dispatchScanWork (10/21). Die 13 Dispatcher und genau der geprüfte CRT-Aufruf sind die einzigen Eingänge zum Tabellenhelfer. Im historischen Prototyp #1006 waren 14 u8, 1 sign8 und 1 u16 dokumentiert. Welche einzelnen Tabellen gegenüber #1327 entfielen, ist ohne das damalige ELF offen.
- **Abschaltung.** `direct_2929.check` bindet 115 direkte Registerschreibstellen und die zwei frühen WDT-Schreibzugriffe. Auf den beiden UI-Wegen steht ein CALL bzw. ein abschließender JMP aus `UIDisplay::executeAction`. Dazu kommt der bereits maskierte CALL aus `resetFromSerial`. A73 weist `emergencyStop` mit I=0 und I=1 sowie die UI mit I=1 aus. Der Test gleicht diese Angaben mit beiden maskierten Abschaltaufrufen in allen betreffenden Kontextzeilen ab. Die vollständige I-Analyse stammt aus A73.
- **Unabhängige Kontrolle.** Aus den Maschinenworten werden Instruktionsbreiten und Kontrolltransfers einschließlich beider Skip- und Verzweigungsfälle geprüft. Nur EIJMP im Tabellenhelfer und EICALL für den Neustart sind indirekte Sprünge oder Aufrufe. Die Rückkehradressen gelten als intakt. Kein weiterer Einstieg umgeht die bewachten Abschnitte. Nach `terminal_reset_proof.verify` wird jeder vorgeschriebene Schritt im Abschaltzweig einzeln unterbrochen. In keinem Fall bleibt ein Pfad zur Warteschleife oder zum Neustart. Der normale Rückweg bleibt im Ausgangsgraphen. Die CPU-Warteschleife bleibt zeitlich unbeschränkt.

Die Takte sind Obergrenzen aus den gelinkten Instruktionen ab SREG-Sicherung für den Abschaltzweig. Fehlererkennung, Eintrittsverzögerung, dazwischentretende Interrupts vor CLI und elektrische Reaktion sind ausgenommen. Gültige Speicherzugriffe, die geprüfte Disassemblierung, AVR-ABI mit r1=0 und fehlende indirekte Aliase auf EIND, SREG und Rücksprungadressen bleiben Voraussetzungen. Nur der CRT schreibt direkt auf EIND und setzt es auf null.

**Gegenproben.** Acht je Bild erkennen doppelte Sicherung von r28, Austausch eines gültigen Tabellenziels, vertauschte Tabellenbereiche, zusätzlichen IJMP, externen Einstieg in die Warteschleife, übersprungenen Heizungsstopp, falschen Kontext und fehlenden Maschinenstopp. Dazu kommen vier gültige und neun abgewiesene bestehende Switch-Fixtures.

Für eine spätere Freigabe müssen die vollständigen A73-Kontext- und Eigentumsnachweise mit dem aktuellen Link übereinstimmen. Eine bloße Änderung der drei Zählwerte oder ein pauschaler Vergleich mit größeren bzw. kleineren Grenzen würde Umgehungen und falsch zugeordnete Ziele übersehen.
