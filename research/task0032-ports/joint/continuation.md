# Task0032 · Fortsetzung der X44-Empfangsprüfung

[Aktueller Stand mit Vorgeschichten und Wiederholung](progress.md).

**Bei TX bis 84 Takten sinkt die Zahl offener Adresspaare von 315
auf 280 und bei fortgesetzter Fahrt von 251 auf 219.** Die Zahlen
beziehen sich auf dieselben 10.196 gemeinsamen Phasen der beiden
Timer0-Dienste. Sie zählen Alternativen mit unvollständigem Zeitnachweis.
Ein offenes Paar ist kein beobachteter Byteverlust. Die Modellklassen
überschneiden sich.

| Betrieb | TX bis | [Nachlauf](verification.md) | Noch offen | Offene Paar-Phasen | Mit Z15 offen |
|---|---:|---:|---:|---:|---:|
| Breit | 84 | 315 | 280 | 2.285.154 | 276 |
| Fortgesetzte Fahrt | 84 | 251 | 219 | 1.852.257 | 215 |
| Breit | 74 | 306 | 273 | 2.220.638 | 273 |
| Fortgesetzte Fahrt | 74 | 244 | 214 | 1.809.478 | 214 |

Die Tabelle lässt COMPA ab dem ersten Takt zu. Für 74 Takte gelten
die [Markerbedingungen](txready.md). Die letzte Spalte setzt die
[Z-Kalibrierung](../solo_auto_zlimit.md) voraus. Für die verlängerte
Suche müssen die [bisherigen Betriebsbedingungen](../solo_tx_print.md)
einschließlich der autonomen E-Uhr, der warmen Dienste und der
ausbleibenden erneuten Freigabe bis zur ersten Empfangslücke gelten.
Diese liegt im längsten neu geprüften Fall vor Takt 3.840.

## Wo die 35 Paare entfallen

[Der gemeinsame Lauf](extend.py) beginnt mit den exakten noch offenen
Phasen der einzelnen Paare. Jede Gruppe erhält nur ihre eigenen
Zeitverkürzungen. Die Tabelle zählt ein Paar beim ersten vollständigen
Nachweis. Einzelbeiträge aus den verlinkten Prüfungen können sich
überschneiden.

| Prüfung bei TX bis 84 | Breit | Fortgesetzt |
|---|---:|---:|
| [Rückkehr zur EEPROM-Freigabe](restore_idle.md) | 9 | 9 |
| [Extrudermotoren abschalten](fgwait_motors.md) und [frühe Schrittrückkehr](fgwait_retry.md) | 7 | 7 |
| [Druckstopp bis RX6](fgwait_stop.md) | 3 | 0 |
| [Früher Schritt](zpath_retry.md) und [vierte Öffnung](zpath_four.md) | 5 | 5 |
| [RX5 und RX6](rx_tail.md) einschließlich [aufgeteilter Wartezeit](zpath_split.md) | 11 | 11 |
| Insgesamt | 35 | 32 |

Die [Warteprüfung](zpath.md) verkleinert zusätzlich Phasenmengen
offener Paare. Breit verbleiben 14 Timer1-Stellen und 70
Vordergrundstellen. Auf die beiden Z-Wartestellen entfallen 32 + 57
Paare. Bei fortgesetzter Fahrt sind es insgesamt 12 Timer1-Stellen
und 58 Vordergrundstellen, davon 28 + 49 Paare an den Wartestellen.
Die [Zeitkurven](../solo_auto_dominance.py) aller Paare bleiben im
Bericht unter `timerBounds.byPair` erhalten.

## Welche Zeitgrenze genügt

Die Grenzen zählen ab TX-Auswahl bis zur Auswahl des nächsten COMPA
und des nächsten Timer1. Die engste gemeinsame Kombination bleibt
`0xec26 × 0xe438`. Je eine Zeile genügt.

| Breit für 268 von 280 Paaren | Fortgesetzt für alle 219 Paare |
|---:|---:|
| 1.331 und 2.336 | 1.314 und 2.319 |
| 1.408 und 1.408 | 1.391 und 1.391 |
| 2.391 und 1.331 | 2.374 und 1.314 |
| 2.424 und 1.247 | 2.407 und 1.230 |

Die übrigen zwölf [Fehlerpaare](faults.md) brauchen zusätzliche
Bedingungen. Bei regulärem [Dispatch](heatwait_marker.md) entfällt
im breiten Fall ein weiteres Paar. Es bleiben 279. Für den
[ersten wartenden TX](booking.md) bleibt die bisherige bedingte
Abdeckung erhalten.

## Wenn im selben Timer1 bereits ein TX lief

[Die Vorgeschichte](later.md) wird mit den neuen Einzelkurven erneut
verglichen. Die folgende Tabelle gilt bei TX bis 84. Jede Zeile geht
von der ersten Zeile aus. A bezeichnet COMPA und B bezeichnet COMPB.
Ein fristgerechtes erneutes Angebot bedeutet, dass UDRE0 spätestens
640 Takte nach Ende des letzten UDR0-Schreibens wieder sichtbar ist.

| Bedingung | Breit offen | Fortgesetzt offen |
|---|---:|---:|
| Mindestens ein früherer TX | 280 | 219 |
| Mindestens zwei frühere TX | 261 | 204 |
| Mindestens fünf frühere TX | 105 | 79 |
| Mindestens sechs frühere TX | 87 | 67 |
| A seit dem letzten TX und fristgerechtes Angebot | 142 | 114 |
| Dazu kein B nach dem letzten A | 39 | 25 |
| Stattdessen überhaupt kein B seit dem letzten TX | 25 | 10 |

Für die letzten beiden Zeilen schließt eine ausgeglichene Z-Korrektur
an den erreichten Vergleichen die fortgesetzte Fahrt ab. Dazu sind
[der alte Timer1](later_again.md) und bei B vor A auch
[die nächste PWM-Phase](later_order.md) zu prüfen. Die zweite
Rechnung lässt eine inzwischen abgearbeitete PWM-Anforderung zu.
Die Prüfung verlangt weder ebene Fahrt während des gesamten Auftrags
noch eine zusätzliche E-Reserve. Die angegebenen Zeitabstände und
Ereignisfolgen müssen für einen konkreten Einsatz anderweitig feststehen.

## Wiederholen

Ab `research/task0032-ports` die [Eingaben](../solo_auto.md#wiederholen)
und den dort erzeugten Bericht mit Gegenprüfung verwenden. Der
[Prüfer](replay.py) berechnet fehlende Zwischenschritte. Auf dem
geprüften Stand funktionieren Python 3.12.16 mit NetworkX 3.4.2
und aktivierten Assertions.

```sh
python3 -B joint/replay.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 5 --report "$W/fortsetzung.json"
python3 -B -m unittest discover -s joint -p '*_test.py'
```

Der [Zwischenstand](pending.py) enthält Phasenmasken und Zeitreihen
aller 24 Modellvarianten. Er komprimiert hier 9.829.977 auf 92.756 Byte.
Keine generierten Daten gehören in den Forschungszweig. Das Programm
überprüft beide Originalarchive, die Prüfer, die Arbeitskopien und die
Ergebnisse der vorherigen Stufen auch bei lokaler Wiederverwendung.
Die Prüfsumme gilt für den unkomprimierten Inhalt. Bei einer Abweichung
wird der Lauf abgebrochen. Eine neue Prüfsumme wird nie automatisch
angenommen.

Mit `--jobs 1` wird seriell gerechnet. `--refresh` wiederholt die
Projektion und die neuen Prüfungen über den geprüften Ergebnissen
von [verify.py](verify.py). Ein vollständiger Neuaufbau beginnt in
einem leeren Cache. [extend.py](extend.py) erzeugt für die Weiterarbeit
auch einen neuen noch ungeprüften Ergebnisvorschlag. Die Präfixsuche
und die unabhängige Prüfung aller 210 Reihenfolgen müssen übereinstimmen.
Für die längeren Enden gelten zusätzlich die jeweiligen Schranken
für weitere Dienste.

Im lokalen Vergleich waren der serielle Lauf aus den geprüften Masken,
die parallele Neuberechnung mit fünf Prozessen und der Aufruf mit
vorhandenem Bericht bytegleich. Die Wiederholung brauchte hier 3,8
Sekunden, die parallele Rechnung einschließlich der erneuten Projektion
4 Minuten 2 Sekunden. Beide verwenden die geprüften Vorstufen. Der
Test mit vertauschten Archiven, falschem Vergleichsbericht und jeweils
einzeln beschädigten vier Zwischenständen brach wie erwartet ab.

## Übertragung auf Arduino #3000

```sh
python3 -B joint/transfer.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/vergleich.json" "$W/integration" "$W/3000.zip" \
    --review-delta --report "$W/fortsetzung-3000.json"
```

[Die Übertragung](transfer.py) erfordert den exakten kombinierten
Bericht zu #3000 und #1436 und die geprüften Archive. Sie kontrolliert
den Git-Baum von `Repetier` und auf beiden Seiten die tatsächlichen
Inhalte aller 204 Firmwaredateien. Von 247.996 geladenen Bytes ändert
sich allein `0x1191` von `0x37` auf `0x38` in der M115-Datumsangabe. Der
[Datumsvergleich](../solo_auto_transfer.md) kontrolliert die
Programmgraphen und die Nutzung dieses Textes. Mit `--review-delta`
wiederholt er zusätzlich die 26 Gegenproben. Ohne diese Option bleibt
die geprüfte Vergleichsdatei verbindlich.

Übernommen werden nur die bedingten statischen RX-Grenzen für X44
im Arduino-Bild bei gleichen Eintrittszuständen. Der Host kann auf das
geänderte Datum reagieren. Weder der Druckverlauf noch ein Native-
Ergebnis oder ein anderer Firmwarestand wird auf diese Weise freigegeben.

| Geprüfter Inhalt | SHA-256 |
|---|---|
| Masken und Zeitreihen | `859c253a7840ab101ffbdb837daacf12ddbaa579dcb72b7e9ad83efb748757c3` |
| Fortsetzung | `bfbd9ebcccca89ee76fb5a1cd08dc1c51260e627fbbb0143a661d90c3de6bbeb` |
| Übertragung | `aa462c4819fa9501e2ed8a009e9f6cde9dcce0b2a4e147ad016e31615d84342a` |

**Offen bleiben insbesondere** die tatsächlich auftretenden Vorgeschichten,
Fälle mit erneuter E-Freigabe, weitere Fehlerwege, Direktfahrten,
Phasen außerhalb der geprüften Menge und spätere Empfangsfolgen.
Es gab keine Hardwareabnahme. `releaseProof=False`.
