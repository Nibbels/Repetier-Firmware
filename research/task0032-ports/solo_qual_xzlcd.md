# Solo X44 · Schreibgrenzen der LCD-Zeile

Der [Prüfer](solo_qual_xzlcd.py) bestätigt für Arduino #2997 und Native
#1433 die Spaltenwerte **0 bis 20** in den geprüften Abläufen.
Er ordnet weitere 34 Schreibstellen und acht Lesestellen über X und Z zu.
Nach den [Achsenindizes](solo_qual_xzaxis.md) und diesem Schritt bleiben
294 Schreib- und 1.620 Lesestellen offen.

| Gruppe | Schreiben | Lesen |
|---|---:|---:|
| Text, Zahlen und Menüzeile | 30 | 0 |
| Zeichen und Terminatoren der Notfallanzeige | 3 | 0 |
| Längensuche, Auffüllen und Startmeldung | 1 | 2 |
| Reglertabelle und Reglerdaten der Notfallanzeige | 0 | 6 |

## Warum der Wert 20 zulässig ist

Das ELF-Objekt `uid` beginnt bei `0x0bce`. Der Spaltenzähler liegt
bei `0x0bcf`, die 21 Bytes von `printCols` bei `0x0bf9..0x0c0d`.
Die Startsequenz löscht den Bereich. Von den 30 indirekten
Schreibstellen der gewöhnlichen Ausgabe erreichen 28 ausschließlich
die Abstände 0 bis 19. Bei `0x2f0ac` und `0x35de6` darf auch Abstand
20 vorkommen. Beide schreiben dort null.

Der Lauf erfasst alle 32 direkten Aktualisierungen des Zählers.
Jede beteiligte Routine wird mit jedem der 21 möglichen Eingangswerte
geprüft. Ein Aufruf, der selbst oder über weitere Aufrufe einen
Schreiber erreicht, darf mit jedem Wert aus dieser Menge zurückkehren.
Die Prüfung zeigt für jeden einzelnen Schreibbefehl, dass der neue
Wert in der Menge liegt. Aus dem Startwert null ergibt sich damit
die Grenze auch für geschachtelte Aufrufe. Nicht entscheidbare Zweige
werden in beide Richtungen verfolgt. In den Ausgabeschleifen bleiben
der lokale Zähler und die gespeicherte Spalte getrennt, bis der Code
die neue Spalte zurückschreibt.

## Weitere Zugriffe

Die Notfallanzeige legt Zeiger und Länge in drei lokalen Bytes ab.
Der Lauf verfolgt diese Ablage auch über abschließende Sprünge.
Der Zeichenschreiber prüft vor dem Anhängen die Grenze 20. Die
[Dezimalausgabe](solo_qual_posttext.md) erhält die Adresse von Byte
20 als exklusive Grenze. Ist der Platz erschöpft, wählt der Aufrufer
dieses Byte für den Terminator. Der gemeinsam verwendete Ziffernschreiber
selbst wird hier für seine anderen Aufrufer nicht mitgezählt.

Die zwei direkten Schreibstellen am Zeilenende setzen ebenfalls null.
Damit liest die Längensuche bei `0x3093a` höchstens 21 Bytes. Die
Auffüllschleife stoppt vor Byte 20. Bei der Startmeldung darf die
Schleife das letzte Byte noch laden, bevor sie den Zähler prüft.
Die Notfallanzeige liest den Reglerindex zweimal. Zwischen dem
Vergleich mit zwei und dem erneuten Laden erreicht der Aufruf keinen
direkten Schreiber der beiden möglichen Indexbytes.

## Wiederholung und Geltung

`python3 -IB solo_qual_xzlcd.py 2997.zip 1433.zip`

Neun Gegenproben verändern Zählergrenzen, die Schrittweite und die
Quelle des Terminators sowie die Grenzen der Notfallausgabe, der
Auffüllung, der Startmeldung und der Reglerauswahl.

Die bisherigen Bedingungen zu Start, Interrupts und Registererhalt
gelten weiter. Die Rechnung setzt voraus, dass fremde indirekte
Zugriffe weder die Spalte noch das abschließende Nullbyte, die
lokale Zeilenbeschreibung oder die benutzten Reglerdaten verfälschen.
Sie belegt die Adressgrenzen der genannten Stellen. Die abschließende
Abnahme bleibt offen. `releaseProof=False`.
