# 0032 H1 · Der erste E-Schritt bei unbekannter Richtung

**Empfehlung für RF2000-X44 auf [1b16d032](https://github.com/Nibbels/Repetier-Firmware/tree/1b16d0320fe91624862b47eaf07987b5c74c0f00) und [Arduino #2995](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52119778279/job/161161702338)**

Die bestehende Schwelle bei Advance beibehalten. Die Ausnahme „nur bei unbekannter Richtung sofort freigeben“ kann im Hostversuch schon bei 31 kurzen Linien **60 zusätzliche E-Pulse** auslösen. Bei monotoner Förderung kommt der erste Puls damit früher. Eine allgemeine Frist für die erste Flanke gewinnt man dadurch nicht.

Die [Entscheidung vom 20. Dezember](https://github.com/Nibbels/Repetier-Firmware/blob/1b16d0320fe91624862b47eaf07987b5c74c0f00/coordination/tasks/Task0032-point5.md) betrifft den einzelnen Richtungswechsel bei einer Sendepause. Für den hier geprüften Start empfiehlt sich dieselbe Behandlung des offenen Schritts. Die vorhandenen [Quelltests](https://github.com/Nibbels/Repetier-Firmware/blob/1b16d0320fe91624862b47eaf07987b5c74c0f00/tests/e-clock-owner.py) prüfen bereits beide Ausgangslagen. Die Firmware bleibt unverändert. Damit entstehen keine zusätzlichen Takte und kein zusätzlicher Speicherbedarf im Zielbild. Für die verworfene Variante liegt keine AVR-Kostenmessung vor.

## Was bedeutet die Lücke auf N15?

In den [vier bisherigen V2-Fahrten](solo_e_levels.md) führt N15 von X9,4 nach X0,2 mit E0,0125. Bei 280 E-Schritten/mm sind das 3,5 Schritte, gerundet vier. Vorhalt und ECMP sind hier null. Die vier Basisbuchungen erfolgen nach 0, 350, 701 und 1.051 von 1.402 X-Anstiegen. Bei den E-Anstiegen sind es 353, 354, 702 und 1.051. Die erste Buchung wartet 1.093.344 CPU-Takte oder 68,334 ms bei 16 MHz. Die ersten **2,317 mm X** vergehen ohne E-Flanke.

Zur Einordnung vergleicht der [Prüfer](solo_first.py) nach jeder X- und E-Flanke die Zahl M der ausgegebenen E-Schritte mit zwei geraden Sollverläufen. j zählt die bisherigen X-Anstiege. Bei beiden Vergleichen liegt das Minimum unmittelbar vor dem ersten E-Puls und das Maximum unmittelbar nach dem vierten.

| Bezug | Unterschied in E-Schritten | Minimum | Maximum |
|---|---|---:|---:|
| Ungerundetes G1-Ziel | M − 3,5 j / 1.402 | −0,88124 | +1,37625 |
| Ganzzahliges Linienziel | M − 4 j / 1.402 | −1,00713 | +1,00143 |

Die erste Lücke ist lang, weil diese Linie sehr wenig E pro X verlangt. Kurz vor dem ersten Puls sind bereits zwei ganze Schritte gebucht. Der absichtlich gehaltene Einzelschritt, der kurze Rückstand bis zur Bedienung beider Schritte und die Abweichung von einer geometrischen Geraden sind drei verschiedene Größen. Eine Grenze von einem Schritt für alle drei wäre falsch.

## Fünf neue V2-Fahrten

Der [AVR-Versuch](solo_first_routes.py) verwendet denselben Kaltstart mit X44 Auto, Messwerten, Mesh, Referenzfahrt und Anfahrt zu X9,4. Er verzweigt vor dem ersten Binärpaket. Ab N15 erhöht jede Linie X um 0,2 mm bei F240. Die absoluten E-Ziele stehen unten in Mikroschritten. Es folgen M400, M114 und Heizsollwert null. Advance ist eingeschaltet, das Intervall beträgt 36 Timer-Ticks. Vorhalt und ECMP bleiben null. Die Eingaben sind absichtlich ungünstige Richtungsfolgen.

Die beiden Pulszahlen geben jeweils den Stand vor dem ersten Aufruf von `drain()` und die Gesamtzahl an. M400 selbst beginnt schon während der Fahrt. Für #2995 stimmen die an den simulierten Pins gezählten Pulse in Zahl und Vorzeichenfolge mit dem unveränderten Hostlauf überein. Die Ausnahme wurde ausschließlich im Hostmodell geprüft.

| Absolute E-Ziele | Basisbuchungen | #2995 vor / gesamt | Ausnahme vor / gesamt | Beide netto nach M400 |
|---|---:|---:|---:|---:|
| +1, +2, …, +31 | 31 | 31 / 31 | 31 / 31 | +31 |
| −1, −2, …, −31 | 31 | 31 / 31 | 31 / 31 | −31 |
| 15-mal +1, 0 | 30 | 0 / 0 | 1 / 2 | 0 |
| +1, −1, …, +1 | 61 | 0 / 1 | 61 / 61 | +1 |
| −1, +1, …, −1 | 61 | 0 / 1 | 61 / 61 | −1 |

In beiden Wechselversuchen liegen 945 X-Anstiege vor dem einzigen E-Puls. Dieser kommt 5.447 bzw. 5.725 CPU-Takte nach dem ersten Aufruf von `drain()`. Jeder Wechsel von +1 auf −1 führt bei der Buchung über null. Die erste Forderung wird also mehrfach zurückgenommen und neu gestellt. Die letzte Buchung liegt 408.004 bzw. 408.343 Takte vor der Entleerung. Eine Zeitmessung ab der allerersten Buchung würde das Alter der letzten Forderung überschätzen.

Je Fahrt stimmen 784 Bytes, bei der kürzeren 762 Bytes, mit der Sendefolge überein. Der längste gemessene Abstand vom Empfang bis zum Registerlesen beträgt 948 Takte. Der Prüfer rekonstruiert Buchungsort und beide Bytes des Saldos aus Sollbewegungen und E-Flanken. Er vergleicht die Richtungssetzung, die Entleerung und die Zähler an den Befehlsgrenzen. Acht Gegenproben verändern je einen Empfang, eine Bestätigung, den Motorstand, eine Buchung, ein Vorhaltargument, einen Entleerungseintritt, die Richtung oder einen Puls. Alle acht werden erkannt.

## Warum die Mehrarbeit mit der Folge wächst

Für das anfängliche Halten ist kein Mindestabstand der Buchungen nötig. Der Timerkanal ist abgeschaltet, die Richtung unbekannt, Advance aktiv und die Bilanz null. Solange das Ziel einschließlich Vorhalt zwischen −1 und +1 bleibt, lässt [`startTimer()`](https://github.com/Nibbels/Repetier-Firmware/blob/1b16d0320fe91624862b47eaf07987b5c74c0f00/Repetier/HAL.cpp) den Kanal aus. Null braucht keinen Puls und bei ±1 verweigert [`canChangeDirection()`](https://github.com/Nibbels/Repetier-Firmware/blob/1b16d0320fe91624862b47eaf07987b5c74c0f00/Repetier/ExtrusionOutput.h) die Ausrichtung. Ohne Entleerung, Sperre oder Wechsel des Besitzers gilt das nach jeder weiteren solchen Buchung. Die offene Schrittzahl bleibt begrenzt, ihre Wartezeit kann unbegrenzt sein.

Für die **Pulszahl beider Varianten** nehmen wir zusätzlich einzelne Basisbuchungen von +1 oder −1 bei Vorhalt null und vollständige Timerbedienung dazwischen an. Die kumulierte Basisforderung S beginnt bei null. Bis zum ersten Erreichen von +2 oder −2 gilt Folgendes.

- Die Firmware hält M bei null. Der offene Saldo S − M bleibt zwischen −1 und +1.
- Die Ausnahme fährt zum ersten Wert ungleich null. Beim nächsten S = 0 bleibt der einzelne Gegenschritt offen. Kehrt S zum selben Vorzeichen zurück, verschwindet er. Beim anderen Vorzeichen sind dagegen zwei Schritte in Gegenrichtung fällig.
- Zählt R die Vorzeichenwechsel der von null verschiedenen S-Werte, hat die Ausnahme nach der ersten Buchung genau 1 + 2R Pulse ausgegeben. Ein Ausgleich bei S = ±1 kostet die Firmware einen Puls. Bei S = 0 braucht nur die Ausnahme noch einen Gegenpuls. Damit entstehen insgesamt 2R bzw. 2R + 2 zusätzliche Pulse. R hat ohne Begrenzung der Folgenlänge keine feste Obergrenze.
- Erreicht S zuerst ±2, kommt es aus ±1 gleichen Vorzeichens. Dann gibt die Firmware zwei Pulse aus und die Ausnahme einen. Nach vollständiger Bedienung stimmen Position, Richtung und Saldo überein. Die Mehrarbeit bis dahin beträgt 2R Pulse.

Der [C++-Versuch](solo_first.inc) verwendet den Registeradapter aus #2995 und kompiliert die tatsächlichen Ausgabefunktionen zweimal. Nur die temporäre zweite Kopie von `canChangeDirection()` lässt zusätzlich `!direction_` zu. Für beide Varianten mit und ohne Advance bestehen alle 65.536 Folgen von 16 Einzelbuchungen, zusammen 262.144 Fälle. Die Timerphasen wechseln zwischen den Folgen. Geprüft werden auch ein zurückgenommener Vorhalt, eine Drucksperre und die Rücknahme einer Forderung zwischen DIR und STEP. Hat die Ausnahme bereits DIR gesetzt, kann ein einzelner Gegenschritt auch vor dem allerersten STEP wieder beliebig lange liegen bleiben.

Der Vergleich isoliert die Ausgaberegel. Er übernimmt die Reihenfolge der Buchungen und wartet jeweils bis zum Abschalten des Timerkanals. Der kürzeste Abstand der fünf AVR-Fahrten von einer Buchung zur nächsten oder zur Entleerung beträgt 403.695 CPU-Takte. Ein verändertes AVR-Bild könnte andere Zeitpunkte und Vorhalte erzeugen. Das Ergebnis belegt weder eine allgemeine Altersgrenze noch eine mechanische Toleranz, sichtbare Druckqualität oder einen Abschluss von H1 für andere Verläufe.

## Wiederholung

Die [Eingaben und vier geprüften Beobachtungsspuren](solo_e_levels.md#wiederholung) weiterverwenden. [Archiv und ELF](solo_booking.py) sind über SHA-256 auf das Artefakt 17981639166 festgelegt. `CURRENT` ist der saubere Git-Checkout zu #2995. Die beiden neuen Prüfungen liefen mit PyPy 3.11 und CPython 3.12 mit aktiven Assertions sowie GCC 14.2 im C++11-Modus mit UBSan. Der Vergleich prüft die Quellstände, das Archiv und die ELF-Prüfsumme. Der Ausgabeordner muss neu sein.

```sh
set -eu
pypy3 -B "$R/solo_first_routes.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/first"
python3 -B "$R/solo_first.py" "$CURRENT" "$ARDUINO" "$out/first" \
    "$out/watch-0.json" "$out/watch-200.json" "$out/watch-275.json" "$out/watch-500.json"
```
