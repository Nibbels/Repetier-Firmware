# Solo X44 · Dieselbe Heizfreigabe bis zur Watchdog-Bestätigung

**Vier der [480 offenen Paare](solo_tx_fg_stop.md) sind durch die kürzere gesperrte Watchdog-Prüfung abgedeckt.** Es sind 0x31464 mit 0xef24, 0x2d216 mit 0xef26, 0x28454 mit 0xef22 sowie 0xe7a8 mit 0xef24. Die bisherige Obergrenze von 311 Takten ab CLI bei 0xef26 sinkt auf 263.

## Zusammengehörige Verzweigungen

Der [Prüfer](solo_tx_watchdog.py) verfolgt den Aufruf von `checkHeaterLeases` bei 0xef40 bis zur Wiederherstellung von SREG bei 0xf000. Beide Leistungsbytes bei 0x07ec und 0x07ed sowie das Fehlerbyte bei 0x0809 gehören zu derselben gesperrten Ausführung. Die Gegenrechnung ohne Verknüpfung bestätigt die sieben bisherigen Zeiten von 311 bis 325 Takten.

- Beim Fehleraufruf über 0xdc16 schreibt 0xdb50 eine Eins nach 0x0809. Wer danach 0xf00c erreicht, überspringt bei 0xf010 den Sprung zum Watchdog-Reset nicht. Der Aufruf bei 0xf014 entfällt. Der Prüfer lässt für den ersten Aufruf sämtliche Wege zu.
- Ohne diesen Fehleraufruf und mit beiden Leistungen null überspringen 0xdbd8 und 0xdbfa die jeweiligen Vergleiche, falls sie erreicht werden. Der lange anschließende Weg bleibt zugelassen.
- Ohne den Fehleraufruf und mit mindestens einer positiven Leistung enthält r28 ab 0xef70 eine von null verschiedene Kanalmaske. Die beiden Kontrollaufrufe und die Sensorabfrage erhalten r28. Der Diagnoseweg über 0xef8c und der Test bei 0xf00c scheiden aus.

| Ausführung | Heizprüfung ohne CALL | Ab CLI bis zur ersten Auswahl | Bis zur siebten |
|---|---:|---:|---:|
| Unabhängige Verzweigungen | 79 | 311 | 325 |
| Fehleraufruf | 79 | 263 | 277 |
| Ohne Fehleraufruf, beide aus | 27 | 259 | 273 |
| Ohne Fehleraufruf, mindestens eine Leistung positiv | 52 | 225 | 239 |

## Rückkehr in den Vordergrund

Die beiden offenen Befehle vor CLI und alle neuen Timer1-Eintritte bleiben zugelassen. Bei fortgesetzter Fahrt verkürzt sich die bisherige erste Grenze von 284 auf 263. Dort entfällt bei TX bis 84 allein 0xe7a8 mit 0xef24. Bei freiem Marker schrumpfen noch die Phasenmasken.

| Vordergrund | TX bis | Paare | Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| Breit | 84 | 476 | 3.442.606 |
| Breit | 74 | 436 | 3.172.087 |
| Fortgesetzte Fahrt | 84 | 353 | 2.725.823 |
| Fortgesetzte Fahrt | 74 | 322 | 2.498.138 |

Es gelten die drei Eingaben und Betriebsbedingungen der Stoppprüfung mit aktiven Assertions. Diese Rechnung prüft den Empfang bis zur ersten Lücke in 10.196 gemeinsamen Phasen. Der Fehlerfall darf im Vordergrund eintreten. Abweichende Timer1-Eintritte nach Fehlern bleiben separat zu prüfen. `releaseProof=False`.
