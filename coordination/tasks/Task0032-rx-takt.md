# Task0032 · Empfangspuffer und Timer

**15.12.2026 · Entwicklungsversuch RF2000.** [Übergabe zu #283](https://github.com/Nibbels/Repetier-Firmware/pull/283#issuecomment-7734058291). Die günstigste nächste Variante ist ein größerer RX-Ring bei unverändertem Hostfenster und bisheriger Timerfrequenz. Die 75er-Last überfordert auch diese Variante. Keine Freigabe für Main, Hardware oder Release.

## Welche Stufe läuft über?

Die UART-Hardware wird durch das Lesen von UDR entlastet. Eine längere Softwarewarteschlange kann einen verpassten Hardwaretermin nicht nachholen. Für jedes gelesene Byte mit zwei beobachteten Nachfolgern ist die hier genannte Reserve der tatsächliche Abschluss des zweiten Folgezeichens abzüglich Abschluss des UDR-Lesens, in CPU-Takten. Bei Verlust zählt nur der beobachtete Präfix.

Die RX-ISR schreibt in genau den SRAM-Ring, den der Vordergrund liest. Die Vorschau für M112 schaut per Snapshot in denselben Ring. Erst die Veröffentlichung des neuen Leseindexes gibt einen Platz frei. Der angefangene Rahmen (96 Byte), zwei dekodierte Befehle, TX (63 nutzbar) und Bewegungsplanung haben andere Aufgaben. Einen zweiten gleich großen Lesering gibt es nicht.

[Versuch be46905a](https://github.com/Nibbels/Repetier-Firmware/commit/be46905a7e9cccca0acc000ac8e017e57b55b1c5) auf 7cf81d9e. 128 → 256 Speicherplätze ergeben 127 → 255 nutzbare Bytes. M360 InputBuffer und die Obergrenze eines normalen Lesebesuchs bleiben bei 127. 0xfe und 0xff sind jetzt gültige Cursorwerte. Vorschau über unveränderte Länge bei unverändertem Tail, Invalidierung beim Verbrauch und getrenntes Signal für laufende Rahmenannahme. 128 zusätzliche Bytes ergeben bei gleichmäßigen 20.000 B/s 6,4 ms mehr Zeit ohne Verbrauch, bei 25.000 B/s 5,12 ms. Das gilt bei entsprechend freiem Ring. Dauerhaft fehlender Durchsatz bleibt ein Problem.

## Messaufbau

Sechs geprüfte Binary-V2-G1 mit X und E, 108 Byte, 16 MHz, 250.000 Baud. Ab 122 ms weitere 10.000 Kommentarbytes in Vierergruppen mit 640 Takten Zeichenabstand und 3.200 Takten Gruppenperiode. Angegebene mm/s sind Anforderungen. G1-Start bei 65.536 Takten plus Versatz, Kommentarstart bleibt fest. Warmer verlinkter AVR-Code im Modell, Fenster 940 ms mit geprüftem Nachlauf. Die Last nach den sechs G1 ist ein offener Stresstest. Sie bildet keinen realen Repetier-Server mit Rückkopplung ab. Der veränderte ADC-Eingang sinkt gerundet alle 100 ms um eine Stufe. Die Reihen unten variieren nur die jeweils genannten Parameter.

Die 20 Startversätze in Takten sind 0, 1, 80, 160, 320, 480, 640, 800, 1.280, 2.048, 4.096, 4.800, 8.000, 12.000, 15.360, 15.920, 16.000, 16.080, 16.640 und 32.000. Die Standardvier sind 0, 640, 4.096 und 16.000. Erfolg verlangt auch den vollständigen Empfang, X 3.072, E netto 384 und keinen Bewegungsabbruch. Die Phasen sind gezielt gewählt. Die Anteile sind keine Fehlerwahrscheinlichkeiten.

## Startphase und Frequenz

Der erste PWM-Termin im warmen Modell ist 64 × (B + 1), danach folgt alle 4.096 CPU-Takte ein Vergleich. Der Timer0-Überlauf hat 16.384 Takte. Für B 64, 159 und 160 beträgt der kleinste ideale Abstand zum Überlauf 64, 2.048 bzw. 1.984 Takte. B verändert nur die Startlage. Die Folge aus PWM und Vierergruppen wiederholt sich nach 102.400 Takten, zusammen mit dem Überlauf nach 409.600 Takten (25,6 ms). Timer1, Bewegungszustand, ADC und Vordergrund sind dann nicht zwangsläufig wieder im gleichen Zustand.

| B | 60 mit Advance, ADC-Rampe, 127 Plätze | Überlauf bei Versatz | Kleinste UART-Reserve der vollständigen Läufe | Höchster Rückstand der vollständigen Läufe |
|---:|---:|---|---:|---:|
| 64 | 19/20 | 320 | +180 | 127 |
| 159 | 18/20 | 12.000 und 32.000 | +37 | 124 |
| 160 | 17/20 | 320, 480 und 2.048 | +91 | 125 |

Bei allen drei Startwerten bestanden 44 mit und 60 ohne Advance mit Rampe je 4/4. B 148 als Gegenprobe bei 60 mit Advance kippt zwischen 16.000 und 16.080 Takten (5 µs) von 116 Bytes Rückstand und +412 Takten zum Verlust bei Kommentarbyte 9.207 trotz +414 Takten. Mit festem ADC bestanden 60 mit Advance für B 64 und 159 je 4/4, für B 160 nur 3/4. Bei 75 mit und ohne Advance verlor jede dieser drei Einstellungen in allen vier Standardphasen Bytes.

Die Teiler 39 und 391 sind teilerfremd. Bei unveränderter Frequenz fallen beide nach 15.249 PWM-Ereignissen zusammen (Periodendauer 3,903744 s). Mit dem Scan-Zähler auf 34 statt 0 trifft diese Kombination bereits bei Ereignis 1.955 während X/E und serieller Last ein. Bei Versatz 0, 16.000 und 16.080 bestanden B 64 und 160 je 3/3, B 159 nur 2/3 (Verlust bei 0). Das verkürzte Experiment reproduziert die Koinzidenz, die Vorgeschichte über 3,904 s bleibt offen.

**Getrennter Frequenzversuch.** Das Modell kontrolliert weiterhin jedes tatsächliche OCR0B-Inkrement des gelinkten Programms auf +64 und ersetzt ausschließlich den nächsten Vergleichstermin im simulierten Register. Erster Termin bei 4.160 Takten. Keine Änderung an der Produktionsuhr oder am Vorteiler.

| Inkrement | PWM-Dienst in Hz | 391 Ereignisse | 60 mit Rampe bei 320 | 60 mit Rampe bei 16.000 | 75 fest bei 0 |
|---:|---:|---:|---|---|---|
| 63 | 3.968,25 | 98,532 ms | Verlust 9.194 | 125 belegt | Verlust 399 |
| 64 | 3.906,25 | 100,096 ms | Verlust 9.188 | 127 belegt | Verlust 442 |
| 65 | 3.846,15 | 101,660 ms | Verlust 9.191 | Verlust 9.166 | Verlust 471 |

Alle neun Fälle mit Advance und 127 Plätzen. Verlustzahlen sind die ersten nicht mehr einlagerbaren Kommentarbytes. Die ungeraden Inkremente durchlaufen alle 256 relativen Zählerlagen zum Überlauf, einschließlich direkter Gleichzeitigkeit. 64 besucht vier. Der Versuch liefert keinen stabileren Frequenzkandidaten. Eine echte Änderung würde auch PWM, Temperatur-, Scan- und weitere Dienste betreffen und eigene Nachweise erfordern.

## Mehr Platz oder häufiger lesen?

Mit B 64, Advance, 60 mm/s und der ADC-Rampe bestanden mit 255 nutzbaren Plätzen **alle 20 Startversätze**. Schlechteste UART-Reserve +229 Takte, höchste Belegung 125. Alle 20 Läufe verwenden dieselben Eingabebytes. Das ist der direkte Vergleich zu 19/20, +180 und 127 mit dem 127er-Ring.

Alle sieben gezielt wiederholten Überläufe bei 60 mm/s mit Advance und ADC-Rampe enden im breiten Versuch vollständig. Die folgenden Werte sind Spitzenbelegungen mit 255 nutzbaren Plätzen. Die kleinste UART-Reserve in diesen sieben Läufen beträgt +263 Takte.

| PWM-Start B | G1-Versatz in Takten | Belegung in derselben Reihenfolge |
|---:|---|---|
| 64 | 320 | 117 |
| 148 | 16.080 | 118 |
| 159 | 12.000 / 32.000 | 119 / 119 |
| 160 | 320 / 480 / 2.048 | 132 / 117 / 114 |

Nur der 132er-Wert dieser sieben zeigt unmittelbar, dass der konkrete Ablauf mehr als 127 Plätze benötigt. Der neue Build ändert auch die Codeausrichtung und die Kosten von Cursorumlauf und Vorschau. Die übrigen sechs Erfolge lassen sich deshalb nicht allein der Kapazität zuschreiben.

Im breiten Versuch mit B 64 und Versatz 320 fallen die vier großen Lesepausen bei etwa 200, 300, 400 und 500 ms mit den gemessenen Aufrufen der Temperaturregelung zusammen. Bis zur jeweils nächsten Freigabe stauen sich 112, 113, 115 und 117 Bytes. Der alte Verlust bei 581,362 ms liegt dagegen nach dem fünften Watchdog-Dienst und vor dem sechsten Temperaturtermin. Ab der letzten Leerung kamen in 12,663 ms 255 Bytes an, 127 wurden freigegeben. Bei B 160 und demselben Versatz läuft der breite Ring durch eine vergleichbare Spitze mit 260 eingehenden und 128 freigegebenen Bytes. Es bleiben 132 offen.

Bei 75 mm/s, festem ADC und G1-Versatz 0 traten folgende **erste verlorene Kommentarbytes** auf. Die sechs Überläufe im breiten Versuch hatten bis zum Abbruch mindestens +335 Takte UART-Reserve.

| Nutzbar | B | Ohne Advance | Mit Advance |
|---:|---:|---:|---:|
| 127 | 64 | 523 | 442 |
| 255 | 64 | 7.568 | 7.654 |
| 255 | 159 | 7.599 | 7.651 |
| 255 | 160 | 7.571 | 642 |

Bei B 64 waren in beiden 255er-Fällen seit der letzten Leerung 383 Bytes angekommen und genau 127 freigegeben. Diese letzte Stauphase dauerte 19,080 bzw. 19,125 ms. Auch die frühe Beschleunigung bleibt kritisch. Mit Advance ist bei B 64 schon im zweiten 25-ms-Abschnitt der Kommentarfolge ein Rückstand von 254 nachweisbar. Ein zusätzlicher Versuch stellt den gemeinsamen Temperatur- und Featurezähler vor dem Start auf 64 oder 128. Bei unveränderter Frequenz und B 64 rücken beide Dienste so um 16,384 bzw. 32,768 ms nach vorn. Der erste Verlust mit Advance wandert von 7.654 auf 575 bzw. 1.050. Hier wirken also mehrere Ursachen zusammen. Ein einzelner pauschaler Frequenzwechsel ist durch diese Messungen nicht begründet.

**[Lesebudget im Modell](https://github.com/Nibbels/Repetier-Firmware/blob/22f6e6f9115fbfde2a03df1dc036eee8b2179ed7/tools/task0032/g1_rx_visit.py).** Kontrolliert wird die Schleifenkonstante im dekodierten RF2000-Bild bei 0x1433c einschließlich des Dekrements bei 0x143ac. Gegenüber dem 255er-Build verändert das Modell ausschließlich den Startwert des Lesebudgets, bei identischen Adressen und Instruktionskosten. 75 mit festem ADC, B 64, G1-Versatz 0. Das Hostfenster bleibt bei 127. Der Kontrolllauf mit dem Originalwert 127 und Advance reproduziert sämtliche Felder der ursprünglichen Messspur.

| Budget | Erstes Verlustbyte ohne / mit Advance | Eingegangen und freigegeben ab letzter Leerung ohne / mit Advance |
|---:|---|---|
| 127 | 7.568 / 7.654 | 383−127 / 383−127 |
| 191 | 7.635 / 7.734 | 447−191 / 447−191 |
| 255 | 7.699 / 7.650 | 511−255 / 350−94 |

Das größere Lesebudget verschiebt den Überlauf, verhindert ihn in keinem der vier zusätzlichen Läufe. Mit 255 und Advance wurde das Limit im letzten Stauabschnitt nicht einmal erreicht. Das spricht dafür, 127 als Besuchsgrenze beizubehalten und die langen Lücken im Vordergrund sowie die Belegung durch Timer1 im letzten Bewegungsabschnitt zu bearbeiten. Die [Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/22f6e6f9115fbfde2a03df1dc036eee8b2179ed7/tools/task0032/g1_rx_backlog.py) beginnt am letzten UDR-Abschluss mit nur einem offenen Byte und zählt bis zur ersten Spitze einschließlich des gegebenenfalls verworfenen Bytes. Das ist keine Messung der gesamten Druckdauer.

## M112 und Speicher

Eigentümerkriterium 1 s. Gemessen vom ersten Bit des geprüften V2-M112 am modellierten Druckereingang bis zum Eintritt in Commands::emergencyStop() unter gesperrten Interrupts. Hostwarteschlange, USB, mechanischer Stillstand und ein schon vor M112 beschädigter Strom sind nicht durch diese Messung abgedeckt.

| Last mit Advance | Vorherige Kommentarbytes | Ring | Spitzenbelegung bis Eintritt | Zeit bis Eintritt |
|---|---:|---:|---:|---:|
| 60, Rampe, Versatz 16.000 | 9.184 | 127 | 127 | 41.810 Takte = 2,613 ms |
| 60, Rampe, Versatz 16.000 | 9.184 | 255 | 114 | 29.438 Takte = 1,840 ms |
| 75, fest, Versatz 0 | 7.640 | 255 | 254 | 164.426 Takte = 10,277 ms |

Im letzten Lauf waren beim Eintritt 252 Bytes ungelesen. Die Vorschau musste nicht auf die vollständige Abarbeitung des Rückstaus warten. [Hosttests afa64be2](https://github.com/Nibbels/Repetier-Firmware/commit/afa64be200d554506a0c4f0b4488404e90c512c6) bestanden lokal mit 144 Kombinationen aus ASCII/V1/V2, 127/128/254/255 belegten Plätzen, sechs Endpositionen und vollem FIFO oder geborgtem M117-Text. Zusätzlich Cursorumlauf, Verlustgrenze, Fehlerpriorität und Negativkontrollen. 72 bzw. 108 isolierte Vorschauversuche im gelinkten Bild ergaben maximal 38.627 bzw. 77.925 CPU-Takte ohne IRQ-Last. Das ist keine allgemeine Latenzgarantie.

| Lokale LTO-16-Builds | Flash vorher → Versuch | Statisches SRAM vorher → Versuch |
|---|---:|---:|
| RF1000 | 246.566 → 246.564 | 5.460 → 5.590 |
| RF2000 | 253.460 → 253.456 | 5.594 → 5.722 |
| RF2000v2 | 253.420 → 253.416 | 5.614 → 5.742 |
| RF2000-X44 | 248.376 → 248.374 | 5.460 → 5.590 |

Engster Rest vor Stack und Laufzeitbedarf 2.450 B auf v2. Vollständiger Stacknachweis offen. Verlinkter maximaler RX-Pfad 83 → 82 Takte, UDRE 84 unverändert. Alle vier lokalen Referenz-HEX entsprechen #2901. Der lokale Versuch e3d7597c7fedbc72b396767213a6acc5f3963f23 und be46905a haben denselben Git-Baum 87908b31a4b7300eeef69757b87ac80b3cd14416. Für die Versuchsvariante stehen die reguläre PR-CI, die Migration der übrigen fest verdrahteten Beobachter und das vollständige Vier-Board-Replay aus.

## Nachweis und Wiederaufnahme

**#283 bleibt gesperrt.** Kopf 7cf81d9e89f14f1abb0e68849741b59ea6cfcc35, Testmerge 2a9faa7748b776846e344bdc8363e7fd20c6e409. [Canonical #2901](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49517232029), [Native #1337](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49517232102) und [Simulation #1857](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49517232027) erfolgreich. Der [alte 40er-Gegenfall](Task0032-rx-cruise-proof.md#unterbrochener-empfangsnachweis) ist bei Byte-ID 3.729 mit −38 Takten auf #2899 und +108 auf #2901 reproduziert. In acht langen Läufen mit 180 ADC-Abfragen sank die Sperre auf RF1000 von 288 auf 166, sonst von 285 auf 161 Takte. Der neue Verlust bei 60 mit Rampe, Versatz 320, bleibt ein eigener Abnahmefehler. Bei den 78 festen RF2000-Kombinationen bestehen 70, die acht 75er enden mit Verlust. Der strenge Test des letzten Ringplatzes bricht dort erwartungsgemäß ab.

Das Original von #2901 bleibt für diesen Gegenfall und den direkten Vergleich erhalten. Artefakt 16872126322, 85.786.892 Byte, SHA-256 `3ab3f5e7e3be827c7a788e8b85b8e74f9d0e8d4407d33171e7e2e3d682dc4a1f`. [Übertragung und geprüfter Rücklesevergleich](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49543385885) unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr283-2901-2a9faa77-artifact-16872126322.zip`.

Der [Zusatzlauf #5](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49541933575) blieb mit 17/18 Jobs rot. Von 108 gemeinsamen Lastfällen sind 106 vollständig und zwei 75er mit Verlust. Alle 16 wechselnden E-Verläufe separat geprüft. Der abgebrochene Job hinterließ sieben unmittelbar verifizierbare Stillstände und einen RF1000-Fall bei 150 mit unvollständiger Zeitbilanz. [Nachmessung am unveränderten Archiv](https://github.com/Nibbels/Repetier-Firmware/blob/8a8fc899d2d6f41a2057abd2db7b4032dc12725d/tools/task0032/g1_rx_stall_prefix.py) reproduziert die dekomprimierte Spur bytegenau. Der Prüfer verbuchte nur zurückgekehrte Interrupts. Timer1 begann bei 4.827.593, noch 1.079 Takte vor der Frist. Die verschachtelte PWM ab 4.829.252 schaltete den Pin bei 4.829.390 ab. Mit dem gemessenen offenen Timer1-Abschnitt und ohne Doppelzählung der PWM stimmen die 200 ms bis zum letzten Takt. Der achte Fall besteht lokal, der fehlende Fall ohne Advance bei 50 und 16.000 wurde lokal nachgeholt. Alle 36 zusätzlichen Phasen von 37 bis 50 sind vollständig. Das ersetzt keinen grünen Actions-Lauf.

Die separate [Fortsetzung für RF2000-X44](https://github.com/Nibbels/Repetier-Firmware/commit/4053edee7eeb46efca2eec682d029380334335a0) scheiterte zuerst an der Annahme, jeder aus der FIFO entfernte Befehl sei ausgeführt worden. Nach belegtem Transportabbruch entfernt die echte Firmware Zeile 10 bei Takt 2.009.867 ohne Ausführung. Der angepasste Beobachter verlangt die echte Entnahme, unveränderte Ausführungszahl und den terminalen Zustand bis zur ersten Timer1-Rückkehr. Die anderen drei Überlastfälle und der beheizte v2-Fall bestanden bereits mit dem vorherigen Beobachter.

[Phasenlauf #6](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49542560871) mit 11/13 grünen Jobs. Bei zwei vorgezogenen Koinzidenzen war beim ersten Ende der Hauptschleife noch periodische Arbeit offen. [Nachprüfer e743bbd8](https://github.com/Nibbels/Repetier-Firmware/blob/e743bbd8126594f6853bee2af44818c43c8e272d/tools/task0032/g1_rx_clock.py) verlangt vier abgearbeitete Flags innerhalb der unveränderten 48-ms-Grenze. Beide B-159-Fälle bei 16.000 und 16.080 bestehen lokal. Zusammen sind alle 67 Rampen- und 40 festen Fälle ausgewertet, einschließlich der Verluste.

**#284 getrennt lassen.** Kopf 36bb0c784314429329274aafc0b817e21cac8616, Testmerge a7c466af8c2481516c4abe25b90ce01f695491b0. [Canonical #2902](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49518516837), [Native #1338](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49518516896), [Simulation #1858](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49518516874) und [44 Erfassungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49543093191) erfolgreich. Artefakt 16872752504, SHA-256 `d17d9448c23001bd7abf9c159c0cbb0e651565e10ad62b0b10e73a7e9193ddd6`. Jeweils 36 vollständige Läufe und acht 75er-Verluste auf #2899 und #2902. Bei 60 mit Advance und Rampe sinkt die höchste Belegung von 127 auf 120, die kleinste UART-Reserve steigt von +126 auf +255. Der strenge Paarvergleich bleibt rot. In zehn vollständigen DMS-Läufen kommt im gleichen Beobachtungsfenster bereits eine siebte Wandlung zum Lesen, viermal ein Lesevorgang und sechsmal zwei. Die Referenz liest nur sechs Ergebnisse jeweils zweimal. Erst die gemeinsam vorliegenden Messungen und die Grenze am Fensterende getrennt nachweisen. Keine Anrechnung auf #2901.

**Prüfquellen.** [Festes ADC-Profil](https://github.com/Nibbels/Repetier-Firmware/tree/4e6ec3cbe4e8984a1a548e180b2e22f64b6849b4/tools/task0032) und [Rampe](https://github.com/Nibbels/Repetier-Firmware/tree/365a03a340862c75a9a12e257ce72b3b31620311/tools/task0032) auf #2901. [Diagnoseprogramme](https://github.com/Nibbels/Repetier-Firmware/tree/8a8fc899d2d6f41a2057abd2db7b4032dc12725d/tools/task0032) unter g1_rx_ring, g1_rx_cadence, g1_rx_service_phase, g1_rx_backlog, g1_rx_m112 und g1_rx_preview. Für die Vergleichsmessung heißen die getrennten Quellbäume ref (7cf81d9e) und wide (be46905a), die beiden Messbäume fixsim und fixramp. Jeweils lokale Vierfach-Builds über task0003-baseline mit Arduino CLI 1.2.2, AVR-Core 1.8.6, LTO 16 und Recovery. build-ref und build-wide jeweils mit gleichnamigem ZIP vor der Analyse, anschließend unter task0032 die Berichte linked-transport.json und irq-cpu.json ergänzen. Der Binder kontrolliert Identität und eingebettete Quellen, passt Ringlayout, Cursorumlauf und Rahmenmarker nur in eigenen Messkopien an. Zuerst B 64 binden, dann weitere Startlagen davon ableiten. Kein generierter Messdatenbestand in Git.
