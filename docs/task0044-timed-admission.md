# Task0044 – G1-Aufnahme und Advance am 12.12.2026

**Stand vor B2.** [Aktueller Planer, neue Messungen und Reserven](task0044-mixed-supply.md)

**Entscheidung.** Die 40 Bewegungsplätze bleiben erhalten. Mit CU057, dem 0043-Abschluss und dem Ausbau von M3904 passen die vier lokalen Bilder. Die beiden UI-Änderungen von A schaffen auf RF2000 weitere 774 Byte Spielraum. Ich empfehle sie 0032 für die gemeinsame Integration. Der M360-Versuch ist in keinem Bild enthalten. Die endgültige Auswahl und Abnahme der gemeinsamen Firmware stehen aus.

## Was Worker B gefunden hat

Auf dem früheren RF1000-Baum `07bc81fb4f7391f954a019ca05494641461b31be` entfielen auf der geregelten L20-Geraden im Mittel 21.475 von 43.540 Vordergrundtakten je G1 auf die Vorbereitung. Bei eingeschalteter Nachschubregelung sanken die Täler der Abschlussrate auf der Geraden von 123 auf 31 und in der Mischung von 130 auf 87. Die Rückpulse änderten sich von 59 auf 14 bzw. von 93 auf 122. Bei L0 sanken die Täler von 127 auf 29 bzw. von 120 auf 77, jeweils ohne E-Rückpulse. Das sind die Werte des [ursprünglichen Versuchs](task0044-workers.md#worker-b).

Der [übernommene Test](https://github.com/Nibbels/Repetier-Firmware/commit/eeead6bffdec391c043b8df85d75b000da75ca42) bindet Timer1, E-Timer und Millisekundentakt an das gelinkte Programm. Zwei zusätzliche Kontrollen prüfen die tatsächliche Freigabe über der alten Ratengrenze und optional die **genau einmal** ausgeführte Division je G1. Der Test erkennt CALL und RCALL. Beim Zusammenführen mit #263 die beiden geprüften Layouts in [planner_foreground.py](../tools/task0032/planner_foreground.py) erhalten. Die 24 bzw. 23 Byte großen Objekte tragen den Flow-Wert an Offset 14 bzw. 13. Beide EEPROM-Replays für Advance und das stillgelegte Digit-CMP erhalten.

## Eine Division je G1

AVR GCC 7.3.0 mit LTO16 berechnete den einmal notierten Quotienten `float(F_CPU) / primarySteps` auf dem üblichen Kurzsegmentpfad zweimal. Die [Änderung 79a8f54f](https://github.com/Nibbels/Repetier-Firmware/commit/79a8f54f44080c71a697ca52e12ee53aea190935) berechnet ihn vor der Verzweigung für das angeforderte Intervall. Der positive Nenner steht bereits fest. Ausdruck, Binary32-Rundung, Host-Untergrenze, Achsenlimits, Advance und Jerk bleiben gleich. Ein zuvor beim Intervall verworfener Eingang kann nun die Division vor dem Abbruch ausführen.

- Auf dem gemeinsamen RF1000-Bild mit beiden UI-Änderungen fand die Kontrolle vor dem Umbau beim ersten G1 zweimal 464 Takte. In den beiden geregelten 1.000er-Folgen war die Division bei jedem G1 doppelt vorhanden. Der zweite Aufruf kostete insgesamt 466.286 bzw. 467.390 Takte. Nachher bestand in allen vier 1.000er-Läufen die Prüfung auf genau einen Aufruf je G1.
- Bei künstlich voller Queue im [Aufnahmetest](../tools/task0044/task0044-admission.py) mit 40 vorgelegten und 48 nachgeschobenen G1 sank bei L20 die Summe von 2.273.709 auf 2.250.123 Takte. Das spart 491,4 Takte je G1 oder 1,04 % in diesem Versuch. Das beobachtete Maximum sank von 50.049 auf 49.554 Takte. Bei L0 sank die Summe von 2.186.212 auf 2.162.626. Beide Varianten ergaben X 670 und E 45. Die Differenz umfasst auch die geänderte Codeanordnung.
- Auf dem 0044-Zweig bestanden die [26 gezielten Hostprogramme](task0044-queue-patch.md#reproduktion-und-offene-abnahme) sowie Advance, Sehnen und G1-Aktivität. Dies schließt die Prüfungen zu Host-Untergrenze, Direktbewegungen und Achsenlimits ein. Für den veränderten Planer wurden die zwei aktuellen Quellbindungen erneuert. Frühere Zeitnachweise behalten ihren ursprünglichen Geltungsbereich.

## Gekoppelte RF1000-Läufe bei L20

Der [Zeitversuch](../tools/task0044/task0044-timed-admission.py) verwendet 1.000 Binary-V2-G1 zu 22 Byte, davon 20 vorgelegt, Soll 60 mm/s und konstant 0,04 mm Filament je mm X. Auf der Geraden ist jeder Weg 0,05 mm lang. In der Mischung beträgt jeder 13. Weg 0,25 mm. Ein weiterer Rahmen liegt bereit, sobald der Vordergrund ihn abrufen kann. Bei voller Queue muss ein echter Bewegungsabgang Platz schaffen. Im Kontrollmodus `uncapped` liest die Vorbereitung die Schätzrate als null. Ausgewertet werden die mittleren 80 % des Weges für die Täler und die komplette Bewegung für die Schrittbilanz.

| Folge | Divisionen je G1 | Regelung | begrenzte G1 | mittlere mm/s | Täler der Abschlussrate | Täler aus STEP-Abständen | E vor / zurück | Takte im Vordergrund je G1 |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Gerade | 2 | an | 825 | 12,864 | 32 | 1.413 | 526 / 14 | 43.481 |
| Gerade | 1 | aus | 0 | 12,959 | 125 | 887 | 570 / 58 | 42.952 |
| Gerade | 1 | an | 814 | 12,967 | 35 | 1.396 | 525 / 13 | 43.113 |
| Mischung | 2 | an | 220 | 15,410 | 89 | 1.008 | 798 / 130 | 42.826 |
| Mischung | 1 | aus | 0 | 15,474 | 128 | 1.067 | 768 / 100 | 43.061 |
| Mischung | 1 | an | 221 | 15,542 | 89 | 993 | 786 / 118 | 42.336 |

Alle sechs Läufe endeten im Stillstand ohne ungeplantes Leerlaufen. Auf der Geraden wurden 7.619 X- und netto 512 E-Schritte ausgeführt, in der Mischung 9.935 und 668. Auf der ungeregelten Geraden gab der gelinkte Abschluss der E-Ausgabe den letzten gehaltenen Rückpuls aus. Die Zahl der Wendepunkte aus den STEP-Abständen erfasst auch IRQ-Schwankungen. Aus der ruhigeren Abschlussrate folgt keine Aussage über Druckbild oder Laufruhe am Gerät.

Bei 30 G1, zwölf vorgelegten Befehlen und 10 ms Pause nach G1 18 griff die Schätzung erstmals bei G1 11. G1 19 erreichte trotz des gespeicherten Werts 3.101 wieder die volle Grenze 9.142 Schritte/s. Bei G1 30 galt erneut eine Begrenzung auf 2.994. Mit eingefrorenem Schätzertakt griff die Regelung nie. Der kurze Lückentest bestand auch ohne die UI-Patches.

**Ausgangspunkt des [abgeschlossenen B2-Vergleichs](task0044-mixed-supply.md).** Bei 152,38 Schritten/mm verlässt das längere Segment mit 38 oder 39 Primärschritten den Schätzbereich von 2 bis 32. Die Schätzung beginnt danach neu. Ob genau diese Wechsel die zusätzlichen 18 Rückpulse verursachen, war die Frage des [Folgeversuchs](task0044-workers.md#worker-b2). Der Vergleich mit unveränderter Regelung vor und nach dem Umbau ergibt 130 auf 118. Die Zunahme von 100 auf 118 betrifft das Zuschalten der Regelung auf demselben neuen Bild. Eine korrekte Nettobilanz allein belegt weder E-Fristen noch den DMS-Kontext.

## Zusammensetzung und Speicher

Die Diagnose verwendet die Produktionsdateien unter Repetier aus [0044 bei 79a8f54f](https://github.com/Nibbels/Repetier-Firmware/commit/79a8f54f44080c71a697ca52e12ee53aea190935) mit den produktiven Änderungen ab `2f4d74d1` zu [#263 bei 3341f509](https://github.com/Nibbels/Repetier-Firmware/pull/263) und [#264 bei 9cac6965](https://github.com/Nibbels/Repetier-Firmware/pull/264). Letztere enthält den CU057-Stand von Main und den [einzelnen Ausbaucommit 8319c42c](https://github.com/Nibbels/Repetier-Firmware/commit/8319c42c). Die Tilt-Anzeige bleibt eine dokumentierte Idee. Der Produktionsbaum von Main ist bei `32db2e4a`, `04249528` und `3869865f` identisch.

**Abgleich nach der Übernahme von [#263](https://github.com/Nibbels/Repetier-Firmware/pull/263).** Aus Main `9503685f`, der noch offenen M3904-Änderung aus #264 bei `8af539a1` gegenüber `04249528` und dem 0044-Planer bei `ce2df920` gegenüber `2f4d74d1` ergeben sich unter Repetier erneut die unten genannten Bäume `c5374fb7` ohne und `7f9b41f5` mit beiden UI-Änderungen. Geprüft wurde die Identität aller Produktionsdateien. Die gemeinsame CI und die Abnahme bleiben bei 0032.

| Board | finales Flash ohne UI-Patches | Reserve ohne | finales Flash mit UI-Patches | Reserve mit | statisches SRAM |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246.284 | 7.412 | 245.682 | 8.014 | 5.457 |
| RF2000 | 253.618 | 78 | 252.844 | 852 | 5.600 |
| RF2000v2 | 253.580 | 116 | 252.804 | 892 | 5.620 |
| RF2000-X44 | 248.782 | 4.914 | 248.174 | 5.522 | 5.466 |

Alle Angaben in Byte. Finales Flash enthält 256 Byte Padding. Die Reserve ist der Abstand zum Bootloader bei 253.952 Byte abzüglich weiterer 256 Byte. Mit beiden UI-Patches spart die Divisionsänderung gegenüber dem sonst gleichen Bild auf jedem Board 30 Byte Flash bei gleichem statischem SRAM. Die rechnerisch verbleibenden 2.572 Byte auf v2 müssen auch Stack und verschachtelte Interrupts aufnehmen.

- Ohne UI-Patches ergibt sich der Repetier-Baum `c5374fb746ce7caab79bdf2cf2e4918d7f337712`. Die UI-Variante ergänzt die Änderungen von A an UiSettingIncrement.h und UiFormatting.cpp aus `01-02-ui.patch` in Task0044-Worker-A.zip, SHA-256 der Patchdatei `440bea7db6991310d2952e78b4a41e0a15e232d496bed91f13219084db5408bc`. Den zugehörigen Feldtest bei der Integration mitnehmen.
- Mit UI vor dem Umbau war der Baum `d86786b07ba92e3049ff084f157923da41faf3f4`, danach für die Langläufe `6f02e75353898eccf18b2078d328d14b5113bdf0`. RF1000-ELF SHA-256 vorher `2572b3641649f44f9231a98742798b323e9608c88391d93b764039fbe3f6ad2e`, nachher `e7ce0462dbaee9aa0a7a864f76d5aa5c0a63a10ee16fbe9af0acadd0d7e72332`. Der abschließende Kommentar ergibt Baum `7f9b41f59b9d60057cc87e2dc3a51492d0019685`. Der erneute Link erzeugte auf allen vier Boards jeweils bytegleiche Anwendungs-HEX. Auf RF1000 blieben beide 30er-Ergebnisse gleich.
- Beide abschließenden Vierersätze bestanden den [nativen Build](../tools/task0039-native-build.py) mit Arduino AVR GCC 7.3.0-atmel3.6.1-arduino7, Core 1.8.6, LTO16 und den [gelinkten Vorschautest](../tools/task0044/task0044-linked.py) mit Wiederholung. Für X7/8 E0/1 J12 beim Anhängen lagen jeweils 80 Beobachtungen zwischen 9.311 und 9.326 Takten, maximal 52 Takte maskiert. Diese Werte betreffen nur den untersuchten Abschnitt.

Sämtliche neuen Zahlen sind lokale Entwicklungsnachweise. UART-Leitungszeit, RX/TX-Interrupts, ADC, DMS, Heizdienste, PWM, Watchdog und reguläre Vordergrunddienste fehlen im Zeitversuch. Die gemeinsame Abnahme durch 0032 auf dem tatsächlich integrierten Stand, der Referenzvergleich und die Geräteerprobung bleiben offen.
