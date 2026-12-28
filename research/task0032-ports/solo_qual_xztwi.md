# Solo X44 · TWI-Transferstruktur über X und Z

Der [Prüfer](solo_qual_xztwi.py) ordnet auf Arduino #2997 und Native
#1433 weitere **22 Schreibstellen und 16 Lesestellen** zu. Nach der
[Bewegungswarteschlange](solo_qual_xzqueue.md) und diesem Schritt
verbleiben 249 Schreibstellen und 1.515 Lesestellen.

## Herkunft der elf Bytes

Die Aufrufer von Abbruch, Verarbeitung und Start übergeben entweder
den Beginn von `strainGauge` bei `0x0399`, den Abstand zwei in `media`
bei `0x16ef` oder eine lokale Struktur. Bei den globalen Zielen liegen
alle elf Bytes im jeweiligen ELF-Objekt. Die lokalen Strukturen
beginnen bei Y+67 im 77-Byte-Rahmen oder Y+1 im 13- bzw. 11-Byte-Rahmen.
Die Prüfung verwendet die [EEPROM-Fenster](solo_qual_storage.md) und
verfolgt die lokale Zeigerablage bei Y+10/11 im Aufrufer von Start.
In der synchronen Wartefunktion bleibt der übergebene Zeiger in Y.

## Lebensdauer

Die Startsequenz löscht den aktiven Zeiger bei `0x0789`. Nur Start
setzt ihn auf eine Adresse. Bei erfolgreicher Veröffentlichung liefert
Start eins. Die drei lokalen Startaufrufe erreichen dann unmittelbar
die synchrone Wartefunktion bei `0xad32` mit derselben Adresse. Deren
Ausgänge führen über den Vergleich auf eine abweichende aktive Adresse
oder über den Abbruch, der eine noch aktive eigene Adresse löscht.

Der darin erreichbare Hintergrunddienst kann nur die drei globalen
Starts für `strainGauge` auslösen. Er erreicht weder den allgemeinen
Warteaufruf bei `0x2a7b0` noch einen weiteren lokalen Start. Damit
bleibt beim Verlassen des lokalen Rahmens keine Referenz darauf in
`active_` zurück. Die allgemeine Wartefunktion lädt den aktiven
Zeiger, verwirft null und prüft vor der Weitergabe erneut die Gleichheit.

Der Prüfer verfolgt Z ab der Übergabe aus r24:r25 bis zu jedem
Zugriff auf die Struktur. Der spätere Statusabruf bei `0xaea4`
liest über X das letzte Byte. Die drei Zugriffe auf die eigentlichen
Nutzdaten bei `0x2a6c6`, `0x2a724` und `0x2a754` bleiben separat offen.

## Wiederholung und Geltung

`python3 -IB solo_qual_xztwi.py 2997.zip 1433.zip`

Sieben Gegenproben verändern beide globalen Ziele, ein lokales
Fenster, einen Erfolgszweig, eine Zeigerablage, einen Abbruchpfad
und den letzten Zugriff von Byte zehn auf Byte elf.

Die bestehenden Start-, Rahmen- und Interruptbedingungen gelten
weiter. Die Rechnung setzt voraus, dass andere indirekte Zugriffe die
aktive Adresse und die gesicherten Zeiger nicht verfälschen. Sie prüft
die Adressgrenzen, ohne das Zeitverhalten der Übertragung zu bewerten.
Die abschließende Abnahme bleibt offen. `releaseProof=False`.
