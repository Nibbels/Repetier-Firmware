# Solo X44 · Raster, Profil und Interpolation

[Der Prüfer](solo_auto_scanxz.py) ordnet je Bild **10 Schreibstellen
und 37 Lesestellen** aus dem [Rest von 30 und 247](solo_auto_finalxz.md)
zu. Alle Mengen enthalten mögliche Zielbytes. Insbesondere erlaubt die
Zählerschranke auch Index null, obwohl ein regulärer Scan bei eins
anfängt.

| Bereich | Schreiben | Lesen |
|---|---:|---:|
| Rasteraufbau, Messpunkt und Normalisierung | 8 | 8 |
| Profil laden, Koordinaten und Selektor prüfen | 2 | 7 |
| Interpolation | 0 | 15 |
| Nachbarauswahl beim Z-Scan | 0 | 7 |

## Eine Schranke für beide Achsen

Der Rasterbereich belegt die ersten 288 Bytes des Objekts ab `0xaa3`.
Das Wort für Spalte x und Zeile y steht bei `0xaa3 + 24*x + 2*y`.
Die Höchstindizes bei `0xbc3` und `0xbc4` bleiben jeweils unter zwölf.
Der Prüfer erfasst alle sechs direkten Schreiber der beiden Bytes.
Beim Start und beim Löschen sind beide null. Vor der Übernahme aus
dem lokalen Profilkopf prüft der Lader beide Felder gegen zwölf.
Der Messpunkt kann die Grenzen nur auf seine eigenen Indizes anheben.
Der Wiederholungsdurchlauf übernimmt seinerseits höchstens die gerade
eingelesenen Grenzen. Diese beiden Aussagen bilden gemeinsam den
Induktionsschritt.

Im Scan halten die Sperre bei `0x920` und die aufgeschobene Verwerfung
den Phasenwechsel zusammen. Ein neuer Start löscht beide Retry-Bytes.
Die ersten fünf Phasen setzen noch kein Retry-Budget. Vor dem Übergang
in Phase 7 schreibt die Initialisierung beide Indizes auf eins.
Die beiden Fortschaltungen prüfen das Ergebnis der Bytearithmetik.
Ab zwölf geht es mit Grund 8 über `requestAbort` zum Rücksprung.
Eine strengere Rückzugsanforderung kann den Grund ändern und lässt
ihn ungleich null. Beim nächsten Scanaufruf liegt die Abbruchprüfung
vor dem Phasenverteiler. Das Zurücksetzen für einen Z-Scan erfordert
eine inaktive Bettscanphase. Ein neuer Bettscan beginnt wieder mit
Initialisierung. Deshalb erreicht auch ein vor der Abbruchprüfung
gespeichertes ungültiges Byte keinen weiteren Messpunkt.

Arduino und Native verteilen die Sprungstummel verschieden. Der Prüfer
vergleicht den gemeinsamen Befehlsrumpf ohne die zwei Tabellen und
prüft alle 31 Einträge über ihre realen Sprungstummel bis zum Ziel.
Die manuellen Pfadargumente gelten nur für diese geprüften Folgen.

## Weitere Verwendungen

Beim Laden prüft `0x1fc84` die Wortposition nochmals gegen
`x + y + x*y` aus den aktuellen Höchstindizes. Für alle 144 möglichen
Achsenpaare prüft der Lauf die Positionen in den beiden Kopfzeilen und
im inneren Raster. Der Divisor ist im dritten Fall immer positiv.
Die Interpolation benutzt zwei getrennte lokale Fenster von je zehn
Bytes. Der erste, letzte oder ein benachbarter Stützpunkt bleibt in
1 bis 11, auch wenn die Suchschleife gar nicht startet. Beim Z-Scan
werden alle Eingabebytes für die automatische und die vorgegebene
Auswahl zwischen erster und letzter Stütze geprüft.

## Nachprüfung und Grenzen

```sh
python3 -IB fw/research/task0032-ports/solo_auto_inventory.py --pending 2995.zip 1431.zip 3000.zip 1436.zip
```

Je Bild müssen 26 Gegenproben scheitern, darunter ein abweichender
Sprungstummel, geänderte Schranken, zusätzliche Vorgänger, fehlende
Objektbytes und ein Interruptschreiber. Vorausgesetzt bleiben die
AVR-Aufrufregeln, gültige lokale Daten, die alleinige Zuständigkeit
des Scan-Dienstes für seine Phasen und das Ausbleiben fremder indirekter
Änderungen an den verfolgten Feldern. Ein Rasterzugriff innerhalb des
Objekts belegt weder die physische Plausibilität des Werts noch eine
Druckfreigabe.
