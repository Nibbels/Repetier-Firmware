# Solo X44 · Verschachteltes TX im stationären Abschluss des letzten G1

**Von 527 möglichen TX-Adressen erreichen sieben die Rückkehr aus dem alten Timer1 vor der siebten weiteren Auswahl.** Alle Rückwege des untersuchten Aufrufs löschen den Zeiger auf den aktiven Queue-Eintrag. Der nachfolgende Vergleich bei 0xe8f4 und der kurze Programmierweg ab 0xe8f8 bleiben für TX geschlossen.

[solo_tx_last.py](solo_tx_last.py) verwendet dieselben zwei Eingaben wie [solo_tx_phase.py](solo_tx_phase.py). Es gelten die planaren Queue-Bedingungen von [solo_adc_rearm](solo_adc_rearm.md) und die dortige Einschränkung auf den stationären Abschluss über 0x2d0aa im **selben** Timer1-Aufruf. Der Aufruf darf vor oder nach dem verschachtelten TX liegen. Die Rechnung prüft den Abschlussweg. Ob vor der Rückgabe nur noch ein Eintrag in der Queue liegt, ist eine zusätzliche Voraussetzung für eine danach leere Queue.

## Warum der Zeiger gelöscht wird

Die bisherige Prüfung hält 4.689 Zustände mit den Vorgängern des Aufrufs und dem Rückgabewert 1.000 auf dem kurzen Rückweg fest. Der neue Prüfer entfernt Verbindungen, die den Aufruf umgehen. Bei 0x2d0a6 wird r22 auf eins gesetzt. Zwischen diesem Laden und 0x2c97c verändert kein Befehl des alten Timer1 das Register. Verschachtelte Dienste müssen wie bisher die Register erhalten, r1 muss null sein. Deshalb überspringt CPSE den Sprung bei 0x2c97e nicht. Es verbleiben 4.476 Zustände.

Jeder Weg durchläuft den Aufruf bei 0x2ca4e und das CLI bei 0x28454. Die beiden Schreibzugriffe bei 0x28472 und 0x28476 löschen den Zeiger, danach wird der Queue-Zähler um eins vermindert. Bis RETI gibt es keine weitere Öffnung und keine erneute Veröffentlichung des Zeigers. Die einzigen indirekten Schreibzugriffe nach dem Löschen betreffen den Bereich 0x070f bis 0x0713 der Leerlaufplanung.

## Eigene Takte ab der Rückkehr aus TX

Die Tabelle zählt nur Arbeit des alten Timer1 einschließlich fünf Takten für RETI. Die Spalte mit den Auswahlen enthält kumulierte Zeiten. Die letzte Spalte lässt alle Kombinationen der beiden Flagtests nach der TOP-Aktualisierung zu.

| Rückkehr aus TX | Weitere Auswahlen j | Takte bis zu diesen Auswahlen | Bis RETI höchstens |
|---|---:|---|---:|
| 0x28454 | 0 | – | 277 |
| 0x2ca4e | 1 | 5 | 282 |
| 0x2c97e | 2 | 2, 7 | 284 |
| 0x2c97c | 3 | 1, 3, 8 | 285 |
| 0x2c97a | 4 | 2, 3, 5, 10 | 287 |
| 0x2c978 | 5 | 1, 3, 4, 6, 11 | 288 |
| 0x2c976 | 6 | 2, 3, 5, 6, 8, 13 | 290 |

Der Prüfer zählt zunächst für alle TX-Stellen die möglichen Öffnungen bis zur Rückkehr. Für die sieben frühen Stellen kontrolliert er zusätzlich alle 112 Wege ab 0x2c976. Schon ab 0x2c974 sind mindestens sieben weitere Auswahlen nötig.

## Restzeit beim nächsten Eintritt

Die Werte ab 0x28454 lassen sich nach den beiden OCF1A-Tests getrennt verwenden. Für die sechs früheren TX-Stellen kommt jeweils die Zeit bis zur letzten Auswahl bei 0x28454 hinzu. Der alte Timer1 hatte beim Test bei 0xe7c4 eine Restzeit von null.

| Skip-Byte beim ersten Test gesetzt | Zweiter Test gesetzt | Gespeicherte Restzeit | Bis RETI höchstens |
|---|---|---:|---:|
| Nein | Nein | 0 | 263 |
| Ja | Nein | 0 | 265 |
| Nein | Ja | 1.001 | 275 |
| Ja | Ja | 1.001 | 277 |

Die zweite Zeile entfällt, wenn ein einmal erkanntes Flag bis zum zweiten Test gesetzt bleibt. Ohne erneutes Setzen des Skip-Bytes kann ein früherer Wert erhalten sein. Die Restzeit und eine Veröffentlichung müssen bis zum nächsten relevanten Lesen erhalten bleiben, wenn die [Folge des neuen Timer1](solo_tx_null.md) daraus abgeleitet wird.

Die Funktion `bounds(g, start, ins, irq)` liefert die möglichen TX-Adressen, die Zeiten bis zur jeweiligen Auswahl an den sieben frühen Stellen und die Rückkehrzeiten je Kombination der beiden Tests, Adresse und j. Die Takte anderer Dienste, der Vordergrund nach RETI und eine mögliche Freigabe von Timer0-COMPA durch M400 kommen gesondert hinzu. `releaseProof=False`.
