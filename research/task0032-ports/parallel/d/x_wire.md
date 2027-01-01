# Wie viele Byteenden bleiben beim ersten E-Auftrag?

**Bei 16 offenen Byteenden am Reglereintritt bleiben nach der
TX-Auswahl im produktiven X-Schritt höchstens zwei.** Dafür reicht
die erste Drahtphase bis 640 samt höchstens 169 weiteren Pausentakten.
Bei der früheren Drahtlage x = 170 ohne Pause bleibt höchstens eines.
Ein vorheriger weiterer Timer1 mit X-Flanke schließt dann auch dieses
aus. Die Rechnung betrifft den unten angegebenen Schnitt. Sie lässt
den Zeitpunkt des nächsten COMPB nach diesem Schnitt frei.

## Dieselbe Vorgeschichte

Diagnosebilder [#3002 und #1438](current.py), aktiver innerer
[X-Schritt](arm_current.md). Zeitnull ist der Eintritt in den Regler,
s die TX-Auswahl vor 0xe802 im Timer1, der die Heiz-CLI 0xe438
unterbricht. Es gelten die [Drahtbedingungen](grant_min.md) einschließlich
mindestens 6.698 reiner Vordergrundtakte bis zur CLI, eines intakten
B-Rasters und der gesunden Aufnahme aller k vollständig bedienten
Bytes bis s. Jedes wurde für 82 CPU-Takte einschließlich RETI bedient.
Alle seit null strikt vor s fälligen B sind beendet. RX ist bei s leer.
Der nächste Abschluss liegt strikt danach. Keine Anrechnung älterer
Dienste oder vorausgesetzter TX-Kosten.

C liefert für dieselbe Fahrt die Anzahl n ab Null noch ausstehender
Byteenden, das erste Ende x und die Zusatzpausen g neben den
640 Takten je Folgebyte. Die Obergrenze g gilt bis einschließlich des
jeweils nächsten Endes. Weitere Hostfreigaben sind bis zum betrachteten
Ende ausgeschlossen oder in n einzurechnen. Bei ganz ausgebliebenem
Nachschub entfällt diese Rechnung. Die 16 Enden und die Reglerzeit
sind **gemeinsame Voraussetzungen**, keine neue Messung einer solchen
Fahrt. Der vorbereitete Verlust auf dem [Leerlaufweg](early_current.md)
liegt an einer anderen Stelle.

## Mindestarbeit vor TX

Der [Graphprüfer](x_work.py) benutzt dieselben Vektoren und dieselbe
Adressprüfung wie [arm_current](arm_current.py). Er minimiert mit
Eintritt, an der letzten TCNT0-Probe im passenden Aufrufstapel und
bis zur offenen CLI vor TX. Für die X-Spalte muss derselbe Weg zudem
die Flanke 0x2d5f8 mit Rückkehr 0xe8d0 enthalten, vor oder nach der
Probe. Bei unklarer Reihenfolge zählt das kleinere Ergebnis. Eine
Verzweigung zum Folgebefehl darf stets den günstigeren Preis haben.

| Letzte Aktivierung | Über Probe | Über Probe und X |
|---|---:|---:|
| Grundbuchung | 794 | 932 |
| ECMP-Zusatz | 870 | 1.008 |
| Vorhalt | 763 | 901 |

Ein vollständig früherer Timer1 über dieselbe X-Flanke verbraucht
mindestens 680, ein A mindestens 121, jeweils mit RETI. Ein A darf
nur zusätzlich zählen, wenn er tatsächlich nach Null und vor s
abgeschlossen wurde. Beim ersten Start mit Rest null folgt das unter
den Bedingungen der [E-Freigabe](arm_current.md) aus der nächsten
Flagfrist von 193 und dem Vorrang vor TX.

## Ausschluss

Bei k bedienten Byteenden und mindestens m Enden nach s gilt k ≤ n − m.
Mit F reinen Vordergrundtakten, P für den aktuellen Weg, r früheren
vollständigen X-Aufrufen und a aus 0 oder 1 gilt

`W = F + P + 680r + 121a + 82k`.

Der [Fixpunkt](grant_grid.py) ab W berechnet die Mindestarbeit
einschließlich der B-Dienste für je mindestens 232 Takte. Sei L(k)
die so erhaltene Untergrenze für s mit der zusätzlichen
[Kontrolle vor RX k](grant_min.md#schärfere-grenze-mit-dem-gesamten-compb-raster).
Das nächste Ende liegt spätestens bei x + g + 640k. Für
`x + g ≤ min(L(k) − 640k)` ist damit ein weiteres Ende strikt
nach s unmöglich, solange k ≤ n − m. Gleichheit ist eingeschlossen.

| Weg für n = 16 | x + g bis für Ausschluss von 3 | von 2 | von 1 |
|---|---:|---:|---:|
| Nur Probe | 671 | 113 | offen |
| Probe und X | 809 | 251 | offen |
| Probe, X und ein A | 930 | 372 | offen |
| Probe, X und ein früherer X-Aufruf | 1.489 | 931 | 373 |
| Probe, X und zwei frühere X-Aufrufe | 2.169 | 1.611 | 1.053 |

Für die zweite Zeile ist k = 13 am engsten. Aus
6.698 + 901 + 13 × 82 + 2 × 232 = 9.129 folgen 809.
Bei x + g = 640 genügen bereits **6.529** Vordergrundtakte.
Bei 6.528 bleibt ein Takt ungedeckt. Für 17 Enden ersetzt die
Spalte für zwei die bisherige Spalte für drei. Damit ist die
Anzahl entscheidend. Auch innerhalb der Tabelle folgt weder eine
universelle Lesealtersgrenze noch eine Aussage zu späteren Freigaben.

## Wiederholung

Ab research/task0032-ports mit den [Eingaben](arm_current.md#wiederholung).
Die [Tests](x_wire_test.py) prüfen alle Restzahlen bis 24 Enden und
zählen die Rasterzellen unabhängig vom Fixpunkt. SHA-256 der ersten
JSON-Zeile mit LF
`f38c343cdab660b7b6aca78939aa879f790c18b55fc60757fea9c3561fd4bb8d`.

```sh
python3 -B -m parallel.d.x_work "$SOURCE" 3002.zip 1438.zip
python3 -B -m parallel.d.x_wire
python3 -B -m unittest parallel.d.x_wire_test
```
