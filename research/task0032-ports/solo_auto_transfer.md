# Solo X44 · Welche RX-Aussage beim Datumswechsel erhalten bleibt

**Die statische RX-Tabelle des RF2000-X44 aus Arduino #2995 gilt auch für #2999 und #3000.** In beiden Vergleichen wechselt an der Flashadresse `0x1191` das Datum in der Antwort auf M115 von `Dec 27 2026` auf `Dec 28 2026`. Der [allgemeine Archivvergleich](solo_auto_build.md) meldet unterschiedliche Eingaben und behält `reusable=False`. Der [zusätzliche Prüfer](solo_auto_transfer.py) gibt für diese beiden einzeln geprüften Fälle `staticRx=True` zurück.

Übertragbar sind die Zeitgrenzen und noch offenen Phasenmasken unter denselben Modellvoraussetzungen für dieselben Eintrittszustände. Die [Referenztabelle](solo_auto_cache.py), ihre Skripte und ihre Prüfsumme sind weiterhin gesondert zu prüfen. Der Vergleich ändert keine Programme, Pins, Ursprungsarchive oder Ergebnisse. Die ursprüngliche Rechnung läuft auf #2995.

**Der Host kann das geänderte Byte lesen und darauf reagieren.** Welche Adresspaare und Timerphasen ein konkreter Druck durchläuft, kann deshalb abweichen. Beobachtungen, Zeitspuren, Befehlsfolgen und ein bestimmter Inhalt der seriellen Ausgabe werden nicht übernommen. Die Entscheidung über P0, andere Boards, Native-Builds und eine Freigabe bleibt getrennt. Es gelten `runHistory=False` und `releaseProof=False`.

## Prüfung der Eingaben

- Die Positivliste bindet das veröffentlichte ZIP, die getestete Revision und den von der CI gemeldeten SHA-256 des temporären Eingabearchivs. Dieses Zwischenarchiv fehlt im veröffentlichten ZIP. Der Prüfer gleicht seinen festgehaltenen Wert mit A73, IRQ und Advance ab. Die Prüfsummen der veröffentlichten Dateien berechnet er jeweils neu.
- [Die Datumsprüfung](solo_auto_date.py) vergleicht das vollständige ELF und beide betroffenen Datenzeilen des Listings. Alle 200 Sketch-Dateien, die Symbole und alle 731 benannten Codeabschnitte sind gleich. Das HEX stimmt Byte für Byte mit den geladenen ELF-Daten überein. Beide kombinierten Bootloader-Dateien bilden dieselbe Anwendung ab. Die Lücke und der Bootloader sind unverändert.
- Der Prüfer berechnet die Prüfsummen von ELF, Map, Listing, EEPROM und allen drei Programmabbildern. Die Werte müssen zu den jeweiligen Angaben in Zusammenfassung und A73 passen. Die vier statischen Berichte für IRQ, Compare-Ende, UART und Advance stimmen nach Prüfung ihrer laufbezogenen Kennungen in sämtlichen gemeinsamen und X44-spezifischen Daten überein. Die zusätzliche A73-Prüfung umfasst Startcode, Sprungtabellen, Vordergrund, Interrupts, Sperren und Quellzuordnung.

## Zusätzliche EEPROM-Angaben in #3000

Bei #3000 (`c48c392c`) enthält die A73-Vordergrundprüfung zusätzlich `eepromAdmission`. Der Prüfer gleicht die fünf Schreibstellen für EECR bei `0x3bc02`, `0x3bc14`, `0x3bc1e`, `0x3bc26` und `0x3bc28` mit dem verknüpften Programm und dem Registerinventar aller drei Builds ab. Die [RX-Rechnung](solo_auto_paths.py) berücksichtigt die vier zusätzlichen Takte pro Besuch bereits im Referenzlauf.

Der längste geschlossene lokale Abschnitt bleibt bei 994 Takten. Die nominale A73-Angabe von fünf Takten für den laufenden Befehl ergibt zusammen 999 Takte. Mit EEPROM-Zuschlag sind es sechs und zusammen 1.000 Takte. Für #3000 müssen diese Angaben auch zur separat gebundenen `checkedLeaseResponse` passen. Erst nach dieser Prüfung vergleicht das Programm die gemeinsamen A73-Felder. Die zusätzliche Heizungsbewertung aus #3000 gilt ausschließlich für diesen Build.

## Kann das Byte in der Zeitrechnung eine Rolle spielen?

Die [Vordergrundanalyse](solo_native_stack.py) und die [Interruptanalyse](solo_irq_preserve.py) berechnen die Graphen aus beiden tatsächlichen Abbildern. Die 89.940 Vordergrund- und 8.670 Interruptadressen stimmen jeweils überein. Kein Befehl überlappt den Textbereich von `0x1164` bis ausschließlich `0x1220`. Die 13 Sprungtabellen liegen separat. Für **alle zehn Flash-Lesebefehle der Interrupts** prüft das Programm die Adressbildung einschließlich der vier Zugänge zur Periodentabelle. Selbst bei beliebigem Indexbyte liegen die Leseadressen außerhalb des Textbereichs.

Bei den 166 Flash-Lesestellen des Vordergrunds bleiben gewöhnliche Datenwerte in der Zeitschranke offen. Die Gültigkeit der ursprünglichen Speicherobjekte bleibt Voraussetzung. Der einzige benannte Gebrauch von `Com::tFirmware` außerhalb seiner Deklaration und Definition ist die Ausgabe bei M115. Der Prüfer verfolgt diesen Aufruf ab `0xc84c`. Der Schleifentest bei `0x6dcc` unterscheidet nur Null und Nichtnull. Beide Texte enthalten ein einziges Nullbyte an der gleichen Endposition. Die Ausgabe schreibt den Nutzwert bei `0x2a09c` in den TX-Ring. Der Sendeinterrupt gibt ihn bei `0x29f3c` an UDR0 weiter. Die Entscheidungen über freien Platz, Zeitüberschreitung und Markierung hängen hier von anderen Werten ab.

## Wiederholung

```sh
python3 -B solo_auto_transfer.py 2995.zip 2999.zip 3000.zip
```

Der Lauf mit Python 3.11 oder neuer und aktiven Assertions umfasst 23 Gegenproben für #2999 und 26 für #3000. Sie verändern ELF, Symbole, Listing, Ausgabebefehle, Flash-Leseadressen, einen Übergang zur Periodentabelle, Berichtskennungen und Zeitwerte. Die drei zusätzlichen Gegenproben für #3000 entfernen eine EECR-Stelle, streichen den Zuschlag oder verkürzen die Befehlszeit im Heizungsbericht. Die enge Ausnahme lehnt #2994 und #2997 als Datumsfälle ab. Für identische Eingaben wie #2995 → #2997 gilt weiterhin der allgemeine Archivvergleich.
