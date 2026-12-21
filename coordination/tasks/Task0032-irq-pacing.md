# Task0032 · Nachschub, UART-Phase und P0 am 21. Dezember 2026

**Entscheidung für den Entwicklungszweig.** Die Rundungskorrektur für kurze Fahrten bleibt erhalten. Beim kritischen RF2000-Empfang hat sich die zeitliche Lage des Bytes gegenüber Timer1 verschoben. Die Messung rechtfertigt keine Lockerung von Schutzzeiten. Bei null oder einem belegten Platz bleibt die umgekehrte Vorschubwirkung offen. Die [gemeinsamen Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) gelten weiter.

## Was aus 169 und 93 Takten folgt

RF2000 mit Heizlast, XEF Binary V2, 0,20 mm bei 100 mm/s, 250.000 Baud. Das Empfangsmodell verbucht den Leseabschluss von UDR0. Die Reserve ist der Abstand zum Abschluss des übernächsten Bytes. Innerhalb des 22-Byte-Befehls sind das 1.280 Takte abzüglich der Wartezeit bis zum Leseabschluss. Die Byte-IDs beginnen bei null.

| Zeitpunkt oder Dauer in CPU-Takten | #2978 | #2979 |
|---|---:|---:|
| Knappste Byte-ID im ursprünglichen Lauf | 2.016 | 2.015 |
| Byte fertig | 11.010.155 | 11.009.898 |
| Bereits laufender Timer1 von | 11.005.526 | 11.005.345 |
| Bis | 11.010.247 | 11.010.066 |
| Verbleibender Anteil dieses Timer1-Aufrufs | 92 | 168 |
| Ab dessen Ende bis einschließlich UDR0-Lesen | 1.019 | 1.019 |
| Leseabschluss | 11.011.266 | 11.011.085 |
| Gesamte Latenz | 1.111 | 1.187 |
| Reserve | 169 | 93 |

Das Byte ist 257 Takte früher fertig. Der bereits laufende Timer1 endet 181 Takte früher. Daraus ergeben sich die zusätzlichen 76 Takte. Die beiden verglichenen Timer1-Aufrufe dauern einschließlich Unterbrechungen 4.721 Takte. Im folgenden Fenster tauschen PWM und Überlauf die Reihenfolge. Unverändert entfallen 564 Takte auf PWM, 80 auf den Überlauf, 4 auf den Vordergrund, 165 + 173 auf den nächsten Timer1 und 33 auf RX bis zum Leseabschluss. Die zusätzliche Protokollierung nach Simulationsende liefert denselben Fahrbericht wie der reguläre Lauf.

**Gegenprobe mit verschobenem Start.** Vor dem 92. angebotenen Befehl waren 87 bestätigt und 88 Byte gebucht. Nach Freigabe wurde nur sein Sendebeginn um 0 bis 639 ganze CPU-Takte verzögert. Der Host bucht die 22 Byte sofort. Der Abstand innerhalb des Befehls bleibt 640 Takte. Jede Variante beginnt mit demselben bereits ausgeführten Präfix ihres Firmwarestands. Der Versuch endet nach dem 22. Leseabschluss dieses Befehls oder beim ersten Überlauf.

| Stand | Geprüfte Starts | Kleinste Reserve | Verzögerung | Byte-ID | Datenverlust |
|---|---:|---:|---:|---:|---:|
| #2978 | 640 | 49 Takte | 523 | 2.015 | 0 |
| #2979 | 640 | 51 Takte | 598 | 2.014 | 0 |

Alle 28.160 Leseabschlüsse liegen geordnet vor. Die Reserven betreffen die 20 Bytepaare je Befehl mit beiden Folgebytes im selben Befehl. Die letzten zwei Bytes wurden ebenfalls gelesen. Die Messung erfasst weder alle Eintrittszustände noch die Phasen weiterer Befehle. Die zwei Takte Unterschied begründen keine allgemeine Verbesserung.

**Maschinenbefehle.** Der [Vergleich ab den Vektoreinträgen](https://github.com/Nibbels/Repetier-Firmware/blob/4c4d12cd216b08961b5af04e2a4394b7f2acc73b/tools/task0032-irq-pair.py) folgt beiden Seiten von Verzweigungen und Überspringbefehlen sowie direkten Aufrufen und Fortsetzungen. Er verlangt eine umkehrbar eindeutige Paarung der erreichten Befehle. Nur absolute Ziele von CALL und JMP dürfen sich verschieben. Indirekte Sprungziele führen zum Abbruch. Alle 20 Gegenproben mit geänderten Befehlen oder Kanten wurden erkannt.

| Board | Timer1 einschließlich Aufrufe | RX | Alle starken Interruptvektoren zusammen |
|---|---:|---:|---:|
| RF1000 | 7.571 | 48 | 8.713 |
| RF2000 | 7.559 | 48 | 8.812 |
| RF2000v2 | 7.559 | 48 | 8.812 |
| RF2000-X44 | 7.515 | 48 | 8.691 |

Das sind verschiedene Befehlsadressen. Die Rechnung sagt nichts über die Anzahl dynamischer Aufrufe, Schleifendurchläufe oder Datenwerte aus. Die [gesicherte Referenz #2977](Task0032-filter.md#gesicherte-referenzen) liefert für diesen Vergleich dasselbe Ergebnis wie #2978.

## Welche Einträge noch auf den nächsten G1 reagieren

[Die Änderung](https://github.com/Nibbels/Repetier-Firmware/commit/66eb892fcf95027150f77a3f35f6e9465d5d64c0) berechnet die kurze Fahrzeit aus dem Abstand zur Schwelle T = 250.000 Takte. Bei q belegten Plätzen unter zehn und einer angeforderten Zeit t unter T gilt nun `T − ((T − t) × (q − 2)) / (q + 1)`. Für q = 2 ist die Dauer konstant. Bei q = 3 bis 9 können gerundete Zeiten gleich sein, ohne die Reihenfolge umzukehren. Ab zehn greift die Streckung nicht. [Die Gegenproben](https://github.com/Nibbels/Repetier-Firmware/commit/59885aba669f4b4db54c445fd3282ee34936eda3) decken 2.250.000 Dreiergruppen benachbarter binary32-Werte ab. Bei q = 0 und 1 hat die Dauer als Funktion der angeforderten Zeit weiterhin eine negative Steigung. Die [verworfenen Startregeln](Task0032-low-depth.md) bleiben außerhalb der Firmware.

- Das native RF1000-Programm im Simulator bestätigt 24 kurze Vorschubfälle und 20 Fälle mit unterschiedlichem Restweg. Beim Grenzfall `crossing` sinkt der Rest zwischen Beginn der Vorbereitung und Veröffentlichung von 287 auf 279 X-Schritte. Die 31,25-ms-Abfrage kippt bei 9.142 Schritten/s. Zur ersten Nullgeschwindigkeit bleiben bei Veröffentlichung noch 983.842 Takte. Die nominale Rechnung berücksichtigt die Bremsung nur unvollständig.
- Der [zusätzliche Hosttest](https://github.com/Nibbels/Repetier-Firmware/blob/6a046c7fc579d00e25b4d5e2295797bdbd8f0af9/tools/task0032-adjustable.cpp) verwendet die tatsächlichen Planer- und Queue-Funktionen. Er hält die Obergrenze auf geraden X-Fahrten bei 9.142 Schritten/s fest. Er variiert 1 bis 39 Plätze, eine optionale Pause, 8 bis 256 Schritte, einen optionalen 512er-Eintrag, angefangene Fahrten und Wiederholungen. Bei 71.448 von 74.292 Anfügungen entsteht ein positiver Übergang. 204 Fälle mit höchstens zwei belegten Plätzen und 2.640 mit abschließender Aufgabe bleiben getrennt. Die geschützten Plätze und alle Einträge bis einschließlich der letzten Aufgabe bleiben bytegleich. 49.465 Anfügungen schließen einen Ringumlauf ein.
- Bei 3.481 Fällen ändert eine übersehene Wiederholung das Ergebnis von `32 × Schritte > 9142` im noch anpassbaren Teil. In 2.884 Fällen steht eine volle lange Fahrt vorne und dieser Teil bleibt trotzdem höchstens 31,25 ms lang. Wiederholungen vor einer Pause zählen dort nicht mit. Die Fallzahlen gewichten die Testkombinationen gleich. Sie sind keine Häufigkeiten aus realen Drucken.

**Folgerung.** Drei Größen getrennt halten. Die schon zugesagte Fahrt überbrückt eine Lieferpause. Erst der Bereich nach den beiden geschützten Plätzen und nach der letzten Trennung kann durch den neuen G1 verändert werden. Der bisherige Lieferzeitmesser beschreibt den vergangenen Nachschub. Ein Schwellwert auf dem längsten Eintrag würde diese Fälle vermischen. Der Vergleich begründet keine pauschale Geschwindigkeitsanhebung.

### Zeitbezug des Hosts

Jeweils 96 vollständige G1 im nativen RF1000, Advance 20, X mit 16 Schritten bei F3600, E = X/25, 4 ms Grundabstand. Zusatzpause nach jeder Gruppe ab vorherigem Angebot oder ab Veröffentlichung im Bewegungsring. Die drei Zahlen bedeuten vorzeitige Leerläufe, Nullziele im inneren 80-Prozent-Fenster der X-Schritte und E-Rückpulse. Ein Nullziel zählt auch bei gefüllter Queue. Der Simulator erhält vollständige Frames ohne reale Leitung, TX-Dauer, Heizungs-, DMS- und UI-Last.

| Gruppe | Pause | Ab Angebot | Ab Veröffentlichung |
|---:|---:|---:|---:|
| 2 | 64 ms | 0 / 0 / 0 | 0 / 0 / 0 |
| 2 | 80 ms | 1 / 0 / 0 | 5 / 11 / 8 |
| 3 | 64 ms | 1 / 5 / 0 | 1 / 2 / 0 |
| 3 | 80 ms | 2 / 6 / 2 | 1 / 1 / 0 |
| 5 | 64 ms | 0 / 11 / 3 | 1 / 10 / 3 |
| 5 | 80 ms | 1 / 14 / 5 | 1 / 16 / 2 |
| 8 bei F600 und 38 Schritten, 20 ms Grundabstand | 150 ms | 1 / 2 / 15 | 3 / 25 / 21 |

Bei allen 14 Läufen stimmen die X-Positionen und E-Nettosummen von 103 beziehungsweise 245 Schritten. Der größte beobachtete E-Saldo beträgt zwei Schritte. Die unterschiedlichen Leerläufe und Rückpulse trotz gleicher Endposition sprechen dafür, beide Zeitbezüge in der Bewertung zu behalten.

## Simulierter Leitungsbetrieb unter Heizlast

Die [zwölf Konfigurationen](Task0032-filter.md#leitungsbetrieb-mit-heizlast-auf-vier-boards) sind mit simulierten Peripheriegeräten auf #2979 erneut durchgelaufen. Vier Boards, jeweils 0,0625 mm bei 75 mm/s sowie 0,11 und 0,20 mm bei 100 mm/s. 256 Befehle je Fahrt, maximal fünf offene Frames mit je 22 Byte bei 127 Byte Kredit. Der historische Modusname `v2-20k` bezeichnet hier die 0,11-mm-Geometrie. Während freier Sendefenster gilt die volle Leitungsrate.

Alle 67.584 Byte verarbeitet, 3.072 von 3.072 Bestätigungen in Reihenfolge, überall 40 Plätze erreicht und kein vorzeitiger Leerlauf. Die größte beobachtete Verzögerung vom Timer0-Überlauf bis zur Bestätigung beträgt 1.119 Takte, die bis zum erneuten Setzen des PWM-Vergleichs 616 Takte. Das längste beobachtete zusammenhängende Sperrfenster im Vordergrund dauert 689 Takte. Die [Bedingungen für gemischte E-Folgen](Task0032-junction-search.md#gemischte-extrusionsfolgen) sind für alle tatsächlich beobachteten Segmentperioden bei beiden Budgets von 8.000 und 15.000 Takten erfüllt. Die Rechnung verlangt unter anderem ein festes Werkzeug, intakte Timer und die vorausgesetzte Bedienung. Sie begrenzt weder alle denkbaren Phasen noch das Alter eines Einzelrests.

**Paarvergleich mit #2978.** Beide Seiten wurden mit identischen Eingabebytes und gleicher Geometrie ab N15 geprüft. Die 3.072 Segmente stimmen bei Primärschritten, ganzem E-Anteil und Rest überein. Kein gemessener Schritt kam vor seinem programmierten Intervall oder über der vorgesehenen Obergrenze. Jedes der zwölf Fahrprofile erhält gleiches Gewicht. Für die X-Werte gilt das Messfenster N17–269, für die E-Rückpulse die ganze Folge.

| Größe | #2978 | #2979 |
|---|---:|---:|
| Mittlere X-Geschwindigkeit in mm/s | 22,2536 | 22,2530 |
| Mittleres Minimum der Acht-G1-Fenster in mm/s | 14,5651 | 14,5605 |
| Variationskoeffizient über acht G1 | 5,0738 % | 5,0692 % |
| Mittlerer größter X-Abstand in µs | 710,24 | 716,57 |
| E-Rückpulse in allen Läufen zusammen | 75 | 75 |
| Größte gemessene Wartezeit von UDR0 ab Byteende in Takten | 1.111 | 1.187 |
| Längster Abstand der ACKs in den kurzen Testfolgen in Takten | 581.760 | 603.328 |

Sechs Konfigurationen werden langsamer, sechs schneller. Die mittlere X-Geschwindigkeit verändert sich um −0,0029 %. Das längste X-Intervall steigt im ungünstigsten relativen Vergleich auf X44 bei 0,11 mm von 678,44 auf 717,94 µs. Die Korrektur beseitigt die lokale Rundungsumkehr. Ein Gewinn an Drucktempo ist aus dieser Stichprobe nicht abzuleiten.

## Timer0 und EEPROM

Der [Prüfer für Timer1 und Timer0](https://github.com/Nibbels/Repetier-Firmware/blob/fddcc4da3a4352bcf6791ca4e7b5419f47d05813/tools/task0032-timer-arms.py) durchläuft die verknüpften Interruptpfade von #2979. Die erste Ausführung hat den älteren Quellfingerabdruck aus dem Diagnosezweig abgewiesen. Mit den zum Archiv gehörenden Modulen aus `rf/tools/task0032` und `rf/tools/task0034` am Anfang des Suchpfads bestehen alle vier Prüfungen. Die Vergleichswerte und Prüfschranken sind unverändert.

Für die folgenden Grenzen gelten die [Bedingungen zu Timerbetrieb und Warteschlange](Task0032-timer-startup.md#kurze-timer1-wiederholungen-und-wartezustände) mit der [inzwischen geöffneten Wartephase](Task0032-queued-e-wait.md). Insbesondere liegt eine feste E-Periode von 36 bis 254 Timer-Ticks vor, ohne kurzen Rest einer älteren langen Periode, fremden E-Start, Wechsel des Besitzers, Fehler, Rückzug, Pause oder Direktfahrt. Timer1 maskiert sich selbst. Alle anderen Interrupts laufen ohne weitere Schachtelung. Timer0 und die Zähler laufen regulär, OVF und COMPB bleiben freigeschaltet, der vorherige Überlauf wurde rechtzeitig bestätigt. Bei den wiederholten E-Abfragen mit TOP 1.280 sind mindestens 26 Instruktionen für eine Unterbrechung offen. Die maximale Dauer eines gesamten Timer1-Aufrufs ist dafür nicht erforderlich.

| Board | OVF bei höchstens vier Aufrufen oder Dreierbedingung | OVF bei regulärer Queue, ein Aufruf | OVF bei regulärer Queue, mehrere Aufrufe | COMPB bis zum Neusetzen, 0 / 1 / 2 Vorgänger |
|---|---:|---:|---:|---:|
| RF1000 | 15.466 | 9.775 | 14.165 | 3.423 / 3.315 / 1.755 |
| RF2000 | 16.312 | 10.618 | 14.978 | 3.768 / 3.962 / 2.459 |
| RF2000v2 | 16.312 | 10.618 | 14.978 | 3.768 / 3.962 / 2.459 |
| RF2000-X44 | 15.631 | 9.885 | 14.370 | 3.476 / 3.458 / 1.936 |

Alle Werte in CPU-Takten. Die [Dreierbedingung](Task0032-timer-startup.md#timer0-überlauf-unter-überlagerten-interrupts) verlangt mindestens 20 offene Instruktionen in je drei vollständig im Fenster ausgeführten Timer1-Aufrufen. Die beiden Spalten zur regulären Queue erlauben beliebig viele der erfassten Warte- und Bewegungsaufrufe und benötigen diese Zusatzannahme nicht. Die Fristen sind streng kleiner als 16.384 ab dem Überlauf und 4.032 ab sichtbarem COMPB-Flag. Es handelt sich um bedingte Rechengrenzen. Sie dürfen weder für andere Pfade noch als UART-Reserve verwendet werden.

### Gegenprobe mit zusätzlicher EEPROM-Wartezeit

Die [Zusatzprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/53579d983b8688e5d959c69cf00d6b70e437be9b/tools/task0032-eecr.py) belegt pro Board neun direkt adressierte EECR-Stellen im Vordergrund und keine in den geprüften Interruptgraphen. Sie verlangt die exakten Maschinenwörter und erkennt 20 gezielt beschädigte Schreibbefehle. Das Modell berechnet vier zusätzliche Takte für jeden der beiden EERE-Befehle, für das Setzen von EEMPE und EEPE und sogar für das Schreiben von null. Das sind fünf statische Schreibstellen. Jeder Besuch wird belastet. Die vier reinen Bitabfragen bleiben unverändert.

Der Prüfer rekonstruiert zuerst das unveränderte A73-Ergebnis. Danach berechnet er die Kosten der gesperrten Aufrufe und die maximalen Vordergrundkosten bei 0 bis 63 offenen Instruktionen erneut. Alle 64 Maxima bleiben auf jedem Board gleich. Der größte Einzelbefehl wächst durch den Zuschlag von fünf auf sechs Takte. Für die zusätzliche pauschale Berücksichtigung einer laufenden Instruktion sind deshalb die folgenden Werte maßgeblich.

| Board | OVF, Aufrufzahl oder Dreierbedingung | OVF, reguläre Queue | COMPB, größter Wert | Heizabschaltung nach A73 ab Gleichheit | Bei durchgehend anstehendem Vergleich |
|---|---:|---:|---:|---:|---:|
| RF1000 | 15.489 | 14.193 | 3.436 | 22.156 | 15.279 |
| RF2000 | 16.335 | 15.006 | 3.978 | 23.001 | 16.186 |
| RF2000v2 | 16.335 | 15.006 | 3.978 | 23.001 | 16.186 |
| RF2000-X44 | 15.654 | 14.398 | 3.489 | 22.413 | 15.348 |

Bei OVF werden bis zu 23 beziehungsweise 28 zusätzliche Takte pauschal angesetzt. Bei COMPB sind es je nach Anzahl der Vorgänger 13, 16 oder 19. Die Prüfungen zum Ausschluss weiterer Interruptauswahlen halten auch nach dem Zuschlag. Die kleinsten verbleibenden Differenzen zu den Fristen betragen 49 beziehungsweise 1.378 Takte für OVF und 54 Takte für COMPB. Die letzte Spalte verwendet die vollständigen Kostenkurven einschließlich der ersten angeschnittenen Instruktion. Sie setzt zusätzlich die ununterbrochene Freigabe des Vergleichs und die Ankunftsgrenzen aus der [getrennten Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/53579d983b8688e5d959c69cf00d6b70e437be9b/tools/task0032-p0-pending.py) voraus.

Die Rechnung untersucht ausdrücklich das Modell mit bis zu vier zusätzlichen Takten an jeder dieser Stellen. Andere Warteursachen, indirekte Registerziele und die physische Reaktion bleiben außerhalb des Nachweises. Die UART-Grenzen werden aus dieser Variante nicht übernommen. Die zusätzliche Rechnung ändert keine CI-Freigabe.

## Perioden und Wurzeln

Die [neue Messung](https://github.com/Nibbels/Repetier-Firmware/blob/fddcc4da3a4352bcf6791ca4e7b5419f47d05813/tools/task0032-arithmetic-2979.py) ersetzt die älteren C27-Kosten im aktuellen Aufgabenblatt. Der Prüfer für #2929 wies die geänderte Aufruffolge korrekt zurück. Die heutige [Prüfung der Sprungziele](../../tools/task0032/linked_period_hint.py) erkennt den ausgelagerten Dividierer unter 512. Alle 65.536 Teiler je Board ergeben die exakte Periode und bewahren die geprüften AVR-Register. Alle vier Boards liefern dieselben Kosten.

| C27, Teiler | Minimum / Median / Maximum in Takten | Stack einschließlich Rücksprungadresse |
|---|---:|---:|
| 0–511 | 33 / 640 / 658 | 6 Byte |
| 512–8.191 | 69 / 113 / 118 | 3 Byte |
| 8.192–65.535 | 60 / 65 / 68 | 3 Byte |

C28 besteht je Bild 7.487 schnelle und 701 weitere Aufrufe. Nach Prüfung der identischen Befehle und Stützwerte auf vier Boards wurde die AVR-Befehlsfolge auf dem Host für alle 2.147.483.648 nichtnegativen int32-Eingaben ausgewertet. 3.842 Randfälle stimmen zusätzlich mit dem getrennten AVR-Interpreter überein. Der schnelle Pfad benötigt 152 bis 185, der Rückfall 292 bis 325 Takte.

Die sieben synthetischen Profile mit je einer Beschleunigung und einer Bremsung ergeben in jeder Richtung zusammen 8.884 Schritte, 572.167 Perioden- und 1.517.929 Wurzeltakte. Im [älteren Vergleich](Task0032-joint-closeout.md) waren es 732.068 Periodentakte. Die neue Spitze beider Helfer zusammen liegt bei 956 Takten aufwärts und 944 abwärts. Aufrufer, Timerübergaben und Unterbrechungen sind ausgeklammert. Aus diesen Kosten allein folgt keine Freigabe für eine andere Pulsgruppierung.

## Abschaltung und Speicher

Die [zusätzlichen Prüfungen](https://github.com/Nibbels/Repetier-Firmware/commit/1429b5c2e9e0673c5f3de2dc2c15238ae6b34262) ändern ausschließlich den P0-Prüfer. Sie gelten für die vier einzeln über SHA-256 gebundenen ELF-Dateien und den zugehörigen Quellfingerabdruck. Der ursprüngliche Bericht #2979 bleibt bei 20 von 48. Die lokale Neuberechnung mit dem aktualisierten Prüfer ergibt 32 von 48 und 81 zurückgewiesene Gegenproben, auch nach Umwandlung der JSON-Vektorindizes in Ganzzahlen. Bei #2978 bleiben es 20 von 48. Die alten Positivmerkmale bleiben an die damalige Prüfung der Registerzugriffe gebunden.

| Hinzugekommene Prüfung je Board | Befund |
|---|---|
| `crtAndSwitchTargets` | 5 Byte vor `main` einschließlich Rücksprungadresse und gesichertem Y-Paar. Ein Konstruktor, 13 Sprungtabellen mit 269 Zielen. |
| `terminalOffDominance` | Beide Eintrittszustände in `emergencyStop` und der UI-Pfad erreichen den vorgeschalteten Abschaltcode. Abschaltung von Heizung und Maschinenausgängen wird getrennt geprüft. |
| `separateThroughputEvidence` | 16 verschiedene PWM-Ereignisklassen, 54/80 Takte im UDRE-Körper und die separaten Kosten der übrigen Vektoren. Die 116 zyklischen Komponenten von Timer1 bleiben ausgewiesen. Für den ganzen Aufruf gibt es keine bestätigte Höchstdauer. |

**Vier Punkte je Board bleiben offen.** Vollständige Quellen- und Registerzuordnung einschließlich indirekter Speicherzugriffe, die abgesicherte Zeit von der Fortschrittsprüfung bis zur Freigabe, die gemeinsame Antwort bis zum letzten abgeschalteten Ausgang und die konservative Stack- und SRAM-Grenze. Das ergibt 16 offene Bedingungen. Die übrigen Messungen stützen Teilannahmen.

- Die beiden Quellstände unterscheiden sich bei 200 geprüften Firmwaredateien je Board nur in `MotionPlanner.cpp`. Alle 135 Übergangsfälle je Board liefern gleiche Geschwindigkeitsgrenzen, Ergebnisse und zusammengefasste Kosten. Die Prüfung der 117 direkten Schreibstellen je Board stimmt mit der Referenz überein. Das separate Inventar aller in der Disassemblierung gezeigten ST/STD umfasst 4.780, 4.895, 4.895 und 4.789 Stellen in der unten stehenden Boardreihenfolge. Alle Opcodes und ihre Reihenfolge pro Symbol stimmen überein. Ausschließlich 82 Stellen in `prepareCheckedMove` je Board verschieben sich relativ zum Symbol um 24 Byte. Die Zieladressen zur Laufzeit folgen daraus nicht.
- Die Prüfung der Aufrufer und GPIO-Zuordnung bestätigt sechs geschützte Aufrufe je Board, 86 FastIO-Pins und keine Heap-Symbole. Weitere Tests verfolgen die zwei indirekten UART-Initialisierungen und die drei zulässigen STEP-Ausgänge des bewachten Anstiegs. Die Fortschrittsdiagnose benötigt höchstens 829 Takte bis zur Heizfreigabe, 41 bis WDI und 227 bis zum letzten positiven PWM-Schreibzugriff bei 1.024 Takten Schutzabstand.
- Ab erster ISR-Instruktion bei schon sichtbarem Ablauf bis zum letzten Low-Schreibzugriff ergeben sich maximal 86 Takte in Timer1, 55 in COMPA, 92 in COMPB und 56 in Timer3. Der Opcode-Test verwirft 192 veränderte Befehlsstellen und acht Vertauschungen zweier gültiger Speicherziele. Die Prüfung gegen erneutes Einschalten verwirft 36 Veränderungen. Die serielle Entscheidung ist mit 56.364 Eingaben je Board geprüft. Der langsamste erkannte serielle Abschaltpfad benötigt ab Aufruf 69 Takte zum Low-Schreiben. Vorangehende Transportzeit, elektrische Ausgangswirkung und andere Schreiber liegen außerhalb dieses Werts.
- Die bedingte Antwort ab Timer3-Vergleich beträgt laut A73 höchstens 22.994 Takte. Die separate Rechnung mit dauerhaft anstehendem Vergleich, ungestörter CPU und ohne EEPROM-Stall liefert höchstens 16.186 Takte. Die Voraussetzungen sind unterschiedlich. Die Rechnung mit einem Zuschlag an direkten EEPROM-Schreibstellen steht im [Timer0-Vergleich](#gegenprobe-mit-zusätzlicher-eeprom-wartezeit).
- Der direkte Stackdurchlauf der Interruptbefehle verfolgt beide Zweige, Aufrufstapel und Rücksprünge. 204 Mutationen werden erkannt. Die Werte stimmen mit der getrennten Auswertung der Disassemblierung überein. Die verbleibenden Bytes setzen das AVR-Aufrufprotokoll, intakte Zeiger und Rücksprünge, die überprüften Aufrufbedingungen sowie Timer1-Selbstsperre und keine weitere Schachtelung voraus. Es gibt keine zusätzlichen Ausschlüsse aufgrund angenommener Laufphasen.

| Board | Flash mit 256 Byte Auffüllung | Rest bis 253.952 | Statisches SRAM | Vordergrund | IRQ | Bedingter Rest |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 246.110 | 7.842 | 5.590 | 1.672 | 143 | 787 |
| RF2000 | 253.120 | 832 | 5.722 | 1.686 | 144 | 640 |
| RF2000v2 | 253.080 | 872 | 5.742 | 1.686 | 144 | 620 |
| RF2000-X44 | 247.912 | 6.040 | 5.590 | 1.684 | 144 | 774 |

Alle Werte in Byte. Die Zunahme von 24 Byte gegenüber #2978 entspricht dem Wachstum von `prepareCheckedMove` von 4.408 auf 4.432 Byte. Das statische SRAM bleibt unverändert. Die numerische Gegenprobe auf 199 C++- und Headerdateien bestätigt die bisherigen Achsenwerte und prüft die darstellbare E-Periode an der Nachbarzahl. Die 490 Quellfälle und 94 Fälle ohne zweites Werkzeug bestätigen die separate Prüfung gespeicherter und aktiver Kalibrierung. Die alte Einzelblockprobe bei 0,00002 mm/s und dem Wechsel von vier auf zwei Schritte/mm ist kein Beleg für eine heute zugelassene ungültige Kombination.

## Prüfstände und gesicherte Eingaben

[59885aba](https://github.com/Nibbels/Repetier-Firmware/commit/59885aba669f4b4db54c445fd3282ee34936eda3), Git-Baum `2574344364065bc4f8b3310aad4ae1304e478257`, bestand [Firmware #2979](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50783575630/job/156715841858), [Native #1415](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50783575547/job/156715841172) sowie [Simulation #1935](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50783575548) mit [Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50783575548/job/156715841602) und [Phasen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50783575548/job/156715842565).

Der neu berechnete Vergleich von Arduino und CMake erklärt sämtliche 473, 593, 631 und 602 unterschiedlichen Anwendungsbytes in Tabellenreihenfolge. Je Board sind es 177 Trampoline und 13 Tabellen. Alle sechs Negativkontrollen greifen. Beide ZIP-Dateien, die 512 Abhängigkeitsdateien und 74 beziehungsweise 75 Bibliotheksmitglieder je Board sind geprüft. Die [Herkunftsfragen zu sieben Headern](Task0039-distribution.md) gelten für eine spätere Weitergabe fort. Für die Entwicklung bleibt es beim Repository.

Die beiden vorhandenen Ablagen unter `Repetier-Firmware-Archive/new-evidence/Task0032/` wurden mit den heruntergeladenen ZIPs über Größe, SHA-256 und das erfolgreiche Rückleseergebnis abgeglichen.

- [canonical-2979-59885aba-artifact-17431793246.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50783575630/artifacts/17431793246) · 92.171.235 Byte · `603e8777ccf658782f001115544146e39b1a86b62dc7db5257ced113befa94e8` · [Rücklesung](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/50789204787)
- [native-1415-59885aba-artifact-17432318426.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50783575547/artifacts/17432318426) · 31.412.941 Byte · `7806e2a9243b2277a347ee0b4cfdfa584a7e4ba62937a223572b2a047fd584df` · [Rücklesung](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/50789351785)

| Board und Datei | Canonical SHA-256 | Native SHA-256 |
|---|---|---|
| RF1000 ELF | `b3a6f722c56393aab150f5f86dc6acc79b8a36f6a64266583cb4c62c3b82b6fc` | `7115f3339c01f85d18cfd2e8c6950e06abd2861683a2b7f4e73dd53cd1e0b509` |
| RF1000 HEX | `8e76dbb7458e2b972ea291e98407ab3e54cbe4228d5cd4e792348e09159e1c26` | `054c6332ed32676282a618caacc7dee77e0b07d135dd31907b98d9f5f0f66ece` |
| RF2000 ELF | `4056ebe7c86802a188664bdcd51e4a5499d2bd12c8ecb3656cc51e8dd6e96733` | `94c2ede21d193660e3172be8f674ff796319d77c10ebcda7db245a637205919f` |
| RF2000 HEX | `75ea4664b15674d18c27732a0ca54b62f23c98780c2dd622e7c04083dd03a0bc` | `025bbd10b7f3ffcbd016b5e5509b779ca968c0bcb9e4d175713b2ee246a403b4` |
| RF2000v2 ELF | `5c36d3838cc6bc8434108440e5c4d06cbeff8fe67118098efd8c8b35b66ba0bf` | `2d10134d2d597e68a89bdd6bf13956da559baa655b9801703686670573b05c9d` |
| RF2000v2 HEX | `53b64be57adfd7a97063e06d3e261530dc38fac11d41bbcd4b5ccb02d55209ec` | `e5c8fa711da0d0c041a864a529731eb9ed5628747ece5d7560b7e77cc38f63e5` |
| RF2000-X44 ELF | `ca51812726ee0641120e210bc2fcceca4b2556d072d6f3902e5f49b2ed805212` | `5fd3a23d8050aef4b2d226e461754c8d570e8333c8e4870b5b9483058f99caf8` |
| RF2000-X44 HEX | `8a77ca2af80027d465eb34d38b87af4ffa337050e070653420d49e9f80e6b347` | `44354385ae4ec7640efcf2e622318a042259b99a371a4e7d5bcf77dd24b93591` |

## CI und Binärvergleich auf #2980

[1429b5c2](https://github.com/Nibbels/Repetier-Firmware/commit/1429b5c2e9e0673c5f3de2dc2c15238ae6b34262), Git-Baum `b0bef3e2a11f3c1b61c27220323cbc438ba440c3`, enthält gegenüber 59885aba nur Änderungen in [p0-release-gate.py](../../tools/task0034/p0-release-gate.py) und [linked_structure.py](../../tools/task0034/linked_structure.py). Alle drei regulären Push-Prüfungen bestanden.

| Prüfung | Beobachtung |
|---|---|
| [Firmware #2980](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50857911915/job/156971680750) | Rund 32 min 43 s laut Jobprotokoll, davon 909,081 s für die parallele Prüfung des E-Saldos. 259 Hostprotokolle einschließlich Befehls- und Compilerprotokoll. |
| [Native #1416](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50857911764/job/156971680255) | Rund 33 min 23 s. Vergleich mit dem genauen Archiv #2980, sechs Negativkontrollen, 14 Berichte zu Task0044 bis auf die erste Zeile gleich. |
| [Simulation #1936](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50857911756) | [Archivierte Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50857911756/job/156971680879) und [aktueller Vergleichstakt](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50857911756/job/156971681594). Nur diese beiden Zusatzjobs liefen auf diesem Push. |

Beide Archive wurden heruntergeladen, auf Lesbarkeit, eindeutige Namen, Commit, Größe und SHA-256 geprüft und erneut gegeneinander ausgewertet.

- [Firmware #2980, Artefakt 17464687902](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50857911915/artifacts/17464687902) · 92.171.244 Byte · `592e2afffb9f0b668ea310c381a049f432027a712847068a71a32058ba6aed6e`
- [Native #1416, Artefakt 17464182890](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50857911764/artifacts/17464182890) · 31.412.881 Byte · `326796cd25b5020abd220169d32c93188abb83c74d14cee78f135ecc99287cac`

Alle 16 ELF- und HEX-Dateien sind einzeln bytegleich mit den Dateien des jeweiligen Buildwegs in der vorigen Tabelle. Pro Board stimmen auch die 200 kanonischen Firmwaredateien nach Entfernung der ersten Pfadzeile überein. Alle acht Builds bestanden jeweils 36 Startfälle. Der erneute Abgleich der Abhängigkeiten, Bibliotheken und Anwendungsbytes liefert dieselben Ergebnisse wie auf #2979 und #1415. Für die spätere Wiederholung bleiben die zwei archivierten Eingaben maßgeblich. Eine zweite Ablage identischer Programme ist entbehrlich.

Der neue CI-Bericht bestätigt genau die drei oben genannten Änderungen je Board und 81 zurückgewiesene Gegenproben. Vier gemeinsame Bedingungen und viermal sieben von elf Boardbedingungen ergeben **32 von 48**. Die vier offenen Punkte je Board bleiben negativ. `releaseProof` und `physicalAcceptance` sind falsch. Für einen vollständigen Timer1-Aufruf fehlt die allgemeine Obergrenze. Der nachfolgende reine Dokumentationsstand übernimmt diese Nachweise für unveränderte Eingaben. Er hat keinen eigenen AVR-Build.

## Reproduktion

Die [Prüfprogramme](https://github.com/Nibbels/Repetier-Firmware/tree/53579d983b8688e5d959c69cf00d6b70e437be9b/tools) liegen getrennt vom Integrationszweig. Die folgenden Angaben dokumentieren die ausgeführten Prüfungen. Die Bezeichnungen stehen für lokale Pfade in einer getrennten Arbeitskopie.

- `rf` enthält den Quellstand 59885aba, `D` das Verzeichnis `tools` der Prüfprogramme. Verwendet wurden Python 3.12 mit aktiven Assertions, NetworkX 3.4.2, ein C++-Compiler und die AVR-Werkzeuge der festgelegten Toolchain. Für den Phasenvergleich ist POSIX-Fork erforderlich. Der Python-Suchpfad enthält unter `D` in dieser Reihenfolge `task0032-planner`, `task0032`, `task0032-point5` und `task0034`.
- `fw.zip` und `native.zip` sind die beiden gesicherten Dateien #2979 und #1415. `TARGET_SHA` bezeichnet den vollständigen Git-Stand, `ZIP_SHA` und `NATIVE_SHA` die jeweiligen SHA-256-Werte. Die Prüfer mit Umgebungszugriff lesen `TARGET_SHA` und `ZIP_SHA` aus der Umgebung. `prior.zip` ist [#2978](Task0032-ci-runtime.md) mit Stand `eaace79abba59dc0281380fc203ca679cde49797` und SHA-256 `b9b56d1bb39769059271a2687595ed6d6f4129e4454e14165d7efee6276c4c58`. Die entpackten Verzeichnisse heißen `fw` und `prior`.
- Die Tabelle nennt die Skripte in `D` ohne das gemeinsame Präfix `task0032-` und ohne die Endung `.py`. Bei der Wiederholung des Archivvergleichs auf #2980 und #1416 gilt für alle sechs Argumente das neue Paar einschließlich seines eigenen Quellstands.

| Skript | Argumente in Aufrufreihenfolge |
|---|---|
| `inputs` | `rf TARGET_SHA fw.zip ZIP_SHA native.zip NATIVE_SHA` |
| `irq-pair` | `prior.zip fw.zip` |
| `review-2979`, `owner-2979` | `rf prior.zip fw.zip` |
| `irq-stack`, `domain`, `p0-cut`, `p0-rearm`, `p0-pending`, `p0-rgb` | `fw.zip` |
| `p0-irq-values`, `p0-step-pin` | `fw.zip rf` |
| `adjustable`, `arithmetic-2979` | `rf fw.zip`, für den zweiten Rechenlauf zusätzlich `--root` |
| `eecr` | `rf fw.zip` mit optionalem Boardnamen. Der Prüfer ruft `timer-arms` mit `fw.zip rf BOARD` und den zum Archiv gehörenden Modulen an erster Stelle auf. |
| `irq-events` | `rf fw.zip ZIP_SHA TARGET_SHA` |
| `h3-irq` | `fw.zip rf TARGET_SHA ZIP_SHA` |
| `pace-avr`, `prefix-time`, `pace-pairs` | `rf native.zip NATIVE_SHA TARGET_SHA` mit den nachstehend beschriebenen Varianten |
| `periods`, `rx-offset` | `fw fw.zip BOARD MODE` sowie `prior prior.zip BOARD MODE` mit den Umgebungswerten des jeweiligen Archivs |
| `rx-compare` | `prior-out/RF2000-v2-100 fw-out/RF2000-v2-100 offsets-prior.log offsets-fw.log` |
| `compare-flow` | `wire prior-out fw-out` |

Für `pace-avr` kam `--expect legacy` hinzu. Bei `prefix-time` wurden alle Fälle gewählt. Bei `pace-pairs` folgten `16 0 ANKER --group GRUPPE --pause-ms PAUSE` sowie `38 0 ANKER --slow`, jeweils für `offer` und `publication`, Gruppen 2, 3 und 5 und Pausen 64 und 80 ms.

Die zwölf Standardausgaben von `periods` je Seite liegen unter `prior-out` oder `fw-out` als `BOARD-MODE`, mit den vier Boardnamen aus der Tabelle und den Modi `v2-75`, `v2-20k` und `v2-100`. Für `rx-offset` galt nur `RF2000 v2-100`, je eine Ausgabe in `offsets-prior.log` und `offsets-fw.log`. Das Skript `task0032-point5/queue_e_mixed.py` erhielt `fw.zip TARGET_SHA ZIP_SHA` und die zwölf vollständigen Ausgaben aus `fw-out`.
