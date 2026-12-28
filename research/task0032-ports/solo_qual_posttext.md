# Solo X44 · Die RAM-Textausgabe mit Y+

Der [Prüfer](solo_qual_posttext.py) erfasst bei #2997 und #1433 die
Lesestelle `0x6dae`. Die Schleife übernimmt den Startzeiger in Y und
liest ein Byte mit nachfolgender Erhöhung. Bei null verlässt sie die
Schleife vor dem nächsten Lesen. Der Ausgabepfad für ein Zeichen erhält
Y und ruft weder den Empfang noch die Freigabe des Kommandos auf.

| Aufruf | Herkunft | Spätestes gelesenes Byte einschließlich Null |
|---|---|---|
| `0x6ece` | Dezimalzahl | Y des Aufrufers + 11 |
| `0x546e` | ASCII-Fehlerausgabe ab `0x0729` | `0x0788` |
| `0x34cce` | Text eines unbekannten Kommandos | `0x0787` |

## Lokales Fenster

Der Aufrufer reserviert elf Bytes ab Y+1. Der Wandler bei `0x6ddc`
beginnt unter 65536 mit der vierten Zehnerpotenz, sonst mit der neunten.
Die zehn geprüften Flashwerte sind positiv. Je Position subtrahiert die
Schleife bis zum kleineren Rest und schreibt höchstens eine Ziffer.
Vor dem letzten möglichen Schreiben steht X höchstens auf Y+10.
Damit bleibt der Fehlerausstieg bei X gleich Y+11 unerreichbar.
`0x6ec8` schreibt über den zurückgegebenen Endzeiger die Null.

## Empfang und Kommando

Das 101-Byte-Objekt ab `0x0724` enthält nach fünf Verwaltungsbytes
96 Datenbytes. Vor dem Anfügen wird die Länge gegen 96 geprüft.
Bei erfolgloser Fortsetzung erzwingt die volle Länge den gesonderten
Pfad ab `0x10356`. Der erfolgreiche ASCII-Abschluss schreibt bei
`0x33cac` die Null an die alte Länge. Der ASCII-Parser kann mit
`0x530e` schon früher abschließen. Der Fehleraufruf verwendet immer
die feste Adresse des ersten Datenbytes.

Die [zwei Kommandoplätze](solo_qual_pointer.md) haben je 45 Bytes.
Der Leseindex startet im genullten Bereich und läuft bei zwei um.
Der Vordergrund übergibt den von `0xf3ec` gelieferten belegten Platz
über r16/r17 und r12/r13. Der Prüfer verfolgt die Sicherungen von
r12/r13 in den zugehörigen Unterprogrammen. Der Pfad zur Ausgabe bei
`0x34cce` verlangt gesetztes Textbit und fehlende G-, M-, T- und
F-Bits. ASCII setzt das Textbit nur zusammen mit M bei M117.

Für die verbliebenen Binärfälle bindet der Prüfer die vollständigen
Befehlsfolgen für Länge und Dekodierung. Ein erfolgreicher Empfang
verlangt Gleichheit von Länge und Anzahl der angefügten Bytes. N
verbraucht zwei Bytes, X, Y, Z, E, S und P je vier. In Version 1
beginnen die Felder bei `0x072b`, der Text hat 16 Bytes. In Version 2
beginnen sie bei `0x072e`. Die beiden Erweiterungsschleifen entfernen
je Durchgang das niedrigste gesetzte Bit und zählen jeweils vier
Bytes. Der Parser akzeptiert elf Erweiterungsbits und Textlängen
von 0 bis 79. Der Prüfer zählt alle 128 Feldkombinationen mit den
möglichen Bitanzahlen und Textlängen nach. Die Stellen `0xfd10` und
`0xfd5e` schreiben die Null an den Textanfang plus Textlänge, also
zwei Bytes vor dem Ende des empfangenen Rahmens. Den Anfang bewahrt
der Kommandoplatz in Byte 42 und 43 auf.

## Geltungsbereich

Die Rechnung setzt die [Register- und Rahmenbedingungen](solo_qual_frame.md),
intakte Objekte und die Zuordnung eines belegten Platzes zu seinem
erfolgreich erzeugten Kommando voraus. Der dazu verliehene Empfangsrahmen
muss bis zum Verbrauch geschützt bleiben. Geprüft sind die Sperre bei
gesetztem Leihmerkmal und nichtleerer Queue ab `0xf542` sowie die
Ausgabewege. Die vollständige Besitzfolge über alle Abbrüche,
Rücksetzungen und fremden indirekten Schreibzugriffe bleibt Voraussetzung.
Die Bindung exakter Befehlsblöcke sichert die hier hergeleiteten
Verzweigungen für diese beiden Programme.

```sh
python3 -IB solo_qual_posttext.py 2997.zip 1433.zip
```

Beide Läufe verwerfen jeweils 14 Negativkontrollen.
`verify(code, graph)` liefert `{0x6dae}`. `releaseProof=False`.
