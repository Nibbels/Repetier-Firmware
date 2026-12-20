# Task0032 · G1-Ziele und Vorschub

## Wiedereinstieg

1. **Frage.** Verbessert #300 die vollständigen G1-Spuren bei unveränderten Empfangs-, Abschalt- und Bewegungsgrenzen?
2. **Referenz.** Main [32aaa27b](https://github.com/Nibbels/Repetier-Firmware/commit/32aaa27be99367a2d2836580fc2b2e042d80c9e8), qualifiziert für Entwicklung mit #2943, #1379 und #1899. [Nachweise](https://github.com/Nibbels/Repetier-Firmware/blob/e85202a6b448db744b06d07fcbdf8ec6d21c3ccf/coordination/tasks/Task0032-planner-cost.md).
3. **Seitdem.** [Testmerge bab44f80](#laufende-qualifikation) in CI. [Host und RGB-Port auf #2943](#hostprotokolle-und-gemeinsamer-port) lokal und in CI bestanden. [Y-Versatz](Task0032-y-sample.md) bleibt ein eigener Befund.
4. **Weiter.** Exakte Archive prüfen und die acht langen V1-Spuren, V2, M400, 400 Bewegungsfolgen und gepaarten Analysen auf dem Kandidaten auswerten. Kein zweiter Produktionsschreiber. P0 und Gesamtlast bleiben offen.

## Stand vom 20. Dezember 2026

[PR #300](https://github.com/Nibbels/Repetier-Firmware/pull/300) ist ein Entwicklungskandidat für den gemeinsamen Arbeitsbereich 0032/0039/0044. Die Referenz [#2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613411) bleibt der integrierte Firmwarestand. Der Vergleich der Git-Bäume bis zur Basis [e85202a6](https://github.com/Nibbels/Repetier-Firmware/commit/e85202a6b448db744b06d07fcbdf8ec6d21c3ccf) zeigt ausschließlich acht Dokumentationspfade.

### Zwei Änderungen im Vordergrund

Die [Messung auf vier Boards](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50565965155) weist im mittleren Abschnitt N79–206 pro Zeile 4.363 bis 4.367 Takte für die drei Achsziele und 38 Takte für die Prüfung auf einen freien Platz aus. Timer1 belegt 69,6 bis 70,8 % der Interruptzeit. Der [vollständige Kostenvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/e85202a6b448db744b06d07fcbdf8ec6d21c3ccf/coordination/tasks/Task0032-point5.md) enthält die Grenzen der modellierten Rückkopplung.

- [XYZ-Ziele](https://github.com/Nibbels/Repetier-Firmware/commit/80ff3f5815cdce66e08b2103fa2c47f84687adaf). Wurde das Ziel nicht begrenzt und ist der gespeicherte XY-Versatz exakt +0, sind die Zielkoordinate und die um die manuelle Verschiebung ergänzte Koordinate bereits auf Endlichkeit und die zweite auf die Obergrenze geprüft. Die zusätzliche Addition von +0 ändert höchstens das lokale Vorzeichen von null. Vergleich und ganzzahliges Rundungsergebnis bleiben gleich. Bei Begrenzung, −0 oder jedem anderen Versatz bleibt die vollständige Behandlung einschließlich der Jog-Referenz erhalten. Ein ausgeschaltetes Profil allein wäre als Bedingung zu schwach.
- [Vorschub](https://github.com/Nibbels/Repetier-Firmware/commit/0349348b3c490794b1aeb5664df9531c052ad859). Der aktive FIFO-Eintrag bleibt bis zur Rückkehr aus der Ausführung erhalten. Bei positivem F hängt der bereits geprüfte Wert nur vom angegebenen F und dem Multiplikator ab. Ändert sich der Multiplikator beim Warten, wird erneut skaliert. Bei fehlendem oder nichtpositivem F gilt weiterhin der aktuelle modale Vorschub. Beide Kalibrierprüfungen bleiben bestehen.

[Die Kontrollprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567569284) auf dem Testmerge vergleicht die extrahierten Funktionen mit derselben Ausgangsversion der fünf Header. Je 366.912 Zielfälle mit zwei Rechengenauigkeiten der Begrenzung sowie 24.000 Vorschubfälle mit nachgebildetem Wartepfad stimmen überein. Zwei lokal absichtlich falsche Kürzungen wurden erkannt. Die Tests enthalten Ersatzfunktionen. Aus ihnen folgt keine AVR-Beschleunigung.

### Watchdog und Ereignisprotokoll

Der erste Testmerge [346d8934](https://github.com/Nibbels/Repetier-Firmware/commit/346d89342d6125e4d60c1eba50ffddbe013aa3d0) zu [0349348b](https://github.com/Nibbels/Repetier-Firmware/commit/0349348b3c490794b1aeb5664df9531c052ad859) scheiterte in [Native #1380](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50566779124) auf X44. Das Wort 0x95a8 bei 0x12ade ist die letzte Wortadresse der Tabelle von 0x12aa0 bis ausschließlich 0x12ae0. Es verweist auf 0x12b50, wo der Code für Ursache 12 beginnt. Die lineare Disassemblierung las das Wort als vierten Watchdog-Befehl. Der damalige Canonical-Lauf #2944 wurde beim Folgecommit abgelöst.

Der [ergänzte Prüfer](https://github.com/Nibbels/Repetier-Firmware/commit/bef8a4fa13ae5ce6b2ad1ed9f3def8b9ba02fd49) verlangt den begrenzten Index, den vollständigen Tabellenaufruf, alle 32 Einträge, die zwölf Fallziele und den Standardzweig. Die Prüfung verbietet direkte Quereinstiege und verlangt weiter genau drei ausführbare Watchdog-Stellen. Die Firmwareabschaltung blieb unberührt. Die [zwölf Gegenproben](https://github.com/Nibbels/Repetier-Firmware/blob/a6dd56f6c5e697948f39be05f8f37843950d4c0e/tools/task0032-g1-event.py) einschließlich zusätzlicher Watchdog-Befehle wurden abgewiesen. Die lokale Prüfung erfasste zusätzlich die drei weiteren Native- und vier Canonical-Listings der Referenz bzw. des ersten Versuchs.

**Reproduktion des Fehlalarms.** Das ursprüngliche fehlgeschlagene Listing ist die gebundene Eingabe der Gegenproben. Nibbels/Repetier-Firmware, Artefakt 17341173453 des oben angegebenen Native-Laufs, 25.211.646 Byte, SHA-256 `21635062b4d98e3a09ef26baff1b47379947270e0372f761c6c468d4b42b275e`. [Schreiben und Rücklesen](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/50567489212) stimmten in Größe und Prüfsumme überein. Ziel war `Repetier-Firmware-Archive/new-evidence/Task0032/native-eventlog-1380-346d8934-artifact-17341173453.zip`.

### Zusätzliche Abschaltprüfung auf #2943

Die [ELF- und HEX-Prüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567838794) bindet nun die Adressen von Fehlerflag, Fortschritt, Leistungsanforderungen und Abschaltfunktion direkt an die ELF-Symbole. Sie prüft beide Befehlsfolgen bis zum Nullsetzen aller verbauten Heizkanäle und von TIMSK3. Auf allen vier Boards wurden 192 Änderungen an Befehlen oder Operanden und acht Vertauschungen zweier gültiger SRAM-Adressen erkannt.

| Board | Timer1 | COMPA | COMPB | Timer3 | Terminal |
|---|---:|---:|---:|---:|---:|
| RF1000 | 92 | 59 | 96 | 62 | 37 |
| RF2000 | 96 | 63 | 102 | 66 | 41 |
| RF2000v2 | 96 | 63 | 102 | 66 | 41 |
| RF2000-X44 | 87 | 56 | 93 | 57 | 32 |

Die Werte zählen Takte ab erster ISR-Instruktion bzw. ab SREG-Sicherung im terminalen Zweig bis einschließlich TIMSK3-Schreibzugriff. Die Portausgänge werden davor gelöscht. Es gelten die bisherigen Voraussetzungen einschließlich der beim Lesen sichtbaren Fristüberschreitung und des Nullregisters r1 im Vordergrund. Eintrittsverzug, spätere Schreiber, elektrische Wirkung und unabhängige Gesamtprüfung bleiben offen. P0 bleibt bei 19 von 48 positiven Kriterien.

Der [Folgetest zur erneuten Freigabe](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569614260) verfolgt den Kontrollfluss bei dauerhaft gesetztem Fehlerbit. [Geprüft](https://github.com/Nibbels/Repetier-Firmware/blob/3436db5aaa94e34eabf5f6c7c5104feeeb44dd46/tools/task0032-p0-rearm.py) sind der Rückgabewert der Freigabeprüfung, sein Erhalt über den Watchdog-Helfer, die beiden Varianten des PWM-Zweigs und die direkt adressierten Portzugriffe. Auch bei alten positiven Leistungswerten bleiben zehn HIGH-Stellen und vier Freigabestellen über die vier Boards unerreichbar. Alle 36 Änderungen der Kontrollwege und Datenzugriffe wurden erkannt. Verlangt sind gültiger AVR-Aufrufzustand inklusive r1, intakter Stack und regulär zurückkehrende weitere Aufrufe ohne versteckte Wiederfreigabe. Fremde Schreiber, Speicheraliase, unterbrochene Portänderungen außerhalb dieser Wege und Reset bleiben offen.

### E-Saldo bei wechselnden Segmenten auf #2943

Die [neue Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/1250a8872047045eb1743235b4b8948daff93638/tools/task0032-mixed-e.py) erfasst beliebige Folgen aus vier Längen, beiden Richtungen und beiden gerundeten Längenvarianten. Je Kalibrierung sind es 1.024 Übergänge einschließlich beider Zählrichtungen und aller 32 Anfangsphasen. Der [Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50568901994) prüft auch die extrahierte Schrittquantisierung und den Slotzähler. Für jede Zählrichtung erhält ein vollständiges Segment höchstens seine zeitanteiligen Schritte plus Differenz des gerichteten Rundungsrests. Innere Reste heben sich auf. Der Prüfer maximiert Randstücke und innerhalb eines Segments liegende Fenster getrennt.

Die Zahl gerichteter Basisschritte im Fenster von t Takten ist höchstens σ + ρ × t / T. Bei 280 Schritten/mm sind σ und ρ gleich 539/256 und 35/256, bei 256 gleich 67/32 und 1/8. T ist die aufgerundete Dauer eines Primärschritts bei der jeweiligen Obergrenze. Zwei teilweise angeschnittene Randintervalle sind enthalten.

| ECMP-Grenze in Q23 | Profilgrenze in Schritten/s | Betrag des Saldos | Durchgehend gleiches Vorzeichen und Betrag ≥ 2 in Takten | Abbau ohne Nachschub in Takten |
|---:|---:|---:|---:|---:|
| 419431 | 12000 | ≤ 36 | ≤ 1054447 | ≤ 277121 |
| 8388608 | 7000 | ≤ 25 | ≤ 1132709 | ≤ 196161 |
| 419431 | 15000 | ≤ 43 | ≤ 6740039 | ≤ 328641 |
| 8388608 | 8000 | ≤ 27 | ≤ 6414314 | ≤ 210881 |

Die Maxima gelten spaltenweise. Voraussetzungen sind die bisherigen Dienst- und Zeitannahmen, vollständige Segmente mit 9/10, 19/20, 28/29 oder 38/39 Slots und richtig zugehöriger berechneter E-Differenz ±k/256 mm für k von 1 bis 4, Fluss 1, feste Kalibrierung, Anfangsrest j/32 mit −16 ≤ j ≤ 15 und fortgeführter Quantisierungs- und ECMP-Rest. Reine Fahrten dürfen den Rest erhalten und Zeit hinzufügen. Beide Seiten der Profilübergänge einschließlich wiederverwendeter Perioden müssen die Rate einhalten, jeder innere Slot mindestens T Takte kosten und der Q16-Faktor höchstens 160 betragen oder dieselbe Vorlaufgrenze direkt gelten. Die Abbauzeit setzt aktiven Dienst bis zum Abschluss voraus. Es gibt keine allgemeine Altersgrenze für einen gehaltenen Einzelrest und keine mechanische Freigabe.

Die [acht getrennten V1-Läufe](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569044934) ermitteln den offenen Saldo aus Buchungen und tatsächlichen steigenden E-Flanken im Modell. Grundlage ist der [Flankenzähler](https://github.com/Nibbels/Repetier-Firmware/blob/4e30aea5df30dff30514c72f0d1c797cdbbd5110/tools/task0032-v1-balance.py). Ein Vorzeichenwechsel trennt zwei Zeitabschnitte. Bei 60 mm/s Vorgabe lag der Saldo zwischen −2 und +2, bei 75 zwischen −2 und +3. Beträge ab zwei hielten höchstens 5.758 bzw. 6.046 Takte an, genau eins höchstens 1.132.281 bzw. 3.645.196 Takte. Das ist die Dauer einer Saldenklasse. Die Flanke und die Abbuchung im SRAM liegen zeitlich auseinander. Alle acht Endsalden und Vorläufe sind null.

### Empfang während der ADC-Veröffentlichung auf #2943

[Alle vier verknüpften Prüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50570159286) reproduzieren die bisherigen [FIFO-Ketten](Task0032-timer-startup.md#empfangsketten-und-belegter-fifo). Für die [zusätzlichen Fälle](https://github.com/Nibbels/Repetier-Firmware/blob/b829fb2dfbf0fe23bd7ed523f8e8621b3b5671ce/tools/task0032-wait-events.py) gelten derselbe Dienstumfang pro Kette, 640 Takte Mindestabstand je Zeichen und folgende zusätzliche Voraussetzungen.

- Fortlaufender PWM-Vergleich alle 4.096 Takte mit höchstens einer Periode Startverzug, ungestörter Timer3 bei Teiler 256 und mindestens eine verwertete Messung je vier Aufrufe seit der letzten Veröffentlichung. Diese enthielt eine Beobachtung des gelöschten TOV3 oder ein Löschen. Bis zum heutigen RETI sind höchstens (32 × 4 + 1) × 4.096 + 1.199 = 529.583 Takte möglich. Selbst ein bei Eintritt gesetztes Flag erlaubt nur eine Behandlung, da zwei neue Überläufe mindestens 16.777.216 Takte Abstand hätten. Die erste Veröffentlichung ist ausgenommen.
- Zusätzlich synchron heißt hier, dass die Veröffentlichung jeweils auf einen durch vier teilbaren Aufruf ab Heizphase null fällt. Das gilt etwa bei anfangs leeren Zählern und einer fertigen Wandlung je Aufruf. Der alte Zähler ist dann ungleich null und im neuen ist Bit 2 gelöscht. ADC-Veröffentlichung fällt damit weder auf den Heizrahmenbeginn noch auf die schnelle Tastenprüfung. Bereits eine oder zwei verpasste Wandlungen können die Zuordnung ändern. Die rechtzeitige Neuprogrammierung von OCR0B allein beweist die Synchronität nicht.

| Leerer FIFO, je ein PWM-Dienst und genannte Konkurrenz | Erste UDR-Lesung spätestens | Letztes RX-RETI spätestens |
|---|---:|---:|
| Vordergrund, Überlauf und TX, freie ADC-Phase | 1248 | 1483 |
| Vordergrund, E und TX, synchron | 1258 | 1493 |
| Vordergrund, E und Überlauf, synchron | 1255 | 1490 |
| CMP, TX, synchron | 1202 | 1439 |
| CMP, Überlauf, synchron | 1199 | 1436 |

Alle Werte in CPU-Takten ab erstem Zeichen, höchstens drei Zeichen je Kette. TX umfasst auch einen schon laufenden Rest. Ist ein Byte bei PWM-Auswahl bereits ungelesen und das zweite bis zum PWM-Ende da, reichen ohne weitere Konkurrenz und mit höchstens fünf Takten nach RETI folgende Altersgrenzen ab Fertigstellung des ersten Bytes bis PWM-Auswahl. Über alle Boards sind es 42 Takte mit zwei möglichen Flagbehandlungen, 223 mit dem Zeitnachweis seit letzter Veröffentlichung und 409 bei zusätzlicher Synchronität. Die bisherige Rechnung ohne ADC bleibt erhalten.

### Hostprotokolle und gemeinsamer Port

[Prüfer 1a2578a2](https://github.com/Nibbels/Repetier-Firmware/tree/1a2578a2fbc2ee7908c920152fdd2244b0929881/tools) und [Wiederholung auf #2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50571448929/job/156044105616). Beide Prüfungen sind zusätzliche Nachweise. Das P0-Ergebnis bleibt 19 von 48.

- **Host.** Der [Launcher](https://github.com/Nibbels/Repetier-Firmware/blob/32aaa27be99367a2d2836580fc2b2e042d80c9e8/tools/task0003-baseline.py#L52-L68) aus dem [ursprünglichen Auftrag](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613411/job/153981267376) ergibt 253 Python-Aufrufe, vier Compiler- und Programmaufrufe und die Compilerabfrage. Deren Reihenfolge stimmt mit der Befehlsliste und dem Jobprotokoll überein. Mit der Liste sind es 259 Textpfade. SHA-256 der sortierten Pfade mit LF als Trenner ohne Abschluss-LF ist `81ff2f310a302efc04d3e3c956f7d44df3f550c1a5b18a9d424d878494517767`. Acht Ausgaben sind erwartungsgemäß leer. Unterhalb der Archivbindung wurden 261 Auslassungen einschließlich der beiden Programme, 251 unerwartete Leerungen und sieben Vertauschungs-, Ergebnis- oder Identitätsfehler erkannt. Das Inventar bewertet nicht den Inhalt jedes Tests. Der alte P0-Prüfer erwartet 87 Pfade.
- **PORTH.** Auf RF2000 und v2 teilen sich das Licht und der zweite Heizkanal PH6. Der verknüpfte RGB-Schreiber sichert SREG, sperrt vor dem Lesen und stellt SREG nach dem Schreiben wieder her. Alle Verzweigungen bis zum Zugriff ergeben nur Masken für PH3–5. Für 256 Portwerte und je acht mögliche Masken bleibt PH6 erhalten. Die lokale Sperre umfasst acht Takte einschließlich CLI und Wiederherstellung, bei der Initialisierung 16. Der Resetpfad setzt den bestehenden gesperrten Aufruf voraus. Das X44-Bild enthält ebenfalls den RGB-Schreiber, RF1000 hat kein solches Symbol. Je neun veränderte Zugriffe und Kontrollwege wurden in den drei RGB-Bildern verworfen. Gültige Funktionseinstiege, Stack und korrekte Registerzuordnung sind vorausgesetzt. Andere indirekte Schreiber und elektrische Wirkung bleiben separat.

### Laufende Qualifikation

Der [Testmerge ad576442](https://github.com/Nibbels/Repetier-Firmware/commit/ad576442c8c9f0f836c51a27762f39fc308b0424) bestand Simulation #1901. [Canonical #2945](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567354699) erkannte die geänderte Prüfsumme von Printer.cpp. [Native #1381](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50567354728) stoppte daraufhin beim Paarvergleich. In den 16 Eingaben hatte sich ausschließlich diese Datei geändert. Die beiden Kürzungen erfolgen vor dem Einreihen und verändern weder Segmentveröffentlichung noch Basisschritte oder Ausführung eines Abbruchpräfixes. Jede Zeitrechnung benötigt weiterhin das tatsächlich eingereihte vollständige Manifest. Der [Test-Commit](https://github.com/Nibbels/Repetier-Firmware/commit/209d6430cdc14b320905943ada03feacb7771b1b) dokumentiert diese Prüfung. Die [Wiederholung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569309448) bestätigte die alte Ablehnung und bestand mit der neuen Bindung 168 Manifeste, je 21.504 Teil- und Abbruchfenster sowie drei Gegenproben.

[PR-Stand 209d6430](https://github.com/Nibbels/Repetier-Firmware/commit/209d6430cdc14b320905943ada03feacb7771b1b) und [Testmerge bab44f80](https://github.com/Nibbels/Repetier-Firmware/commit/bab44f808aac1b41ac08cf2ff8ed40b404997d8f). [Simulation #1902](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262261) bestanden. [Canonical #2946](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262276) und [Native #1382](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262252) beim Schreiben noch offen. [Die Referenzkontrolle](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50566613043) reproduziert alle 84 festen Ankünfte auf RF2000v2 mit mindestens acht Takten Reserve, den offenen Rückschritt auf RF2000 und dessen Ausgleich. In diesem Fall kommt die Quittung 18 Takte vor dem Rückimpuls.

Vor der Integration müssen die drei Pflichtläufe und die ergänzenden Vergleiche auf genau dem vorgesehenen Stand ausgewertet sein. Dazu gehören die 400 Bewegungsfolgen, die Paarauswertung mit Stack und Zeitgrenzen, die vollständigen 60- und 75-mm/s-Spuren, die festen und adaptiven V2-Ankünfte sowie alle drei Prüfungen mit offenem Saldo und ausdrücklichem Abschluss. Keine Hardware- oder Veröffentlichungsfreigabe.

### Timer1 im mittleren Bewegungsfenster

Die [acht Messläufe](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50571761758) auf #2943 zählen bei 75 mm/s die [Timer1-Aufrufe](https://github.com/Nibbels/Repetier-Firmware/blob/e0c6817613673880cbca0661198ceca12ffad329/tools/task0032-v1-detail.py) zwischen der ersten und letzten X-Flanke der Zeilen N79–206 einschließlich beider Aufrufe. Bei 75 mm/s und 0,0625 mm je Zeile sind das 128 erste, 963 innere und 128 letzte Flanken. Die letzten Schritte beanspruchen 496.531–497.768 Takte, die inneren 1.398.294–1.423.508. Einschließlich der ersten Schritte und gegebenenfalls eines Aufrufs ohne X belegt allein Timer1 2.100.515–2.127.359 Takte. Für 128 × 19 Byte bei 20.000 B/s wären 1.945.600 Takte für **alle** Arbeiten verfügbar. Diese Unterdeckung gilt für den gemessenen Ablauf. Die verschachtelten Interrupts sind herausgerechnet. Das Fenster der Befehlsausführung liegt zeitlich anders und darf nicht addiert werden.

### Bedingte Grenze bei bereits anstehender Abschaltung

Ab sichtbarem, bis zur Auswahl ununterbrochen zugelassenem Timer3-Vergleich bleiben im Modell von #2943 höchstens 15.023 / 15.930 / 15.930 / 15.092 Takte bis zum letzten LOW-Schreibzugriff in der Reihenfolge RF1000 / RF2000 / RF2000v2 / X44. Ab Vergleichsgleichheit kommen bis zu 256 Takte hinzu. Das ist eine Herleitung aus den verknüpften Befehlen und Interruptgraphen, keine gemessene Abschaltzeit.

Für ein Fenster von 16.000 Takten werden ein bereits laufender Timer1 und ein alter nicht verschachtelnder Vektor belastet. Neu ausgewählte Timer1-, COMPA-, COMPB- und Timer3-Pfade schalten direkt ab. Es bleiben höchstens zwei Überläufe, 30 RX, 27 sendende und 28 leere UDRE einschließlich Vorbelegung. Leere UDRE sperren sich selbst bis zum nächsten Dateneintrag. 91 mögliche offene Befehle enthalten vier zusätzliche Plätze für Rückkehr und Ränder. Für längere Pfade werden die Tabellen bis 63 an einem offenen Befehl geteilt. Nur der letzte Abschnitt eines zurückkehrenden Timer1 muss am RETI enden. Jede gültige Teilung liefert eine obere Grenze. Der größte Gesamtwert ab sichtbarem Flag liegt 70 Takte unter dem Fensterende.

Vorausgesetzt sind 16 MHz im Wachzustand, die modellierten Vektoren und Speicherzugriffe, Timer1-Selbstausschluss, normale Ausführung ohne Widerruf, RX-Abstand mindestens 600 und TX mindestens 640 Takte. EEPROM-Lese- und Schreibimpulse und andere im Graphen fehlende Wartezeiten sind auch beim Eintritt ausgeschlossen. Bei RX-Abstand 480 scheitert die Rechnung auf beiden RF2000-Grundvarianten, bei 400 oder TX-Abstand 512 auf allen vieren. Das belegt Grenzen dieser Rechnung. Der bisherige allgemeinere A73-Wert, die Prüfung auf Wiedereinschalten, die Zulässigkeit der Annahmen im Gesamtbetrieb und der offene P0-Status bleiben bestehen.
