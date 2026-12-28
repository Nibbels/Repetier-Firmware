# Solo X44 · X und Z nach dem erneuten Laden von Zeigern

Der [Prüfer](solo_qual_xzspill.py) ordnet in Arduino #2997 und Native
#1433 je **144 weitere Schreibstellen und 97 weitere Lesestellen** zu.
Die 241 Befehlsadressen überschneiden sich weder mit den
[586 Rahmenstellen](solo_qual_xzframe.md) noch mit den
[996 anschließend zugeordneten Stellen](solo_qual_xzstatic.md).
Im [Bestand für X und Z](solo_qual_post.md) bleiben danach 390 Schreib-
und 1.684 Lesestellen offen.

| Herkunft der Adresse | Schreiben | Lesen |
|---|---:|---:|
| Ausgabepuffer mit 22 oder 16 Bytes beim Aufrufer | 38 | 0 |
| Serielle Daten im lokalen oder globalen Puffer | 7 | 9 |
| Messwertring | 12 | 1 |
| Felder für die Achsen | 16 | 24 |
| XY- und Z-Bewegung | 8 | 4 |
| Einlesen der Achsparameter | 20 | 0 |
| Bewegungswarteschlange | 17 | 29 |
| Lokale Puffer der Bewegungsplanung | 26 | 30 |
| Gesamt | 144 | 97 |

## Zeiger und lokale Ablagen

Ein Beispiel ist der Aufruf bei `0x1cafc`. Er übergibt Y+1 im
40-Byte-Rahmen. Die aufgerufene Routine speichert beide Adressbytes
bei Y+41 und Y+42 im eigenen Rahmen. Drei Ladefolgen rekonstruieren
daraus Z und schreiben an den Abständen 0 bis 21 zum übergebenen Puffer.
Der Rückwärtslauf berücksichtigt alle Wege bis zur jeweiligen
Speicherung. Eine andere Speicherung an dieselben Plätze bei
`0x1b0c4` und `0x1b0c6` erreicht diese Ladefolgen nicht.

Der Prüfer verfolgt vorübergehende Verschiebungen von Y auch in
Schleifen. Er prüft die erreichbaren Schreibstellen mit festem Abstand
zu Y, den Erhalt der Register über Aufrufe und die Größe der lokalen
Fenster. Bei `0x37ed2` muss der 16-Byte-Puffer für alle drei Übergaben
an Y+1, Y+17 und Y+33 des Aufrufers passen. Beim seriellen Puffer
gelten dieselben Abstände sowohl für das globale Objekt ab `0x0724`
als auch für 101 lokale Bytes beim anderen Aufrufer.

## Indizes und Objektgrenzen

- Der [Messwertring](solo_qual_startup.md) hat neun Plätze zu zwölf
  Bytes ab `0x03a4`. Der Schreibindex und der zurückgesetzte Leseindex
  bleiben jeweils im Bereich 0 bis 8. Alle zwölf Schritte der
  Kopierschleife zählen zusammen als eine Lesestelle.
- Bei `0x272e4` beginnen vier Durchläufe. Sieben Zeiger rücken pro
  Durchlauf um vier Bytes vor. Die Zugriffe auf das zwölf Byte große
  Feld ab `0x06c0` überspringen den vierten Durchlauf. Beim Einlesen
  der Achsparameter ab `0x350a8`, `0x35122` und `0x351ae` folgt die
  Zahl von drei Durchläufen aus Start, Schrittweite und Endvergleich.
- Für die [Bewegungsplanung](solo_qual_motion.md) prüft der Lauf die
  gespeicherten Zeiger und den Index für jede beteiligte Aufrufstelle.
  Der Schreibindex der Warteschlange bleibt unter 40. Auch nach dem
  Dekrement mit Rücksprung von null auf 39 liegt jeder Zugriff innerhalb
  eines Platzes zu 65 Bytes. Die vier Fortschaltungen bei `0x2294a` bis
  `0x22950` wiederholen sich höchstens viermal. Sie betreffen die
  Abstände 4 bis 19 im Platz.

## Wiederholung und Geltung

`python3 -IB solo_qual_xzspill.py 2997.zip 1433.zip`

Elf Gegenproben pro Programm verändern vier lokale Abstände, entfernen
das letzte Ringbyte aus der Objektzuordnung und verändern eine
Zeigerablage, einen Aufrufer, zwei Schleifengrenzen, einen Faktor und
die Herkunft eines höherwertigen Adressbytes. Ohne das Ringbyte müssen
sowohl `0x954a` als auch `0x1eed8` ihre Zuordnung verlieren.

Die bisherigen Bedingungen für Start, Interrupts, Registererhalt,
Stack und Tabellen gelten weiter. Insbesondere dürfen andere indirekte
Zugriffe die abgelegten Zeiger, Indizes und Sicherungen nicht
verändern. Bei lokalen Puffern belegt der Lauf die Zugehörigkeit zu
reservierten Rahmenbytes. Die fachliche Verwendung der einzelnen
Datenfelder, die offenen Zugriffe und die abschließende Abnahme sind
davon unabhängig. `releaseProof=False`.
