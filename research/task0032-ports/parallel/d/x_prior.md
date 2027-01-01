# Wann schon vor TX kein weiteres Byte bleibt

**Bei der produktiven X-Flanke reichen mit einem früheren
vollständigen Queue-X-Aufruf und einem zweiten regulären
Timer1-Aufruf 6.680 Vordergrundtakte, um alle 16 bisherigen
Byteenden vor TX zu legen.** Unter den unten genannten
Timerbedingungen sind beide Aufrufe schon durch die ausgeführte
Vordergrundarbeit erzwungen. Der Typ des jeweiligen Aufrufs
braucht einen gesonderten Nachweis.

## Eingänge und Abgrenzung

RF2000-X44 bei 16 MHz, [Kontrolle auf 25b4c05f](x_pair.md).
Einheiten sind CPU-Takte. Zeitnull ist der Eintritt des Vordergrunds
in den Regler. Es gelten die [Drahtbedingungen](x_required.md)
einschließlich leerem Hardwareempfang am Schnitt s, der TX-Auswahl
in Timer1 vor der Rückkehr zur ersten Heiz-CLI. Alle k bereits
empfangenen Bytes sind seit Zeitnull vollständig veröffentlicht.
Nur diese k RX zählen für die Untergrenze. Jedes weitere Ende liegt
strikt später. Bis zur betrachteten Lücke gibt es keine neue Quelle
von Byteenden außerhalb des angesetzten Fensters.

[As Pilotmessung auf 72041683](https://github.com/Nibbels/Repetier-Firmware/blob/7204168310b3f5bd14f24242541a90a071e8dbdf/research/task0032-ports/parallel/a/reloc_grant.md)
nennt in aligned vier Restenden von N63 bei +39 bis +1.959 und
6.704 Takte reinen Vordergrund bis zur ersten Heiz-CLI. Diese vier
Enden sind schon 4.745 Takte früher auf der Leitung abgeschlossen.
In pause fehlt der Aufruf. Der Wert F = 6.704 unten ist eine
**zu belegende Bedingung** für die jeweils andere untersuchte
Fahrt. Eine produktive X-Flanke mit 16 Restenden folgt aus keiner
der beiden Pilotfahrten. Insbesondere liegt As Leerlaufschnitt
an einer anderen Instruktion.

## Wie viele Aufrufe vor der Heiz-CLI liegen

Timer1 läuft in CTC je CPU-Takt. Kein wartendes Flag bei Null,
TCNT1 ≤ TOP, intakte Flag- und Eigentümerfolge wie bei
[grant_prior](grant_prior.md). Keine verlorene Gleichheit, keine
fremde Neuprogrammierung und keine Zusammenfassung der ersten
beiden Treffer. Bei kurzer Periode ist die separate Quittung
nachzuweisen. Das erste Periodenmaximum sei P0 = TOP + 1.
Für die zweite Frist sei P1 der erste neu verlangte Soll-TOP + 1
nach Berücksichtigung der Z-Kadenz. Eine Anhebung auf TCNT1
plus 128 oder 160 ist gesondert zugelassen. Ein langer
Bewegungsauftrag erfüllt P1 ≤ 3.001 nicht automatisch.

Der [Prüfer](x_prior.py) rechnet die Vordergrundmasken einschließlich
EEPROM neu und vergleicht den übrigen Bericht mit dem CI-Archiv.
Die längste Sperre kostet 994, der längste laufende Befehl sechs.
Mit je einem angeschnittenen und einem fortgesetzten Befehl
ergeben sich höchstens M = 1.006 **Vordergrundtakte** vom dauernd
anstehenden Timer1 bis zu dessen Auswahl. Ein laufender niedrigerer
Dienst verbraucht in diesem Maß keine Zeit. Nur Timer1 lässt
Verschachtelung zu und sperrt sich selbst. Alle vorgesehenen
Aufrufe und Freigaben müssen fortbestehen.

Die erste Auswahl liegt bei höchstens U = P0 + 4 + M.
Für die zweite gilt das Maximum der drei folgenden Ausdrücke.
Vier Takte berücksichtigen jeweils die Zählerphase.

| Nächster Vergleich | Obergrenze in Vordergrundtakten |
|---|---:|
| Bereits im ersten Aufruf fällig | U + M |
| Beim letzten Schreiben angehobener TOP | U + 160 + 4 + M |
| Unverändert übernommener Soll-TOP, Fälligkeit nach RETI | P0 + 4 + P1 + 4 − X + M |

Im dritten Fall ist X die Mindestarbeit des ersten abgeschlossenen
Aufrufs. Die Zählung läuft seit der ersten Gleichheit weiter.
Diese Arbeit kann daher nicht gleichzeitig Vordergrund sein. Für
P0 und P1 bis 3.001 und X ≥ 680 genügen 4.011 bis zur ersten
und 6.336 bis zur zweiten Auswahl. Bei F > 6.336 müssen beide
schon vor der betrachteten Unterbrechung der Heiz-CLI zurückgekehrt
sein. Bei einem bloß regulären ersten Aufruf mit 285 wäre
die Rechnung mit 6.731 für F = 6.704 offen.

## Mindestarbeit und Draht

Die [Graphmessung](x_pair.md) liefert 901 bis zur TX-Auswahl
einschließlich der produktiven Flanke mit neuer E-Anforderung.
Jeder frühere Queue-X-Weg muss die geprüfte Flanke im selben
Aufrufkontext durchlaufen. Dann gilt X ≥ 680 einschließlich RETI.
Der reguläre Weg über die dritte Öffnung kostet mindestens 285.
Ein vollständig bedienter A kostet mindestens 121. Ein TX mit
UDR0-Schreiben kostet 74, 78 oder 84. Die letztgenannten Dienste
müssen getrennt und vollständig ab Zeitnull vor s liegen.
Der an s beginnende TX zählt nie mit.

Für n = 16 und F ≥ 6.704 gibt die Tabelle die maximale Summe
aus erster Drahtphase und Zusatzpausen an. P0 ≤ 5.693 genügt
für die ersten vier Zeilen, denn dann ist U ≤ 6.703. Für die
letzten beiden gelten die vorgenannten Fristen bis 3.001.

| Frühere Timer1 | Zusätzlich vor s | Höchstens zwei Enden später | Höchstens eines | Keines |
|---|---|---:|---:|---:|
| Regulär | ein A | 1.221 | 663 | 105 |
| Regulär | neun TX-Schreibzugriffe | 1.766 | 1.208 | 650 |
| Queue-X | – | 1.495 | 937 | 379 |
| Queue-X | ein A und zwei TX-Schreibzugriffe | 1.764 | 1.206 | 648 |
| Queue-X, regulär | – | 1.780 | 1.222 | 664 |
| Zwei Queue-X | – | 2.175 | 1.617 | 1.059 |

Für die vorletzte Zeile ergibt der engste Fall k = 15
aus 6.704 + 901 + 680 + 285 + 15 × 82 + 2 × 232 genau 10.264.
Das letzte Ende müsste nach s liegen, kann aber spätestens bei
664 + 15 × 640 = 10.264 liegen. Alle kleineren k prüft die
[Drahtrechnung](x_required.md). Bei erster Phase samt Pausen
bis 640 reichen 24 Vordergrundtakte weniger. Die [Tests](x_prior_test.py)
verwerfen einen weiteren Takt Abzug und prüfen Gleichheit am
Auswahltermin sowie fehlende TX-Schreibzugriffe.

## Wiederholung

Wie beim [Paarlauf](x_pair.md#wiederholung) mit der zusätzlichen
Werkzeugbindung aus [wrap_graph](wrap_graph.py). Die Tabellen
gelten unter den genannten Voraussetzungen für das Kontrollbild.

```sh
python3 -B -m parallel.d.x_prior 3005 "$SOURCE" "$OUT/3005.json" 3005.zip 1441.zip
python3 -B -m unittest parallel.d.x_prior_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`be27af5bfcccdf0bea4cd26039075ca28e4d3da025de654f3caa30f2bf3d89db`.

## Frühere Timer1-Aufrufe auf f37aed6b

Auf [Arduino #3006 und Native #1442](x_pair.md#abschluss-auf-f37aed6b)
wurden die Aufrufpreise neu berechnet. Die Vordergrundprüfung
des Arduino-Archivs einschließlich EEPROM ergibt 994 + 2 × 6 =
1.006 Takte. Die fünf zugehörigen Stellen liegen bei 0xc45e,
0xc470, 0xc47a, 0xc482 und 0xc484. Alle Tabellenzeilen oben
bleiben für das neue Paar unter denselben Bedingungen gültig.
TX mit Schreibzugriff kostet je nach Zweig 74, 78 oder 84 Takte.

Wenn P0 und P1 jeweils höchstens 3.001 betragen und der erste
Aufruf ein Queue-X-Weg mit mindestens 680 Takten ist, erfolgen die
beiden Timer1-Auswahlen spätestens nach 4.011 und 6.336 Takten
eigener Vordergrundarbeit. Für die zweite ist 6.336 das Maximum
aus 5.017, 5.181 und 6.336. Bei nachgewiesenem früheren Queue-X
und danach regulärem Aufruf kommen mindestens 680 + 285 Takte hinzu.
Dann reichen für 16 Enden und erste Phase samt Pausen bis 640
bereits **6.680** eigene Reglertakte bis zur Heiz-CLI. Alle Enden
liegen spätestens bei TX vor und sind wegen der geforderten leeren
Hardware bereits bedient. Für F = 6.704 erweitert sich die Grenze
auf 664. Ein neues Sendefenster braucht einen eigenen Nachweis.

Für A ist deshalb zuerst zu prüfen, ob diese Vorgeschichte vor
0x2c07a vorliegt. Eine Zeitmessung auf dem Leerlaufweg bei 0x2c49e
belegt weder den Typ der früheren Aufrufe noch den produktiven
Eintritt. Bei unbekannter Vorgeschichte gilt die schwächere
[Restzahlgrenze](x_required.md#restzahl-auf-f37aed6b).

```sh
python3 -B -m parallel.d.x_prior 3006 "$SOURCE" "$OUT/3006.json" 3006.zip 1442.zip
```

SOURCE ist f37aed6b. SHA-256 der sortierten JSON-Zeile mit LF
`3b205fdee5819c4797cd4f4ada0a25a81c867c59e0aab08aeb98f7f7f95a9373`.
