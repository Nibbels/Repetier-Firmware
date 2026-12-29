# Task0032 · RX-Zeitgrenzen und Vorgeschichte von TX auf X44

**Bei TX bis 84 Takten bleiben 273 Paare im breiten Modell und
214 bei fortgesetzter Fahrt.** Das sind sieben bzw. fünf weniger
als bei der [vorigen Prüfung](continuation.md). Bei fortgesetzter
Fahrt genügen für alle 214 Paare je 1.387 Takte Abstand von der
TX-Auswahl bis zur ersten COMPA-Auswahl und zum nächsten Timer1.
Ob diese Zeiten bei einem konkreten Druck erreicht werden, bleibt
getrennt nachzuweisen.

| Betrieb | TX bis | Vorher | Offen | Offene Paar-Phasen | Mit Z15 offen |
|---|---:|---:|---:|---:|---:|
| Breit | 84 | 280 | 273 | 2.213.699 | 269 |
| Fortgesetzte Fahrt | 84 | 219 | 214 | 1.800.849 | 210 |
| Breit | 74 | 273 | 266 | 2.149.266 | 266 |
| Fortgesetzte Fahrt | 74 | 214 | 209 | 1.758.402 | 209 |

Die [Betriebsbedingungen](../solo_tx_print.md) gelten einschließlich
der warmen Dienste, der autonomen E-Uhr mit I = 36 und der
[verlängerten Prüfung](rx_tail.md) bis zur ersten Empfangslücke.
Die Ergebnisse für Arduino #2995 setzen gültige Objekte, Rechenwege,
Register, Stack, Timerbetrieb und die geprüften Schreiber voraus.
Es gelten die gleichen 10.196 gemeinsamen Phasen wie zuvor.
Jedes offene Paar bezeichnet eine alte Timer1-Stelle und einen
Vordergrund mit mindestens einer noch offenen Phase. Das ist keine
Messung eines verlorenen Bytes. Die Zeilen überlappen sich.
Für TX bis 74 gelten die [Markerbedingungen](txready.md), für die
letzte Spalte die [Z-Kalibrierung](../solo_auto_zlimit.md).

## Änderung gegenüber der vorigen Prüfung

Die [E-Uhr bei der Konfigurationsübernahme](zmove.md) klärt zwei
Paare, die [Sensorauswahl nach Druckende](zmove_select.md) drei
weitere. Die [Parkrechnung](zmove_park.md) klärt zwei zusätzliche
Paare allein im breiten Modell. Zusammen mit den genaueren
[PWM-Zeiten](pwmprice.md) und der [Heizfreigabe](grant_clock.md)
entfallen bei TX bis 84 insgesamt 71.455 bzw. 51.408 Paar-Phasen.
Es bleiben 14 Timer1-Stellen und 65 Vordergrundstellen, bei
fortgesetzter Fahrt 12 und 54. An den beiden Z-Wartestellen sind
es 30 + 54 bzw. 26 + 46 Paare.

Bei [gemeinsamem synchronem Vorteiler](grant_sensor.md) von Timer0
und Timer3 entfallen auch die letzten 20 Phasen von
`0xec24 × 0x1f412`. Die [gesonderte TX-Grenze von 78](zmove_wait.md)
genügt, wenn der konkrete TX den Resend-Marker nicht löscht. Damit
bleiben 268 bzw. 210 Paare. Beide Zusatzprüfungen enthalten dasselbe
Paar und dürfen nicht addiert werden.

## Gemeinsame Fristen bei TX bis 84

Die Zahlen sind Mindestabstände in Takten ab TX-Auswahl, erst COMPA,
dann der nächste Timer1. Eine Zeile pro Modell genügt. Die Kurve von
`0xec26 × 0xe438` bestimmt diese Grenzen. Breit verbleiben zusätzlich
zwölf [Fehlerübergänge](faults.md) ohne solche hinreichenden Fristen.

| Breit für 261 von 273 Paaren | Fortgesetzt für alle 214 |
|---:|---:|
| 1.331 und 2.334 | 1.310 und 2.313 |
| 1.408 und 1.408 | 1.387 und 1.387 |
| 2.391 und 1.331 | 2.370 und 1.310 |
| 2.422 und 1.247 | 2.401 und 1.226 |

Die [Gegenrechnung](clock_limits.py) bildet die Kurven erneut aus
den einzelnen Paaren, jeweils gemeinsam und je Timer1-Stelle.
In 188 Gruppen ergeben sich 396 Eckpunkte. Bei drei Arten des
vorherigen E-Dienstes und zwei Zeitursprüngen sind das 2.376
Vergleiche bei I = 36. Vier Gruppen enthalten ausschließlich
ungeklärte Übergänge. Sie erhalten keine Altersgrenze.

## Wie sich die Vorgeschichte auswirkt

Die folgenden Zahlen gelten separat für fortgesetzte Fahrt und TX
bis 84. Mit A ist COMPA gemeint. Die Ausgangswerte der einzelnen
Prüfungen hängen vom Zustand des Senderegisters ab. Hinzu kommen
die jeweils verlinkten Betriebsbedingungen.

| Ausgangslage für den betrachteten TX | Offen | Hinreichende Ergänzung für alle Paare |
|---|---:|---|
| [Erster TX schon am ersten NOP angeboten](ready_age.md), RX-Alter bis 691 und Flagalter bis 1.523 | [20](ready_grid.md) | A ab dem ersten NOP vor TX |
| Wie oben, Flagalter bis 1.024 und RX-Alter bis 968 | 16 | Selbst ohne vorigen A reicht nächster A ab Takt 1.185 |
| [Erster TX, UDR0 am ersten NOP noch voll](txforward.md) | 169 | A ab diesem NOP und [Z ausgeglichen](any_order.md) |
| [Erneuter TX im selben Timer1](later.md), A seit dem letzten TX | 111 | [Z ausgeglichen](any_order.md), auch mit späterem COMPB |

Für die letzten beiden Zeilen muss UDRE0 spätestens 640 CPU-Takte
nach Ende der vorigen UDR0-Schreibung wieder sichtbar sein.
Bei der Z-Bedingung müssen die Werte an den erreichten Vergleichen
im betrachteten alten Timer1 auch vor TX übereinstimmen.
Als Alternative reicht unter den [Bedingungen für ein früheres A](txolder.md)
auch ein A kurz vor der vorigen TX-Auswahl. Bei erneuter Sendung
genügen bis zu 423 Takte ab dessen Auswahl, bei zusätzlichem
Z-Ausgleich im Vorlauf bis zu 700. Die COMPB-Bedingung folgt
auf 2.668 Phasen aus dem Raster.

## Wiederholen

Ab `research/task0032-ports` mit [den Referenzeingaben](../solo_auto.md#wiederholen),
Python 3.12.16, NetworkX 3.4.2 und aktiven Assertions ausführen.
Die beiden Zusatzbefehle prüfen die Altersgrenzen auf beiden
Referenzprogrammen und die Phasen des schon wartenden TX.

```sh
python3 -B joint/accept.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 5 --report "$W/fortschritt.json"
python3 -B joint/clock_limits.py "$W/2995.zip" "$W/1431.zip" "$W/fortschritt.json"
python3 -B joint/ready_grid.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/erstes-angebot.json"
python3 -B -m unittest discover -s joint -p '*_test.py'
python3 -B -m unittest discover -s . -p 'solo_auto_*_test.py'
```

[Die Wiederholung](accept.py) prüft auch bei einem lokalen Treffer
die Eingaben der Vorstufen und die festgehaltenen Ergebnisse.
Fehlt der Bericht, stellt [resume.py](resume.py) die einzelnen
Phasenmasken aus dem geprüften Zwischenstand wieder her.
[progress.py](progress.py) verteilt die Bildprüfungen und danach die
zwölf Modelle mit je zwei Z-Varianten auf Prozesse. Der Lauf verwendet
für jede unveränderte Phase die bisherigen Nachweise. Jede neue
Abdeckung muss innerhalb der alten offenen Menge liegen.
`--refresh` wiederholt auch die Fortsetzung über dem bestätigten
Nachlauf. Bei abweichenden Eingaben oder Ergebnissen bricht die
Prüfung ab. Eine neue Firmware mit anderen Befehlen benötigt einen
erneuten Abgleich der betroffenen Zeit- und Zustandsannahmen.

Ein, vier und fünf Prozesse lieferten bytegleiche Berichte. Im lokalen
Versuch mit fünf Prozessen und vorhandener Vorstufe dauerte der neue
Lauf 2 Minuten 36 Sekunden, die Wiederholung mit vorhandenem Bericht
3,4 Sekunden. Die Laufzeiten hängen von Auslastung und Rechner ab.

## Übertragung auf Arduino #3000

```sh
python3 -B joint/apply_date.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/vergleich.json" "$W/integration" "$W/3000.zip" \
    --review-delta --report "$W/fortschritt-3000.json"
```

Die [Datumsprüfung](apply_date.py) verlangt die genaue
[vorige Übertragung](continuation.md#übertragung-auf-arduino-3000).
Sie bindet die bedingten statischen RX-Ergebnisse an die einzelne
geprüfte M115-Datumsziffer. Andere Änderungen oder die Übernahme
einer konkreten Vorgeschichte, des Native-Programms oder einer
physischen Abnahme sind nicht abgedeckt. Die zusätzlichen
Phasengrenzen aus `ready_grid.py` bleiben ein eigener Referenzbericht.

| Lokales Ergebnis | SHA-256 |
|---|---|
| Rekonstruierte Phasen und Zeitreihen | `ee39f6e2abce7f9ff740dfbf674252526b6f141ec4a77fd650eaefc15d74bed7` |
| Hauptbericht | `26e731864c8fda6edc32a1d8c4ba4e7a7744ce6a7ebd1c22116a8a35de167d34` |
| Übertragung auf #3000 | `9cabcce6d0ce95eb986ab4dba5188f76257137d4a4433efa20b922d196684df1` |

Keine generierten Berichte oder Archive in Git ablegen.
`releaseProof=False`. Offen bleiben unter anderem die tatsächlichen
Vorgeschichten, andere Timerphasen, erneute Freigaben, Übergänge in
Fehlerzustände und spätere Empfangsfolgen.
