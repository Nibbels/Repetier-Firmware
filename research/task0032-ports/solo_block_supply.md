# RF2000 Solo · Vergleich bei mehr als 31 belegten Plätzen

**Der kleinere Zuschlag kann auf dem AVR drei zusätzliche E-Rückpulse erzeugen.** Das geschieht bei durchgehendem Nachschub bis zur dritten Pause. Bei anderen Abständen entfallen zwei Rückpulse oder die Anzahl bleibt unverändert. Die Beobachtung gilt für die hier festgelegten fünf Paketfolgen bei F5880.

Der [Sender](solo_block_supply.py) ändert nur die ersten beiden Zusatzpausen der [gemischten Blöcke](solo_block_serial.md). Die Pausen vor G1 162 und 226 bleiben bei 150 ms. Je zwei Starts liegen zusätzlich wenigstens 2,5 ms auseinander. Für jede Folge stehen die Ergebnisse von #2995 links und die der [Variante mit halbiertem Zuschlag](solo_deep_supply.md) rechts. Die Geschwindigkeit umfasst die 4.868 X-Abstände von der letzten Flanke der ersten Bewegung bis zur letzten Flanke des Auftrags. Die vorangehenden 1.524 Schritte ab X10 sind ausgeschlossen.

| Pause vor G1 34 / 98 in ms | Erste abweichende Grenze | Raten dort in Schritten/s | G1 mit Zuschlag | X in mm/s | E-Rückpulse | Längste spätere E-Wartezeit in Takten |
|---|---:|---:|---:|---:|---:|---:|
| 0 / 0 | N49 | 5.464 / 5.160 | 44 / 61 | 21,8008 / 21,9728 | 8 / 11 | 64.394 / 64.394 |
| 150 / 0 | N118 | 5.726 / 5.408 | 42 / 42 | 20,7831 / 20,7778 | 18 / 16 | 106.049 / 89.149 |
| 0 / 150 | N49 | 5.464 / 5.160 | 44 / 45 | 20,7066 / 20,8412 | 13 / 13 | 64.394 / 111.077 |
| 75 / 75 | N57 | 4.592 / 4.337 | 43 / 44 | 20,5189 / 20,3516 | 11 / 11 | 64.606 / 64.606 |
| 150 / 100 | N129 | 3.913 / 3.696 | 29 / 29 | 20,1690 / 20,1872 | 13 / 13 | 64.606 / 64.606 |

Die erste Abweichung liegt immer bei 32 tatsächlich belegten Plätzen und derselben vorherigen Schätzung in beiden Programmen. Bei N49 sind das 4.857 Schritte/s. Ein Achtel ergibt abgerundet 607 zusätzliche Schritte/s, ein Sechzehntel 303. Die Maxima der Belegung vor Planung liegen je nach Verlauf bei 38 oder 39. In der wiederholten Kontrolle mit 150 / 150 ms bleiben es höchstens 31. Beide Kontrollen sind bytegleich zu den eigenen ursprünglichen F5880-Aufzeichnungen.

Der [Ratenprüfer](solo_block_supply_check.py) berechnet die Schätzung aus der Geometrie, den Zeitwerten der Messfenster und der Belegung neu. Er prüft für jede Bewegung die Grenze einschließlich des Mindestzeitanteils bei geringer Füllung. Bei gemeinsam genutzten Plätzen werden Schrittlänge, E-Menge, Verstärkung und gleiche Grenze geprüft. Je Fahrt werden sieben Fehler in der Ratenberechnung und sieben weitere in den Ein- und Ausgaben erkannt. Alle zehn Fahrten übertragen 5.737 Bytes, erreichen 734 Netto-E-Schritte ohne vorzeitiges Leerlaufen und passieren alle inneren Übergänge mit positiver Rate.

Bei 150 / 0 ms liegen in G1 160 und 161 fünf Rückpulse der Referenz bei den X-Zählern 4.906, 4.913, 4.925, 4.934 und 4.937. In der Variante sind es vier bei 4.914, 4.915, 4.926 und 4.935. Die 564. Grundbuchung selbst führt in beiden Programmen schon vor dem gesperrten Zugriff zu einem Puls. Der abweichende Verlauf betrifft deshalb mehr als den Einzelschritt aus der [lokalen Gegenprobe](solo_block_linked.md).

## Zeit bis zur zweiten Anforderung

Der [zweite Prüfer](solo_block_wait.py) verfolgt aus den vorzeichenbehafteten SRAM-Schreibzugriffen offene Schritte einzeln. Eine Gegenforderung nimmt die jüngste noch offene Anforderung zurück. Ein Puls erfüllt die älteste. Der Prüfer gleicht jeden Saldo mit der tatsächlichen Motorposition, den Grundbuchungen und dem Vorhalt ab. Den längsten später erfüllten Schritt prüft er zusätzlich an beiden Aufrufen von Timer0 COMPA, den Richtungswechseln und STEP-Flanken. Der allererste Puls des Auftrags bleibt gesondert.

Über 16 ursprüngliche Fahrten, die beiden [400-ms-Kontrollen](solo_block_gap.md) und die zehn neuen Fahrten ist das Maximum jedes Mal eine positive Grundbuchung bei negativer Motorrichtung. Je nach Fahrt entfallen 94,88 bis 98,41 % dieser Wartezeit auf die zweite Grundbuchung. Von ihr bis zur STEP-Flanke vergehen noch 3.126 bis 3.502 Takte. Je Aufzeichnung erkennt der Prüfer sechs Verfälschungen. Das sind beobachtete Zeiten für die jeweils längste später erfüllte Anforderung, keine allgemeine Bedienfrist.

- **F7260 mit den ursprünglichen Pausen.** N66, N67 und N68 enthalten acht, sieben und acht X-Schritte. Der übertragene absolute E-Wert von N67 entspricht 304,4999933 Schritten. Die gerundete Summe bleibt wie bei N66 auf 304. Erst N68 fordert den 305. Grundschritt. Zwischen den Buchungen liegen 15 X-Flanken und 195.639 Takte. Es folgen 344 Takte bis DIR und 2.809 bis STEP, insgesamt 198.792 Takte. Beide COMPA-Aufrufe beginnen zum jeweiligen Termin. Sieben bis zehn Plätze bleiben belegt.
- **150 / 0 ms.** Die längsten Anforderungen betreffen jeweils N177 und N178. In der Referenz ergeben sich 102.554 + 510 + 2.985 Takte, in der Variante 85.851 + 510 + 2.788 Takte.
- **0 / 150 ms.** Bei X-Zähler 3.840 setzt die Referenz die Grundbuchung nach 332 Takten um. Bei 3.847 dauert es 322 Takte. Die Variante nimmt die erste Anforderung nach 512 Takten mit dem Abbau des Vorhalts von drei auf zwei zurück. Bei 3.847 steht DIR noch auf Rücklauf. Erst die Buchung bei 3.855 erlaubt die Umkehr. Das ergibt 107.575 + 510 + 2.992 Takte. Die Gesamtzahl der Rückpulse ist in beiden Aufträgen gleich.

## Wiederholung

Die [acht ursprünglichen Fahrten je Bild](solo_block_serial.md#wiederholung) und die [Pausenserie](solo_block_gap.md#wiederholung) mit der dort angegebenen Umgebung vorbereiten. Alle Prüfungen benötigen aktive Assertions. Die beiden neuen Zielordner dürfen noch nicht existieren.

```sh
set -eu
for mode in reference half
do
    pypy3 -B "$R/solo_block_supply.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/$mode" "$g/$mode-supply"
done
python3 -B "$R/solo_block_supply_check.py" "$OBJDUMP" "$g/reference" "$g/half" "$g/reference-block" "$g/half-block" "$g/reference-supply" "$g/half-supply" "$out/booking.json"
for mode in reference half
do
    b="$g/$mode-supply"
    python3 -B "$R/solo_block_wait.py" "$g/$mode-block"/f*.json "$g/$mode-gap/wait400.json" "$b/full.json" "$b/last.json" "$b/early.json" "$b/middle.json" "$b/near.json"
done
```
