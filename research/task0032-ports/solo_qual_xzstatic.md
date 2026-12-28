# Solo X44 · X und Z an globalen Objekten

Der [Prüfer](solo_qual_xzstatic.py) ordnet in Arduino #2997 und Native
#1433 je **379 weitere Schreibstellen und 617 weitere Lesestellen** zu.
921 Befehlsadressen greifen ausschließlich auf globale Objekte zu.
Bei 75 weiteren Stellen des Drucksensors ist auch ein lokaler Puffer
als Argument möglich. Der Lauf prüft jeweils beide Fälle. Keine der
996 Stellen wurde bereits unter [lokalen Rahmen](solo_qual_xzframe.md)
gezählt. Nach beiden Schritten bleiben im [X/Z-Bestand](solo_qual_post.md)
534 Schreibstellen und 1.781 Lesestellen offen.

| Adressierung | Schreiben | Lesen |
|---|---:|---:|
| X | 44 | 117 |
| X danach erhöht | 79 | 98 |
| X vorher verringert | 5 | 0 |
| Z mit festem Abstand einschließlich null | 251 | 389 |
| Z danach erhöht | 0 | 13 |
| Gesamt | 379 | 617 |

## Prüfung der Herkunft

Der Lauf liest für jedes ELF die Symbole vom Typ `STT_OBJECT` mit
positiver Größe aus beschreibbarem, zugewiesenem SRAM. Die 192
überschneidungsfreien Objekte belegen 5.589 Bytes. In den Ergebnissen
kommen 31 dieser Objekte vor. Der Prüfer bindet die Zuordnung von
Befehlsadresse, Objektanfang und allen möglichen Zielbytes über einen
gemeinsamen Prüfwert für beide Programme.

Ausgehend von 647 Einstiegen verfolgt er geladene Konstanten,
Registerpaare, feste Adressänderungen und die Fortschaltung bei
Speicherzugriffen. Beim Zusammenlaufen von Pfaden bleiben bis zu vier
Alternativen erhalten. Ein unbekannter Wert oder ein nicht auflösbarer
Aufrufzyklus lässt die Stelle offen. Der Lauf berücksichtigt alle
Aufrufer und prüft bei jedem Zugriff, ob das effektive Byte zum
Ausgangsobjekt gehört. Als Ausgangswert ist auch die Adresse unmittelbar
hinter dem Objekt zulässig. Die [Rahmenprüfung](solo_qual_xzframe.md)
liefert die Regeln für Registererhalt und gezählte Schleifen.

Zusätzliche Grenzen stammen aus bereits geprüften Befehlsfolgen.

- Die [Befehlswarteschlange](solo_qual_pointer.md) umfasst zwei Plätze
  zu 45 Bytes. Der Lauf prüft auch die wiederholten Multiplikationen des
  Index mit 45 und die anschließende Addition von `0x1690`.
- Für die [Bewegungswarteschlange](solo_qual_offset.md) gelten 40 Plätze
  zu 65 Bytes ab `0x0c63`. Ein Zugriff auf den nächsten Platz scheitert
  selbst dann, wenn er noch innerhalb des ELF-Symbols läge. Die
  Alternative `PrintLine::direct` umfasst 65 Bytes ab `0x0816`.
- Die [Temperaturauswahl](solo_qual_temperature.md) führt auf zwei
  Tabellenplätze zu zwei Bytes, anschließend auf Regler zu 65 Bytes ab
  `0x02be` und `0x0358`. Der erste liegt im Extruder. Parallel zur
  Zweierschleife erhöht sich die Adresse für die Fehlerdaten ab
  `0x07a2` um je 16 Bytes. Die Tabelle wird aus dem ELF gelesen.
- Die [Druckmessung](solo_qual_ui.md) erhält bei `0x31aca` und
  `0x31dca` entweder `scanPressure` ab `0x0950` mit 228 Bytes oder
  Y+1 aus dem bei `0x23d42` geprüften Rahmen. Alle 45 Schreib- und 30
  Lesestellen im gemischten Fall nutzen in beiden Objekten dieselben
  Abstände innerhalb der ersten 34 Bytes.

## Wiederholung und Geltung

`python3 -IB solo_qual_xzstatic.py 2997.zip 1433.zip`

Acht Gegenproben pro Programm ändern eine Objektgrenze durch Verschieben
der Basis, einen einzelnen Aufrufer, den letzten lokalen Platz, die beiden
Warteschlangenabstände, ein Tabellenbyte im Objektverzeichnis und zwei
Schrittweiten. Die betroffenen Stellen fallen aus der Zuordnung oder
die Prüfung der zugrunde liegenden Befehlsfolge bricht ab.

Es gelten die bisherigen Bedingungen für Start, Interrupts, Stack,
Tabellen und Registererhalt. Die gesicherten Bytes, der Zeiger auf die
Historie, der aktuelle Extruder, die Reglertabelle und die belegten
Indizes müssen vor fremden indirekten Änderungen geschützt bleiben.
Die Zuordnung belegt die Adressgrenze, keine fachliche Berechtigung für
jedes Feld. Die verbleibenden indirekten Zugriffe und die abschließende
Abnahme bleiben offen. `releaseProof=False`.
