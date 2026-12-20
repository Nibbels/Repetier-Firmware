# Task0032 · Zeit bis zum Abschalten eines Heizausgangs

Der bestehende A73-Nachweis enthält die vollständige Dauer von `revokeHeaterLocked` mit gesperrten Interrupts einschließlich Unteraufrufen und RET. Damit lässt sich auch der kürzere Abschnitt vom Lesen des Timer3-Zählers bis zum PORT-Löschen im selben Aufruf nach oben begrenzen. Der zweite Prüfer kontrolliert für jeden bestückten Kanal, dass der entsprechende PORT vor der Rückkehr tatsächlich auf Low geschrieben wird.

| Bild | Prüfung der Heizfristen | Gesamter Einzelaufruf | Ab CLI bei Leistung null | Ab CLI bis Ende des letzten Einzelaufrufs der Gruppe | Kompletter Gruppenaufruf bei I=0 |
|---|---:|---:|---:|---:|---:|
| RF1000 | 92 | 182 | 188 | 377 | 388 |
| RF2000 | 116 | 209 | 215 | 646 | 657 |
| RF2000v2 | 116 | 209 | 215 | 646 | 657 |
| RF2000-X44 | 87 | 174 | 180 | 361 | 372 |

Hergeleitete Obergrenzen in CPU-Takten bei 16 MHz, bestätigt für #2943, #2946, #2947 und #2952. Ein erfolgreicher aktiver Fristvergleich verlangt 5 bis 12500 verbleibende Timer3-Ticks. Bei Teiler 256 und ungünstiger Phase sind vier volle Ticks oder 1024 CPU-Takte verfügbar. Die Obergrenze von 209 Takten für die Einzelroutine entspricht 13,0625 µs. Auch die 646 Takte für den gemeinsamen Aufruf ab CLI bleiben darunter. Die Gruppenrechnung enthält CLI und pro fest eingebautem Kanal LDI, CALL und die vollständige Einzelroutine. Die positive Heizfreigabe, bereits fällige Abläufe vor dem Sperren, die Verzögerung bis zur Ausführung des Befehls und die elektrische Schaltzeit benötigen eigene Nachweise.

`H3_REVOKE=1` ergänzt den normalen Lauf von `tools/task0032/h3_control.py` um den Abgleich aller direkten und aufgelösten indirekten Eingänge mit den gesperrten A73-Aufrufen. Die Prüfung kontrolliert die CLI-Stellen, die Reihenfolge der Kanäle, den Timer3-Zählerzugriff und die Vergleichskonstanten. Acht Gegenproben je Bild verfälschen Eingänge, Sperren, Fristvergleich oder den A73-Nachweis. Ohne den Schalter bleibt die bisherige Ausgabe bestehen.

## Widerruf auf dem gelinkten Programm

Die [Pfadprüfung](../../tools/task0032-point5/revoke_paths.py) verwendet denselben [ELF-Leser](../../tools/task0032-point5/grant_paths.py) wie die lokale Prüfung einer positiven Freigabe. Die Zuordnung von Kanal und Anschluss stammt aus der getrennten Ausgangsprüfung. Die Kontrolle bindet die Maschinenbytes an das Disassembly, löst Sprünge und den einzigen Aufruf von `checkHeaterLeases` auf und prüft je Kanal beide Werte von `SampleMatch` bei Rückkehr aus diesem Aufruf. Die Nachbedingungen beziehen sich auf den dann erreichten Zustand. Der Aufruf kann selbst bereits alle Ausgänge abgeschaltet haben.

- Bei passender Reservierung geht auch `SampleFresh` verloren. Sonst bleibt es unverändert. `SampleReserved`, `SampleMatch` und `ReservationPrevious` werden immer gelöscht. Die übrigen Zustandsbits bleiben erhalten.
- Der Widerruf löscht das zum Kanal gehörende Compare-Bit in TIMSK3 und das Fortschrittsbit. Jeder Schreibwert entsteht aus dem zuvor gelesenen Byte und der zum Kanal gehörenden Maske. Es gibt keinen Schreibzugriff auf TIFR3.
- Der Zielwert für die Leistung wird null. Der zugehörige Ausgang geht auf Low. Die Prüfung umfasst PB4 sowie abhängig vom Board PH5, PH6 und PE2. Andere Bits desselben Ports bleiben erhalten. Alle Anweisungen der Funktion sind in mindestens einem verifizierten Pfad enthalten.

| Board | Geprüfte Pfade | Instruktionen der Funktion | Abgewiesene Änderungen |
|---|---:|---:|---:|
| RF1000 | 4 | 58 | 87 |
| RF2000 | 6 | 64 | 100 |
| RF2000v2 | 6 | 64 | 100 |
| RF2000-X44 | 4 | 56 | 83 |

Lokal auf #2943, #2947 und #2952. Je Stand 370 Änderungen unterhalb der Archivprüfung. Ersetzt werden jede einzelne dekodierte Operation und zusätzlich ausgewählte Adressen, Masken und Sprungziele. Vorausgesetzt sind regulärer Aufruf mit gültiger Kanalnummer, nicht überlappende lebende Objekte, AVR-ABI mit Nullregister r1 und ununterbrochene Sperre. Die [Aufrufprüfung](../../tools/task0032/h3_revoke.py) ergänzt die Sperr- und Zeitbedingungen. Die lokale Rechnung lässt fremde Schreiber zu anderen Zeiten, das übergeordnete Abschaltverhalten sowie die elektrische Wirkung offen.

## Taktquellen und seltene Interrupts

[Gemeinsame Prüfung der Widerrufe](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50585169127) · [erweiterte Ausführung mit Registerprüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50586045020). Die Prüfungen sind an die vier exakten Programme aus #2952 gebunden. Der [Einstieg](../../tools/task0032/h3_control.py) prüft vor der Auswertung die Archividentität, die betroffenen Mitglieder und den Kontrollfluss einschließlich der aufgelösten Sprungtabellen. Für die drei zusätzlichen Teile werden `H3_REVOKE=1 H3_TIMER01=1 H3_CLOCKS=1` gesetzt. Die Anzahlen nachfolgend beziehen sich auf jedes einzelne Board. Sie überschneiden sich mit dem enger gewählten A73-Registerinventar.

- [Timer0 und Timer1](../../tools/task0032/h3_timer01.py). 52 direkte Schreibstellen, davon 30 beim Start. Sechs Stellen erreichen die Aktivierung von Timer0 A. Unmittelbar vor Freigabe von COMPB löscht der Code unter Sperre nur das B-Flag mit 0x04. Die drei späteren A-Quittungen verwenden jeweils 0x02. Nach der Freigabe bleibt TIMSK0 auf 0x05 oder 0x07 bis zur terminalen Abschaltung. Kein späteres Stellen von TCNT0. Nur die PWM verändert OCR0B. Timer1 verwendet TCCR1B = 9 mit Startwert 65.500. Die Laufzeitänderungen betreffen nur OCIE1A. Die beiden dynamischen TOP-Paare schreiben High vor Low. Der Test lässt den zeitlichen Wert dynamischer Anforderungen offen. Zehn Gegenproben.
- [Timer3 und Timer5](../../tools/task0032/h3_timer35.py). Das bestehende Inventar enthält 57 direkte Schreibstellen, davon 42 in main. Nach dem vorübergehenden Startzustand mit abgeschalteten Timerinterrupts werden die Taktgeber mit angehaltenem Zähler initialisiert und laufen anschließend im Normalbetrieb mit Teiler 256. Die Freigabe für Timer3 folgt auf Zähler, Vergleichswerte, Quittung und Start. Der Abgleich der Proben beim Überlauf löscht nur TOV3. Timer5 erhält 12.500 Ticks, ein einmaliges Löschen von OCF5A und keinen eigenen Interrupt. Die Laufzeitverlängerung prüft die alte Restzeit 5 bis 12.500 und das ausstehende Flag, bevor sie OCR5A neu schreibt. Der erste Prüfer wies 24 Gegenproben ab. Die [erweiterte Prüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587332308) deckt auch die Watchdog-Bedienung ab und weist insgesamt 35 Gegenproben je Bild ab.
- [Seltene Quellen](../../tools/task0032/h3_rare.py). Fünf EECR-Zugriffe erhalten EERIE = 0 beim vorausgesetzten regulären Eintritt. Die Watchdog-Paare setzen WDIE nicht. Die Abstände zwischen den geschützten Schreibvorgängen betragen zwei und drei Takte. TIMSK2 und TIMSK4 werden auf null gesetzt. Keine direkten Schreibstellen für EIMSK, PCICR, SPCR, ACSR, SPMCSR oder MCUCR. Die 47 bzw. 48 unbenutzten Vektoren führen über den Standardhandler an Adresse null. Dieser Sprung allein setzt die Peripherie nicht zurück. Zehn Gegenproben.
- [Seriell, ADC und TWI](Task0032-H3-irq.md). Zusätzlich je 56 Gegenproben, einschließlich der zwei indirekten Schreibvorgänge am seriellen Start. Der GPIO-Vergleich kontrolliert die konkreten FastIO-Pins und die geschützten STEP-Adressen. Die generischen historischen Porttabellen sind nicht mehr die Grundlage.

Die Rechnungen setzen gültige Zeiger und Stackinhalte, maskierte Aufrufe, funktionierende Peripherie und die festgelegte Startumgebung voraus. Sie gelten für die zugrunde gelegten Boardvarianten und die Ausführung des geprüften Programms. Die Identität eines real eingebauten Bootloaders, Sicherungsbits und die elektrische Wirkung sind damit nicht festgestellt. Die frühere P0-Bindung an andere Programme bleibt unverändert.

## Watchdog, Startumgebung und Anschlüsse auf #2952

**Regressionsfall.** Die ältere Sprungprüfung akzeptierte zwei gemeinsam verlegte Fehlerziele. Auf RF2000 hätten BRCC bei `0x2cf32` und RJMP bei `0x2cf36` einen Sprung zu `0x2cf70` statt zu `0x2cf72` ausführen können. Beide Varianten überspringen das Schreiben von OCR5A. Nur die erste würde trotz Fristablauf den Watchdog bedienen. Diese Änderung betrifft ausschließlich die Gegenprobe. Die vier echten Programme springen zur Wiederherstellung von SREG. Die neue Prüfung verändert die Befehle und die beiden Kanten desselben Graphen zusammen. Sie bindet beide Aufrufe von `watchdogProgressLive`, deren Rückgabewertprüfung, die Ablauferkennung im Helfer und den gemeinsamen Rückweg. Der Rückwärtslauf ab WDR erreicht auf allen Wegen den erfolgreichen zweiten Test. Der Aufrufgraph setzt normale Rücksprünge voraus. Lokal auf #2943, #2947 und #2952 überprüft.

[Gemeinsamer Lauf für Start und Ports](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50586729281) mit [h3_boot.py](../../tools/task0032/h3_boot.py) und [h3_ports.py](../../tools/task0032/h3_ports.py). Der Starttest vergleicht das Anwendungsabbild, die Bootloader-Region und das kombinierte Abbild. Aus den 36 initialen Zuständen je Board führen 20 mit WDRF zur Wiederherstellung bei `0x20000`. Die übrigen 16 erreichen die normale Wartephase. Ohne eintreffende Programmierbefehle prüft der Test deren Zählschleife über 20.001 Durchgänge strukturell bis zum Sprung an die Anwendungsadresse null. Bei regulärem Reset mit gelöschtem EERIE bleibt das Bit bis zum Eintritt in den C-Startcode gelöscht. Der direkte Neustart sowie der Standardhandler übernehmen den vorherigen Zustand. Je zwölf veränderte Annahmen wurden abgewiesen. Der Nachweis umfasst keine aktive Programmierung.

| Board | Direkte Zugriffe mit Schreibwirkung auf zugehörige Portregister | High im PWM-Pfad | Abgewiesene Portänderungen |
|---|---:|---:|---:|
| RF1000 | 19 | 2 | 23 |
| RF2000 | 29 | 3 | 33 |
| RF2000v2 | 29 | 3 | 33 |
| RF2000-X44 | 14 | 2 | 18 |

Für jeden betroffenen Port werden PIN-, Richtungs- und Ausgangsregister gemeinsam betrachtet. Alle direkten High-Stellen für Heizer gehören zu Vektor 22 und stimmen mit der Fortschrittsprüfung überein. Mitbetrachtet sind die alternativen Funktionen OC2A, OC2B, OC4C bzw. XCK0 und deren Konfiguration über TCCR2A, TCCR4A und UCSR0C gemäß [ATmega2560, DS40002211A, Portfunktionen B, H und E](https://www.microchip.com/bin/mchp/product-ds.ATmega2560.pdf). Indirekte Änderungen etwa über Z werden gesondert für Widerruf, Abschaltung, RGB und STEP geprüft. Die Portzählung allein deckt solche Zugriffe nicht ab.

## Identität der Programme und Schreibstellen

Der [vollständige Paarlauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50587566911) prüft in einem Job [die 200 Quelleinheiten, 86 FastIO-Pins und sechs geschützten Aufrufe](../../tools/task0032/ownership_2929.py) zusammen mit [dem erneuten Abgleich der Identitäten](../../tools/task0032/h3_identity.py). Der SHA-256 der Quellauswahl für diese Registerprüfung lautet `23b5c7327be6e15d20a0e5cbe42f54272419ce877c4bc6a3328c3ba2caaa5db6`. Die Domänenprüfung der 199 C++- und Header-Dateien verwendet eine andere Auswahl und ein anderes Verfahren.

Die Bindung umfasst pro Board das vollständige ELF und zwei sortierte Listen aus Befehlsadresse, Register und Operation. Die erste enthält genau 115 von A73 erreichte direkte Schreibstellen ohne SREG. Die zweite bezieht auch beide frühen WDTCSR-Schreibstellen ein und zählt 117. Die Rechnergebnisse für beide Listen und alle ELF-SHA-256 sind im Prüfer hinterlegt. Fünf Gegenproben je Board umfassen den Austausch eines frühen und eines regulären WDTCSR-Schreibers bei identischem Gesamtbestand sowie eine verschobene frühe Stelle bei gleicher erster Liste. Die Prüfung erwartet ausdrücklich das ausstehende historische Freigabeurteil.

Diese Tests stützen die Annahmen der bedingten Abschaltrechnung. Sie beweisen weder die Korrektheit beliebiger indirekter Zugriffe noch die gesamte zeitliche Zusammensetzung. Insbesondere zählen die historischen Freigabewerte unverändert weiter. Die eigenständige Prüfung des gemeinsamen Lastfensters und die Bestätigung aller P0-Bedingungen bleiben offen.
