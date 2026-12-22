# Task0032 · Registerzugriffe und Heizfreigabe am 22. Dezember 2026

**P0 für die vier geprüften Arduino-Programme ist erfüllt.** [Stand 0fc2cbc9](https://github.com/Nibbels/Repetier-Firmware/commit/0fc2cbc951f9b37ade708c03baea22b35a63c94d) bestätigt vier gemeinsame und elf Bedingungen je Board. `exactReviewedSourceElfMmio` und `progressCheckToPublication` schließen die acht offenen Felder von [#2984](Task0032-response-debt.md#vier-standardprogramme). Der [Prüfer](../../tools/task0034/p0-release-gate.py) ergibt `releaseProof=true` ausschließlich für die Softwareintegration von Task0034 P0. `physicalAcceptance=false` und `task0036StillMandatory=true` bleiben bestehen. Die Firmware, die vier Buildziele und alle Schutzgrenzen sind unverändert.

## Register und Speicher

Die [Zuordnung](../../tools/task0034/linked_ownership.py) bindet das Board, den vollständigen ELF-Hash, den Fingerabdruck der übersetzten Quellen, die Symbole und das Listing an die tatsächlich vorgefundenen Schreibstellen. Die [beiden Datumsstände](../../tools/task0034/linked_structure.py) haben getrennte Prüfsummen. Eine weitere Änderung von `__DATE__` erfordert eine neue Zuordnung. Der Quellfingerabdruck ist `0905946af65a879cdb98fd394399d667670db1ea6bfb2f6501741209e356e44b`. Die dynamischen Arduino-Porttabellen und der Heap fehlen. Die sechs [geschützten Aufrufstellen](../../tools/task0034/linked_stack.py) sind kontrolliert. Es gibt keine zusätzlichen Ausschlüsse für Aufrufphasen.

| Programm | Direkte Registerschreibstellen | Indirekte ST und STD | Datenobjekte | Feste Registerziele | Assembler | Startcode und libc |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 1.251 | 4.762 | 4.723 | 23 | 3 | 13 |
| RF2000 | 1.325 | 4.894 | 4.850 | 27 | 5 | 12 |
| RF2000v2 | 1.325 | 4.894 | 4.850 | 27 | 5 | 12 |
| RF2000-X44 | 1.297 | 4.788 | 4.746 | 26 | 3 | 13 |
| RF2000-Single, Zusatzversuch | 1.296 | 4.782 | 4.740 | 26 | 3 | 13 |

Gezählt werden Befehlsadressen. Die vier rechten Spalten zerlegen die indirekten Stellen vollständig. Die 13 Sprungtabellen und der wie `STD` aussehende Sinuskoeffizient bei `0xf8` sind Daten. Unter den direkten Schreibstellen liegen je 115 vom Hauptprogramm oder einem Interrupt erreichte Schreibbefehle der gesonderten Systemregisterliste ohne SREG. Die beiden frühen WDTCSR-Schreibbefehle liegen vor `main`. Diese Auswertung erfasst auch den Start mit gesperrten Interrupts. Der Code setzt TIMSK2 und TIMSK4 jeweils einmal mit dem Nullregister zurück. Andere Werte scheitern an der Prüfung.

Die [LTO-Wiederholung](../../tools/task0034/review-lto-stores.py) setzt beim Assemblieren lokale Marken ohne Codegröße vor jeden indirekten Speicherbefehl. Die ursprüngliche Linkreihenfolge bleibt erhalten. `.text` und die Initialdaten von `.data` müssen zusammen bytegleich mit der Anwendung im geprüften ELF sein. Erst danach ordnet der Prüfer die Marken über `avr-nm` den Befehlsadressen zu und vergleicht Operation, Operanden, Compilerziel und Assemblerstellen. Der frühere Versuch mit separat neu gelinkten Assemblerdateien änderte die Reihenfolge von Bibliothekscode und wurde verworfen.

- Die festen Registerziele betreffen die Initialisierung von USART0, die Treiberansteuerung, den LCD-Start, die Gehäusebeleuchtung mit Timer4, die Abschaltung und den Reset. Die beiden indirekten UCSR0B-Schreibzugriffe sperren den Port zunächst und setzen nach der Einrichtung nur RXEN0, TXEN0 und RXCIE0. Die Beleuchtung erhält das Heizbit PH6 der Dual-Versionen. Die Schreibstellen der Heizpins wurden einschließlich PIN-, DDR- und PORT-Zugriffen [getrennt geprüft](Task0032-response-debt.md#zweiter-abgleich-von-registern-und-heizerausgängen).
- Der Assembler schreibt den Extrudersaldo über Z an den Anfang von `Printer::extrusionOutput`. Der einzige weitere indirekte Assemblerbefehl ist `ZMotion::guardedRise`. Seine drei Aufrufer laden PF0, PF6 und PF3, beim RF1000 statt PF3 den Pin PL3. Die Prüfung kontrolliert die Adress- und Maskenladungen und die möglichen Sprungziele.
- Der Startcode löscht BSS und kopiert Initialdaten. Die Bibliotheksstellen liegen in `strtod`, `memcpy_P`, `memcpy` und bei einem Hotend auch `memset`. Die Datenobjekte umfassen unter anderem Bewegung, Warteschlange, Abtastung und Bedienung. Der Prüfer für die Compilerziele bindet auch die Ausdrücke für sämtliche flüchtigen Datenobjekte.
- Als Gegenprobe ergibt die [Adressanalyse](https://github.com/Nibbels/Repetier-Firmware/blob/608a249fa0edff95b7f46b2e5b84aaee20af3ece/tools/task0032-single-stores.py) für alle festen indirekten Registerziele im Hauptprogramm dieselben Paare aus Befehls- und Datenadresse. Die Intervallrechnung allein lässt 1.252, 1.341, 1.341, 1.271 und 1.271 Datenstellen in Tabellenreihenfolge unentschieden. Für diese gilt weiterhin die P0-Voraussetzung gültiger Objekte, Indizes, Zeiger und AVR-Aufrufe. Die Prüfung ordnet unter dieser Voraussetzung alle legitimen Registerzugriffe zu. Sie beweist keine allgemeine Speichersicherheit bei beschädigtem SRAM.

## Vom Fortschrittstest zur positiven Ausgabe

[Die Pfadrechnung](../../tools/task0034/progress-grant-bound.py) beginnt am Aufruf von `watchdogProgressLive`. Sie umfasst den jeweiligen Endbefehl. [Die ergänzende Prüfung](../../tools/task0034/linked_publication.py) kontrolliert die tatsächlichen Befehle für die Aktivierung, die Fehlersperre, die Speicherung der Leistung, die Freigabe über TIMSK3 und die Flanken an den Ausgängen. Alle Zeitwerte sind CPU-Takte bei 16 MHz.

| Programm | Abtastung alle / erfolgreich | Freigabe grob | Positive Freigabe | WDI | Letztes PWM-HIGH | Rest bis 1.024 |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 479 / 333 | 807 | 661 | 41 | 189 | 363 |
| RF2000 | 710 / 487 | 1.052 | 829 | 41 | 227 | 195 |
| RF2000v2 | 710 / 487 | 1.052 | 829 | 41 | 227 | 195 |
| RF2000-X44 | 557 / 385 | 891 | 719 | 41 | 176 | 305 |
| RF2000-Single, Zusatzversuch | 557 / 385 | 891 | 719 | 41 | 176 | 305 |

1. Beim Start setzt die Firmware den Timer5-Zähler bei gesperrten Interrupts auf null und den Vergleichswert auf 12.500. Der Vorteiler beträgt 256. Nur die Initialisierung quittiert das Vergleichsflag. Im Betrieb erneuert der Watchdog-Pfad nur OCR5A. Der Test verlangt 5 bis 12.500 verbleibende Schritte und ein freies Flag. Vier vollständige Schritte ergeben 1.024 CPU-Takte.
2. Fehlt beim Setzen einer positiven Leistung der aktive Watchdog oder ist der Fortschritt abgelaufen, folgt die Abschaltung. Eine ungültige aktive Heizfreigabe löst sie ebenfalls aus. Beide Abschaltstellen setzen `heaterLeaseFailed`. Es gibt im laufenden Programm keinen Schreiber zum Löschen dieser Sperre. Vor der Aktivierung kann keine positive Leistung freigegeben werden. Der gezielte Reset führt bei gesperrten Interrupts über die Abschaltung.
3. Das Hauptprogramm darf nur nach erfolgreichem Zeit- und Abtasttest Leistung freigeben. Die dritte Synchronisierung kann nur mit Fehler zurückkehren. Die Prüfung folgt dem Rückgaberegister und beiden Sprungrichtungen. Aus diesem Zweig ist die Freigabe unerreichbar. Beim Dual-Programm ergibt sich daher die Obergrenze `1.052 − 710 + 487 = 829`. Für die [gesamte Interruptsperre](Task0032-response-debt.md#abschaltung-der-vier-standardprogramme) bleibt der Fehlerweg mit allen Kosten erhalten.
4. Im PWM-Interrupt führt das Ausbleiben des Fortschritts bei aktivem Watchdog zuerst zur Fehlersperre. Der negative Zweig leert die Heizwerte des PWM-Zyklus. Nur der positive Zweig kann die geprüften Pins einschalten. Die WDI-Pulse entstehen beim Start mit gesperrten Interrupts und im PWM-Interrupt, der keine weiteren Interrupts zulässt. Die kleinste Reserve von 195 Takten entspricht rund 12,19 µs. Sie gilt ausschließlich für diesen Zeitvergleich.

## Solo und X44

[Der Zusatzlauf #13](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50993060716) auf [608a249f](https://github.com/Nibbels/Repetier-Firmware/commit/608a249fa0edff95b7f46b2e5b84aaee20af3ece) prüft beide [Einzelhotend-Programme](Task0032-rf2000-single.md#herkunft-und-wiederholung) mit der belegten HEX-Identität vom 21. Dezember. [Die Zusatzprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/608a249fa0edff95b7f46b2e5b84aaee20af3ece/tools/task0032-single-owners.py) prüft die jeweilige Anwendung, Symbole, Sprungziele und Compilerzuordnung direkt im Job. Solo verwendet den kurzen BREQ, X44 die Kombination BRNE und RJMP. Die Zahlen stimmen trotz unterschiedlicher Adressen und Sprungform überein.

Im Job [Gelinkte Programme](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50993060716/job/157427934993) hatte das temporäre Paar-ZIP die SHA-256 `79717c42f172f4001f384b9342fef0067142f87ac11a6871677fd74ea99dd34b`. Der Vergleich Arduino gegen nativ löste alle 629 bzw. 602 unterschiedlichen Bytes auf. Die lokalen Anwendungen hatten identische HEX-Dateien und stimmten im normalisierten Befehls- und Symbolvergleich überein. Die folgenden vollständigen ELF-Hashes gehören zum GitHub-Job.

| Profil | SHA-256 des Arduino-ELF | Testaufruf → TIMSK3 | PWM-HIGH |
|---|---|---|---|
| Solo | `14994aaba59d92035de4b85a763de72757641c6af9ee228c375bcc24b7ef2160` | `0x110c8 → 0x111f2` | `0x10bce, 0x10bdc` |
| X44 | `ca51812726ee0641120e210bc2fcceca4b2556d072d6f3902e5f49b2ed805212` | `0x132da → 0x13404` | `0x12dba, 0x12dc8` |

Je Profil wurden 26 verfälschte Zieladressen und acht Änderungen der Freigabebefehle verworfen. Hinzu kommen 41 Gegenproben an der Abschaltung und neun am Schutz vor Wiedereinschalten. Auch die Jobs für [Zeitlagen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50993060716/job/157427934829), [Extruderbilanz](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50993060716/job/157427934276) und [direkt anschließende Befehle](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50993060716/job/157427935056) bestanden. Die neun Versuchsreihen entsprechen 5.760 Teilversuchen in 5.120 verschiedenen Zeitlagen. Die zwei zulässigen Sendereihenfolgen bei 10 mm/s Solo liefern wieder dieselben Minima. Der [Vergleich zum vorigen Lauf](Task0032-response-debt.md#zwei-befehle-ohne-sendelücke) bestätigt 21 Takte UART-Reserve beim ersten Byte für 10 mm/s und 214 für 9,8 mm/s.

Das zusätzliche Profil bleibt ein separater Softwareversuch außerhalb der P0-Viererprüfung. Für den ersten späteren Gerätetest bleibt RF2000-Single vorgesehen. Die tatsächliche 24-V-Versorgung beziehungsweise Portbelegung der Kühlung und ihr Verhalten bei Start, Fehler und Reset sind vor einem Heizversuch zu klären. Die Zuordnung von X42, X44 und X45 bleibt unverändert.

## Prüfstände und Wiederholung

GitHub hat [0fc2cbc951f9b37ade708c03baea22b35a63c94d](https://github.com/Nibbels/Repetier-Firmware/commit/0fc2cbc951f9b37ade708c03baea22b35a63c94d) als direkten Push auf `ai-firmware-review` geprüft. Der Git-Baum ist `eeea549bb1dd9dc0f663de7c7895a7ab073eeb38`, der Unterbaum `Repetier` weiterhin `00dea210577717792a7f58148a0b890bec3867f5`. Der folgende reine Dokumentationsstand beansprucht keinen eigenen Build.

| Lauf und Aufgabe | Archiv | Byte | SHA-256 |
|---|---|---:|---|
| [Arduino #2985](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50991682354/job/157423492505) | [17519838997](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50991682354/artifacts/17519838997) | 92.175.077 | `d6d6c30029e8c076d2847d445a974419b53fd3c0fbdd683d825937b7627148e8` |
| [Native #1421](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50991682319/job/157423492322) | [17520987411](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50991682319/artifacts/17520987411) | 31.413.155 | `8ba5d440f3021d8683d543c5b02cd7672e4af308af24012a4d56f8a39ded1d53` |

Alle drei Workflows waren erfolgreich. Zum [Simulationslauf #1941](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50991682123) gehören [Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50991682123/job/157423492585) und [Phasen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50991682123/job/157423493071).

Die [16 einzelnen ELF- und HEX-Prüfsummen](Task0032-response-debt.md#vier-standardprogramme) stimmen je Buildweg mit #2984 und #1420 überein. Alle acht Builds bestanden jeweils 36 Recovery-Fälle. Für den Arduino-Lauf sind 259 Hostprotokolle geprüft. Der [Binärvergleich](../../tools/task0039-compare-builds.py) erklärt in Tabellenreihenfolge sämtliche 473, 593, 631 und 602 unterschiedlichen Bytes zwischen den Bauwegen. Alle sechs Negativkontrollen greifen. Die [Quell- und Bibliotheksprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools/task0032-inputs.py) erfasst 512 Abhängigkeitsdateien und 74 oder 75 Bibliotheksmitglieder je Board. Die sieben offenen Herkunftsfragen für eine spätere Weitergabe bleiben bestehen.

Die strenge Neuberechnung aus dem vollständigen ZIP stimmt mit dem eingebetteten Bericht überein. Allein der Archivhash bezieht sich in der CI auf das vor der Auswertung erstellte Zwischenarchiv. Die 340 Gegenproben umfassen die bisherigen 217, je 27 weitere Kontrollen für Zuordnung und Freigabe und 15 Prüfungen des Gesamtergebnisses. Auch eine Verkürzung der angegebenen Taktzahl um nur einen Takt oder vertauschte Zieladressen werden verworfen. Die kleinste bedingte Stackreserve beträgt weiter 565 Byte beim RF2000v2. Die [Abschaltgrenze einschließlich EEPROM](Task0032-response-debt.md#abschaltung-der-vier-standardprogramme) bleibt bei maximal 23.001 Takten. Sie misst ein anderes Intervall als die positive Freigabe.

Die archivierten [Eingaben #2979 und #1415](Task0032-irq-pacing.md#prüfstände-und-gesicherte-eingaben) sind erneut über Größe und SHA-256 abgeglichen. Der aktuelle Prüfer ergibt auch auf #2979, #2982 und #2984 jeweils 48 von 48 mit 340 Gegenproben. Die eingebetteten historischen Berichte behalten den damaligen Stand. Auf #2979 lässt sich zudem die gesamte Compilerzuordnung wiederholen. Die neueren Anwendungen unterscheiden sich von diesem Referenzpaar je Bauweg nur in der bereits dokumentierten Datumsziffer. Für die reproduzierbaren Wiederholungen wurde keine zweite Nextcloud-Ablage angelegt.

### Wiederholung

Python 3.12 mit aktiven Assertions, NetworkX 3.4.2, Arduino AVR 1.8.6 und AVR-GCC 7.3.0-atmel3.6.1-arduino7 für Linux x86-64 verwenden. Der Werkzeugarchivhash ist `bd8c37f6952a2130ac9ee32c53f6a660feb79bee8353c8e289eb60fdcefed91e`. Die folgenden Argumente gelten für den oben genannten getesteten Stand und seine ZIPs. Die Zusatzprüfer stammen aus [0e71ea8a](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools).

- [A73](../../tools/task0034/global-a73-evidence.py) erhält Arduino-ZIP, SHA-256, getesteten Git-Commit und `--linked --require-p0-proof`. Die Wiederholung der Compilerzuordnung erhält das geprüfte Arduino-ZIP, SHA-256 und das Verzeichnis `bin` der Toolchain. Nur vertrauenswürdige Archive verwenden, da diese gesonderte Prüfung die enthaltenen LTO-Objekte und das Linkerskript verwendet. A73 selbst führt keine Archivprogramme aus.
- `task0032-inputs.py` erhält Quellverzeichnis, getesteten Git-Commit, Arduino-ZIP, SHA-256, natives ZIP und dessen SHA-256. `task0032-h3-irq.py` erhält Arduino-ZIP, Quellverzeichnis, getesteten Git-Commit und SHA-256. Die separate Rückwärtsrechnung für die Interruptkosten behält ihre Bedingungen für Schleifengrenzen.
- Die zusätzlichen [Register-, Abschalt- und Pinprüfungen](Task0032-response-debt.md#zweiter-abgleich-von-registern-und-heizerausgängen) verwenden die aktuellen ELF- und Listing-Paare. Die vier Prüfsummen der 269 Sprungziele je Board stimmen weiterhin überein. Aus dem älteren Prüfstand werden die Einzelprüfungen für Ausgänge, seltene Register, Timer0/1, Timer3/5 und Widerruf sowie `owners` und `check` des Wiedereinschalttests aufgerufen. Der historische Gesamtlauf bleibt auf seine früheren Tabellen beschränkt. Für den zweiten Adressvergleich je Board die als `io` klassifizierten Werte aus `classify` für den Vordergrund nach Befehlsadresse mit `literal_sites` vergleichen.
- Den [Paarlauf](https://github.com/Nibbels/Repetier-Firmware/blob/608a249fa0edff95b7f46b2e5b84aaee20af3ece/.github/workflows/task0032-single.yml) mit `SOURCE_DATE_EPOCH=1797850005` und UTC wiederholen. `task0032-single-cut.py` erhält Paar-ZIP, Prüfstand, Profilname, sauberen Checkout von `0fc2cbc9` und das AVR-Werkzeugverzeichnis `bin`. Das ZIP wird im jeweiligen Job frisch erzeugt und bleibt ein Diagnoseeingang.

## Verbleibende Aufgaben

Die [gemeinsamen Abschlussbedingungen](Task0032.md#h-completion-gate--all-open-until-exact-image-closure) bleiben bestehen. H3 hat damit den rechnerischen P0-Nachweis für die vier genauen Programme. Unabhängige Kontrolle, vollständiger Zeitnachweis unter Bewegung und gemeinsame Abnahme stehen aus. Die [offenen Arbeiten](Task0032-response-debt.md#was-den-abschluss-noch-verhindert) zu Extruder, Transport, Werkzeugen, Mesh und Weitergabe bleiben unverändert. Aus diesen Ergebnissen folgt keine pauschale Geschwindigkeitsreserve. Es gab keinen Flashvorgang oder Druckerversuch.
