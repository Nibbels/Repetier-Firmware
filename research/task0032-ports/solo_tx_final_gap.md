# Solo X44 · Timer1 und die drei verbleibenden Heizfreigaben

**Für einen regulären letzten Timer1 mit freiem OCF1A, freiem TX-Marker und bisher ausgeschaltetem Bett entfällt die zusätzliche COMPA-Wartebedingung.** Das gilt auch bei einem sofort fälligen gleichgerichteten Puls. Genauso genügt das Einschalten eines zuvor ausgeschalteten Kanals. Bei bereits gesetztem OCF1A reicht für das ausgeschaltete Bett die [einzelne Probenreservierung](solo_tx_grants.md).

## Warum zwei Flagtests denselben Zustand sehen

Der [Prüfer](solo_tx_final_gap.py) verwendet dieselben zwei Eingaben wie die [erste Timerrechnung](solo_tx_phase.md). Ab SEI bei 0xe7a0 gelten die bisherigen Bedingungen für den [stationären Abschluss](solo_tx_last.md). Zusätzlich müssen beim SEI der temporäre TOP 61.000 wirksam, TCNT1 höchstens 4.000 und frühere Gleichheiten bereits sichtbar sein. Timer1 läuft in CTC mit CPU-Takt und bleibt bis zur Rückkehr gegen Wiedereintritt gesperrt. Kein anderer Schreiber verändert Timer1, Flag oder Zähler.

Die längste eigene Strecke von diesem SEI bis RETI kostet im eingeschränkten Graphen 3.373 Takte. Höchstens drei Freigabestellen für COMPA können auf demselben Weg liegen. Für die Fremdarbeit bis zum Horizont von 56.000 gelten die folgenden Obergrenzen. Jede Zeile setzt die genannte Ereignisklasse im ganzen betrachteten Abschnitt voraus.

| Anteil | Annahme ab SEI | Dienste höchstens | Takte je Dienst |
|---|---|---:|---:|
| COMPB | Ein Überhang, dann Raster 4.096 | 15 | 1.567 |
| Überlauf | Ein Überhang, dann Raster 16.384 | 5 | 87 |
| RX | Bis zu vier Anfangsdienste, dann mindestens 640 Takte je Byte | 91 | 82 |
| TX | Bis zu vier Anfangsdienste einschließlich Leerabschaltung, dann mindestens 640 Takte je Byte | 91 | 84 |
| COMPA | Zwei Anfangsdienste, drei Freigaben, sonst mindestens 2.470 Takte | 27 | 262 |

Im COMPA-Ansatz dürfen zusätzlich zum ersten Dienst bis zu vier Abstände kürzer sein. Der [normale Abstand](solo_tx_rearm.md) muss zwischen den übrigen Auswahlen liegen. Die Bedingungen schließen zusätzliche IRQ, weitere autonome Kurzabstände und erneute TX-Zufuhr aus dem Vordergrund im alten Timer1 aus. Eigenzeit und Fremdarbeit ergeben höchstens 49.493 Takte. Der Timer1 kann daher keine 56.000 Takte ab SEI belegen.

Bis zur neuen Vorgabe bleibt TCNT1 unter 60.000. Die alte Gleichheit mit 61.000 ist außer Reichweite. Alle Pfade lesen bei 0xe8fa, schreiben das niedrige Byte bei 0xe912 und testen das Flag bei 0xe916 und 0xe920. Für alle 60.001 geprüften Zählerstände ist das neue Maximum aus 1.000 und Zähler plus 160 größer als der Zähler plus die [115 verbleibenden Takte](solo_tx_spacing.md). Ein altes Flag bleibt stehen. Ein neues kann zwischen diesen Tests nicht entstehen.

## Grenze der Heizroutine

Die Werte bezeichnen F1 ab 0xe438, auch für den Einstieg einen Befehl früher. Der Fall 0xe436 beginnt mit einer Öffnung nach einem Takt. Der Prüfer übernimmt sieben Öffnungen, alle konkurrierenden Reihenfolgen aus der [M400-Rechnung](solo_tx_drain.md), 233 Takte für COMPA ab frühestmöglicher Auswahl und alle 10.380 Timerphasen. Der jeweils nächste F1-Wert besteht die konservative Rechnung in keiner dieser Phasen.

| Tests | TX | 0x28454 mit 0xe436 | 0x28454 mit 0xe438 | 0x2ca4e mit 0xe438 |
|---|---:|---:|---:|---:|
| Beide frei | 84 | 493 | 492 | 489 |
| Beide frei | 74 | 503 | 502 | 499 |
| Beide gesetzt | 84 | 489 | 488 | 485 |
| Beide gesetzt | 74 | 499 | 498 | 495 |
| Nur zweiter gesetzt, Kontrollrechnung | 84 | 449 | 448 | 445 |
| Nur zweiter gesetzt, Kontrollrechnung | 74 | 459 | 458 | 455 |

Die [Leistungsfälle](solo_tx_grants.md) benötigen zum Einschalten eines inaktiven Kanals höchstens 469 Takte, bei bisher ausgeschaltetem Bett höchstens 496 und bei zusätzlich einzelner Reservierung höchstens 492. Die Grenze 469 passt sogar bei TX bis 84 und beiden gesetzten Flags. Das Erneuern eines aktiven Betts kann dagegen bis 520 Takte kosten. Dafür gelten weiter die [E-Zustände](solo_tx_final_e.md) oder die Bedingung an die erste COMPA-Auswahl. Die neuen Grenzen sind hinreichend und gelten bis zur ersten Empfangslücke. Kein allgemeiner Nachweis für beliebige Eingänge. `releaseProof=False`.
