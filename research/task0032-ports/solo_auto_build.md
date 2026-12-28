# RF2000-X44 · Welche Eingaben der TX-Rechnung gleich geblieben sind

[Der Archivvergleich](solo_auto_build.py) prüft den Teil der Eingaben von
[solo_tx_dms_zstage](solo_tx_dms_zstage.py), der aus dem Arduino-CI-Archiv kommt.
Für #2995 und #2997 ist dieser Teil identisch. Bei #2999 wechselt ein Byte
im Firmwaretext. Die automatische Wiederverwendung bleibt dafür gesperrt.

| Arduino-Builds | Vergleich der Anwendung | Gleiche TX-Eingaben im Archiv |
|---|---|---|
| #2994 → #2995 | M400-Änderung und neue Anordnung des Codes | Nein |
| #2995 → #2997 | 247.996 Flashbytes, vollständiges ELF und alle 731 benannten Codeabschnitte gleich | Ja |
| #2995 → #2999 | Alle 731 Codeabschnitte gleich. In `Com::tFirmware` wechselt an Flashadresse `0x1191` der Tag von 27 auf 28. Dezember 2026 | Nein |

## Bindung an die Daten

Bei einer vollständigen Wiederholung auf #2995 wurden 210 verschiedene
ZIP-Mitglieder gelesen. Dazu gehören die 200 Sketch-Dateien, ELF, HEX,
Symbole, Disassemblierung, Verifikation, Zusammenfassung und die vier
Berichte für IRQ, Compare-Ende, UART und Advance. Der Vergleich prüft
die HEX-Prüfsummen und sämtliche geladenen Bytes gegen das ELF. Die
Map-Datei muss zu der im Build hinterlegten Prüfsumme passen. Ihr
Inhalt geht nicht in die TX-Rechnung ein.

Der Schlüssel `inputSha256` umfasst die Quellen, das vollständige ELF,
HEX, Symbole, Verifikation, Listing und die ausgewerteten JSON-Daten
für X44 einschließlich der gemeinsamen Einstellungen. Aus dem Listing
entfällt nur die geprüfte temporäre Pfadzeile am Anfang. Der UART-Bericht
muss zuvor zur ungekürzten Datei passen. Der Vergleich prüft die
Buildrevisionen der Berichte gegen die jeweilige Zusammenfassung.
Revision, ZIP- und Map-Prüfsummen sowie die vom Pfad abhängige
Listing-Prüfsumme dienen der Zuordnung des jeweiligen Laufs. Sie gehen
nicht in den gemeinsamen Schlüssel ein. Das Ergebnis nennt beide
Revisionen und Archivprüfsummen getrennt.

`track_reads` überwacht die ZIP-Lesezugriffe der Erzeugung im selben
Python-Prozess. Andere Archive und unbekannte Mitglieder stoppen die
Erzeugung. Bei neuen Abfragen innerhalb einer JSON-Datei muss der
ausgewertete Ausschnitt geprüft und gegebenenfalls erweitert werden.
Die aufrufende Prüfung bindet zusätzlich die vertrauenswürdige Referenz,
Prüfprogramme, Laufzeitumgebung, Voraussetzungen und gespeicherten
Ergebnisse. Die Archivgleichheit allein genügt dafür nicht.

## Auswirkung einer Änderung

Der Vergleich teilt den Code ab `__ctors_end` an den benannten Stellen
des Listings auf. Ein Abschnitt kann auch eine lokale Marke oder
Füllbytes enthalten. Die 731 Abschnitte je Bild von #2994 und #2995
verteilen sich wie folgt.

| Befund | Anzahl |
|---|---:|
| Unverändert an derselben Stelle | 7 |
| Bytegleich an anderer Stelle | 203 |
| Andere Bytes, davon 506 nur wegen absoluter CALL/JMP-Ziele | 520 |
| Nur im alten bzw. neuen Bild benannt | je 1 |

Bei den 506 Abschnitten stimmen Befehl, Zielname und Abstand zum
Zielanfang überein. Der Prüfer liest dafür die beiden Befehlswörter
direkt aus dem Flash. Er berücksichtigt die direkten Aufrufer beider
Bilder für die Nachprüfung. Bei einem isolierten Kontrollwechsel im
Drucksensordienst an `0x92aa` findet er 123 abhängige Abschnitte
einschließlich `main`.

Das grenzt die weitere Untersuchung ein. Gleicher Zielname und
Abstand garantieren weder gleichen Zielcode noch gleiche Laufzeit.
Indirekte Aufrufe, Fallthrough, Tabellen, Daten und Wechselwirkungen
der Interrupts bleiben gesondert zu prüfen. Bei geänderten Eingaben
gibt der Vergleich keine Zeitnachweise frei. Auch eine reine Änderung
des sichtbaren Datums führt zu einem neuen Schlüssel.

Der [gesonderte Programmvergleich](solo_auto_transfer.md) behandelt die
identifizierten M115-Datumswechsel zu #2999 und #3000 einzeln.
Er kann unter den dokumentierten Voraussetzungen die statische
RX-Rechnung bestätigen. Der allgemeine Schlüssel bleibt verschieden.

## Wiederholung

[Die Gegenproben](solo_auto_build_test.py) erwarten Python ab 3.11 mit
aktiven Assertions und die vier Arduino-ZIPs in der Reihenfolge #2994,
#2995, #2997, #2999. Die Archivprüfsummen sind dort hinterlegt. Geprüft
sind die drei Vergleiche, sieben geänderte Archiveingaben im Speicher,
die Drucksensoränderung, drei Änderungen beim Sprungvergleich und drei
unzulässige Lesezugriffe. Alle Prüfungen bestanden. Es gilt durchgehend
`releaseProof=False`.
