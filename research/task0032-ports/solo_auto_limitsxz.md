# Solo X44 · Temperaturregler und Berichtzeilen

[Der Prüfer](solo_auto_limitsxz.py) ordnet für Arduino #2997 und
Native #1433 jeweils **eine Schreibstelle und 13 Lesestellen** zu.
Bei direkter Ausführung nach [solo_auto_motionxz](solo_auto_motionxz.md)
sinkt der Rest von 30 auf 29 Schreibstellen und von 186 auf 173
Lesestellen. Die Zahlen beziehen sich ausschließlich auf diese
Reihenfolge der Einzelprüfer.

| Gruppe | Schreiben | Lesen |
|---|---:|---:|
| Zeichen in der Berichtzeile | 1 | 0 |
| Messwertkennungen in `optionalDecimal` | 0 | 2 |
| Abschaltgrenze und maximaler Sollwert | 0 | 6 |
| Rücksetzen des Sollwerts | 0 | 2 |
| Ausgabe und Prüfung der Heizleistung | 0 | 3 |
| Gesamt | 1 | 13 |

## Zeichen und Messwertkennungen

`ReportLine::character` hat 21 eingehende Aufruf- und Sprungstellen.
Die Rückwärtsverfolgung des Zeigerarguments durch insgesamt elf
Funktionen führt zu sieben lokalen Zeilen. Alle liegen ab Y+1 im
jeweils aktiven Rahmen. Der Prüfer bestimmt die Verschiebung von Y
für jeden Aufruf und kontrolliert die reservierte Größe von 65 bis
139 Bytes. Ein direkter Sprung darf nur einen bereits entgegengenommenen
Zeiger weiterreichen.

Bei `0x67f4` lädt die Zeichenroutine die bisherige Länge aus Y+64
des Aufrufers. Ab Länge 63 setzt sie das Statusbyte auf Y+65 zurück
und kehrt sofort zurück. Andernfalls erhöht sie die Länge, behält den
ursprünglichen Index und schreibt bei `0x680c` genau eines der 63
Datenbytes Y+1 bis Y+63. Diese lokale Schranke gilt für jeden möglichen
Eingangswert des Längenbytes.

Drei Aufrufer von `optionalDecimal` verwenden den 33-Byte-Bereich bei
Y+66 im Temperaturdienst. Ein weiterer Aufrufer reicht einen der beiden
Datensätze bei `0x89e` oder `0x8c1` weiter. Die Verzweigung über
die elf Einträge der AVR-Sprungtabelle wird samt Zieladressen geprüft.
Arduino und Native platzieren die elf Zwischensprünge an verschiedenen
Adressen. Der Prüfer liest jedes Tabellenwort aus dem jeweiligen Bild
und verlangt für den zugehörigen Sprung dasselbe endgültige Ziel.
Die Lesezugriffe verwenden die Positionen 31 und 32 des Datensatzes.

## Regler und Kanäle

Die [bisherige Temperaturprüfung](solo_auto_thermal.md) liefert die
beiden Kanalnummern, den aktuellen Extruder, die Reglertabelle und den
Schleifenzeiger. Die neue Prüfung verfolgt alle acht Aufrufe von
`effectiveCutoffC` und zwölf Aufrufe von `maximumTargetC` bis zu
diesen Ursprüngen oder festen Regleradressen. Der Einstellungsdialog
erzeugt vor dem Tabellenzugriff eine 16-Bit-Zahl mit dem Wert 0 oder 1.
Die vier Aufrufe von `checkAbsoluteCutoff` übergeben den Regler im
zweiten Argument.

Die Kanalnummer liegt bei `0x2be` oder `0x358`. Die beiden folgenden
Leser in `maximumTargetC` betreffen ausschließlich den ersten Regler,
weil Kanal 1 vorher abzweigt. Beim Rücksetzen des Sollwerts begrenzt
ein vorzeichenloser Vergleich vor der Verdopplung den Tabellenindex
auf 0 und 1. Für die angeforderte Heizleistung bleiben die Bytes
`0x7ec` und `0x7ed` möglich. Die Ausgabefunktion liest sie getrennt.

## Reproduktion

```sh
python3 -IB fw/research/task0032-ports/solo_auto_limitsxz.py 2997.zip 1433.zip
```

Je Bild müssen 25 Gegenproben scheitern. Sie ändern 13 Befehle und
ein Tabellenwort,
entfernen vier Objektbytes, verfälschen drei Startwerte und fügen vier
Vorgänger hinzu. Beide Originalarchive müssen dieselben Zielmengen
und Restadressen liefern. Der Nachweis setzt die bisherigen
Aufrufregeln, gültige lokale Rahmen und den Ausschluss fremder
indirekter Änderungen voraus. Er betrifft die Speicheradressen.
Eine Bewertung der thermischen Grenzwerte oder eine Druckfreigabe
ist damit nicht verbunden.
