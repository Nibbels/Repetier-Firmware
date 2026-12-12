# Task0044 – Auswahl von Vorschau und Queue am 12.12.2026

**Ausgewählt sind zwei dekodierte Befehle und 40 physische Bewegungsplätze je Board.** Der [Planer mit dem abgenommenen SenseOffset aus Main](https://github.com/Nibbels/Repetier-Firmware/commit/5e2798e4dec3122d86f74b90adb9d9ac90201f89) und sein [zusätzlicher Aktivierungstest](https://github.com/Nibbels/Repetier-Firmware/commit/893791ee1d4b99622e19d8dc450e57f21da04267) liegen auf dem Arbeitszweig. Der gemeinsame Stand passt auf RF2000 und RF2000v2 noch nicht ins Flash. 0032 koordiniert die spätere Integration. [Offene Prüfungen und zwei getrennte Arbeitsaufträge](task0044-workers.md)

## Was der Drucker vorausplant

Die Firmware plant nur mit bereits vorbereiteten Bewegungen. Die beiden vordersten Plätze bleiben vor Änderungen geschützt. Jeder freigegebene Anschluss trägt eine Bremsgrenze, am offenen Ende gilt Stillstand. Ein neuer Zug kann diese Grenze rückwärts bis zur ersten unveränderten Grenze oder Barriere anheben. Die tatsächlich erreichte Geschwindigkeit und der Beschleunigungsrahmen bestimmen die Vorwärtsbewegung beim Ausführen. Damit kann eine längere Fortsetzung mehr Anlauf freigeben. Bleibt der Nachschub aus, reicht der schon geplante Weg zum Anhalten. Kleine Zwischenspitzen bei steigenden und fallenden Übergängen werden unterdrückt. Die eingestellten Beschleunigungs- und Jerk-Grenzen bleiben wirksam.

- [Queue](../Repetier/MoveQueue.cpp) und [Executor](../Repetier/StepExecutor.cpp) erhalten jede logische Bewegung. Zwei identische geeignete G1 können denselben Platz verwenden. Auch die zweite Ausführung beginnt mit eigener Schrittphase. Die maximale beobachtete Belegung mit identischen G1 betrug 79, bei der 0,05-mm-Folge 41. Für die Auslegung zählen 40 Plätze. Eine tiefere Befehls-FIFO würde keine weitere bereits berechnete Bremsstrecke liefern.
- Der [Planer](../Repetier/MotionPlanner.cpp) misst acht Aufnahmeintervalle für aufeinanderfolgende kurze XY-Befehle mit gleicher Hauptachse und 2 bis 32 Primärschritten. Ab 4 ms Fensterdauer berechnet er die Schrittrate und übernimmt nach dem ersten Wert jeweils ein Viertel der Abweichung. Für eine Belegung unter 14 bzw. über 26 Plätzen korrigiert er um −1/32 bzw. +1/32. Bei 32 oder mehr, leerer Queue, Achswechsel, abweichendem Bewegungsbereich oder einer Lücke über 8 ms fällt die Schätzung weg. Die Begrenzung greift vor Geschwindigkeitsprojektion und Advance. Diese Arbeitswerte sind anhand der unten beschriebenen Lastfälle ausgewählt. Es gibt keine zusätzliche Benutzereinstellung.
- Jerk begrenzt den Geschwindigkeitssprung. Advance erzeugt den geschwindigkeitsabhängigen Vorhalt für E. XYZ und E nutzen dieselbe Begrenzungsfunktion für den Sprung. Der Vorhalt bleibt separat. [L20 ist Werkseinstellung](task0044-advance.md), gültige gespeicherte Werte einschließlich L0 bleiben erhalten. L20 ist ein Ausgangswert für die Materialerprobung.
- Die Vorschau verlangt einen zulässigen Paarübergang und eine kompatible Hauptachse. Wechsel der gerundeten E-Maske zwischen 0 und 1 sind bei positiver Vorgabe unter den Geometrie-, Verstärkungs- und E-Jerk-Bedingungen zulässig. Wechselnde XY-Steigungen mit gleicher Hauptachse und Motorbelegung werden nur ohne wirksame Advance-Verstärkung und mit nachgewiesenem Achssprung bei maximaler Übergangsrate erweitert. Sonst bleibt der Paarübergang maßgeblich. Eine Ecke, Z-Änderung oder andere Barriere kann den nutzbaren Horizont begrenzen.
- Der [gespeicherte Bremsbeitrag](../Repetier/Motion.h) verwendet nach dem Schließen des Anschlusses den bisher für die Länge benötigten Platz. Die Freigabe und das Schreiben erfolgen in derselben kurzen, erneut geprüften Transaktion. Jeder Platz bleibt 65 Byte groß. Gegenüber 24 Plätzen kosten die zusätzlichen Plätze 1.040 Byte SRAM, die Nachschubschätzung weitere 11 Byte.

## Fahrverhalten bei begrenztem Nachschub

Der [Hostversuch](../research/task0044-lookahead/refill_replay.py) nutzt die Bewegungs- und E-Ausgabe der Firmware mit idealer Timerzeit. 1.000 Befehle à 0,05 mm auf X mit je 0,002 mm Filament, 152,38 X- und 256 E-Schritte/mm, L20. 20 Befehle liegen zu Beginn vor. Ein bereits dekodierter Befehl darf warten. Gemessen wird die Rate an 6.096 X-Flanken von 5 bis 45 mm. Ein Tal ist ein Wechsel von fallender zu steigender Geschwindigkeit, auch über ein Plateau. Die Zeit umfasst die komplette Folge. Die Ankunftszeiten sind vorgegeben. Parser, konkurrierende Dienste und ISR-Latenzen werden in diesem Versuch ausgeklammert.

| Nachschub bei Soll 60 mm/s | Ohne Regelung in mm/s | Mit Regelung in mm/s | Täler vorher → nachher | E-Rückpulse vorher → nachher | Dauer mit Regelung |
|---|---:|---:|---:|---:|---:|
| 1,10 ms/G1 | 42,558–49,803 | 44,855–46,299 | 400 → 20 | 3 → 3 | 1.118,043 ms |
| 1,85 ms/G1 | 8,794–57,508 | 24,301–27,471 | 236 → 31 | 31 → 3 | 1.850,100 ms |
| 3,20 ms/G1 | 6,438–45,892 | 12,548–15,842 | 179 → 43 | 53 → 2 | 3.189,604 ms |

Die Kontrolle schaltet in einer temporären Kopie allein die Verwendung der Schätzung in `prepareCheckedMove` aus. Bei 1,85 ms betrug die frühere Gesamtdauer 1.864,029 ms, bei 1,10 ms 1.110,836 ms. Die ruhigere Bewegung kann also etwas Zeit kosten. Alle dargestellten Fahrten enden bei 7.619 X- und netto 512 E-Schritten.

| Plätze | Innenbereich bei 0,50 ms/G1 und Soll 100 | Minimum bei drei Lücken von 32 ms und Soll 40 | Bremsfälle |
|---:|---:|---:|---:|
| 24 | 55,946–57,508 mm/s | 0 mm/s, drei Stopps | 5.544 |
| 32 | 65,809–67,141 mm/s | 6,983 mm/s | 7.656 |
| 40 | 74,373–75,555 mm/s | 39,999 mm/s, konstant | 9.768 |
| 48 | Nur Bremsprüfung und Geometrie | Kein Nachschubvergleich | 11.880 |

Die Pausen folgen bei 1,10 ms/G1 jeweils nach G1 256, 512 und 768. Bei drei Lücken von 120 ms laufen alle drei geprüften Queuegrößen dreimal leer und starten mit jeweils vier Aufwärmeinträgen neu. Von den drei getesteten Größen hält allein die 40er-Queue im 32-ms-Fall durchgehend das Soll. 40 mal 0,05 mm ergeben nominell 2 mm oder 50 ms bei 40 mm/s. Die geschützte Spitze, Bremsreserve und tatsächliche Geometrie bestimmen den nutzbaren Anteil. Weitere acht Plätze würden 520 Byte SRAM kosten. Der [Längenvergleich](task0044-advance.md) stützt 0,05 mm als Auslegungspunkt. Kürzere Wege bleiben zulässig.

## Advance, E und Schichtbeobachtung

Der [Geradentest](../tests/task0044-advance.py) benötigt bei Soll 60 mm/s und idealer Versorgung für L0, L20, alle ganzzahligen L24 bis L32, L35 und L40 jeweils 13.980.841 nominelle Takte. L20 erzeugt bis zu 12 Schritte Vorhalt und 24 Vorhaltänderungen. Bei 515 Vorwärts- und drei Rückpulsen bleiben 512 E-Schritte. 488 Befehle enthalten keinen E-Basisschritt. Die Projektion für Advance beseitigt das Pendeln durch abwechselnd sieben und acht X-Schritte auf dieser Geraden. Die Extrusionsrundung und ihr Rest bleiben erhalten.

Die [18 zusätzlichen Varianten](../tests/task0044-chords.py) erfassen auch die Richtung der E-Pulse. Bei 60 mm/s und L20 erzeugte eine ungeschützte Erweiterung auf einer Geraden mit Steigung 4/3 trotz korrekter Nettomenge 234 Rückpulse. Der ausgewählte Stand erzeugt zwei. Für einen Kreisbogen mit Radius 50 mm sind es zwölf bei L20 und 129 bei L32. Bei L20 bleibt auf diesem Bogen für 797 von 999 inneren Übergängen der Paarplaner zuständig. Damit ist weitere Verbesserung auf wechselnden Steigungen möglich. Keine Aussage über die reale Oberfläche.

Die zwei längsten dichten Ausschnitte aus dem [15-Dateien-Korpus](task0044-advance.md) wurden erneut mit dem vollständigen Host-Schrittausführer abgespielt. Unter 0,05 mm ergeben zehn Befehle mit L20 je nach eingehendem Rest von 0 oder 0,25 E-Schritten netto null oder einen E-Schritt. Unter 0,10 mm ergeben 69 Befehle in beiden Fällen 37 vorwärts und neun rückwärts, netto 28. Mit L32 sind es 17 bzw. 18 Rückpulse. Die isolierten Ausschnitte beginnen aus Ruhe und ersetzen keine komplette erste Schicht.

[Der neue Grenztest](../tests/task0044-grid.cpp) führt zwei identische positive Extrusionen im selben Platz aus. Eine vorbereitete Beobachtung bleibt bei nahtlosem Übergang auf dem gleichen ausgeführten Minimum einmal gültig. Eine Pause auf halber Strecke bremst genau zwischen den beiden Befehlen auf null, verwirft die Beobachtung und lässt nach Wiederanlauf den zweiten Basisschritt zu. Zwei lokale Gegenproben mit immer bzw. nie ausgeführtem Widerruf am Kopienwechsel scheitern gezielt. Der Test modelliert die Basisschritte und Beobachtungstransaktion. Ob bei häufigem E0 in einer realen ersten Schicht genug frische DMS-Messfenster entstehen, bleibt gemeinsam zu prüfen.

## Speicher und Rechenzeit

Lokale native Diagnose mit [GCC 7.3.0-atmel3.6.1-arduino7 und dem regulären Recovery-Link](../tools/task0039-native-build.py). [Abgenommenes Main](../coordination/tasks/Task0043-main-integration.md) ist die Referenz. Die erste gemeinsame Spalte ist der 0044-Firmwarebaum `7ba3d01c309fd913ce98fa85df10fa42b92e2ee5` auf Main 2f4d74d1. Die zweite setzt die identische 0044-Differenz unter Repetier auf [0043 ohne Digit-CMP](https://github.com/Nibbels/Repetier-Firmware/commit/5d05f4bee60d2d076552289b054efc0cb99b9cfe) auf, gleiches Produktionsverzeichnis wie [#263 bei 3341f509](https://github.com/Nibbels/Repetier-Firmware/pull/263). Dieser separate Diagnosebaum `07bc81fb4f7391f954a019ca05494641461b31be` enthält auch die Scanbereinigung. Die gemessene Differenz umfasst beide Änderungen. Die Entfernung bleibt bei 0043.

| Board | 0044 mit Main, Flash / SRAM in B | Mit 0043-Abschluss, Flash / SRAM in B | Fehlbetrag nach Abschluss mindestens |
|---|---:|---:|---:|
| RF1000 | 249.068 / 5.461 | 248.680 / 5.457 | 0 B |
| RF2000 | 256.040 / 5.602 | 255.676 / 5.600 | 2.236 B |
| RF2000v2 | 256.000 / 5.622 | 255.636 / 5.620 | 2.196 B |
| RF2000-X44 | 251.350 / 5.470 | 250.976 / 5.466 | 0 B |

RF1000 und X44 bestehen die lokalen nativen Builds mit Padding. RF2000 und v2 scheitern bereits an der Größenprüfung. Für diese beiden Boards steht die Probe vor Padding aus Text plus Daten in der Tabelle. SRAM enthält Daten, BSS und Noinit. 253.952 Byte bis zum Bootloader abzüglich der [beiden Reserven von je 256 Byte](../tools/task0034/verified-build.py) lassen vor weiterem Padding 253.440 Byte zu. Auf v2 bleiben nach dem 0043-Abschluss rechnerisch 2.572 Byte **vor** Stack und verschachtelten Interrupts. Der Stack des neuen Standes ist offen.

- Der [gelinkte Rückwärtslauf](../tests/task0044-linked.py) mit 40 Plätzen, wechselnd 7/8 X-Schritten, 0/1 E-Schritten und E-Jerk 12 benötigte bei 80 Aktualisierungen maximal beobachtete 9.326 Takte, 82 Byte zusätzlichen Stack und 52 Takte ununterbrochene Interruptsperre. Der Wert gilt für die isolierte Funktion einschließlich Rückkehr. Er wurde auf den vier lokal gebauten Planerbildern von [1c40e2bc](https://github.com/Nibbels/Repetier-Firmware/commit/1c40e2bc906c943106524720235afbf5b05a3b60) ohne den 0043-Import sowie auf RF1000 und X44 beider gemeinsamer Stände beobachtet. Beim früheren 24er-Aufbau sank derselbe Maximalwert nach dem Speichern des Bremsbeitrags von 10.149 auf 6.069 Takte.
- Die [vollständige G1-Aufnahme im Test](../tests/task0044-admission.py) verwendet nummerierte Binary-V2-Befehle mit X, E und F, 22 Byte ab RX-Ring. Auf 40 vorbereitete Einträge folgen 48 weitere Befehle bei künstlicher Freigabe des jeweils ältesten Platzes. L20 und Soll 60 mm/s benötigen auf RF1000 und X44 in beiden gemeinsamen Ständen 2.273.709 Takte für diese 48, im Mittel 47.369 und höchstens beobachtete 50.049 Takte pro G1. Der größte gemessene Vorschauanteil darin beträgt 7.187 Takte. Messbereiche überlappen sich. Die Maxima dürfen nicht addiert werden.
- Unter denselben Kosten entsprächen 16 MHz rein rechnerisch etwa 338 G1/s oder 16,9 mm/s bei dauerhaft 0,05 mm. Der Versuch hält die Queue voll und aktiviert dort die Nachschubbegrenzung nicht. Er enthält keine Leitungszeit, laufenden Motor-Interrupts, TX-Entleerung, periodischen Dienste oder Wartezeiten. Das ist weder eine garantierte Geschwindigkeit noch eine allgemeine Obergrenze. Ein realer Zustrom verändert die Belegung und die Rechenkosten. Für 40 mm/s wären 20.000 Takte je G1 für sämtliche Arbeit verfügbar.

## Prüfumfang und Übergabe

Der [bisherige 26er-Satz](task0044-queue-patch.md#reproduktion-und-offene-abnahme) einschließlich [20.000 Paaren und 320 Unterbrechungsvarianten](../tests/task0032-queue-junction.py) bestand auf beiden gemeinsamen Quellständen. Zusätzlich bestanden G1-Aktivität, Advance, Sehnen, Minimum-Laufzeit, Minimum-Reset, erstes Modell einschließlich zehn Negativkontrollen und EEPROM-Speicher. Mit dem 0043-Abschluss bestand auch der Live-P-Tastentest. Damit sind es 33 bzw. 34 gezielte Hostprogramme. Der separate Abschlussversuch enthält die EEPROM-Prüfungen zur Advance-Persistenz und zum ausgebauten Digit-CMP. Der [Tiefenversuch](../tests/task0044-depth.py) erfasst je Größe 1.475 Reihen von 0,01 bis 0,5 mm und über alle vier Größen 34.848 Bremsfälle. Der ergänzte Kopientest bestand erneut bei allen vier Tiefen und im 0043-Abschlussversuch mit 40 Plätzen.

Die verwendeten lokalen Build-IDs sind 9ebad8c7 für den eigenständigen Planer, 01c6c7f0 für 0044 mit Main und b1650e42 für den Abschlussversuch. Für die Wiederholung sind die verlinkten GitHub-Revisionen und die Firmwarebäume maßgeblich. Die 0044-Firmwarebäume blieben beim Sichern der Tests und Dokumentation unverändert. Die Angaben sind keine exakten GitHub-Actions-Läufe auf den späteren Commit-IDs.

Die lokalen Größenproben und Hostläufe sind Entwicklungsnachweise. Offen bleiben die beiden zu großen Images, die kombinierte Speicher- und Dienstreserve, E-Nachlauf und DMS-Fenster, der Vergleich gegen festgelegte Marlin- und Repetier-Revisionen sowie die Pflichtläufe auf dem tatsächlichen Integrationsstand. Keine Freigabe für Task0038, Gesamtqualifikation oder Gerätetest.
