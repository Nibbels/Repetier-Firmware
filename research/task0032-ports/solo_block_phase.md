# RF2000 Solo · Acht Wechsel an N176 bei 98 mm/s Soll

**Eine längere Pause kann den Übergang wieder ermöglichen.** Im dritten Fenster hält X zuerst an, fährt dann für 240 aufeinanderfolgende Startzeitpunkte durch und hält für die übrigen 320 erneut an. Auch bei den beiden anderen Entscheidungen wechselt das Ergebnis mehrfach. Diese Folgen gelten für die hier festgehaltene Vorgeschichte der X44-Referenz #2995.

## Drei Fenster von je einer Bytezeit

Die [Simulation](solo_block_phase.py) verschiebt den Sendestart von N176 und damit die folgenden vier bereits zugelassenen Pakete. Für eine Tabellenzeile beträgt die Zeit vom Sendestart N175 bis N176 genau 40.000 Takte plus Grundpause plus Versatz. Ein Takt entspricht 62,5 ns. Die Bereiche enthalten beide Enden.

| Grundpause | Untersuchte Versätze in Takten | Versätze mit erster Ausprägung | Anzahl erste / zweite |
|---|---:|---|---:|
| 260 ms | 69.281–69.920 | 69.281–69.600 und 69.614–69.655 | 362 / 278 |
| 270 ms | 43.049–43.688 | 43.049–43.368 und 43.453–43.637 | 505 / 135 |
| 285 ms | 40.542–41.181 | 40.622–40.861 | 240 / 400 |

- **260 ms.** Die erste Ausprägung hat sechs Plätze bei der Geschwindigkeitsplanung, die zweite fünf. Das ergibt für N176 eine Obergrenze von 1.142 oder 990 Schritten/s. Beide Prüfungen des Übergangs sehen in beiden Fällen fünf Plätze. Bei X 4.899 beträgt die Rate 4.321 oder 4.283. Der E-Puls für die 564. Grundbuchung kommt in beiden Fällen noch vor der gesperrten Abfrage. Der Vorhalt bleibt bei elf oder fällt auf zehn.
- **270 ms.** Die Planung sieht fünf oder vier Plätze. Bei beiden Prüfungen des Übergangs sind es jeweils vier. Bei der ersten Ausprägung löst die Buchung noch einen Puls aus. Die zweite hat schon eine offene Gegenforderung und gleicht sie mit der Grundbuchung aus. Der neue Vorhalt ist in beiden Fällen zehn.
- **285 ms.** Die Planung und die erste Prüfung sehen drei Plätze. Bei der zweiten Prüfung sind noch drei oder nur zwei belegt. Bei drei läuft die Bewegung mit 674 Schritten/s über X 4.937 hinweg. Der nächste X-Abstand beträgt 24.472 bis 24.473 Takte. Bei zwei Plätzen bleibt der Übergang auf null. Der Abstand wächst auf 49.185 bis 50.015 Takte. Die Queue wird im untersuchten Abschnitt nie leer. Die [Vorschau mit zwei geschützten Plätzen](solo_block_visibility.md) erklärt, weshalb die Rate bei X 4.899 trotzdem in beiden Fällen 4.167 beträgt.

## Prüfung und Grenzen

Die Intervallsuche beginnt jeweils an zwei [bekannten Pausen](solo_block_gap.md) im Abstand von fünf Millisekunden. Sie wählt ein benachbartes Paar mit verschiedenem Ergebnis. Erst danach wird jeder Takt von 320 Takten vor bis 319 Takte nach dem späteren Start dieses Paars geprüft. Die Suche setzt keine eindeutige oder monotone Schwelle voraus. Zu 1.920 Starts in den Fenstern kommen 24 verschiedene Suchpunkte außerhalb. Bei 260 ms + 65.000 Takten und 270 ms + 40.000 Takten wird nach dem Ermitteln der Belegung und vor dem Eintritt in den Planer ein Platz frei. Für die Rate zählt in beiden Fällen der ältere Wert.

Der [Prüfer](solo_block_phase_check.py) gleicht alle fünf Pakete und die 110 Lesezugriffe je Start mit dem V2-Strom und den Empfangsinterrupts ab. Über alle 1.944 Starts vergehen maximal 754 Takte vom Byteabschluss bis zum Lesen. Die Historie der letzten 100 Belegungsänderungen bestimmt die Belegung bei jedem untersuchten Zugriff. Mit festem Eintritt 4.345 bei X 4.876 und den Obergrenzen der vorherigen Zeilen werden die Raten, Plätze und Faktoren bis X 4.937 geprüft. N176 wird bei der Rechnung nur so weit zurück berücksichtigt, wie es die beiden geschützten Plätze erlauben. Die Buchungen, Salden, Pulsrichtungen und Vorhalte werden aus den Schreibzugriffen kontrolliert.

Bei 260 ms + 69.598 Takten endet die Aufzeichnung nach X 4.938 bereits 20 Takte nach Eintritt in die nächste Ratenübergabe. Diese Rate ist geprüft. Die zugehörige gesperrte Abfrage liegt außerhalb des Ausschnitts. Der Vergleich verlangt den offenen Timer1-Aufruf und das Ausbleiben weiterer E-Schreibzugriffe. Alle geprüften Entscheidungen liegen davor. Zehn Änderungen pro Seite der acht Wechsel werden verworfen. Die 400-ms-Kontrolle aller drei Serien stimmt bytegenau mit der früheren Fahrt überein.

## Wiederholung

Die [Pausenserie](solo_block_gap.md#wiederholung) einschließlich der dort angegebenen Werkzeuge und Eingaben vorbereiten. `p` ist ein neues Arbeitsverzeichnis. Die drei vollständigen Serien der [benachbarten Starts](solo_block_pair.py) liefern zusätzlich die Eingaben für die Prüfung bis M400. `PAIRS` für den Vergleich der ersten sechs Fahrten ist `$p/pairs`.

```sh
set -eu
mkdir "$p"
for kind in rate balance join
do
    pypy3 -B "$R/solo_block_phase.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/reference" "$p/$kind" "$kind"
done
python3 -B "$R/solo_block_phase_check.py" "$OBJDUMP" "$g/reference" "$g/reference-gap" "$p" "$out/booking.json"
for batch in pairs more last
do
    pypy3 -B "$R/solo_block_pair.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/reference" "$p/$batch" "--$batch"
done
```
