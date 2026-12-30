# X44 · Timer1 an der Temperaturgrenze B28152

Der [Prüfer](wait_rxpostcut.py) setzt die Referenzfahrt von
[RASTERCUT](wait_rxrastercut.md) mit denselben sechs Eingaben fort.
Je RX-Paket N66 bis N70 gibt es einen eigenen Schnitt. Die Spalte
„Aktiv“ bezeichnet den Eintrag in der Bewegungsqueue. Alle Zeiten
sind Takte ab C = 120.474.342. Der Schnitt liegt jeweils eine oder
zwei Takte nach Rückkehr von Timer1, vor der nächsten
Interruptauswahl.

| RX | Aktiv | X erledigt | Schnitt | Nächstes Byteende | Timer1 | B | Overflow |
|---|---|---:|---:|---:|---:|---:|---:|
| N66 | N20 | 1539 | 5177109 | 5178333 | 5180364 | 5178074 | 5178010 |
| N67 | N21 | 1572 | 5331752 | 5333686 | 5334720 | 5333722 | 5341850 |
| N68 | N22 | 1608 | 5486446 | 5489333 | 5487977 | 5489370 | 5489306 |
| N69 | N23 | 1638 | 5610621 | 5612255 | 5613299 | 5612250 | 5620378 |
| N70 | N24 | 1666 | 5724677 | 5727510 | 5727019 | 5726938 | 5735066 |

## Vordergrund

Bei X1539 sind 1190 Bytes gelesen, die FIFO ist leer, der
Temperaturzähler steht auf 390. Overflow und B28152 sind noch
offen. Nur 259 Takte liegen zwischen B28152 und dem ersten
Byteende von N66. Für diesen Übergang darf die
[Temperaturverwaltung mit Bettanforderung null](wait_rxpostfg.md)
anlaufen. Für einen beliebigen Anschnitt gelten zusätzlich die
sechs Takte aus POSTFG.

Nach dem Paket ist der Schleifenkopf bei C + 5.319.418 mit
PC 0x36304 und SP 8687 erreicht. Alle 1212 Bytes sind gelesen.
B28152 liegt zurück, der Zähler steht auf 34. Das Feature-Wort
und der Druckzähler sind null. Die aktive Temperatur ist 190 °C
bei 210 °C Sollwert, Kanal eins hat Sollwert und Anforderung null.
Dieser Rückkehrpunkt schließt im beobachteten Lauf die noch
laufende Temperaturverwaltung aus. Von hier bis einschließlich
C + 6.779.609 kann unter den Bedingungen von POSTFG die enge
Zeile mit 170 Takten für die erste Öffnung verwendet werden.
B28348 kann in dieser Zeit noch ein Feature melden. Der nächste
Temperaturtermin ist B28543.

## Bewegungsstand

Die Prüfung vergleicht den aktiven Eintrag bis auf den
Restweg mit der [Veröffentlichung in N16](wait_rxrasterz.md).
Der Nachfolger ist unverändert. Restweg, E-Phase, Zahl der
Grundpulse und Energiegrenzen folgen aus dem geprüften Raster.
Zum E-Stand sechs in N16 kommen die Grundpulse und die Änderung
des Vorlaufs gegenüber zwei hinzu. Bei allen sechs Schnitten
ist die letzte COMPA-Abschaltung beendet und die Queue voll.
Bei X1608 ist die aktuelle Energie 4703², die gespeicherte
Reserve für den Ausgang dagegen 4581². Der Schnitt legt die
Geschwindigkeit nur für den beobachteten Schritt fest.

Die Speicher- und Registerprüfsummen fixieren die sechs Zustände.
Die Felder `nextT`, `nextB` und `nextO` bezeichnen die Fälligkeit.
Bei `last22` ist der dritte Zeitwert der OCR-Schreibzeitpunkt.
Der [Gegencheck](wait_rxpostcut_test.py) zieht für die Rückkehr
zusätzlich die vierte Zeit aus jeder der vier Referenzspuren
heran. `txenabled` enthält das gesamte UCSR0B einschließlich des
Bits für den TX-Interrupt.

Die Schnitte erlauben lokale Zeitrechnungen ab den jeweiligen
Zuständen. Die Erreichbarkeit aus allen zulässigen Vorgeschichten,
die RX-Fristen und eine Freigabe am Gerät bleiben getrennte Fragen.

## Wiederholung

Auf `WAIT_RXPOSTFG` als einzelne Ergebniszeile mit LF folgen die
sechs [Simulationseingaben](wait_rxphase.md). Der Prüfer
rekonstruiert RASTERCUT und prüft dessen SHA-256. Für den
Spurvergleich erhält `python -B -m joint.wait_rxpostcut_test`
das Verzeichnis der vier Pausenläufe und die Ergebnisdatei.
Alle Prüfungen setzen aktive Assertions voraus.

SHA-256 von `WAIT_RXPOSTCUT` samt LF
`291728838e009ec5a03b8ec12c9b90818f4a1078f25f3b0f8c96e56969747915`.
