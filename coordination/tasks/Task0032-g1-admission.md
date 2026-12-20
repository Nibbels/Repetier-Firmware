# Task0032 · G1-Ziele und Vorschub

## Ergebnis der Integration von #300

1. **Frage.** Verbessert #300 die vollständigen G1-Spuren bei unveränderten Empfangs-, Abschalt- und Bewegungsgrenzen?
2. **Qualifizierter Stand.** [86be2fd4](https://github.com/Nibbels/Repetier-Firmware/commit/86be2fd4733372f949532f8330575ade98598ae8) mit [Canonical #2951](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579558059), [Native #1387](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579558031) und [Simulation #1907](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579558063). Die vier Canonical-ELFs sind bytegleich mit [Testmerge 89714f1a](#exakte-qualifikation-von-pr-300).
3. **Ergebnis.** Die Prüfer erfassen beide Zeitreihenfolgen beim Lesen des DMS-Status. Alle acht V1-Fahrten enden bilanziell korrekt. Eine spätere, engere Phasensuche deckte auf diesem Stand einen Verlust beim Warten auf die letzte E-Flanke auf. [Früherer Einstieg](https://github.com/Nibbels/Repetier-Firmware/blob/bae3ace8788325e38a5e8952bf0d95d2435ed7d7/coordination/tasks/Task0032-g1-admission.md).
4. **Fortsetzung.** [E-Nachlauf und Empfang auf #301](Task0032-e-wait-checks.md) und [Aufgabenakte bei der Integration von #301](https://github.com/Nibbels/Repetier-Firmware/blob/2776ff9fa2173a129adfd73756faa02ba337a3c4/coordination/tasks/Task0032.md). Die all75-Spur unterschreitet das Durchsatzziel. [Y-Versatz](Task0032-y-sample.md) und mechanische Abnahme bleiben offen.

| Archiv von #300 nach dem Merge | Artefakt | Byte | SHA-256 |
|---|---:|---:|---|
| Canonical | 17348456123 | 90.596.317 | `ad47dec0dfaed6588f427f9cd6095a0c55f74e534cc0ebf516300915ff5f5f12` |
| Native | 17348466048 | 31.346.723 | `c15967908224495f455d0083817fd8e77c474e24fed0d58d1e5ad77300143cf8` |

## Voruntersuchung vom 20. Dezember 2026

[PR #300](https://github.com/Nibbels/Repetier-Firmware/pull/300) war ein Entwicklungskandidat für den gemeinsamen Arbeitsbereich 0032/0039/0044. Die Referenz [#2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613411) bleibt der integrierte Firmwarestand. Der Vergleich der Git-Bäume bis zur Basis [e85202a6](https://github.com/Nibbels/Repetier-Firmware/commit/e85202a6b448db744b06d07fcbdf8ec6d21c3ccf) zeigt ausschließlich acht Dokumentationspfade.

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

[Alle vier verknüpften Prüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50570159286) reproduzieren die bisherigen [FIFO-Ketten](https://github.com/Nibbels/Repetier-Firmware/blob/2776ff9fa2173a129adfd73756faa02ba337a3c4/coordination/tasks/Task0032-timer-startup.md#empfangsketten-und-belegter-fifo). Für die [zusätzlichen Fälle](https://github.com/Nibbels/Repetier-Firmware/blob/b829fb2dfbf0fe23bd7ed523f8e8621b3b5671ce/tools/task0032-wait-events.py) gelten derselbe Dienstumfang pro Kette, 640 Takte Mindestabstand je Zeichen und folgende zusätzliche Voraussetzungen.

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

[PR-Stand 209d6430](https://github.com/Nibbels/Repetier-Firmware/commit/209d6430cdc14b320905943ada03feacb7771b1b) und [Testmerge bab44f80](https://github.com/Nibbels/Repetier-Firmware/commit/bab44f808aac1b41ac08cf2ff8ed40b404997d8f). [Simulation #1902](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262261) bestanden. [Canonical #2946](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262276) beim X44-Statusbit abgebrochen. [Native #1382](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262252) bestanden. [Die Referenzkontrolle](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50566613043) reproduziert alle 84 festen Ankünfte auf RF2000v2 mit mindestens acht Takten Reserve, den offenen Rückschritt auf RF2000 und dessen Ausgleich. In diesem Fall kommt die Quittung 18 Takte vor dem Rückimpuls.

Vor der Integration müssen die drei Pflichtläufe und die ergänzenden Vergleiche auf genau dem vorgesehenen Stand ausgewertet sein. Dazu gehören die 400 Bewegungsfolgen, die Paarauswertung mit Stack und Zeitgrenzen, die vollständigen 60- und 75-mm/s-Spuren, die festen und adaptiven V2-Ankünfte sowie alle drei Prüfungen mit offenem Saldo und ausdrücklichem Abschluss. Keine Hardware- oder Veröffentlichungsfreigabe.

### Timer1 im mittleren Bewegungsfenster

Die [acht Messläufe](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50571761758) auf #2943 zählen bei 75 mm/s die [Timer1-Aufrufe](https://github.com/Nibbels/Repetier-Firmware/blob/e0c6817613673880cbca0661198ceca12ffad329/tools/task0032-v1-detail.py) zwischen der ersten und letzten X-Flanke der Zeilen N79–206 einschließlich beider Aufrufe. Bei 75 mm/s und 0,0625 mm je Zeile sind das 128 erste, 963 innere und 128 letzte Flanken. Die letzten Schritte beanspruchen 496.531–497.768 Takte, die inneren 1.398.294–1.423.508. Einschließlich der ersten Schritte und gegebenenfalls eines Aufrufs ohne X belegt allein Timer1 2.100.515–2.127.359 Takte. Für 128 × 19 Byte bei 20.000 B/s wären 1.945.600 Takte für **alle** Arbeiten verfügbar. Diese Unterdeckung gilt für den gemessenen Ablauf. Die verschachtelten Interrupts sind herausgerechnet. Das Fenster der Befehlsausführung liegt zeitlich anders und darf nicht addiert werden.

### Bedingte Grenze bei bereits anstehender Abschaltung

[Prüfer und Gegenproben auf #2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50572532478). Ab sichtbarem, bis zur Auswahl ununterbrochen zugelassenem Timer3-Vergleich bleiben im Modell von #2943 höchstens 15.023 / 15.930 / 15.930 / 15.092 Takte bis zum letzten LOW-Schreibzugriff in der Reihenfolge RF1000 / RF2000 / RF2000v2 / X44. Ab Vergleichsgleichheit kommen bis zu 256 Takte hinzu. Das ist eine Herleitung aus den verknüpften Befehlen und Interruptgraphen, keine gemessene Abschaltzeit.

Für ein Fenster von 16.000 Takten werden ein bereits laufender Timer1 und ein alter nicht verschachtelnder Vektor belastet. Neu ausgewählte Timer1-, COMPA-, COMPB- und Timer3-Pfade schalten direkt ab. Es bleiben höchstens zwei Überläufe, 30 RX, 27 sendende und 28 leere UDRE einschließlich Vorbelegung. Leere UDRE sperren sich selbst bis zum nächsten Dateneintrag. 91 mögliche offene Befehle enthalten vier zusätzliche Plätze für Rückkehr und Ränder. Für längere Pfade werden die Tabellen bis 63 an einem offenen Befehl geteilt. Nur der letzte Abschnitt eines zurückkehrenden Timer1 muss am RETI enden. Jede gültige Teilung liefert eine obere Grenze. Der größte Gesamtwert ab sichtbarem Flag liegt 70 Takte unter dem Fensterende.

Vorausgesetzt sind 16 MHz im Wachzustand, die modellierten Vektoren und Speicherzugriffe, Timer1-Selbstausschluss, normale Ausführung ohne Widerruf, RX-Abstand mindestens 600 und TX mindestens 640 Takte. EEPROM-Lese- und Schreibimpulse und andere im Graphen fehlende Wartezeiten sind auch beim Eintritt ausgeschlossen. Bei RX-Abstand 480 scheitert die Rechnung auf beiden RF2000-Grundvarianten, bei 400 oder TX-Abstand 512 auf allen vieren. Das belegt Grenzen dieser Rechnung. Der bisherige allgemeinere A73-Wert, die Prüfung auf Wiedereinschalten, die Zulässigkeit der Annahmen im Gesamtbetrieb und der offene P0-Status bleiben bestehen.

### Überlappung im Statusbit

Auf [#2946](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50569262276/job/156037130179) beginnt das Statusbyte auf X44 bei Takt 2.079.957. Der Wandler wird 43 Takte später fertig. Damit ist der erste gelesene Wert des ST/BSY-Bits bei einem modellierten SCL-Takt von 160 CPU-Takten offen. Der [Regressionstest](https://github.com/Nibbels/Repetier-Firmware/commit/08dd38d3a4961f1d1f7c2832b0c26f689d36438e) verlangt im strikten Modus weiter die Ablehnung. Nur für diese Art Überlappung beim ersten Messvorgang im separaten 20-kB/s-Empfangstest werden beide vollständigen Abläufe untersucht. Die Zeitvorgaben sind gleich. Das Statusbyte entscheidet, ob nochmals abgefragt wird. Die beiden älteren Datenbytes bleiben erhalten. Nur die getrennte Abfrage des Ergebnisses darf einen Wert veröffentlichen.

Lokal mit den vier ELF-Dateien aus #2946 und den geänderten Prüfern bestanden zehn Läufe. X44 kombiniert beide Statuswerte mit beiden Reihenfolgen des alten Compare-Ereignisses. Alle vier Fälle verarbeiten 1.728 Bytes, höchstens 110 gleichzeitig offen, und liefern genau einmal −1.234 bei 137 oder 141 ms. Die anderen Boards bestehen je zwei Reihenfolgen. Die Negativtests verlangen auch bei einer gleichzeitigen TX-Fertigstellung beide TX-Reihenfolgen für den jeweils betroffenen Statuswert. Die Last enthält 1.600 Kommentarbytes und belegt keinen entsprechenden G1-Durchsatz.

Der [neue Testmerge 89714f1a](https://github.com/Nibbels/Repetier-Firmware/commit/89714f1a2b943adc41dd272ca5531eb0da54297a) enthält gegenüber #2946 nur die Prüfer, zwei Regressionssätze und den Wiedereinstieg. [Simulation #1903](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573533736) bestanden. [Canonical #2947](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573533773) und [Native #1383](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573533727) laufen.

### M400 auf X44

Die [feste Kontrolle](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573582494/job/156050825367) auf dem unvollständig qualifizierten Stand #2946 reproduziert eine veränderte Reihenfolge. Die Quittung kommt bei 8.015.616, der Rückimpuls beginnt bei 8.016.052, endet bei 8.016.083 und der Saldo wird bei 8.039.932 als leer bestätigt. Die Ausführung endet bei 8.040.174. Die Quittung liegt 436 Takte vor der steigenden Flanke. Der Prüfer bindet die komplette Folge an die ELF-Prüfsumme, alle früheren Kontrollen bleiben erhalten. Die Quittung bestätigt den Befehlseingang. Der Abschluss verlangt im Versuch weiterhin genau einen Rückimpuls, den Saldo null und die erfolgreiche Rückkehr des Wartepfads.

### Aufwand am Segmentende auf #2943

Im [Messlauf auf RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50572923794) entfallen 74.052 der 496.531 Timer1-Eigentakte der letzten Schritte auf den Textbereich von `__udivmodsi4`. Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/d651dc9fba56e4246d529811c5403adf776b6beb/tools/task0032-v1-text.py) zieht vor der Zuordnung jede geschachtelte Laufzeit ab und gleicht die Summe mit dem separaten Fenster ab. Bei 114 der 128 Übergänge ist der bisherige Bremshorizont h auch für die neue Bewegung exakt. Zehn Vorschläge weichen ab und vier sind nicht verwendbar. Die Prüfung mit d = 2a und c = vMax² lautet 0 ≤ h·d − c < d. Für 1 ≤ h < 4.096 und d < 2²⁰ läuft das Produkt in 32 Bit nicht über. Die 74.052 Takte entsprechen 3,53 % des gemessenen Timer1-Bewegungsfensters. Selbst die vollständige Beseitigung der Division reicht dort für 20.000 B/s nicht aus. Ein Firmwareumbau allein für die Wiederverwendung ist damit vorerst zurückgestellt.

### Rückschritte unter Advance

[Sechs vollständige Wiederholungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50575117951) der Folge all75 an 280 Schritten/mm vergleichen die verknüpften Programme aus #2943 und #2946. Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/1adde1b4a8154194db6c5aaa349bf568e55b6ad1/tools/task0032-v1-directions.py) koppelt jede E-Flanke an die vorherigen Basis- und Lead-Anforderungen und die zeitlich letzte X-Flanke. Die sechs Vorzeichenfolgen stimmen mit den unabhängigen Ratenläufen einzeln per SHA-256 überein. Alle Salden ergeben +280 Schritte, anschließend keine offene Forderung und kein Lead.

| Board | Rückschritte alt → neu | Richtungswechsel alt → neu | Kürzester Abstand zur vorigen oder folgenden E-Flanke in Takten alt → neu |
|---|---:|---:|---:|
| RF1000 | 13 → 15 | 11 → 17 | 2.560 → 2.558 |
| RF2000 | 14 → 13 | 13 → 15 | 2.595 → 2.614 |
| RF2000-X44 | 12 → 13 | 13 → 15 | 2.558 → 2.561 |

Jede neue Rückwärtsfolge beginnt nach einer Lead-Absenkung seit der vorhergehenden Vorwärtsflanke. Der Saldo unmittelbar vor jedem Rückschritt ist −1 oder −2. Die kleinste beobachtete Lücke 2.558 liegt über der kalibrierten Untergrenze 2.305. In allen sechs Läufen folgen genau zwei Rückschritte nach X-Ende. Davor liegen drei weitere Rückschritte bei N270. Die übrigen liegen bei N55 bis N86, auf dem neuen RF1000 konkret bei N58, 60, 62, 64, 66, 68, 70, 72, 85 und 86. Auf diesem Board gibt es zwei zusätzliche Rückschritte und drei zusätzliche Rückwärtsfolgen. Der Unterschied betrifft damit die zeitliche Verteilung unter Advance. Die Endsumme allein hätte ihn verdeckt. Das ist eine offene Qualitätsfrage für H1. Ein allgemeiner Grenzwert für die Häufigkeit folgt daraus nicht.

[RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573582475) verwendet separat 256 Schritte/mm und bleibt bei acht Rückschritten mit drei Wechseln. Für den neuen Testmerge sind die ELF- und Vorzeichenidentitäten noch zu vergleichen.

### Zusätzliche Teilprüfungen

- [RX-Ketten mit gleichzeitigen Timerdiensten](Task0032-rx-stream.md) auf allen vier Referenzbildern im [GitHub-Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50575578063). Der knappe Fall 1.275 von 1.280 Takten bleibt von den ausgewiesenen Betriebsbedingungen abhängig.
- [Achsen, Auflösung und Geschwindigkeitsgrenzen](Task0032-domain-2946.md) mit [reproduzierbarem Rechenmodell](https://github.com/Nibbels/Repetier-Firmware/blob/eddcb51938f5630ae4ac68277fcafd6cb3017c8f/tools/task0032-domain.py). Die Tabellen enthalten nominale Achsraten, keine Garantie der erreichten Schrittfrequenz.
- [Separater Folgeentwurf #301](https://github.com/Nibbels/Repetier-Firmware/pull/301) auf [e02ee6c2](https://github.com/Nibbels/Repetier-Firmware/commit/e02ee6c207031a0f06998e0a6e50f692a7d56c60). Die gültigen Einzelwerte für Vorschub und Schritte/mm können zusammen eine nicht darstellbare Periode ergeben. Vor dem Speichern und vor der Ausgangsfreigabe sind alle betroffenen Paare zu prüfen. Der [erste Testmerge](https://github.com/Nibbels/Repetier-Firmware/commit/57c9fb6f71657d03484031495a4aad39d7a1149c) dient der Vorprüfung. Die Reihenfolge für Main bleibt #300 vor #301.

### Indirekter Schreibzugriff bei geschützten Schritten

Bei `ZMotion::guardedRise` erhält die Funktion einen Portzeiger für den letzten Schreibbefehl. Die Liste der direkten Schreibzugriffe erfasst dieses `ST Z,r22` nicht. Aus dem gemeinsamen ELF- und HEX-Abbild ergeben sich genau drei Aufrufe in `StepExecutor::performMove<0>`. Die Argumente setzen X auf PF0, Y auf PF6 und Z auf PL3 beim RF1000 bzw. PF3 bei den übrigen Varianten. Die Prüfroutine kontrolliert explizite Sprünge, übersprungene Instruktionen, Sprungtabellen, die Reihenfolge der Registerladungen und die Instruktionen vom Eintritt bis zum Schreibbefehl. Der Speicherrückweg schreibt einzeln adressiert in den SRAM.

Auf #2943 und #2946 bestanden alle acht Bildprüfungen. Pro Bild fallen zwölf veränderte Befehle und zwölf unzulässige Kontrollflusskanten auf. Voraussetzungen bleiben intakter Stack und ABI, gültige Objektadressen sowie die separat geprüften indirekten Sprünge bei Startup, Tabellen und Terminalpfaden. Das Ergebnis gilt für den einzelnen Portzugriff. Es zertifiziert weder die übrigen Zeiger noch die physische Impulsdauer. Aufruf mit gesetztem `TARGET_SHA` und `ZIP_SHA` über `python3 tools/task0032-p0-step-pin.py firmware.zip "$checkout"`.

### Start und terminale Abschaltung

Die [Kontrollflussprüfung](Task0032-H3-control.md) ordnet die fünf Stackbytes vor main, 13 Schaltertabellen mit 269 Zielen und drei Abschaltkontexte den heutigen Instruktionen zu. Die historischen Werte 3/16/2 bleiben an ihre früheren Programme gebunden. Auf #2943 und #2946 bestanden acht vollständige Prüfungen und insgesamt 64 Gegenproben sowie neun Gegenbeispiele an den Tabellenwächtern. Der P0-Status bleibt unverändert offen. [Panel-Zusatz und RX-Ketten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50576251746) bestanden auch mit der echten Graphbibliothek auf den vier Referenzbildern.

### Queue-Ende und erreichbare ECMP-Domäne

Der alte synthetische Gegenfall setzte bei jedem Basisschritt eine vollständige zusätzliche E-Flanke an. Das ist keine erreichbare BedMesh-Eingabe. Der gebundene [Domänenprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/e52008056c705614a5c03552175c69c131b95e14/tools/task0032-ecmp-domain.py) liest die Konfiguration und die erzeugten Fälle direkt aus dem exakten Archiv. Der Fade-Multiplikator ist 20; der größte zulässige Q23-Anteil ist 419.430/8.388.608, also kleiner als fünf Prozent. Für jeden gültigen Anfangsrest gilt damit `(2^23-1) + 20*419430 < 2*2^23`: In 20 Basisschritten kann höchstens eine zusätzliche E-Flanke entstehen, nicht eine je Schritt.

Auf dem Kandidaten wurden beim größten Verhältnis je Board sechs verschachtelte Fälle mit zusammen 576 angebotenen und 576 gelesenen Bytes ohne Verlust ausgeführt. Die gemeinsam belasteten Fälle bei Verhältnis null verbrauchten auf RF1000, RF2000 und RF2000v2 je 3.456/3.456 Bytes sowie auf X44 mit beiden ADS-Statusfolgen 6.912/6.912 Bytes ohne Verlust. Der [gepaarte Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579011909) bindet Archiv, Merge-SHA, Quellmarken und diese Zahlen. Er widerlegt den permanenten Doppeltritt als reale BedMesh-Eingabe, ist aber keine vollständige Zusammensetzung aus maximalem ECMP, sämtlicher Hardwarelast und beliebiger Hostfolge. `releaseProof` bleibt deshalb falsch.

### Exakte Qualifikation von PR #300

Geprüft ist Head [08dd38d3](https://github.com/Nibbels/Repetier-Firmware/commit/08dd38d3a4961f1d1f7c2832b0c26f689d36438e) im Testmerge [89714f1a](https://github.com/Nibbels/Repetier-Firmware/commit/89714f1a2b943adc41dd272ca5531eb0da54297a). [Canonical #2947](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573533773), [Native #1383](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573533727) und [Simulation #1903](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50573533736) sind grün. Das Canonical-Artefakt 17346421003 hat 90.596.122 Byte und SHA-256 `11c459288b3e82786a6cda0813e5d16c82138ce0788aaf4268fcb97d41fda0fe`; das Native-Artefakt 17345552989 hat 31.347.014 Byte und SHA-256 `e7f359617f78ee895baa3204d3becf490e33fd8eb0f5e698b41c7cd0487f3afc`. Beide `summary.json` nennen genau den Testmerge und keine Fehler.

| Board | Flash | SRAM | Stackreserve vor Stack |
|---|---:|---:|---:|
| RF1000 | 245.764 | 5.591 | 2.601 |
| RF2000 | 252.648 | 5.723 | 2.469 |
| RF2000v2 | 252.608 | 5.743 | 2.449 |
| RF2000-X44 | 247.578 | 5.591 | 2.601 |

Gegen #2943 sind es auf allen vier Varianten +74 Byte Flash und 0 Byte SRAM. Die ergänzenden, exakt an dasselbe Paar gebundenen Prüfungen sind grün:

- [V1 all60/all75 auf vier Boards](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50577445006)
- [84 feste Phasen und beide Betriebsarten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50577445030)
- [15 adaptive sowie vier gehaltene/M400-Fälle](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50577445035)
- [V2 mit beiden ADS-Statusfolgen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50578117541)
- [400 strenge Bewegungsprojektionen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50577445039)
- [Paar, Ressourcen, Stack, Zeit und ECMP-Domäne](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50579011909)
- [gemeinsame Leerlaufannahme](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50578117562)

Alle acht V1-Spuren enden ohne offenen E-Saldo und ohne offenen Lead. Bei all75 ist die Nettosumme auf RF1000, RF2000 und X44 jeweils 280, auf RF2000v2 256. Der RF2000v2-Prüfer bindet die ELF-Prüfsumme `744fc3b32bba2d4416b7562cf3f60e64bff53ebe61e2dd094ac6a299739a30fe` als Einheit und zählt acht Rückschritte, drei Richtungswechsel und zwei terminale Rückschritte. Damit bleibt der vorzeichenbehaftete Rest über Pausen erhalten und wird bis zum expliziten Abschluss ausgeglichen; es gibt keine Korrektur nach Druckende oder Motor-Aus und keinen aufsummierten Fehler.

Die tatsächliche vollständige RX-Rate unter Hostkredit liegt in diesen all75-Spuren zwischen 3.906,63 und 4.013,71 Byte/s, die Quittungsrate zwischen 3.838,27 und 3.938,05 Byte/s. Der bereits gemessene mittlere G1-Aufwand überschreitet weiter das Gesamtbudget für 20.000 Byte/s. Aus #300 folgt daher ausdrücklich keine 20-kB/s-Freigabe.

Die P0-Wiederholung auf den neuen Bildern bleibt bei 19 von 48 positiven Kriterien. Abschaltwege, Maskierung, Wiederfreigabesperren und Gegenproben bestanden; eine unabhängige P0-, Hardware- oder Veröffentlichungsfreigabe folgt daraus nicht. Der Kandidat ist damit für den Entwicklungszweig qualifiziert, während reale Hochlastkommunikation, Mechanik und die vollständige P0-Freigabe offen bleiben.
