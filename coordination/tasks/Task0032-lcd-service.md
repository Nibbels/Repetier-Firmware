# Task0032 · LCD-Ausgabe und Temperaturmessung unter Last

**Entwicklungsstand vom 14. Dezember 2026.** [PR #279](https://github.com/Nibbels/Repetier-Firmware/pull/279) ist auf `ai-firmware-review` integriert. Gegenüber [PR #278](Task0032-rx-service.md) schließt der RF2000 bei 20.000 Kommentarbytes/s **54 von 66** Lastfällen ab, vorher 49. Alle bisherigen Erfolge bleiben erhalten. Bei 64 kurzen G1 steigt der Durchsatz bis zum letzten ACK um 1,59–4,75 %. Auf dem RF2000v2 sinkt die gemessene Zeit vom gemeldeten Ringverlust bis zum Terminalzustand im Überkreditversuch von 1,321 auf 0,207 ms.

**Offene Punkte.** Beim UART-Rahmenfehler unter Heizlast steigt diese Zeit von 8,640 auf 9,074 ms. Bei 64 kurzen G1 braucht die erste Seite auf dem RF2000 mit Advance 269 statt 100 ms. Bei 75 mm/s tritt in beiden Varianten der erste Verlust früher ein. Die 127 nutzbaren Empfangsplätze, 250.000 Baud, zwei Befehlsplätze, 40 Bewegungsplätze und beide 200-ms-Schutzfristen bleiben unverändert.

Alle Zeitangaben sind Beobachtungen am gelinkten AVR-Programm im Modell bei 16 MHz, soweit keine Berechnung genannt ist. Der Umfang umfasst die angegebenen Eingaben und Startphasen. Die gemeinsame Abnahme, Hardwareprüfung und Freigabe bleiben offen.

## Was sich ändert

- **Normale und Notfallanzeige.** Ein Besuch in `serviceDisplay()` überträgt höchstens eine DDRAM-Adresse oder ein Zeichen. Andere Aufgaben können die bisher blockierte Zeit nutzen. Die letzte fallende Enable-Flanke des zweiten Nibbles liegt vor dem Zeitstempel. Die nächste Ausgabe ist ab 324 µs gemessener Differenz zulässig. Bei 4 µs Zeitauflösung bleibt so selbst bei ungünstiger Abtastphase der bisherige Mindestabstand von 320 µs erhalten. Die Subtraktion erfolgt modulo 2³². Bei nicht auflösbaren Mehrfachüberläufen hält der Code auch kleine Rücksprünge bis 255 Timer0-Ticks zurück. Voraussetzung bleibt der laufende 16-MHz-Takt mit Timer0-Teiler 64.
- **Bedienung.** Spaltenzustand 0 fordert die Zeilenadresse an. Ab 1 bezeichnet er das nächste Zeichen. Ein Seitenwechsel kann dadurch sogar zwischen Adresse und erstem Zeichen den ausstehenden Text ersetzen. Eine Bestätigung wird erst nach dem letzten physischen Zeichen freigegeben. Bootauge, Reset, Glyphen und direkte Meldungen behalten ihre synchronen Wartefolgen. Auch deren letztes Byte erhält einen Zeitstempel. Der GPIO-Beobachter prüft weiterhin beide Nibbles, alle Bits, die gemeinsamen Portzugriffe und mindestens 5.120 Takte vom vorigen Abfall bis zum nächsten Anstieg. Die RS-Schreibstelle liegt jetzt bei Offset 0x12.
- **Temperaturmessung.** Eine gemeinsame Funktion sucht in der Kennlinie binär die erste ADC-Stützstelle mit einem strikt größeren Rohwert. Zeile 1 ist die erste mögliche Obergrenze. Damit bleiben Extrapolation am unteren Ende, Gleichheit an den Stützstellen und Begrenzung am oberen Ende erhalten. Für die zwölf Tabellen mit 19 bis 103 Zeilen genügen höchstens sieben Vergleiche. Das ist eine rechnerische Suchgrenze. Die Float-Interpolation, die Kalibrierung, die ADC-Freigabe, PID und Fehlerbehandlung bleiben erhalten.
- **Hosttests.** Die Prüfsummen für 256 Sensor-IDs × 4.096 ADC-Werte stimmen für beide Kalibrierungen mit den eingefrorenen Referenzen überein. Je Messwert werden Diagnose und Reglerzugriff verglichen. Dazu kommen veraltete Messungen, die strikte Sortierung jeder Kennlinie, 609 Reglerfälle, 16×4 und 20×4, alle vier Abtastphasen, Zählerüberlauf, Glyphenwechsel, Menüwechsel zwischen Bytes und physische Bestätigung. Die Temperaturkurven bleiben im Flash. Die vier zusätzlichen SRAM-Bytes gehören dem LCD-Zeitstempel.

## Warum der erste Prüfstand verworfen wurde

Beim [reinen LCD-Umbau](https://github.com/Nibbels/Repetier-Firmware/commit/3a9317f5ae86f34f6d936af1411897e1a0aca366) traten zwei getrennte Probleme auf.

1. **Echter Verlust.** Ohne Advance bei 44 mm/s gingen bei Startversatz 0 und 640 erstmals Bytes verloren. Der erste Verlust lag 7.859.872 bzw. 7.851.064 Takte nach Beginn des Kommentarstroms. Die beiden anderen Startphasen erreichten 125 bzw. 127 Byte Rückstand und schlossen ab. Diese vier Läufe wurden auf dem Originalarchiv des fehlgeschlagenen Testmerges separat nachgespielt. Sie begründen die zusätzliche Arbeit an der Dauer der Temperaturregelung.
2. **Fehler im Mesh-Test.** Alle vier Boards erreichten im 250-ms-Test einen weiteren Druckauswertungsaufruf. Die bisherige Prüfung setzte eine einzige Verwendung der ersten DMS-Veröffentlichung voraus. Im reproduzierten RF2000-Fall wertete die Firmware denselben noch gültigen Wert von −1.234 bei rund 151 und 204 ms aus. Das ergibt zwei zeitlich getrennte Einträge mit Summe −2.468 aus **einer** Messung. Der korrigierte Test verlangt beim zweiten Eintrag genau den dritten und vierten Aufruf im Zeitfenster, dieselbe Veröffentlichung, korrekten Abstand, das vorherige Fenster, die neue Summe und den tatsächlichen Zählerschreibzugriff. Er prüft bei aktiver Kompensation zusätzlich den Filterzustand. Die Produktionslogik für Druck und Stopp blieb unverändert. Eine gesonderte Bewertung, ob jede Druckentscheidung mehrere unabhängige Wandlungen verlangen soll, bleibt offen.

## CPU-Zeit und sichtbare Anzeige

Der Beobachter vergleicht die 101 beidseits vollständigen Paare der gemeinsamen Matrix. Für jede erste vollständige Seite prüft er die Zeilenadressen, alle Zeichenübertragungen und die Enable-Flanken. Pro Aufruf werden jetzt höchstens ein Byte übertragen, vorher bis zu fünf. Die erste Seite enthält beim RF1000 68 Übertragungen und bei den 20-spaltigen Geräten 84. Die kleinste gemessene Pause zwischen zwei Bytes liegt bei 5.499 → 5.560 Takten. Gefordert sind 5.120 Takte.

**Die erste Seite braucht 87,47–88,13 % weniger Vordergrundzeit.** Gezählt wird die Ausführungszeit von `serviceDisplay()` einschließlich der Aufrufe ohne Ausgabe bis zum Ende des Aufrufs mit dem letzten Zeichen. Die längste gemessene Dauer eines einzelnen Aufrufs einschließlich Interrupts sinkt über die 101 Paare von 64.167 auf 12.470 Takte oder 4,010 auf 0,779 ms. Das gilt für die hier ausgeführten Aktualisierungen. Ein Controller-Reset und das Schreiben von Glyphen haben eigene Wartefolgen.

Die sichtbare Dauer hängt auch davon ab, wann die Hauptschleife wieder zur Anzeige kommt. In 91 von 101 Paaren ist die erste Seite früher vollständig. Bei zwei RF1000-Empfangsläufen mit 10 mm/s dauert sie rund 2,8 ms länger. Die größten Verzögerungen betreffen alle acht Folgen mit 64 kurzen G1. Die Zeiten der Tabelle laufen ab Simulationsstart bis zur letzten fallenden Enable-Flanke der ersten Seite. Sie messen keine Tastenlatenz.

| RF2000 mit 20 ms Advance, Startversatz null | Erster vollständiger Bildschirm vorher → jetzt, ms | LCD-Vordergrundzeit vorher → jetzt, Takte |
|---|---:|---:|
| 64 kurze G1, 40 mm/s Solltempo | 100,409 → 269,087 | 460.539 → 54.651 |
| Sechs G1 und Kommentarstrom, 30 mm/s | 63,466 → 55,832 | 460.539 → 54.656 |
| Sechs G1, 150 mm/s | 64,556 → 56,892 | 460.539 → 54.651 |

Die erste Übertragung der kurzen RF2000-Folge beginnt schon nach 0,697 → 0,706 ms. Die Verzögerung entsteht beim Verteilen der 84 Übertragungen auf einzelne Besuche. Insbesondere die Anzeige einer Bestätigungsseite unter fortlaufender Befehlslast bleibt auf Hardware zu prüfen. Das Freigabekriterium für die Bestätigung bleibt das letzte ausgegebene Zeichen.

Über alle 101 Paare sind Sensorzuordnung, Rohwert 2.048, Ist- und Sollwerte der Regler gleich. Die höchste gemessene Vordergrundzeit eines Temperaturdurchlaufs sinkt von 27.799 auf 24.687 Takte. Das ist eine Messung bei einem festen ADC-Wert. Für andere Werte belegt der vollständige Hostvergleich die Gleichheit der Ergebnisse, keine universelle Zeitersparnis.

## 20.000 Kommentarbytes pro Sekunde

Der unveränderte [RF2000-Versuch](Task0032-rx-service.md#20000-bytes-bei-laufender-bewegung) beginnt mit sechs binären G1. Während der Bewegung folgen ab 122 ms insgesamt 10.000 ASCII-Kommentarbytes für 500 ms. Je vier Bytes im 250.000-Baud-Raster beginnen alle 3.200 Takte. Zu den 30 Grundfällen kommen 36 verschobene Startzeiten der G1 hinzu. Bei vier Phasen sind es 0, 640, 4.096 und 16.000 Takte. Die Kommentarbytes bleiben zeitlich unverändert. Die Auswertung endet beim ersten Verlustflag oder nach vollständiger Abarbeitung.

| Solltempo in mm/s | 20 ms Advance, vollständig vorher → jetzt | Ohne Advance, vollständig vorher → jetzt |
|---|---:|---:|
| 30, 32, 34, 35, 36 | 5/5 → 5/5 | 5/5 → 5/5 |
| 37, 38 | 8/8 → 8/8 | 2/2 → 2/2 |
| 39 | 1/1 → 1/1 | 4/4 → 4/4 |
| 40 | 4/4 → 4/4 | 4/4 → 4/4 |
| 41 | 0/4 → 4/4 | 1/1 → 1/1 |
| 42 | 0/4 → 0/4 | 4/4 → 4/4 |
| 44 | 0/4 → 0/4 | 3/4 → 4/4 |
| 50 | 4/4 → 4/4 | 4/4 → 4/4 |
| 60 und 75 | 0/2 → 0/2 | 0/2 → 0/2 |

Alle 49 bisherigen Erfolge bleiben erhalten. Bei 41 mm/s mit Advance gelingen alle vier Phasen. Ohne Advance bei 44 mm/s gelingt auch der bisher fehlende Versatz von 16.000 Takten. Von den zwölf weiter betroffenen Verläufen tritt der erste Verlust zehnmal später ein. Bei 75 mm/s tritt er ohne Advance um 44.801 Takte oder 2,800 ms früher ein, mit Advance um 121 Takte oder 7,56 µs. Die [bereits beobachtete Abhängigkeit von der Timer1-Periode](Task0032-rx-service.md#warum-50-mms-hier-besser-abschneiden-als-41-mms) bleibt relevant. Aus den Erfolgen bei 50 mm/s folgt keine sichere Höchstgeschwindigkeit.

### Wann der Empfänger zurückfällt

Der Rückstand zählt aus dem USART gelesene Bytes bis zur Veröffentlichung des Lesepunkts im Vordergrund. 128 bedeutet 127 nutzbare Plätze und ein verlorenes Byte. Das Messfenster reicht vom letzten leeren Rückstand bis zum ersten Maximum oder Verlust. Die Pause ist der längste Abschnitt ohne Leseaufruf in diesem Fenster. Die Tabelle gilt für den RF2000 bei Startversatz null und 20 ms Advance. Die Dauer der Pause enthält Interrupts. Die Temperaturspalte enthält nur die zugehörigen Vordergrundtakte innerhalb dieser Pause, bei Abbruch gegebenenfalls nur einen Teil des Aufrufs.

| Soll mm/s | Pause vorher → jetzt, CPU-Takte | Temperatur vorher → jetzt, CPU-Takte | Rückstand zu Beginn und Ende der neuen Pause | Höchster Rückstand vorher → jetzt |
|---|---:|---:|---:|---:|
| 41 | 99.152 → 86.087 | 26.328 → 24.629 | 4 → 112 | 128 → 115 |
| 42 | 99.344 → 95.048 | 26.345 → 24.687 | 3 → 122 | 128 → 128 |
| 44 | 98.863 → 93.369 | 25.285 → 24.683 | 3 → 120 | 128 → 128 |

- Bei 42 und 44 mm/s gelang zuvor im letzten Belegungsfenster keine Übernahme. Jetzt kann der Empfänger nach der Temperaturregelung jeweils 127 Bytes lesen. Bei der letzten Veröffentlichung des Lesepunkts stehen bereits wieder 90 bzw. 86 Bytes aus. Bis zum Verlust vergehen weitere 30.588 bzw. 33.268 Takte. Der LCD-Dienst beansprucht im gesamten letzten Belegungsfenster jeweils 79 Vordergrundtakte. Entscheidend für die nächste Untersuchung ist, wie früh nach Verbrauch des Lesebudgets der nächste Dienst möglich ist.
- Bei 60 und 75 mm/s entfällt in beiden Ständen im gesamten letzten Belegungsfenster jeder Temperaturaufruf. Mit Advance belegt Timer1 einschließlich verschachtelter Interrupts jetzt 165.004 von 203.159 bzw. 167.043 von 202.902 Takten. In beiden Fällen werden im Fenster 127 Bytes übernommen. Die zeitweilige Lücke bei mittlerer Schrittrate und die anhaltend knappe Rechenzeit bei hoher Last sind getrennt zu bewerten.
- In den acht langen 30-mm/s-Läufen über alle Boards sinkt der Spitzenrückstand von jeweils 90 auf 72–77 Bytes. Die fünf Leseaufrufe vor der Tastenabfrage nach abgeschlossener Temperaturregelung bleiben je Lauf erhalten. Alle 18 Empfangsfenster wurden separat geprüft. Der Prüfer erkennt die 18 Änderungen an den sechs Verlustprotokollen.

## 64 kurze G1 mit Hostkredit

Jeder Lauf enthält 64 binäre G1 mit je 18 Bytes bei 40 mm/s Solltempo. Der Sender darf 127 unbestätigte Bytes vorhalten. Die Tabelle zeigt das Eingabevolumen in Byte/s bis zum letzten ACK. Der RF2000 mit Advance bestätigt **2,30 %** mehr Bytes pro Sekunde. Die mittlere X-Schrittrate vom ersten bis zum letzten Schritt steigt in diesem Fall um **17,69 %**.

| Board | 20 ms Advance, vorher → jetzt | Ohne Advance, vorher → jetzt | E-Rückpulse mit Advance |
|---|---:|---:|---:|
| RF1000 | 4.521,8 → 4.593,5 | 4.609,5 → 4.683,9 | 9 → 9 |
| RF2000 | 4.382,6 → 4.483,3 | 4.415,2 → 4.589,0 | 8 → 9 |
| RF2000v2 | 4.385,0 → 4.541,4 | 4.416,8 → 4.626,6 | 8 → 9 |
| RF2000-X44 | 4.403,0 → 4.537,0 | 4.436,9 → 4.643,1 | 9 → 9 |

Alle acht Läufe gewinnen beim ACK-Durchsatz 1,59–4,75 % und bis zur Befehlsausführung 1,47–4,56 %. Sie enden ohne Zwischenstopp mit 512 X-Schritten, 128 E-Nettoschritten und vollständig abgearbeitetem Advance. Ohne Advance gibt es keine E-Rückpulse. Die höchste Belegung der Bewegungswarteschlange sinkt von 19–20 auf 18–19. Der höchste Empfangsrückstand beträgt in beiden Reihen 126 Bytes.

**Aufteilung der Rechenzeit am RF2000 mit Advance.** Bis zum letzten ACK sinkt der LCD-Anteil im Vordergrund von 417.307 auf 41.482 Takte. Gleichzeitig steigen die Interruptkosten von 1.112.369 auf 1.249.275 Takte. Die X-Rate über die gesamte Bewegung steigt von 1.413,1 auf 1.663,1 Schritte/s. Zwischen den X-Quartilen sind es 1.521,9 → 1.952,4 Schritte/s. Die neue zeitliche Verteilung des Nachschubs ändert die Planung.

Alle 64 vollständigen Befehlsausführungen zusammen belegen 1.943.973 → 2.090.420 Vordergrundtakte. Diese Messung reicht über das letzte ACK hinaus. Von 146.447 zusätzlichen Takten entfallen 141.844 auf `updateLookahead` ohne separat erfasste Unteraufrufe. Die eigenen Takte von `prepareCheckedMove` ändern sich von 595.808 auf 596.685. Die Aufrufe für die Zielschritte belegen weiter 279.374 Takte.

**Die 20.000 Byte/s sind bei diesen kurzen G1 weiterhin offen.** Bei 16 MHz bleiben rechnerisch 14.400 CPU-Takte pro 18-Byte-Befehl für alle Aufgaben. Allein die Ausführung braucht hier im Mittel 32.663 Takte. Das ist eine Messung für diese Folge. Ein größerer Empfangspuffer könnte diesen dauerhaften Fehlbetrag lediglich zeitweise aufnehmen.

### Gleichzeitiger UART-Zugriff

Beim RF2000 ohne Advance fällt bei Takt 3.474.048 das Sendeende mit einem Schreibzugriff bei leerem Sendepuffer zusammen. Beide Ereignisreihenfolgen wurden vollständig ausgeführt. Nur ACK 55 verschiebt sich um 64 Takte, ein Aufruf zu Zeile 55 um 61 Takte. Eine steigende X-Flanke der Generation 24 verschiebt sich von 3.482.399 auf 3.482.482. Die fallende Flanke bleibt bei 3.482.656. Daraus ergeben sich 257 bzw. 174 Takte HIGH. Die übrigen X/Y/Z-Flanken, Schrittperioden, E-Daten und LCD-Ausgaben stimmen überein. Der Prüfer fordert beide Folgen und verwirft auch für die zweite 13 veränderte Resultate.

## Bewegung und Heizüberwachung

Die gemeinsame Matrix umfasst pro Stand 108 Läufe. Die 30 Grundfälle der RX-Reihe sind darin enthalten, einschließlich der beiden Wiederholungen bei 30 mm/s. 101 → 102 enden vollständig. Die übrigen sechs Fälle im neuen Stand enden am ersten gemeldeten Ringverlust. Kein Lauf endet durch einen unerwarteten Fortschrittsfehler. Der Prüfer kontrolliert im neuen Stand 256.588 innere Schrittintervalle und verwirft 730 veränderte Ergebnisse und 612 Änderungen der Timerprotokolle, jeweils ohne die zweite UART-Reihenfolge.

Bei den 101 beidseits vollständigen Paaren stimmen Eingabedaten, Generation, Geometrie, Hauptachse, Beschleunigung, Advance-Faktor und Endpositionen einschließlich Nettoextrusion überein. Von 254.688 Schritten haben 248.868 die gleiche Periode und 248.820 stimmen auch in allen weiteren verglichenen Zeit- und Energiedaten überein. In 46 Paaren bleiben sämtliche untersuchten Plan- und Schrittdaten gleich. Bei acht kurzen Folgen und acht weiteren RX-Läufen ändern sich die geplanten Raten. Bei den übrigen 39 Paaren mit Änderungen wird die DMS-Korrektur bei gleichen Plandaten an anderen Schrittgrenzen sichtbar.

Der RF2000 mit 20 ms Advance absolviert bei 150 mm/s Solltempo auf beiden Ständen alle zwölf Startphasen. Die mittlere X-Rate zwischen den Quartilen beträgt 7.816,23 → 7.815,49 Schritte/s und über den gesamten Weg 6.789,37 → 6.787,73 Schritte/s. Der Vordergrundanteil in der mittleren Hälfte steigt über alle zwölf Fenster zusammen von 3,45 auf 3,46 %. Die kleinste gemessene Fortschrittsreserve bis zur alten Timer5-Frist abzüglich vier Timer-Ticks beträgt 690.749 → 788.643 CPU-Takte oder **43,172 → 49,290 ms**. Bezugspunkt ist der Schreibzugriff auf die nächste Frist. Die kürzeste gemessene Reserve der separaten Heizfreigabe nach Abzug von vier Ticks über die vollständigen beheizten Matrixläufe steigt von 4.375 auf 4.629 Timer-Ticks.

**Erzwungener Stillstand.** In acht zusätzlichen Versuchen je Stand bei 75 und 150 mm/s mit Advance auf den vier Boards schaltet der simulierte Heizerausgang jedes Mal ab. Zwischen Ablauf der Fortschrittsfrist und LOW vergehen 0,109–32,488 → 0,365–32,589 ms. Alle 56 Veränderungen der neuen Stillstandsprotokolle werden verworfen. Die [Abhängigkeit von der PWM-Phase](Task0032-timer1-service.md#einfluss-der-pwm-phase) bleibt Teil der Sicherheitsabnahme. Die Versuchsextreme sind keine allgemeine Abschaltgrenze.

## Gemischte Extrusion

Die [separate Extrusionsreihe](Task0032-xe-ratios.md) umfasst 16 Paare mit je 128 G1, wechselnden E-Verhältnissen und gleichmäßigem oder gebündeltem Nachschub. Alle 128 ACKs, 2.304 Eingangsbytes, Stopppositionen, die Spitzenbelegung von 40 Bewegungsplätzen und 288 E-Nettoschritte bleiben erhalten. Am Ende sind keine E-Schritte und kein Advance offen. Die acht Läufe mit Advance ergeben auf beiden Ständen jeweils 116 E-Rückpulse. Der höchste ausstehende E-Betrag bleibt bei 18 Schritten.

Die Länge des ACK-Fensters ändert sich bei gleichmäßigem Nachschub um −0,053 bis +0,057 % und bei gebündelter Ankunft um −0,046 bis +0,046 %. Der gemessene IRQ-Anteil während der Fahrten liegt bei 24,13–26,58 → 24,13–26,57 %. Die früher beobachtete Kollision auf dem RF2000v2 gehört zu #2883. Auf den Images #2886 und #2889 liegt hier pro Fall eine Ereignisfolge vor. Der Paarvergleich bindet alle 32 unabhängigen Prüfprotokolle an die jeweilige Aufzeichnung. Je Stand werden 384 Änderungen verworfen.

## Fehlerreaktion auf dem RF2000v2

Die [beiden eingefrorenen Abläufe](Task0032-transport-cut.md) beginnen mit laufender Bewegung. Gemessen wird vom gesetzten Verlustflag bis zur Veröffentlichung des Terminalzustands. STEP zählt steigende Flanken in diesem Intervall. Alle Zeiten in der Tabelle sind CPU-Takte.

| Belastung | Vordergrund | Interrupts | Gesamt | STEP X / E0 | Terminal bis Ende der geschützten Abschaltung |
|---|---:|---:|---:|---:|---:|
| Überkredit vorher | 5.202 | 15.941 | 21.143 | 5 / 7 | 717 |
| Überkredit jetzt | 917 | 2.397 | 3.314 | 1 / 1 | 717 |
| Rahmenfehler bei Heizlast vorher | 66.519 | 71.725 | 138.244 | 34 / 47 | 729 |
| Rahmenfehler bei Heizlast jetzt | 69.034 | 76.150 | 145.184 | 36 / 49 | 729 |

**Überkredit.** Die Reaktionszeit sinkt von 1,321 auf 0,207 ms. Beim selben Sendeplan verschiebt sich der erste Kreditverstoß von Zeile 15 auf 21. Bis dahin sind acht statt zwei Bestätigungen eingetroffen. Der erste Ringverlust betrifft Byte-ID 207 statt 147. Er trifft den Vordergrund jetzt bei der Prüfung der thermischen Voraussetzungen für SenseOffset. Auf dem Weg zur Fehlerabfrage wird noch ein LCD-Byte übertragen. Die zuvor beobachteten 4.850 Takte in der Warteschleife entfallen. Wegen der unterschiedlichen Eintrittsstellen lässt sich der gesamte Unterschied keiner einzelnen Funktion zuordnen.

**Heizlast.** Der UART-Rahmenfehler kommt bei einer laufenden externen EEPROM-Operation zum selben Drahtzeitpunkt. Die Dauer bis zum Terminalzustand steigt um 6.940 Takte oder 0,434 ms. Hotend 0 liegt jeweils 230 Takte nach dem Terminalzustand auf LOW. Vom Fehlerflag bis LOW ergeben sich 138.474 → 145.414 Takte, entsprechend 8,655 → 9,088 ms. Die beiden Verläufe unterscheiden sich vor der Abschaltung auch um zwei zusätzliche X- und zwei zusätzliche E0-Flanken. Der längere Weg bis zur Fehlerübernahme bleibt offen. Der eigentliche Abschaltabschnitt ist gleich lang.

In beiden Paaren erfolgt nach dem Verlust keine weitere Übernahme eines RX-Bytes. Ab dem Terminalzustand tritt bis einschließlich Rückkehr des nächsten Timer1-Interrupts keine weitere STEP-Flanke auf. Der Beobachter prüft 148 Quellbindungen vor und nach jedem Lauf und die bytegleiche Übernahme des ursprünglichen CI-Protokolls. Alle 24 Veränderungen am Paarvergleich werden abgewiesen. Die Messungen betreffen vorbereitete Zustände und diese Eintrittsphasen. Sie liefern keine allgemeine Reaktionsgrenze.

**Zeitpunkt für eine frühere Fehlerprüfung.** Die beiden Zeitspuren zeigen, wo die Verzögerung entsteht. Nach dem gesetzten Fehlerflag ruft `EepromZones::AvrDevice::service()` die M112-Vorschau 12 → 13 Mal auf. Der erste Aufruf kommt nach 9.743 → 9.598 Takten. Die Vorschau führt bei leerem Ring oder gestörtem Transport keine allgemeine Transportabschaltung aus. Im neuen Lauf folgen auf den letzten Aufruf bei Takt 129.156 zuerst `ZOffset::publish` bei 140.640 und dann `serviceTransportFailure` bei 145.022. Der erste beobachtete Eintritt in `GCodeInput::transportFailed` liegt bei 145.055. Vom Eintritt in die Fehlerbehandlung bis zum Terminalzustand vergehen in beiden Fällen 162 Takte. Je acht Takte ohne eigene ELF-Symbolgröße sind in der Vordergrundsumme enthalten.

**Frühere Rückkehr während der Bereitschaftsabfrage.** Der [erweiterte Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/5be9007a29f99137c1dd18fee74b1222f2140cd4/tests/task0032-transport-pair.py) ordnet die Aufrufe zusätzlich den TWI-Vorgängen zu. Vor dem Fehler sind die beiden Adressbytes und die 18 Bytes des Profilkopfs bereits gesendet. Der STOP ist abgeschlossen. Beide Fehlerflags fallen in eine Lücke zwischen zwei Bereitschaftsabfragen des EEPROMs. Der erste beobachtete Rückweg aus `serviceStrainGauge` über `EEPROM::serviceMeshIO` liegt 2.425 → 2.042 Takte nach dem Flag, die nächste Abfrage startet bei 2.582 → 2.199 Takten. Im neuen Fall bedeutet das **0,128 ms bis zur Rückkehr**. Die interne Programmierung kann bei freiem Bus noch laufen.

Die erste spätere M112-Vorschau liegt in beiden Versionen 75 Takte vor dem Ende eines STOP-Signals. Erst die zweite liegt wieder zwischen zwei abgeschlossenen Buszugriffen. Der gelesene Profilkopf stimmt in beiden Fällen mit allen 18 gesendeten Datenbytes überein. Das Offset wird erst danach im RAM veröffentlicht. Die 0,128 ms kennzeichnen eine beobachtete Gelegenheit zur Prüfung, keine zugesagte Abschaltzeit. Andere Phasen können mitten in einen Zugriff fallen.

Für den nächsten Versuch ist die Rückkehr aus dem eingeschränkten EEPROM-Dienst zu prüfen. Die bestehende vollständige Abschaltung setzt einen sicheren äußeren Aufrufpunkt voraus. Ein Aufruf aus einem verschachtelten Schreibvorgang braucht daher einen eigenen Nachweis für Bewegungszustand, TWI-Abschluss, Fehlerpriorität, Stack und die spätere Profilfreigabe. Die [bereits vorhandenen Fälle mit unterbrochenen Schreibvorgängen](../../tests/bed-mesh-profile-store.cpp) prüfen die gespeicherten Daten. Sie erfassen den zeitlichen Ablauf der gekoppelten Abschaltung nicht.

## Ressourcen und Grenzen

Die zusätzliche Flashreserve berücksichtigt Recovery-Bereich und Projektpuffer. Der bedingt freie SRAM folgt aus der statischen Diagnose. Die beobachteten Stackspitzen und die kleinsten UART-Abstände in der Tabelle beziehen sich auf die 101 → 102 vollständigen Matrixläufe. Ein UART-Abstand reicht vom Ende der Registerlesung bis zur Ankunft des übernächsten tatsächlich empfangenen Bytes.

| Board | Flash, Byte | Änderung | Reserve, Byte | Statisches SRAM, Byte | Bedingt frei, Byte | Beobachteter Stack, Byte | UART-Abstand, Takte |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.428 | +126 | 7.268 | 5.460 | 922 | 424 → 424 | 339 → 344 |
| RF2000 | 253.386 | −108 | 310 | 5.594 | 773 | 432 → 432 | 202 → 239 |
| RF2000v2 | 253.344 | −110 | 352 | 5.614 | 753 | 435 → 440 | 331 → 437 |
| RF2000-X44 | 248.310 | −128 | 5.386 | 5.460 | 909 | 443 → 439 | 306 → 305 |

Statisches SRAM steigt je Board um vier Bytes. Die Diagnose für den Vordergrund bleibt bei 1.667 / 1.681 / 1.681 / 1.679 Bytes und die bedingte Stackgrenze für Timer1 einschließlich Rücksprungadresse bei 103 Bytes. Die aus den gelinkten Programmen hergeleiteten Werte für den vollständigen Timer1-Pfad einschließlich Eintritt bleiben bei 12.850 / 13.172 / 13.172 / 12.802 Takten. Für die bedingte Reaktion ab Compare-Gleichheit der Heizfreigabe sind es 22.940 / 23.796 / 23.796 / 23.183 Takte. Diese Werte gelten unter den Voraussetzungen der jeweiligen Analyse. Für RX und das leere UART-Senderegister werden weiter 83 bzw. 84 Takte ausgewiesen.

Unter Einschluss der 36 zusätzlichen Phasen und aller Präfixe bis zum Verlust sinkt der kleinste beobachtete UART-Abstand von 196 auf 183 Takte. Das neue Minimum betrifft den RF2000 mit Advance bei 40 mm/s und 16.000 Takten Startversatz. Bei 144 Verläufen je Stand sind nur Bytes mit zwei tatsächlich beobachteten Nachfolgern berücksichtigt. Das Modell meldet keinen Hardware-Overrun des USART. Sämtliche zwölf RX-Verluste der erweiterten Reihe betreffen den Softwarepuffer.

**Zuordnung des Flashverbrauchs.** Der Vergleich der gelinkten ELF-Symbole von #2886, #2888 und #2889 trennt die beiden Änderungen. Der LCD-Umbau kostet überall 88 Bytes. Davon entfallen 52 auf `serviceDisplay`, 28 auf `lcdWriteBlocking` und acht auf `lcdWriteByte`. Die gemeinsame Kennliniensuche belegt 358 Bytes. Dafür schrumpft `sampleForControl` um 326 Bytes auf dem RF1000 und 332 auf den anderen Boards. Bei den drei RF2000-Varianten schrumpft zusätzlich `printTemperatures` um 230 / 230 / 250 Bytes. Der gelinkte LCD-Parser wächst um sechs Bytes, beim X44 um acht. Nur beim RF2000 steigt das Recovery-Padding von 256 auf 258 Bytes. Damit ergibt der zweite Schritt +38 / −196 / −198 / −216 Bytes. Die Größe der initialisierten Daten bleibt gleich.

## Nachweis

- Ausgangspunkt [PR #278](Task0032-rx-service.md#nachweis) mit Canonical #2886 und unveränderter Firmware auf Main `4ca17b42ce56144745240a5a9b159649cca65db5`.
- Verworfener Stand [#2888](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49288412628/job/151649134520), Head `3a9317f5ae86f34f6d936af1411897e1a0aca366`, Testmerge `f28abe478a8709515e84a6982381ecc7e42c25b9`. Native #1324 und Simulation #1844 bestanden, die gekoppelte Mesh-Prüfung in Canonical scheiterte. [Artefakt 16752639797](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49288412628/artifacts/16752639797) mit 40.245.591 Bytes und SHA-256 `34389cc244e32f42525d4637e3d3bc001717ab562bdadd34aa70a1fa77c21d60`. Nur dieses Zwischenbild erhält die beiden zusätzlichen negativen 44-mm/s-Fälle und den ursprünglichen Beobachterfehler. [Rückprüfung](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49295102630) unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr279-2888-f28abe47-artifact-16752639797.zip`.
- Kombinierter Stand [PR #279](https://github.com/Nibbels/Repetier-Firmware/pull/279), Head `91d2b8d871cc3ca9c98f1c170789736fa95efd55`, Testmerge `2f8c5deafdc95e909f8a57e02f760ab8058b1026`. Canonical [#2889](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49294722547/job/151670980172), Native [#1325](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49294722545/job/151670980554) und Simulation [#1845](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49294722520) bestanden. [Artefakt 16761645887](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49294722547/artifacts/16761645887) mit 83.879.900 Bytes und SHA-256 `582ae921b82f348d09ed2c4c3600b50765a6986d11f870d1e78eff6ab3aafea8`. Referenz für die verbleibenden Verluste und die längere Fehlerreaktion unter Heizlast. [Rückprüfung](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49305368418) unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr279-2889-2f8c5dea-artifact-16761645887.zip`.
- Integration [b2e0a726](https://github.com/Nibbels/Repetier-Firmware/commit/b2e0a7267a61f01a349b41447f8e7350582e3e39) mit Canonical [#2890](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49312832184/job/151734717970), Native [#1326](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49312832518/job/151734719142) und Simulation [#1846](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49312832196). Alle drei Prüfungen auf dem exakten Merge-Commit bestanden. [Artefakt 16774016125](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49312832184/artifacts/16774016125) mit 83.879.534 Bytes und SHA-256 `11fd5d5051455b84376a3781c69c98e33035b546a4019ab14478d782c0ea08ac`. Alle 20 Dateien aus ELF, HEX, EEP und den beiden Bootloader-Images je Board stimmen bytegenau mit dem Testmerge überein. Das gilt auch für alle 148 Dateien des eingebetteten Quellpakets. Beide Manifeste wurden gegen ihren jeweiligen Commit und die Dateihashes gegen den Checkout geprüft. Die Wiederholungsprüfungen der gemeinsamen Matrix, der zusätzlichen Phasen, der Extrusionsreihe und der Empfangsfenster auf #2889 ergeben identische Protokolle. Diese Image-Nachweise sind auf den geprüften Merge übertragbar. Das identische Firmwareimage bleibt nur einmal extern archiviert. Der anschließende Aktenstand ändert ausschließlich Dokumentation.

### Wiederholung

1. Unveränderte Archive und Python mit aktiven Assertions verwenden. Jeweils die AVR-Werkzeuge und getrennte Arbeitsverzeichnisse außerhalb des Checkouts vorsehen. Der [Prüfstand für #2886](https://github.com/Nibbels/Repetier-Firmware/tree/40d3c285c959f0c6baa1c57f4d62f723746cfc57/tools/task0032) gehört zum vorherigen Stand. Der [Prüfstand für #2889](https://github.com/Nibbels/Repetier-Firmware/tree/b10be9ef89a828c6cdff197f5f68dfc79079aa2e/tools/task0032) enthält auch die Vergleiche. Die Prüfungen sind an Testmerge, Archiv und Eingaben gebunden.
2. Je Stand benötigen `g1_combined_matrix.py`, `g1_rx_phases.py` und `g1_ratio_matrix.py` jeweils `--archive ZIP --work VERZEICHNIS --jobs 4`. Für `g1_rx_window.py` dieselben Parameter mit dem Arbeitsverzeichnis der gemeinsamen Matrix verwenden. Die gesonderte Prüfung des verworfenen LCD-Stands erfolgt mit `g1_lcd_only.py` aus dem neuen Prüfstand und dem Archiv von #2888, mit eigenem Verzeichnis und ohne Parallelparameter.
3. Im neuen Prüfstand vergleichen `g1_service_pair.py`, `g1_rx_cost.py` und `g1_lcd_pair.py` die gemeinsamen Matrizen mit `--reference ALT --current NEU`. Für `g1_rx_compare.py` und `g1_rx_uart.py` kommen `--reference-extra PHASEN_ALT --current-extra PHASEN_NEU` hinzu. Bei `g1_rx_ratios.py` beziehen sich `--reference` und `--current` auf die beiden Extrusionsreihen einschließlich der unabhängigen Prüfprotokolle.
4. Die [Abschaltprüfungen](https://github.com/Nibbels/Repetier-Firmware/tree/5be9007a29f99137c1dd18fee74b1222f2140cd4/tests) laufen je Archiv und Fall mit `task0032-transport-cut.py` und `--archive ZIP --sha256 HASH --tested-sha TESTMERGE --case FALL --out VERZEICHNIS`. Der Vergleich `task0032-transport-pair.py` erwartet vier Verzeichnisse in der Reihenfolge `overcredit` alt und neu, dann `powered` alt und neu.

## Fortsetzung

[PR #280](Task0032-mesh-transport.md) prüft die frühere Fehlerübernahme an der EEPROM-Zugriffsgrenze. Die folgenden Fragen beschreiben den Ausgangspunkt auf #279.

Kann die Firmware den Transportfehler bereits während der eingeschränkten EEPROM-Wartung übernehmen? Zuerst bei unverändertem Drahtzeitpunkt die Zeit bis zur Fehlersperre und bis LOW sowie die weiteren STEP-Flanken prüfen. Den zugelassenen TWI-Vorgang, die erneute Lesbarkeit des Profils nach Neustart, Fehlerpriorität, Stack und die beiden bisherigen Transportabläufe mitprüfen. Ein abgebrochener oder unklarer Schreibvorgang darf weder als erfolgreich gemeldet noch blind wiederholt werden.

Danach bei 42 und 44 mm/s mit Advance die Rückkehr nach 127 gelesenen Bytes untersuchen. Für 60 und 75 mm/s die dauerhaft verfügbare CPU-Zeit getrennt bilanzieren. Alle 66 Verläufe, die Anzeige unter Last und die [übrigen Verpflichtungen](Task0032.md) weiterführen.
