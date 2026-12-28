# Solo X44 · Transportfehler und zwei Direktfahrten

**Neun weitere Paare entfallen in jeder der vier Klassen mit sofort möglichem COMPA.** Die drei Paare zu einem bereits vor dem alten Timer1 gesetzten Terminalwert sind unerreichbar. Bei sechs weiteren Paaren lässt die Freigabe einer Direktfahrt keinen anschließenden regulären Timer1 mehr zu. Der [Prüfer](solo_tx_fg_transport.py) setzt die [Rechnung zum nächsten Timer1](solo_tx_reentry_clock.md) mit denselben Betriebsbedingungen von #2995 fort.

## Transportfehler vor dem alten Timer1

Die Unterbrechung an 0x70f8 oder 0x70fa setzt in beiden Aufrufkontexten voraus, dass 0x70f0 den Terminalwert 1 aus 0x0aa2 gelesen hat. Andernfalls wäre 0x70f6 nach 0x7106 gesprungen. Dazwischen kann nur ein Interrupt den Terminalwert ändern. Nach der [Prüfung der Schreibzugriffe](solo_tx_fg_state.md) kann dies nur Timer1 und nur mit 1 oder 2. Die Voraussetzungen zu intakten Speicherobjekten und erhaltenen Registern gelten weiter.

Beide Werte führen im alten Timer1 bei 0xe610 über 0xe612 zur Abschaltung seines Vergleichs und über 0xe666 zum RETI. Der vollständige Graph umfasst für diesen Fall 87 Zustände. Keiner lässt eine verschachtelte Interruptauswahl zu. Damit kann TX an den beiden Stellen weder bei 0xec24 noch bei 0xec26 im alten Timer1 eintreten.

## Relative Fahrt und Bedienung am Drucker

Bei einer abgelehnten Direktfahrt entfällt die Veröffentlichung bei 0x26c1e oder 0x166fc. Die sieben Grenzen in eigenen Takten bis zur jeweiligen Auswahl lauten dann wie folgt.

| Beginn | F1 | F2 | F3 | F4 | F5 | F6 | F7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0x26b4c | 1 | 39 | 41 | 42 | 46 | 48 | 50 |
| 0x26b4e | 38 | 40 | 41 | 45 | 47 | 49 | 51 |
| 0x164bc | 2 | 88 | 90 | 92 | 94 | 96 | 97 |
| 0x164be | 86 | 88 | 90 | 92 | 94 | 95 | 96 |

Die erfolgreiche Übernahme einer relativen Fahrt schreibt bei 0x26c1e den Wert 1 nach 0x0856. Die Bedienfunktion schreibt bei 0x166fc den Wert 2. Der [schon für die Z-Kalibrierung geprüfte Interruptpfad](solo_tx_scan_arm.md) lässt für einen anderen Dienst nur die Änderung bei 0x2223a zu. Für die Zustände 1, 2 und 3 führt 0x22236 über 0x22238 zum Wert 3. Auch der Vordergrund löscht die Anforderung bis zur siebten Auswahl nicht. Daher ist der für einen regulären neuen Timer1 nötige Nullwert ausgeschlossen. Ein Eintritt vor der Sperre bleibt möglich. Beide Wege werden mit ihren jeweiligen Kosten und allen noch offenen Phasen ausgewertet.

## Verbleibende Paare

Bei TX bis 84 war die Kombination 0xe7a8 mit 0x26b4e bereits beim vorigen Schritt entfallen. Bei TX bis 74 war sie schon in der [gemeinsamen Rechnung](solo_tx_combined.md) abgedeckt. In jeder Zeile entfallen jetzt die Kombinationen von 0xec26 mit allen sechs Vordergrundstellen sowie von 0xec24 mit 0x70fa, 0x26b4e und 0x164be.

| Vordergrund | TX bis | Paare vorher | Paare danach | Offene Kombinationen aus Paar und Phase |
|---|---:|---:|---:|---:|
| Breit | 84 | 393 | 384 | 2.944.114 |
| Breit | 74 | 360 | 351 | 2.704.571 |
| Fortgesetzte Fahrt | 84 | 308 | 299 | 2.363.580 |
| Fortgesetzte Fahrt | 74 | 281 | 272 | 2.166.867 |

Die fünf Negativkontrollen ändern die Vergleichskonstante des Terminaltests sowie für jede Fahrt den Übernahmewert und die Adresse des Direktfahrtzustands. Die Rechnung endet wie bisher an der ersten Empfangslücke. `releaseProof=False`.

```sh
python3 -B solo_tx_fg_transport.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
