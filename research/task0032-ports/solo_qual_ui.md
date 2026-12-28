# Solo X44 · Y-Zugriffe bei Druckabschluss, Wartezustand, Menü und Druckmessung

Der [Prüfer](solo_qual_ui.py) ordnet auf beiden Bauwegen **neun Schreibstellen und 21 Lesestellen** zusätzlich zu den [bisher geprüften Adressen](solo_qual_offset.md) zu. Er vergleicht die Befehlsadressen und die Maschinenwörter der Originalarchive Arduino #2997 und Native #1433. Mit Python ab 3.11 und aktiven Assertions aus diesem Verzeichnis ausführen.

```sh
python3 -IB solo_qual_ui.py 2997.zip 1433.zip
```

| Ziel | Schreiben | Lesen | Erreichter Bereich |
|---|---:|---:|---|
| Druckabschluss | 2 | 4 | Druckauftrag ab 0x0a9d, sechs Byte |
| Wartezustand | 5 | 1 | Inaktivitätszähler ab 0x0298, neun Byte |
| Menüpfad | 0 | 4 | Menüzeiger in uid ab Byte 9 |
| Menüposition | 2 | 3 | Positionen in uid ab Byte 3 |
| Bericht der Druckmessung | 0 | 9 | 34 Byte ab 0x0950 oder im lokalen Rahmen |

## Zeiger im Aufruferrahmen

Drei Übergänge zu 0x27b06 laden die Adresse des Druckauftrags unmittelbar. Der vierte verwendet nach der Rückgabe der gesicherten Register einen Sprung bei 0x27b80. Das Zeigerpaar kommt aus den beiden ersten Bytes einer lokalen Struktur des Aufrufers von 0x27b40. Alle Wege von der Ablage bei 0x27d98 bis zur Übergabe bei 0x27db0 erhalten diese Bytes bei Zugriffen mit festem Abstand zu Y.

Die vier Aufrufer von 0x8fb4 hinterlegen 0x0298 an Y+1 oder Y+32. Der Prüfer schließt auf den Zwischenwegen einschließlich der Schleifen weitere direkte Ablagen auf diesem Paar und Änderungen an Y aus. Er verfolgt die Übergabe an Z und beide Leseoperationen bei 0x8fba und 0x8fbc.

## Menügrenze

Die Ebene bei 0x0bd0 startet im gelöschten BSS. Die direkten Schreiber im Vordergrund setzen sie auf null, ziehen nur bei positiver Ebene eins ab oder erhöhen sie nach dem Vergleich mit fünf. Zwischen diesem Vergleich und der erneuten Abfrage vor der Erhöhung kann ein Hilfsaufruf die Ebene auf null setzen. Die geprüften Interrupts enthalten keinen direkten Schreiber.

Der Schleifenkopf bei 0x303ec verwendet die Ebene des Kindes in r15 und Y gleich 0x0bce plus dem Doppelten dieser Ebene. Nur bei mindestens zwei erreicht der Pfad die vier Leseoperationen an den Eltern- und Kindzeigern. Bei der Wiederholung sinken r15 um eins und Y um zwei. Die zweite Gruppe liest die aktuelle Ebene neu und greift mit einfachem Index auf eine der sechs Menüpositionen zu.

## Druckmessung

Der Aufruf bei 0x1a0da übergibt die statische Adresse 0x0950. Der Aufruf bei 0x23aa4 verwendet Y+1 des Aufrufers. Dort sind 41 lokale Bytes reserviert. Auf den Zwischenwegen bleibt die Adresse in r10 und r11. Für 574 erreichbare Unterprogramme verfolgt der Prüfer beide Register und ihre gesicherten Bytes bis zur Rückkehr. Diese Prüfung setzt wie die [Rahmenprüfung](solo_qual_frame.md) unveränderte Registerablagen und intakte Objekte voraus.

Acht Gegenproben verändern je einen Befehl für die Zeigerübergabe, Menügrenze, Schleifenverschiebung, Registerrückgabe oder den Abstand zu Y. Alle werden nach der Eingangsprüfung abgewiesen. Es gelten weiterhin die Bedingungen an die Interrupts und den Speicherbesitz. Fremde indirekte Änderungen an den Zeigerpaaren und der Menüebene sind ausgeschlossen. Die beiden indexierten Schreibzugriffe auf das Arbeitsraster bei 0x1bc14 und 0x1bc16 bleiben offen. `releaseProof=False`.
