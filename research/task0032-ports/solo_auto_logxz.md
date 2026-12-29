# Solo X44 · Ereignisspeicher, Anzeige und Dezimalausgabe

[Prüfer](solo_auto_logxz.py) · [Gemeinsame Inventur](solo_auto_inventory.py)

Arduino #2995 und #3000 sowie Native #1431 und #1436 ergeben dieselben
454 Kombinationen aus Befehl, Objekt oder Stackframe und Zielbyte.
Die Zielmengen decken alle im Modell zugelassenen Varianten ab. Einzelne
Aufrufe nutzen jeweils nur einen Teil davon.

| Bereich | Schreiben | Lesen | Kombinationen |
|---|---:|---:|---:|
| Aktionssperren der Anzeige | 2 | 3 | 5 |
| Spalte der angezeigten Zeile | 0 | 1 | 20 |
| Lesen von Ereignisfeldern | 0 | 1 | 18 |
| Nutzdaten einer laufenden Transaktion | 0 | 1 | 26 |
| Dezimalziffern ausgeben | 1 | 0 | 375 |
| Ziffern in die Anzeige übernehmen | 0 | 1 | 10 |
| Summe je Bild | 3 | 7 | 454 |

## Aktionssperren und Spalten

Sechs lokale Sperrobjekte verweisen ab ihrem ersten Byte auf `uid`.
Der Prüfer verfolgt beide Zeigerbytes vom Konstruktor bis zum
Destruktor und in zwei Fällen zusätzlich bis zum Aufruf von
`markHoming`. Die Maske steht im dritten Byte. Alle fünf indirekten
Zugriffe auf die referenzierten Aktionsbits erreichen `0xbce`.

Die Spaltennummer bei `0xc2f` beginnt mit null. Sieben direkte
Schreibstellen setzen sie zurück. Die achte setzt sie auf eins oder
erhöht den Wert unterhalb von 20 um eins. Beide Wege zur Lesestelle
`0x3099e` schließen null aus. Mit dem Versatz 42 des Ladebefehls
ergeben sich die 20 Bytes von `0xbf9` bis `0xc0c`.

## Ereignisfelder und Transaktionen

Die [vorherige Prüfung](solo_auto_finalxz.md) ordnet die Nutzdaten
der gelesenen Seite ab `0x172d` dem Zustand 12 zu. Das gespeicherte
Zeigerwort bei Y+66 bleibt bis zu den 14 direkten und weitergeleiteten
Aufrufen erhalten. Der Leser `0x69d0` erreicht die Versätze 0 bis 13,
16 und 17 sowie 23 und 24. Die drei Temperaturindizes sind Konstanten.

Beim Anhängen referenziert die Transaktion vor dem Eintritt in
Phase 1 den Bereich ab `0x17a7`. Nur der Pfad über die Phasen 1 bis 6
erreicht die Aufrufer von `baseByte` in den Phasen 3, 4 und 6.
Eine Transaktion ohne Quellzeiger beginnt in Phase 9. Ein späteres
Löschen der Referenz führt zu Phase 9 oder 10. Der Ladebefehl
`0x6a6e` verwendet ausschließlich Seitenindizes von 10 bis 35 und
zieht 10 ab. Das ergibt genau die 26 Bytes bis einschließlich `0x17c0`.

## Gemeinsame Ziffernausgabe

Die sechs Aufrufstellen von `DecimalDigits::append` verwenden vier
lokale Zehn-Byte-Fenster, fünf mögliche Berichtspuffer mit je 63
Bytes und die 20 Spalten der Notfallanzeige. Der Prüfer übernimmt
die [Grenzen der Notfallanzeige](solo_qual_xzlcd.py) und die
[Zehnerpotenzen](solo_qual_posttext.py). In jedem der fünf Stackframes
wird die Berichtslänge bei Y+64 vor der ersten Verwendung auf null
gesetzt. Das Statusbyte steht bei Y+65. Die Zeichenroutine erhöht
die Länge nur unterhalb von 63. Vor jeder Ziffer vergleicht der
Schreiber den aktuellen Zeiger mit dem exklusiven Ende. Nach der
Rückgabe gilt die bereits geschriebene Länge oder bei Platzmangel die
volle Kapazität. Für beide Puffergrößen prüft das Modell alle
Anfangslängen und ein bis zehn Ziffern. In der Anzeige begrenzt
zusätzlich der zurückgegebene Zeiger das Lesen aus dem lokalen Fenster.

Die 22 Gegenproben je Bild ändern elf Befehle und eine Zehnerpotenz,
entfernen vier Objektbytes oder fügen sechs Vorgänger im Kontrollfluss
hinzu. Die manuell geprüften Registerübergaben und Zustandsübergänge
sind an die hinterlegten Befehlsfolgen gebunden. Es gelten weiterhin
die Voraussetzungen zu Initialisierung, gültigen Stackframes,
Registererhalt, Lebensdauer der Transaktion und zum Ausschluss
fremder indirekter Änderungen an lebenden Objekten. Der Nachweis
betrifft die Speicherziele und erteilt keine Druckfreigabe.
