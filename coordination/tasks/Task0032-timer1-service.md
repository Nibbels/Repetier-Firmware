# Task0032 · Timer1 und Laufzeit der Hauptschleife

**Entwicklungsstand vom 14. Dezember 2026.** [PR #277](https://github.com/Nibbels/Repetier-Firmware/pull/277) löst in den getesteten RF2000-Läufen das Problem mit der Temperaturbedienung. Bei 150 mm/s Solltempo und 20 ms Advance kommen alle zwölf Startphasen ans Ziel. Vorher endeten sechs mit abgeschalteter Heizung. In den neuen Läufen beträgt der kleinste Abstand zur Timer5-Frist abzüglich vier Timer-Ticks **42,990 ms**. Die beiden 200-ms-Fristen für Heizfreigabe und Fortschritt bleiben unverändert.

**Offen bleibt die gemeinsame Abnahme.** Unter ungebremstem Empfang wird der Softwarepuffer bei höherer Schrittlast weiterhin voll. Das ist der nächste Engpass. Die Versuche laufen im AVR-Modell. Es gab keinen Hardwareversuch und keine Freigabe für den Betrieb.

## Was Timer1 anders macht

- Die [Berechnung der nächsten Energiegrenze](https://github.com/Nibbels/Repetier-Firmware/blob/f27cc6b34f15e3a194eaf3db65ee698e897a612b/Repetier/StepExecutor.cpp#L667) quadriert die Zielrate einmal. Für `E_vor ≤ E_ziel ≤ E_aus` genügt `min(E_vor + 2a, E_ziel)`. Jede zulässige Bremsgrenze liegt mindestens bei der reservierten Austrittsenergie. Auch bei einer abgeflachten fallenden Rampe gilt diese Untergrenze. Die Summe ist kleiner als 3.024.562.500 und passt in 32 Bit. Alle anderen Fälle benutzen die vollständige Bremsrechnung.
- [Z-Korrektur](https://github.com/Nibbels/Repetier-Firmware/blob/f27cc6b34f15e3a194eaf3db65ee698e897a612b/Repetier/StepExecutor.cpp#L164) prüft unter der vorhandenen Interruptsperre zuerst, ob Soll und Ist übereinstimmen. Bei Gleichheit bleibt die zusätzliche Anforderung null. Bei ausstehender Korrektur bleiben die Prüfungen von Bewegungsart, Motorfreigabe, Endlage und vergangener Zeit bestehen.
- Bei [kurzen, ungeteilten Intervallen](https://github.com/Nibbels/Repetier-Firmware/blob/f27cc6b34f15e3a194eaf3db65ee698e897a612b/Repetier/HAL.cpp#L693) mit angefordertem TOP unter 3.000 setzt der Timer nun `max(Anforderung, TCNT1 + 160)`. Gegenüber 128 kommen bei gleicher Abtastung null bis 32 Takte hinzu, höchstens 2 µs bei 16 MHz. Das betrifft auch kurze direkte Bewegungen. Lange Intervalle und Fortsetzungen behalten 128. Die Zeit vom Lesen des Zählers bis einschließlich RETI bleibt auf allen vier Images auf 115 Takte begrenzt. Andere Interrupts können die gewonnene Zeit belegen. Daraus ergibt sich keine garantierte Laufzeit der Hauptschleife.

Der Quellvergleich mit UBSan ergibt identische Ergebnisse in acht Millionen Energieentscheidungen, darunter 381.808 unzulässige Übergänge. In 552.960 Z-Fällen mit identischer Zeitprobe stimmen die Entscheidungen überein, darunter 3.888 mit angeforderter Nachprüfung. Eigentümerzustände, Endlagen und Zählerstände stammen in diesem Teil aus dem Hostmodell.

## Bewegung mit Heizung

Die [Versuchsbedingungen der Referenz](Task0032-joint-service.md) bleiben erhalten. Die Erweiterung ergänzt acht Startphasen bei 150 mm/s und sechs Zwischengeschwindigkeiten für jede Advance-Einstellung im Empfangstest. Im RF2000-Versuch mit Advance bewegen sechs G1 je 512 X- und 64 E-Schritte. Die erste Übertragung beginnt nach 65.536 Takten zuzüglich 0, 640, 4.096 oder 16.000 Takten. Bei 150 mm/s kommen 128, 512, 1.024, 2.048, 8.192, 12.000, 24.000 und 32.000 hinzu.

Vorher → nachher, jeweils nur für die beidseits vollständig beendeten Phasen. Die Taktzahl ist der Mittelwert für 3.066 innere Schrittintervalle je Lauf ohne verschachtelte Interrupts. Der Anteil der Hauptschleife und die mittlere X-Rate gelten zwischen dem ersten und dritten Quartil der X-Flanken. Die Gesamtrate schließt Rampen und E-Nachlauf ein. Bei der Zeitreserve steht das Minimum, bei den anderen Werten das arithmetische Mittel der Läufe.

| Soll mm/s | Paare | Timer1-Takte je Schritt | Hauptschleife % | X/s Mitte | X/s gesamt | Timer5-Reserve ms |
|---:|---:|---:|---:|---:|---:|---:|
| 75 | 4 | 1.609,1 → 1.545,2 | 16,07 → 18,24 | 7.683 → 7.793 | 6.809 → 6.877 | 91,136 → 94,509 |
| 100 | 4 | 1.802,5 → 1.686,8 | 2,07 → 4,05 | 8.151 → 8.607 | 6.984 → 7.230 | 12,592 → 54,522 |
| 125 | 4 | 1.844,5 → 1.751,5 | 2,01 → 3,71 | 8.109 → 8.447 | 6.851 → 7.016 | 5,332 → 48,529 |
| 150 | 6 | 1.893,5 → 1.822,1 | 1,91 → 3,46 | 7.700 → 7.816 | 6.699 → 6.790 | 1,444 → 45,083 |

Über alle zwölf neuen Phasen bei 150 mm/s ergeben sich im Mittel 7.816 X-Schritte/s in der Mitte und 6.790 X-Schritte/s gesamt. Das Solltempo bezeichnet den angeforderten Vorschub. Die höchste gemessene mittlere Schrittfrequenz in dieser Reihe liegt bei 100 mm/s Solltempo.

Für alle 80 beidseits beendeten Paare sind die binären G1, die X- und Y-Schrittzahlen und die Nettoextrusion identisch. **185.839 von 190.176** verbrauchten Schrittperioden stimmen überein. Segmentgeometrie, Hauptachse, Beschleunigung und Advance-Faktor bleiben in jedem dieser Paare gleich. Bei allen Hochlastfahrten ohne zusätzlichen Empfang stimmen auch die verglichenen Planwerte, Energien und Austrittsreserven überein.

Die übrigen Unterschiede lassen sich im Laufprotokoll eingrenzen. Bei den acht Folgen mit je 64 kurzen G1 ändern sich unter geänderter Nachschubzeit die geplanten Raten. Im RF2000-Lauf mit Advance beträgt etwa die Austrittsrate des neunten Segments 1.348 → 1.378 Schritte/s. In 24 anderen Läufen mit unveränderten Planwerten liegt die Veröffentlichung der DMS-Skalierung an einer anderen Stelle der Schrittfolge. Die unabhängige Nachrechnung prüft mit der jeweils tatsächlich verfügbaren Skalierung 189.136 bzw. 225.928 innere Neuprogrammierungen aus Sollwert, Bremsreserve, Zeitprobe und Timer-Schreibzugriffen. Aktivierungen und Segmentwechsel zählen für diese Rechnung nicht mit.

## Empfang und Extrusion

Je 108 Lastversuche liefern 80 → 92 normale Abschlüsse, 6 → 0 unbeabsichtigte Abschaltungen und 22 → 16 Abbrüche am ersten RX-Verlust. Die ersten 88 Versuche entsprechen dem ursprünglichen Plan. Die 30-mm/s-Wiederholung je Advance-Einstellung ist enthalten. Ein RX-Verlust beendet die Beobachtung. Die weitere Wiederherstellung bleibt offen.

Je 10.000 zusätzliche Kommentarbytes treffen in 500 ms nach den bestätigten G1 ein. Die Tabelle nennt für die feste RF2000-Phase das letzte vollständig empfangene und das erste von Verlust betroffene Solltempo. Getestet wurden 30, 32, 34 bis 42, 44, 50, 60 und 75 mm/s. Die Zeit läuft ab Kommentarbeginn.

| Advance | Alt vollständig bis mm/s | Alt Verlust ab mm/s | Alt nach ms | Neu vollständig bis mm/s | Neu Verlust ab mm/s | Neu nach ms |
|---|---:|---:|---:|---:|---:|---:|
| 20 ms | 34 | 35 | 485,162 | 37 | 38 | 86,966 |
| aus | 36 | 37 | 85,962 | 39 | 40 | 85,849 |

Bei 30 mm/s über alle vier Boards und beide Einstellungen erreicht die X-Achse im gemeinsamen 500-ms-Fenster 3.762–3.774 → 3.762–3.774 Schritte/s. Bei 64 kurzen bestätigten G1 mit 127 Byte Kredit liegen bis zum letzten ACK 3.515–3.808 → 3.655–3.849 Byte/s an, bis zum Ende der letzten Ausführung 3.491–3.782 → 3.629–3.821 Byte/s. Allein die G1-Ausführung kostet im neuen ACK-Fenster 1.840.271–1.875.117 Takte. Für 1.152 Byte bei 20.000 Byte/s stünden insgesamt 921.600 Takte zur Verfügung.

### Warum der Empfang aussetzt

Der [Empfangstest](https://github.com/Nibbels/Repetier-Firmware/blob/87e64460ccda4568ac1b9faf2673509af06a2cd0/tools/task0032/g1_rx_window.py) reproduziert alle 16 Verluste beim gleichen Schreibzugriff mit identischen Empfangsdaten und prüft die beiden benachbarten erfolgreichen Läufe. Für den Rückstand zählen Bytes vom abgeschlossenen UDR-Lesen bis zum veröffentlichten Lesezeiger einschließlich der kurzen Übergabe im Interrupt. Beim 128. offenen Byte scheitert die Ablage im Ring mit 127 nutzbaren Plätzen. Das Messfenster beginnt beim ersten UDR-Lesen nach dem letzten leeren Zustand und endet am ersten Verlust oder beim ersten maximalen Rückstand im Kommentarstrom.

Die Tabelle zeigt die längste Pause zwischen Aufrufen von `readFromSerial` in diesem Fenster. Die Taktsummen beziehen sich auf die Pause. Temperatur und Anzeige zählen nur die eigene Vordergrundzeit von `manageTemperatures` bzw. `serviceDisplay`. Die Interruptzeit enthält verschachtelte Aufrufe genau einmal.

| Advance | Soll mm/s | Rückstand in Byte | Pause ms | IRQ Takte | Temperatur Takte | Anzeige Takte |
|---|---:|---:|---:|---:|---:|---:|
| 20 ms | 37 | 120 | 5,848 | 61.340 | 26.363 | 79 |
| 20 ms | 38 | 127 + 1 Verlust | 6,112 | 65.496 | 26.349 | 79 |
| aus | 39 | 124 | 5,937 | 62.685 | 26.363 | 79 |
| aus | 40 | 127 + 1 Verlust | 6,029 | 64.160 | 26.357 | 79 |

Mit Advance entfallen 4.156 der 4.224 zusätzlichen Takte beim Wechsel von 37 auf 38 mm/s auf Interrupts. Ohne Advance steigt die Interruptzeit von 39 auf 40 mm/s um 1.475 Takte, die Pause um 1.469 Takte. Die Temperaturregelung wird in beiden Paaren sogar geringfügig kürzer. Bei 38 mm/s mit Advance wächst der Rückstand während der Pause von drei auf 126 Byte. Von der letzten Leerung bis zum Verlust kommen 131 Byte an und die Hauptschleife verbraucht drei. Bei 40 mm/s ohne Advance sind es 130 und zwei. In allen vier Pausen kosten Tastenbedienung und DMS-Dienst weitere 250 und 2.063 Takte.

**Die vier Verluste bei 60 und 75 mm/s haben ein anderes Muster.** In ihren gesamten Messfenstern läuft keine Temperaturregelung. Bei 60 und 75 mm/s mit Advance verarbeitet ein Empfangsaufruf jeweils 127 Byte. Bis zum Verlust treffen 255 Byte ein. Eine Optimierung nur des Temperaturpfads würde diese Fälle verfehlen. Die zwei Auswertungen aller 18 Fälle stimmen überein. 48 gezielte Änderungen an Zeitgrenzen und Empfangsdaten werden verworfen.

Auch die Ausführung kurzer G1 belastet die Hauptschleife anders als reine Kommentare. Bei den 64 bestätigten G1 mit Advance auf RF2000 entfallen von 5.043.328 Takten bis zum letzten ACK 1.875.117 auf Befehlsausführung, 1.299.700 auf Interrupts, 725.243 auf die Vorprüfung von Notbefehlen und 416.659 auf die Anzeige. Eine Bildschirmoptimierung allein kann die Lücke zum Ziel nicht schließen.

### Wechselnde Extrusion und DMS

Die getrennte [DMS-Reihe](Task0032-xe-ratios.md) mit 16 Läufen zu je 128 G1 erreicht weiterhin 40/40 belegte Plätze. In jedem Lauf stimmen die 2.304 Eingangsbytes und die Stopppositionen mit der Referenz überein. E endet mit 288 Nettoschritten, ohne Restschuld oder offene Vorsteuerung. Der IRQ-Anteil während der Fahrten liegt bei 24,73–27,23 → 23,77–26,16 %. Beim RF2000v2 mit Advance treffen bei Takt 9.917.056 das Ende von TX-Frame 688 und der neue Schreibzugriff auf dasselbe Register zusammen. Beide Ereignisreihenfolgen ergeben dieselben überprüften Werte. Der Prüfer verwirft 408 gezielte Veränderungen.

**Zeitpunkt des DMS-Messwerts.** Der bisherige Prüfer wertete das physische STOP des zweiten TWI-Lesevorgangs als Veröffentlichung. Auf RF2000 ohne Advance endet die sechste Lesefolge bei Takt 13.617.071. Der Filter läuft bei 13.618.174, die Firmware beobachtet das gelöschte STOP-Bit erst bei 13.628.758. Die beobachtete Filterausgabe 2.775 passt zum vorigen Messwert. Die verfrühte Übernahme hätte 2.025 ergeben. Der korrigierte Prüfer verlangt den TWCR-Lesezugriff, den zugehörigen Serviceaufruf und die Reihenfolge gegenüber dem Filter. Ein STOP am Aufzeichnungsende ohne weiteren Service liefert keinen neuen Messwert. Die unveränderte Aufnahme besteht, drei gezielte Verfälschungen werden verworfen. Die Firmware für Sensor und Filter ist unverändert.

## Abschaltung bei absichtlich fehlendem Fortschritt

Diese acht Versuche pro Version zählen **getrennt**. Auf jedem Board bleibt die Hauptschleife bei 75 und 150 mm/s mit Advance unmittelbar vor der zweiten Watchdog-Entscheidung stehen. Die zweite Heizfreigabe ist bereits erteilt. Der Simulator ersetzt ausschließlich den Vordergrund ab dieser Stelle durch Wartezeiten von je zwei CPU-Takten. Interrupts, Timer und PWM laufen weiter.

In allen 16 Fällen bleibt es bei einer Watchdog-Bedienung. Nach Ablauf von Timer5 fällt der modellierte X4-Ausgang der Referenz nach 0,047–32,477 ms, beim Kandidaten nach 31,357–32,559 ms. Der PWM-Pfad setzt die Anforderung auf null und verriegelt den Fehler. Bei Beobachtungsende hat die separate Timer3-Freigabe beim Kandidaten noch 68,048–88,000 ms Restzeit. Die Aufzeichnung endet unmittelbar vor dem vom Modell nicht unterstützten TIMSK3-Schreibzugriff. Physische Leistung, Neustart und Folgeverhalten wurden damit nicht geprüft.

### Einfluss der PWM-Phase

Beim RF1000 mit 75 mm/s verschiebt sich der Zeitpunkt, an dem X4 im erzwungenen Stillstand auf LOW wechselt, um fast einen PWM-Zyklus. Die Timer5-Frist liegt bei Takt 4.828.672 → 4.833.024, also 272 µs später. Bei Takt 4.829.248 beginnt im neuen Lauf eine [PWM-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/f27cc6b34f15e3a194eaf3db65ee698e897a612b/Repetier/HAL.cpp#L1167), während die Fortschrittsfreigabe noch gilt. X4 fällt beim nächsten Rahmen auf LOW. Das sind 1.306 statt 1.178 bereits abgeschlossene PWM-Interrupts. Die PWM startet hier mit Zähler 204 und zählt in Zweierschritten. Ein vollständiger Rahmen umfasst 128 bediente Interrupts, bei ungestörtem Takt 32,768 ms.

Der [Phasenvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/254a7a3118b9e84ef7710ffb56eb730fe8cd5b29/tests/task0032-progress-phase.py) ändert ausschließlich den Anfangszustand des Heizungs-PWM-Zählers im warmen Modell. Er lädt die Prüfmodule des jeweiligen Stands und reproduziert für 204 den vollständigen Abschaltdatensatz. Alle elf Phasen je Version führen zum Abschalten. Die Tabelle zeigt den Übergang in fünf benachbarten Phasen. Gemessen wird ab Timer5-Ablauf bis zur fallenden Flanke am simulierten X4, jeweils in Millisekunden.

| Anfangszähler | Referenz ms | PR #277 ms |
|---:|---:|---:|
| 200 | 0,566 | 0,285 |
| 202 | 0,303 | 0,029 |
| 204 | 0,047 | 32,541 |
| 206 | 32,397 | 32,301 |
| 208 | 32,301 | 32,029 |

Die Phasenabhängigkeit besteht in beiden Versionen. Der Zeitpunkt der Abschaltung kann sich dadurch in einem konkreten Lauf erheblich verschieben. Weder der nominelle PWM-Rahmen noch das Maximum dieser Messreihe beweisen eine allgemeine obere Reaktionszeit. Die globale Prüfung bleibt offen.

## Ressourcen und Grenzen

Die zusätzliche Flashreserve berücksichtigt den Recovery-Bereich und den vorgeschriebenen Puffer. Die bedingte freie SRAM-Menge stammt aus der statischen Analyse. Der beobachtete Stack und der kleinste UART-Abstand beziehen sich ausschließlich auf die 92 abgeschlossenen Lastversuche der neuen Version. Für UART zählt die Zeit zwischen dem Ende der UDR-Lesung und dem Eintreffen des übernächsten Bytes.

| Board | Flash B | Reserve B | Statisches SRAM B | Bedingt frei B | Stack beobachtet B | UART Takte |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.156 | 7.540 | 5.456 | 926 | 437 | 342 |
| RF2000 | 253.348 | 348 | 5.590 | 777 | 455 | 166 |
| RF2000v2 | 253.308 | 388 | 5.610 | 757 | 442 | 293 |
| RF2000-X44 | 248.292 | 5.404 | 5.456 | 913 | 454 | 309 |

Die **116 zusätzlichen Flashbytes** pro Board entfallen auf `queuedNextBoundary` (+56), `armQueuedEnergy` (+18) und `correctionDeadline` (+42). Die Größe von Vektor 17 bleibt bei 1.878 Byte. `armQueuedEnergy` sichert zusätzlich r4 bis r7. Die bedingte Timer1-Stackgrenze steigt einschließlich Rücksprungadresse von 99 auf 103 Byte. Der statische SRAM-Verbrauch bleibt gleich. Die bedingte Obergrenze für den eigenen Timer1-Pfad steigt um 31 Takte und die berechnete Timer3-Abschaltantwort um 20 Takte. Die gemessenen mittleren Kosten und die konservativen Obergrenzen beschreiben verschiedene Größen.

## Nachweis

- [Referenz](https://github.com/Nibbels/Repetier-Firmware/commit/33548cc5aaf08be3882e8217510e077a3ce61707) mit [16694282269](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438908/artifacts/16694282269) · SHA-256 `1b727d499c909e92a7405ba52eb4e2361d20a32eddf8520e45b6a10d044b1153`. [Erweiterte Referenztests](https://github.com/Nibbels/Repetier-Firmware/tree/a549cb397367a51a7d4375b041c0dcfbaf48a17d/tools/task0032).
- [PR #277](https://github.com/Nibbels/Repetier-Firmware/pull/277) mit Head [52b6bb55](https://github.com/Nibbels/Repetier-Firmware/commit/52b6bb5507e4f912a02f659ebe181e76b1cd506d) und Testmerge [a5688560](https://github.com/Nibbels/Repetier-Firmware/commit/a568856091fd7784fdb15e00571e445b589553cc). Canonical / Native / Supplemental [#2883](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49185004966) / [#1319](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49185004955) / [#1839](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49185004954). [16707761500](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49185004966/artifacts/16707761500) · SHA-256 `86c64e725f350027effd638f84af3a3688796b9dbc0ebea7d4920fe201e525a1`. [Isolierte Prüfquellen](https://github.com/Nibbels/Repetier-Firmware/tree/a5748d71e2bf46e40977a47c66fd6f8a647c3308/tools/task0032).
- Integration [f27cc6b3](https://github.com/Nibbels/Repetier-Firmware/commit/f27cc6b34f15e3a194eaf3db65ee698e897a612b). Canonical / Native / Supplemental [#2884](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49192007139) / [#1320](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49192007126) / [#1840](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49192007121). [16710257310](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49192007139/artifacts/16710257310) · SHA-256 `c4d6eb072a2d7559a63bdcf0be7d55739c6e5126d6a922e6cf3b69b072815de1`. Alle 20 verglichenen ELF- und Image-Dateien sind identisch zum Testmerge. Je Stand 260 Hostberichte, 609 Temperaturfälle, 21 an die SHA gebundene Berichte und sechs Negativkontrollen des Buildvergleichs.
- Die zwei Originalarchive binden den reproduzierbaren Abschaltfall vor der Änderung und die noch offenen RX-Gegenfälle an die vom Prüfstand verlangten Prüfsummen. Das Projektarchiv enthält die [Referenz](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438908) unter `Repetier-Firmware-Archive/new-evidence/Task0032/main-2880-33548cc5-artifact-16694282269.zip` · 83.931.020 Byte · [Übertragung und Rückprüfung](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49192822400) und den [geprüften Kandidaten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49185004966) unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr277-2883-a5688560-artifact-16707761500.zip` · 83.791.570 Byte · [Übertragung und Rückprüfung](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49192918466). Das binär gleiche Integrationsimage wurde nicht nochmals übertragen.
- Für die Wiederholung erwartet `g1_combined_matrix.py` pro Prüfstand das zugehörige unveränderte ZIP und ein eigenes Arbeitsverzeichnis außerhalb des Checkouts. `g1_service_pair.py` vergleicht beide Ergebnisverzeichnisse. `g1_service_energy.py` verwendet den Referenz-Checkout. `g1_ratio_matrix.py` prüft die gemischten E-Verläufe separat. `g1_sensor_stop.py` kontrolliert den beschriebenen DMS-Grenzfall aus dieser Reihe. Der Empfangstest benötigt zusätzlich das Ergebnisverzeichnis der aktuellen gemeinsamen Matrix und das Originalarchiv von Canonical 2883. Python-Assertions bleiben aktiv. Der alte Teststand enthält die alten Grenzwerte. Beim Kandidaten prüft die Auswertung die 128- und 160-Takt-Stellen im AVR-Code. Die Rückprüfung verwirft 700 Veränderungen der gemeinsamen Aufzeichnungen, 552 an der Schrittprogrammierung und 56 an den acht erzwungenen Abschaltungen.

**Fortsetzung in [PR #278](Task0032-rx-service.md).** Die folgenden Fragen führten zum RX-Vergleich. Für kurze Pausen einen früheren, begrenzten Empfangsdienst zwischen den vorhandenen Wartungsaufrufen prüfen. Bei anhaltender Last die Kosten je Empfangsbyte und die Ausführung kurzer G1 getrennt senken. Den Versuch mit unverändertem Puffer, gleicher Frist, vollständiger Notbefehlsprüfung und den beiden Geschwindigkeitsgruppen vergleichen. Längere Last, weitere Phasen, mehrere gleichzeitig beheizte Kanäle, reale Hostlast und die globalen IRQ-, Stack- und Abschaltgrenzen bleiben unter [0032](Task0032.md) offen.
