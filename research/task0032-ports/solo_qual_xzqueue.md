# Solo X44 · Aktueller und vorheriger Eintrag der Bewegungswarteschlange

Der [Prüfer](solo_qual_xzqueue.py) ordnet auf Arduino #2997 und Native
#1433 weitere **23 Schreibstellen und 89 Lesestellen** über X oder Z
den 40 Einträgen zu. Nach der [LCD-Ausgabe](solo_qual_xzlcd.md)
und diesem Schritt bleiben 271 Schreibstellen und 1.531 Lesestellen
offen.

## Adressgrenze

Die [Objektprüfung](solo_qual_xzstatic.md) liefert den Schreibindex
bei `0x168e` und die vorgerückte Kopie in r2:r3 jeweils im Bereich
0 bis 39. Der neue Lauf verfolgt die Registerherkunft bei weiteren
Multiplikationen mit 65. Jeder Datenzugriff muss innerhalb der 65
Bytes ab `0x0c63 + 65 × Index` bleiben. Die letzten fünf Bytes
des 2.605 Byte großen ELF-Objekts stehen hierfür nicht zur Verfügung.

Die Hilfsroutine bei `0x20db2` setzt ein Nullbyte auf 39 und vermindert
alle übrigen Werte um eins. In der ersten Routine liegt die lokale
Kopie bei Y+73 im 111-Byte-Rahmen. In der zweiten liegen die beiden
aufeinanderfolgenden Kopien bei Y+2 und Y+1 im 56-Byte-Rahmen.
Jeder Rücksprung zur Schleife bei `0x38670` führt durch dieselbe
Verminderung von Y+1. Die Kontrolle verfolgt die Verschiebung von Y,
prüft die direkten Schreiber und prüft vor jeder weiteren Adressbildung
den Faktor und die verwendeten Indexregister. Drei Adressen beginnen
bei Byte 24 eines Eintrags.

## Wiederholung und Geltung

`python3 -IB solo_qual_xzqueue.py 2997.zip 1433.zip`

Sechs Gegenproben verändern den Faktor, den Rücksprungwert für Index
null, drei lokale Adressen und den Abstand 24. Eine siebte verschiebt
den Schreibzugriff bei `0x22eca` von Byte 64 auf Byte 65. Der Zugriff
fällt trotz der verbleibenden Bytes im ELF-Objekt aus der Zuordnung.

Die bisherigen Bedingungen zu Start, Interrupts und Registererhalt
gelten weiter. Fremde indirekte Schreibzugriffe dürfen den Schreibindex
und seine lokalen Kopien nicht verfälschen. Die Prüfung betrifft die
Adressgrenzen. Ob der jeweilige Eintrag gültige Bewegungsdaten
enthält, bleibt davon unabhängig. Die abschließende Abnahme bleibt
offen. `releaseProof=False`.
