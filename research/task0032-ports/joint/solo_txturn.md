# X44 · Wann die letzte Ausgabe bis zum Leerstand abgearbeitet ist

**Neun belegte Bewegungsplätze beim letzten Speichern von `tx_.head`
genügen auf der [V1-Kontur](solo_host_check.md).** Sobald diese neun
Plätze regulär abgearbeitet sind, ist UDRIE0 aus. Ohne verbliebene
Aufwärmplätze genügen sechs. Die Aussage gilt damit spätestens beim
nächsten Leerstand, auch wenn zwischenzeitlich weitere Bewegungen
hinzukommen. Sie setzt voraus, dass bis zum betrachteten Heizaufruf
keine neue Ausgabe oder fremde TX-Freigabe erfolgt.

## Ein vollständiger X-Zug genügt

Nach der [Zeitrechnung](wait_xdrain.md) braucht selbst der volle
Sendering höchstens 63 X-Fenster für Softwarebytes, eines für ein
anfangs belegtes UDR und eines zum Abschalten beim leeren Ring. War
TX beim Speichern noch aus, war der Ring vorher leer. Dann genügen
für ein Einzelbyte 16 und für einen Block bis elf Byte 20 Fenster
einschließlich der Freigabe. Die nummerierten Quittungen bis N231
bleiben mit CRLF bei höchstens acht Byte. Die gemeinsame Grenze ist **65**.
Selbst ein Block aus 63 neuen Bytes braucht höchstens **72** mit
den sieben Befehlen bis zur Freigabe. Das umfasst auch ältere
Antwortreste. Bis zu zwei Zeichen dürfen noch in der UART sein.

Der [Prüfer](solo_txturn.py) rechnet ab X9,40 mit den absoluten
Zielen der 209 G1 und 152,38 Schritten/mm in einfacher Genauigkeit.
Die Anfahrt verlangt 3.622 X-Schritte, jeder weitere X-Zug 79 oder
80. Zwischen X-Zügen liegen höchstens drei Y-Züge und einer der
15 Z-Schichtwechsel. Y und Z erhalten keinerlei Zeitgutschrift.

Der [aktive Platz zählt mit](wait_occupancy.md) und kann fast fertig
sein. Nach diesem Platz enthalten fünf weitere reguläre Plätze
mindestens einen ganzen X-Zug. Aufwärmplätze entstehen nur bei
Leerstand und stehen vor allen Zügen. Solange einer übrig ist,
hat noch kein Zug begonnen. Deshalb genügen vier Aufwärmplätze
plus fünf reguläre Plätze. `storeRepeat` legt höchstens zwei gleich
gerichtete Züge mit gleichen Schrittdifferenzen zusammen.
`finishQueuedSegment` startet den zweiten im selben Platz.
Zusammenlegen verkürzt die Folge der Nicht-X-Plätze allenfalls.

## Wenn die letzte Ausgabe ein Temperaturbericht ist

Beim tatsächlichen Bericht zu M105 kennt man aus der Ausführungsfolge
die Zahl t der Y- und Z-Züge seit dem letzten X. Für die vollständige
Abarbeitung der zu diesem Zeitpunkt belegten Plätze genügen dann
t + 2 Plätze ohne Aufwärmphase oder t + 5 bei unbekannter Restzahl.

| [Folge](solo_host_frames.py) | t an den vier M105 in Reihenfolge |
|---|---|
| Ping-Pong | 1, 0, 2, 0 |
| Gepuffert | 0, 3, 1, 0 |
| Mit Wiederholung | 4, 2, 0, 0 |

Die Firmware kann einen Bericht innerhalb der Sekundensperre auslassen.
Eine Empfangsquittung belegt keinen Ausführungsstand. Bei `ok`, `busy`
oder unbekannter Zuordnung gilt daher die allgemeine Grenze. Für die
M114-Berichte vor der ersten Bewegung und nach M400 liefert die dann
leere Queue keinen solchen Nachweis.

Vorausgesetzt sind die Bedingungen von [wait_xdrain](wait_xdrain.md),
eine anfangs leere Queue und die reguläre Ausführung der Bewegungsfolge
genau einmal in Reihenfolge mit vollständigen X-Buchungen. Keine
Fremdaufträge, geänderten XY-Koordinaten, Abbrüche oder Störungen.
Der Prüfer bestimmt weder reale Sendezeitpunkte noch die Belegung dort.
Weniger Plätze lassen die Frage offen.

Ab `research/task0032-ports` erhält `joint/solo_txturn.py` mit aktiven
Assertions und NetworkX 3.4.2 das Quellverzeichnis von Arduino #2995
als einziges Argument. Die [Tests](solo_txturn_test.py) prüfen alle
209 Präfixe mit beliebigen Entnahmen, neuen Aufwärmphasen nach Leerstand
und großzügig zugelassenen Wiederholungspaaren.
SHA-256 der sortierten JSON-Zeile mit LF
`5aee9e1de28ec25f547e6600debf377fd2b434ec079d3d556a6a54c3408f9b94`.
