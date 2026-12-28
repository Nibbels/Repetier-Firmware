# Solo X44 · Achsenindizes in Z-Adressen

Der [Prüfer](solo_qual_xzaxis.py) belegt in Arduino #2997 und Native
#1433 je **62 weitere Schreibstellen und 56 weitere Lesestellen**.
Alle 118 Stellen verwenden Z mit einem festen Abstand einschließlich
null. Sie überschneiden sich mit keiner Stelle der vorherigen Läufe für
[Rahmen](solo_qual_xzframe.md), [globale Objekte](solo_qual_xzstatic.md)
und [gespeicherte Zeiger](solo_qual_xzspill.md). Danach bleiben im
[X/Z-Bestand](solo_qual_post.md) 328 Schreib- und 1.628 Lesestellen offen.

| Gruppe | Schreiben | Lesen |
|---|---:|---:|
| Auswahl und Ablage der Achse | 4 | 20 |
| Verarbeitung der gespeicherten Achse | 13 | 12 |
| Achsparameter für Geschwindigkeit und Beschleunigung | 12 | 16 |
| Zwei Routinen mit lokalen Bewegungszielen und gemeinsamer Lesehilfe | 25 | 8 |
| Initialisierung von drei Messkanälen | 8 | 0 |

## Gespeicherte Achse

Das Byte `jogLedger` bei `0x020e` enthält im initialisierten ELF
`0xff`. Der Lauf findet im Vordergrund und in den Interruptpfaden
zusammen vier direkte Speicherbefehle für diese Adresse. Zwei setzen
den Wert auf `0xff` zurück. Bei den übrigen stammt r17 auf allen Wegen
aus den drei Zuweisungen bei `0x1686a`, `0x1691a` und `0x1627c`.
Sie laden 0, 1 oder 2. Der Weg über `0x166c4` setzt zusätzlich Bit 2.

Bei `0x222a4` wird das Byte geladen. Auf dem Weg zur Adressberechnung
müssen die Vergleiche `0xff` und Werte mit gesetztem Bit 2 ausschließen.
Der verbleibende Index liegt zwischen 0 und 2. Der Lauf prüft sowohl
die direkte Verwendung als auch die Multiplikation mit vier oder acht.
Für die abgespeicherten Zwischenwerte verfolgt er zusätzlich die
erreichbaren Schreibzugriffe auf die betreffenden Y-Ablagen.

## Weitere Grenzen

- Für die Parameter bilden die Kennungen `0x408..0x40d` und
  `0x411..0x416` jeweils zwei Dreiergruppen. Nach Abzug des
  Gruppenanfangs und Multiplikation mit vier sind die Abstände 0, 4
  oder 8 möglich. Bei mehreren erreichbaren Zielfeldern prüft der Lauf
  jede Alternative im jeweiligen ELF.
- Drei Aufrufe von `0x20c4a` und vier Aufrufe von `0x36f58` übergeben
  Y+1 sowie einen Index aus 0 bis 2 oder 0 bis 3. Jeder Aufrufer
  reserviert dort mindestens 48 Bytes. Für das letzte Flag ergibt sich
  bei Index 3 der Abstand 44 + 3 = 47. Die gemeinsame Lesehilfe
  `0x20af8` erhält außerdem das globale Objekt `moveTarget`.
- Die Schleife ab `0x35ede` löscht vier Felder für drei Messkanäle.
  Der 16-Bit-Zähler beginnt bei null und beendet die Schleife bei drei.

## Wiederholung und Geltung

`python3 -IB solo_qual_xzaxis.py 2997.zip 1433.zip`

Acht Gegenproben pro Programm ändern einen Aufrufindex, eine
Schrittweite, eine Indexquelle, das gesetzte oder getestete
Markierungsbit, die Zahl der Kennungen, die Zahl der Messkanäle
und den letzten Flagabstand. Bei Abstand 45 würde der vierte Zugriff
das geprüfte Fenster verlassen.

Es gelten die bisherigen Bedingungen für den Programmstart, die
Registererhaltung, die gesicherten Bytes und den unveränderten Inhalt
der verwendeten Ablagen und Indizes gegenüber fremden indirekten
Schreibzugriffen. Der Nachweis betrifft die Adressgrenzen. Die
abschließende Abnahme bleibt offen. `releaseProof=False`.
