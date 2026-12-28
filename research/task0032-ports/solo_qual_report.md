# Solo X44 · Y-Zugriffe in Meldungen und Heizanforderungen

**Weitere acht Schreibstellen und elf Lesestellen sind in beiden Programmen eingegrenzt.** Ausgehend von der [Prüfung der Aufruferrahmen](solo_qual_offset.md) bleiben für sich betrachtet 44 Schreibstellen und 68 Lesestellen mit konstantem Abstand zu Y im laufenden Betrieb offen. Die 17 zusätzlichen Lesestellen der Startphase bleiben separat zu prüfen.

| Gruppe | Schreiben | Lesen | Erreichbare Bytes |
|---|---:|---:|---|
| ReportLine und emergencyReply | 3 | 3 | Position 64 und 65 ab Stackpointer |
| PanelLine | 1 | 4 | Position 1 bis 3 ab Stackpointer |
| EventLog, deciC | 4 | 0 | Position 1 und 2 ab Stackpointer |
| noteHeatRequest | 0 | 4 | 0x02c8 bis 0x02cb oder 0x0362 bis 0x0365 |

## Übergabe der Adressen

Der [Prüfer](solo_qual_report.py) verfolgt jeden festen Zugriff im Vordergrundgraphen rückwärts. Er nimmt alle Vorgänger einschließlich der Aufrufer und der Sprünge nach dem Wiederherstellen der Register mit. Er verrechnet Verschiebungen des Zeigers und übernimmt die geprüfte [Wiederherstellung von Y](solo_qual_frame.md). Für übergebene Werte in r14 bis r17 prüft er die betroffenen Hilfsaufrufe gesondert.

Die sieben Aufruferrahmen der Berichtsausgabe reservieren 65, 71, 78 oder 139 Byte. Die Zugriffe ab 0x6e7a liegen bei Abstand 63 oder 64 zum übergebenen Anfang. Dasselbe gilt für 0x6828 und 0x33958. Die Textfunktion übernimmt bei 0x683e einen Flashzeiger. Das Lesen bei 0x6852 erfolgt mit LPM über Z und zählt hier nicht mit.

Für die Panelanzeige reserviert RCALL bei 0x2e34c drei Byte. Die beiden Wege über Temperatur und Kanal führen zu derselben Ablage bei 0x280e4. Die Ausgabe des Ereignisspeichers reicht den Zeiger auf die beiden ersten lokalen Bytes über r20 und r21 bis zum Umrechner bei 0x34ce8 weiter.

## Heizanforderungen

Zwei der vier Aufrufer übergeben direkt 0x0362. Die übrigen verwenden den einzigen Extruder. Vor der vollständigen Zuweisung seines Zeigers bei 0x35e8a ist keine der beiden dynamischen Lesestellen für diesen Zeiger ab main erreichbar. Das erste Extruderbyte im initialisierten Datensegment ist null. Der Prüfer kontrolliert die Kopierschleife ab 0x50ce, direkte Schreibstellen sowie die Erhaltung von r16 und r17 über die beiden Zwischenaufrufe mit 1.946 erreichbaren Befehlsadressen. Der Versatz von 39 zum Extruder entspricht dem Versatz von zehn zum Temperaturregler.

Weiterhin gelten intakte Objekte und Zeiger, unveränderte Extruderkennung nach der Initialisierung, geschützte Registerablagen und die [IRQ-Bedingungen](solo_irq_objects.md). Die Prüfung erfasst die genannten Zugriffe über Y. Schreibzugriffe durch andere Zeiger, Feldinhalte und Zeitgrenzen sind getrennt zu prüfen. `releaseProof=False`.

## Gegenproben

Beide vollständigen Archive Arduino #2997 und Native #1433 werden wie im Vorgänger gebunden. Je neun Änderungen nach der Bindung prüfen unter anderem eine verkürzte Reservierung, einen Zugriff hinter dem Objekt, falsche Argumentregister, eine verschobene Heizbettadresse und ein fehlendes Wiederherstellen von r17. Alle werden abgewiesen. Mit aktiven Assertions aus diesem Verzeichnis ausführen.

```sh
python3 -IB solo_qual_report.py 2997.zip 1433.zip
```
