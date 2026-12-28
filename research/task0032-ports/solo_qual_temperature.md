# Solo X44 · Adressgrenzen der Temperaturregler

Für die fest gebundenen Archive #2997 und #1433 erfasst
[der Prüfer](solo_qual_temperature.py) 37 weitere eindeutige Befehlsadressen
aus der offenen Y-Gruppe der [Rahmenprüfung](solo_qual_frame.md).
Die Zählung umfasst weder dynamische Ausführungen noch geordnete Adresspaare.

| Einstieg | Schreiben | Lesen |
|---|---:|---:|
| `0x2aff0` | 10 | 6 |
| `0x2b314` | 0 | 1 |
| `0x2b338` | 1 | 0 |
| `0x2b360` | 12 | 7 |
| Gesamt | 23 | 14 |

Der abschließende Sprung aus `0x2b338` nach `0x2b314` trägt den
Lesezugriff bei `0x2b31e` nur einmal bei. Der zusätzliche Schreibzugriff
über Z auf Abstand 64 bei `0x2b350` ist mitgeprüft und bleibt außerhalb
des Y-Zählers.

## Argumente und Objektgrenzen

Aus den beiden Symboltabellen folgen die Bereiche `0x02be…0x02fe`
(letzte 65 Bytes von `extruder`, ab Abstand 29) und `0x0358…0x0398`
(`heatedBedController`). Die vier initialisierten Bytes von `tempController`
an `0x04a4` lauten in beiden gebundenen ELF-Dateien `be 02 58 03`.
Der Prüfer schließt direkte STS auf diese Bytes im betrachteten Vordergrund
und in den geprüften Unterbrechungsroutinen aus. Für `Extruder::current`
übernimmt er die geprüften Schreiber aus der [Vorgängerprüfung](solo_qual_offset.md).
Der Ladevorgang bei `0xa9cc` ist vom Haupteinstieg aus erst nach dem
Schreiben bei `0x35e8a` erreichbar.

Der Prüfer verfolgt die Argumente aller vier Einstiege rückwärts über
Registerkopien, Aufrufe und abschließende Sprünge bis zu den konkreten
Quellen. Er prüft beide Bytes der Konstanten und des Tabellenzugriffs.
Für die sieben indizierten Ladevorgänge gelten folgende Schranken.

- `0x12750` verwendet entweder den konstanten Index 1 oder den vorzeichenlos
  auf kleiner 2 geprüften Wert `r7 − 8` modulo 256.
- `0x13a64` und `0x15b42` übernehmen den vorzeichenlos auf kleiner 2
  geprüften Selektor aus r24.
- `0x1a226`, `0x1a24e`, `0x1a2c2` und `0x1a332` verwenden den
  gegen 1 geprüften Wert aus r8.

In `manageTemperatures` startet der Zeiger im lokalen Rahmen bei
Abstand 129/130 mit `0x04a4`. Die beiden Postinkremente bewegen ihn um
zwei Bytes. Der Zähler bei Abstand 119 startet mit null und wird vor dem
Rücksprung auf eins gesetzt. Der Vergleich bei `0x2b958` schließt einen
dritten Durchlauf aus. Der Prüfer verfolgt Y-Verschiebungen und alle
direkten Schreibzugriffe über Y auf diese drei Rahmenbytes im Schleifenbereich.
Anschließend prüft er für die vier Einstiege die Übernahme des Arguments
nach Y sowie dessen Erhalt bis zu jedem gezählten Zugriff.

## Geltungsbereich und Wiedergabe

Vorausgesetzt sind die reguläre Initialisierung, der ABI-Erhalt der genutzten
Register r2 bis r17 über Aufrufe und das Ausbleiben indirekter Fremdschreibzugriffe
auf die herangezogenen Zeiger, lokalen Variablen und Sicherungen.
Die Aussage belegt weder beliebige Zeiger-Aliase noch eine Hardwarefreigabe.
Die übrigen Gruppen und der mögliche frühe Zugriff aus der Vorgängerprüfung
bleiben separat zu bewerten.

```sh
python3 -IB solo_qual_temperature.py 2997.zip 1433.zip
```

Der vollständige Lauf prüft die Archive, Objektgrößen, Initialwerte und den
Ausführungsgraphen. `verify(code, graph)` liefert der Gesamtprüfung die Menge
der 37 Befehlsadressen. Beide Läufe weisen jeweils elf Änderungen an
Grenzwerten, Zeigerwerten, Registerübernahmen und Verschiebungen zurück.
