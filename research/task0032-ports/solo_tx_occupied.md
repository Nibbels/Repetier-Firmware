# Solo X44 · Die Queue beim geschützten Wartetest

**In der breiten Rechnung für den laufenden Druck bleiben 819 der bisherigen 845 Paare offen.** Von den elf Stellen vor einer möglichen E-Freigabe durch den Vordergrund bleibt kein Paar übrig. Voraussetzung ist wie beim [laufenden Druck](solo_tx_print.md) eine belegte Queue am geschützten Test selbst. Bei der [Übergabe des letzten G1 an M400](solo_tx_drain.md) kann die Queue bereits leer sein. Dort darf die folgende Kürzung nicht verwendet werden.

## Weg durch die Warteschleife

Der [Prüfer](solo_tx_occupied.py) verwendet dieselben drei Eingaben und aktiven Assertions wie der [vorige Nachweis](solo_tx_prefix.md). Er bestimmt alle elf möglichen Einstiege aus dem Vordergrundgraphen mit 107.545 Zuständen. Die beiden direkten Einstiege sind 0x9fe0 und 0x9fde. Die weiteren neun können dieselbe geschützte Stelle innerhalb der sieben betrachteten Öffnungen erreichen.

Die Abfrage bei 0x9fe6 liest die Queue-Belegung aus 0x168f. Der Vergleich bei 0x9fea folgt unmittelbar unter derselben Sperre. Bei einem Wert ungleich null und intaktem Nullregister führt er über 0x9fec nach 0xa08a. Deshalb entfällt der Aufruf bei 0xa046. Die beiden direkten Kurven stimmen mit der [früheren unabhängigen Rechnung](solo_tx_heater.md) überein. Unter allen elf Einstiegen liegen bis zur siebten Öffnung höchstens 33 eigene Takte. Das lässt die geprüften übrigen Interrupts, mögliche erneute Timer1-Aufrufe und die Wartebedingungen des Vorgängers unverändert.

## Offene Paare bis zur ersten Empfangslücke

Die 10.196 Timerphasen setzen COMPB und den Überlauf frühestens 1.532 Takte nach Beginn des verschachtelten TX an. Die Grundmenge besteht aus 2.661 TX-Stellen und 84.515 Vordergrundadressen. Ein Paar zählt als offen, sobald die Abschätzung in mindestens einer der Phasen nicht reicht. Die Zeiten im Tabellenkopf sind zusätzliche Untergrenzen für die erste COMPA-Auswahl ab TX in CPU-Takten.

| Vordergrund | TX bis | Ohne Zusatz | Ab 1.450 | Ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 819 | 98 | 89 |
| Breit | 74 | 768 | 93 | 86 |
| Fortgesetzte Fahrt | 84 | 615 | 27 | 20 |
| Fortgesetzte Fahrt | 74 | 559 | 24 | 15 |
| Zusätzlich regulärer ADC-Vorlauf und zweiter Widerruf | 84 | 612 | 27 | 20 |
| Zusätzlich regulärer ADC-Vorlauf und zweiter Widerruf | 74 | 558 | 24 | 14 |

Die Zeilen mit TX bis 74 benötigen den [freien Marker](solo_tx_marker.md). Für den fortgesetzten Betrieb gelten die bisherigen Ausschlüsse von Fehler- und Stopppfaden. Nur in den letzten beiden Zeilen werden zusätzlich der [genauere Heizweg](solo_tx_heater.md) und die [zweite Prüfung nach dem Widerruf](solo_tx_revoke.md) eingesetzt. Der Prüfer kontrolliert für jedes verbliebene Paar die Teilmenge seiner früher offenen Phasen. In der breitesten Zeile sind noch 114 Paare der Kraftmessung zugeordnet.

Die Grenze 2.531 verschiebt den ersten E-Dienst über die letzte mögliche RX-Auswahl des Modells hinaus. Selbst dann bleiben Fälle offen. Eine Änderung am E-Timer allein ist damit keine vollständige Lösung dieser Zeitrechnung. Die Tabelle belegt keine tatsächlichen Empfangsfehler. `releaseProof=False`.
