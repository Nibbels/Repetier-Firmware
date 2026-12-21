# Task0032 · Reserve für den ersten Teststand

Stand 21. Dezember 2026. **Entwicklungsentscheidung** – Die letzten Prozent Durchsatz, die Optimierung einzelner Interruptphasen und eine andere Gruppierung von Schrittpulsen können warten. Für die weitere Prüfung bleibt die verifizierte [Binärreferenz #2980](Task0032-irq-pacing.md#ci-und-binärvergleich-auf-2980) mit einem Primärschritt je Aufruf, 40 Plätzen, Advance 20 und 250.000 Baud bestehen. Keine neue Geschwindigkeitsoption, keine Änderung der Schutzzeiten. Kein fester Mindestdurchsatz.

**Keine pauschale Drosselung.** Bei 0,20 mm auf dem RF2000 ist 90 mm/s der günstigste der geprüften Sollwerte für Tempo und Empfang zusammen. Die kleinste beobachtete UART-Reserve steigt von 93 auf 311 Takte, bei leicht höherer mittlerer Geschwindigkeit und einem zusätzlichen E-Rückpuls. 36 mm/s bleibt die langsamere Gegenprobe. Für die kurze 0,0625-mm-Folge decken 45 mm/s die berechnete Extruderreserve auf allen vier Boards schon anhand der geplanten Geschwindigkeitsgrenze ab. Beide Werte sind Vergleichspunkte für die weitere Prüfung. Aus diesen Läufen folgt keine allgemeine Grenze für andere Geometrien, Interruptphasen oder Drucker.

**Ergänzung für den ersten Teststand.** Die Zeile RF2000 in den folgenden Tabellen bezeichnet den regulären Dual-Build. Für [RF2000 mit einem Hotend ohne feste Kühlerzuweisung](Task0032-rf2000-single.md) sind die eigenen Messungen maßgeblich. Die 90 mm/s werden dort nur als Gegenprobe verwendet.

## Vorschub und tatsächlicher Ablauf

[Versuchsaufbau und Eingaben](Task0032-irq-pacing.md#prüfstände-und-gesicherte-eingaben) wie bisher auf #2979. ELF und HEX jedes Boards stimmen mit #2980 überein. Im Simulator fahren 256 nummerierte Binary-V2-Befehle je 22 Byte mit X und E = X/16. Die Anfahrt N15 kehrt die X-Richtung um. Danach 255 gleich lange Segmente. Der Host bucht die Bytes gegen 127 Byte Kredit und darf maximal fünf volle Befehle gleichzeitig offen haben. Innerhalb eines Befehls bleiben es 640 Takte je Byte. Geändert werden der F-Wert und die zugehörigen Prüfsummen. Kein veränderter Timer und keine künstliche Pause. Bei 0,20 mm laufen 29 und bei 0,0625 mm 23 Temperaturdurchläufe. Das ist simulierte Heizlast.

Jedes Tabellenfeld nennt **gemessene X-Geschwindigkeit in mm/s / Streuung in % / längste Lücke in µs / kleinste UART-Reserve in Takten**. Die Geschwindigkeiten beziehen sich auf die Flanken im Fenster N17–269, ohne Anfahrt und Randbefehle. Die Streuung ist der Variationskoeffizient der gleitenden Geschwindigkeit über acht G1. Die längste Lücke ist der jeweils größte Abstand zweier X-Anstiege in diesem Fenster. Die kleinste UART-Reserve bezieht sich auf den ganzen Lauf. Sie reicht vom Ende des UDR-Lesens bis zum Ende des übernächsten Zeichens.

**Segmente mit 0,20 mm**

| Board | 100 mm/s Soll | 90 mm/s Soll | 36 mm/s Soll |
|---|---:|---:|---:|
| RF1000 | 32,14 / 3,98 / 438,9 / 306 | 30,52 / 7,38 / 430,4 / 238 | 27,84 / 4,00 / 438,6 / 336 |
| RF2000 | 31,09 / 3,69 / 428,9 / 93 | 31,71 / 3,75 / 415,2 / 311 | 27,73 / 3,97 / 450,9 / 306 |
| RF2000v2 | 31,55 / 3,72 / 414,4 / 224 | 30,46 / 6,24 / 415,3 / 383 | 27,75 / 3,95 / 453,5 / 286 |
| RF2000-X44 | 31,79 / 3,83 / 413,8 / 307 | 30,27 / 8,28 / 415,2 / 395 | 27,73 / 3,98 / 441,0 / 325 |

**Segmente mit 0,0625 mm**

| Board | 75 mm/s Soll | 45 mm/s Soll |
|---|---:|---:|
| RF1000 | 14,22 / 5,50 / 1.032,9 / 423 | 14,55 / 6,22 / 1.055,2 / 425 |
| RF2000 | 13,91 / 5,48 / 1.034,1 / 373 | 14,46 / 6,19 / 1.062,0 / 274 |
| RF2000v2 | 12,84 / 4,70 / 1.027,5 / 376 | 13,59 / 6,09 / 1.051,8 / 362 |
| RF2000-X44 | 14,09 / 5,57 / 1.029,2 / 443 | 14,42 / 6,18 / 1.057,9 / 471 |

Beim RF2000 steigen bei 0,20 mm und 90 mm/s die E-Rückpulse von sieben auf acht, die Nettosumme bleibt bei 896. Beim RF2000v2 steigt der größte beobachtete positive E-Saldo einschließlich Vorlauf von zwei auf drei Schritte. Die längste Phase mit einem gleichgerichteten Betrag von mindestens zwei Schritten wächst von 5.710 auf 6.104 Takte. Das ist eine Beobachtung an den simulierten Flanken. Der Saldo ist am Ende ausgeglichen. Der RF2000-X44 erreicht bei 90 mm/s eine höhere UART-Reserve, zugleich wächst die relative Streuung von 3,83 auf 8,28 %.

Auf RF2000 kostet der Schritt von 100 auf 36 mm/s im Messfenster 10,8 % tatsächliches Tempo. Die längste Lücke wächst um 22 µs. Beim RF1000 sinkt die UART-Reserve bei 90 statt 100 mm/s von 306 auf 238 Takte. Als zusätzliche Gegenprobe wurde der Sollwert auf 28 mm/s gesetzt, rund zehn Prozent unter den ursprünglich erreichten 31,09 mm/s. Das ergibt **23,28 / 3,07 / 481,4 / 467** und damit 25,1 % weniger tatsächliches Tempo. Der Sollwert ist keine direkte Vorgabe für die CPU-Last.

Bei 0,0625 mm steigt die mittlere Geschwindigkeit auf allen Boards trotz des kleineren Sollwerts. Gleichzeitig nimmt die Streuung überall zu. Die UART-Reserve steigt bei RF1000 und X44 und sinkt bei RF2000 und v2. Eine niedrigere Geschwindigkeitsvorgabe kann Nachschub, Übergänge und Interruptlage gemeinsam verändern.

**13 neue Fahrten** ergeben 73.216 vollständig gelesene und verarbeitete Byte, 3.328 geordnete Bestätigungen, maximal 110 Byte im Empfangsring und jedes Mal 40 erreichte Plätze. Kein vorzeitiger Leerlauf, keine X-Flanke vor der angeforderten Periode oder über der vorgesehenen Obergrenze im Fenster N16–270. Alle XYZ-Endpositionen und E-Nettosummen stimmen. Die größte gemessene Zeit bis zum Lesen beträgt 1.042 Takte. Für den Überlauf von Timer0 bis zur Bestätigung sind es 1.037 Takte, für den PWM-Vergleich bis zur Neuprogrammierung 772 Takte. Die erneute Referenzfahrt ist in diesen Zahlen nicht enthalten.

[Die Nachschubschätzung](../../Repetier/MotionPlanner.cpp) berücksichtigt bei geeigneten kurzen XY-Aufträgen bereits die Warteschlange. Unter 14 belegten Plätzen zieht sie den ganzzahligen Anteil eines Achtels vom lokalen Grenzwert ab. Bei 14 bis 31 bleibt er unverändert. Ab 32 darf sie ein Achtel addieren, mit begrenztem Anstieg bei einem vollständigen Schätzfenster. Weitere Achsen-, Anfahr- und Bremsgrenzen bleiben wirksam. Die [umgekehrte Vorschubwirkung](Task0032-low-depth.md) bei null oder einem Eintrag und die [Leerläufe bei unterbrochenem Nachschub](Task0032-irq-pacing.md) gehören weiter zur Funktionsprüfung.

## Zehn Prozent beim Extruderdienst

Der [Prüfer für gemischte Folgen](Task0032-junction-search.md#gemischte-extrusionsfolgen) wird um eine Bedingung für die langfristige E-Pulsrate ergänzt. Alle Zeitwerte sind CPU-Takte. Unter den [Bedingungen für den E-Dienst](Task0032-point5.md#e-dienst-bei-beliebig-langen-folgen-von-warteschlangensegmenten) gelten ein festes Werkzeug und Intervall, intakte Timer, vollständige reguläre Segmente und ein anfangs ausgeglichener Saldo ohne Vorlauf. Wiederholungen zählen einzeln. Der Zuschlag für die [direkten EEPROM-Schreibstellen](Task0032-irq-pacing.md#gegenprobe-mit-zusätzlicher-eeprom-wartezeit) erhöht die bedingte Antwort R um drei Takte. Je ein zusätzlicher Takt entfällt auf das Sperrfenster und zwei fortgesetzte Befehle. Die Abschätzung ist keine Aussage über indirekte Schreibzugriffe oder die Mechanik.

Mit B als Zeit pro physischem Pulsblock und r als höchstem angenommenem Zusatzanteil der Extrusionskompensation wird `D = ceil(10 · B · (1 + r) / 9)` gewählt. Dann gilt `B · (1 + r) / D ≤ 0,9`. Das lässt mindestens zehn Prozent der langfristig angesetzten E-Dienstrate ungenutzt. Der Vorlauf, die Anlaufzeit und kurzzeitige Spitzen werden separat berücksichtigt. Es folgt daraus weder zehn Prozent freie CPU noch ein fester Abstand zur UART-Frist. Die beiden Rechenfälle verwenden r = 419.431 / 8.388.608 (aufgerundet rund 5 %) und r = 1 als Extremfall. Die Zusatzanteile sind Modellgrenzen und wurden im Drucker nicht eingestellt.

| Board | Timer-Ticks | R | B | D bei rund 5 % | D bei 100 % |
|---|---:|---:|---:|---:|---:|
| RF1000 | 36 | 4.096 | 6.528 | 7.617 | 14.507 |
| RF2000 | 36 | 4.673 | 7.105 | 8.290 | 15.789 |
| RF2000v2 | 40 | 4.673 | 7.361 | 8.588 | 16.358 |
| RF2000-X44 | 36 | 4.253 | 6.685 | 7.800 | 14.856 |

Pro Segment mit n Primärschritten, e ganzen signierten E-Schritten und Änderung Δ des E-Rundungsrests muss `max(|e + Δ|, |Δ|) ≤ (n − 1) · min(1/4, T/D)` gelten. T ist eine Untergrenze der angeforderten Perioden zwischen den Schritten. Die erste Periode wird nicht angerechnet. Ist bereits die Viertelgrenze verletzt, kann eine niedrigere Geschwindigkeit **diesen Nachweis** nicht erbringen. Dazu zählt ein einzelner Slot mit E-Bedarf. Ein fehlender Nachweis ist kein gemessener Fehler.

Für eine gleichmäßige Obergrenze v der beiden Energiewurzeln genügt `T = ceil(16.000.000 / v)`. Die [Periodenrechnung](Task0032-irq-pacing.md#perioden-und-wurzeln), die unveränderte Taktübergabe und die Annahmen gegen verfrühte Schritte bleiben Voraussetzung. Der Prüfer bestimmt die höchste ganze Rate bis 31.250 und prüft je Segment die Grenze sowie die Nachbarzahl, soweit im Bereich. Er prüft die Anfahrt separat bei 31.250. Der Vorlauf wird je Segment konservativ zu `ceil(advanceL · v / 65.536)` begrenzt. Positive und negative Basisaufträge werden einschließlich der Rundungsreste getrennt belastet.

Die Tabelle zeigt **hinreichende Grenzen in Primärschritten/s für genau diese Geometrie**. Verwendet wird die volle Zusatzspanne r = 1. Je Feld zuerst der größte beobachtete Wert von `stepProfile.vMax` der 255 Folgeaufträge bei ursprünglichem Vorschub und danach die errechnete gemeinsame Obergrenze. Das sind keine Slicer-Einstellungen.

| Board | 0,20 mm bei 100 mm/s | 0,11 mm bei 100 mm/s | 0,0625 mm bei 75 mm/s |
|---|---:|---:|---:|
| RF1000 | 7.607 / 9.142 | 4.322 / 8.597 | 11.428 / 8.068 |
| RF2000 | 7.134 / 8.398 | 4.203 / 7.897 | 11.428 / 7.414 |
| RF2000v2 | 7.134 / 8.864 | 4.092 / 8.337 | 11.428 / 7.827 |
| RF2000-X44 | 7.348 / 8.928 | 4.322 / 8.394 | 11.428 / 7.877 |

**Ergebnis für 25 Fahrten.** Bei rund 5 % Zusatzanteil erfüllt die jeweilige geplante Maximalrate die Bedingung für alle 25 Fahrten. Beim Extremfall gilt das für 21. In den vier kurzen Folgen mit 75 mm/s liegt die theoretische Profilgrenze von 11.428 darüber. Mit 45 mm/s sinkt sie auf 6.858 und liegt auf jedem Board darunter. Bei Verwendung der tatsächlich angeforderten Perioden erfüllen alle 6.400 Segmente beide Bedingungen, auch die kurzen Folgen mit 75 mm/s. Selbst im Extremfall beträgt der kleinste rechnerische Abstand zur vollen langfristigen Dienstrate für diese Perioden abgerundet 23,3 %.

Unter den genannten Dienstannahmen beträgt der größte abgeleitete Vorlauf 28 Schritte. Die Obergrenze für den Betrag des offenen Saldos einschließlich Vorlauf beträgt 36 Schritte, für die positive Basisschuld ohne Vorlauf acht Schritte. Die Grenzen gelten für die geprüften Eingaben und das jeweilige Modell. Sie bestimmen weder das zulässige Alter eines einzelnen Gegenrichtungsschritts noch die mechanische Toleranz. Der separate Hosttest mit wechselnden Flüssen und Richtungen prüft 65.536 Segmente und 1.233.632 Slots einschließlich der Gegenbeispiele an der Rundungsgrenze.

## Empfang ohne Bewegung

Bei 250.000 Baud gibt es im Modell 640 CPU-Takte je Zeichen. Der [Prüfer für Empfangsketten](https://github.com/Nibbels/Repetier-Firmware/blob/5e9a122b4643722e38f4ca2c4ae86698d8adeb93/tools/task0032-uart-headroom.py) führt zuerst die bisherigen Prüfungen aus. In einer zweiten Rechnung erlaubt er je Freigabe sechs statt fünf Takte bis zur Interruptauswahl. Der Ansatz schließt den laufenden Befehl und die Fortsetzung nach einem Interrupt ein. **Das ist eine zusätzliche Voraussetzung**, keine Obergrenze für beliebige Abschnitte mit gesperrten Interrupts.

Für den zunächst leeren FIFO gilt die strenge Frist von 1.280 Takten bis zum ersten Lesen. Die Kette beginnt ohne älteren RX-Dienst und ohne Timer1. Bis zum letzten RX-RETI sind ein PWM-Dienst, ein Überlauf, ein E-Dienst und ein bereits laufender Sendeinterrupt berücksichtigt. Weitere Voraussetzungen sind reguläre Timer, fester E-Abstand von 36 bis 254 Timer-Ticks ohne externen Neustart oder kurzen geerbten Rest, die geprüfte Phasenlage der ADC-Veröffentlichung und höchstens eine Timer3-Überlaufbehandlung in PWM. Treffen auf einem Doppel-Extruder-Board Kompensation, Veröffentlichung und Überlaufbehandlung zusammen, müssen die angeforderten Heizkanäle aktiviert und ihre Freigaben zum Prüfzeitpunkt gültig sein. Die Kette ist auf [diese Interruptklassen](Task0032-timer-startup.md#empfangsketten-und-belegter-fifo) beschränkt.

| Board | Erstes Lesen | Abstand zur Frist | Letzte RX-Rückkehr | Ein altes Byte, nur PWM, erstes Lesen ab zweitem Zeichen |
|---|---:|---:|---:|---:|
| RF1000 | 1.217 | 63 | 1.454 | 616 |
| RF2000 | 1.279 | 1 | 1.516 | 630 |
| RF2000v2 | 1.279 | 1 | 1.516 | 630 |
| RF2000-X44 | 1.265 | 15 | 1.502 | 632 |

Alle Angaben in Takten. Die letzte Spalte hat eine eigene Frist von 640 Takten. Dort wird das zweite Zeichen während eines bereits laufenden PWM-Dienstes einschließlich Eintritt fertig. Keine ADC-Veröffentlichung, keine weiteren konkurrierenden Dienste und beim X44 keine gleichzeitige Tastenabfrage mit dem Kühlerrahmen. Die Rechnung mit leerem FIFO erfasst bis zu drei unmittelbar verkettete Ankünfte. Der zusätzliche Fall eines neu einsetzenden Timer1-Fortsetzungsaufrufs im eingeschränkten PWM-Raster ist im Prüfprotokoll getrennt ausgewiesen.

Auf RF2000 und RF2000v2 ergeben 800 Takte PWM, 249 E, 87 Überlauf, 86 TX, viermal sechs Vordergrund und 33 bis zum Lesen zusammen 1.279. Ein weiterer angesetzter Takt würde die strenge Bedingung verletzen. Das belegt keinen tatsächlichen Überlauf. Die konservative Rechnung gehört zu einem anderen Ereignisablauf als das gemessene Minimum einer Fahrt. Das Bewegungstempo kommt in dieser Summe gar nicht vor. Die Garantie für den gemeinsamen Bewegungsbetrieb und den Software-Empfangspuffer bleibt offen.

## Fortschrittsprüfung und Heizerausgänge

Die [neue Prüfung der Watchdog-Pfade](https://github.com/Nibbels/Repetier-Firmware/blob/a6805bf7e9e6c1a781de18f2e6800b495d47cc38/tools/task0032-watchdog-gates.py) bindet ELF, HEX, Sprungziele, Adressen und WDI-Bit an die vier Bilder. Der alte eigenständige Prüfer für #2943/#2946 verweigert diese Sprungtabellen. Als Vergleich dienen die [bereits auf #2978 geprüften relativen Ziele](Task0032-irq-pacing.md#abschaltung-und-speicher) aller 13 Tabellen mit 269 Einträgen je Board. Die Gegenproben mit verschobenen Zielen bleiben aktiv.

- Je Board zwei Aufrufe von `pingWatchdog`, beim gesperrten Start und im nicht weiter unterbrechbaren PWM-Interrupt. Der geprüfte Helfer wechselt den Ausgang nur bei aktivem Watchdog und positiver Fortschrittsprüfung. PC0 auf RF1000, PA7 auf den anderen Boards. Alle 262 Änderungen an den geprüften Maschinenwörtern wurden abgewiesen.
- Bei aktivem Watchdog ruft der geprüfte PWM-Pfad nach negativer Fortschrittsprüfung die verriegelnde Abschaltung auf. Danach folgt die Prüfung der Heizfreigaben. Der inaktive Pfad überspringt die Fortschrittsprüfung. Er setzt korrekten Start und vollständigen Widerruf voraus. Die vier direkten Schreibstellen je Board für `watchdogActive` liegen bei Start, frühem Stopp, gesperrtem Widerruf und terminalem Reset.
- Die symbolische Prüfung von Heizfreigabe, Ablauf und Fortschritt bestätigt 644 lokale Bedingungen in den vier Bildern mit 40 erfolgreichen Gegenproben. Die Prüfung aller 42 Aufrufstellen des Setzers verfolgt die Benutzung der Messwerte über 26.566 Zustände und erkennt 16 Änderungen. Für den Widerruf sind alle 20 Kombinationen aus Kanal und Reservierungszustand sowie 370 negative Fälle geprüft. Diese Prüfungen setzen gültige, einander nicht überlagernde Objekte, intakte Rücksprünge und das AVR-Aufrufprotokoll voraus.
- Die [bisherigen bedingten Obergrenzen](Task0032-irq-pacing.md#abschaltung-und-speicher) ab Fortschrittsprüfung bleiben bei 829 Takten bis zur Freigabe, 41 bis WDI und 227 bis zum letzten positiven PWM-Zugriff. Das 1.024-Takte-Fenster bleibt unverändert. Keine Übernahme des Diagnosefelds als Freigabenachweis.

## Weitere Arbeit

1. **Vor dem Teststand** – Den gemeinsamen Zeitnachweis unter Bewegung und bei Datenpausen einschließlich RX, TX, ADC, PWM, Timer0 und Timer1 vervollständigen. Dynamischen E-Rückstand vom zulässigen [Einzelschritt während einer Pause](Task0032-service-checks.md) trennen. Die vier offenen P0-Bedingungen pro Board betreffen die vollständige Zuordnung der Schreibziele, die gültige Fortschrittsfreigabe, die gemeinsame Antwort bis zum letzten abgeschalteten Ausgang sowie die Stack- und SRAM-Grenze. Unabhängige Prüfung und Abschlussdokumentation gehören zur [gemeinsamen Abnahme](Task0032.md#h-completion-gate--all-open-until-exact-image-closure).
2. **Später optimieren** – Mehr Durchsatz bei kurzen Segmenten, höhere Pulsgruppierung und weniger Rechenaufwand bei der Bahnplanung nur anhand messbarer Einschränkungen erneut untersuchen. Für einen später freigegebenen Vergleich dieselbe Geometrie, Kalibrierung, Hostpause und Temperaturführung verwenden. Tatsächliche Fahrzeit, ungewollte Stopps, Positions- und Extrusionssummen sowie Empfangsfehler getrennt bewerten. Eine reproduzierte Funktionsstörung bleibt ein Grund zur Korrektur.
3. **Stand** – 32 von 48 P0-Bedingungen. Die zusätzlichen lokalen Prüfungen ändern die CI-Wertung nicht. H1 bis H4 sind offen. Keine Freigabe für einen Hardwareversuch oder eine Veröffentlichung.

## Wiederholung

Die [Prüfprogramme](https://github.com/Nibbels/Repetier-Firmware/tree/0e71ea8a15103c89ce9c47b9260db9541e0947a2/tools) liegen getrennt vom Integrationszweig. [Prüfumgebung und Archivbindungen](Task0032-irq-pacing.md#reproduktion) gelten unverändert. Die vier ELF- und HEX-Paare und die ursprünglichen Prüfsummen stehen beim [Archiv #2979](Task0032-irq-pacing.md#prüfstände-und-gesicherte-eingaben). Die folgende Tabelle beschreibt die lokale Auswertung. Alle Python-Assertions sind aktiv.

| Prüfer unter `tools` | Eingaben in Reihenfolge und Kontrollen |
|---|---|
| `task0032-periods.py` mit `task0032-junction-flow.py` | Entpacktes Archiv, ZIP, Board, Geometrie. Ursprüngliche zwölf Fahrten aus der Referenzprüfung. |
| `task0032-feed-margin.py` | Gleiche vier Argumente, gefolgt vom Vorschub in mm/min. Je Board `v2-100` mit 5.400 und 2.160 sowie `v2-75` mit 2.700. Namen bezeichnen die Geometrie. `targetCycles` und `g1Ceiling` sind historische Vergleichsgrößen und werden hier nicht ausgewertet. |
| `task0032-feed-indexed.py` | Gleiche Eingaben für RF2000, `v2-100` mit 1.680 und zur Kontrolle 6.000. Die Suche in bereits fertigen disjunkten Zeitintervallen ist indiziert. Die ursprünglichen Bedingungen werden weiter ausgewertet. Für 6.000 sind STATUS, V2, XEF und sämtliche gemeinsamen Felder des JUNCTION-Berichts identisch. Nur das ältere Zusatzprogramm `task0032-periods.py` ergänzt `ticks8` im Fenster N79–206. |
| `task0032-point5/queue_e_reserve.py` | ZIP und vollständige Ausgaben der Fahrten mit JUNCTION-Datensätzen. Der ursprüngliche Test der gemischten Folgen läuft mit. Der Prüfer übernimmt aus der separaten EEPROM-Analyse die Annahme eines um einen Takt verlängerten Einzelbefehls. |
| `task0032-uart-headroom.py` | ZIP, passender Produktionsquellbaum und Board. Die Produktionsmodule unter `tools/task0032` und `tools/task0034` stehen ganz vorn im Suchpfad. |
| `task0032-watchdog-gates.py` | ZIP. Z3 4.13.3 über die lokale Bibliothek mit SMT-LIB-Eingabe. Erst muss die Pfadbeschreibung erfüllbar sein, dann muss jede ursprüngliche Verletzungsabfrage unerfüllbar sein. Die gezielt veränderten Programme müssen Gegenbeispiele zulassen. |

Eine erste F-Variante des Prüfskripts übergab den Datensatz bei der Auswertung direkt an die UART-Prüfung. Das nachgeschaltete Sammeln der Bewegungsdaten schlug deshalb fehl. Die korrigierte Fassung bindet den Beobachter vor dem Start ein. Bei allen acht betroffenen Läufen stimmen die ersten STATUS-, PHASE-, XEF- und V2-Daten mit der vollständigen Wiederholung überein. In die Tabellen gehen nur vollständig geprüfte Läufe ein. Keine Messung wurde in der Firmware instrumentiert. Kein neuer Firmware-Build.
