# X44 · Einstellungsfehler während der Z-Wartezeit

**Für `0xec26 × 0x1168a` reicht bei voller Abschaltzeit ein nächster
Timer1 ab Takt 1.499 und das dritte Byte ab 1.448.** Im
[ersten Vergleich](wait_wire.md) war Timer1 bis einschließlich
2.408 ausgeschlossen. Der [neue Prüfer](wait_settings.py)
berücksichtigt den tatsächlichen Timer1 nach einem Einstellungsfehler
und berechnet auch kürzere Wege im unveränderten Arduino-Bild #2995.

## Bedingungen und Ergebnisse

Es gelten die [Betriebsbedingungen](wait_run.md) bis zur ersten
Empfangslücke, die 10.196 gemeinsamen Phasen, A ab 1.179 und die
[Z-Frist](wait_deadline.md) mit beiden freien Abschlusstests.
T und die RX-Abschlüsse zählen ab TX-Auswahl. Für den Zähler C
und die gespeicherte Zeitbasis B genügen C ≤ 2.996 − T und
B + C ≤ 5.998 − T. F1 zählt ab CLI bis einschließlich des
Befehls nach der Wiederherstellung von SREG.

| TX bis 84, Voraussetzungen beim erreichten Test | Alter Rest | F1 | T ab | Byte 3 ab | Über 1.280 |
|---|---:|---:|---:|---:|---:|
| Alle Heizleistungen und Fehler | 618 | 712 | 1.499 | 1.448 | 168 |
| Gültige Heizfristen | 618 | 685 | 1.472 | 1.421 | 141 |
| Beide Anforderungen null | 618 | 647 | 1.434 | 1.383 | 103 |
| Bett null, gültige Fristen, ruhende Messung, E-Richtung null | 618 | 618 | 1.405 | 1.354 | 74 |
| Gültige Fristen, ruhende Messung, E-Richtung null | 618 | 644 | 1.431 | 1.380 | 100 |
| Wie zuvor, Z15 und positive Korrektur bei eingeschaltetem Ausgleich | 605 | 644 | 1.418 | 1.367 | 87 |
| Gültige Fristen, ruhende Messung, E-Richtung null, Ausgleich aus und Abbau | 584 | 644 | 1.397 | 1.346 | 66 |
| Beide Anforderungen null, ruhende Messung, E-Richtung null | 618 | 606 | 1.393 | 1.342 | 62 |

Bei lückenloser Übertragung reicht für die letzten beiden Zeilen
ein erster RX-Abschluss ab 66 bzw. 62. Das gilt nur dann, wenn
dieser Zeitpunkt in den jeweiligen TX fällt. Bei TX bis 74 sinken
die Zeitgrenzen um zehn Takte. Der [Prüfer für direkte Abschaltungen](wait_direct.md)
benutzt dieselben drei Unterprogramme.

Die [Heizfristen und Messbedingungen](wait_stop.md) gelten an den
jeweils erreichten Stellen. Vor dem Widerruf sind es hier höchstens
152 Takte. Bei TX reichen freie Vergleichsflags und 9 bis 12.500
Timer3-Schritte für das Hotend sowie 10 bis 12.500 für das Bett.
Alle drei Beobachtungswiderrufe dürfen bei ruhender Messung 23 statt
25 Takte kosten. Bei E-Richtung null brauchen die zwei Rücksetzungen
der E-Uhr je 36 statt 55 und 52 Takte. Die Fälle mit E-Intervall ab
40 benötigen jeweils 32. Sie bleiben im Bericht getrennt von I = 36
und setzen eine eigenständig belegte A-Frist voraus.

## Wie entstehen 605 und 584?

Die [Wartefrist](wait_deadline.md) erzwingt bei T ab 1.179 für die
erreichte Probe P die Grenze B + P ≤ 4.819 + 84 + 625 + 4 = 5.532.
Damit entfallen auch bei positiver Richtung die obere Sättigung
und der Neustart durch ein Alter ab 102.034. Ein Richtungswechsel
bleibt möglich. Bei positivem Rest bleiben 612 Takte. Wenn zugleich
der Ausgleich eingeschaltet ist und die Warteschwelle mindestens
15 beträgt, erreicht der Betrag des Rückstands mindestens 16.
Dann entfällt die kurze Bremsrechnung ab `0x28430`. Die Obergrenze
sinkt auf 605. Bei ausgeschaltetem Ausgleich, weiterem Rückstand
vom Betrag mindestens 16 und gesetztem Referenzbyte für die
Softwaregrenze reichen 584 Takte für beide Richtungen. Diese
Voraussetzungen sind für die Abbauzeilen erforderlich.

## Vier RX und ein weiterer Timer1

`0x116a0` schreibt den Fehlerwert 7. Der Eintritt folgt dem
[gleichen Timer1-Weg wie Wert 8](wait_stop_gap.md) mit bis zu
227 Takten. Die Heizkanäle und COMPA sind nach der vollen Abschaltung
gesperrt. Der kurze Ausgang ohne Abschaltung bleibt gesondert erhalten.

Mit M = TX + alter Rest + F1 erfolgen die ersten beiden Auswahlen
bis M und M + 84. Mit T ab M + 85 ≤ 1.532 stehen vorher weder
Timer1 noch COMPB oder Überlauf zur Auswahl. Der erste RX liest bis
M + 33. Daher reicht der dritte RX-Abschluss ab dem größeren der
beiden Werte 1.280 und M + 34.

Bis zur siebten Auswahl kosten die sechs weiteren Vordergrundbefehle
höchstens 14 Takte. Der letzte davon darf bereits das RET bei
`0x24570` sein. COMPB und Überlauf kosten in ihren gemeinsamen
Phasen zusammen höchstens 740. Für die vierte RX-Rückkehr ergibt
sich M + 14 + 227 + 740 + 4 × 82 = M + 1.309. Das ist früher als
der fünfte RX-Abschluss ab mindestens M + 1.314. Auch die nächste
CTC-Periode liegt später. Der Lauf vergleicht die Grenzen mit allen
210 Reihenfolgen. Die [Tests](wait_settings_test.py) rechnen
zusätzlich die einzelnen Phasen direkt nach. Ein späterer
Empfang oder die Erreichbarkeit aller Voraussetzungen im Druck
bleiben offen. `conditional=True`, `releaseProof=False`.
