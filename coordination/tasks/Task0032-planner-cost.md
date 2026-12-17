# Task0032 · G1-Planung, Empfang und Extrusion nach PR #298

## Entscheidung vom 17. Dezember 2026

[PR #298](https://github.com/Nibbels/Repetier-Firmware/pull/298) ist mit [32aaa27b](https://github.com/Nibbels/Repetier-Firmware/commit/32aaa27be99367a2d2836580fc2b2e042d80c9e8) in `ai-firmware-review` integriert. Die drei Pflichtprüfungen, die [Prüfung beider Build-Archive](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49963307877) und der [direkte Kettenvergleich](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49963307861) sind auf diesem Stand bestanden. Als Referenz diente [6c5ca6c2](https://github.com/Nibbels/Repetier-Firmware/commit/6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880) mit [#2935](Task0032-point5.md).

**Der Entwicklungsstand wird übernommen. Die Freigabekriterien aus Punkt 5 sind weiterhin verfehlt.** Der Planer ist in allen zwölf Vergleichsfenstern und acht vollständigen Serverfolgen schneller. Zwei reproduzierbare Byteverluste des ersten Optimierungsversuchs sind behoben. Die bedingten Reaktionszeiten für E und PWM sinken, Heizperioden und Abschaltgrenzen bleiben gleich. Für die Integration waren auch die vollständige Übertragung und die physische Extrusionsbilanz der Vergleichsfahrten entscheidend.

| Fragestellung | Ergebnis und Grenze |
|---|---|
| Dauerlast | Die ACK-Rate der vollständigen Fahrten steigt um 4,39 bis 7,36 %. 20.000 B/s werden verfehlt. Der reale Server lieferte die Nutzdaten. Die zeitliche Rückkopplung lief im Modell. |
| Empfang | Die 15 alten späten Zeitpunkte bestehen mit mindestens 226 Takten. Die neue Suche findet eine engere Stelle mit acht Takten. Das frühere Minimum von 92 Takten wurde damit nicht gehalten. |
| Extrusion | Alle acht vollständigen Serverfolgen erreichen dieselbe Nettoextrusion wie zuvor. Die E-Spitze im kurzen 256er-Profil auf RF2000v2 steigt von zwei auf drei Schritte. Ein leerer Bewegungsring kann einen offenen Rückschritt hinterlassen. |
| Freigabe | Beliebige gleichzeitige Interrupts, dauerhafte E-Bedienung bei höherer Dichte, zulässiger Rückstand und sein Alter, echte Hostlast, P0, unabhängige Prüfung und Verteilung bleiben offen. Es wurde kein Drucker geflasht oder betrieben. |

**Nächster technischer Schwerpunkt.** Die knappe V2-Phase und die drei festen Rückschrittfolgen als Gegenproben erhalten. Für den Übergang vom letzten Queue-Eintrag in den Leerlauf die Zeit bis zum nächsten UDR-Zugriff unter bereits anhängigen Interrupts begrenzen. Für E eine zulässige Abweichung und ihr Höchstalter begründen. Die Ergebnisse erlauben keine pauschale Erhöhung des Vorschubs.

## Rechenweg und G1-Kosten

Der Vergleich verwendet die [G1-Nutzdaten von Repetier-Server 1.4.18](Task0032-server-host.md). Der Simulator beginnt nach einer vorgegebenen Anfahrt in einem warmen Zustand. Er führt die AVR-Anweisungen für UART, Parser, Planer, Achsen, Heizung und Anzeige aus. Die Rückkopplung auf die ACKs erfolgt im Hostmodell. Die Aufzeichnung belegt die Bytes des Servers. USB-Laufzeiten, Betriebssystem und ein am Drucker laufender Server sind hier nicht enthalten.

- Bei gleichem abgetastetem Nachschub und gleichen Eingaben bleibt die ganzzahlige Geschwindigkeitsgrenze erhalten. Eine hinreichende Bedingung überspringt die Division für das Hostminimum. Bevor eine Achse die Periode begrenzt, werden die oberen Bits positiver Binärzahlen verglichen. Für 3.969 Klassen der Schrittzahl ist die obere Grenze geprüft. Im abgekürzten Fall beträgt der Quotient höchstens 25/32 des ursprünglichen Intervalls. Grenzfälle verwenden die volle Rechnung.
- Bei 512 bis 65.535 Takten liefert der vorhandene 16-Runden-Dividierer zuerst das aufgerundete Doppelte des Quotienten. Ist das Ergebnis gerade und die Division nicht exakt, wird nach dem Halbieren eins abgezogen. Zur Restprüfung genügen die unteren 16 Bits, da der Rundungsrest kleiner als der Divisor ist. Längere Intervalle behalten die allgemeine Division.
- Nahe eins und beim Eingrenzen eines begrenzten Geschwindigkeitsplateaus lässt sich das abgerundete Produkt direkt bestimmen. Der Test für ähnliche E-Steigungen verkürzt den Vergleich nur bei nachgewiesenem Abstand zum Jerk-Limit. Die Nachschubregel bleibt gleich. Die frühere Abfrage der Zeit und ein anderer Füllstand können die tatsächlich ausgeführten Profile ändern.

Die [Hostfälle](../../tests/task0032-axis-envelope.py) und die weiterführenden Prüfungen decken unter anderem 1.097.104 Intervallvergleiche, alle 15.999.489 zulässigen ganzzahligen Perioden, die 256 binären Vorgänger von eins für alle 65.536 Maxima, 655.340 begrenzte Projektionen und 200.000 Rasterpaare ab. Auf jedem der vier verknüpften AVR-Bilder wird der kurze Divisionspfad [bis zum Speichern des Ergebnisses](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943920483) geprüft.

### Vergleich der bisherigen Fenster

Gleicher SHA-256 je Bytefolge, gleiche X-Flankenzahl in Zeile 2 bis 48, gleiche Nettoextrusion und gleicher Spitzenrückstand von zwei E-Schritten je Paar. Die 48 Befehle belegen je 19 Bytes, insgesamt 912 Bytes. Der Host belastet höchstens 114 der erlaubten 127 Bytes. Die Spannen umfassen die vier Boards und gegebenenfalls beide Reihenfolgen bei gleichzeitigem Abschluss und Schreiben eines TX-Zeichens. Prozentangaben vergleichen jeweils dasselbe Board und Fenster.

| Fenster | ACK in B/s auf #2935 | ACK in B/s auf #298 | Zuwachs | Ausführung bis Rückkehr in B/s auf #298 | X in mm/s auf #298 |
|---|---:|---:|---:|---:|---:|
| N15–62, Einstieg, 0,25 mm | 3.033–3.098 | 3.473–3.543 | 12,95–14,95 % | 2.849–3.443 | 33,01–33,46 |
| N54–101, Folge, 0,25 mm | 3.565–3.691 | 4.373–4.470 | 20,51–22,67 % | 4.267–4.379 | 33,20–33,28 |
| N166–213, kurz, 0,0625 mm | 4.665–4.726 | 4.974–5.165 | 5,40–10,70 % | 4.904–5.090 | 11,93–12,47 |

Bei 60 mm/s und 0,25 mm pro Zeile wären 4.560 B/s erforderlich. Im Folgefenster fehlen dafür noch 90 bis 187 B/s bis zum letzten ACK. Die tatsächliche X-Geschwindigkeit lag vorher bei 33,19 bis 33,33 mm/s. Beim kurzen Fenster steigt sie von 11,44 bis 11,56 mm/s. Die X-Geschwindigkeit ist der Weg zwischen erster und letzter steigender X-Flanke der Zeilen 2 bis 48 geteilt durch die Zeit zwischen diesen Flanken.

**Lastgrenze.** 20.000 B/s lassen für 912 Bytes 729.600 CPU-Takte. Im kurzen Fenster belegen G1-Aufrufe bis zur letzten Quittung noch 1.428.056 bis 1.508.803 Takte und IRQs separat 884.642 bis 909.397. Verschachtelte Anteile zählen nur einmal. Der Spitzenfüllstand liegt bei 32 bis 34 von 40 Einträgen. Auf RF2000v2 sinkt der eigene Anteil von `prepareCheckedMove` von 440.629 auf 373.052 Takte und der von `extendLookahead` von 123.936 auf 83.804. `updateLookahead` kostet noch 352.070, `prepareDestinationSteps` unverändert 205.058 Takte. Das sind Anteile dieser Abläufe. Eine kürzere Ausführung kann auch die Zahl der zwischenzeitlichen Interrupts ändern.

### Vollständige Fahrten mit je 256 Serverbefehlen

Die beiden Originalfolgen N15–270 belegen jeweils 4.864 Bytes. Die X-Messung umfasst 9.714 beziehungsweise 2.428 steigende Flanken nach dem ersten Richtungswechsel. Die 40 Plätze der Warteschlange werden in allen acht neuen Fahrten mindestens einmal vollständig genutzt. Alle 256 Quittungen müssen in der richtigen Reihenfolge eintreffen. Die Prüfung erfasst auch eine mögliche Statuszeile `busy: processing` oder `wait` mit den zugehörigen Zeitbedingungen. Sie zählt diese Bytes getrennt von den ACKs. In fünf der acht neuen Fahrten folgt ein `wait` nach dem letzten ACK.

Die Spalten mit Pfeil vergleichen #2935 und #298. Die E-Spitze ist der höchste beobachtete Betrag des ausstehenden Schrittsaldos. Rückschritte und Wechsel zählen auch die Entlastung am Ende. Die letzte Spalte gibt die kleinste RX-Reserve der neuen Fahrt in Takten an.

| Board | Soll mm/s | ACK in B/s | X in mm/s | E-Spitze | E rückwärts | E-Wechsel | RX |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 60 | 2.467,36 → 2.648,9 | 35,903 → 37,991 | 2 → 2 | 7 → 7 | 1 → 1 | 262 |
| RF2000 | 60 | 2.444,02 → 2.570,29 | 35,468 → 37,393 | 2 → 2 | 7 → 7 | 1 → 1 | 306 |
| RF2000v2 | 60 | 2.596,29 → 2.771,4 | 37,568 → 39,667 | 2 → 2 | 6 → 6 | 1 → 1 | 421 |
| RF2000-X44 | 60 | 2.489,16 → 2.601,3 | 35,672 → 37,833 | 2 → 2 | 7 → 7 | 1 → 1 | 284 |
| RF1000 | 75 | 3.688,18 → 3.892,94 | 13,566 → 14,562 | 4 → 2 | 13 → 13 | 13 → 11 | 230 |
| RF2000 | 75 | 3.647,6 → 3.871,86 | 13,649 → 14,352 | 4 → 3 | 15 → 14 | 15 → 13 | 488 |
| RF2000v2 | 75 | 3.631,14 → 3.790,68 | 13,694 → 14,015 | 2 → 3 | 9 → 8 | 5 → 3 | 476 |
| RF2000-X44 | 75 | 3.660,24 → 3.887,19 | 13,519 → 14,447 | 4 → 3 | 13 → 12 | 13 → 13 | 427 |

Die ACK-Rate steigt je nach Paar um 4,39 bis 7,36 %, die X-Geschwindigkeit um 2,34 bis 7,34 %. Die Nettozahl an E-Schritten bleibt für jede Eingabe gleich. Beim RF2000v2 sind es 1.024 und 256, bei den übrigen Boards 1.120 und 280. Für 75 mm/s mit 0,0625 mm je Zeile wären allein 22.800 B/s erforderlich. In der vollständigen Fahrt stimmen weder die angeforderte Geschwindigkeit noch die benötigte Rate mit den erreichten Werten überein.

**Warum genau ein E-Schritt relevant ist.** Beim [direkten Vergleich am RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943017042) löste der schnellere Planer zwischen N64 und N65 einen zusätzlichen Rückschritt aus. Die Projektion wechselte bei gleicher Sollsteigung zwischen 145 und 131. Der Vorlauf sank bei Takt 9.171.939 von 21 auf 19, die Firmware erzeugte bei 9.175.208 den Rückpuls. Im Zwischenstand stiegen die Rückschritte von neun auf elf und die Richtungswechsel von fünf auf sieben.

Die [gerade Bewegung mit höchstens einem angeforderten E-Schritt](../../tests/task0044-stream.inc) nutzt unter den [engen Bedingungen im Planer](../../Repetier/MotionPlanner.cpp) den angeforderten Weg vor der Schrittrundung als Nenner. Damit ergibt sich auf den 255 Vorwärtsbewegungen mit neun oder zehn X-Schritten ein gleichbleibender Q16-Wert von 137. Der erste Befehl des separat gestarteten Kurzfensters hat 136. Nominale Schritte, Restübertrag, Schranken und Richtung bleiben auf ihrer bisherigen Grundlage. Der korrigierte Verlauf hat noch einen zusammenhängenden Rückwärtsabschnitt mit anschließendem Vorschub, die Referenz hatte zwei und der Zwischenstand drei. Der höhere Spitzenrückstand von drei auf diesem Board bleibt als eigener Befund bestehen.

Die Referenzfahrten stehen in [Satz 1](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49939605429), [Satz 2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49939829648) und [Satz 3](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49941248662). Die [sieben übrigen neuen Fahrten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943920693) ergänzen den direkten Vergleich.

## Empfang nach Sendepausen

**Warum der erste grüne Stand verworfen wurde.** Auf [#2936](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49929831664) endete ein Zeichen genau nach dem letzten offenen Zeitpunkt vor der langsamen Z-Korrektur im Leerlauf. Damit folgten aufeinander die geschlossene Z-Arbeit, das Timer1-Ende, PWM und Überlauf. Das dritte Zeichen ging bei Beginn des nächsten Zeichens verloren. Die Firmware erkannte den Überlauf und stoppte. [Referenz und negative Kontrollen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49933354568) sowie [Wiederholung direkt auf dem Canonical-Archiv](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49936901565) überprüfen diesen Unterschied.

| Board | Erstes Zeichen vollständig | UDR gelesen auf #2936 | Verlorene Byte-ID und Takt | Bis zur dritten Ankunft auf #2936 | UDR gelesen auf korrigiertem Bild | Minimum der ganzen Folge danach |
|---|---:|---:|---:|---:|---:|---:|
| RF2000 | 5.898.082 | 5.899.436 | 290 bei 5.899.386 | −74 | 5.898.162 | 444 |
| RF2000-X44 | 5.898.026 | 5.899.387 | 290 bei 5.899.330 | −81 | 5.898.059 | 633 |

Nach dem abgeschlossenen Z-Puls und vor der nächsten Entscheidung lässt Timer1 jetzt bis zu fünf weitere Interruptauswahlen zu. Timer1 bleibt selbst maskiert, der vorläufige TOP ist gesetzt. Die Zeitfenster vor und nach Z werden im verknüpften Code geprüft. Heizperioden, Abschaltgrenzen, Vorrang der Interrupts, UART-Kredit, Ringgröße, Z-Schritte und Richtungsregel für E bleiben bestehen.

### Feste Zeitpunkte und neu gesuchte Zeitpunkte

Als Reserve zählt der Takt der jeweils übernächsten vollständigen Zeichenankunft abzüglich des abgeschlossenen UDR-Lesens. Gefordert ist ein strikt positiver Abstand. Gleichzeitigkeit gilt als Fehlschlag. Die Rechnung nutzt 640 Takte pro Zeichen.

- Die 13 zuvor vollständig ausgeglichenen Spätfälle von #2935 schließen erneut mit leerem E-Saldo und mindestens 268 Takten Reserve. Die zwei bekannten Gegenbeispiele behalten den einen ausstehenden Rückschritt. Einschließlich dieser beiden Fälle beträgt das Minimum bei den 15 alten Zeitpunkten 226 Takte. Die beiden Verluste von #2936 sind zusätzlich geprüft.
- Die regulären Prüfungen umfassen 41 Ausführungen einschließlich der benötigten TX-Reihenfolgen, 36.360 Bytes, 75.028 PWM-Ereignisse und 18.748 Timer0-Überläufe. Mindestreserve 226 Takte. Die 14 gesonderten Pausenprüfungen in diesem Lauf erreichen mindestens 145 Takte. Bei der RF1000-Folge mit 64 vorhergehenden Befehlen und einer ersten Ankunft bei 11.141.110 Takten war die Queue bereits leer. Der ursprüngliche Prüfcode erkannte den um vier Plätze vorgezogenen Entwurf nicht. Die Wiederholung mit dem vorhandenen Beobachter für den Wiederanlauf prüft die Reservierung. Die vollständige Fahrt mit demselben Ankunftstakt bestätigt die Veröffentlichung und den Verbrauch der Warteeinträge 11 bis 14 vor dem Auftrag in Slot 15. RX-Reserve 305 Takte, E-Endsaldo null.
- Bei der Suche auf den 15 neuen Präfixen umfasst die Hüllkurve für das **erste** Lesen 102.509.108 ganzzahlige Zeitpunkte mit freiem Kredit. Für jedes Präfix wird die ganze Zeile an seinem knappsten ermittelten Zeitpunkt ausgeführt. Alle 15 Abläufe enden mit ausgeglichener Extrusion. Der höchste gemessene Rückstand beträgt sechs Schritte. Die kleinste Reserve sinkt in der erneuten Suche von 92 auf **8 Takte**. Das sind 0,5 µs bei 16 MHz. Auch der [Versuch mit dem alten Dividierer](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49937316187) erreichte beim RF2000 nur acht Takte. Ein anderer seiner Fälle verfehlte den geforderten E-Endsaldo. Er wurde verworfen.

| Board | G1 vor der zusätzlichen Zeile | Erste Ankunft in Takten | Erstes Lesen | Reserve | Kleinster späterer Abstand in der Zeile |
|---|---:|---:|---:|---:|---:|
| RF2000v2 | 16 | 6.422.386–6.422.469 | 6.423.658 | 8–91 | 565 |

Für diese Lücke wurden [alle 84 Zeitpunkte mit weniger als 92 Takten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943920483) bis zum letzten ACK ausgeführt. Die bereits reservierte Zeile wird nur vor ihrem ersten Startbit verschoben. Alle 1.512 zusätzlichen Bytes werden unverändert gelesen und verarbeitet. Die Quittung der letzten Zeile trifft jeweils bei 6.451.648 ein.

Die enge Phase lässt sich am [Vorläufer](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49939605429/job/153923889574) nachvollziehen. In einer lokalen Auswertung am RF2000v2 entfielen beim ersten Byte ab 6.422.370 genau 370 Takte auf die Heizfreigabe, 561 auf PWM, zwei auf die Rückkehr zum Hauptprogramm, 165 auf Timer1 bis zur ersten Freigabe, 80 auf den Überlauf, 61 auf Timer1 bis zur nächsten Auswahl und 33 auf den RX-Zugriff. Das sind 1.272 von 1.280 Takten. Im neuen Bild liegen beide Endpunkte 16 Takte später.

Diese Stichproben sichern weder beliebig viele weitere Zeichenfolgen noch abweichende Uhren ab. Auch der längste ausschließlich durch Timer1 gesperrte Pfad kann weiterhin länger als zwei Zeichen dauern.

## Ausstehender Rückschritt

Die zwei [bekannten Folgen](Task0032-point5.md#der-letzte-rückschritt) und ein zusätzlicher Fall auf RF2000 zeigen, dass die letzte Bewegung aus der Queue verschwinden kann, während ein einzelner E-Rückschritt noch aussteht. Mit nummeriertem M400 bei Takt 8.000.000 erfolgt jeder dieser Schritte genau einmal.

| Board | Erste Ankunft der letzten G1 | Netto vor und nach M400 | Steigende STEP-Flanke rückwärts | ACK empfangen | Leerer Saldo bestätigt |
|---|---:|---:|---:|---:|---:|
| RF2000v2 | 6.258.575 | 121 → 120 | 8.013.919 | 8.014.592 | 8.045.636 |
| RF2000-X44 | 6.422.282 | 120 → 119 | 8.017.614 | 8.018.240 | 8.042.376 |
| RF2000 | 6.684.453 | 119 → 118 | 8.021.650 | 8.021.632 | 8.050.091 |

Beim RF2000 schließt die 49. G1 auf #2935 an die laufende Queue an. Im neuen Ablauf endet die Vorgängerbewegung bei 6.583.967, die neue wird erst bei 6.730.965 veröffentlicht. Die neue maximale Schrittrate beträgt 124 Schritte/s. Der letzte Abbau des Vorlaufs um eins bleibt ohne expliziten Abbau bis zum Ende der Beobachtung bei 12.001.039 offen. Beim RF2000 kam das ACK sogar 18 Takte vor der steigenden STEP-Flanke an. Die Firmware hält einen einzelnen Schritt entgegen der letzten Richtung absichtlich zurück. Der Empfang eines ACK beweist keine physische Fertigstellung. Ein zulässiger dauerhafter Rückstand und sein Höchstalter sind weiterhin zu klären.

## Zeitgrenzen, Speicher und Bewegungsfolgen

### Reguläre Queue-Bewegung

Unter den [Voraussetzungen für überlagerte Aufrufe](Task0032-point5.md#wann-die-interruptgrenzen-gelten) bleiben 294 statt 47 Takte bis zur PWM-Grenze von 4.032 und 1.962 statt 1.387 Takte bis zur Überlaufgrenze von 16.384. Die Tabelle verwendet CPU-Takte. Die drei PWM-Werte unterscheiden null, einen und zwei noch überlappende Vorgängerdienste. OVF bezeichnet die Zeit bis zur Bestätigung des Überlaufs. Alle Zeiten sind bedingte Obergrenzen. Die eigene Timer1-Sperrzeit und die E-Reaktionszeit bis zum Neusetzen oder Abschalten stammen aus der gesonderten Rechnung für die zulässige Verschachtelung.

| Board | Timer1 vorher → jetzt | E vorher → jetzt | PWM mit 0 / 1 / 2 Vorgängern | OVF |
|---|---:|---:|---:|---:|
| RF1000 | 1.657 → 1.383 | 4.774 → 4.104 | 3.470 / 2.899 / 501 | 13.545 |
| RF2000 | 1.659 → 1.378 | 5.357 → 4.681 | 3.738 / 3.568 / 1.240 | 14.422 |
| RF2000v2 | 1.659 → 1.378 | 5.357 → 4.681 | 3.738 / 3.568 / 1.240 | 14.422 |
| RF2000-X44 | 1.643 → 1.378 | 4.921 → 4.261 | 3.447 / 2.926 / 571 | 13.648 |

Die Analyse verfolgt die verschobenen Maschinenadressen der Heizungssteuerung in allen vier Builds. Die Abstände der Ausgänge vom Beginn des PWM-Vektors sind unverändert. Die Prüfung bestätigt die Verzweigung nach der Heizfreigabe, verwirft auf jedem Board zwei gezielt falsche Sprünge und vergleicht das Ergebnis mit dem verknüpften Bericht. Zusätzlich werden je Board zehn Veränderungen der lokalen Freigabe und vier Veränderungen der Aufrufer erkannt. Damit ist der Freigabepfad unter den untersuchten Bedingungen geprüft. Ein allgemeiner Nachweis der zulässigen Aufruffolgen, der Quell- und Objektannahmen oder der elektrischen Abschaltung steht aus.

Die Queue-Rechnung setzt voraus, dass jeder überlappende Timer1-Aufruf auf seinem vollständigen Pfad eine der geprüften Marken erreicht. Leerlauf, Warteeinträge, Direktfahrten, Abbruch und unmarkierte Wiederholungen brauchen eine eigene Betrachtung. In der getrennten groben Rechnung mit vier Timer1-, neun E- und sechs PWM-Aufrufen reichen auf RF2000 und v2 die berechneten 18.511 Takte noch immer nicht für den Nachweis unter 16.384. Es wurde dabei kein realer Überlaufverlust beobachtet.

### E-Bedienung und Rückstände

Die [bisherige Herleitung](Task0032-point5.md) gilt mit den neu berechneten Dienstzeiten für reguläre Segmente ab leerem Saldo und Vorlauf null. Vorausgesetzt sind insbesondere höchstens ein Primärschritt pro Timer1-Aufruf, feste Kalibrierung, stabiles Werkzeug, 36 Timer0-Ticks beziehungsweise 40 auf v2 und eine fortgeschriebene Restgröße. Kein gleichzeitiger Direktbetrieb, Abbruch oder Reset.

| Board | Mindestabstand der Slots | Block je Puls | Vorbereitung | Ohne Advance bis zu zwei Pulse |
|---|---:|---:|---:|---:|
| RF1000 | 549 | 6.527 | 11.263 | 24.317 |
| RF2000 | 546 | 7.104 | 12.417 | 26.625 |
| RF2000v2 | 546 | 7.360 | 12.161 | 26.881 |
| RF2000-X44 | 546 | 6.684 | 11.577 | 24.945 |

Mit Advance genügt je Segment ein Verhältnis absoluter E-Basisschritte zu Primärschritten bis 1/16 bei ECMP bis 419.431 Einheiten von 2⁻²³ oder bis 1/30 bei ECMP bis 100 %. Für einen Vorlauf bis L bleibt der absolute Saldo höchstens L + 5. Bei L = 23 sind das 28 Schritte. Im Stillstand mit durchgehend angefordertem Abbau und ohne weitere Veröffentlichung beträgt die obere Grenze ab Aktivierung dann 218.241 Takte bzw. 13,64 ms. Die eingegrenzte Rechnung deckt weder die allgemeine Einstellungsspanne noch ein zulässiges mechanisches Alter einzelner Schritte ab. Bei den geraden 0,0625-mm-Befehlen mit einem E-Schritt auf neun oder zehn X-Schritte ist bereits die erste hinreichende Dichtegrenze überschritten.

### Direkter Vergleich mit #2935

- Die [264 Z-Ketten und 136 E-Ketten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956475147) zeigen bei gleichen Eingaben dieselben logischen Z-Profile, Flankenzahlen, geprüften Abstände und Nettoergebnisse. Bei 16 Z-Ketten verkürzt sich die Laufzeit um je 18 Takte. Alle 35.828 geprüften programmierten Folgetermine behalten positive Reserve, mindestens 17 Takte. Gegen die nominellen Termine bleiben 623 statt 624 negative Abstände bis −1.110 Takte. Programmierte und nominelle Termine sind getrennt zu beurteilen.
- Bei keiner dieser 136 E-Ketten wächst die Rückstandsspitze. Vier Spitzen sinken von 35 auf 34. Die Maxima über die drei Gruppen liegen weiterhin bei 85, 39 und 38. 124 Fälle enden ohne Saldo. Dieselben zwölf wie zuvor halten einen Rückschritt. Das sind andere Folgen als die drei gesonderten M400-Versuche.
- In elf Einzelfällen wächst die maximale Wartezeit eines ausstehenden Schritts. Die stärkste Zunahme betrifft eine stabile CMP-Folge auf RF2000 mit 70.654 → 72.577 Takten, ein Plus von 1.923 Takten bzw. 120,19 µs. Die jeweiligen Gruppenmaxima steigen nicht. Der Vergleich kontrolliert die einzelnen Änderungen und verwirft weitere Abweichungen.
- Bei einem kurzen EEPROM-Zugriff mit sieben Einzelschrittsegmenten beträgt die konservative Zeitreserve in Takten auf RF1000 −1.428, auf RF2000 +1.322, auf v2 +256 und auf X44 je nach zeitlicher Reihenfolge −1.331 oder +567. Acht Segmente ergeben auf RF1000 +11.226 und auf X44 mindestens +12.699. Das ist eine Aussage über die gewählten Bewegungen und den untersuchten Speicherungsvorgang. Daraus lässt sich keine allgemeine Mindestfüllung ableiten.

### Ressourcen

| Board | Flash in Byte | Bis 0x3e000 frei | Statisches SRAM | Vordergrund | IRQ zusätzlich | Bedingte Stackreserve |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 245.690 | 8.262 | 5.591 | 1.672 | 143 | 786 |
| RF2000 | 252.574 | 1.378 | 5.723 | 1.686 | 144 | 639 |
| RF2000v2 | 252.534 | 1.418 | 5.743 | 1.686 | 144 | 619 |
| RF2000-X44 | 247.504 | 6.448 | 5.591 | 1.684 | 144 | 773 |

Gegenüber #2935 sind das jeweils 316 Byte mehr Flash und unverändertes statisches SRAM. Die Reserve setzt die [geprüften Aufruf-, Rekursions- und Verschachtelungsbedingungen](Task0032-joint-closeout.md#speicher-und-bedingte-reaktionszeiten) voraus.

## Prüfnachweise und Archiv

| Stand | Firmware | Simulation | Native |
|---|---|---|---|
| Testmerge [89618dd7](https://github.com/Nibbels/Repetier-Firmware/commit/89618dd71560252616ab79eb79d4cd55cd055523) aus [61346d7e](https://github.com/Nibbels/Repetier-Firmware/commit/61346d7e884bc20fdae713ebb02d17afb70d057e) und [49775b29](https://github.com/Nibbels/Repetier-Firmware/commit/49775b2990e769ab7009d1510e841f544ea534c2) | [#2942](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49947611932) | [#1898](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49947611976) | [#1378](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49947611955) |
| Integriert [32aaa27b](https://github.com/Nibbels/Repetier-Firmware/commit/32aaa27be99367a2d2836580fc2b2e042d80c9e8) | [#2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613411) | [#1899](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613473) | [#1379](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613496) |

Die Git-Bäume von Testmerge und Integration sind gleich. Für jedes Board stimmen ELF, HEX, Symbole, 200 Sketch-Quellen, die IRQ-Daten und die verknüpften Transportdaten zwischen Vorab-Build, Testmerge und Integration überein. Die Disassemblierungen wurden gegen ihre jeweilige Prüfsumme kontrolliert und beim Vergleich nur der temporäre Buildpfad vereinheitlicht. Deshalb werden die folgenden Vorabmessungen diesen Bildern zugeordnet. Die 81 Jobs wurden nicht als eigene Push-Läufe gezählt.

Zwischen Testmerge und Integration sind alle 20 Canonical- und zwölf Native-Firmwaredateien je Buildart bytegleich. Der Vergleich zwischen den Buildarten prüft die gesonderten Unterschiede. Die ZIP-Dateien tragen unterschiedliche Metadaten und Prüfsummen. [PR-Paar](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956107591), [integrierte Lastgrenzen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49963307877/job/154003564091), [Stack, Register und Zeitverhalten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49963307877/job/154003564479) und [Freigabepfade, E und Verteilungsdaten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49963307877/job/154003564580). Die Vergleichsskripte für den Push stehen in [f07b5457](https://github.com/Nibbels/Repetier-Firmware/commit/f07b54578ea9ae4a68cd3fb13d05e7387e5a47be).

### Prüfumfang und Wiederholung

Die [Referenzfenster](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49929376424) verwenden die integrierten Binärdateien von #2935. Für den neuen Vergleich lief der [Vorab-Build](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49942111866) auf [c5f55575](https://github.com/Nibbels/Repetier-Firmware/commit/c5f5557511e0f4df8b2e9f44a3cc1340b9c95ef5). Artefakt 17066575098, SHA-256 `26b67dfb46e71018810b29921f1513384266d77ffdde495630c44296c9c5b9ef`. Zu den 81 erfolgreichen Prüfaufträgen gehören bewusst negative Kontrollen. Die Skripte liegen im jeweiligen Prüfcommit auf dem Diagnosezweig. Für die Wiederholung gelten die im Workflow angegebenen Firmwareeingaben und deren Prüfsummen.

| Prüfung | Jobs | Diagnosecode |
|---|---:|---|
| [V1 mit 48 Befehlen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943920582) | 12 | [93c70bed](https://github.com/Nibbels/Repetier-Firmware/commit/93c70bedc43332ab3722b2bd7b07fdb03a7ec9aa) |
| [V2, feste und neu bestimmte Pausen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49945572279) | 14 | [1fb8dfc0](https://github.com/Nibbels/Repetier-Firmware/commit/1fb8dfc05699986af0ae7e434f616eba3cc1d503) |
| [Neue Spätfälle und Gegenproben](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943017049) | 19 | [320f19af](https://github.com/Nibbels/Repetier-Firmware/commit/320f19af0f75ce278604921e9008e95d384417e2) |
| [Feste Zeitpunkte, RF2000 Nr. 49 und Division](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943920483) | 22 | [93c70bed](https://github.com/Nibbels/Repetier-Firmware/commit/93c70bedc43332ab3722b2bd7b07fdb03a7ec9aa) |
| [Z-Fenster und Fehlerkontrollen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943967201) | 4 | [b010c51c](https://github.com/Nibbels/Repetier-Firmware/commit/b010c51c8103dfe8ca169bad2fe611382795cd29) |
| [V1 mit 256 Befehlen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943920693) | 7 | [93c70bed](https://github.com/Nibbels/Repetier-Firmware/commit/93c70bedc43332ab3722b2bd7b07fdb03a7ec9aa) |
| [RF2000v2 mit 256 Befehlen in drei Ständen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49943017042) | 3 | [320f19af](https://github.com/Nibbels/Repetier-Firmware/commit/320f19af0f75ce278604921e9008e95d384417e2) |

Die [erneute Kontrolle auf #2935](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49945915064) besteht mit dem aktualisierten Beobachter für den Wiederanlauf ebenfalls. Die Diagnosezweige ändern die Produktionsfirmware nicht.

### Warum sich zwei Pflichtprüfungen geändert haben

- Bei [#2940](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49944071908) stoppte der Prüfer vor dem Hochbereich der Periodentabelle. Der Compiler vergleicht jetzt über r18, ohne zuvor vier Register zu sichern. Der Prüfer verlangt die konkrete Folge mit dem Sprung bei +6, den zweiten Vergleich mit 512 und den eindeutigen Einsprung in die allgemeine Division. Für jedes Board wurden alle 65.536 Eingaben einschließlich null, Ergebnisregister, Aufrufkonvention und Stackrückkehr geprüft. Die Rechenzeiten betragen höchstens 658 Takte für Divisoren unter 512, 118 Takte für 512 bis 8.191 und 68 Takte ab 8.192. Die letzte Grenze wird zusätzlich statisch geprüft.
- Beim RF1000 mit 63 Byte Kredit und Start bei 85 ms wird das letzte der 200 Bytes bei Takt 1.937.108 verarbeitet. Erst bei 1.947.721 beginnt die erste DMS-Übertragung. Dieser ursprüngliche Ablauf bleibt erhalten. Wenn die Überlappung fehlt, sind alle 200 Übernahmen vor dem Start nachzuweisen, bei fehlender TX-Überlappung auch die letzte vollständig ausgesendete Quittung. Die vorgeschriebene Verlängerung auf 240 Bytes muss dieselben ersten 200 Bytes mit identischer Sendezeit haben. Zwischen Takt 1.938.330 und 2.016.439 werden die Bytes 190–239 verarbeitet, darunter alle 40 zusätzlichen. Der getrennte Versuch mit Start des zweiten Teils bei 100 ms bleibt erhalten. Einzelaufruf und Gesamtreihe prüfen dasselbe Paar.

### Gesicherte Archive

Im privaten Nextcloud-Ordner `Repetier-Firmware-Archive/new-evidence/Task0032/` wurden die vollständigen Archive nach dem Schreiben erneut gelesen und jeweils nach Dateigröße und SHA-256 verglichen. #2936 hält den negativen Befund auf Testmerge [c8a47628](https://github.com/Nibbels/Repetier-Firmware/commit/c8a4762856430d9c0c0c4257225ac11cefad6b9e) fest.

| Archiv | Artefakt | Byte | SHA-256 des ZIP | Rücklesen |
|---|---:|---:|---|---|
| Verworfener Versuch #2936 | 17061804343 | 87.081.998 | `f765d83345794cb7f682c7fc8496010dc51961687b093ff28c5479c364fced59` | [PASS](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49936854134) |
| Canonical #2943 | 17075476178 | 89.213.073 | `e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870` | [PASS](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49963385125) |
| Native #1379 | 17074457045 | 31.331.388 | `7f755af39582d67821e516c1810fa16b62df562c7d9f183362880485603c0964` | [PASS](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49963523839) |

- `canonical-dor-2936-c8a47628-artifact-17061804343.zip`
- `canonical-2943-32aaa27b-artifact-17075476178.zip`
- `native-1379-32aaa27b-artifact-17074457045.zip`

| Board | SHA-256 des Canonical-ELF | SHA-256 des Native-ELF |
|---|---|---|
| RF1000 | `eb938e838d6fee6a2e9da8eb550abab1ca2131ba2db31eb3ddd021827c90efd2` | `437f16eddb96a92afad979e688084945c515b11af5879c7023626fa830bc66d2` |
| RF2000 | `73b9687e3494891a60b48c1802473a484ac4a617e320c70229471af38dd07b8f` | `df3e5864ca15ce975301c3cb9ffc75f5db5976ac155d9a7568837d9902a589da` |
| RF2000v2 | `eae8f8014bfda2cbfa0f28317c68e686573eaca41755d4ac1e29c3c423a58844` | `c1965d54ea3cba9120c18f88dc23a666af3ea6819023ca9bcef1102934157e48` |
| RF2000-X44 | `e7f3c650b0bc1c3ea1e5103363b7803f83e9382ef7744ccf271b34087c9038ce` | `83b2af8accf9f320f6a44771f92b16b365c17bbf3ef1e16847ece55bfe3b684a` |

Die weiteren Prüfsummen stehen in `summary.json` des jeweiligen Archivs. Die [Freigabe- und Lizenzaufgaben](Task0039-distribution.md) bleiben beim gemeinsamen Integrator. Nachfolgende reine Textänderungen nutzen diese geprüften Build-Eingaben weiter.
